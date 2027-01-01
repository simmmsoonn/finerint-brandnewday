"""Shared parts: the page set-up that the designs start from."""
import re
from pathlib import Path
HERE = Path(__file__).resolve().parent
import build_report as B, read_report as R, charts
LEVEL = {'Healthy': '1B7A43', 'Low': '1B7A43', 'Proven': '1B7A43', 'Unproven': 'A85B00', 'Warning': 'A85B00', 'Medium': 'A85B00', 'High': 'B3261E', 'Critical': '7A0F0A', 'Fail': '7A0F0A'}
# number: theme, cover photo, words for a screen reader, theme changes
SET = {1: ('quayside', 'hk_sunset', 'Sunset over Hong Kong harbour', {}),
       2: ('glasshouse', 'glass_blue', 'Glass office tower seen from below', {}),
       3: ('highground', 'peaks', 'Mountain ridge under bright cloud', {'head_bold': True}),
       4: ('coastline', 'sea_calm', 'Calm sea under a pale sky', {}),
       5: ('harbour', 'm4', 'Hong Kong towers at night', {'head_font': 'Aptos', 'head_bold': True}),
       6: ('harbour', 'm1', 'Hong Kong harbour skyline at dusk', {'accent': 'B4442A', 'head_font': 'Aptos', 'head_bold': True}),
       7: ('monolith', 'tower_dark', 'Black and white office tower', {'chart': 'E0AE00'}),
       8: ('glasshouse', 'glass_navy', 'Tall blocks against a deep blue sky', {'accent': '0A2342', 'chart': '0A66AD'})}
T = lambda c: ''.join(t for t, _ in R.one(c)).strip()


