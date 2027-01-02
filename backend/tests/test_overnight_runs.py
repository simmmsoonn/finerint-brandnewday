"""What the real runs on a large and a mid-size company showed."""
from datetime import date
from decimal import Decimal

import pytest

from app.agents.completing import _falls_due, by_code, same_event
from app.data.quotes import years_ahead
from app.rules.figures import Fig, Figures
from app.rules.lender import total_borrowings
from app.schemas import Sentence
from app.tools.base import call_tool
from app.tools.statements import inside_borrowings

from .builders import fact
from .conftest import make_case, make_questions
from .fakes import make_context

NOTE = "14 BORROWINGS\n2026 2025\nUS$’000 US$’000\nCurrent liabilities\nShort-term loans (a) 300 200\nConvertible bonds (c) – 500\n300 700\nNon-current liabilities\nNotes (b) 2,000 2,000\nConvertible bonds (c) 3,000 1,000\n5,000 3,000"


def test_the_note_proves_whether_the_borrowings_line_holds_the_bonds():
    assert inside_borrowings([NOTE], {Decimal(5000), Decimal(300)}) == {"convertible_bonds"}
    apart = "NON-CURRENT LIABILITIES\nInterest-bearing bank borrowings 19 116 256\nConvertible bonds 20 1,272 882\nTotal non-current liabilities 1,388 1,138"
    assert inside_borrowings([apart], {Decimal(116), Decimal(256)}) == set()


def test_bonds_inside_the_borrowings_line_are_never_added_again():
    figures = Figures.of({"short_term_debt": "300", "short_term_borrowings": "300", "long_term_debt": "5000", "long_term_borrowings": "5000", "total_debt_reported": "5300",
                          "convertible_bonds_current": "500", "convertible_bonds_noncurrent": "3000"})
    assert total_borrowings(figures)[2].value == 8800  # Without proof the larger figure stays, and the note says why
    figures.inside = frozenset({"convertible_bonds_current", "convertible_bonds_noncurrent"})
    assert total_borrowings(figures)[2].value == 5300


@pytest.mark.parametrize("row, years", [("Within 1 year 344,636 878,443", (0, 1)), ("Over 1 to 2 years 2,459,888 2,407,514", (1, 2)), ("Over 2 to 5 years 896,369 895,922", (2, 5)), ("Over 5 years 2,061,523 559,159", (5, None)),
                                        ("In the second year 100 200", (1, 2)), ("In the third to fifth years, inclusive 100 200", (2, 5)), ("More than one year, but not exceeding two years 100 200", (1, 2)),
                                        ("After one year but within two years 1,000 2,000", (1, 2)), ("Beyond five years – 3,000", (5, None)), ("For the year ended 31 December 100 200", None), ("Trade payables 100 200", None)])
def test_which_years_a_repayment_row_covers(row, years):
    assert years_ahead(row) == years


def test_each_repayment_row_gets_the_end_of_its_own_year(store):
    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    rows = "At 30 September 2026 and 31 March 2026 the borrowings were repayable as follows:\n30 September 31 March\n2026 2026\nUS$’000 US$’000\nWithin 1 year 344,636 878,443\nOver 1 to 2 years 2,459,888 2,407,514\nOver 2 to 5 years 896,369 895,922"
    document = store.add_document(case.id, title="Interim report", kind="filing", document_type="interim_results", tier="A", content=b"x", pages=[{"text": rows}], published_on=date(2026, 12, 2))
    page = store.pages(case.id, document.id)[0]
    save = lambda value, quote: call_tool(make_context(store, case), "financial", "save_fact", {"question_id": "LEN-3", "page_id": page.id, "item": "debt_due_by_year", "period_end": "2026-09-30", "currency": "USD", "scale": "thousand", "value": value, "quote": quote})  # noqa: E731
    save("344,636", "Within 1 year 344,636 878,443")
    save("2,459,888", "Over 1 to 2 years 2,459,888 2,407,514")
    assert [fact.period_end for fact in store.facts(case.id)] == [date(2027, 9, 30), date(2028, 9, 30)]
    assert "several years" in save("896,369", "Over 2 to 5 years 896,369 895,922")["error"]


