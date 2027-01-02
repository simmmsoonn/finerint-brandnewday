"""Mistakes found on 2 January 2027, when each of the three options was tried on the screen with real companies."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from app.agents.crucial import fetch_price
from app.agents.intake import ASSUMPTIONS, _look_in_the_group, _said_once
from app.agents.scope import in_scope
from app.data.net import QuotaUsed
from app.schemas import Company
from app.tools.own_site import find_website, own_reports
from app.tools.services import Wikidata

from .conftest import make_case
from .fakes import FakeEdgar, FakeSearch, make_context, web

LENOVO = Company(legal_name="Lenovo Group Limited", stock_code="0992.HK", listed_on_hkex=True, confirmed_by_user=True)
EXCHANGE = "Q496672"


class NoCredits(FakeSearch):
    def search(self, *_, **__):
        raise QuotaUsed("The web search has no credits left")


def claim(value, rank="normal", **qualifiers):
    return {"rank": rank, "mainsnak": {"datavalue": {"value": value}}, "qualifiers": {name: [{"datavalue": {"value": each}}] for name, each in qualifiers.items()}}


def wikidata(*items, status=200, seen=None):
    """Answers like www.wikidata.org: a search gives numbers, and a second question their claims."""
    entities = {f"Q{number}": {"claims": claims} for number, claims in enumerate(items, 1)}

    def answer(request):
        if seen is not None:
            seen.append(dict(request.url.params))
        if request.url.params["action"] == "query":
            return httpx.Response(status, json={"query": {"search": [{"title": name} for name in entities]}})
        return httpx.Response(200, json={"entities": entities})
    return Wikidata(httpx.Client(transport=httpx.MockTransport(answer)))


def listed(code, *sites):
    return {"P414": [claim({"id": EXCHANGE}, P249=code)], "P856": list(sites)}


def test_without_search_credits_the_website_comes_from_wikidata(store):
    seen = []
    other, right = listed("2038", claim("https://www.other.com/")), listed("992", claim("https://old.example.com/", "deprecated"), claim("https://www.lenovo.com/cn", P582="2020"), claim("https://www.lenovo.com"))
    ctx = make_context(store, store.add_case(make_case(company=LENOVO)), search=NoCredits(), wikidata=wikidata(other, right, seen=seen))
    assert find_website(ctx) == "www.lenovo.com"
    assert seen[0]["srsearch"] == f"haswbstatement:P414={EXCHANGE} Lenovo"  # Only the company's name is sent


@pytest.mark.parametrize("items", [
    [listed("0993", claim("https://www.lenovo.com"))],  # Another company's code
    [{"P414": [claim({"id": "Q13677"}, P249="992")], "P856": [claim("https://www.lenovo.com")]}],  # Another exchange
    [listed("0992", claim("https://www.hkexnews.hk/lenovo"))],  # A site that may not be read
    [listed("0992", claim("https://www.someone-else.com"))],  # A site that isn't the company's: anyone can edit Wikidata
    [listed("0992")],
    [],
])
def test_a_wikidata_match_needs_the_code_and_the_companys_own_site(store, items):
    ctx = make_context(store, store.add_case(make_case(company=LENOVO)), search=NoCredits(), wikidata=wikidata(*items), web=web({"https://www.someone-else.com/": httpx.Response(200, html="<title>Someone else</title>")}))
    assert find_website(ctx) is None


def test_a_wikidata_that_fails_stops_nothing(store):
    page = httpx.Response(200, html="<title>Lenovo Group Limited</title>")
    ctx = make_context(store, store.add_case(make_case(company=LENOVO)), search=NoCredits(), wikidata=wikidata(status=429), web=web({"https://www.lenovo.com/": page}))
    assert find_website(ctx) == "www.lenovo.com"  # The address that it would choose itself, and whose front page carries its name


def test_wikidata_finds_a_company_by_its_lei():
    lei = "254900VUZRGD5U73RE46"
    assert wikidata({"P1278": [claim(lei)], "P856": [claim("https://www.lenovo.com")]}).websites("Lenovo Group Limited", None, lei) == ["https://www.lenovo.com"]
    assert wikidata({"P1278": [claim("5493000000000000CLP0")], "P856": [claim("http://www.colonialprop.com/")]}).websites("CLP Holdings Limited", "0002.HK", lei) == []


PARENT = Company(legal_name="Prenetics Global Ltd", cik="1876431", place_of_registration="Cayman Islands", scope_evidence="Files with the SEC as CIK 1876431 (Nasdaq)")
LIST = b"<html><body><p>Subsidiaries of Prenetics Global Limited</p><table><tr><td>Prenetics Asia Limited</td><td>British Virgin Islands</td></tr><tr><td>%s</td><td>%s</td></tr></table></body></html>"


def group(store, name=b"Prenetics Limited", place=b"Hong Kong", filed="2021-11-09", goal="startup", typed="Prenetics Limited"):
    hit = {"accession": "0001104659-21-136233", "file": "ex21-1.htm", "form": "F-4", "filed": filed, "file_type": "EX-21.1", "period": None, "description": ""}
    case = store.add_case(make_case(goal, company=Company(legal_name=typed), as_of=date(2021, 12, 31)))
    store.update_case(case.id, company_matches=[PARENT], assumptions=["No public record has exactly this name. The closest is Prenetics Global Ltd. Confirm which company you mean.", "The valuation isn't known."])
    ctx = make_context(store, store.get_case(case.id), edgar=FakeEdgar(hits=[hit], files={"ex21-1.htm": LIST % (name, place)}))
    _look_in_the_group(ctx)
    return ctx.case


def test_the_parents_list_of_subsidiaries_proves_a_hong_kong_start_up(store):
    case = group(store)
    assert in_scope(case.company) and case.company.legal_name == "Prenetics Limited" and case.company.cik == "1876431"
    assert "list of subsidiaries that it filed with the SEC on 2021-11-09" in case.company.scope_evidence and not case.company.confirmed_by_user
    assert not any("No public record" in text for text in case.assumptions) and any("figures are those of its group" in text for text in case.assumptions)


@pytest.mark.parametrize("changes", [{"place": b"Taiwan"}, {"name": b"Prenetics Limited Taiwan Branch"}, {"filed": "2022-03-01"}, {"goal": "lender"}, {"typed": "Harbour Robots Limited"}])
def test_nothing_else_makes_a_start_up_a_hong_kong_company(store, changes):
    assert not in_scope(group(store, **changes).company)


def test_an_unknown_answer_is_stated_once():
    """The start-up's plan said five things twice, once in the agent's own words."""
    code = list(ASSUMPTIONS["startup"].values())
    agent = ["The stage of the funding round is not known.", "The proposed raise amount is not known.", "The valuation is not known.", "No must-have conditions were given by the user."]
    new = ["The Hong Kong listing check could not be completed because the search service has no credits.", "No pitch materials were uploaded, so no founder claims are available to verify against documents."]
    assert _said_once([*code, *agent, *new], code) == [*code, *new]
    lender = list(ASSUMPTIONS["lender"].values())
    assert _said_once([*lender, "The facility type isn't known, so a general loan is assumed given the HKD 800 million amount."], lender) == lender  # And nothing that code says is lost


def investor_site(store, **pages):
    company = Company(legal_name="Xiaomi Corporation", stock_code="1810.HK", website="www.mi.com", listed_on_hkex=True, confirmed_by_user=True)
    return own_reports(make_context(store, store.add_case(make_case(company=company)), search=NoCredits(), web=web({"https://www.mi.com": httpx.Response(200, html="<a href='/phones'>Phones</a>"), **pages})))


def test_reports_are_found_on_an_investor_site_that_the_main_site_does_not_link_to(store):
    site = "https://ir.mi.com"
    front = "<a href='/financial-information/annual-interim-reports'>Annual &amp; Interim Reports</a>"
    tabs = "<a href='?year=2026'>2026</a><a href='?year=2025'>2025</a>"
    page = f"{site}/financial-information/annual-interim-reports"
    found = investor_site(store, **{site: httpx.Response(200, html=front), page: httpx.Response(200, html=f"{tabs}<p><a href='/static-files/b903a881'>2026 Interim Report</a></p>"), f"{page}?year=2026": httpx.Response(200, html=tabs),
                                    f"{page}?year=2025": httpx.Response(200, html=f"{tabs}<p><a href='https://files.example.com/Xiaomi%202025%20AR_EN.pdf'>2025 Annual Report</a></p>")})
    assert [(kind, year, address) for kind, year, address, _ in found] == [("annual", 2025, "https://files.example.com/Xiaomi%202025%20AR_EN.pdf"), ("interim", 2026, f"{site}/static-files/b903a881")]
    assert investor_site(store) == []  # None of the usual addresses exists


def test_a_price_that_was_found_is_not_called_unknown(store):
    case = store.add_case(make_case("equity", company=LENOVO))
    store.update_case(case.id, assumptions=list(ASSUMPTIONS["equity"].values()))

    class Market:
        ready = staticmethod(lambda: True)
        closing_price = staticmethod(lambda *_: SimpleNamespace(price="10.5", currency="HKD", day=date(2026, 12, 29), source="Yahoo Finance"))
    ctx = make_context(store, store.get_case(case.id), market=Market())
    fetch_price(ctx)
    assert ctx.case.intake.share_price == "10.5" and not any("share price" in text for text in ctx.case.assumptions) and len(ctx.case.assumptions) == len(ASSUMPTIONS["equity"]) - 1
