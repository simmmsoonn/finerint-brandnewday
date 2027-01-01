"""The report designs Dusk, Brick, Cobalt, Tide, Pine and Graphite, and the command that builds any of the 12.
Only the look is here. Words, figures, sections and links come from the content file.
Run: python strict.py dusk sample_content/2_Listed_Equity_Tencent.json out.docx"""
import copy, io, json, math, re, sys
import published as Q, engine as E, new_format as F, dusk
from PIL import Image, ImageOps
import more, figures
from more import Base
from published import para, B, WH, col
ARIAL = str(Q.charts.SYSTEM / 'Arial')
Q.FILES.update({'P': ('Calibri.ttf', 'Calibrib.ttf'), 'S': (ARIAL + '.ttf', ARIAL + ' Bold.ttf')})
for f in ('Calibri.ttf', ARIAL + '.ttf'): Q.fm.fontManager.addfont(str(Q.DF / f))
BREAK = '<w:pageBreakBefore/>'


def long_view(c):
    """True when 'Our view' has so much text that its figure must be lower for the page to hold it all."""
    v = c.get('view') or {}; return bool(v.get('fig')) and len(v['verdict'] + ''.join(v['why']) + v['risk'] + ''.join(v['change']) + v['rule']) + 40 * len(v['change']) > 1000