def _row(text, **cells):
    return Sentence(id="sent_x", text=text, kind="fact", fact_ids=["fact_1"], cells=cells)


def test_one_event_is_listed_once_in_a_table():
    first = _row("In its update dated 23 October 2026, Acme reported core brand retail sell-through down by a mid-single-digit rate, retail discounts at 25%-30% and inventory turnover at 4.5-5 months, while Beta grew mid single digit.", Date="23 October 2026")
    again = _row("That same update put retail discounts at 25%-30% and inventory turnover at 4.5-5 months, while Beta sell-through grew mid single digit.", Date="23 October 2026")
    later = _row("In its update dated 20 January 2027, Acme reported core brand retail sell-through down by a mid-single-digit rate, retail discounts at 25%-30% and inventory turnover at 4.5-5 months.", Date="20 January 2027")
    other = _row("Acme declared an interim dividend of HK18.0 cents a share with a scrip option, lifting the payout ratio to 53.8%.", Date="23 October 2026")
    assert same_event(again, first) and not same_event(later, first) and not same_event(other, first)


def test_a_bond_falls_due_on_its_own_day_not_on_the_day_of_the_accounts(store):
    from .test_overnight_report import keep

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    page = store.pages(case.id, store.add_document(case.id, title="Report", kind="filing", document_type="annual_report", tier="A", content=b"y", pages=[{"text": "The 2028 bonds of US$2,000 million are due January 8, 2028."}]).id)[0].id
    fact = keep(store, case, page, "bonds_due", "The 2028 bonds of US$2,000 million are due January 8, 2028.", text_value="The 2028 bonds of US$2,000 million are due 8 January 2028.", period_end=date(2026, 9, 30))
    assert _falls_due(fact, date(2027, 1, 2), 36) == "By 8 January 2028"


def test_a_result_that_waits_for_information_never_has_high_confidence(monkeypatch):
    from . import test_share_currency as made

    answered = [question.model_copy(update={"status": "verified"}) for question in make_questions("equity")]
    monkeypatch.setattr(made, "make_questions", lambda goal: answered)
    waiting, whole = made.share("RMB"), made.share("RMB", ("HKD/RMB", "0.90"))
    assert waiting.allowed.missing_information and waiting.inputs.confidence == "medium" and "missing information" in waiting.inputs.confidence_reason
    assert not whole.allowed.missing_information and "missing information" not in whole.inputs.confidence_reason


def test_a_row_about_nothing_isnt_an_event_and_a_price_isnt_a_risk():
    from app.agents.writing import _no_event, _no_risk
    from app.schemas import Ratio

    assert _no_event(_row("The page does not say whether the full-year results have been published.", Date="No date known"))
    assert not _no_event(_row("The company doesn't say why its chief executive left on 3 May 2026.", Date="3 May 2026"))
    assert not _no_event(_row("The chief executive left.", Date="No date known"))
    ratio = lambda name, level: Ratio(id=name, code=name, name=name, display="1", formula="-", level=level, result="ok")  # noqa: E731
    ratios = {"DCF": ratio("DCF", None), "E1": ratio("E1", "warning")}
    row = lambda *names: Sentence(id="sent_x", text="A ratio.", kind="fact", ratio_ids=list(names))  # noqa: E731
    assert _no_risk(row("DCF"), ratios) and not _no_risk(row("DCF", "E1"), ratios) and not _no_risk(_row("A fact."), ratios)


def test_a_proven_claim_shows_the_words_of_its_evidence(store):
    from .test_overnight_report import keep, page_of

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    page = page_of(store, case, "All the borrowings of the Group are unsecured.")
    fact = keep(store, case, page, "security_given", "All the borrowings of the Group are unsecured.", text_value="All the Group's borrowings are unsecured")
    told = call_tool(make_context(store, case), "goal", "save_claim", {"question_id": "LEN-3", "page_id": page, "text": "All borrowings are unsecured", "quote": "All the borrowings of the Group are unsecured.", "label": "proven", "evidence_fact_ids": [fact.id]})
    assert "claim_id" in told, told
    assert next(iter(store.claims(case.id))).reason == "All the Group's borrowings are unsecured"


