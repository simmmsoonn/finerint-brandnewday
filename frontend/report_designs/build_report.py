"""Writes the Word file: paragraphs, tables, pictures, headers and footers. Needs only Python."""
import json, re, struct, zlib
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

THEMES = json.loads((Path(__file__).with_name("themes.json")).read_text(encoding="utf-8"))
PAGES = {"a4": (210, 297), "letter": (215.9, 279.4)}
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
DOC = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'


class ContentError(Exception):
    """A problem in the content file, worded for the person who wrote it."""


def dxa(mm): return round(mm * 1440 / 25.4)
def emu(mm): return round(mm * 36000)
def clean(s): return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(s))
def esc(s): return escape(clean(s))


def dot(rgb, alpha=255):
    """A one-pixel PNG. Stretched, it makes solid bars and tints that every Word version can show."""
    ch = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    px = b"\0" + bytes.fromhex(rgb) + bytes([alpha])
    return (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + ch(b"IDAT", zlib.compress(px)) + ch(b"IEND", b""))


class Part:
    """One XML part (document, header or footer) with its own relationships."""
    def __init__(self, name): self.name, self.rels, self.xml = name, [], ""
    def rel(self, kind, target, external=False):
        for i, x in enumerate(self.rels, 1):
            if x == (kind, target, external): return f"rId{i}"
        self.rels.append((kind, target, external)); return f"rId{len(self.rels)}"
    def rels_xml(self):
        base = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
        return DOC + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(
            f'<Relationship Id="rId{i}" Type="{base}{k}" Target={quoteattr(t)}{" TargetMode=" + chr(34) + "External" + chr(34) if e else ""}/>'
            for i, (k, t, e) in enumerate(self.rels, 1)) + "</Relationships>"


