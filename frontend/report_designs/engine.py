"""Shared parts of the designs in github_six.py: tables, photos, pages and text styles."""
import io, re, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
import charts, build_report as B, read_report as R
T = lambda c: ''.join(t for t, _ in R.one(c)).strip()
RANK = {'Healthy': 0, 'Low': 0, 'Proven': 0, 'Warning': 1, 'Medium': 1, 'Unproven': 1, 'High': 2, 'Critical': 2, 'Fail': 2}
WHITE = '<w:color w:val="FFFFFF"/>'; NB = '\u00a0'
col = lambda c: f'<w:color w:val="{c}"/>'
sz = lambda n: f'<w:sz w:val="{round(n * 2)}"/><w:szCs w:val="{round(n * 2)}"/>'
NUM = re.compile(r'^[(+\-–−]?\s*(?:[A-Z]{2,3}\$?|[A-Z]?\$|RMB)?\s?[\d.,]+\s?(?:%|x|bn|m|k|years?|points?)?\)?$')


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def mix(a, b, k): return ''.join(f'{round(x + (y - x) * k):02X}' for x, y in zip(rgb(a), rgb(b)))


def photo(name): return Image.open(HERE / 'photos' / f'{name}.jpg').convert('RGB')


def crop(im, want, cx=.5, cy=.5, zoom=1):
    """Cut a photo to width / height = want, around the point (cx, cy)."""
    w, h = im.size; cw, ch = (h * want, h) if w / h > want else (w, w / want); cw, ch = cw / zoom, ch / zoom
    x = min(max(0, cx * w - cw / 2), w - cw); y = min(max(0, cy * h - ch / 2), h - ch); return im.crop(tuple(map(round, (x, y, x + cw, y + ch))))


