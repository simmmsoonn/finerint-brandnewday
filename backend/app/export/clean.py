"""Makes edited HTML safe and tidy. Only the tags, classes and styles of the report design are written out again, so nothing else can be saved.

A browser's editor leaves <font>, <span style="font-weight:bold">, nested <div> and &nbsp; behind. They become the design's own tags.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import escape

from bs4 import BeautifulSoup
from bs4.element import NavigableString, Tag

LONGEST = 400_000  # Characters in one sheet
PILLS = {"#8c1d18", "#b3261e", "#a85b00", "#22633d", "#555a63"}  # Critical, High, Warning, Healthy, and no level
_GONE = {"script", "style", "iframe", "object", "svg", "math", "template", "noscript", "textarea", "select", "head", "title", "audio", "video", "canvas", "applet", "frameset", "noframes", "noembed", "xmp", "plaintext"}  # With everything inside
_CLASSES = {"p": {"lead", "num", "call", "rule", "cap", "note"}, "div": {"two2", "side"}}
_HEADINGS = {"h1": "h1", "h2": "h2", "h3": "h3", "h4": "h3", "h5": "h3", "h6": "h3"}
_LINES = {"p", "h1", "h2", "h3"}  # Hold words, never another block
_BLOCKS = _LINES | {"ul", "ol", "li", "table", "div", "aside", "hr"}
_INLINE = {"b": "b", "strong": "strong", "i": "i", "em": "em", "u": "u", "ins": "u", "mark": "mark"}
_ALIGN = {"left": "left", "start": "left", "center": "center", "-webkit-center": "center", "right": "right", "end": "right", "justify": "justify"}
_NAMED = {"yellow": "#ffff00", "orange": "#ffa500", "lime": "#00ff00", "aqua": "#00ffff", "cyan": "#00ffff", "pink": "#ffc0cb", "red": "#ff0000"}
_ADDRESS = re.compile(r"https?://[^\s\"'<>\\]{1,2000}", re.I)
_PLACE = re.compile(r"#source-\d{1,3}")
_CHART = re.compile(r"[a-z]{2,20}(?:-[a-z]{2,20}){0,3}")  # The name of a chart. Its figures stay on the server, so nobody can type others
_WIDTH = re.compile(r"(\d{1,3}(?:\.\d{1,2})?)%")
_UNSEEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b\u2060\ufeff\ud800-\udfff]")
_DEEPEST = 60


@dataclass(eq=False)
class Node:
    tag: str
    attributes: dict[str, str] = field(default_factory=dict)
    children: list["Node | str"] = field(default_factory=list)


Piece = Node | str


def _styles(tag: Tag) -> dict[str, str]:
    pairs = (part.split(":", 1) for part in str(tag.get("style") or "").split(";") if ":" in part)
    return {name.strip().lower(): value.replace("!important", "").strip().lower() for name, value in pairs}


def colour(text: str) -> str | None:
    """A plain colour as #rrggbb. None for anything else, such as url(), and for white or see-through."""
    text = _NAMED.get(text.strip(), text.strip())
    if short := re.fullmatch(r"#([0-9a-f])([0-9a-f])([0-9a-f])", text):
        text = "#" + "".join(part * 2 for part in short.groups())
    elif parts := re.fullmatch(r"rgba?\((\d{1,3})[,\s]+(\d{1,3})[,\s]+(\d{1,3})(?:\s*[,/]\s*([\d.]+)%?)?\)", text):
        if parts[4] and not float("0" + parts[4].rstrip(".")):
            return None
        text = "#" + "".join(f"{min(int(part), 255):02x}" for part in parts.groups()[:3])
    return text if re.fullmatch(r"#[0-9a-f]{6}", text) and text != "#ffffff" else None


def _back(styles: dict[str, str]) -> str | None:
    return colour(styles.get("background-color") or styles.get("background") or "")


def _align(tag: Tag, styles: dict[str, str]) -> dict[str, str]:
    side = _ALIGN.get(styles.get("text-align") or str(tag.get("align") or "").lower())
    return {"style": f"text-align:{side}"} if side else {}


def _width(tag: Tag, styles: dict[str, str]) -> str | None:
    found = _WIDTH.fullmatch(styles.get("width") or str(tag.get("width") or ""))
    return f"width:{found[1]}%" if found and 0 < float(found[1]) <= 100 else None


def _is_block(piece: Piece) -> bool:
    return isinstance(piece, Node) and piece.tag in _BLOCKS