@pytest.mark.parametrize("row, counts", [("Depreciation of property, plant and equipment", True), ("Depreciation of assets held under finance leases", True), ("Depreciation charge of right-of-use assets", True), ("Amortisation of capitalised development costs", True),
                                         ("Amortisation of intangible assets", True), ("Depreciation and amortisation", True), ("Amortisation of bank charges on syndicated loans", False), ("Amortisation of loan arrangement fees", False),
                                         ("Amortization of debt issuance costs", False), ("Amortisation of deferred income", False), ("Amortisation of government grants", False)])
def test_writing_off_the_costs_of_a_loan_isnt_depreciation(row, counts):
    from app.tools.statements import _WRITTEN_OFF

    assert bool(_WRITTEN_OFF.fullmatch(row)) is counts


def test_one_row_never_stands_in_for_the_whole_figure(store):
    from app.agents.checking import possible_differences
    from app.rules.figures import SourceInfo, build_history

    from .test_overnight_report import keep, page_of

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    page = page_of(store, case, "Write-off of plant 530\nWrite-off of software 27,786")
    span = {"scale": "thousand", "currency": "USD", "unit": "currency", "period_start": date(2025, 4, 1), "period_end": date(2026, 3, 31)}
    parts = [{"label": "Plant", "value": "530", "page_id": page, "quote": "Write-off of plant 530"}, {"label": "Software", "value": "27786", "page_id": page, "quote": "Write-off of software 27,786"}]
    keep(store, case, page, "impairment_losses", "Write-off of plant 530", value="530", **span)
    keep(store, case, page, "impairment_losses", "Write-off of plant 530\nWrite-off of software 27,786", value="28316", parts=parts, **span)
    assert possible_differences(make_context(store, case)) == []
    facts = store.facts(case.id)
    history = build_history(facts, {fact.id: SourceInfo("A") for fact in facts}, case.company.legal_name)
    used = {name for (item, _), name in history.chosen.items() if item == "impairment_losses"}
    assert used <= {facts[1].id} and history.current.get("impairment_losses").facts == (facts[1].id,)


INCOME = """CONSOLIDATED STATEMENT OF PROFIT OR LOSS
For the year ended 31 December 2025
2025 2024
Notes US$’000 US$’000
Revenue 7 15,259,521 14,621,567
Cost of sales (8,997,443) (8,723,164)
Gross profit 6,262,078 5,898,403
Interest income 8 63,032 72,295
{extra}Finance costs 9 (96,633) (126,165)
Profit before taxation 1,302,482 1,216,394
Taxation charge 10 (104,207) (94,665)
Profit for the year 1,198,275 1,121,729"""


def _operating_profit(extra=""):
    from app.tools.statements import statement_figures

    return {line.end.year: line for line in statement_figures([("page_1", INCOME.format(extra=extra))]) if line.item == "operating_profit"}


def test_operating_profit_is_worked_out_if_the_accounts_print_none():
    made = _operating_profit()
    assert (made[2025].amount, made[2024].amount) == (1336083, 1270264) and made[2025].worked_out  # The company's own text says an EBIT of 1,336 and 1,270 million
    assert _operating_profit("Share of results of associates 1,000 2,000\n")[2025].amount == 1335083
    assert _operating_profit("Share of losses of joint ventures (1,000) (2,000)\n")[2025].amount == 1337083
    printed = _operating_profit("Operating profit 1,400,000 1,300,000\n")
    assert printed[2025].amount == 1400000 and not printed[2025].worked_out


def _keep_profit(store, case, page, value, text=None, saved_by="financial"):
    return store.add_fact(case.id, question_id="LEN-2", company=case.company.legal_name, scope="group", item="operating_profit", page_id=page, quote="Profit before tax 900", value=value, text_value=text, saved_by=saved_by,
                          scale="million", currency="USD", unit="currency", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31))