class Report:
    def __init__(self, spec, theme=None, base=Path("."), pages=None):
        self.s, self.base, self.pages = spec, base, pages or {}
        name = theme or spec.get("theme", "monolith")
        if name not in THEMES: raise ContentError(f"Unknown theme '{name}'. Choose from: {', '.join(THEMES)}")
        self.t, self.theme = THEMES[name], name
        self.flat = " ".join(str(spec.get("title", "")).split())  # title on one line, for headers and file details
        self.kind = spec.get("type", "memo")
        if self.kind not in ("memo", "report"): raise ContentError("type must be 'memo' or 'report'")
        if not spec.get("title"): raise ContentError("The content file needs a title")
        size = str(spec.get("page", "a4")).lower()
        if size not in PAGES: raise ContentError("page must be 'a4' or 'letter'")
        self.pw, self.ph = PAGES[size]
        self.media, self.ids, self.lists, self.heads = {}, 0, 0, []
        self.doc = Part("document"); self.parts = [self.doc]; self.cur = self.doc
        self.doc.rel("styles", "styles.xml"); self.doc.rel("numbering", "numbering.xml"); self.doc.rel("settings", "settings.xml")
        side = self.t["layout"] == "side" and self.kind == "memo"
        self.left, self.right = (self.t["strip_mm"] + 17, 18) if side else (22, 22) if self.kind == "memo" else (25, 25)
        self.top, self.bottom = 16 if side else 20 if self.kind == "memo" else 24, 20
        self.width = self.pw - self.left - self.right

    # ---------- pictures ----------
    def add_media(self, data, ext):
        key = zlib.crc32(data), len(data)
        if key not in self.media: self.media[key] = (f"image{len(self.media) + 1}.{ext}", data)
        return self.cur.rel("image", "media/" + self.media[key][0])


    def pic(self, data, ext, w, h, alt="", crop=(0, 0, 0, 0), at=None):
        """w, h in mm. at=(x, y) puts it behind the text at that point on the page."""
        self.ids += 1; rid = self.add_media(data, ext); cx, cy = max(1, emu(w)), max(1, emu(h))
        l, tp, r, b = (round(c * 100000) for c in crop)
        deco = ('' if alt else '<a:extLst><a:ext uri="{C183D7F6-B498-43B3-948B-1728B52AA6E4}"><adec:decorative '
                'xmlns:adec="http://schemas.microsoft.com/office/drawing/2017/decorative" val="1"/></a:ext></a:extLst>')
        pr = f'<wp:docPr id="{self.ids}" name="Picture {self.ids}" descr={quoteattr(clean(alt))}>{deco}</wp:docPr>'
        g = ('<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
             f'<pic:nvPicPr><pic:cNvPr id="{self.ids}" name="Picture {self.ids}"/><pic:cNvPicPr/></pic:nvPicPr>'
             f'<pic:blipFill><a:blip r:embed="{rid}"/><a:srcRect l="{l}" t="{tp}" r="{r}" b="{b}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
             f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
             '</pic:pic></a:graphicData></a:graphic>')
        if at is None:
            d = f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>{pr}<wp:cNvGraphicFramePr/>{g}</wp:inline>'
        else:
            d = (f'<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="{self.ids}" behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">'
                 f'<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="page"><wp:posOffset>{emu(at[0])}</wp:posOffset></wp:positionH>'
                 f'<wp:positionV relativeFrom="page"><wp:posOffset>{emu(at[1])}</wp:posOffset></wp:positionV>'
                 f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>{pr}<wp:cNvGraphicFramePr/>{g}</wp:anchor>')
        return f"<w:r><w:drawing>{d}</w:drawing></w:r>"


    def block(self, rgb, x, y, w, h, alpha=255): return self.pic(dot(rgb, alpha), "png", w, h, at=(x, y))

    # ---------- text ----------
    def run(self, text, pr=""): return f'<w:r>{"<w:rPr>" + pr + "</w:rPr>" if pr else ""}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'


    def p(self, content, style=None, extra=""):
        ppr = (f'<w:pStyle w:val="{style}"/>' if style else "") + extra
        return f'<w:p>{"<w:pPr>" + ppr + "</w:pPr>" if ppr else ""}{content}</w:p>'

    def gap(self, mm): return self.p("", extra=f'<w:spacing w:before="0" w:after="0" w:line="{max(20, dxa(mm))}" w:lineRule="exact"/>')

    # ---------- tables ----------
    def cell(self, w, content, fill=None, borders="", valign=None, pad=None, span=None):
        mar = "" if pad is None else "<w:tcMar>" + "".join(f'<w:{k} w:w="{dxa(v)}" w:type="dxa"/>' for k, v in zip(("top", "left", "bottom", "right"), pad)) + "</w:tcMar>"
        return (f'<w:tc><w:tcPr><w:tcW w:w="{dxa(w)}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{span}"/>' if span else "") + (f'<w:tcBorders>{borders}</w:tcBorders>' if borders else "")
                + (f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else "") + mar
                + (f'<w:vAlign w:val="{valign}"/>' if valign else "") + f"</w:tcPr>{content}</w:tc>")

    def tbl(self, widths, rows, indent=0, pad=(0, 0, 0, 0)):
        """rows: [(cells_xml, options)] where options may hold 'height' (mm) and 'header'."""
        x = (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(dxa(w) for w in widths)}" w:type="dxa"/><w:tblInd w:w="{dxa(indent)}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
             '<w:tblCellMar>' + "".join(f'<w:{k} w:w="{dxa(v)}" w:type="dxa"/>' for k, v in zip(("top", "left", "bottom", "right"), pad))
             + '</w:tblCellMar><w:tblLook w:val="0020" w:firstRow="1" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="1" w:noVBand="1"/></w:tblPr><w:tblGrid>'
             + "".join(f'<w:gridCol w:w="{dxa(w)}"/>' for w in widths) + "</w:tblGrid>")
        for cells, o in rows:
            x += ('<w:tr><w:trPr><w:cantSplit/>' + (f'<w:trHeight w:val="{dxa(o["height"])}" w:hRule="atLeast"/>' if o.get("height") else "")
                  + ("<w:tblHeader/>" if o.get("header") else "") + f"</w:trPr>{cells}</w:tr>")
        return x + "</w:tbl>"

    def line(self, side, colour, eighths): return f'<w:{side} w:val="single" w:sz="{eighths}" w:space="0" w:color="{colour}"/>'

    # ---------- content blocks ----------


    # ---------- headers, footers and opening pages ----------
    def part(self, kind, content):
        p = Part(f"{kind}{sum(q.name.startswith(kind) for q in self.parts) + 1}"); self.parts.append(p)
        old, self.cur = self.cur, p; p.xml = content(); self.cur = old
        return self.doc.rel(kind, p.name + ".xml")


    def sect(self, refs, first=False, start=None, margins=None, more=""):
        tp, rt, bt, lf = margins or (self.top, self.right, self.bottom, self.left)
        return ("<w:sectPr>" + "".join(f'<w:{k}Reference w:type="{ty}" r:id="{r}"/>' for k, ty, r in refs) + more
                + f'<w:pgSz w:w="{dxa(self.pw)}" w:h="{dxa(self.ph)}"/><w:pgMar w:top="{dxa(tp)}" w:right="{dxa(rt)}" w:bottom="{dxa(bt)}" w:left="{dxa(lf)}" w:header="{dxa(9)}" w:footer="{dxa(9)}" w:gutter="0"/>'
                + (f'<w:pgNumType w:start="{start}"/>' if start is not None else "") + ("<w:titlePg/>" if first else "") + "</w:sectPr>")

    # ---------- the finished file ----------

    def types(self):
        b = "application/vnd.openxmlformats-officedocument.wordprocessingml."
        o = "".join(f'<Override PartName="/word/{p.name}.xml" ContentType="{b}{"document.main" if p is self.doc else p.name.rstrip("0123456789")}+xml"/>' for p in self.parts)
        o += "".join(f'<Override PartName="/word/{k}.xml" ContentType="{b}{k}+xml"/>' for k in ("styles", "numbering", "settings"))
        return (DOC + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="png" ContentType="image/png"/>'
                + o + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')

    def root_rels(self):
        return (DOC + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')

    def core(self):
        return (DOC + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
                f'<dc:title>{esc(self.flat)}</dc:title><dc:creator>{esc(self.s.get("author", ""))}</dc:creator></cp:coreProperties>')

    def numbering(self):
        t = self.t
        lv = lambda i, fmt, txt, col="": (f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{txt}"/><w:lvlJc w:val="left"/>'
                                          f'<w:pPr><w:ind w:left="{340 + 340 * i}" w:hanging="340"/></w:pPr><w:rPr>{col}</w:rPr></w:lvl>')
        b = f'<w:color w:val="{t["head"]}"/>'
        x = f'<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="multilevel"/>{lv(0, "bullet", "•", b)}{lv(1, "bullet", "–", b)}</w:abstractNum>'
        x += f'<w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="multilevel"/>{lv(0, "decimal", "%1.", "<w:b/>" + b)}{lv(1, "lowerLetter", "%2.", b)}</w:abstractNum>'
        x += '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
        x += "".join(f'<w:num w:numId="{n + 2}"><w:abstractNumId w:val="1"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>' for n in range(self.lists))
        return DOC + f"<w:numbering {NS}>{x}</w:numbering>"

    def styles(self):
        t, S = self.t, self.t["size"]; hf = t["head_font"]; hb = "<w:b/>" if t["head_bold"] else ""
        fonts = lambda f: f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}"/>'
        def st(id, name, size=None, before=0, after=0, line=None, rpr="", ppr="", head=False, based="Normal", nxt=None, keep=False, q=True, col=None):
            sp = f'<w:spacing w:before="{round(before * 20)}" w:after="{round(after * 20)}"' + (f' w:line="{round(line * 240)}" w:lineRule="auto"' if line else "") + "/>"
            r = (fonts(hf) if head else "") + (hb if head else "") + rpr + (f'<w:color w:val="{col}"/>' if col else "") + (f'<w:sz w:val="{round(size * 2)}"/><w:szCs w:val="{round(size * 2)}"/>' if size else "")
            pre, post = (ppr.split("|") + [""])[:2]
            return (f'<w:style w:type="paragraph" w:styleId="{id}"><w:name w:val="{name}"/><w:basedOn w:val="{based}"/>' + (f'<w:next w:val="{nxt}"/>' if nxt else "") + ("<w:qFormat/>" if q else "")
                    + f'<w:pPr>{"<w:keepNext/><w:keepLines/>" if keep else ""}{pre}{sp}{post}</w:pPr><w:rPr>{r}</w:rPr></w:style>')
        n = len(self.flat); big = 30 if n <= 48 else 26 if n <= 80 else 22; cov = 44 if n <= 40 else 36 if n <= 80 else 28
        lay = t["layout"]
        if lay == "slant" and self.kind == "memo": big = min(big, 28)
        tabs = f'<w:tabs><w:tab w:val="right" w:pos="{dxa(self.width)}"/></w:tabs>'; toc = f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{dxa(self.width)}"/></w:tabs>'
        x = (f'<w:docDefaults><w:rPrDefault><w:rPr>{fonts(t["font"])}<w:color w:val="{t["ink"]}"/><w:sz w:val="{round(S * 2)}"/><w:szCs w:val="{round(S * 2)}"/><w:lang w:val="{esc(self.s.get("language", "en-GB"))}"/></w:rPr></w:rPrDefault>'
             '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="140" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
             '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/><w:pPr><w:widowControl/></w:pPr></w:style>'
             '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/><w:uiPriority w:val="1"/><w:semiHidden/></w:style>'
             '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:uiPriority w:val="99"/><w:semiHidden/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
             f'<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:rPr><w:color w:val="{t["mark_ink"]}"/><w:u w:val="single"/></w:rPr></w:style>')
        x += st("Title", "Title", big, 0, 11 if lay in ("below", "foot") else 8, .95, head=True, nxt="Normal", col=t["head"], keep=True) + st("Subtitle", "Subtitle", S + 2, 0, 12, 1.1, nxt="Normal", col=t["muted"])
        x += st("CoverTitle", "Cover Title", cov, 0, 12, .95, head=True) + st("CoverSubtitle", "Cover Subtitle", 17, 0, 18, 1.15) + st("CoverMeta", "Cover Details", 12, 0, 2, 1.15)
        x += st("Kicker", "Kicker", S, 0, 5, 1.1, col=t["mark_ink"] if lay in ("foot", "slant") else None) + st("Lead", "Lead", S + 2, 0, 9, 1.15)
        x += st("Heading1", "heading 1", 19 if self.kind == "memo" else 24, 16 if self.kind == "memo" else 22, 6, 1.05, ppr="|<w:outlineLvl w:val=\"0\"/>", head=True, nxt="Normal", keep=True, col=t["head"])
        x += st("Heading2", "heading 2", 15, 14, 4, 1.05, ppr="|<w:outlineLvl w:val=\"1\"/>", head=True, nxt="Normal", keep=True, col=t["mark_ink"])
        x += st("Heading3", "heading 3", S + 1, 10, 3, 1.1, ppr="|<w:outlineLvl w:val=\"2\"/>", rpr="<w:b/>", nxt="Normal", keep=True)
        x += st("ListBullet", "List Bullet", None, 0, 4, 1.12) + st("ListNumber", "List Number", None, 0, 4, 1.12)
        x += st("TableHead", "Table Head", S - .5, 0, 0, 1.05, rpr="<w:b/>", keep=True) + st("TableText", "Table Text", S - .5, 0, 0, 1.05)
        x += st("Caption", "caption", S, 6, 4, 1.1, rpr="<w:b/>") + st("Note", "Note", max(9, S - 1.5), 4, 12, 1.1, col=t["muted"])
        x += st("CalloutNumber", "Callout Number", 34, 0, 0, .9, head=True, rpr="" if t["head_bold"] else "", col=t["on_accent"]) + st("CalloutText", "Callout Text", S + 2.5, 0, 0, 1.08, rpr="<w:b/>", col=t["on_accent"])
        tile = t["numbers"] == "tile"
        x += st("FindingNumber", "Finding Number", 17 if tile else 19, 0, 0, .95, ppr='|<w:jc w:val="center"/>' if tile else "", head=True, col=t["on_accent"] if tile else t["head"] if t.get("mark_shade") else t["mark_ink"])
        x += st("FindingTitle", "Finding Title", S + 1, 0, 1, 1.08, rpr="<w:b/>", keep=True) + st("FindingText", "Finding Text", None, 0, 0, 1.1)
        x += st("BarLabel", "Bar Label", S - .5, 0, 0, 1.05, rpr="<w:b/>") + st("BarNote", "Bar Note", max(9, S - 1.5), 0, 0, 1.05, col=t["muted"]) + st("BarValue", "Bar Value", S + 1, 0, 0, 1.05, ppr='|<w:jc w:val="right"/>', rpr="<w:b/>")
        x += st("Quote", "Quote", S + 2.5, 8, 3, 1.15, ppr=f'<w:pBdr><w:left w:val="single" w:sz="36" w:space="10" w:color="{t["accent"]}"/></w:pBdr>|<w:ind w:left="280"/>') + st("QuoteSource", "Quote Source", max(9, S - 1), 0, 12, 1.1, ppr=f'<w:pBdr><w:left w:val="single" w:sz="36" w:space="10" w:color="{t["accent"]}"/></w:pBdr>|<w:ind w:left="280"/>', col=t["muted"])
        x += st("Picture", "Picture", None, 4, 4, 1)
        x += st("ContentsTitle", "Contents Title", 24, 0, 12, 1.05, head=True, col=t["head"]) + st("TOC1", "toc 1", S + .5, 6, 2, 1.1, ppr=toc, rpr="<w:b/>") + st("TOC2", "toc 2", S, 0, 2, 1.1, ppr=toc + '|<w:ind w:left="280"/>')
        x += st("Header", "header", 9, 0, 0, 1, ppr=tabs, col=t["muted"], q=False) + st("Footer", "footer", 9, 0, 0, 1, ppr=tabs, col=t["muted"], q=False)
        return DOC + f"<w:styles {NS}>{x}</w:styles>"


