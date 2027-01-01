"""Hong Kong stock codes from OpenFIGI, for companies that neither our own list nor an SEC filing covers. The names and codes are real answers of the service."""
import json
import time
from datetime import date

import httpx
import pytest

from app.agents.scope import hkex_code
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
    def __init__(self, *listed, everyone=()):
        self.listed, self.asked, self._everyone = list(listed), [], list(everyone)

    def keep_list_fresh(self):
        pass

    def everyone(self):
        return self._everyone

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
    ("CHINA CONSTRUCTION BANK", "China Construction Bank (Asia) Corporation Limited", False), ("HAIDILAO INTERNATIONAL HOLDI", "HAIDILAO INTERNATIONAL TREASURY PTE LTD", False), ("ANTA SPORTS", "Anta Sportswear Limited", False), ("ANTA", "Antarctica Limited", False), ("", "Anta Limited", False), ("TENCENT MUSIC ENT", "Tencent Music Entertainment Group", True)])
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


# ------------------------------------------------------------------ the kept list, for a name that is only partly typed
LIPPO = Listed("0156.HK", "LIPPO CHINA RESOURCES LTD")


def world(*names):
    return [Company(legal_name=name, lei=f"LEI{name}", place_of_registration=place, hong_kong_incorporated=False) for name, place in names]


def test_a_partly_typed_name_finds_the_listed_company_and_not_the_whole_world(tmp_path):
    figi = FakeFigi(everyone=[LIPPO, Listed("9992.HK", "POP MART INTERNATIONAL GROUP")])
    abroad = world(("LIPP", "France"), ("Lipp KG", "Germany"), ("Lipp Vara OÜ", "Estonia"), ("LIPPY, LLC", "Delaware, United States"), ("Lippolt GmbH", "Germany"))
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif(abroad), figi=figi) as client:
        found = look(client, register(client, "alice"), name="lipp")
        assert [(each["company"]["legal_name"], each["company"]["stock_code"]) for each in found["matches"]] == [("LIPPO CHINA RESOURCES LTD", "0156.HK")]
        assert figi.asked == []  # The kept list had it, so the service wasn't asked


def test_a_partly_typed_name_gets_its_official_name():
    class WholeWords(FakeGleif):
        def suggest(self, name):
            return []

        def near_home(self, name):
            return [(POP, [POP.legal_name])] if "MART" in name.split() else []
    found = companies.look_up(services(gleif=WholeWords(), figi=FakeFigi(everyone=[Listed("9992.HK", "POP MART INTERNATIONAL GROUP")])), "pop mar", None, date.today()).found
    assert [(each.company.legal_name, each.company.stock_code, each.company.lei) for each in found] == [(POP.legal_name, "9992.HK", "LEIP")]


def test_one_stock_code_is_one_row():
    """A real case: the SEC writes Tencent Music's whole name, and OpenFIGI cuts it off."""
    music = companies.Found(Company(legal_name="Tencent Music Entertainment Group", cik="2", stock_code="1698.HK", listed_on_hkex=True), [companies.SEC])
    assert companies.with_codes([music], [Listed("1698.HK", "TENCENT MUSIC ENT")], "tenc", None) == [music]


def test_a_company_that_isnt_in_the_list_yet_is_asked_for():
    figi = FakeFigi(Listed("9992.HK", "POP MART INTERNATIONAL GROUP"), everyone=[LIPPO])
    assert companies.look_up(services(figi=figi), "pop mart", None, date.today()).found[0].company.stock_code == "9992.HK" and figi.asked == ["pop mart"]


def test_a_known_company_abroad_is_still_shown_beside_a_listed_one():
    """Apple Inc.'s SEC record shows that it isn't listed here, and the page then says so."""
    apple = companies.Found(Company(legal_name="Apple Inc.", cik="1", place_of_registration="California, United States"), [companies.SEC], exchanges_known=True)
    listed = companies.Found(Company(legal_name="APPLE GREEN HOLDINGS", stock_code="1234.HK", listed_on_hkex=True), [companies.FIGI])
    assert companies.closest_first([apple, listed], "apple", None) == [listed, apple]


