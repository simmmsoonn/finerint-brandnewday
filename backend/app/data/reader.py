"""Turns a file into numbered pages, in memory only. The real file type is checked, and macros are never run."""
from __future__ import annotations

import io
import re
import warnings
import zipfile
import logging
import os
import threading
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Iterable, Iterator

from bs4 import XMLParsedAsHTMLWarning

from ..settings import config

log = logging.getLogger("finerint")
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)  # SEC inline XBRL is XHTML, and reads correctly as HTML
Transcriber = Callable[[bytes], str]  # Takes a PNG, returns the words on it
MIME = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}
_PARTS = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml", "pptx": "ppt/presentation.xml"}
UNREAD_SCAN = "[This page is a picture, and its words couldn't be read]"
_UNZIPPED_LIMIT = 600 * 1024 * 1024


class Unreadable(Exception):
    """The file can't be read. The message is shown in the document list."""


class Unsupported(Unreadable):
    """Not a kind of file that is accepted at all, so it isn't stored."""


@dataclass
class ReadPage:
    text: str
    label: str | None = None
    scanned: bool = False
    image: bytes | None = None

    def as_row(self) -> dict[str, Any]:
        return {"text": self.text, "label": self.label, "scanned": self.scanned, "image": self.image}


@dataclass
class ReadResult:
    kind: str
    pages: list[ReadPage] = field(default_factory=list)
    problem: str | None = None