class Strict(Base):
    FIG1, FIG2 = 62, 62; LEAD = ''; demi = None; CBG = 'white'; RFS = 9; NUMC = ''; FIRST = False; PAD12 = 0; OW = 0; inline = False; TL = 2; DL = 2
    def __init__(self, c):
        c = {'no': 2, 'headline': '', 'metrics': [], 'body': [], 'disclosure': '', 'footer': '', 'status': '', 'date': '', 'type': '', 'decision': '', **copy.deepcopy(c)}
        super().__init__({**c, 'body': []}); self.c = c; self.d['footer'] = c['footer']; self.short = c['decision'].split(' (')[0]; self.sec = {}; self.app = []; self.appname = ''; here = None
        t = 0; f = 1 if (c.get('view') or {}).get('fig') else 0
        for k, v in c['body']:
            if k in ('h', 'appendix'):
                while v in self.sec: v += '\u200b'
                here = self.sec.setdefault(v, []) if k == 'h' else self.app
                if k == 'appendix': self.appname = v
                continue
            if here is None: here = self.sec.setdefault(c['type'], [])
            if k == 'tcap': t += 1; v = f'Table {t}. {v}'
            if k == 'figure': f += 1; v = {**v, 'caption': f"Figure {f}. {v['caption']}"}
            here.append((k, v))
        self.names = list(self.sec) + ([self.appname] if self.app else [])
    # ---- words, exactly as the content file has them
    def run(self, text, pr=''):
        if '⟦' not in text: return super().run(text, pr)
        x = ''; fc = lambda z: f'<w:r><w:fldChar w:fldCharType="{z}"/></w:r>'
        for z in re.split(r'(⟦[^⟧]*⟧)', text):
            if z.startswith('⟦^'): n = self.mark(z[2:-1]); self.marks = getattr(self, 'marks', 900) + 1; x += f'<w:bookmarkStart w:id="{self.marks}" w:name="{n}"/><w:bookmarkEnd w:id="{self.marks}"/>'
            elif z.startswith('⟦'):
                a, u = z[1:-1].rsplit('|', 1); to = f'\\l "{self.mark(u[1:])}"' if u.startswith('#') else f'"{B.esc(u)}"'
                x += fc('begin') + f'<w:r><w:instrText xml:space="preserve"> HYPERLINK {to} </w:instrText></w:r>' + fc('separate') + super().run(a, pr + col(self.t['accent']) + '<w:u w:val="single"/>') + fc('end')
            elif z: x += super().run(z, pr)
        return x
    def mark(self, n): return re.sub(r'\W', '_', n)[:40]
    def tbl(self, widths, rows, **k): return super().tbl(widths, rows, **k) if widths and rows else ''
    def line_x(self, s, style='BodyText', extra=''):
        x = ''
        for t, b in para(s)['runs']: x += self.run(t, '<w:b/>' + col(self.LEAD or self.t['accent'])) if b else self.run(t)
        return self.p(x, style, extra)
    def numbers(self, v, noted): return super().numbers([[c + '\u200b' if c in ('–', '—') else c for c in r] for r in v], noted).replace('\u200b', '')
    def versus(self, h, r, W):
        """A table with one row: the two figures side by side, and the reason and the answer under them."""
        w = W / 2; cell = lambda j, big: self.cell(w, self.p(self.run(h[j]), 'TableHead') + self.p(self.runs(E.R.one(r[j]), '<w:b/>' if big else ''), 'TableText'), borders=self.line('top', self.t['rule'], 6), pad=(2, 4, 2, 0))
        return self.tbl([w, w], [(cell(0, 1) + cell(1, 1), {}), (cell(2, 0) + cell(3, 0), {})])
    def newest(self, head):
        """The column to shade: the one for today, or the last period before a column that shows the change."""
        h = [c.replace('**', '').lower() for c in head]; a = [j for j, z in enumerate(h) if j and 'today' in z]; b = [j - 1 for j, z in enumerate(h) if j > 1 and z.startswith('change')]
        return (a or b or [None])[0]
    def widths(self, rows, W):
        h = tuple(E.T(c) for c in rows[0]); w = super().widths(rows, W)
        if h[:2] == ('Check', 'Result') and len(h) == 4 and W < 125: return [W * k / 118 for k in (29, 23, 18, 48)]
        if len(h) < 6 or h[0] == 'Case' or self.COLS.get('|'.join(h[:2])): return w
        long = [max(len(z) for r in rows for z in re.split(r'[\s/]', re.sub(r'\|[^⟧]*⟧|⟦\^[^⟧]*⟧|⟦', '', E.T(r[j])))) for j in range(len(h))]; tot = [min(60, max(len(re.sub(r'\|[^⟧]*⟧|⟦\^[^⟧]*⟧|⟦', '', E.T(r[j]))) for r in rows)) for j in range(len(h))]
        least = [min(26, 1.75 * n + 3.5) for n in long]; short = sum(z for z in least if z < 11); k = min(1, (W - short) / max(1, sum(least) - short)); least = [z if z < 11 else z * k for z in least]; free = W - sum(least); return [a + free * b / sum(tot) for a, b in zip(least, tot)]
    def items(self, q, a=0, b=None): return self.flow(self.app if q == self.appname else self.sec[q][a:b], q == self.appname)
    def figure_x(self, v, W, h=0):
        s = v['figure']; h = h or (self.FIG2 if s['kind'] in ('range', 'rows') else self.FIG1)
        return self.fig_x(v['caption'], figures.draw(self.K, s, self.BARS[0], self.t['chart'] if s['kind'] == 'range' else self.BARS[1], W, h, self.RFS if s['kind'] == 'range' else 9, self.CBG), h)
    def flow(self, its, small=False):
        x = ''; W = self.width
        for i, (k, v) in enumerate(its):
            noted = i + 1 < len(its) and its[i + 1][0] == 'note'
            if k == 'p': x += self.line_x(v, extra='<w:keepNext/>' if noted or i + 1 < len(its) and its[i + 1][0] in ('tcap', 'sub', 't', 'figure') else '')
            elif k == 'note': x += self.line_x(v, 'Note')
            elif k == 'ul': x += self.points(v)
            elif k in ('tcap', 'sub'): x += self.p(self.run(v), 'Caption')
            elif k == 't': y = self.tab_(v, W, self.newest(v[0])); x += (self.small(y) if small or len(v[0]) > 5 and (W < 125 or v[0][0] != 'Case') else y) + ('' if noted else self.gap(2.5))
            elif k == 'figure': x += self.figure_x(v, W)
        return x
    def title_x(self, q, style='Heading1'): n = self.num(q); return self.p((self.run(n + '   ', col(self.NUMC or self.t['accent'])) if n else '') + self.run(q), style)
    def fig_x(self, cap, pic, h): return self.p(self.run(cap), 'Caption') + self.picture(pic, self.width, h, cap).replace('<w:pStyle w:val="Picture"/>', '<w:pStyle w:val="Picture"/><w:keepNext/>')
    def num(self, q): return str(self.names.index(q) + 1) if q in self.names else ''
    def section(self, q, first=False, a=0): return ('' if a else self.head_x(q, first)) + self.items(q, a)
    def about(self): return self.p(self.run('About this report'), 'AboutHead') + self.p(self.run(self.c['disclosure']), 'Disclose') if self.c['disclosure'] else ''
    def view_parts(self):
        v = self.c['view']; h = lambda s: self.p(self.run(s), 'SideHead')
        why = h(v.get('why_head') or 'Three reasons') + ''.join(self.line_x(s) for s in v['why']); risk = h('The main risk') + self.line_x(v['risk']); chg = h('What would change the decision') + ''.join(self.line_x(s) for s in v['change'])
        conf = h('Confidence') + self.p(self.run(v['confidence'][0]), 'Rating') + self.p(self.run(v['confidence'][1]), 'BodyText'); rule = h('Rule behind the decision') + self.p(self.run(v['rule']), 'BodyText')
        return v['verdict'], why, risk, chg, conf, rule
    def view_fig(self, W):
        f = self.c['view'].get('fig')
        if not f: return ''
        k = self.width; self.width = W; x = self.figure_x({**f, 'caption': 'Figure 1. ' + f['caption']}, W, 23 if long_view(self.c) else 36) + self.line_x(f['note'], 'Note'); self.width = k; return x
    def vh(self, h, cut=34): return max(h - cut - (8 if long_view(self.c) else 0), 16) if self.c['view'].get('fig') else h
    def size(self, style, text, W, lines):
        """A long name or decision is set smaller, so it stays within its lines."""
        z = s = self.sheet()[style]['size']; k = .3528 * .5; word = max([len(w) for w in text.split()] or [1])
        while s > 13 and (word * s * k * 1.08 > W or len(text) * s * k > lines * W * .92): s -= 1
        return '' if s == z else f'<w:sz w:val="{round(s * 2)}"/>'
    # ---- how much fits
    def rows_h(self, v, W):
        ws = self.widths(F.rows(v), W); S = (self.t['size'] - 1.2) * (.9 if len(v[0]) > 5 else 1); ch = S * .3528 * .5; h = 0
        for r in v: h += max(math.ceil(len(re.sub(r'\|[^⟧]*⟧|⟦\^[^⟧]*⟧|⟦|\*\*|@|\|.*', '', c)) * ch / max(4, w - 2.6) + .1) for c, w in zip(r, ws)) * S * .3528 * 1.2 + 2 * self.pad_y + .3
        return h
    def est(self, its, W):
        S = self.t['size']; h = 0; ln = lambda s, z: math.ceil(len(re.sub(r'\|[^⟧]*⟧|⟦\^[^⟧]*⟧|⟦', '', s)) * z * .3528 * .49 / W) * z * .3528 * 1.25
        for k, v in its: h += ln(v, S) + 2.3 if k == 'p' else ln(v, S - 2) + 3 if k == 'note' else 6.5 if k in ('tcap', 'sub') else sum(ln(z, S) + 1.5 for z in v) if k == 'ul' else self.rows_h(v, W) + 2.5 if k == 't' else 9 + (self.FIG2 if v['figure']['kind'] in ('range', 'rows') else self.FIG1)
        return h
    def groups(self, its, W=150):
        """Where a section may be divided: a caption stays with its table, and a note with what it explains."""
        cut = [0]; text = ('p', 'note', 'ul')
        for i in range(1, len(its)):
            a, b = its[i - 1][0], its[i][0]
            if b == 'note' or a in ('tcap', 'sub') or (b in text and a in text and its[cut[-1]][0] in text): continue
            if b not in text and len(cut) == 1 and all(z[0] in text for z in its[:i]) and self.est(its[:i], W) < 30: continue
            cut.append(i)
        return [its[a:b] for a, b in zip(cut, cut[1:] + [len(its)])]
    # ---- pages
    def head_line(self, pr=''): c = self.c; return self.p(self.run(c['title'], '<w:b/>' + pr) + self.run('   ' + self.short, pr) + self.tab + self.run(c['type'], pr), 'NavLine')
    def head_next(self): return self.head_line()
    def no_gap(self, x):
        """Without the empty line at the end, which could otherwise start a new page of its own."""
        return re.sub(r'(?:<w:p><w:pPr>(?:<w:keepNext/>)?<w:spacing w:before="0" w:after="0" w:line="\d+" w:lineRule="exact"/></w:pPr></w:p>)+$', '', x)
    def put_x(self, xml, *a, **k): super().put_x(xml if k.get('last') else self.no_gap(xml), *a, **k)
    def put_open(self, xml, photo, margins, last=False, white=False):
        """A page that opens with a photo. If its text runs on, the next page is a normal one."""
        t = margins[0]; m = margins if t < self.top else (self.top, *margins[1:]); w = self.pw - m[1] - m[3]
        if t > self.top: xml = self.gap(t - self.top) + xml
        nxt = (lambda: self.head_next() + self.gap(self.top - 15)) if t < self.top else self.head_next
        pt = self.part; s = self.sect([('header', 'default', pt('header', nxt)), ('footer', 'default', pt('footer', lambda: self.foot_(w))), ('header', 'first', pt('header', photo)), ('footer', 'first', pt('footer', lambda: self.foot_(w, white)))], first=True, margins=m)
        self.out += (xml if last else self.no_gap(xml)) + (s if last else self.p('', extra='<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>' + s))
    def photo_x(self, name, w, h, cx=.5, cy=.5, zoom=1, tone=None, mix=1):
        im = Image.open(io.BytesIO(self.shot_x(name, w, h, cx, cy, zoom)))
        if tone: im = Image.blend(im, ImageOps.colorize(ImageOps.grayscale(im), *tone), mix)
        b = io.BytesIO(); im.save(b, 'JPEG', quality=91); return b.getvalue()
    def openers(self):
        """Which sections open with a photo: spread over the report, at a section with a figure where there is one."""
        L = list(self.sec.values()); n = len(L); ops = [0]
        for i, z in enumerate(L):
            if i - ops[-1] >= 3 and len(ops) < 3 and any(k == 'figure' for k, _ in z): ops.append(i)
        while len(ops) < 3 and n - ops[-1] >= 5:
            a = ops[-1]; m = a + (n - a) // 2; W = self.width; room = 297 - self.top - self.bottom; first = 297 - self.otop(len(ops) - 1 or 1) - self.bottom - 20
            def empty(i): h = sum(self.est(z, W) * self.FILL + 14 for z in L[a:i]) - first; return -h if h < 0 else room - h % room
            if len(ops) == 2 and sum(self.est(z, W) * self.FILL + 14 for z in L[a:]) < room * 2.6: break  # a third photo page would leave a short report with half-empty pages
            able = [i for i in (m, m - 1, m + 1) if a + 1 < i < n - 1 and self.est(L[i], W) > 45]  # a short section would leave the photo page almost empty
            if not able: break
            ops.append(min(able, key=lambda i: (empty(i) > room * .45, abs(i - m))))
        return ops
    FILL = 1
    def band_page(self, qs, n, tail='', last=False):
        """A photo page with as much of these sections as fits. Returns what is left: (section, first item not shown)."""
        W0, self.width, self.inline = self.width, self.OW or self.width, True; W = self.width; room = 297 - self.otop(n) - self.bottom - self.SPARE; q = qs[0]; k = 0; used = 0
        for g in self.groups(self.sec[q], W):
            h = self.est(g, W)
            if k and used + h > room: break
            k += len(g); used += h
        x = self.flow(self.sec[q][:k]); left = [(q, k)] if k < len(self.sec[q]) else []; rest = list(qs[1:])
        while not left and rest and used + 17 + self.est(self.sec[rest[0]], W) <= room: used += 17 + self.est(self.sec[rest[0]], W); x += self.section(rest.pop(0))
        if not left and rest and used < room * .5:
            z = rest[0]; full = self.sec[z]; m = 0; h = used + 17
            for g in self.groups(full, W):
                if h + self.est(g, W) > room: break
                h += self.est(g, W); m += len(g)
            if 0 < m < len(full): self.sec[z] = full[:m]; x += self.section(z); self.sec[z] = full; left = [(z, m)]; rest.pop(0)
        left += [(z, 0) for z in rest]; end = last and not left; self.opening(q, n, x + (self.gap(3) + tail if end else ''), end); self.width, self.inline = W0, False; return left
    def plain_pages(self, left, tail='', last=False):
        room = 297 - self.top - self.bottom; h = sum(self.est(self.sec[q][a:], self.width) * self.FILL + (0 if a else 15) for q, a in left) / room; keep = self.pad_y
        if h > .9 and not .3 < h % 1 < .9: self.pad_y *= .62
        x = ''.join(self.section(q, i == 0, a) for i, (q, a) in enumerate(left))  # Word moves a table that doesn't fit, with its heading
        self.pad_y = keep
        self.put_x(x + (self.gap(3) + tail if last else ''), self.head_line, last=last)
    LOOSE = 1; SPARE = 20
    def build(self, out):
        self.out = ''; self.cover_page(); N = list(self.sec); ops = self.openers(); end = not self.app; tail = self.about() if end else ''
        if self.c.get('view'): self.view_page()
        else: self.facts_page()
        keep = self.pad_y
        for n, i in enumerate(ops):
            j = ops[n + 1] if n + 1 < len(ops) else len(N); last = end and j == len(N); qs = N[i:j]; left = [(q, 0) for q in qs] if n == 0 and not self.FIRST else self.band_page(qs, n, tail, last)
            if left: self.plain_pages(left, tail, last)
        self.pad_y = 1.05
        if self.app: self.record_page(self.appname)
        self.pad_y = keep; self.doc.xml = self.out; self.save(out)
    def facts_page(self):
        """Without an 'Our view' page, the decision opens with the facts that came with it."""
        W0, self.width, self.inline = self.width, self.OW or self.width, True; W = self.width; a = W * .24; ln = self.line('bottom', self.t['rule'], 4)
        x = self.tbl([a, W - a], [(self.cell(a, self.p(self.run(k, '<w:b/>'), 'TableText'), borders=ln, pad=(1.5, 2, 1.5, 0)) + self.cell(W - a, self.p(self.run(v), 'TableText'), borders=ln, pad=(1.5, 0, 1.5, 0)), {}) for k, v in self.c.get('facts', [])]) + self.gap(4) + self.about()
        self.opening(self.c['decision'], 'v', x); self.width, self.inline = W0, False
    def record_page(self, q): self.put_x(self.section(q, True) + self.gap(3) + self.about(), self.head_line, last=True)
    def rtab(self): return f'<w:tabs><w:tab w:val="right" w:pos="{B.dxa(self.width)}"/></w:tabs>'
    def base_x(self, hf, size):
        x = self.common_x(hf, hf, size); m = self.t['muted']; x['Note'].update(after=6); x['BodyText'].update(after=6)
        return {**x, 'AboutHead': dict(size=size - 1, font='b', keep=True, after=1), 'Disclose': dict(size=8.2, line=1.14, c=m), 'KvLabel': dict(size=size - .8), 'KvValue': dict(size=size - .8, font='b', post='<w:jc w:val="right"/>')}


