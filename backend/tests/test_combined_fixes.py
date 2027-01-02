"""Where Hans's and Yohanes's fixes of 2 January 2027 meet. Each side has its own tests. These look at the two together."""
from datetime import date

import pytest
from app.agents.checking import deck_against_accounts
from app.agents.completing import _dated_notes, _falls_due, _still_due
from app.tools import call_tool
from app.tools.statements import lease_notes, statement_figures

from .builders import fact
from .conftest import make_case
from .test_overnight_analysis import add, started
from .test_yohanes_fixes import INCOME, SALES, tencent


def test_a_figure_that_doesnt_agree_is_never_listed_under_figures_that_agree(store):
    """Yohanes's short list for the cross-checker says that code found no difference. Our checks can mark a figure as wrong without a second figure of the same name."""
    from app.agents.checking import evidence_for, possible_differences
    ctx, case = tencent(store, INCOME, SALES)
    page = store.pages(case.id)[1]
    save = lambda item, value, **more: store.add_fact(case.id, question_id="EQ-1", company=case.company.legal_name, scope="group", item=item, value=value, unit="currency", currency="RMB", scale="million", period_start=date(2025, 1, 1), period_end=date(2025, 12, 31), quote="Revenues", saved_by="researcher_goal", page_id=page.id, **more)  # noqa: E731
    fine, wrong = save("operating_profit", "241562", status="checked"), save("net_profit", "229", status="disagrees", check="It is about 1,000 times less than in the other periods")
    given = evidence_for(ctx, possible_differences(ctx))
    shown = [fact for fact in given["facts"] if fact["fact_id"] == wrong.id]
    assert len(shown) == 1 and shown[0]["status"] == "doesn't agree" and "1,000 times" in shown[0]["check"]
    assert wrong.id not in str(given["figures_that_agree"]) and fine.id in str(given["figures_that_agree"])


def test_customers_advances_are_read_with_and_without_the_headings_of_a_balance_sheet():
    """Our reader adds up the current and the non-current part. Yohanes's start-ups print a short balance sheet without those headings. Both names hold the same amount, never twice."""
    head = "CONSOLIDATED STATEMENT OF FINANCIAL POSITION\nAs at 31 December 2025\n2025 2024\nHK$'000 HK$'000\n"
    short = head + "Total assets 90,000 80,000\nContract liabilities 8,135 7,054\nTotal liabilities 40,000 39,000"
    long = head + "Current liabilities\nContract liabilities 5,000 4,000\nTotal current liabilities 5,000 4,000\nNon-current liabilities\nContract liabilities 3,000 2,000\nTotal non-current liabilities 3,000 2,000"
    for page, wanted in ((short, 8135), (long, 8000)):
        found = [(line.item, int(line.amount)) for line in statement_figures([("p", page)]) if line.item.startswith("customer_") and line.end == date(2025, 12, 31)]
        assert sorted(found) == [("customer_advances", wanted), ("customer_prepayments", wanted)]


# ------------------------------------------------------------------ what the first real run of the combined code got wrong (2 January 2027)
@pytest.mark.parametrize("item, value, scale, quote, page, saved", [
    ("new_loan_amount", "10,000,000", "million", "Amount requested | HK$10,000,000", "Amount requested | HK$10,000,000\nYearly sales | HK$35 million", False),
    ("new_loan_amount", "10,000,000", "one", "Amount requested | HK$10,000,000", "Amount requested | HK$10,000,000\nYearly sales | HK$35 million", True),
    ("new_loan_amount", "10", "million", "Amount requested: HK$10 million", "Amount requested: HK$10 million", True),
    ("new_loan_amount", "10", "million", "Amount requested | 10.0", "Loan terms (HK$ million)\nAmount requested | 10.0", True),
    ("collateral_value", "25,000", "thousand", "Value of the property 25,000", "Value of the property 25,000", False),
    ("collateral_value", "25,000", "thousand", "Value of the property 25,000", "HK$'000\nValue of the property 25,000", True),
])
def test_an_amount_that_is_asked_for_keeps_the_unit_of_its_page(store, item, value, scale, quote, page, saved):
    _, ctx, page_id = started(store, page, document_type="loan_application", tier="D")
    answer = call_tool(ctx, "goal", "save_fact", dict(question_id="STA-1", item=item, value=value, currency="HKD", scale=scale, period_end="2026-12-31", page_id=page_id, quote=quote))
    assert ("fact_id" in answer) is saved, answer
    assert saved or "set scale to one" in answer["error"]