def real_type(content: bytes) -> str:
    """The type from the file's own bytes, never from its name."""
    if content[:1024].lstrip()[:5] == b"%PDF-":
        return "pdf"
    if content[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                infos = archive.infolist()
                names = {info.filename for info in infos}
                if sum(info.file_size for info in infos) > _UNZIPPED_LIMIT or len(infos) > 20000:
                    raise Unsupported("This file unpacks to an unsafe size")
        except (zipfile.BadZipFile, NotImplementedError, ValueError, OSError) as error:
            raise Unreadable("This file is damaged") from error
        if any(name.lower().endswith("vbaproject.bin") for name in names):
            raise Unsupported("This file contains macros. Save it without macros and upload it again")
        for kind, part in _PARTS.items():
            if part in names:
                return kind
    if content[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise Unreadable("This is an old Office file or is password-protected. Save it as DOCX, XLSX or PPTX without a password")
    raise Unsupported("Only PDF, DOCX, XLSX and PPTX files can be read")


def read_file(content: bytes, transcribe: Transcriber | None = None, *, limit_mb: int | None = None) -> ReadResult:
    """limit_mb: the largest file. An upload's limit if left out. A report from the company's own site may be larger."""
    limit_mb = limit_mb or config()["limits"]["upload_mb"]
    if not content:
        raise Unsupported("This file is empty")
    if len(content) > limit_mb * 1024 * 1024:
        raise Unsupported(f"This file is larger than {limit_mb} MB")
    kind = real_type(content)
    try:
        pages = {"pdf": lambda: _pdf(content, transcribe), "docx": lambda: _docx(content), "xlsx": lambda: _xlsx(content), "pptx": lambda: _pptx(content)}[kind]()
    except Unreadable:
        raise
    except Exception as error:  # Any parser error means a damaged file. Its message could hold document text.
        raise Unreadable(f"This {kind.upper()} file couldn't be read ({type(error).__name__})") from error
    if not any(page.text.strip() for page in pages):
        scanned = any(page.scanned for page in pages)
        return ReadResult(kind, pages, "The pages are scanned and their words couldn't be read" if scanned else "No text was found in this file")
    for page in pages:
        if page.scanned and not page.text.strip():
            page.text = UNREAD_SCAN  # Never an empty page: what it says isn't known
    return ReadResult(kind, pages)


# ------------------------------------------------------------------ PDF
def _pdf(content: bytes, transcribe: Transcriber | None) -> list[ReadPage]:
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    limits = config()["limits"]
    pages: list[ReadPage] = []
    scans: list[int] = []
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            if len(pdf.pages) > limits["max_pages_per_document"]:
                raise Unreadable(f"This PDF has more than {limits['max_pages_per_document']} pages")
            count = len(pdf.pages)
            read = _read_together(content, count) or _read_pages(pdf, range(count))
            pages = [ReadPage(text) for _, text, _ in read]
            scans = [index for index, _, scanned in read if scanned]
    except (PDFPasswordIncorrect, PdfminerException) as error:
        if isinstance(error, PDFPasswordIncorrect) or isinstance(error.args[0] if error.args else None, PDFPasswordIncorrect):
            raise Unreadable("This PDF is password-protected") from error
        raise
    if scans:
        for index, image in _pictures(content, scans[: limits["scanned_pages_per_document"]]):
            pages[index].scanned, pages[index].image = True, image
        if transcribe:
            pictures = [pages[index] for index in scans if pages[index].image]
            with ThreadPoolExecutor(config()["model_call"]["concurrency"]) as pool:
                for page, words in zip(pictures, pool.map(transcribe, [page.image for page in pictures])):
                    page.text = words.strip() or page.text
        for index in scans[limits["scanned_pages_per_document"]:]:
            pages[index].scanned = True
    return pages


def _read_pages(pdf: Any, indexes: Iterable[int]) -> list[tuple[int, str, bool]]:
    """(index, text, whether it looks scanned) of each page."""
    read = []
    for index in indexes:
        page = pdf.pages[index]
        text = _page_text(page)
        read.append((index, text, len(re.sub(r"\s", "", text)) < 20 and bool(page.images)))
        page.close()
    return read


def _read_share(content: bytes, first: int, step: int) -> list[tuple[int, str, bool]]:
    """Every step-th page, in a process of its own. The file comes through memory and is never written to the disk."""
    import pdfplumber
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return _read_pages(pdf, range(first, len(pdf.pages), step))


_helpers: ProcessPoolExecutor | None = None
_helpers_lock = threading.Lock()


def _read_together(content: bytes, count: int) -> list[tuple[int, str, bool]] | None:
    """The same as _read_pages, with the pages shared out over several processor cores. None if that isn't worth it or didn't work.

    An annual report of 282 pages is half a minute of pure computing. Threads can't share that in Python, so four reports took over two minutes.
    """
    global _helpers
    workers = min(config()["limits"]["pdf_readers"], (os.cpu_count() or 1) - 1)
    if workers < 2 or count < config()["limits"]["pdf_pages_to_share"]:
        return None
    try:
        with _helpers_lock:
            if _helpers is None:
                _helpers = ProcessPoolExecutor(workers)
            shares = [_helpers.submit(_read_share, content, first, workers) for first in range(workers)]
        read = sorted(page for share in shares for page in share.result())
        return read if [index for index, _, _ in read] == list(range(count)) else None
    except Exception as error:  # noqa: BLE001 - read in this process instead, which also finds out what is wrong with the file
        log.warning("The pages couldn't be shared out (%s), so they are read one by one", type(error).__name__)
        with _helpers_lock:
            if isinstance(error, (OSError, RuntimeError)):  # The helpers themselves are gone
                _helpers = None
        return None


def _page_text(page: Any) -> str:
    """The page's text, one column after the other if it is printed in two columns of prose.

    Read straight across, the lines of two columns are mixed, and no sentence can be quoted. ICBC's statement about its penalties
    was lost that way. A table keeps its rows: it has figures on the right, and lines that cross the middle.
    """
    whole = (page.extract_text() or "").strip()
    if len(whole) < 1200:
        return whole
    words = page.extract_words()
    middle = _gutter(words, float(page.width))
    if middle is None:
        return whole
    sides = [(page.crop((left, 0, right, page.height)).extract_text() or "").strip() for left, right in ((0, middle), (middle, page.width))]
    return "\n".join(sides) if all(sides) else whole


def _gutter(words: list[dict[str, Any]], width: float) -> float | None:
    """The middle of an empty strip between two columns of prose, or None."""
    lines: dict[int, list[dict[str, Any]]] = {}
    for word in words:
        lines.setdefault(round(word["top"] / 3), []).append(word)
    best = None
    for step in range(42, 59):
        x = width * step / 100
        crossing = sum(any(word["x0"] < x + 3 and word["x1"] > x - 3 for word in line) for line in lines.values())
        if best is None or crossing < best[0]:
            best = (crossing, x)
    crossing, x = best
    if crossing > max(1, len(lines) * 0.04):
        return None
    left, right = [word for word in words if word["x1"] <= x], [word for word in words if word["x0"] >= x]

    def is_prose(side: list[dict[str, Any]]) -> bool:
        text = [word["text"] for word in side]
        figures = sum(bool(re.search(r"\d", word)) for word in text)
        starts = {round(word["top"] / 3) for word in side}
        return len(text) >= 60 and figures / len(text) < 0.15 and len(text) / max(1, len(starts)) >= 3.5
    return x if is_prose(left) and is_prose(right) else None


def _pictures(content: bytes, indexes: list[int]) -> Iterator[tuple[int, bytes]]:
    import pypdfium2

    document = pypdfium2.PdfDocument(content)
    try:
        for index in indexes:
            page = document[index]
            scale = min(2.0, 2200 / max(page.get_size()))
            picture = page.render(scale=scale).to_pil().convert("RGB")
            buffer = io.BytesIO()
            picture.save(buffer, "PNG", optimize=True)
            page.close()
            yield index, buffer.getvalue()
    finally:
        document.close()


# ------------------------------------------------------------------ Word
def _docx(content: bytes) -> list[ReadPage]:
    import docx
    from docx.table import Table

    document = docx.Document(io.BytesIO(content))
    blocks: list[str] = []
    for item in document.iter_inner_content():
        if isinstance(item, Table):
            blocks.append(table_text([[cell.text for cell in row.cells] for row in item.rows]))
        else:
            broken = any('w:type="page"' in run._element.xml for run in item.runs)
            if broken:
                blocks.append("\f")
            if item.text.strip():
                blocks.append(item.text.strip())
    return [ReadPage(text, f"Part {number}") for number, text in enumerate(split_blocks(blocks), 1)]


# ------------------------------------------------------------------ Excel
def cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat(" ")
    if isinstance(value, float):  # Excel stores numbers this way. repr gives the shortest exact text, and no maths is done
        return format(Decimal(repr(value)), "f").rstrip("0").rstrip(".") if value % 1 else str(int(value))
    return str(value).strip()


def _xlsx(content: bytes) -> list[ReadPage]:
    import openpyxl

    book = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True, keep_links=False)
    pages: list[ReadPage] = []
    try:
        for sheet in book.worksheets:
            rows = []
            for row in sheet.iter_rows(values_only=True):
                cells = [cell_text(value) for value in row]
                if any(cells):
                    rows.append(cells)
            for part, text in enumerate(split_blocks([table_text(rows)] if rows else []), 1):
                pages.append(ReadPage(text, sheet.title if part == 1 else f"{sheet.title} (part {part})"))
    finally:
        book.close()
    return pages


# ------------------------------------------------------------------ PowerPoint
def _pptx(content: bytes) -> list[ReadPage]:
    import pptx

    pages = []
    for number, slide in enumerate(pptx.Presentation(io.BytesIO(content)).slides, 1):
        parts = list(_shapes(slide.shapes))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame and slide.notes_slide.notes_text_frame.text.strip():
            parts.append(f"Notes: {slide.notes_slide.notes_text_frame.text.strip()}")
        title = slide.shapes.title.text.strip() if slide.shapes.title is not None else ""
        pages.append(ReadPage("\n".join(parts), f"Slide {number}{f': {title[:80]}' if title else ''}"))
    return pages


def _shapes(shapes: Iterable[Any]) -> Iterator[str]:
    for shape in shapes:
        if shape.shape_type == 6:  # A group
            yield from _shapes(shape.shapes)
        elif shape.has_text_frame and shape.text_frame.text.strip():
            yield shape.text_frame.text.strip()
        elif getattr(shape, "has_table", False) and shape.has_table:
            yield table_text([[cell.text for cell in row.cells] for row in shape.table.rows])
        elif getattr(shape, "has_chart", False) and shape.has_chart:
            chart = shape.chart
            rows = [["", *[str(category) for category in chart.plots[0].categories]]]
            rows += [[series.name, *[cell_text(value) for value in series.values]] for plot in chart.plots for series in plot.series]
            yield table_text(rows)


# ------------------------------------------------------------------ HTML filings and web pages
_BREAK = re.compile(r"page-break-(before|after)\s*:\s*always|break-(before|after)\s*:\s*page", re.I)
_BLOCKS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "section", "article", "blockquote", "dd", "dt", "td", "th", "center", "pre", "hr"}