def test_the_companys_own_operating_profit_beats_the_one_that_code_worked_out(store):
    from app.agents.checking import possible_differences
    from app.rules.figures import WORKED_OUT, SourceInfo, build_history

    from .test_overnight_report import page_of

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    page = page_of(store, case, "Profit before tax 900")
    made = _keep_profit(store, case, page, "1000", f"{WORKED_OUT}: profit before tax 900 + finance costs 100", "code")
    use = lambda: build_history(store.facts(case.id), {fact.id: SourceInfo("A") for fact in store.facts(case.id)}, case.company.legal_name).current.get("operating_profit")  # noqa: E731
    assert use().facts == (made.id,) and any("worked it out" in note for note in use().notes)
    own = _keep_profit(store, case, page, "950")
    assert use().facts == (own.id,) and possible_differences(make_context(store, case)) == []


def test_interest_income_is_never_taken_off_twice():
    from dataclasses import replace

    from app.rules.lender import clean_base

    figures = Figures.of({"operating_profit": "1000", "depreciation_amortisation": "200", "interest_income": "60"})
    assert clean_base(figures).ebitda.value == 1140
    figures.values["operating_profit"] = replace(figures.values["operating_profit"], notes=("Operating profit isn't printed, so code worked it out from the profit before tax",))
    assert clean_base(figures).ebitda.value == 1200


def _with_leases(**changes):
    from app.rules.figures import History

    figures = Figures.of({"short_term_borrowings": "961036", "long_term_borrowings": "595000", "lease_liabilities_due_12m": "100595", "lease_liabilities_noncurrent": "68110",
                          "short_term_debt": "1061631", "principal_due_12m": "1061631", "total_debt_reported": "1724741", **changes})
    History(figures).leases_apart()
    return {name: figures.get(name).value for name in ("short_term_debt", "principal_due_12m", "total_debt_reported")}


def test_leases_inside_the_companys_debt_total_are_counted_once():
    assert _with_leases() == {"short_term_debt": 961036, "principal_due_12m": 961036, "total_debt_reported": 1556036}
    # A total that the parts don't prove stays as it is
    assert _with_leases(short_term_debt="961036", principal_due_12m="961036", total_debt_reported="1900000") == {"short_term_debt": 961036, "principal_due_12m": 961036, "total_debt_reported": 1900000}


def test_a_repayment_row_with_a_wrong_later_date_gets_the_right_one():
    from types import SimpleNamespace

    from app.tools.records import _due_year

    row = "Between one and two years 351,049 427,888"
    give = lambda end, value="351,049", quote=row: _due_year(SimpleNamespace(quote=quote, period_end=end), value, date(2027, 1, 2))  # noqa: E731
    assert give(date(2027, 9, 30)) == give(date(2028, 9, 30)) == give(date(2026, 9, 30)) == date(2028, 9, 30)
    # A year that ended in December 2025, checked in January 2027. Its report came out in March 2026, so December 2027 is right
    last = lambda end: _due_year(SimpleNamespace(quote=row, period_end=end), "351,049", date(2027, 1, 2), date(2026, 3, 30))  # noqa: E731
    assert last(date(2027, 12, 31)) == last(date(2026, 12, 31).replace(year=2025)) == date(2027, 12, 31)
    assert give(date(2028, 3, 31), "427,888") == date(2028, 3, 31)  # Last year's column counts from an older balance sheet
    assert give(date(2029, 12, 31), "1,200", "2029 1,200") == date(2029, 12, 31)


def test_what_the_user_typed_in_is_never_missing(store):
    case = store.add_case(make_case(intake={"amount": "20000000", "currency": "HKD", "tenor_months": 24}))
    store.set_questions(case.id, make_questions("lender"))
    gap = lambda item: call_tool(make_context(store, case), "goal", "report_gap", {"question_id": "LEN-1", "item": item, "tried": ["The form"], "request": "Send the form"})  # noqa: E731
    assert "isn't missing" in gap("new_loan_amount")["error"]
    assert "gap_id" in gap("new_loan_rate")