@pytest.mark.parametrize("text, due", [
    ("It issued an early redemption notice for its US$675 million 2.50% convertible bonds due 2029, and on 14 September 2026 announced the full conversion and cancellation of those bonds", []),
    ("The US$300 million notes due 2028 were redeemed in full on 3 May 2026.", []),
    ("The company had HK$500 million of bonds due May 2028. They were fully repaid in June 2026.", []),
    ("The US$300 million notes due 2028 have not been redeemed", ["2028"]),
    ("The US$300 million notes due 2028 may be redeemed in full before maturity", ["2028"]),
    ("US$100 million of the US$300 million notes due 2028 were redeemed in May 2026", ["2028"]),
    ("The US$300 million notes due 2028 were partly converted", ["2028"]),
    ("The US$200 million notes due 2027 were repaid in full in 2026. The US$600 million notes fall due on 27 January 2028.", ["27 January 2028"]),
    ("US$900 million 3.421% Notes due 2 November 2030", []),
    ("US$900 million Notes due 2 January 2030", ["2 January 2030"]),
    ("A HK$80 million loan matures in December 2029, for repayment of existing debts", ["December 2029"]),
    ("Bonds of US$50 million, due 2030", ["2030"]),
    ("Bonds of US$50 million, due 2025", []),
    ("The US$300 million notes due 2028 were fully redeemed on 3 May 2026.", []),
    ("The company completed the full redemption of its US$300 million notes due 2028.", []),
    ("The US$300 million notes due 27 January 2028 (the 2028 Notes) are no longer outstanding.", []),
    ("The HK$500M zero-coupon bonds mature on 6 February 2029", ["6 February 2029"]),
    ("It issued US$2bn of bonds due 2028", ["2028"]),
    ("The 2027 notes of US$200 million were repaid in full and the US$600 million notes fall due on 27 January 2028.", ["27 January 2028"]),
    ("US$600 million notes due January 2028 are outstanding. The 2026 notes were redeemed in full.", ["January 2028"]),
    ("US$100 million was repaid on the US$300 million loan due 2028.", ["2028"]),
    ("The company proposed a full redemption of its US$300 million notes due 2028.", ["2028"]),
    ("Half of the US$300 million notes due 2028 were cancelled.", ["2028"]),
    ("The US$300 million facility due 2028 replaced a loan that was repaid in full.", ["2028"]),
    ("Interest on the US$300 million notes due 2028 was repaid.", ["2028"]),
    ("The US$300 million notes due 2028 were cancelled, and US$50 million remains.", ["2028"]),
])
def test_only_a_debt_that_is_open_during_our_loan_is_a_risk(text, due):
    """If it isn't clear that the whole debt has ended, it still counts."""
    as_of, months = date(2027, 1, 2), 36
    assert _still_due(text, as_of, date(2030, 1, 2)) == due
    one = fact("bond_note", None, case=make_case(), text_value=text)
    assert bool(_dated_notes([one], one.company, as_of, months)) is bool(due)
    assert not due or _falls_due(one, as_of, months) == f"By {due[0]}"


def test_a_news_page_or_a_market_size_is_never_set_against_the_companys_sales(store):
    def differences(words, kind="upload", document_type="pitch_deck"):
        case, ctx, page = started(store, "Revenue 8,000")
        assert "fact_id" in call_tool(ctx, "goal", "save_fact", dict(question_id="STA-2", item="revenue", value="8000", currency="USD", scale="thousand", period_start="2025-01-01", period_end="2025-12-31", page_id=page, quote="Revenue 8,000"))
        store.add_fact(case.id, question_id="STA-2", company=case.company.legal_name, scope="group", item="sales_note", text_value=words, page_id=add(store, case, words, kind, document_type, "D"), quote=words, saved_by="researcher_goal")
        return len(deck_against_accounts(ctx))
    assert differences("Our sales were US$12 million in 2025") == 1
    assert differences("We are a market leader with sales of US$12 million in 2025") == 1
    assert differences("In the shoe industry, our sales reached US$12 million in 2025") == 1
    assert differences("Its sales were US$12 million in 2025", "web_extract", "news") == 0  # Somebody else says so, not the company's own paper
    assert differences("A tracker for 2025 puts the worldwide server market at US$122.6 billion, with the United States as the largest part of revenue") == 0
    assert differences("Our sales come from a US$9 billion industry in 2025") == 0


def test_the_lease_debt_of_an_interim_report_has_two_dates_in_one_year():
    balance = "CONSOLIDATED BALANCE SHEET\nSeptember 30, March 31,\n2026 2026\nUS$'000 US$'000\nTotal assets 76,480 60,100\nTotal liabilities 69,213 52,000\nTotal equity 7,267 8,100"
    note = "Reconciliation of financing liabilities\nSeptember 30, March 31,\n2026 2026\nUS$'000 US$'000\nShort-term loans \u2013 current 344,636 280,678\nLease liabilities \u2013 current 106,298 110,017\nLease liabilities \u2013 non-current 271,636 305,397"
    printed = statement_figures([("a", balance)])
    found = {(line.item, line.end): line.value for line in lease_notes([("b", note)], printed)}
    assert found == {("lease_liabilities_due_12m", date(2026, 9, 30)): "106,298", ("lease_liabilities_due_12m", date(2026, 3, 31)): "110,017",
                     ("lease_liabilities_noncurrent", date(2026, 9, 30)): "271,636", ("lease_liabilities_noncurrent", date(2026, 3, 31)): "305,397"}
    assert lease_notes([("b", note.replace("September 30", "December 31"))], printed) == []  # A date that the balance sheet doesn't have proves nothing