def html_blocks(content: bytes | str) -> list[str]:
    """Text blocks in reading order. Tables keep their rows, and \\f marks a page break."""
    from bs4 import BeautifulSoup, Comment, NavigableString, Tag

    soup = BeautifulSoup(content, "lxml")
    for tag in soup(["script", "style", "noscript", "template", "svg", "iframe", "ix:header", "head"]):
        tag.decompose()
    blocks: list[str] = []
    line: list[str] = []

    def finish() -> None:
        text = re.sub(r"\s+", " ", _INVISIBLE.sub("", "".join(line))).strip()
        line.clear()
        if text:
            blocks.append(text)

    def look(child: Tag, tiny: bool) -> tuple[bool, bool]:
        """Whether a tag is hidden, and whether its own words have no size. A size of 0 is inherited until a tag inside sets another:
        HSBC's annual report has 0 on every page and a real size on every line."""
        style = str(child.get("style") or "")
        if child.has_attr("hidden") or re.search(r"display\s*:\s*none|(?<!-)visibility\s*:\s*hidden", style, re.I):
            return True, tiny
        size = re.search(r"(?<![-\w])font-size\s*:\s*([\d.]+)", style, re.I)
        return False, not size.group(1).strip("0.") if size else tiny

    def words(tag: Tag, tiny: bool) -> str:
        parts = []
        for child in tag.children:
            if isinstance(child, Tag):
                hidden, small = look(child, tiny)
                parts.append(" " if hidden else words(child, small))
            elif isinstance(child, NavigableString) and not isinstance(child, Comment) and not tiny:
                parts.append(str(child))
        return " ".join(parts)

    def walk(tag: Tag, tiny: bool = False) -> None:
        for child in tag.children:
            if isinstance(child, Comment):
                continue
            if isinstance(child, NavigableString):
                if not tiny:
                    line.append(str(child))
                continue
            if not isinstance(child, Tag):
                continue
            style = str(child.get("style") or "")
            hidden, small = look(child, tiny)
            if hidden:
                continue  # Hidden words are never evidence
            broken = _BREAK.search(style)
            if broken and "before" in broken.group(0).lower():
                finish()
                blocks.append("\f")
            if child.name == "table" and not child.find("table"):
                finish()
                rows = [[re.sub(r"\s+", " ", words(cell, look(cell, small)[1])).strip() for cell in row.find_all(["td", "th"]) if not look(cell, small)[0]] for row in child.find_all("tr")]
                if text := table_text(rows):
                    blocks.append(text)
            elif child.name == "br":
                line.append("\n")
            else:
                if child.name in _BLOCKS:
                    finish()
                walk(child, small)
                if child.name in _BLOCKS:
                    finish()
            if broken and "after" in broken.group(0).lower():
                finish()
                blocks.append("\f")

    walk(soup.body or soup)
    finish()
    return blocks