class Pine(Strict):
    K = 'P'; GUT = 24; MARG = (27, 17, 20, 43); G = 8; pad_y = 1.55; SH = 'E4EDE6'; FIG1, FIG2 = 74, 84; BARS = ['B4CABB', '1F4D3A']; TONE = ('#0E2A20', '#F4F8F4')
    LOOK = dict(font='Calibri', head_font='Garamond', size=10.5, ink='1D2622', muted='5B6A62', rule='CBD7CE', accent='1F4D3A', bar='B4CABB', chart='1F4D3A', tint='EEF3EF')
    def cover_page(self):
        c = self.c; W = 174; z = W / max(1, len(c['metrics'])); g = col('163B2C')
        x = self.p(self.run(c['type'], g) + self.tab + self.run(c['date'], g), 'CoverTop') + self.gap(16) + self.p(self.run('Analysis result', g), 'CoverType') + self.p(self.run(c['decision'], g + self.size('CoverHold', c['decision'], W, 2)), 'CoverHold') + self.gap(6) + self.p(self.run(c['title'], g + self.size('CoverTitle', c['title'], W, 2)), 'CoverTitle') + self.p(self.run(c['headline'], g), 'CoverSubtitle')
        x = self.tbl([W], [(self.cell(W, x), {'height': 218})]) + self.tbl([z] * len(c['metrics']), [(''.join(self.cell(z, self.p(self.run(a, WH), 'CoverLabel') + self.p(self.run(b, WH), 'CoverNumber') + self.p(self.run(n, WH), 'CoverLabel'), borders=self.line('top', '9DB8A8', 6), pad=(3, 0, 0, 2)) for a, b, n in c['metrics']), {})])
        self.put_x(x, lambda: self.p(self.at_x(self.mist(self.photo_x('fog_wood', 210, 226, .42, .5, 1, self.TONE, .45)), 0, 0, 210, 226, 'Forest hillside in mist') + self.block('1F4D3A', 0, 226, 210, 71), 'Picture'), margins=(17, 18, 20, 18), white=True)
    def mist(self, data):  # let the fog at the top reach further down, so the title is easy to read
        im = Image.open(io.BytesIO(data)); g = Image.linear_gradient('L').resize(im.size).point(lambda v: round(235 * min(1, max(0, (.66 - v / 255) / .34)))); im = Image.composite(Image.new('RGB', im.size, '#EEF3F0'), im, g); b = io.BytesIO(); im.save(b, 'JPEG', quality=91); return b.getvalue()
    BANDS = {1: ('peaks', .5, .45, .75, 'Mountain ridge under cloud'), 2: ('winter', .3, .6, .5, 'Winter trees in mist'), 'v': ('fog_lake', .5, .52, .35, 'Trees above a misty lake')}; OH = {1: 78, 2: 52, 'v': 48}
    def otop(self, n): return self.OH[n] + 12
    def opening(self, q, n, x, last=False):
        k = self.BANDS[n]; h = self.OH[n]; self.put_open(self.head_x(q, True) + x, lambda: self.p(self.at_x(self.photo_x(k[0], 210, h, k[1], k[2], 1, self.TONE, k[3]), 0, 0, 210, h, k[4]), 'Picture'), (h + 12, 17, 20, 43), last)
    def record_page(self, q):
        self.pad_y = .8; g = self.GUT; W = self.width = 175; ln = self.line('top', self.t['accent'], 8); x = self.tbl([g, W - g], [(self.cell(g, self.p(self.run(self.num(q)), 'SecNum'), borders=ln, pad=(1.5, 0, 0, 0)) + self.cell(W - g, self.p(self.run(q), 'Heading1'), borders=ln, pad=(2.6, 0, 1, 0)), {})]) + self.p('', 'Rule', '<w:keepNext/>')
        nav = lambda: self.head_line().replace('<w:pStyle w:val="NavLine"/>', f'<w:pStyle w:val="NavLine"/><w:tabs><w:tab w:val="clear" w:pos="{B.dxa(150)}"/><w:tab w:val="right" w:pos="{B.dxa(175)}"/></w:tabs><w:ind w:left="0"/>'); self.put_x(x + self.items(q) + self.gap(3) + self.about(), nav, margins=(24, 17, 20, 18), last=True)
    def head_x(self, q, first=False):
        g = self.GUT; W = self.width; ln = self.line('top', self.t['accent'], 8); return ('' if first else self.gap(5)) + self.tbl([g, W], [(self.cell(g, self.p(self.run(self.num(q)), 'SecNum'), borders=ln, pad=(1.5, 0, 0, 0)) + self.cell(W, self.p(self.run(q), 'Heading1'), borders=ln, pad=(2.6, 0, 1, 0)), {})], indent=-g) + self.p('', 'Rule', '<w:keepNext/>')
    def view_page(self):
        verdict, why, risk, chg, conf, rule = self.view_parts(); W = 174; R = 54; g = 10; L = W - R - g; T = self.t['tint']
        x = self.p(self.run('Our view'), 'ViewTitle') + self.p(self.run(verdict), 'Verdict') + self.tbl([L, g, R], [(self.cell(L, why + risk + chg) + self.cell(g, self.p('', 'Small')) + self.cell(R, conf + self.kv(self.c['view']['facts'], R - 10, .56) + self.gap(.5), T, pad=(4, 5, 4, 5)), {})]) + self.gap(3) + self.view_fig(W) + rule + self.about(); h = self.vh(48, 24)
        self.put_open(x, lambda: self.p(self.at_x(self.photo_x('fog_lake', 210, h, .5, .52, 1, self.TONE, .35), 0, 0, 210, h, 'Trees above a misty lake'), 'Picture'), (h + 8, 18, 20, 18))
    def sheet(self):
        t = self.t; D = B.dxa; H = 'Garamond'; a = t['accent']
        return {**self.base_x(H, 10.5), 'NavLine': dict(size=8.5, c=t['muted'], ppr=f'<w:tabs><w:tab w:val="right" w:pos="{D(self.width)}"/></w:tabs>', post=f'<w:ind w:left="-{D(self.GUT)}"/>'), 'CoverTop': dict(size=11.5, ppr=f'<w:tabs><w:tab w:val="right" w:pos="{D(174)}"/></w:tabs>'), 'CoverType': dict(size=12), 'CoverHold': dict(size=44, font=H, line=.95), 'CoverTitle': dict(size=39, font=H, line=.98, after=4), 'CoverSubtitle': dict(size=18, font=H, line=1.1), 'CoverNumber': dict(size=21, font=H, line=1.05), 'CoverLabel': dict(size=9.5),
                'SideHead': dict(size=15, font=H, c=a, keep=True, line=1, before=4, after=3), 'SecNum': dict(size=29, font=H, c='7FA08D', line=.9, keep=True), 'Heading1': dict(size=21, font=H, c=a, keep=True, line=1, post=self.outline()), 'ViewTitle': dict(size=31, font=H, c=a, line=1, after=3), 'Verdict': dict(size=16, font=H, line=1.12, after=9), 'Rating': dict(size=25, font=H, c=a, line=1, after=2), 'Caption': dict(size=10.3, font='b', before=3, after=3, keep=True)}