def words(piece: Piece) -> str:
    return piece if isinstance(piece, str) else "".join(map(words, piece.children))


def _filled(piece: Piece) -> bool:
    return bool(piece.strip()) if isinstance(piece, str) else piece.tag in ("br", "hr") or "data-chart" in piece.attributes or any(map(_filled, piece.children))


def _inline(pieces: list[Piece]) -> list[Piece]:
    """Blocks inside a line or a cell become lines of it."""
    made: list[Piece] = []
    for piece in pieces:
        if not _is_block(piece):
            made.append(piece)
            continue
        inside = [part for item in piece.children if isinstance(item, Node) for part in _inline(item.children)] if piece.tag in ("ul", "ol", "table") else _inline(piece.children)
        if any(map(_filled, inside)):
            made += [*([Node("br")] if any(map(_filled, made)) else []), *inside]
    return made


def _paragraphs(pieces: list[Piece]) -> list[Piece]:
    """Loose words between blocks get a paragraph of their own."""
    made: list[Piece] = []
    loose: list[Piece] = []
    for piece in [*pieces, None]:
        if piece is not None and not _is_block(piece):
            loose.append(piece)
            continue
        if any(map(_filled, loose)):
            made.append(Node("p", {}, loose))
        loose = []
        if piece is not None:
            made.append(piece)
    return made


def _wrap(tag: Tag, inside: list[Piece]) -> list[Piece]:
    """Bold, italic, underline and highlight, however the browser wrote them."""
    if not any(map(_filled, inside)):
        return inside  # Spaces stay, empty tags go
    if any(map(_is_block, inside)):
        return inside
    styles, name = _styles(tag), _INLINE.get(tag.name)
    bold = styles.get("font-weight", "")
    if name:
        inside = [Node(name, {"style": f"background-color:{back}"} if name == "mark" and (back := _back(styles)) else {}, inside)]
    if name not in ("b", "strong") and (bold in ("bold", "bolder") or bold.isdigit() and int(bold) >= 600):
        inside = [Node("b", {}, inside)]
    if name not in ("i", "em") and styles.get("font-style") in ("italic", "oblique"):
        inside = [Node("i", {}, inside)]
    if name != "u" and "underline" in f"{styles.get('text-decoration', '')} {styles.get('text-decoration-line', '')}":
        inside = [Node("u", {}, inside)]
    if name != "mark" and (back := _back(styles)):
        inside = [Node("span", {"style": f"background-color:{back}"}, inside)]
    return inside


def _items(pieces: list[Piece]) -> list[Piece]:
    """Only items belong in a list. A list straight inside a list joins the item before it."""
    made: list[Piece] = []
    for piece in pieces:
        if isinstance(piece, Node) and piece.tag == "li":
            made.append(piece)
        elif isinstance(piece, Node) and piece.tag in ("ul", "ol") and made:
            made[-1].children.append(piece)
        elif _filled(piece) and not (isinstance(piece, Node) and piece.tag == "br"):
            made.append(Node("li", {}, _inline([piece])))
    return made


def _table(tag: Tag, depth: int) -> list[Piece]:
    head: list[Piece] = []
    body: list[Piece] = []
    for row in tag.find_all("tr"):
        if row.find_parent("table") is not tag:
            continue
        cells: list[Piece] = []
        for cell in row.find_all(["td", "th"], recursive=False):
            styles = _styles(cell)
            style = ";".join(filter(None, [_width(cell, styles), _align(cell, styles).get("style")]))
            scope = {"scope": str(cell.get("scope"))} if cell.name == "th" and cell.get("scope") in ("col", "row") else {}
            cells.append(Node(cell.name, {**scope, **({"style": style} if style else {})}, _inline(_children(cell, depth + 1))))
        if cells:
            place = str(row.get("id") or "")
            (head if row.parent.name == "thead" else body).append(Node("tr", {"id": place} if _PLACE.fullmatch(f"#{place}") else {}, cells))
    parts = [Node(name, {}, rows) for name, rows in (("thead", head), ("tbody", body)) if rows]
    return [Node("table", {"class": "dt"}, parts)] if parts else []


def _link(tag: Tag, inside: list[Piece]) -> list[Piece]:
    address = str(tag.get("href") or "").strip()
    if any(map(_is_block, inside)) or not any(map(_filled, inside)):
        return inside
    if _PLACE.fullmatch(address):
        return [Node("a", {"href": address}, inside)]
    return [Node("a", {"href": address, "target": "_blank", "rel": "noopener noreferrer"}, inside)] if _ADDRESS.fullmatch(address) else inside