def html_pages(content: bytes | str) -> list[ReadPage]:
    return [ReadPage(text) for text in split_blocks(html_blocks(content))]


# ------------------------------------------------------------------ shared
_INVISIBLE = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u00ad]")  # SEC tables hold thousands of these


def table_text(rows: list[list[str]]) -> str:
    """One line for each row, with empty cells left out and split brackets or currency signs joined: ( | 55.8 | ) becomes (55.8)."""
    lines = []
    for row in rows:
        cells: list[str] = []
        for cell in (re.sub(r"\(\s+(?=[\d.])|(?<=[\d%])\s+(?=\))", lambda gap: gap.group(0).strip(), re.sub(r"\s+", " ", _INVISIBLE.sub("", cell)).strip()) for cell in row):
            if not cell or (cells and cell == cells[-1] and not re.search(r"\d", cell)):
                continue  # Merged cells repeat their words
            if cells and (re.fullmatch(r"[)%\]]+", cell) or re.fullmatch(r"[($\[]|US\$|HK\$|RMB|¥", cells[-1]) and re.match(r"[\d(.-]", cell)):
                cells[-1] += cell
            else:
                cells.append(cell)
        if cells:
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def split_blocks(blocks: list[str]) -> list[str]:
    """Pages of a readable size. Breaks in the document are kept, small pages are joined, and long tables repeat their heading."""
    limit = config()["limits"]["page_characters"]
    pages: list[str] = []
    current: list[str] = []
    size = 0

    def flush() -> None:
        nonlocal size
        if current:
            pages.append("\n".join(current))
        current.clear()
        size = 0

    for block in blocks:
        if block == "\f":
            if size > limit // 2:
                flush()
            continue
        for piece in _pieces(block, limit):
            if size and size + len(piece) > limit * 5 // 4:
                flush()
            current.append(piece)
            size += len(piece) + 1
    flush()
    return pages


