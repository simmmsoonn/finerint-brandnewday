"""Source tiers, set by code and never by an agent (PRD section 6, Finance Reference A1.2)."""
from __future__ import annotations

from urllib.parse import urlsplit

from ..settings import config

# document_type -> (tier for a large company, tier for an SME)
TIERS: dict[str, tuple[str, str]] = {
    "audited_accounts": ("A", "A"),
    "annual_report": ("A", "A"),
    "prospectus": ("A", "A"),
    "registry_record": ("A", "A"),
    "court_record": ("A", "A"),
    "regulator_record": ("A", "A"),
    "loan_agreement": ("A", "A"),
    "facility_letter": ("D", "D"),  # A once signed and complete
    "credit_report": ("C", "A"),
    "bank_statements": ("B", "B"),  # A if received from the bank
    "tax_demand_note": ("B", "B"),
    "results_announcement": ("B", "B"),
    "interim_results": ("B", "B"),
    "company_announcement": ("B", "B"),
    "official_statistics": ("B", "B"),
    "management_accounts": ("D", "D"),  # B once they agree with bank statements
    "credit_rating": ("C", "C"),
    "news": ("C", "C"),
    "broker_research": ("C", "C"),
    "market_data": ("C", "C"),
    "loan_application": ("D", "D"),
    "forecast": ("D", "D"),
    "business_plan": ("D", "D"),
    "wealth_statement": ("D", "D"),
    "pitch_deck": ("D", "D"),
    "short_seller_report": ("D", "D"),
    "marketing": ("D", "D"),
    "social_post": ("D", "D"),
    "web_page": ("D", "D"),
    "other": ("D", "D"),
}
# From the same borrower, so they count as one source (PRD section 6, rule 1).
BORROWER_STATEMENTS = {"loan_application", "management_accounts", "forecast", "business_plan", "wealth_statement", "pitch_deck", "marketing"}
OFFICIAL, RELIABLE, INTERESTED, COMPANY_CLAIM, NOT_USED = "official", "reliable_news", "interested_party", "company_claim", "not_used"


def tier_for(document_type: str, borrower_type: str | None = "large", *, signed_and_complete: bool = False, from_bank: bool = False, agrees_with_statements: bool = False) -> str:
    large, sme = TIERS.get(document_type, TIERS["other"])
    if document_type == "facility_letter" and signed_and_complete:
        return "A"
    if document_type == "bank_statements" and from_bank:
        return "A"
    if document_type == "management_accounts" and agrees_with_statements:
        return "B"
    return sme if borrower_type in ("sme", "startup", "new_business") else large  # A start-up uses the SME papers too (A3.11)


def on_site(host: str, sites: list[str]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == site or host.endswith(f".{site}") for site in sites)


_SUBSITES = {"www", "en", "zh", "hk", "tc", "sc", "ir", "investor", "investors", "corp", "corporate", "group", "m", "static", "media", "cdn", "files", "doc", "download"}


def home_of(website: str | None) -> str:
    """The company's own domain: en.mgmchinaholdings.com is part of mgmchinaholdings.com. Empty if there is no website."""
    host = (urlsplit(website if "//" in (website or "") else f"//{website or ''}").hostname or "").lower()
    labels = host.split(".")
    while len(labels) > 2 and labels[0] in _SUBSITES:
        labels = labels[1:]
    return ".".join(labels)


def web_document_type(url: str, company_website: str | None = None) -> str:
    """What kind of source a public web page is, from its address only."""
    parts, settings = urlsplit(url), config()
    host = (parts.hostname or "").lower()
    if on_site(host, ["sec.gov"]) and parts.path.lower().startswith(("/archives/", "/ix")):
        return "company_announcement"  # A filing is the company's own statement. edgar_search knows which ones are audited
    if on_site(host, settings["official_hosts"]):
        return "regulator_record"
    if on_site(host, settings["rating_agencies"]):
        return "credit_rating"
    if on_site(host, settings["reliable_news"]):
        return "news"
    if on_site(host, settings["social_sites"]):
        return "social_post"
    own = home_of(company_website)
    if own and on_site(host, [own]):
        path = f"{host}{parts.path}".lower()
        return "company_announcement" if any(word in path for word in ("investor", "announce", "press", "news", "/ir", "ir.")) else "marketing"
    return "web_page"


def source_class(document_type: str, tier: str) -> str:
    """How far a source can go in confirming a news event (A2.5)."""
    if tier in ("A", "B"):
        return OFFICIAL
    if tier == "C":
        return RELIABLE
    if document_type == "short_seller_report":
        return INTERESTED
    return COMPANY_CLAIM if document_type in BORROWER_STATEMENTS else NOT_USED


def origin_of(document_type: str, publisher: str | None, url: str | None) -> str:
    """Documents with the same origin count as one source."""
    if document_type in BORROWER_STATEMENTS:
        return "borrower"
    return (publisher or (urlsplit(url).hostname if url else "") or document_type).strip().casefold()
