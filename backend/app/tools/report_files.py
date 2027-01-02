"""What a downloaded report really is, read from its own pages and not from its file name: whose, for which period, which version, and why one couldn't be read."""
from __future__ import annotations

import re
from collections import Counter
from datetime import date

from ..rules.figures import same_company

_CHINESE = re.compile(r"[\u3400-\u9fff]")
_MONTHS = {name: number for number, name in enumerate("january february march april may june july august september october november december".split(), 1)}
_DAY = rf"(?:(\d{{1,2}})(?:st|nd|rd|th)?\s+({'|'.join(_MONTHS)}),?\s+(20\d\d)|({'|'.join(_MONTHS)})\s+(\d{{1,2}}),?\s+(20\d\d))"
_YEAR_ENDED = re.compile(rf"(?:year|52\s+weeks|53\s+weeks|(?:12|twelve)\s+months)\s+ended\s+{_DAY}", re.I)
_PART_ENDED = re.compile(rf"(?:(?:three|six|nine|3|6|9)\s+months|half[\s-]*year|quarter|period)\s+ended\s+{_DAY}", re.I)
_DIGITS = str.maketrans("〇○零一二三四五六七八九", "000123456789")
_CHINESE_DAY = re.compile(r"(?:截至)?\s*([〇○零一二三四五六七八九\d]{4})\s*年\s*([一二三四五六七八九十\d]{1,3})\s*月\s*([一二三四五六七八九十\d]{1,3})\s*日\s*止\s*(年度|[一二三四五六七八九十\d]+\s*[個个]月)")

# Who the auditor writes to. That is always the company that the accounts belong to
_TO = re.compile(r"\bto\s+the\s+(?:(?:share|stock)holders|members|equity\s+(?:share)?holders|board\s+of\s+directors)(?:\s*,?\s*(?:and|&)\s+(?:the\s+)?(?:board\s+of\s+directors|(?:share|stock)holders|members))?\s+of\s+"
                 r"([A-Z][^\n()（:;]{2,110}?\b(?:Limited|Ltd\b\.?|Inc\b\.?|plc|Corporation|Corp\b\.?|N\.V\.|S\.A\.|Company(?!,?\s+(?:Limited|Ltd))))", re.I)
_TO_CHINESE = re.compile(r"致\s*([\u3400-\u9fff（）()]{4,40}?(?:有限公司|集[团團]|銀行|银行))\s*(?:全[体體])?\s*(?:股[东東]|成[员員])")


def _number(text: str) -> int:
    """二十一 is 21, and 31 is 31."""
    if text.isdigit():
        return int(text)
    if "十" in text:
        tens, _, ones = text.partition("十")
        return int((tens or "一").translate(_DIGITS)) * 10 + (int(ones.translate(_DIGITS)) if ones else 0)
    return int(text.translate(_DIGITS))


def _day(year: str | int, month: int, day: str | int) -> date | None:
    try:
        return date(int(year), month, int(day))
    except ValueError:
        return None


def _dates(pattern: re.Pattern[str], text: str) -> list[date]:
    days = [_day(match[3], _MONTHS[match[2].casefold()], match[1]) if match[1] else _day(match[6], _MONTHS[match[4].casefold()], match[5]) for match in pattern.finditer(text)]
    return [day for day in days if day]


def period_end(pages: list[str], *, whole_year: bool) -> date | None:
    """The last day of the period that a report is about. A file name often holds the year of publication instead."""
    text = re.sub(r"\s+", " ", " ".join(pages[:12]))
    found = _dates(_YEAR_ENDED if whole_year else _PART_ENDED, text)
    for match in _CHINESE_DAY.finditer(text):
        if (match[4] == "年度") == whole_year and (day := _day(match[1].translate(_DIGITS), _number(match[2]) if 1 <= _number(match[2]) <= 12 else 1, _number(match[3]))):
            found.append(day)
    if not found and whole_year:  # Some covers name no period. The auditor's report always does
        found = _dates(_YEAR_ENDED, re.sub(r"\s+", " ", " ".join(page for page in pages if re.search(r"independent\s+auditor", page, re.I))))
    counted = Counter(found)
    return max(counted, key=lambda day: (counted[day], day)) if counted else None


# "To the shareholders of the Company" in a list of resolutions names nobody. It made a live run refuse the company's own annual report
_NO_NAME = re.compile(r"(?:(?:the|our|this|its|such|each|that|any)\s+)?(?:parent\s+|holding\s+|listed\s+)?(?:company|group|bank|corporation|issuer|board|本?公司|本?集[團团]|本?[銀银]行)$", re.I)


def made_for(pages: list[str]) -> str | None:
    """The company that the auditor writes to, in the auditor's own words. None if there is no such line."""
    for page in pages:
        if re.search(r"independent\s+(?:registered\s+\w+\s+\w+\s+\w+\s+\w+|auditor)|核[数數][师師]|[审審][计計][报報]告", page, re.I):
            text = re.sub(r"\s+", " ", page)
            for match in (*_TO.finditer(text), *_TO_CHINESE.finditer(text)):
                if not _NO_NAME.match(match[1].strip(" ,")):
                    return match[1].strip(" ,")
    return None