def _pieces(block: str, limit: int) -> Iterator[str]:
    if len(block) <= limit * 3 // 2:
        yield block
        return
    lines = block.split("\n")
    if len(lines) == 1:
        for start in range(0, len(block), limit):
            yield block[start:start + limit]
        return
    heading = "\n".join(lines[:4]) if len("\n".join(lines[:4])) < limit // 5 else ""
    part: list[str] = []
    size = 0
    first = True
    for line in lines:
        if size + len(line) > limit and part:
            yield ("" if first or not heading else f"{heading}\n(table continues)\n") + "\n".join(part)
            part, size, first = [], 0, False
        part.append(line)
        size += len(line) + 1
    if part:
        yield ("" if first or not heading else f"{heading}\n(table continues)\n") + "\n".join(part)


def file_date(content: bytes) -> date | None:
    """The day a PDF was last changed, from the file itself. It can't have been published earlier."""
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            stamps = [str((pdf.metadata or {}).get(name) or "") for name in ("ModDate", "CreationDate")]
        days = [date(int(match[1]), int(match[2]), int(match[3])) for stamp in stamps if (match := re.match(r"(?:D:)?(20\d\d)(\d\d)(\d\d)", stamp))]
    except Exception:  # A damaged header only means that the date isn't known
        return None
    return max(days, default=None)


def published_date(content: bytes | str) -> date | None:
    """The date a web page says it was published, from its own metadata."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(content, "lxml")
    for name in ("article:published_time", "og:published_time", "datePublished", "publishdate", "pubdate", "date", "DC.date.issued", "parsely-pub-date"):
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"itemprop": name})
        if tag and (found := to_date(str(tag.get("content") or ""))):
            return found
    for script in soup.find_all("script", type="application/ld+json"):
        if (match := re.search(r'"datePublished"\s*:\s*"([^"]+)"', script.string or "")) and (found := to_date(match.group(1))):
            return found
    tag = soup.find("time", attrs={"datetime": True})
    return to_date(str(tag["datetime"])) if tag else None


def to_date(text: str | None) -> date | None:
    if not text:
        return None
    if match := re.search(r"(\d{4})-(\d{2})-(\d{2})", text):
        try:
            return date(*(int(part) for part in match.groups()))
        except ValueError:
            return None
    from email.utils import parsedate_to_datetime

    try:
        return parsedate_to_datetime(text).date()
    except (ValueError, TypeError):
        return None