class Graphite(Strict):
    K = 'S'; MARG = (29, 15, 20, 15); G = 8; pad_y = 1.75; SH = 'FDF0C4'; YEL = 'F4B90F'; FIG1, FIG2 = 76, 88; BARS = ['B9BDC3', 'F4B90F']; TONE = ('#14171A', '#FFFFFF'); LEAD = '23272C'
    LOOK = dict(font='Arial', head_font='Arial', size=9.5, ink='23272C', muted='62686F', rule='D5D8DB', accent='23272C', bar='B9BDC3', chart='23272C', tint='F2F3F4')
    head_fill = 'E8EAEC'; head_ink = '23272C'; head_rule = 0
    def table(self, rows, noted=False): return self._table(rows, self.width, noted)
    def cover_page(self):
        c = self.c; W = 180; z = W / max(1, len(c['metrics'])); ink = col('23272C')
        bw = 64 if len(c['decision']) < 11 else 120; hold = self.tbl([bw], [(self.cell(bw, self.p(self.run('Analysis result', ink), 'CoverType') + self.p(self.run(c['decision'], '<w:b/>' + ink + self.size('CoverHold', c['decision'], bw - 14, 2)), 'CoverHold'), self.YEL, pad=(7, 6, 6, 8)), {})])
        x = self.p(self.run(c['type'], WH) + self.tab + self.run(c['date'], WH), 'CoverTop') + self.gap(117) + hold + self.gap(9) + self.p(self.run(c['title'], WH + self.size('CoverTitle', c['title'], W, 1)), 'CoverTitle') + self.p(self.run(c['headline'], WH), 'CoverSubtitle') + self.gap(9)
        x += self.tbl([z] * len(c['metrics']), [(''.join(self.cell(z, self.p(self.run(a, WH), 'CoverLabel') + self.p(self.run(b, WH), 'CoverNumber') + self.p(self.run(n, WH), 'CoverLabel'), borders=self.line('top', self.YEL, 10), pad=(3, 0, 0, 2)) for a, b, n in c['metrics']), {})])
        self.put_x(x, lambda: self.p(self.block('23272C', 0, 160, 210, 137) + self.at_x(self.shade(self.photo_x('tower_side', 210, 160, .35, .45, 1, self.TONE)), 0, 0, 210, 160, 'Ribbed office tower seen from below'), 'Picture'), margins=(15, 15, 20, 15), white=True)
    def head_x(self, q, first=False):
        W = self.width; n = 15; return ('' if first else self.gap(6)) + self.tbl([n, W - n], [(self.cell(n, self.p(self.run(self.num(q), col('23272C')), 'SecNum'), self.YEL, pad=(2, 0, 2, 0)) + self.cell(W - n, self.p(self.run(q, WH), 'Heading1'), '23272C', pad=(2, 4, 2, 5)), {})]) + self.gap(3).replace('<w:spacing', '<w:keepNext/><w:spacing', 1)
    def shade(self, data):  # darker at the top, behind the white type and date
        im = Image.open(io.BytesIO(data)); g = Image.linear_gradient('L').resize(im.size).point(lambda v: round(225 * min(1, max(0, (.36 - v / 255) / .26)))); im = Image.composite(Image.new('RGB', im.size, '#23272C'), im, g); b = io.BytesIO(); im.save(b, 'JPEG', quality=91); return b.getvalue()
    def band(self, photo, h, **k): return lambda: self.p(self.block(self.YEL, 0, 0, 72, h) + self.at_x(self.photo_x(photo, 138, h, tone=self.TONE, **k), 72, 0, 138, h, 'Office tower, black and white'), 'Picture')
    def view_page(self):
        verdict, why, risk, chg, conf, rule = self.view_parts(); W = self.width; h = self.vh(78, 30); C = (W - 2 * self.G) / 3; D = '23272C'
        x = self.tbl([54], [(self.cell(54, self.p(self.run('Our view'), 'ViewTitle')), {'height': h - 12 + 9})]) + self.p(self.run(verdict), 'Verdict') + self.grid([why, risk + chg, conf + self.kv(self.c['view']['facts'], C, .62) + self.gap(.5)], [C] * 3) + self.gap(3) + self.view_fig(W)
        x += self.tbl([W], [(self.cell(W, rule.replace('<w:pStyle w:val="SideHead"/>', '<w:pStyle w:val="SideHead"/><w:pBdr><w:top w:val="nil"/></w:pBdr>'), self.t['tint'], borders=self.line('left', self.YEL, 36), pad=(3.5, 6, 2, 6)), {})]) + self.gap(5) + self.about()
        self.put_open(x, self.band('n4', h, cx=.4), (12, 15, 20, 15))
    BANDS = {1: ('geometric', .5, .45), 2: ('n1', .2, .5), 'v': ('n4', .4, .5)}; OH = {1: 76, 2: 46, 'v': 60}
    def otop(self, n): return self.OH[n] + 4
    def opening(self, q, n, x, last=False):
        k = self.BANDS[n]; h = self.OH[n]; i = col('23272C'); m = self.num(q); w = 54 if len(q) < 40 else 60; y = self.tbl([w], [(self.cell(w, (self.p(self.run(m, i), 'BandNum') if m else '') + self.p(self.run(q, i + ('' if len(q) < 40 else '<w:sz w:val="26"/>')), 'BandTitle')), {'height': h - 12 + 9})])
        self.put_open(y + self.gap(1) + x, self.band(k[0], h, cx=k[1], cy=k[2]), (12, 15, 20, 15), last)
    def head_line(self, pr=''): return super().head_line().replace('</w:pPr>', '</w:pPr>' + self.block(self.YEL, 0, 0, 210, 3.5), 1)
    def sheet(self):
        t = self.t; D = B.dxa; A = 'Arial'; tb = f'<w:tabs><w:tab w:val="right" w:pos="{D(180)}"/></w:tabs>'
        return {**self.base_x(A, 9.6), 'TableText': dict(size=9, line=1.1), 'TableHead': dict(size=9, font='b', line=1.08, keep=True), 'ResultText': dict(size=9, line=1.1), 'NavLine': dict(size=8.3, c=t['muted'], ppr=tb), 'CoverTop': dict(size=10.5, ppr=tb), 'CoverType': dict(size=11), 'CoverHold': dict(size=38, font='b', line=1), 'CoverTitle': dict(size=32, font='b', line=1, after=5), 'CoverSubtitle': dict(size=14.5, line=1.2), 'CoverNumber': dict(size=17, font='b', line=1.1), 'CoverLabel': dict(size=8.8),
                'SideHead': dict(size=11.5, font='b', keep=True, line=1.1, after=4, ppr='<w:pBdr><w:top w:val="single" w:sz="8" w:space="4" w:color="23272C"/></w:pBdr>'), 'BandNum': dict(size=27, font='b', line=1), 'BandTitle': dict(size=19, font='b', line=1.05), 'SecNum': dict(size=15, font='b', line=1, keep=True, post='<w:jc w:val="center"/>'), 'Heading1': dict(size=15, font='b', keep=True, line=1, post=self.outline()), 'ViewTitle': dict(size=27, font='b', line=1), 'Verdict': dict(size=14, font='b', line=1.18, after=10), 'Rating': dict(size=22, font='b', line=1.05, after=2), 'Caption': dict(size=9.6, font='b', before=3, after=4, keep=True)}


