"""Hong Kong stock codes from OpenFIGI, for companies that neither our own list nor an SEC filing covers. The names and codes are real answers of the service."""
import json
import time
from datetime import date

import httpx
import pytest

from app.data.net import QuotaUsed, ServiceError
from app.schemas import Company
from app.tools import companies
from app.tools.companies import printed_as
from app.tools.openfigi import Listed, OpenFigi

from .conftest import register
from .fakes import FakeEdgar, FakeGleif
from .test_m4_api import make_client
from .test_web_app import look

POP = Company(legal_name="POP MART INTERNATIONAL GROUP LIMITED", lei="LEIP", place_of_registration="Cayman Islands", hong_kong_incorporated=False)
KEY = "secret-figi-key"


class FakeFigi:
    def __init__(self, *listed):
        self.listed, self.asked = list(listed), []

    def named(self, name):
        self.asked.append(name)
        return self.listed

    def coded(self, code):
        self.asked.append(code)
        return next((each for each in self.listed if each.code == code), None)


@pytest.fixture(autouse=True)
def a_short_list_of_our_own(monkeypatch):
    monkeypatch.setattr(companies, "own_list", lambda: [{"code": 700, "name": "Tencent Holdings Limited", "lei": "LEIT", "place": "Cayman Islands"}])


def service(reply, asked=None, key=KEY):
    def answer(request):
        if asked is not None:
            asked.append((request.url.path, json.loads(request.content), request.headers.get("X-OPENFIGI-APIKEY")))
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)
    return OpenFigi(httpx.Client(transport=httpx.MockTransport(answer)), key)


def row(ticker, name, kind="Common Stock", exchange="HK"):
    return {"ticker": ticker, "name": name, "securityType2": kind, "exchCode": exchange}


# ------------------------------------------------------------------ the service
def test_a_name_gives_the_hong_kong_dollar_code():
    asked = []
    figi = service({"data": [row("81810", "XIAOMI CORP-CLASS B"), row("1810", "XIAOMI CORP-CLASS B"), row("XIACF", "XIAOMI CORP-CLASS B", exchange="US"), row("12345", "XIAOMI CALL", "Warrant")]}, asked)
    assert figi.named("xiaomi") == [Listed("1810.HK", "XIAOMI CORP")]
    assert asked == [("/v3/search", {"query": "xiaomi", "exchCode": "HK", "securityType2": "Common Stock"}, KEY)]  # Nothing about the case or the person


def test_a_code_gives_the_name():
    asked = []
    assert service([{"data": [row("823", "LINK REIT", "REIT")]}], asked).coded("0823.HK") == Listed("0823.HK", "LINK REIT")
    assert asked[0][:2] == ("/v3/mapping", [{"idType": "TICKER", "idValue": "823", "exchCode": "HK", "marketSecDes": "Equity"}])
    assert service([{"warning": "No identifier found."}]).coded("8083.HK") is None
    assert service([{"data": [row("2800", "TRACKER FUND OF HONG KONG-B", "Mutual Fund")]}]).coded("2800.HK") is None  # A fund isn't a company


def test_it_works_without_a_key():
    asked = []
    service({"data": []}, asked, key="").named("pop mart")
    assert asked[0][2] is None


@pytest.mark.parametrize("raw, name", [("LAOPU GOLD CO L-H", "LAOPU GOLD CO"), ("HAIDILAO INTERNATIONAL HOLDI", "HAIDILAO INTERNATIONAL HOLDI"), ("GDS HOLDINGS LTD-CL A", "GDS HOLDINGS LTD"), ("TENCENT MUSIC ENT - CLASS A", "TENCENT MUSIC ENT"), ("HKT TRUST AND HKT LTD-SS", "HKT TRUST AND HKT LTD"), ("COCA-COLA CO", "COCA-COLA CO")])
def test_the_share_class_is_not_part_of_the_name(raw, name):
    assert service({"data": [row("1", raw)]}).named("any")[0].name == name


@pytest.mark.parametrize("reply, kind", [(httpx.Response(503), ServiceError), (httpx.Response(200, text="<html>"), ServiceError), (httpx.Response(200, json=[]), ServiceError), (httpx.Response(401), ServiceError), (httpx.Response(429, headers={"retry-after": "30"}), QuotaUsed)])
def test_a_failure_never_shows_the_key(reply, kind):
    with pytest.raises(kind) as failed:
        service(reply).named("pop mart")
    assert KEY not in str(failed.value)


def test_it_rests_after_too_many_requests():
    asked = []
    figi = service(httpx.Response(429, headers={"retry-after": "30"}), asked)
    for _ in range(3):
        with pytest.raises(QuotaUsed):
            figi.named("pop mart")
    assert len(asked) == 1


# ------------------------------------------------------------------ which company it is
@pytest.mark.parametrize("short, legal, yes", [
    ("POP MART INTERNATIONAL GROUP", "POP MART INTERNATIONAL GROUP LIMITED", True), ("LAOPU GOLD CO", "LAOPU GOLD CO., LTD.", True), ("HAIDILAO INTERNATIONAL HOLDI", "HAIDILAO INTERNATIONAL HOLDING LTD.", True),
    ("BOC HONG KONG HOLDINGS LTD", "BOC Hong Kong (Holdings) Limited", True), ("TENCENT HOLDINGS LTD", "Tencent Holdings Limited", True), ("CHINA CONSTRUCTION BANK", "China Construction Bank Corporation", True),
    ("TENCENT HOLDINGS LTD", "Tencent Limited", False), ("LAOPU GOLD CO", "Laopu Gold (BVI) Ltd.", False), ("XIAOMI CORP", "Xiaomi Technology Netherlands B.V", False), ("XIAOMI CORP", "Xiaomi Limited", False),
    ("CHINA CONSTRUCTION BANK", "China Construction Bank (Asia) Corporation Limited", False), ("HAIDILAO INTERNATIONAL HOLDI", "HAIDILAO INTERNATIONAL TREASURY PTE LTD", False), ("ANTA SPORTS", "Anta Sportswear Limited", False), ("ANTA", "Antarctica Limited", False), ("", "Anta Limited", False)])
