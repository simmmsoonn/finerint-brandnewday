"""The Hong Kong scope rule: listed on HKEX (Main Board or GEM, wherever incorporated), or registered in Hong Kong."""
from __future__ import annotations

import re

from ..schemas import Company

_HK_CODE = re.compile(r"^(?:HKG?:|SEHK:|HKEX:)?\s*0*(\d{1,5})(?:\.HK)?$", re.I)
_HK_PLACES = {"hk", "hong kong", "hong kong sar", "hong kong sar china", "hong kong, china", "hksar", "香港"}


def hkex_code(text: str | None) -> str | None:
    """'9698.HK' from '9698', '09698.HK' or 'HKEX: 9698'. None if it isn't a Hong Kong code."""
    match = _HK_CODE.match((text or "").strip())
    return f"{int(match.group(1)):04d}.HK" if match and int(match.group(1)) else None


def registered_in_hong_kong(company: Company) -> bool:
    place = (company.place_of_registration or "").strip().casefold()
    return company.hong_kong_incorporated is True or place in _HK_PLACES


def in_scope(company: Company) -> bool:
    """A stock code alone is only a claim, until a source or the user confirms it."""
    confirmed_code = company.confirmed_by_user and hkex_code(company.stock_code) is not None
    return company.listed_on_hkex is True or registered_in_hong_kong(company) or confirmed_code
