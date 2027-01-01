"""A fact that is called an opinion (A11)."""
from __future__ import annotations

import re

_CLAIM = re.compile(r"\b(?:has|have|had) (?:never|always|not|no|already|been|signed|won|lost|paid|repaid|defaulted|received|agreed|completed|launched|raised)\b|\bnever (?:default|miss|fail|breach|been)\w*|\bthere (?:is|are|was|were|has been|have been) no\b|"
                    r"\b(?:is|are|was|were) (?:listed|owned|controlled|audited|rated|guaranteed|insured|licensed|certified|registered|approved|backed|banned|fined|sued|investigated|unrated|debt-free|profitable)\b|"
                    r"\b(?:signed|acquired|launched|defaulted|missed|repaid|breached|resigned|appointed|announced|reported|won|sold|bought|opened|closed|fined|sued)\b|\b(?:largest|leading|only|first|biggest|number one|No\. ?1) (?:\w+ ){0,3}(?:company|maker|supplier|provider|producer|operator|player|bank|brand|seller|retailer)\b", re.I)
_OPINION = re.compile(r"\b(?:could|may|might|would|should|can|likely|unlikely|probably|we|our|us|if|unless|until|seems?|appears?|suggests?|expect\w*|assum\w*|depends?|judge\w*|view|opinion|risk|ask|check|needs?|must)\b|"
                      r"\b(?:not|n['’]t|no \w+(?: \w+){0,4}) (?:been )?(?:found|given|stated|provided|disclosed|shown|named|known|stored|available|reported|confirmed|checked|proven|said)\b|\bunknown\b|\bnot found\b", re.I)


def bare_claim(text: str) -> bool:
    """True if a sentence that is marked as an opinion states something about the world that can be true or false.

    "The company has never defaulted on any loan" went into a report without a source, because it was marked as a judgement.
    """
    return bool(_CLAIM.search(text)) and not _OPINION.search(text)


__all__ = ["bare_claim"]