class Brick(Strict, more.Brick):
    K = 'X'; demi = 'Franklin Gothic Demi'; FIRST = True; FIG1, FIG2 = 56, 84; BARS = ['DDC3B2', '8C3219']; pad_y = 1.75; LEAD = '2A211D'
    PX = [('desk', .4, .6, 1, 58), ('terracotta', .6, .3, 1.5, 92), ('sand', .5, .55, 1, 76)]
    def cover_page(self):
        c = self.c; W = self.width; z = W / max(1, len(c['metrics'])); a = self.t['accent']
        x = self.p(self.run(c['type']) + self.tab + self.run(c['date']), 'CoverTop') + self.gap(5) + self.p(self.run('Analysis result'), 'CoverType') + self.p(self.run(c['decision'], col(a) + self.size('CoverHold', c['decision'], W, 2)), 'CoverHold') + self.gap(3) + self.p(self.run(c['title'], self.size('CoverTitle', c['title'], W, 1)), 'CoverTitle') + self.p(self.run(c['headline']), 'CoverSubtitle')
        x = self.tbl([W], [(self.cell(W, x), {'height': 205})]) + self.tbl([z] * len(c['metrics']), [(''.join(self.cell(z, self.p(self.run(l), 'CoverLabel') + self.p(self.run(b), 'CoverNumber') + self.p(self.run(n), 'CoverLabel'), borders=self.line('top', a, 8), pad=(3, 0, 0, 2)) for l, b, n in c['metrics']), {})])
        self.put_x(x, lambda: self.p(self.block('F8F2EB', 0, 0, 210, 98) + self.block('F8F2EB', 0, 210, 210, 87) + self.at_x(self.shot_x('terracotta', 210, 112, .5, .5), 0, 98, 210, 112, 'Terracotta office building'), 'Picture'), margins=(16, 18, 20, 18))
    def head_x(self, q, first=False): W = self.width; return ('' if first else self.gap(5)) + self.tbl([W], [(self.cell(W, self.title_x(q), borders=self.line('top', self.t['accent'], 10), pad=(2.5, 0, .5, 0)), {})]) + self.p('', 'Rule', '<w:keepNext/>')
    def strip(self, k, h): return lambda: self.p(self.at_x(self.shot_x(k[0], 210, h, *k[1:4]), 0, 0, 210, h, 'Photograph'), 'Picture')
    def pick(self, n): return self.PX[n] if n != 'v' else ('mm', .5, .5, 1, 70)
    def otop(self, n): return self.pick(n)[4] + 9
    def opening(self, q, n, x, last=False): k = self.pick(n); self.put_open(self.title_x(q, 'OpenTitle') + self.gap(2) + x, self.strip(k, k[4]), (k[4] + 9, 18, 20, 18), last)
    def view_page(self):
        verdict, why, risk, chg, conf, rule = self.view_parts(); W = self.width; C = (W - 2 * self.G) / 3; h = self.vh(84, 30)
        x = self.p(self.run('Our view'), 'OpenTitle') + self.p(self.run(verdict), 'OpenLead') + self.gap(2) + self.grid([why, risk + chg, conf + self.kv(self.c['view']['facts'], C, .62) + self.gap(.5)], [C] * 3) + self.gap(2) + self.view_fig(W) + rule + self.about()
        self.put_open(x, self.strip(('mm', .5, .5, 1), h), (h + 9, 18, 20, 18))
    def sheet(self): x = super().sheet(); H = 'Book Antiqua'; a = self.t['accent']; return {**x, 'CoverTitle': dict(size=35, font=H, line=1, after=3), 'CoverHold': dict(size=30, font=H, line=1), 'CoverNumber': dict(size=18, font=H, line=1.05), 'Rating': dict(size=22, font=H, c=a, line=1, after=2), 'SideHead': dict(size=14, font=H, c=a, keep=True, line=1.05, before=2, after=3), 'AboutHead': dict(size=9.3, font='b', keep=True, after=1), 'KvValue': dict(size=9.3, post='<w:jc w:val="right"/>'), 'KvLabel': dict(size=9.3), 'BodyText': dict(size=10, line=1.18, after=5)}