def _element(tag: Tag, depth: int) -> list[Piece]:
    name = tag.name.lower()
    if name in _GONE:
        return []
    if name in ("br", "hr"):
        return [Node(name)]
    if name == "table":
        return _table(tag, depth)
    classes = tag.get("class") or []
    if name == "div" and "chart" in classes:  # Whatever the page drew inside it is drawn again
        place = str(tag.get("data-chart") or "")
        return [Node("div", {"class": "chart", "data-chart": place})] if _CHART.fullmatch(place) else []
    inside, styles = _children(tag, depth + 1), _styles(tag)
    chosen = next((item for item in classes if item in _CLASSES.get(name, ())), None)
    given = {"class": chosen} if chosen else {}
    if name == "a":
        return _link(tag, inside)
    if name == "p" or name in _HEADINGS:
        kind = _HEADINGS.get(name, "p")
        if any(isinstance(piece, Node) and piece.tag in ("ul", "ol", "table", "aside") for piece in inside):
            return _paragraphs(inside)  # A browser can put a list inside a paragraph
        return [Node(kind, {**given, **_align(tag, styles)}, _inline(inside))] if any(map(_filled, inside)) else []
    if name in ("ul", "ol"):
        items = _items(inside)
        return [Node(name, {}, items)] if items else []
    if name == "li":
        nested = [piece for piece in inside if isinstance(piece, Node) and piece.tag in ("ul", "ol")]
        own = _inline([piece for piece in inside if piece not in nested])
        return [Node("li", _align(tag, styles), [*own, *nested])] if any(map(_filled, [*own, *nested])) else []
    if name == "aside":
        return [Node("aside", {}, _paragraphs(inside))] if any(map(_filled, inside)) else []
    if name == "div":
        column = tag.parent is not None and tag.parent.name == "div" and {"two2", "side"} & set(tag.parent.get("class") or [])
        if chosen:
            columns = [piece if isinstance(piece, Node) and piece.tag in ("div", "aside") else Node("div", {}, _paragraphs([piece])) for piece in inside if _filled(piece)]
            return [Node("div", given, columns)] if columns else []
        if column:
            return [Node("div", {}, _paragraphs(inside))]
        if any(map(_is_block, inside)):
            return _paragraphs(inside)
        return [Node("p", _align(tag, styles), inside)] if any(map(_filled, inside)) else []
    if name == "span" and "sv" in classes and any(map(_filled, inside)) and not any(map(_is_block, inside)):
        back = _back(styles)
        return [Node("span", {"class": "sv", "style": f"background-color:{back if back in PILLS else '#555a63'}"}, inside)]
    if name == "span" and tag.parent is not None and tag.parent.name == "h2" and re.fullmatch(r"\s*\d{1,2}\s*", tag.get_text()):
        return [Node("span", {}, inside)]  # The section's number
    return _wrap(tag, inside)


def _children(tag: Tag, depth: int) -> list[Piece]:
    if depth > _DEEPEST:  # Nobody writes this deep. The words stay, without their tags
        text = " ".join(str(part) for part in tag.descendants if type(part) is NavigableString and not any(above.name in _GONE for above in part.parents))
        return [_UNSEEN.sub("", text)]
    made: list[Piece] = []
    for child in tag.children:
        if isinstance(child, Tag):
            made += _element(child, depth)
        elif type(child) is NavigableString:  # Not a comment or a declaration
            if text := re.sub(r"[ \t\r\n\u00a0]+", " ", _UNSEEN.sub("", str(child))):
                made.append(text)
    return made


def parse(html: str) -> list[Piece]:
    """The clean blocks of one sheet."""
    body = BeautifulSoup(html, "lxml").body
    if body is None:
        return []
    return [Node("ul", {}, [piece]) if isinstance(piece, Node) and piece.tag == "li" else piece for piece in _paragraphs(_children(body, 0)) if _filled(piece)]


def _write(piece: Piece) -> str:
    if isinstance(piece, str):
        return escape(piece, quote=False)
    given = "".join(f' {name}="{escape(value)}"' for name, value in piece.attributes.items())
    if piece.tag in ("br", "hr"):
        return f"<{piece.tag}>"
    return f"<{piece.tag}{given}>{''.join(map(_write, piece.children))}</{piece.tag}>"


def clean(html: str) -> str:
    return "".join(map(_write, parse(html)))