def fade(im, ink, stops):
    """Blend towards a colour from top to bottom. stops: [(height 0-1, strength 0-1)]"""
    h = im.size[1]; m = Image.new('L', (1, h))
    for y in range(h):
        k = y / (h - 1); a, b = next(((p, q) for p, q in zip(stops, stops[1:]) if p[0] <= k <= q[0]), (stops[-1], stops[-1]))
        m.putpixel((0, y), round(255 * (a[1] + (b[1] - a[1]) * ((k - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0))))
    return Image.composite(Image.new('RGB', im.size, '#' + ink), im, m.resize(im.size))


class Template(B.Report):
    no = 0; name = ''; page = (210, 297); margins = (25, 20, 20, 20); look = {}; S = 10.5; short = {}

    # ---- words
    def runs(self, rs, pr='', bold='<w:b/>'):
        x = ''
        for t, b in rs:
            for k, part in enumerate(t.split('\n')): x += ('<w:r><w:br/></w:r>' if k else '') + (self.run(part, (bold if b else '') + pr) if part else '')
        return x
    def lead(self, rs, c=None, pr=''):
        """Text that opens with a bold label: the label takes the accent colour."""
        if rs and rs[0][1] and len(rs) > 1 and len(rs[0][0]) < 90: return self.run(rs[0][0], '<w:b/>' + col(c or self.t['mark_ink'])) + self.runs(rs[1:], pr)
        return self.runs(rs, pr)
    def bullets(self, ps, c=None, pr='', style='ListBullet'):
        return ''.join(self.p(self.lead(p['runs'], c, pr), style, '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>') if 'Bullet' in p['style'] else self.p(self.lead(p['runs'], c, pr)) for p in ps)
    def field(self, code, shown='', pr=''):
        pr = f'<w:rPr>{pr}</w:rPr>' if pr else ''; f = lambda z: f'<w:r>{pr}{z}</w:r>'
        return f('<w:fldChar w:fldCharType="begin"/>') + f(f'<w:instrText xml:space="preserve"> {code} </w:instrText>') + f('<w:fldChar w:fldCharType="separate"/>') + f(f'<w:t xml:space="preserve">{B.esc(shown)}</w:t>') + f('<w:fldChar w:fldCharType="end"/>')
    tab = '<w:r><w:tab/></w:r>'
    def mark_head(self, n, content):
        """A bookmark, so links and Word's own navigation can find the section."""
        return f'<w:bookmarkStart w:id="{int(n) + 100}" w:name="Section{n}"/>{content}<w:bookmarkEnd w:id="{int(n) + 100}"/>'
    def art(self, im, w, h, at=None, alt='', q=88):
        b = io.BytesIO(); im.save(b, 'JPEG', quality=q, dpi=(200, 200)); return self.pic(b.getvalue(), 'jpeg', w, h, alt, at=at)
    def level(self, word):
        c = (self.t['good'], self.t['warn'], self.t['bad'])[RANK[word]]; return self.run(f'{NB}{word}{NB}', f'<w:b/>{WHITE}<w:shd w:val="clear" w:color="auto" w:fill="{c}"/>')

    # ---- tables
    head_fill = None; head_ink = None; row_rule = None; top_rule = None; zebra = None; head_rule = 12; dots = False; bars = (); bar_ink = 'chart'; heat = (); pad_y = 1.5; end_rule = 0; fig_h = 62
    def widths(self, rows, W):
        h = [T(c) for c in rows[0]]; n = len(h); k = W / 170
        size = [max(len(T(r[j])) for r in rows) for j in range(n)]; w = [min(max(s, 9), 75 if h[0] == 'No.' else 46) for s in size]
        res = max([len(T(r[h.index('Result')])) for r in rows[1:]], default=0) if 'Result' in h else 0
        fixed = {'Level': 22, 'Severity': 22, 'Likelihood': 45 if self.dots else 25, 'No.': 11, 'Page': 15}
        fixed.update({z: 38 for z in self.bars})
        if 'Result' in h: fixed['Result'] = 31 if res > 10 else 28 if res > 7 else 21
        fx = {j: fixed[z] for j, z in enumerate(h) if z in fixed}; rest = W - sum(fx.values()); free = sum(v for j, v in enumerate(w) if j not in fx)
        em = self.S / 10.5 * getattr(self, 'wide', 1)
        least = [min(34, 2.1 * em * max(len(z) for r in rows for z in ([T(r[j])] if len(T(r[j])) < 12 and r is not rows[0] else re.split(r'[\s/]', T(r[j])))) + 5) if j not in fx else 0 for j in range(n)]
        ws = [fx[j] if j in fx else rest * w[j] / free for j in range(n)]
        for _ in range(6):
            short = {j for j in range(n) if j not in fx and ws[j] < least[j]}
            if not short: break
            big = {j for j in range(n) if j not in fx and ws[j] > least[j] + 1}; need = sum(least[j] - ws[j] for j in short); pool = sum(ws[j] - least[j] for j in big)
            if pool <= 0: break
            ws = [least[j] if j in short else ws[j] - need * (ws[j] - least[j]) / pool if j in big else ws[j] for j in range(n)]
        return ws
    def table(self, rows, W, noted=False):
        t = self.t; h = [T(c) for c in rows[0]]; body = rows[1:]; n = len(h)
        if n == 4 and h[2] == 'Likely reason' and len(body) == 1: return self.versus(h, body[0], W)
        right = [j > 0 and any(T(r[j]) for r in body) and sum(bool(NUM.match(T(r[j]))) or T(r[j]) in ('', '–', '—') or h[j] in ('Change', 'Weight') for r in body) >= len(body) * .7 and h[j] not in ('Page', 'Result') for j in range(n)]
        ws = self.widths(rows, W); split = self.dots and 'Likelihood' in h and h.index('Likelihood'); keep = len(body) <= 9; hi = self.head_ink or t['ink']; out = []
        steps = ['Low', 'Medium', 'High']
        def vals(j): return [float(re.sub(r'[^\d.]', '', T(r[j])) or 0) * (-1 if re.match(r'[−\-(]', T(r[j])) else 1) if re.search(r'\d', T(r[j])) else None for r in body]
        for i, r in enumerate(rows):
            top = i == 0; stay = '<w:keepNext/>' if top or (keep and (r is not body[-1] or noted)) else ''; x = ''; fill = self.head_fill if top else self.zebra if self.zebra and i % 2 == 0 else None
            line = (self.line('bottom', t['ink'] if self.head_fill is None else self.head_fill, self.head_rule) if self.head_rule else '') if top else self.line('bottom', t['ink'], self.end_rule) if self.end_rule and r is body[-1] else self.line('bottom', self.row_rule or t['rule'], 4) if self.row_rule != '' else ''
            if top and self.top_rule: line = self.line('top', t['accent'], self.top_rule) + line
            for j, c in enumerate(r):
                txt = T(c); jc = '<w:jc w:val="right"/>' if right[j] and h[j] not in self.bars else ''; bg = fill; w = ws[j]; pad = (self.pad_y, 2, self.pad_y, 0 if j == 0 and not (self.zebra or self.head_fill) else 2)
                if j == split and split:  # one narrow column for each step, with a dot in the right one
                    for q, s in enumerate(steps):
                        z = self.p(self.run(s if top else '●' if s == txt else '', (col(hi) if top else col((t['good'], t['warn'], t['bad'])[q]) + sz(13))), 'TableHead' if top else 'Dot', stay + '<w:jc w:val="center"/>')
                        x += self.cell(ws[split] / 3, z, bg if top else t['tint'], line + ('' if top else self.line('left', 'FFFFFF', 12)), 'bottom' if top else 'center', (self.pad_y, 0, self.pad_y, 0))
                    continue
                if top: z = self.p(self.run(txt, col(hi)), 'TableHead', stay + jc)
                elif txt in RANK and h[j] in ('Level', 'Severity', 'Likelihood', 'Impact', 'Result'): z = self.p(self.level(txt), 'TableText', stay)
                elif h[j] == 'Result' and 'Level' in h: z = self.p(self.runs(R.one(c), bold=''), 'ResultText', stay)
                elif h[j] in self.bars and right[j] and vals(j)[i - 1]:
                    v = vals(j); bw = max(.8, (w - 19) * abs(v[i - 1]) / max(abs(q) for q in v if q)); z = self.p(self.pic(B.dot(t[self.bar_ink]), 'png', bw, 3.2) + self.run('  ' + txt), 'TableText', stay)
                else:
                    pr = ''
                    if h[j] in self.heat and txt and vals(j)[i - 1] is not None and re.match(r'[+−]', txt):
                        v = vals(j); k = abs(v[i - 1]) / max(abs(q) for q in v if q is not None); base = t['good'] if v[i - 1] > 0 else t['bad']; bg = mix(t.get('page', 'FFFFFF'), base, .12 + .78 * k)
                        pr = '<w:b/>' + (WHITE if k > .55 else col(t['ink']))
                    z = self.p(self.runs(R.one(c), pr), 'TableText', stay + jc)
                x += self.cell(w, z, bg, line, 'bottom' if top else 'center' if 'Level' in h or any(right) or split else None, pad)
            out.append((x, {'header': top}))
        return self.tbl(ws[:split] + [ws[split] / 3] * 3 + ws[split + 1:] if split else ws, out)
    def versus(self, h, r, W):
        t = self.t; g = 4; w = (W - g) / 2; kn = '<w:keepNext/>'
        box = lambda j: self.cell(w, self.p(self.run(h[j]), 'MetricLabel', kn) + self.p(self.runs(R.one(r[j]), bold=''), 'VersusText', kn), t['tint'], self.line('top', t['accent'], 24), pad=(3, 5, 3.5, 5))
        lo = lambda j: self.cell(w, self.p(self.run(h[j]), 'MetricLabel', kn) + self.p(self.runs(R.one(r[j])), 'TableText'), pad=(3, 5, 1, 5))
        return self.tbl([w, g, w], [(box(0) + self.cell(g, self.p('')) + box(1), {}), (lo(2) + self.cell(g, self.p('')) + lo(3), {})]) + self.gap(1)

    # ---- figures

    # ---- sections of the report
    def items(self, its, W):
        x = ''; i = 0
        while i < len(its):
            k, v = its[i]; nx = its[i + 1] if i + 1 < len(its) else ('', None)
            if k == 'caption' and nx[0] == 'image':
                nt = its[i + 2][1] if i + 2 < len(its) and its[i + 2][0] == 'note' else None; x += self.figure(v, W, nt); i += 3 if nt else 2; continue
            if k == 'caption': x += self.p(self.run(v), 'Caption')
            elif k == 'table': x += self.table(v, W, nx[0] == 'note') + (self.gap(4) if nx[0] not in ('note', '') else self.gap(.5) if not nx[0] else '')
            elif k == 'note': x += self.p(self.runs(v['runs']), 'Note')
            elif k == 'bullet': x += self.bullets([v])
            else: x += self.text(v, W)
            i += 1
        return x
    def text(self, v, W): return self.p(self.lead(v['runs']), extra='<w:keepLines/>')
    def body(self): return ''.join(self.heading(n, h) + self.items(its, self.width) for n, h, its in self.secs)
    def heading(self, n, h): return self.p(self.mark_head(n, self.run(n + NB + NB, col(self.t['mark_ink'])) + self.run(h)), 'Heading1')

    # ---- page parts
    def foot(self, c=None):
        pr = col(c or self.t['muted'])
        return self.p(self.run(self.d['footer'], '<w:b/>' + pr) + self.tab + self.field('PAGE', '1', pr), 'Footer') + self.p(self.run(self.d['header'][2], pr), 'Footer')
    def section(self, xml, head, foot=None, margins=None, more='', last=False):
        h, f = self.part('header', head), self.part('footer', foot or self.foot); tp, rt, bt, lf = margins or (self.top, self.right, self.bottom, self.left); D = B.dxa
        land = ' w:orient="landscape"' if self.pw > self.ph else ''
        s = (f'<w:sectPr><w:headerReference w:type="default" r:id="{h}"/><w:footerReference w:type="default" r:id="{f}"/><w:type w:val="nextPage"/><w:pgSz w:w="{D(self.pw)}" w:h="{D(self.ph)}"{land}/>'
             f'<w:pgMar w:top="{D(tp)}" w:right="{D(rt)}" w:bottom="{D(bt)}" w:left="{D(lf)}" w:header="{D(9)}" w:footer="{D(9)}" w:gutter="0"/>{more}</w:sectPr>')
        self.x += xml + (s if last else self.p('', extra='<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>' + s))
    def build(self, out):
        self.pages_(); self.doc.xml = self.x; self.save(out)
    save = None

    def numbering(self):
        """Adds list 90: the same bullets in the accent colour, for dark pages."""
        x = B.Report.numbering(self); one = re.search(r'<w:abstractNum w:abstractNumId="0">.*?</w:abstractNum>', x).group(0)
        x = x.replace('<w:num ', one.replace('Id="0"', 'Id="9"').replace(self.t['head'], 'FF8B70') + '<w:num ', 1)
        return x.replace('</w:numbering>', '<w:num w:numId="90"><w:abstractNumId w:val="9"/></w:num></w:numbering>')

    # ---- styles
    def styles(self):
        t = self.t; S = self.S; hf, hb = t['head_font'], '<w:b/>' if t['head_bold'] else ''; x = B.Report.styles(self)
        def st(id, size, before=0, after=0, line=1.1, rpr='', ppr='', post='', head=False, c=None, keep=False, name=None):
            f = f'<w:rFonts w:ascii="{hf}" w:hAnsi="{hf}" w:cs="{hf}"/>{hb if not rpr else ""}' if head else ''
            return (f'<w:style w:type="paragraph" w:customStyle="0" w:styleId="{id}"><w:name w:val="{name or re.sub("(?<=[a-z])(?=[A-Z])", " ", id)}"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>{"<w:keepNext/><w:keepLines/>" if keep else ""}{ppr}'
                    f'<w:spacing w:before="{round(before * 20)}" w:after="{round(after * 20)}" w:line="{round(line * 240)}" w:lineRule="auto"/>{post}</w:pPr><w:rPr>{f}{rpr}' + (col(c) if c else '') + sz(size) + '</w:rPr></w:style>').replace(' w:customStyle="0"', '')
        self.tabs = f'<w:tabs><w:tab w:val="right" w:pos="{B.dxa(self.width)}"/></w:tabs>'; bo = '<w:b/>'
        new = {'MetricLabel': st('MetricLabel', S - 1, 0, 1, 1.05, rpr=bo, c=t['muted']), 'MetricNumber': st('MetricNumber', 23, 0, 1, 1, head=True, c=t['ink']), 'MetricNote': st('MetricNote', S - 1, 0, 0, 1.08, c=t['muted']),
               'CoverTop': st('CoverTop', 11.5, 0, 0, 1, ppr=self.tabs), 'CoverTitle': st('CoverTitle', 40, 0, 6, .95, head=True, c=t['head']), 'CoverSubtitle': st('CoverSubtitle', 16, 0, 12, 1.1), 'Badge': st('Badge', 30, 0, 0, .95, head=True),
               'PageTitle': st('PageTitle', 30, 0, 5, 1, head=True, c=t['head'], keep=True), 'Verdict': st('Verdict', S + 4, 0, 9, 1.12), 'SideHead': st('SideHead', S + 2.5, 8, 3, 1.05, rpr=bo, keep=True),
               'FactLabel': st('FactLabel', S - 1, 0, 0, 1.05, c=t['muted']), 'FactValue': st('FactValue', S - 1, 0, 0, 1.05, rpr=bo), 'RuleText': st('RuleText', S + 1, 0, 0, 1.1), 'VersusText': st('VersusText', S + 2, 0, 0, 1.1, rpr=bo), 'ResultText': st('ResultText', S + 1.5, 0, 0, 1, rpr=bo),
               'Heading1': st('Heading1', 23, 18, 6, 1.02, head=True, c=t['head'], keep=True, name='heading 1', post='<w:outlineLvl w:val="0"/>'), 'Dot': st('Dot', 13, 0, 0, .8),
               'TableHead': st('TableHead', S - .5, 0, 0, 1.05, rpr=bo, keep=True), 'TableText': st('TableText', S - .5, 0, 0, 1.08), 'Caption': st('Caption', S + .5, 7, 4, 1.1, rpr=bo, keep=True, name='caption'), 'Note': st('Note', max(8.5, S - 1.5), 4, 9, 1.08, c=t['muted']),
               'Picture': st('Picture', S, 0, 0, 1), 'Header': st('Header', 9, 0, 0, 1, ppr=self.tabs, c=t['muted'], name='header'), 'Footer': st('Footer', 8.5, 0, 0, 1.05, ppr=self.tabs, c=t['muted'], name='footer')}
        new.update(self.more(st))
        for k in new: x = re.sub(rf'<w:style w:type="paragraph" w:styleId="{k}">.*?</w:style>', '', x)
        return x.replace('</w:styles>', ''.join(new.values()) + '</w:styles>')


def save(self, out):
    import zipfile
    DOC, NS = B.DOC, B.NS
    files = {'[Content_Types].xml': self.types(), '_rels/.rels': self.root_rels(), 'docProps/core.xml': self.core(), 'word/styles.xml': self.styles(), 'word/numbering.xml': self.numbering(),
             'word/settings.xml': DOC + f'<w:settings {NS}><w:zoom w:percent="100"/><w:defaultTabStop w:val="720"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'}
    for p in self.parts:
        tag = {'d': 'document', 'h': 'hdr', 'f': 'ftr'}[p.name[0]]
        files[f'word/{p.name}.xml'] = DOC + f'<w:{tag} {NS}>' + (f'<w:body>{p.xml}</w:body>' if tag == 'document' else p.xml) + f'</w:{tag}>'
        if p.rels: files[f'word/_rels/{p.name}.xml.rels'] = p.rels_xml()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items(): z.writestr(k, v)
        for name, data in self.media.values(): z.writestr('word/media/' + name, data)
Template.save = save