class Cobalt(Strict, more.Cobalt):
    K = 'Y'; demi = 'Franklin Gothic Demi'; FIRST = True; FIG1, FIG2 = 62, 92; RFS = 7.8; BARS = ['B4C2E4', '1B3A8F']; pad_y = 1.6; LEAD = '1A2233'; inline = False
    PX = [('glass_blue', .45, .5, 1, 30), ('geometric', .35, .5, 1.1, 60), ('glass_cyan', .4, .5, 1, 36)]
    def cover_page(self):
        c = self.c; W = 63; br = '<w:r><w:br/></w:r>'
        x = self.p(self.run(c['type'], WH) + br + self.run(c['date'], WH), 'CoverType') + self.gap(22) + self.p(self.run('Analysis result', WH), 'CoverType') + self.p(self.run(c['decision'], WH + self.size('CoverHold', c['decision'], W, 3)), 'CoverHold') + self.gap(8) + self.p(self.run(c['title'], WH + self.size('CoverTitle', c['title'], W, 3)), 'CoverTitle') + self.gap(3) + self.p(self.run(c['headline'], WH), 'CoverSubtitle') + self.gap(9)
        x += self.tbl([W], [(self.cell(W, self.p(self.run(a, WH), 'CoverLabel') + self.p(self.run(b, WH), 'CoverNumber') + self.p(self.run(n, WH), 'CoverLabel'), borders=self.line('top', '7F95D0', 4), pad=(2, 0, 2.5, 0)), {}) for a, b, n in c['metrics']])
        self.put_x(x, lambda: self.p(self.block(self.BL, 0, 0, 86, 297) + self.at_x(self.shot_x('geometric', 124, 297, .5, .5), 86, 0, 124, 297, 'Glass office towers'), 'Picture'), margins=(16, 132, 20, 15), white=True)
    def rail_x(self, pr=''): c = self.c; return self.p(self.run(c['title'], '<w:b/>' + pr), 'RailMenu') + self.p(self.run(self.short, pr), 'RailMenu') + self.p(self.run(c['type'], pr), 'RailMenu')
    def head_line(self, pr=''): return self.rail_x(col(self.BL)) + self.p(self.block(self.t['tint'], 0, 0, self.RAIL, 297), 'Picture')
    LOOSE = 1.05
    def section(self, q, first=False, a=0):
        if self.inline: return self.gap(5) + self.title_x(q) + self.items(q)
        gs = self.groups(self.sec[q][a:], self.width); x = ''
        for i, z in enumerate(gs):
            k = next((m for m, y in enumerate(z) if y[0] == 't'), 0)
            if self.est(z, self.width) > 170 and z[k][0] == 't':  # a table longer than a page stands in the main column, where it can run on
                head = self.title_x(q) if i == 0 and a == 0 else ''; cap = k - 1 if k and z[k - 1][0] in ('tcap', 'sub') else k
                x += (self.rail_row(head or self.p('', 'Small'), self.flow(z[:cap]) + self.p('', 'Small'), .5).replace('<w:pPr>', '<w:pPr><w:keepNext/>') if cap else head) + self.flow(z[cap:]) + self.gap(4)
                x = re.sub(r'<w:pPr><w:keepNext/>(<w:pStyle [^>]*/>)(?:<w:keepNext/>)?', r'<w:pPr>\1<w:keepNext/>', x); continue
            x += self.rail_row(self.title_x(q) if i == 0 and a == 0 else self.p('', 'Small'), self.flow(z), 2 if i + 1 < len(gs) else 6, self.est(z, self.width) > 200)
        return x
    def rail_row(self, left, right, gap=6, split=False):
        r = self.RAIL - 21; g = 61 - r; x = self.tbl([r, g, self.width], [(self.cell(r, left) + self.cell(g, self.p('', 'Small')) + self.cell(self.width, right + self.gap(.5)), {})], indent=-(r + g)); return (x.replace('<w:cantSplit/>', '', 1) if split else x) + self.gap(gap)
    def tower(self, k): return lambda: self.rail_x(WH) + self.p(self.at_x(self.shot_x(k[0], self.RAIL, 240, *k[1:4]), 0, 0, self.RAIL, 240, 'Glass office building') + self.block(self.BL, 0, 240, self.RAIL, 57), 'Picture')
    def pick(self, n): return self.PX[n] if n != 'v' else ('glass_navy', .32, .5, 1, 40)
    def otop(self, n): return self.pick(n)[4]
    def opening(self, q, n, x, last=False): k = self.pick(n); self.put_open(self.title_x(q, 'OpenTitle') + self.gap(3) + x, self.tower(k), (k[4], 15, 20, 76), last)
    def view_page(self):
        verdict, why, risk, chg, conf, rule = self.view_parts(); W = self.width; R = 43; g = 8; L = W - R - g
        x = self.p(self.run('Our view'), 'OpenTitle') + self.gap(2) + self.p(self.run(verdict), 'OpenLead') + self.gap(1) + self.tbl([L, g, R], [(self.cell(L, why + risk + chg) + self.cell(g, self.p('', 'Small')) + self.cell(R, conf + self.kv(self.c['view']['facts'], R, .58) + self.gap(.5)), {})]) + self.gap(2) + self.view_fig(W) + rule + self.gap(2) + self.about()
        self.put_open(x, self.tower(('glass_navy', .32, .5, 1)), (self.vh(40, 18), 15, 20, 76))
    def record_page(self, q):
        self.width = 180; self.inline = True; self.pad_y = .95; c = self.c
        nav = lambda: self.p(self.run(c['title'], '<w:b/>' + WH) + self.run('   ' + self.short, WH) + self.tab + self.run(c['type'], WH) + self.block(self.BL, 0, 0, 210, 16), 'Band'); self.put_x(self.title_x(q) + self.items(q) + self.gap(3) + self.about(), nav, margins=(25, 15, 20, 15), last=True)
    def sheet(self): x = super().sheet(); a = self.t['accent']; x['Caption']['keep'] = True; return {**x, 'CoverTitle': dict(size=31, font='b', line=.98), 'CoverHold': dict(size=31, font='b', line=1), 'CoverLabel': dict(size=8.8), 'CoverNumber': dict(size=16, font='b', line=1.05), 'Rating': dict(size=21, font='b', c=a, line=1.05, after=2), 'AboutHead': dict(size=9.5, font='b', keep=True, after=1), 'BodyText': dict(size=10.3, line=1.2, after=6), 'KvLabel': dict(size=9), 'KvValue': dict(size=9, font='b', post='<w:jc w:val="right"/>'), 'SideHead': dict(size=12.5, font='b', c=a, keep=True, line=1.1, before=3, after=2), 'RailMenu': {**x['RailMenu'], 'after': 2}}


