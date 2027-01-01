"""Shared parts: tables with rules only, and wide page margins."""
import re
from build_research import B
from new_format import New
import engine as E

BLUE, INK, WH = '1F3FD6', '11131A', '<w:color w:val="FFFFFF"/>'
LOOK = dict(font='Arial', head_font='Arial', head_bold=True, size=10, ink=INK, head=INK, muted='565B68', rule='C9CDD8', accent=BLUE, on_accent='FFFFFF', mark_ink=BLUE, bar='B9C3F3', chart=BLUE, tint='EEF0FA', page='FFFFFF', good='1B7A43', warn='A85B00', bad='B3261E')


class Poster(New):
    # tables: rules only, no filled header row
    head_fill = None; head_ink = None; row_rule = None; top_rule = None; zebra = None; head_rule = 8; dots = False; bars = (); bar_ink = 'chart'; heat = (); pad_y = 1.3; end_rule = 0; S = 10; wide = 1.06
    widths = E.Template.widths; _table = E.Template.table; IND = 40

    def __init__(self, c):
        super().__init__(c); self.t = {**self.t, **LOOK, 'mark_shade': None}; self.left = self.right = 18; self.top, self.bottom = 21, 20; self.width = self.pw - 36; self.inset = False

    def table(self, rows, noted=False):
        x = self._table(rows, self.width, noted); two = B.dxa(2)  # first column starts at the page margin
        return re.sub(r'(</w:trPr><w:tc>(?:(?!</w:tcMar>).)*?)<w:left w:w="\d+" w:type="dxa"/>(.*?)<w:right w:w="\d+" w:type="dxa"/>', rf'\1<w:left w:w="0" w:type="dxa"/>\2<w:right w:w="{two}" w:type="dxa"/>', x)
    def p(self, content, style=None, extra=''):
        if self.inset: style = {None: 'BodyInset', 'Note': 'NoteInset'}.get(style, style)
        return super().p(content, style, extra)
    def gap(self, mm):
        keep, self.inset = self.inset, False; x = super().gap(mm); self.inset = keep; return x


    def footer(self, first=False):
        x = super().footer(); return re.sub(r'<w:r>(?:<w:rPr>(.*?)</w:rPr>)?', lambda m: f'<w:r><w:rPr>{m[1] or ""}{WH}</w:rPr>', x) if first else x

    def styles(self):
        x = super().styles(); t = self.t; D = B.dxa; rf = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>'
        def st(id, size, before=0, after=0, line=1.1, bold=False, c=None, ppr='', post='', keep=False, name=None):
            return (f'<w:style w:type="paragraph" w:styleId="{id}"><w:name w:val="{name or re.sub("(?<=[a-z])(?=[A-Z])", " ", id)}"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>{"<w:keepNext/><w:keepLines/>" if keep else ""}{ppr}<w:spacing w:before="{round(before * 20)}" w:after="{round(after * 20)}" w:line="{round(line * 240)}" w:lineRule="auto"/>{post}</w:pPr>'
                    f'<w:rPr>{rf}{"<w:b/>" if bold else ""}' + (f'<w:color w:val="{c}"/>' if c else '') + f'<w:sz w:val="{round(size * 2)}"/><w:szCs w:val="{round(size * 2)}"/></w:rPr></w:style>')
        tabs = f'<w:tabs><w:tab w:val="right" w:pos="{D(self.width)}"/></w:tabs>'; ind = f'<w:ind w:left="{D(self.IND)}"/>'; S = self.S
        new = {'CoverTop': st('CoverTop', 11, ppr=tabs), 'CoverTitle': st('CoverTitle', 46, 0, 7, .92, True), 'CoverSubtitle': st('CoverSubtitle', 16, 0, 20, 1.12), 'Badge': st('Badge', 58 if len(self.rating) < 7 else 30, 0, 0, .9, True),
               'MetricLabel': st('MetricLabel', 9.5, 0, 2, 1.05, True), 'MetricNumber': st('MetricNumber', 20, 0, 1, 1, True), 'MetricNote': st('MetricNote', 9.5, 0, 0, 1.1),
               'Eyebrow': st('Eyebrow', 12, 0, 5, 1, True, t['accent'], keep=True), 'Verdict': st('Verdict', 19, 0, 14, 1.1, True, keep=True), 'GroupHead': st('GroupHead', 11.5, 0, 4, 1, True, t['accent'], keep=True), 'BigNumber': st('BigNumber', 30, 0, 3, 1, True, t['accent'], keep=True),
               'SideHead': st('SideHead', 11, 5, 3, 1.1, True, keep=True), 'FactLabel': st('FactLabel', 8, 0, 2, 1.05, c=t['muted']), 'FactNumber': st('FactNumber', 13, 0, 0, 1, True), 'RuleHead': st('RuleHead', 12, 0, 0, 1.1, True), 'RuleText': st('RuleText', 10.5, 0, 0, 1.15),
               'Heading1': st('Heading1', 20, 15, 7, 1.02, True, t['ink'], ppr=f'<w:pBdr><w:top w:val="single" w:sz="24" w:space="8" w:color="{t["ink"]}"/></w:pBdr><w:tabs><w:tab w:val="left" w:pos="{D(self.IND)}"/></w:tabs>', post=f'<w:ind w:left="{D(self.IND)}" w:hanging="{D(self.IND)}"/><w:outlineLvl w:val="0"/>', keep=True, name='heading 1'),
               'BodyInset': st('BodyInset', S + .5, 0, 7, 1.18, post=ind), 'NoteInset': st('NoteInset', 8.5, 4, 9, 1.12, c=t['muted'], post=ind), 'Caption': st('Caption', 10.5, 7, 4, 1.1, True, keep=True, name='caption')}
        for k in new: x = re.sub(rf'<w:style w:type="paragraph" w:styleId="{k}">.*?</w:style>', '', x)
        return x.replace('</w:styles>', ''.join(new.values()) + '</w:styles>')


