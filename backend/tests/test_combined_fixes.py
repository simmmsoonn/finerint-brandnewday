"""Where Hans's and Yohanes's fixes of 2 January 2027 meet. Each side has its own tests. These look at the two together."""
from datetime import date

from app.tools.statements import statement_figures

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