class Tide(Strict, more.Tide):
    K = 'Z'; demi = 'Aptos SemiBold'; FIRST = True; FIG1, FIG2 = 58, 82; BARS = ['9CC4C6', 'D4573A']; pad_y = 1.5; inline = False; NUMC = 'D4573A'; PAD12 = 1.15; OW = 156; LOOSE = 1.08
    PX = [('sea_split', .28, .5, 1, 78), ('sea_top', .5, .9, 1.3, 128), ('sea_calm', .2, .9, 1.5, 92)]
    def cover_page(self):
        c = self.c; W = 130; z = W / 2; cells = [self.cell(z, self.p(self.run(a), 'CoverLabel') + self.p(self.run(b), 'CoverNumber') + self.p(self.run(n), 'CoverLabel'), borders=self.line('top', self.t['rule'], 6), pad=(2.5, 0, 3, 2)) for a, b, n in c['metrics']]
        x = self.p(self.run(c['type'] + '   ' + c['date']), 'CoverType') + self.gap(4) + self.p(self.run('Analysis result'), 'CoverType') + self.p(self.run(c['decision'], col(self.HOT) + self.size('CoverHold', c['decision'], W, 2)), 'CoverHold') + self.gap(3) + self.p(self.run(c['title'], self.size('CoverTitle', c['title'], W - 4, 1)), 'CoverTitle') + self.p(self.run(c['headline']), 'CoverSubtitle') + self.tbl([z, z], [(cells[m] + (cells[m + 1] if m + 1 < len(cells) else self.cell(z, self.p('', 'Small'))), {}) for m in range(0, len(cells), 2)])
        self.put_x(x, lambda: self.p(self.at_x(self.card('sea_split', 0, 128, 160, 169, .42, .5), 0, 0, 210, 297, 'Sea meeting a beach, from above'), 'Picture'), margins=(140, 65, 20, 15))
    def head_line(self, pr=''): c = self.c; return self.p(self.run(c['title'], '<w:b/>' + WH) + self.run('   ' + self.short, WH) + self.tab + self.run(c['type'], WH) + self.block(self.t['accent'], 0, 0, 210, 16), 'NavBand')
    def head_x(self, q, first=False): W = self.width; return ('' if first else self.gap(5)) + self.tbl([W], [(self.cell(W, self.title_x(q), borders=self.line('top', self.HOT, 12), pad=(2.5, 0, 0, 0)), {})]) + self.p('', 'Rule', '<w:keepNext/>')
    def flow(self, its, small=False):
        if self.inline or small: return super().flow(its, small)
        x = ''; W = self.width; pd = 5
        for g in self.groups(its, W):
            n = next((i for i, z in enumerate(g) if z[0] not in ('p', 'note', 'ul')), len(g)); x += super().flow(g[:n])
            if n == len(g): continue
            if self.est(g[n:], W - 2 * pd) > 200: x += super().flow(g[n:]); continue
            self.width = W - 2 * pd; self.CBG = '#' + self.BG; y = super().flow(g[n:]); self.width = W; self.CBG = 'white'; x += self.tbl([W], [(self.cell(W, y + self.gap(.5), self.t['tint'], pad=(pd - 1.5, pd, 2, pd)), {})]) + self.gap(3)
        return x
    def head_next(self): a = B.dxa(12); return self.head_line().replace('<w:pStyle w:val="NavBand"/>', f'<w:pStyle w:val="NavBand"/><w:tabs><w:tab w:val="clear" w:pos="{B.dxa(180)}"/><w:tab w:val="right" w:pos="{B.dxa(168)}"/></w:tabs><w:ind w:left="-{a}" w:right="-{a}"/>')
    def sea(self, k): return lambda: self.p(self.at_x(self.card(k[0], 15, k[4] - 12, 180, 309 - k[4], *k[1:4]), 0, 0, 210, 297, 'The sea'), 'Picture')
    def on_card(self, x, k, last=False): self.put_open(x, self.sea(k), (k[4], 27, 20, 27), last)
    def pick(self, n): return self.PX[n] if n != 'v' else ('sea_calm', .55, .5, 1, 70)
    def otop(self, n): return self.pick(n)[4]
    def opening(self, q, n, x, last=False): self.on_card(self.title_x(q, 'OpenTitle') + self.gap(2) + x, self.pick(n), last)
    def view_page(self):
        verdict, why, risk, chg, conf, rule = self.view_parts(); W = 156; R = 50; g = 8; L = W - R - g
        x = self.p(self.run('Our view'), 'OpenTitle') + self.gap(1) + self.p(self.run(verdict), 'OpenLead') + self.tbl([L, g, R], [(self.cell(L, why + risk + chg) + self.cell(g, self.p('', 'Small')) + self.cell(R, conf + self.kv(self.c['view']['facts'], R, .6) + self.gap(.5)), {})]) + self.gap(2) + self.view_fig(W) + rule + self.gap(1) + self.about()
        self.on_card(x, ('sea_calm', .55, .5, 1, self.vh(70, 36)))
    def record_page(self, q): self.pad_y = .8; self.put_x(self.section(q, True) + self.gap(3) + self.about(), self.head_line, margins=(25, 15, 20, 15), last=True)
    def sheet(self): x = super().sheet(); H = 'Century Gothic'; a = self.t['accent']; return {**x, 'NavBand': dict(size=8.5, ppr=f'<w:tabs><w:tab w:val="right" w:pos="{B.dxa(180)}"/></w:tabs>'), 'CoverTitle': dict(size=28, font=H, line=1, after=4, c=a), 'CoverHold': dict(size=28, font=H, line=1), 'CoverSubtitle': dict(size=13, font=H, line=1.2, after=8), 'Rating': dict(size=20, font=H, c=a, line=1.05, after=2), 'SideHead': dict(size=12.5, font=H, c=self.HOT, keep=True, line=1.1, before=3, after=2), 'AboutHead': dict(size=9, font='b', keep=True, after=1), 'BodyText': dict(size=9.8, line=1.17, after=5), 'KvLabel': dict(size=9), 'KvValue': dict(size=9, font='b', post='<w:jc w:val="right"/>')}