def test_one_ratio_has_one_row_in_the_main_risks():
    from app.agents.completing import _names_it
    from app.schemas import Ratio

    ratio = Ratio(id="r1", code="L1", name="Debt service cover", display="0.23x", formula="-", level="high", result="ok")
    assert _names_it(ratio, [_row("Debt service cover was an estimated 0.23x in the last 12 months.")])
    assert not _names_it(ratio, [_row("Debt service cover was 10.23x."), _row("It was 0.23x.")])


def test_an_unchecked_beta_is_named_and_never_used():
    from types import SimpleNamespace

    from app.rules.engine import _unchecked_rate

    from .builders import document, fact

    case = make_case(goal="equity")
    found = [fact(item, value, case=case, page="page_W", unit="ratio", currency=None, scale="one") for item, value in (("beta", "1.701"), ("risk_free_rate", "0.0521"), ("equity_risk_premium", "0.0419"))]
    told = lambda facts, tier="D": _unchecked_rate(SimpleNamespace(facts=facts, documents={"page_W": document(tier, "web_page", date(2027, 1, 1))}))  # noqa: E731
    assert "beta (1.701)" in told(found) and "about 12.3% a year" in told(found)
    assert "about" not in told(found[:1]) and told(found[1:]) is None and told(found, "B") is None


@pytest.mark.parametrize(("page", "count"), [
    ("7. EARNINGS PER SHARE\n2026 2025\nUS$’000 US$’000\nProfit for the period 108,681 98,265\n’000 ’000\nNumber of shares:\nNumber of ordinary shares for the purpose of calculating\nbasic earnings per share 2,852,822 2,852,822", 2852822000),
    ("Share Capital\n2025 2024 2025 2024\nNumber of shares Number of shares US$’000 US$’000\nIssued and fully paid:\nAt the end of the year 829,209,941 832,304,941 691,887 689,684", 829209941),
    ("Share capital\nUS$’000 ’000\nIssued and fully paid:\nAt the end of the year 3,654,000 2,852,822", 3654000),
    ("Options\nNumber of shares ’000\nGranted 500\nAt the end of the year, the total number of issued shares was 412,345,678 Shares.", 412345678),
    ("(in thousands, except shares)\nThe total number of issued shares was 412,345,678.", 412345678)])
def test_a_share_count_in_thousands_is_read_as_such(page, count):
    from app.agents.crucial import _CAPITAL_NOTE, _WHOLE, _whole_count

    match = _CAPITAL_NOTE.search(page) or _WHOLE.search(page)
    assert _whole_count(page, match, next(number for number in match.groups() if number)) == count


def _own_report(store, case, pages):
    """A report of the company with these pages, in the test store."""
    from .test_overnight_report import page_of

    return [page_of(store, case, page) for page in pages]


def test_one_figure_that_cant_be_saved_never_costs_the_others(store, monkeypatch):
    from app.agents import research

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    page = _own_report(store, case, [INCOME.format(extra="Share of losses of joint ventures (1,000) (2,000)\n")])[0]
    monkeypatch.setattr(research, "_own_documents", lambda ctx: {store.page(case.id, page).document_id: [(page, store.page(case.id, page).text)]})
    assert research.fill_statements(make_context(store, case)) > 0
    made = {(fact.item, fact.period_end.year): fact for fact in store.facts(case.id)}
    profit = made["operating_profit", 2025]  # A cost in brackets made the whole report unsaved in a live run
    assert [part.value for part in profit.parts] == ["1302482", "96633", "63032", "-1000"] and profit.value == "1337083"
    assert ("revenue", 2025) in made

    other = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(other.id, make_questions("lender"))
    page = _own_report(store, other, [INCOME.format(extra="")])[0]
    monkeypatch.setattr(research, "_own_documents", lambda ctx: {store.page(other.id, page).document_id: [(page, store.page(other.id, page).text)]})
    kept = store.add_fact
    def refuses(case_id, **fields):
        if fields["item"] == "operating_profit":
            raise ValueError("refused")
        return kept(case_id, **fields)
    monkeypatch.setattr(store, "add_fact", refuses)
    assert research.fill_statements(make_context(store, other)) > 0 and "revenue" in {fact.item for fact in store.facts(other.id)}


