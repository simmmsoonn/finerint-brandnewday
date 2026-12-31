"""What may be written down. Never a key or a password, never a picture, and never the text of a file that the user uploaded."""
from __future__ import annotations

import re
from typing import Any, Iterable

_KEYS = re.compile(r"\b(?:sk|pk|tvly|sk-lf|pk-lf)-[A-Za-z0-9_\-]{12,}|\bBearer\s+[A-Za-z0-9._\-]{12,}|\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]*")
_PICTURE = re.compile(r"data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+")
_WINDOW, _STEP = 24, 6  # 29 or more copied characters in a row are always found
UPLOADED = "[text from an uploaded file]"
# Arguments that hold words or figures of the page they name.
_FROM_A_PAGE = {"quote", "value", "text_value", "text", "better_quote", "words"}
_NAMES = ("page_id", "document_id", "fact_id", "claim_id", "gap_id", "conflict_id", "source_fact_ids", "fact_ids", "ratio_ids", "url")


class Cleaner:
    """private: the pages of uploaded files, as page ID -> text. secrets: values that must never appear anywhere."""

    def __init__(self, private: dict[str, str] | None = None, secrets: Iterable[str] = ()):
        self._pages: set[str] = set()
        self._secrets = sorted({secret for secret in secrets if secret and len(secret) >= 6}, key=len, reverse=True)
        self._known: frozenset[int] = frozenset()
        self.add(private or {})

    def add(self, private: dict[str, str]) -> None:
        """Replaces the two sets at once, so an agent that is writing a line in another thread never sees one half-filled."""
        known = set(self._known)
        for text in private.values():
            plain = "".join(text.split()).casefold()
            known.update(hash(plain[at: at + _WINDOW]) for at in range(0, len(plain) - _WINDOW + 1, _STEP))
        self._known, self._pages = frozenset(known), self._pages | set(private)

    @property
    def has_private(self) -> bool:
        return bool(self._pages)

    def text(self, words: str) -> str:
        for secret in self._secrets:
            words = words.replace(secret, "[secret]")
        words = _PICTURE.sub("[picture]", _KEYS.sub("[secret]", words))
        return self._without_uploads(words) if self._known else words

    def _without_uploads(self, words: str) -> str:
        """Replaces every passage that was copied from an uploaded file, whatever its spaces and capitals."""
        where = [index for index, letter in enumerate(words) if not letter.isspace()]
        plain = "".join(words[index] for index in where).casefold()
        if len(plain) != len(where):  # A letter that becomes two in lower case would shift every place
            plain = "".join(words[index].lower()[:1] or " " for index in where)
        spans: list[list[int]] = []
        for at in range(len(plain) - _WINDOW + 1):
            if hash(plain[at: at + _WINDOW]) in self._known:
                if spans and at <= spans[-1][1]:
                    spans[-1][1] = at + _WINDOW
                else:
                    spans.append([at, at + _WINDOW])
        for start, end in reversed(spans):
            words = words[: where[start]] + UPLOADED + words[where[end - 1] + 1:]
        return words

    def value(self, item: Any, *, most: int | None = 300, items: int | None = 6, depth: int = 6) -> Any:
        """A copy that is safe to write. most and items shorten long texts and lists. None keeps them whole."""
        if isinstance(item, str):
            words = self.text(item if most is None else item[: most * 4])
            return words if most is None or (len(words) <= most and len(item) <= most * 4) else f"{words[:most]} … [{len(item)} characters]"
        if isinstance(item, dict):
            if depth <= 0:
                return f"[{len(item)} fields]"
            hidden = self._pages and item.get("page_id") in self._pages
            return {str(name): UPLOADED if hidden and name in _FROM_A_PAGE and part is not None else self.value(part, most=most, items=items, depth=depth - 1) for name, part in item.items()}
        if isinstance(item, (list, tuple, set)):
            parts = list(item)
            if depth <= 0:
                return f"[{len(parts)} items]"
            shown = [self.value(part, most=most, items=items, depth=depth - 1) for part in (parts if items is None else parts[:items])]
            return shown if len(shown) == len(parts) else [*shown, f"… and {len(parts) - len(shown)} more"]
        return item if item is None or isinstance(item, (bool, int, float)) else self.text(str(item))


def cited(*values: Any) -> list[str]:
    """The IDs and addresses of the evidence that a tool used or gave back."""
    found: dict[str, None] = {}

    def walk(item: Any) -> None:
        if isinstance(item, dict):
            for name, part in item.items():
                if name in _NAMES:
                    for one in part if isinstance(part, list) else [part]:
                        if isinstance(one, str):
                            found.setdefault(one)
                else:
                    walk(part)
        elif isinstance(item, list):
            for part in item:
                walk(part)

    for value in values:
        walk(value)
    return list(found)[:40]
