"""The calculation fixes of the overnight plan. Every company here is invented."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.agents.crucial import shares_per_receipt
from app.rules.engine import Evidence, run_rules, sector_key
from app.rules.equity import Valuation, peer_method
from app.rules.figures import D, Fig, Figures, History, SourceInfo, build_history, is_in_sector
from app.rules.lender import clean_base
from app.rules.startup import round_terms, startup_ratios
from app.schemas import Fact, Intake

from .builders import document
from .builders import fact as saved
from .conftest import make_case, make_questions
from .test_first_batch import TODAY, company

NAME = "Harbour Mills Holdings Limited"
YEAR, LAST = (date(2025, 1, 1), date(2025, 12, 31)), (date(2024, 1, 1), date(2024, 12, 31))


def young(values: dict[str, str], spans: dict[str, tuple[date, date]] | None = None, currency: str | None = "USD") -> History:
    return History(Figures.of(values, currency=currency), spans=spans or {})


def ratio(history: History, code: str, variant: str = "main", intake: Intake | None = None):
    return next(found for found in startup_ratios(history, intake or Intake()) if (found.code, found.variant) == (code, variant))


# ------------------------------------------------------------------ C30, C31: one length of time
def test_a_year_of_spending_isnt_put_beside_one_quarter_of_new_sales():
    spans = {"net_burn_period": YEAR, "new_recurring_revenue_period": (date(2025, 10, 1), date(2025, 12, 31))}
    found = ratio(young({"net_burn_period": "1200", "new_recurring_revenue_period": "300"}, spans), "S2")
    assert found.display == "1.00x" and found.estimate and any("only 3" in note for note in found.notes)
    assert ratio(young({"net_burn_period": "1200", "new_recurring_revenue_period": "300"}, {"net_burn_period": YEAR, "new_recurring_revenue_period": YEAR}), "S2").display == "4.00x"


def test_two_periods_that_dont_overlap_give_no_ratio():
    found = ratio(young({"net_burn_period": "1200", "new_recurring_revenue_period": "300"}, {"net_burn_period": LAST, "new_recurring_revenue_period": YEAR}), "S2")
    assert found.value is None and any("can't be compared" in note for note in found.notes)


CUSTOMERS = {"revenue": "1000", "gross_margin": "0.5", "monthly_revenue_per_customer": "100", "monthly_churn": "0.05", "sales_marketing_spend": "40000", "new_customers": "25"}


def test_marketing_and_new_customers_cover_the_same_months():
    spans = {"sales_marketing_spend": YEAR, "new_customers": (date(2025, 10, 1), date(2025, 12, 31))}
    assert ratio(young(CUSTOMERS, {"sales_marketing_spend": YEAR, "new_customers": YEAR}), "S3").display == "0.63x"
    assert ratio(young(CUSTOMERS, spans), "S3").display == "2.50x"


# ------------------------------------------------------------------ C32: a yearly rate isn't a monthly one
def test_yearly_customer_loss_is_turned_into_a_monthly_rate():
    values = {**{name: value for name, value in CUSTOMERS.items() if name != "monthly_churn"}, "yearly_churn": "0.4596"}
    found = ratio(young(values), "S3")
    assert found.display == "0.63x" and any("a year" in note for note in found.notes)  # 5% a month is about 46% a year


def test_a_yearly_rate_cant_be_saved_as_monthly(store):
    from .test_structured_data import case_with, save
    _, ctx, (page,) = case_with(store, "Annual churn 24%\nMonthly churn 2%", goal="startup")
    give = lambda item, value, quote: save(ctx, page, question_id="STA-3", item=item, value=value, quote=quote, currency=None, scale="one")  # noqa: E731
    assert "yearly_churn" in give("monthly_churn", "24", "Annual churn 24%")["error"]
    assert "fact_id" in give("yearly_churn", "24", "Annual churn 24%") and "fact_id" in give("monthly_churn", "2", "Monthly churn 2%")


# ------------------------------------------------------------------ C29: spending that is rising
def test_the_last_three_months_decide_if_spending_rose():
    values = {"cash_balance": "1200", "monthly_net_burn": "100", "recent_quarter_net_burn": "600"}
    history = young(values)
    assert ratio(history, "S1").display.startswith("6.0") and any("12.0" in note for note in ratio(history, "S1").notes)
    shown = ratio(history, "S1", "at the average of the whole period")
    assert shown.display.startswith("12.0") and not shown.sets_level
    assert ratio(young({**values, "recent_quarter_net_burn": "240"}), "S1").display.startswith("12.0")


# ------------------------------------------------------------------ C33 to C35: the terms of a round
def terms(values: dict[str, str], intake: Intake | None = None, history: History | None = None) -> dict:
    figures = history.current if history else Figures.of(values, currency="USD")
    return {found.code: found for found in round_terms(figures, intake or Intake(), history or History(figures))}


def test_two_currencies_are_never_mixed():
    form = Intake(proposed_amount="7800000", currency="HKD")
    history = young({"pre_money_valuation": "4000000"})
    assert terms({}, form, history)["INVESTOR_SHARE"].display == "20.0%"  # HK$7.8 million is US$1 million
    unknown = terms({}, Intake(proposed_amount="7800000"), history)["INVESTOR_SHARE"]
    assert unknown.value is None and "names no currency" in unknown.notes[0]
    assert terms({}, Intake(proposed_amount="2000", pre_money_valuation="8000"), young({}))["INVESTOR_SHARE"].display == "20.0%"  # Both from the form


def test_earlier_notes_take_their_share():
    found = terms({"pre_money_valuation": "8000", "new_investment": "2000", "earlier_notes": "1000", "earlier_notes_cap": "5000"})
    # 1 part for the earlier holders, 2000/8000 for the new investor and 1000/5000 for the notes
    assert [round(Decimal(found[code].value), 4) for code in ("INVESTOR_SHARE", "NOTE_HOLDERS", "EARLIER_HOLDERS")] == [Decimal("0.1724"), Decimal("0.1379"), Decimal("0.6897")]
    missing = terms({"pre_money_valuation": "8000", "new_investment": "2000", "earlier_notes": "1000"})
    assert missing["INVESTOR_SHARE"].value is None and "can't be worked out" in missing["INVESTOR_SHARE"].notes[0]
    assert terms({"pre_money_valuation": "8000", "new_investment": "2000", "earlier_notes": "0"})["INVESTOR_SHARE"].display == "20.0%"


def test_shares_of_more_than_everything_are_refused():
    figures = Figures(values={"pre_money_valuation": Fig(D(8000)), "new_investment": Fig(D(2000)), "option_pool_new": Fig(D(20))}, currency="USD")
    found = {item.code: item for item in round_terms(figures, Intake(), History(figures))}
    assert "EARLIER_HOLDERS" not in found and "option pool" in found["INVESTOR_SHARE"].notes[0]


def fact(item, value, start, end, **rest) -> Fact:
    return Fact(id=f"fact_{item}_{value}", case_id="c", question_id="STA-3", company=NAME, item=item, value=value, unit=rest.pop("unit", "currency"), currency=rest.pop("currency", "USD"), period_start=start, period_end=end, page_id="p", quote="as printed", saved_by="code", **rest)


def test_the_period_of_each_figure_reaches_the_calculation():
    facts = [fact("net_burn_period", "1200", *YEAR), fact("new_recurring_revenue_period", "300", *YEAR)]
    assert build_history(facts, {one.id: SourceInfo("A") for one in facts}, NAME).spans == {"net_burn_period": YEAR, "new_recurring_revenue_period": YEAR}


# ------------------------------------------------------------------ C1, C3 to C6: one rule for losses without cash
def held(item="one_off_losses_no_cash", **figures):
    return company("December", **figures).history.current.get(item)


def add_up(rows: list[tuple], **changes):
    """rows: value, quote, start, end of a loss without cash. The rest is the invented company of test_first_batch."""
    case = make_case(goal="lender", as_of=TODAY)
    flows = {"operating_profit": "100", "depreciation_amortisation": "40", "interest_expense": "10", "cash_tax": "15", "operating_cash_flow": "110", "capital_spending": "30", "revenue": "1000", **changes}
    facts = [saved(item, value, case=case, start=YEAR[0], end=YEAR[1]) for item, value in flows.items()]
    facts += [saved(item, value, case=case, end=YEAR[1]) for item, value in {"cash_unrestricted": "50", "short_term_debt": "20", "long_term_debt": "80", "total_assets": "700", "total_liabilities": "400"}.items()]
    facts += [saved("one_off_losses_no_cash", value, case=case, start=start, end=end).model_copy(update={"id": f"loss_{number}", "quote": quote}) for number, (value, quote, start, end) in enumerate(rows)]
    return run_rules(Evidence(case, facts, {"page_A": document(published=date(2026, 7, 1))}, make_questions("lender")))


def loss_of(*rows, **changes):
    found = add_up([(value, quote, *YEAR) for value, quote in rows], **changes).history.current.get("one_off_losses_no_cash")
    return None if found is None else found.value / 10**6


def test_each_loss_counts_once():
    warrants, closing = ("30", "Non-recurring fair value loss on warrants 30"), ("12", "One-off closure provision 12")
    assert loss_of(warrants, closing) == 42  # Two losses
    assert loss_of(warrants, warrants) == 30  # One loss on two pages
    assert loss_of(warrants, closing, ("42", "Total non-recurring losses without cash 42")) == 42  # A total beside its parts


def test_a_minus_sign_doesnt_matter():
    assert loss_of(("-30", "One-off fair value loss on warrants (30)")) == 30


def test_a_loss_below_operating_profit_isnt_added_back():
    # Operating profit 100, interest 10, before tax 60: the other 30 stands between them, so operating profit never held it
    results = add_up([("30", "One-off loss on a disposal 30", *YEAR)], pre_tax_profit="60")
    assert results.history.current.get("one_off_losses_no_cash") is None and any("stands below operating profit" in note for note in results.assumptions)
    assert D(results.ratio("EBITDA").value) == 140 * 10**6
    assert D(add_up([("30", "One-off loss on warrants 30", *YEAR)], pre_tax_profit="90").ratio("EBITDA").value) == 170 * 10**6


def test_only_the_last_12_months_count():
    assert held(one_off_losses_no_cash=(30, None, 30, None)).value == 0
    assert held(one_off_losses_no_cash=(30, 5, 20, None)).value == 15 * 10**6
    assert held("impairment_losses", impairment_losses=(None, 25, None, None)).value == 25 * 10**6


def test_a_loss_that_a_source_says_wont_repeat_is_added_back_in_a_part_year():
    from app.rules.figures import _wont_repeat
    lost = saved("one_off_losses_no_cash", "30", case=make_case(goal="lender", as_of=TODAY)).model_copy(update={"id": "x", "quote": "Non-recurring fair value loss on warrants 30"})
    assert _wont_repeat([lost], Fig(D(30), ("x",))) and not _wont_repeat([lost.model_copy(update={"quote": "Fair value loss on warrants 30"})], Fig(D(30), ("x",)))


# ------------------------------------------------------------------ C21, C22: peers
PEERS = {name: {"peer_ev_ebitda": Fig(D(8))} for name in ("A Ltd", "B Ltd", "C Ltd", "D Ltd")}


def peer_value(lost: str | None = None, **more):
    figures = Figures.of({"operating_profit": "100", "depreciation_amortisation": "40", "cash_unrestricted": "50", "short_term_debt": "20", "long_term_debt": "180", "shares_outstanding": "100", **more}, currency="HKD")
    history, out = History(figures, peers=PEERS, part_year_loss=Fig(D(lost)) if lost else None), Valuation()
    intake = Intake(share_price="9", share_price_currency="HKD")
    return peer_method(history, intake, clean_base(figures, history), Fig(D(9)), out).value, out


def test_the_value_with_and_without_the_paper_loss_is_shown():
    plain, _ = peer_value()
    value, out = peer_value("50")
    beside = next(found for found in out.ratios if found.variant == "with the non-cash loss added back")
    assert value == plain == (8 * 140 - 150) / D(100)  # The careful one decides
    assert Decimal(beside.value) == (8 * 190 - 150) / D(100) and not beside.sets_level


def test_convertible_bonds_are_debt_or_shares_never_both():
    bonds = {"convertible_bonds_noncurrent": "80", "shares_diluted": "110"}
    value, out = peer_value(**bonds)
    assert value == min((8 * 140 - 150) / D(100), (8 * 140 - 150 + 80) / D(110)) and any("never as both" in note for note in out.notes)
    assert peer_value(shares_diluted="110")[0] == (8 * 140 - 150) / D(110)  # Options only: more shares, nothing to take off debt


# ------------------------------------------------------------------ C13, C24: what may be saved under a name
def test_an_explanation_of_ebitda_isnt_an_adjustment():
    from app.tools.records import _is_adjusted
    for plain in ("EBITDA (earnings before interest, tax, depreciation and amortisation) 500 450", "EBITDA 500", "Earnings before interest, taxes, depreciation and amortisation (EBITDA) 500", "EBITDA means profit before finance costs, tax, depreciation and amortisation"):
        assert not _is_adjusted(plain), plain
    for adjusted in ("Adjusted EBITDA (earnings before interest, tax, depreciation and amortisation) 500", "EBITDA (earnings before interest, tax and exceptional items) 500", "EBITDA before exceptional items 500", "經調整EBITDA 500", "Core EBITDA 500"):
        assert _is_adjusted(adjusted), adjusted


def test_a_special_dividend_has_its_own_name(store):
    from .test_structured_data import case_with, save
    _, ctx, (page,) = case_with(store, "Special dividend of HK$5.00 per share\nFinal dividend of HK$0.50 per share", goal="equity")
    give = lambda item, value, quote: save(ctx, page, question_id="EQ-4", item=item, value=value, quote=quote, currency="HKD", scale="one")  # noqa: E731
    assert "special_dividend_per_share" in give("dividend_per_share", "5.00", "Special dividend of HK$5.00 per share")["error"]
    assert "fact_id" in give("special_dividend_per_share", "5.00", "Special dividend of HK$5.00 per share") and "fact_id" in give("dividend_per_share", "0.50", "Final dividend of HK$0.50 per share")


# ------------------------------------------------------------------ C36, A18: what the company does
def test_the_sector_follows_what_the_company_does():
    for words in ("Online retail", "E-commerce retailer", "a chain of convenience stores", "operates department stores and an app"):
        assert is_in_sector(words, "retailer"), words
    for words in ("Software for retailers", "Retail banking", "online marketplace platform for retail", "biotech"):
        assert not is_in_sector(words, "retailer"), words
    for words in ("Power tools and outdoor power equipment", "Power banks", "Power semiconductors", "supplier of equipment to utilities", "data centre cooling equipment"):
        assert sector_key(words) is None, words
    for words in ("Data centres with 10-year contracts", "Electric utility", "a company that operates data centres and buys servers and equipment", "electricity distribution", "toll road concession"):
        assert sector_key(words) == "long_contract_infrastructure", words
    assert sector_key("restaurants") == "restaurants_supermarkets" and sector_key("property developer") == "property_developer"


# ------------------------------------------------------------------ P9: the price box
def test_the_shares_behind_a_us_receipt_are_read():
    for words, each in {"Each ADS represents eight ordinary shares.": "8", "ADSs, each representing 20 Class A ordinary shares": "20", "two ADSs represent one ordinary share": "0.5", "Every American depositary share (ADS) represents one-tenth of an ordinary share": "0.1"}.items():
        assert shares_per_receipt([words]) == each, words
    assert shares_per_receipt(["Each ADS represents eight ordinary shares.", "Each ADS represents four ordinary shares"]) is None and shares_per_receipt(["No receipts"]) is None


# ------------------------------------------------------------------ found in the real runs of 2 January 2027
def test_cents_dashes_and_quotes_about_something_else(store):
    from datetime import date
    from decimal import Decimal

    from app.data.quotes import about_something_else, in_cents, prints_nil
    from app.tools.base import call_tool

    from .conftest import make_case, make_questions
    from .fakes import make_context

    case = store.add_case(make_case(goal="equity", as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("equity"))
    page = "Income statement for the year ended 31 December 2025\n2025 2024\nDiluted earnings per share RMB48.18 cents RMB47.48 cents\nBasic earnings per share HK$1.25 HK$1.10\nImpairment losses – 22,934\nWritten off 5,120 –"
    document = store.add_document(case.id, title="Annual report 2025", kind="filing", document_type="annual_report", tier="A", content=b"x", pages=[{"text": page}], published_on=date(2026, 4, 1))
    place, ctx = store.pages(case.id, document.id)[0].id, make_context(store, case)
    question = store.questions(case.id)[0].id

    def save(**given):
        return call_tool(ctx, "financial", "save_fact", {"question_id": question, "page_id": place, "period_end": "2025-12-31", "period_start": "2025-01-01", **given})

    kept = lambda answer: next(fact for fact in store.facts(case.id) if fact.id == answer["fact_id"])  # noqa: E731
    row = "Diluted earnings per share RMB48.18 cents RMB47.48 cents"
    assert Decimal(kept(save(item="earnings_per_share", value="48.18", currency="RMB", quote=row)).value) == Decimal("0.4818")
    assert Decimal(kept(save(item="earnings_per_share", value="0.4818", currency="RMB", quote=row, text_value="in yuan")).value) == Decimal("0.4818")
    assert Decimal(kept(save(item="dividend_per_share", value="1.25", currency="HKD", quote="Basic earnings per share HK$1.25 HK$1.10")).value) == Decimal("1.25")
    assert kept(save(item="impairment_losses", value="–", currency="RMB", scale="thousand", quote="Impairment losses – 22,934")).value == "0"
    assert "error" in save(item="one_off_losses", value="0", currency="RMB", scale="thousand", quote="Written off 5,120 –")  # The dash stands under 2024
    assert in_cents("15.63", "Basic US15.63 cents US11.30 cents") and not in_cents("1.25", "Basic HK$1.25 (2024: 110 HK cents)")
    assert prints_nil("Convertible bonds (c) – 597,765", newer=True) and not prints_nil("Year-end 5,120 4,100", newer=True)
    lawsuit = "A class action lawsuit filed in February 2026 alleges that website tracking tools transferred consumer data abroad"
    assert about_something_else(lawsuit, "S&P has revised its rating outlook to positive and affirmed its 'BBB' issuer credit rating")
    assert not about_something_else(lawsuit, "The lawsuit, filed on 5 February 2026, says tracking tools sent data of consumers to the parent")
    assert not about_something_else("No winding-up petition was found against the company or its subsidiaries in either report", "The Group is in full compliance with its covenants")
    assert "something else" in save(item="lawsuit", text_value=lawsuit, quote="Impairment losses – 22,934")["error"]


def test_net_finance_costs_and_the_shareholders_part_of_profit_have_their_own_names(store):
    from datetime import date

    from app.tools.base import call_tool

    from .conftest import make_case, make_questions
    from .fakes import make_context

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    income = "For the year ended 31 December 2025\n2025 2024\nRMB'000 RMB'000\nNet finance costs 7 (99,824) (97,529)\nProfit attributable to equity holders of the Company 1,911,951 1,384,445"
    note = "An analysis of net finance costs is as follows:\n2025 2024\nRMB'000 RMB'000\nInterest expense on bank loans (34,158) (85,265)\nInterest on lease liabilities (7,897) (6,509)\nInterest income 19,547 32,000"

    def saved(pages, **given):
        document = store.add_document(case.id, title=f"Report {len(pages)}", kind="filing", document_type="annual_report", tier="A", content=str(pages).encode(), pages=[{"text": text} for text in pages], published_on=date(2026, 4, 1))
        places = store.pages(case.id, document.id)
        return places, call_tool(make_context(store, case), "financial", "save_fact", {"question_id": "LEN-2", "page_id": places[0].id, "period_start": "2025-01-01", "period_end": "2025-12-31", "currency": "RMB", "scale": "thousand", **given})

    row = dict(item="interest_expense", value="99,824", quote="Net finance costs 7 (99,824) (97,529)")
    places, answer = saved([income, note], **row)
    assert places[1].id in answer["error"]
    assert "fact_id" in saved([income], **row)[1]  # Only the net figure is printed, so it is better than none
    _, answer = saved([income, "Another page"], item="net_profit", value="1,911,951", quote="Profit attributable to equity holders of the Company 1,911,951 1,384,445")
    assert next(fact for fact in store.facts(case.id) if fact.id == answer["fact_id"]).item == "net_profit_attributable"


def test_a_beta_that_was_seen_but_not_saved_is_looked_at_again(store):
    from datetime import date

    from app.agents.checking import ask_for_key_figures, missing_rate_inputs
    from app.agents.research import _look_for_rates, seen_rates

    from .conftest import make_case, make_questions
    from .fakes import make_context

    case = store.add_case(make_case(goal="equity", as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("equity"))
    ctx = make_context(store, case)
    ctx.round = 2
    assert missing_rate_inputs(ctx) == ["beta", "risk_free_rate", "equity_risk_premium"]
    web = lambda title, text: store.add_document(case.id, title=title, kind="web_extract", document_type="web_page", tier="D", content=text.encode(), pages=[{"text": text}], published_on=None)  # noqa: E731
    web("Another Company Ltd (SEHK:9999) beta", "The beta (5 year) is 1.80.")
    mine = web(f"{case.company.legal_name} beta", "Its beta (5 year) is 0.60. View trends, charts and more.")
    page = store.pages(case.id, mine.id)[0]
    assert seen_rates(ctx, ["beta"]) == {"beta": (page.id, "beta (5 year) is 0.60")}
    _look_for_rates(ctx, missing_rate_inputs(ctx))
    assert ctx.assignments[0].researcher == "goal" and page.id in ctx.assignments[0].focus and "equity_risk_premium" in ctx.assignments[0].focus
    ask_for_key_figures(ctx)
    asked = " | ".join(gap.item for gap in store.gaps(case.id)).lower()
    assert "beta" in asked and "government yield" in asked and "premium" in asked  # Never left out in silence


def test_a_balance_sheet_with_a_notes_column_named_bonds_and_named_subtotals_is_read():
    from app.tools.statements import statement_figures

    head = "INTERIM CONDENSED\nCONSOLIDATED STATEMENT\nOF FINANCIAL POSITION\n30 June 2026\n30 June 31 December\nNotes 2026 2025\nRMB’000 RMB’000\n(Unaudited) (Audited)\n"
    assets = "NON-CURRENT ASSETS\nProperty, plant and equipment 1,690,000 1,759,000\nTotal non-current assets 1,690,000 1,759,000\nCURRENT ASSETS\nInventories 11 2,306,000 1,828,000\nCash and cash equivalents 15 3,449,000 3,457,000\nTotal current assets 5,755,000 5,285,000\n"
    owed = "CURRENT LIABILITIES\nInterest-bearing bank borrowings 19 520,000 840,000\nAcme Convertible Bonds 20 – 452,000\nTotal current liabilities 520,000 1,292,000\n"
    rest = "NON-CURRENT LIABILITIES\nInterest-bearing bank borrowings 19 116,000 256,000\nAcme Convertible Bonds 20 1,272,000 882,000\nTotal non-current liabilities 1,388,000 1,138,000\nEQUITY\nEquity component of convertible bonds 128,000 101,000\nReserves 5,409,000 4,513,000\nTotal equity 5,537,000 4,614,000\n"
    read = {(line.item, str(line.end)): int(line.amount) for line in statement_figures([("one", head + assets + owed), ("two", head + rest)])}
    assert read["total_assets", "2026-06-30"] == 7_445_000 and read["total_liabilities", "2026-06-30"] == 1_908_000
    assert read["short_term_debt", "2026-06-30"] == 520_000 and read["short_term_debt", "2025-12-31"] == 1_292_000  # The bond was repaid, so it is no longer counted
    assert read["long_term_debt", "2026-06-30"] == 1_388_000