def test_a_shortened_name_has_to_be_the_same_company(short, legal, yes):
    assert printed_as(short, legal) is yes


# ------------------------------------------------------------------ the lookup
def test_pop_mart_has_its_code(tmp_path):
    figi = FakeFigi(Listed("9992.HK", "POP MART INTERNATIONAL GROUP"))
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif([POP]), figi=figi) as client:
        found = look(client, register(client, "alice"), name="pop mart")
        assert len(found["matches"]) == 1 and found["problem"] is None
        match = found["matches"][0]
        assert match["proof"] == "Listed in Hong Kong as 9992. Found in OpenFIGI." and match["in_scope"] is True
        assert (match["company"]["legal_name"], match["company"]["stock_code"], match["company"]["lei"], match["company"]["place_of_registration"]) == (POP.legal_name, "9992.HK", "LEIP", "Cayman Islands")


def test_a_typed_code_finds_the_company(tmp_path):
    figi = FakeFigi(Listed("9992.HK", "POP MART INTERNATIONAL GROUP"))
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif([POP]), figi=figi) as client:
        alice = register(client, "alice")
        found = look(client, alice, stock_code="9992")
        assert [(each["company"]["legal_name"], each["company"]["stock_code"], each["company"]["lei"]) for each in found["matches"]] == [(POP.legal_name, "9992.HK", "LEIP")] and found["problem"] is None
        assert look(client, alice, stock_code="700")["matches"][0]["company"]["legal_name"] == "Tencent Holdings Limited" and "0700.HK" not in figi.asked  # Our own list already knows


def test_the_code_never_goes_to_a_subsidiary(tmp_path):
    bvi = Company(legal_name="Laopu Gold (BVI) Ltd.", lei="LEIB", place_of_registration="British Virgin Islands")
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif([bvi]), figi=FakeFigi(Listed("6181.HK", "LAOPU GOLD CO"))) as client:
        matches = look(client, register(client, "alice"), name="laopu gold")["matches"]
        assert [(each["company"]["legal_name"], each["company"]["stock_code"]) for each in matches] == [("LAOPU GOLD CO", "6181.HK")]


def test_another_name_in_gleif_counts_too():
    chinese = Company(legal_name="快手科技", lei="LEIK", place_of_registration="Cayman Islands")

    class Both(FakeGleif):
        def suggest(self, name):
            return [(chinese, [chinese.legal_name, "Kuaishou Technology"])]
        near_home = suggest
    found = companies.look_up(services(gleif=Both(), figi=FakeFigi(Listed("1024.HK", "KUAISHOU TECHNOLOGY"))), "kuaishou", None, date.today()).found
    assert [(each.company.legal_name, each.company.stock_code) for each in found] == [("快手科技", "1024.HK")]


def services(**given):
    from app.agents.context import Services
    return Services(**{**dict(edgar=FakeEdgar(), gleif=FakeGleif(), search=object(), web=object(), market=object(), models=object(), figi=FakeFigi()), **given})


def test_our_own_list_and_the_typed_words_win():
    # A wrong code for Tencent, and a company that doesn't fit the typed words
    figi = FakeFigi(Listed("9999.HK", "TENCENT HOLDINGS LTD"), Listed("0001.HK", "CK HUTCHISON HOLDINGS LTD"))
    found = companies.look_up(services(figi=figi), "tencent", None, date.today()).found
    assert [(each.company.legal_name, each.company.stock_code) for each in found] == [("Tencent Holdings Limited", "0700.HK")]


def test_without_openfigi_the_rest_still_answers():
    class Down(FakeFigi):
        def named(self, name):
            raise ServiceError("api.openfigi.com answered with HTTP 503")

    class Slow(FakeFigi):
        def named(self, name):
            time.sleep(3)
            return []
    down = companies.look_up(services(gleif=FakeGleif([POP]), figi=Down()), "pop mart", None, date.today())
    assert [each.company.lei for each in down.found] == ["LEIP"] and down.problems == ["OpenFIGI didn't answer"]
    started = time.monotonic()
    slow = companies.look_up(services(gleif=FakeGleif([POP]), figi=Slow()), "pop mart", None, date.today(), seconds=0.4)
    assert time.monotonic() - started < 2 and slow.found and slow.problems == ["OpenFIGI was too slow to answer"]


def test_if_gleif_is_slow_the_code_still_comes():
    class Slow(FakeGleif):
        def suggest(self, name):
            time.sleep(3)
            return []
        near_home = suggest
    late = companies.look_up(services(gleif=Slow(), figi=FakeFigi(Listed("9992.HK", "POP MART INTERNATIONAL GROUP"))), "pop mart", None, date.today(), seconds=0.4)
    assert [(each.company.legal_name, each.company.stock_code) for each in late.found] == [("POP MART INTERNATIONAL GROUP", "9992.HK")]


@pytest.mark.live
def test_live_openfigi_knows_pop_mart():
    figi = OpenFigi()
    assert Listed("9992.HK", "POP MART INTERNATIONAL GROUP") in figi.named("pop mart")
    assert figi.coded("1810.HK") == Listed("1810.HK", "XIAOMI CORP")