# ------------------------------------------------------------------ first the name, then its stock code
MARKET = [LIPPO, Listed("9992.HK", "POP MART INTERNATIONAL GROUP"), Listed("0753.HK", "AIR CHINA LTD"), Listed("0941.HK", "CHINA MOBILE LTD")]


class Silent:
    """Any use of it is a mistake."""

    def __getattr__(self, name):
        raise AssertionError(f"asked for {name}")


def test_suggestions_come_from_this_computer_only(tmp_path):
    with make_client(tmp_path, edgar=Silent(), gleif=Silent(), figi=FakeFigi(everyone=MARKET)) as client:
        alice = register(client, "alice")
        suggest = lambda name: [each["company"]["legal_name"] for each in client.get("/api/companies/suggest", params={"name": name}, headers=alice).json()["matches"]]  # noqa: E731
        assert suggest("lipp") == ["LIPPO CHINA RESOURCES LTD"] and suggest("tenc") == ["Tencent Holdings Limited"]
        assert suggest("china") == ["CHINA MOBILE LTD", "AIR CHINA LTD", "LIPPO CHINA RESOURCES LTD"]  # Names that start with it come first
        assert suggest("zzzz") == [] and suggest("l") == []
        assert client.get("/api/companies/suggest", params={"name": "lipp"}).status_code == 401


def confirm(given, code="9992.HK", seconds=5):
    return companies.confirm(given, code, date.today(), seconds=seconds)


def test_the_chosen_company_gets_its_code_name_and_sec_number(tmp_path):
    class Files(FakeEdgar):
        def names(self):
            return [(77, "POP MART INTERNATIONAL GROUP LTD", "POPM"), (78, "POP MART AMERICAS INC", "POPA")]

        def profile(self, cik):
            return {"exchanges": ["OTC"], "stateOfIncorporationDescription": "Cayman Islands"}
    figi = FakeFigi(MARKET[1], everyone=MARKET)
    result = confirm(services(edgar=Files(), gleif=FakeGleif([POP]), figi=figi))
    company = result.found[0].company
    assert (company.legal_name, company.stock_code, company.lei, company.cik, company.place_of_registration, company.listed_on_hkex) == (POP.legal_name, "9992.HK", "LEIP", "77", "Cayman Islands", True)
    assert len(result.found) == 1 and result.problems == [] and figi.asked == ["9992.HK"]
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif([POP]), figi=figi) as client:
        answer = client.get("/api/companies/confirm", params={"stock_code": "9992.HK"}, headers=register(client, "alice")).json()
        assert [(each["company"]["stock_code"], each["proof"], each["company"]["confirmed_by_user"]) for each in answer["matches"]] == [("9992.HK", "Listed in Hong Kong as 9992. Found in OpenFIGI.", False)]


def test_our_own_list_needs_no_service_for_the_code():
    figi = FakeFigi()
    assert confirm(services(figi=figi), "0700.HK").found[0].company.lei == "LEIT" and figi.asked == []


def test_the_kept_list_helps_if_openfigi_is_down():
    class Down(FakeFigi):
        def coded(self, code):
            raise ServiceError("api.openfigi.com answered with HTTP 503")
    result = confirm(services(gleif=Down_gleif(), figi=Down(everyone=MARKET)))
    assert [each.company.stock_code for each in result.found] == ["9992.HK"] and result.problems == ["GLEIF didn't answer"]


class Down_gleif(FakeGleif):
    def near_home(self, name):
        raise ServiceError("api.gleif.org answered with HTTP 503")


def test_a_slow_openfigi_doesnt_hold_up_a_company_from_the_list(monkeypatch):
    class Slow(FakeFigi):
        def coded(self, code):
            time.sleep(3)
    monkeypatch.setattr(companies, "_A_MOMENT", 0.2)
    started = time.monotonic()
    result = confirm(services(gleif=FakeGleif([POP]), figi=Slow(everyone=MARKET)))
    assert time.monotonic() - started < 2 and result.found[0].company.stock_code == "9992.HK" and result.found[0].company.lei == "LEIP" and result.problems == []