def test_debt_that_falls_due_later_is_no_forecast(store):
    from app.agents.deciding import gather
    from app.rules.engine import gather_history

    from .test_overnight_report import page_of

    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    page = page_of(store, case, "Borrowings 1,000,000\nOver 1 to 2 years 351,049 427,888")
    _save = lambda **fields: call_tool(make_context(store, case), "financial", "save_fact", {"question_id": "LEN-3", "currency": "HKD", "scale": "thousand", "page_id": page, **fields})  # noqa: E731
    assert "fact_id" in _save(item="long_term_borrowings", value="1,000,000", period_end="2026-09-30", quote="Borrowings 1,000,000")
    assert "fact_id" in _save(item="debt_due_by_year", value="351,049", period_end="2028-09-30", quote="Over 1 to 2 years 351,049 427,888")
    assert next(fact for fact in store.facts(case.id) if fact.item == "debt_due_by_year").basis == "actual"
    history = gather_history(gather(store, case.id))
    assert [due.value for due in history.schedule.values()] == [351049000]


def test_the_year_of_a_repayment_counts_from_the_balance_sheet_that_is_used():
    from types import SimpleNamespace

    from app.rules.figures import _debt_schedule

    due = fact("debt_due_by_year", "500", case=make_case(as_of=date(2027, 1, 2)), end=date(2028, 9, 30))
    history = SimpleNamespace(schedule={})
    _debt_schedule(history, [due], due.currency, date(2026, 9, 30))
    assert list(history.schedule) == [2]


@pytest.mark.parametrize(("quote", "ends"), [
    ("Revolving loan facility July 4, 2022 2,000 5 years – –", date(2027, 7, 4)), ("Revolving loan facility 3 August 2026 2,000 3 years – –", date(2029, 8, 3)),
    ("An undrawn line of 2,000 expires on 31 March 2027", date(2027, 3, 28)), ("Undrawn committed facilities 2,000", None), ("At 30 September 2026, undrawn committed lines were 2,000", None)])
def test_a_bank_line_about_to_end_is_no_cash_for_the_year(store, quote, ends):
    from app.tools.records import _line_ends

    from .test_overnight_report import page_of

    assert _line_ends(quote, "2000") == ends
    case = store.add_case(make_case(as_of=date(2027, 1, 2)))
    store.set_questions(case.id, make_questions("lender"))
    answer = call_tool(make_context(store, case), "financial", "save_fact", {"question_id": "LEN-4", "item": "undrawn_committed_lines", "value": "2,000", "currency": "USD", "scale": "million", "period_end": "2026-09-30", "page_id": page_of(store, case, quote), "quote": quote})
    assert ("within 12 months" in answer.get("error", "")) is bool(ends and ends < date(2027, 10, 1))


def test_two_figures_whose_difference_is_explained_are_no_risk():
    from types import SimpleNamespace

    from app.agents.writing import _no_risk

    row = by_code("Two figures differ, and the reason is known.", conflicts=["c1"], cells={"Likelihood": "High"})
    assert _no_risk(row, {}, {"c1": SimpleNamespace(state="explained")}) and not _no_risk(row, {}, {"c1": SimpleNamespace(state="open")})


def test_only_debt_without_a_known_year_needs_a_repayment_list():
    from types import SimpleNamespace

    from app.rules.loans import repayment_plans

    base = SimpleNamespace(cash=Fig(Decimal(6000 * 10**6)), principal=Fig(Decimal(345 * 10**6)), borrowings=Fig(Decimal(5762 * 10**6)))
    def asked(schedule):
        return [line for line in repayment_plans(base, Fig(Decimal(1000 * 10**6)), Decimal(900 * 10**6), {year: Fig(Decimal(value * 10**6)) for year, value in schedule.items()}, date(2026, 9, 30), 3, "USD") if "repayment list" in line]
    assert "USD 5,417.0 million" in asked({})[0] and "USD 2,957.0 million" in asked({2: 2460})[0]  # Only the part that is known comes off
    assert asked({2: 2460, 3: 896, 6: 2061}) == []