def another_company(pages: list[str], *names: str) -> str | None:
    """The name of the other company that these accounts belong to, such as a subsidiary or a sister company. None if they are ours, or if nobody can tell."""
    owner = made_for(pages)
    mine = [name for name in names if name]
    if owner is None or not mine or any(same_company(owner, name) for name in mine):
        return None
    if not any(bool(_CHINESE.search(owner)) == bool(_CHINESE.search(name)) for name in mine):
        return None  # One name is in Chinese and the other in English, so they can't be compared
    front = re.sub(r"\s+", " ", " ".join(pages[:12]))
    if any(re.search(rf"{re.escape(owner)}.{{0,80}}formerly\s+known\s+as.{{0,40}}{re.escape(name)}|{re.escape(name)}.{{0,80}}formerly\s+known\s+as.{{0,40}}{re.escape(owner)}", front, re.I) for name in mine):
        return None
    return owner


def in_chinese(pages: list[str]) -> bool:
    text = re.sub(r"\s", "", " ".join(pages[:40]))
    return bool(text) and len(_CHINESE.findall(text)) / len(text) > 0.3


def made_for_mainland(pages: list[str]) -> bool:
    """A report under mainland China's own accounting rules, for its own stock exchanges. A company listed in two places publishes two sets of figures."""
    front = " ".join(pages[:12])
    mainland = re.search(r"China(?:['’]s)?\s+Accounting\s+Standards|Accounting\s+Standards\s+for\s+Business\s+Enterprises|PRC\s+GAAP|企[业業][会會][计計][准準]则|A\s*股.{0,12}年度[报報]告|China\s+Securities\s+Regulatory\s+Commission.{0,80}annual\s+report", front, re.I)
    hong_kong = re.search(r"Hong\s+Kong\s+Financial\s+Reporting\s+Standards|HKFRS|IFRS|International\s+Financial\s+Reporting\s+Standards|Stock\s+Exchange\s+of\s+Hong\s+Kong\s+Limited\s+take\s+no\s+responsibility|香港[财財]務[报報]告[准準]則", front, re.I)
    return bool(mainland) and not hong_kong


_ERROR_TITLE = re.compile(r"^\W*(error\W*)?(404|403|500|502|503)\b(?!\s*(million|billion|thousand|[,.]\d))|\b(error|http)\W{0,3}(404|403|500|502|503)\b|(page|file|document|content|resource)\s+(was\s+|is\s+|could\s+not\s+be\s+|cannot\s+be\s+|can['’]t\s+be\s+)?(not\s+found|found|unavailable|missing)|not\s+found|access\s+denied|forbidden|just\s+a\s+moment|attention\s+required|"
                          r"(are\s+you|verify(ing)?\s+(that\s+)?you\s+are)\s+(a\s+)?(robot|human)|captcha|service\s+unavailable|site\s+(is\s+)?under\s+maintenance|session\s+(has\s+)?expired|頁面不存在|页面不存在|找不到.{0,6}[頁页]面|無法找到|无法找到", re.I)


def is_error_page(title: str, text: str) -> bool:
    """A page that says it isn't there, although the site answered as if it were. It is never a source."""
    words = re.sub(r"\s+", " ", text).strip()
    if len(words) > 2500:
        return False
    return bool(_ERROR_TITLE.search(title) or _ERROR_TITLE.search(words[:300]) or re.search(r"enable\s+(javascript|cookies)\s+to\s+(continue|run|view)", words[:600], re.I))


def why_unread(problem: str) -> str:
    """One plain sentence for the person. "The site blocks us" is said only if it does."""
    said = problem.casefold()
    for pattern, reason in ((r"larger than|too large|more than \d+ pages", "We found it, but the file is too large for us to read."),
                            (r"password", "We found it, but the file is locked with a password."),
                            (r"scanned|no text was found|no readable text", "We found it, but its pages are pictures, and their words couldn't be read."),
                            (r"flipbook", "We found it only as an online flipbook, which has no file that we can read."),
                            (r"another company|is the report of", "We found only the report of another company of the group."),
                            (r"cut-off|published (on|after)|publication date|no date", "We found one, but it may be newer than the date that this case is fixed at."),
                            (r"robots\.txt|automat\w+ (access|collection|reading)|http (401|402|403|406|429|451|5[67]\d)|terms forbid|blocked", "We found it, but the site that holds it doesn't allow automatic reading."),
                            (r"doesn't exist|error page", "The link to it on the company's own website doesn't work."),
                            (r"didn't answer|http \d+|timed? ?out|wasn't found|redirects", "We found it, but the site that holds it didn't answer, also not at the second try."),
                            (r"damaged|couldn't be read|can't be read|only pdf", "We found it, but the file is damaged or isn't a kind that we can read.")):
        if re.search(pattern, said):
            return reason
    return "We found it, but it couldn't be read."