def test_a_company_that_left_the_exchange_has_no_code(tmp_path):
    figi = FakeFigi(everyone=MARKET)  # The kept list still has it, and OpenFIGI answers that it is gone
    assert confirm(services(figi=figi)).found == []
    with make_client(tmp_path, edgar=FakeEdgar(), gleif=FakeGleif(), figi=figi) as client:
        answer = client.get("/api/companies/confirm", params={"stock_code": "9992"}, headers=register(client, "alice")).json()
        assert answer["matches"] == [] and "no company is listed in Hong Kong as 9992" in answer["problem"]


def pages(*replies, asked):
    left = list(replies)

    def answer(request):
        asked.append(json.loads(request.content))
        reply = left.pop(0)
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)
    return httpx.Client(transport=httpx.MockTransport(answer))


def test_the_list_is_read_page_by_page_and_kept(tmp_path):
    asked, waits, file = [], [], tmp_path / "list.json"
    client = pages({"data": [row("156", "LIPPO CHINA RESOURCES LTD"), row("81810", "XIAOMI CORP-CLASS B")], "next": "n2", "total": 3}, httpx.Response(503), {"data": [row("1810", "XIAOMI CORP-CLASS B")], "total": 3},
                   {"data": [row("823", "LINK REIT", "REIT")], "total": 1}, {"data": [], "total": 0}, asked=asked)
    OpenFigi(client, KEY, kept_in=file, sleep=waits.append).read_list()
    assert [each.get("start") for each in asked] == [None, "n2", "n2", None, None] and all(each["exchCode"] == "HK" for each in asked)
    again = OpenFigi(pages(asked=asked), KEY, kept_in=file)  # After a restart. Nothing is asked again
    assert again.everyone() == [LIPPO, Listed("1810.HK", "XIAOMI CORP"), Listed("0823.HK", "LINK REIT")] and not again.list_is_old()


def test_a_new_computer_starts_with_the_copy_in_the_repository(tmp_path):
    starter, file = tmp_path / "starter.json", tmp_path / "list.json"
    write = lambda path, age, *companies_: path.write_text(json.dumps({"read_at": time.time() - age * 86400, "companies": companies_}))  # noqa: E731
    fresh = lambda: OpenFigi(pages(asked=[]), KEY, kept_in=file, starter=starter)  # noqa: E731
    write(starter, 1, ["0156.HK", LIPPO.name])
    assert fresh().everyone() == [LIPPO] and not fresh().list_is_old()
    write(starter, 8, ["0156.HK", LIPPO.name])
    assert fresh().everyone() == [LIPPO] and fresh().list_is_old()  # Used at once, and read again in the background
    write(file, 1, ["9992.HK", "POP MART INTERNATIONAL GROUP"])
    assert [each.code for each in fresh().everyone()] == ["9992.HK"]  # The newer one wins
    write(file, 20, ["9992.HK", "POP MART INTERNATIONAL GROUP"])
    assert fresh().everyone() == [LIPPO]


def test_the_copy_in_the_repository_can_be_used():
    from app.tools.openfigi import STARTER
    rows = json.loads(STARTER.read_text(encoding="utf-8"))["companies"]
    assert len(rows) > 2500 and ["0156.HK", LIPPO.name] in rows and all(hkex_code(code) == code and name for code, name in rows) and len({code for code, _ in rows}) == len(rows)


def test_half_a_list_is_never_kept(tmp_path):
    asked, file = [], tmp_path / "list.json"
    figi = OpenFigi(pages({"data": [row("156", "LIPPO CHINA RESOURCES LTD")], "total": 2888}, {"data": []}, {"data": []}, asked=asked), KEY, kept_in=file, sleep=lambda seconds: None)
    figi.read_list()
    assert not file.exists() and figi.everyone() == [] and figi.list_is_old()
    file.write_text("{broken")
    assert OpenFigi(pages(asked=asked), KEY, kept_in=file).everyone() == []


@pytest.mark.live
def test_live_openfigi_knows_pop_mart():
    figi = OpenFigi()
    assert Listed("9992.HK", "POP MART INTERNATIONAL GROUP") in figi.named("pop mart")
    assert figi.coded("1810.HK") == Listed("1810.HK", "XIAOMI CORP")