class Research(B.Report):
    def __init__(self, d, no):
        theme, self.shot, self.shot_alt, change = SET[no]; self.d, self.no = d, no
        super().__init__({'title': d['title'], 'type': 'report', 'contents': False, 'language': 'en-GB'}, theme)
        self.t = {**self.t, **change}; self.left = self.right = 20; self.top, self.bottom = 25, 22 if no == 7 else 19; self.width = self.pw - 40
        self.rating, _, self.sort = [x.strip() for x in d['header'][0].split('|')]; self.sort = self.sort.replace('memo', 'research')  # these are research reports, not memos

    # words
    def runs(self, rs, pr='', bold='<w:b/>'):
        x = ''
        for t, b in rs:
            for k, part in enumerate(t.split('\n')): x += ('<w:r><w:br/></w:r>' if k else '') + (self.run(part, (bold if b else '') + pr) if part else '')
        return x


    # opening page


    # sections


    # running header and footer

    def footer(self, first=False):
        f = ''.join(f'<w:r>{z}</w:r>' for z in ('<w:fldChar w:fldCharType="begin"/>', '<w:instrText xml:space="preserve"> PAGE </w:instrText>', '<w:fldChar w:fldCharType="separate"/>', '<w:t>1</w:t>', '<w:fldChar w:fldCharType="end"/>'))
        return self.p(self.run(self.d['footer'], '<w:b/>') + '<w:r><w:tab/></w:r>' + f, 'Footer') + self.p(self.run(self.d['header'][2]), 'Footer')


    def save(self, out):
        import zipfile
        NS, DOC = B.NS, B.DOC
        files = {'[Content_Types].xml': self.types(), '_rels/.rels': self.root_rels(), 'docProps/core.xml': self.core(), 'word/styles.xml': self.styles(), 'word/numbering.xml': self.numbering(),
                 'word/settings.xml': DOC + f'<w:settings {NS}><w:zoom w:percent="100"/><w:defaultTabStop w:val="720"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'}
        for p in self.parts:
            tag = {'d': 'document', 'h': 'hdr', 'f': 'ftr'}[p.name[0]]
            files[f'word/{p.name}.xml'] = DOC + f'<w:{tag} {NS}>' + (f'<w:body>{p.xml}</w:body>' if tag == 'document' else p.xml) + f'</w:{tag}>'
            if p.rels: files[f'word/_rels/{p.name}.xml.rels'] = p.rels_xml()
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            for k, v in files.items(): z.writestr(k, v)
            for name, data in self.media.values(): z.writestr('word/media/' + name, data)

    def styles(self):
        t = self.t; S = min(t['size'], 10.5) if t['font'] != 'Tw Cen MT' else 11.5; hf, hb = t['head_font'], '<w:b/>' if t['head_bold'] else ''
        x = super().styles(); n = len(self.d['title']); big = {3: 36, 6: 34}.get(self.no) or (40 if n <= 26 else 34 if n <= 34 else 30)
        def st(id, size, before=0, after=0, line=1.1, rpr='', ppr='', post='', head=False, col=None, keep=False, name=None):
            f = f'<w:rFonts w:ascii="{hf}" w:hAnsi="{hf}" w:cs="{hf}"/>{hb if not rpr else ""}' if head else ''
            return (f'<w:style w:type="paragraph" w:styleId="{id}"><w:name w:val="{name or re.sub("(?<=[a-z])(?=[A-Z])", " ", id)}"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>{"<w:keepNext/><w:keepLines/>" if keep else ""}{ppr}'
                    f'<w:spacing w:before="{round(before * 20)}" w:after="{round(after * 20)}" w:line="{round(line * 240)}" w:lineRule="auto"/>{post}</w:pPr><w:rPr>{f}{rpr}' + (f'<w:color w:val="{col}"/>' if col else '') + f'<w:sz w:val="{round(size * 2)}"/><w:szCs w:val="{round(size * 2)}"/></w:rPr></w:style>')
        tabs = f'<w:tabs><w:tab w:val="right" w:pos="{B.dxa(self.width)}"/></w:tabs>'
        new = {'CoverTop': st('CoverTop', 12, 0, 0, 1, ppr=tabs), 'BadgeLabel': st('BadgeLabel', S, 0, 1, 1, rpr='<w:b/>'), 'Badge': st('Badge', 34 if len(self.rating) < 9 else 25, 0, 0, .95, head=True, rpr='<w:b/>'),
               'CoverTitle': st('CoverTitle', big, 0, 5, .95, head=True, col=t['head'], name='Cover Title'), 'CoverSubtitle': st('CoverSubtitle', 16, 0, 16, 1.1, col=t['muted'], name='Cover Subtitle'),
               'MetricLabel': st('MetricLabel', S - 1, 0, 1, 1.05, rpr='<w:b/>', col=t['muted']), 'MetricNumber': st('MetricNumber', 23, 0, 1, 1, head=True, rpr='<w:b/>', col=t['ink']), 'MetricNumberSmall': st('MetricNumberSmall', 19, 0, 1, 1, head=True, rpr='<w:b/>', col=t['ink']),
               'MetricNote': st('MetricNote', S - 1, 0, 0, 1.08, col=t['muted']), 'PageTitle': st('PageTitle', 28, 0, 5, 1, head=True, col=t['head'], keep=True), 'Verdict': st('Verdict', S + 3, 0, 9, 1.12, rpr='<w:b/>', col=t['mark_ink'] if not t.get('mark_shade') else t['ink']),
               'SideHead': st('SideHead', S + 2.5, 8, 3, 1.05, rpr='<w:b/>', ppr=f'<w:pBdr><w:top w:val="single" w:sz="8" w:space="4" w:color="{t["ink"]}"/></w:pBdr>', keep=True), 'FactLabel': st('FactLabel', S - 1, 0, 0, 1.05, col=t['muted']), 'FactValue': st('FactValue', S - 1, 0, 0, 1.05, rpr='<w:b/>'),
               'RuleText': st('RuleText', S + 1, 0, 0, 1.1), 'VersusText': st('VersusText', S + 2, 0, 0, 1.1, rpr='<w:b/>'), 'ResultText': st('ResultText', S + 1.5, 0, 0, 1, rpr='<w:b/>'),
               'Heading1': st('Heading1', 21, 15, 6, 1.02, head=True, col=t['head'], keep=True, name='heading 1', ppr=f'<w:pBdr><w:top w:val="single" w:sz="18" w:space="7" w:color="{t["accent"]}"/></w:pBdr><w:tabs><w:tab w:val="left" w:pos="{B.dxa(10)}"/></w:tabs>', post=f'<w:ind w:left="{B.dxa(10)}" w:hanging="{B.dxa(10)}"/><w:outlineLvl w:val="0"/>'),
               'TableHead': st('TableHead', S - .5, 0, 0, 1.05, rpr='<w:b/>', keep=True), 'TableText': st('TableText', S - .5, 0, 0, 1.08), 'Caption': st('Caption', S + .5, 7, 4, 1.1, rpr='<w:b/>', keep=True, name='caption'), 'Note': st('Note', max(8.5, S - 1.5), 4, 9, 1.08, col=t['muted']),
               'Footer': st('Footer', 8.5, 0, 0, 1.05, ppr=tabs, col=t['muted'], name='footer')}
        for k in new: x = re.sub(rf'<w:style w:type="paragraph" w:styleId="{k}">.*?</w:style>', '', x)
        return x.replace('</w:styles>', ''.join(new.values()) + '</w:styles>').replace(f'<w:sz w:val="{round(t["size"] * 2)}"/><w:szCs w:val="{round(t["size"] * 2)}"/><w:lang', f'<w:sz w:val="{round(S * 2)}"/><w:szCs w:val="{round(S * 2)}"/><w:lang')