class Dusk(Strict):
    """Dark photo pages with white text; evidence on pale bands with its heading beside it."""
    FIRST = True; demi = 'Aptos SemiBold'; BARS = [dusk.PALE, dusk.SUN]; SH = 'E3E4EA'; LEAD = '23242B'; pad_y = 1.35; FIG1, FIG2 = 62, 62; MARG = (27, 15, 20, 15); on_dark = False; odd = 0; LOOSE = 1.12; SPARE = 12; FILL = 1.25; RFS = 8
    PX = [('street', .5, .45, 92), ('m2', .5, .6, 92), ('m4', .5, .55, 80)]
    DK = ('BodyText', 'SideHead', 'Note', 'Disclose', 'Caption', 'KvLabel', 'KvValue', 'TableText', 'ResultText', 'TableHead', 'SmallText', 'SmallHead', 'Heading1', 'AboutHead', 'Rating', 'ListBullet')
    def cover_page(self):
        c = self.c; W = self.width; z = W / max(1, len(c['metrics']))
        x = self.p(self.run(c['type'], WH) + self.tab + self.run(c['date'], WH), 'CoverTop') + self.gap(161) + self.p(self.run('Analysis result', WH), 'CoverType') + self.p(self.run(c['decision'], col('F0B48E') + self.size('CoverHold', c['decision'], W, 2)), 'CoverHold') + self.gap(2) + self.p(self.run(c['title'], WH + self.size('CoverTitle', c['title'], W, 1)), 'CoverTitle') + self.p(self.run(c['headline'], WH), 'CoverSubtitle')
        x += self.tbl([z] * len(c['metrics']), [(''.join(self.cell(z, self.p(self.run(a, WH), 'CoverLabel') + self.p(self.run(b, WH), 'CoverNumber') + self.p(self.run(n, WH), 'CoverLabel'), borders=self.line('top', '8A8DA6', 4), pad=(3, 0, 0, 2)) for a, b, n in c['metrics']), {})])
        self.put_x(x, lambda: self.p(self.pic(dusk.backdrop('hk_sunset', 172, .47, .5, .4, shade=False), 'jpeg', 210, 297, 'Harbour skyline at sunset', at=(0, 0)), 'Picture'), (13, 15, 20, 15), True)
    def dark(self, x):
        x = re.sub(r'w:val="(' + '|'.join(self.DK) + ')"', r'w:val="\1Dk"', x); x = re.sub(r'<w:shd [^>]*/>', '', x); x = re.sub(r'(<w:(?:top|bottom|left|right) [^>]*w:color=")[0-9A-F]{6}', r'\g<1>7C80A0', x); return re.sub(r'<w:color w:val="[0-9A-F]{6}"/>', '', x)
    def flow(self, its, small=False):
        if not self.inline: return super().flow(its, small)
        x = ''; i = 0
        while i < len(its):
            j = i + 1
            if its[i][0] == 'figure':
                while j < len(its) and its[j][0] == 'note': j += 1
                W = self.width; self.width = W - 12; self.CBG = '#' + dusk.TINT; y = super().flow(its[i:j]); self.width = W; self.CBG = 'white'; x += self.tbl([W], [(self.cell(W, y, dusk.TINT, pad=(5, 6, 3, 6)), {})]) + self.gap(4)
            else:
                while j < len(its) and its[j][0] != 'figure': j += 1
                x += self.dark(super().flow(its[i:j]))
            i = j
        return x
    def head_x(self, q, first=False): return ('' if first else self.gap(4)) + self.title_x(q)
    def section(self, q, first=False, a=0):
        if q == self.appname: return super().section(q, first, a)
        if self.inline: return self.gap(4) + self.dark(self.title_x(q)) + self.items(q)
        gs = self.groups(self.sec[q][a:], self.W2); self.odd += 1; fill = dusk.TINT if self.odd % 2 else None; x = ''; n = len(gs); W = self.width
        for i, z in enumerate(gs):
            k = next((m for m, y in enumerate(z) if y[0] not in ('p', 'note', 'ul')), 0); wide = any(y[0] == 't' and len(y[1][0]) > 5 for y in z) or not k and z[0][0] in ('p', 'note', 'ul') and False
            head = self.title_x(q) if i == 0 and a == 0 else ''; self.width = self.C; left = head + self.flow(z[:k]); self.width = W if wide else self.W2; self.CBG = '#' + dusk.TINT if fill else 'white'; right = self.flow(z[k:]); big = self.est(z[k:], self.width) > 75 and not any(y[0] == 'figure' for y in z); self.width = W; self.CBG = 'white'
            top, bot = (5 if fill else 1) if i == 0 else 1, (5 if fill else 1) if i == n - 1 else 1
            y = (self.grid([left], [W], fill, True, top, 0) if wide and left else '') + self.grid([right], [W], fill, True, 0 if left else top, bot) if wide else self.grid([left or self.p('', 'Small'), right], [self.C, self.W2], fill, True, top, bot)
            x += y.replace('<w:cantSplit/>', '') if big else y
            x += self.gap(5 if i == n - 1 else .5) if not fill or i == n - 1 else ''
        return x
    def pick(self, n): return self.PX[n] if n != 'v' else ('m1', .3, .5, 84)
    def otop(self, n): return self.pick(n)[3] + 8
    def shown(self, title, x, k, last=False):
        over = self.tbl([self.width - 16], [(self.cell(self.width - 16, title, None, '', 'bottom'), {'height': k[3] - self.top - 8})])
        self.put_open(over + self.gap(15) + x, lambda: self.p(self.pic(dusk.backdrop(k[0], k[3], k[1], k[2]), 'jpeg', 210, 297, 'City in the evening', at=(0, 0)), 'Picture'), (self.top, 15, 20, 15), last, True)
    def opening(self, q, n, x, last=False):
        if n == 'v' or x and last: x = self.dark(x)
        m = self.num(q); self.shown(self.p((self.run(m + '   ', col('F0B48E')) if m else '') + self.run(q, WH + ('' if len(q) < 40 else '<w:sz w:val="40"/>')), 'OpenTitle'), x, self.pick(n), last)
    def view_page(self):
        verdict, why, risk, chg, conf, rule = self.view_parts(); W = self.width; C = (W - 2 * self.G) / 3; h = self.vh(84, 20); self.CBG = '#' + dusk.TINT; f = self.view_fig(W - 10); self.CBG = 'white'
        x = self.p(self.run(verdict, WH), 'OpenLead') + self.dark(self.grid([why, risk + chg, conf + self.kv(self.c['view']['facts'], C, .62) + self.gap(.5)], [C] * 3)) + self.gap(2) + (self.tbl([W], [(self.cell(W, f, dusk.TINT, pad=(3, 5, 1, 5)), {})]) + self.gap(3) if f else '') + self.dark(rule + self.about())
        self.shown(self.p(self.run('Our view', WH), 'OpenTitle'), x, ('m1', .3, .5, h))
    def sheet(self):
        x = super().sheet(); D = B.dxa; L = 'Aptos Light'; m = self.t['muted']; right = '<w:jc w:val="right"/>'
        x.update({'NavLine': dict(size=8.3, c=m, ppr=f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="6" w:color="CBCCD0"/></w:pBdr><w:tabs><w:tab w:val="right" w:pos="{D(180)}"/></w:tabs>'), 'CoverType': dict(size=11), 'CoverHold': dict(size=34, font=L, line=1), 'CoverTitle': dict(size=36, font=L, line=1, after=3), 'CoverSubtitle': dict(size=14.5, font=L, line=1.15, after=10), 'OpenTitle': dict(size=34, font=L, line=.98), 'OpenLead': dict(size=14, font=L, line=1.14, after=7),
                  'Rating': dict(size=21, font=L, line=1, after=2), 'AboutHead': dict(size=9, font='b', keep=True, after=1), 'Disclose': dict(size=8.2, line=1.14, c=m), 'KvLabel': dict(size=9), 'KvValue': dict(size=9, post=right), 'BodyText': dict(size=9.9, line=1.18, after=5), 'Note': dict(size=8, before=3, after=5, c=m, line=1.15), 'SmallText': dict(size=8.3, line=1.05), 'SmallHead': dict(size=8.3, font='b', keep=True, line=1.05), 'ListBullet': dict(size=9.9, after=4, line=1.18)})
        x.update({k + 'Dk': {**x[k], 'c': {'SideHead': 'F0B48E', 'Note': 'DADBE6', 'Disclose': 'DADBE6'}.get(k, 'FFFFFF')} for k in self.DK}); return x


SET = {'7': (Dusk, '7_Dusk'), '8': (Brick, '8_Brick'), '9': (Cobalt, '9_Cobalt'), '10': (Tide, '10_Tide'), '11': (Pine, '11_Pine'), '12': (Graphite, '12_Graphite')}


def design(k):
    """The design with this number or name (nightline to graphite), with the class that draws it."""
    import github_six; every = {**github_six.SET, **SET}; return next(v for n, v in every.items() if k in (n, v[1].split('_')[1].lower()))


if __name__ == '__main__':
    sys.modules.setdefault('strict', sys.modules['__main__']); k, f, out = sys.argv[1:4]; d, name = design(k); d(json.load(open(f))).build(out); print(name, f)
