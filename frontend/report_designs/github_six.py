"""The report designs Nightline, Broadsheet, Mosaic, Gallery, Panorama and Orbit.
Only the look is here. Words, figures, sections and links come from the content file."""
import copy, math, re, sys
from pathlib import Path
import engine, templates as TP, figures, new_format as F, published as Q
from engine import B, R, WHITE, NB, col, sz, photo, crop, fade, Image, ImageDraw
from templates import ImageEnhance, pb
from strict import para, BREAK, long_view
CLEAN = lambda s: re.sub(r'\|[^⟧]*⟧|⟦\^[^⟧]*⟧|⟦', '', re.sub(r'^@([^|]+)\|.*', r'\1', s))
SUP = str(Q.charts.SYSTEM) + '/'; Q.FILES.update({'G': (SUP + 'Georgia.ttf', SUP + 'Georgia Bold.ttf'), 'CG': ('Century Gothic.ttf', 'Century Gothic Bold.ttf')})
for f in (SUP + 'Georgia.ttf', 'Century Gothic.ttf'): Q.fm.fontManager.addfont(str(Q.DF / f))
plain = engine.T; engine.T = lambda c: CLEAN(plain(c))


class Any:
    K = 'P'; CHART = ''
    def __init__(self, c):
        c = {'headline': '', 'metrics': [], 'body': [], 'disclosure': '', 'footer': '', 'status': '', 'date': '', 'type': '', 'decision': '', **copy.deepcopy(c)}
        B.Report.__init__(self, {'title': c['title'], 'type': 'report', 'contents': False, 'language': 'en-GB'}, 'monolith'); self.c = c; v = c.get('view') or {}; P = lambda s: {**para(s), 'style': 'ListBullet'}
        self.t = {**self.t, 'mark_shade': None, 'bar': 'B8C0CC', 'good': '1B7A43', 'warn': 'A85B00', 'bad': 'B3261E', **self.look, 'size': self.S}; self.pw, self.ph = self.page; self.top, self.right, self.bottom, self.left = self.margins; self.width = self.pw - self.left - self.right; self.x = ''; self.pics = {}
        self.decision = c['decision']; self.sort = c['type']; self.key = [tuple(m) for m in c['metrics'][:4]]; self.view = v.get('verdict', ''); self.conf = ('Confidence', *v['confidence']) if v else None; self.rule = ('Rule behind the decision', [para(v['rule'])]) if v else None
        self.why = [(v.get('why_head') or 'Three reasons', [P(s) for s in v['why']]), ('The main risk', [para(v['risk'])]), ('What would change the decision', [P(s) for s in v['change']])] if v else []
        self.d = {'title': c['title'], 'headline': c['headline'], 'header': ['', c['date'], c['status']], 'footer': c['footer'], 'facts': [([(a, False)], [(b, False)]) for a, b in (v.get('facts') or c.get('facts') or [])], 'fig': None}
        t = f = n = 0; self.secs = []; self.last = ''
        if v.get('fig'): f = 1; cap = 'Figure 1. ' + v['fig']['caption']; self.pics[cap] = v['fig']['figure']; self.d['fig'] = {'caption': cap, 'note': para(v['fig']['note'])['runs']}
        for k, z in c['body']:
            if k in ('h', 'appendix'): n += 1; self.secs.append((str(n), z, [])); self.last = str(n) if k == 'appendix' else self.last; continue
            if not self.secs: n = 1; self.secs.append(('1', c['type'], []))
            out = self.secs[-1][2]
            if k == 'tcap': t += 1; out.append(('caption', f'Table {t}. {z}'))
            elif k == 'sub': out.append(('caption', z))
            elif k == 't': out.append(('table', F.rows(z)))
            elif k == 'figure': f += 1; cap = f"Figure {f}. {z['caption']}"; self.pics[cap] = z['figure']; out += [('caption', cap), ('image', None)]
            elif k == 'ul': out += [('bullet', P(s)) for s in z]
            else: out.append(('note' if k == 'note' else 'text', para(z)))
    def run(self, text, pr=''):
        if '⟦' not in text: return super().run(text, pr)
        x = ''; fc = lambda z: f'<w:r><w:fldChar w:fldCharType="{z}"/></w:r>'; ink = '' if 'FFFFFF' in pr else col(self.t['mark_ink'])
        for z in re.split(r'(⟦[^⟧]*⟧)', text):
            if z.startswith('⟦^'): n = re.sub(r'\W', '_', z[2:-1])[:40]; self.marks = getattr(self, 'marks', 900) + 1; x += f'<w:bookmarkStart w:id="{self.marks}" w:name="{n}"/><w:bookmarkEnd w:id="{self.marks}"/>'
            elif z.startswith('⟦'):
                a, u = z[1:-1].rsplit('|', 1); to = '\\l "' + re.sub(r'\W', '_', u[1:])[:40] + '"' if u.startswith('#') else f'"{B.esc(u)}"'
                x += fc('begin') + f'<w:r><w:instrText xml:space="preserve"> HYPERLINK {to} </w:instrText></w:r>' + fc('separate') + super().run(a, pr + ink + '<w:u w:val="single"/>') + fc('end')
            elif z: x += super().run(z, pr)
        return x
    def tbl(self, widths, rows, **k): return super().tbl(widths, rows, **k) if widths and rows else ''
    def links(self, x):
        def one(m):
            a, u = m[1].split('|'); fc = lambda z: f'<w:r><w:fldChar w:fldCharType="{z}"/></w:r>'; return fc('begin') + f'<w:r><w:instrText xml:space="preserve"> HYPERLINK "{u}" </w:instrText></w:r>' + fc('separate') + super(Any, self).run(a, col(self.t['mark_ink']) + '<w:u w:val="single"/>') + fc('end')
        return re.sub(r'<w:r>(?:(?!</w:r>).)*?<w:t[^>]*>@([^<]+)</w:t></w:r>', one, x)
    def widths(self, rows, W):
        """A column never gets less than its longest word needs, as long as the page has room for it."""
        h = [engine.T(c) for c in rows[0]]; ws = super().widths(rows, W)
        if self.dots and 'Likelihood' in h and W < 150 or len(h) >= 5 or W < 130:
            em = self.S * getattr(self, 'wide', 1) * (.84 if self.tiny else 1) * .205; need = [max([len(z) for r in rows for z in ([engine.T(r[j])] if r is not rows[0] and len(engine.T(r[j])) < 12 else re.split(r'[\s/]', engine.T(r[j])))] or [1]) * em + 4.4 for j in range(len(h))]
            if self.dots and 'Likelihood' in h: need[h.index('Likelihood')] = 45
            if 'Level' in h: need[h.index('Level')] += 2  # the coloured label needs a little more
            tot = [min(60, max(len(engine.T(r[j])) for r in rows)) + 1 for j in range(len(h))]; k = min(1, W / sum(need)); need = [z * k for z in need]; free = W - sum(need); return [a + free * b / sum(tot) for a, b in zip(need, tot)]
        if 'Link' in h:  # the name of a website stays on one line
            j = h.index('Link'); need = max(len(engine.T(r[j])) for r in rows) * self.S * getattr(self, 'wide', 1) * (.84 if self.tiny else 1) * .205 + 4.4; big = max(range(len(h)), key=lambda i: ws[i])
            if big != j and ws[j] < need <= W * .4: ws[big] -= need - ws[j]; ws[j] = need
        return ws
    tiny = False
    def table(self, rows, W, noted=False):
        self.tiny = len(rows[0]) > 5 or self.inapp; k = self.bars, self.heat; pad = self.pad_y; self.pad_y = pad * (self.app_pad if self.inapp else 1)
        fig = re.compile(r'^\**\(?[\d.,]+[x%]?\)?\**$'); word = {'Not found': '–', 'Not comparable': '—'}  # a column of figures stays right-aligned when some cells are words
        cols = {j for j in range(1, len(rows[0])) if any(engine.T(r[j]) in word for r in rows[1:]) and sum(bool(fig.match(engine.T(r[j]))) for r in rows[1:]) >= 2}
        if cols: rows = [[[para(word[engine.T(c)])] if j in cols and engine.T(c) in word else c for j, c in enumerate(r)] for r in rows]
        try: x = super().table(rows, W, noted)
        except (ValueError, ZeroDivisionError): self.bars = self.heat = (); x = super().table(rows, W, noted); self.bars, self.heat = k
        if cols: x = x.replace('>–</w:t>', '>Not found</w:t>').replace('>—</w:t>', '>Not comparable</w:t>')
        if self.tiny: x = x.replace('w:val="TableText"', 'w:val="SmallText"').replace('w:val="TableHead"', 'w:val="SmallHead"')
        x = re.sub(r'<w:tcBorders>(.*?)</w:tcBorders>', lambda m: '<w:tcBorders>' + ''.join(sorted(re.findall(r'<w:\w+ [^>]*/>', m[1]), key=lambda z: ['top', 'left', 'bottom', 'right'].index(re.match(r'<w:(\w+)', z)[1]))) + '</w:tcBorders>', x)
        if len(rows) > 13 and W < 150:  # a long table in a narrow column runs on to the next column, its first and last rows kept together
            r = re.split(r'(?=<w:tr[ >])', x); x = ''.join(z.replace('<w:keepNext/>', '') if 2 < i < len(r) - 2 else z for i, z in enumerate(r))
        self.tiny = False; self.pad_y = pad; return self.links(x)
    inapp = False; app_pad = .82
    def chart(self, n, w, h, caption, **change):
        t = {**self.t, **change}; png, alt = figures.draw(self.K, self.pics[caption], t['bar'], t['chart'], w, h, 9 if w > 90 else 8, '#' + t.get('bg', 'FFFFFF')); return self.p(self.pic(png, 'png', w, h, f'{caption} {alt}'), 'Picture')
    def about(self, pr='', c=None): return self.p(self.run('About this report', '<w:b/>' + pr), 'AboutHead') + self.p(self.run(self.c['disclosure'], pr), 'Disclose') if self.c['disclosure'] else ''
    def body(self):
        if not self.last: return super().body() + self.gap(3) + self.about()
        all_, i = self.secs, int(self.last) - 1; self.secs = all_[:i]; x = super().body(); self.secs = all_[i:]; self.inapp = True; x += self.p('', extra=BREAK + '<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>') + super().body(); self.inapp = False; self.secs = all_
        return x + self.gap(3) + self.about()
    def items(self, its, W):
        """A paragraph that leads into a table or a figure stays with it."""
        x = ''; a = 0
        for i, (k, v) in enumerate(its):
            if k == 'text' and i + 1 < len(its) and its[i + 1][0] in ('caption', 'table'): x += self.plain_items(its[a:i], W) + self.text(v, W).replace('<w:keepLines/>', '<w:keepNext/><w:keepLines/>'); a = i + 1
        return x + self.plain_items(its[a:], W)
    def plain_items(self, its, W): return super().items(its, W)
    def figure(self, caption, W, note):
        x = self.p(self.run(caption), 'Caption') + self.chart(2, W, self.fig_h, caption).replace('<w:pStyle w:val="Picture"/>', '<w:pStyle w:val="Picture"/><w:keepNext/>' if note else '<w:pStyle w:val="Picture"/>'); return x + (self.p(self.runs(note['runs']), 'Note') if note else '')
    def fit(self, size, text, W, lines=1):
        """Long names and decisions are set smaller, so the page keeps its layout. Returns the size and the lines it takes."""
        k = .3528 * .53 * getattr(self, 'wide', 1); word = max([len(z) for z in text.split()] or [1]); s = size
        while s > 13 and (word * s * k > W or len(text) * s * k > lines * W * .93): s -= 1
        return sz(s), math.ceil(len(text) * s * k / (W * .93)) or 1, s
    def facts(self, W, a=.5, style='bottom', pr='', c=None, right=False, pad=1.3):
        ln = self.line(style, c or self.t['rule'], 6); return self.tbl([W * a, W * (1 - a)], [(self.cell(W * a, self.p(self.runs(k, pr), 'FactLabel'), borders=ln, pad=(pad, 0, pad, 1)) + self.cell(W * (1 - a), self.p(self.runs(v, pr, bold=''), 'FactValue', '<w:jc w:val="right"/>' if right else ''), borders=ln, pad=(pad, 0, pad, 0)), {}) for k, v in self.d['facts']]) + self.gap(.5)
    def plain_view(self):
        """For a report without an 'Our view' page: the result, the facts that came with it and the note."""
        d = self.decision; return self.p(self.run('Analysis result'), 'PageTitle') + self.p(self.run(d[:1].upper() + d[1:]), 'Verdict') + self.facts(self.width, .26, pad=1.7) + self.gap(4) + self.about()
    def figx(self, W, h, **k): f = self.d['fig']; return self.p(self.run(f['caption']), 'Caption') + self.chart(1, W, h, f['caption'], **k) + self.p(self.runs(f['note']), 'Note') if f else ''
    def confx(self, a='', b=''): return self.p(self.run('Confidence', b), 'MetricLabel') + self.p(self.run(self.conf[1], a), 'MetricNumber') + self.p(self.run(self.conf[2], b), 'MetricNote')
    def rulex(self, pr=''): return self.p(self.run(self.rule[0], pr), 'MetricLabel') + ''.join(self.p(self.runs(p['runs'], pr), 'RuleText') for p in self.rule[1])
    def styles(self):
        x = super().styles(); S = self.S; mk = lambda id, size, c='', after=0, keep='', b='': f'<w:style w:type="paragraph" w:customStyle="1" w:styleId="{id}"><w:name w:val="{id}"/><w:basedOn w:val="Normal"/><w:pPr>{keep}<w:spacing w:before="0" w:after="{after}" w:line="259" w:lineRule="auto"/></w:pPr><w:rPr>{b}{col(c) if c else ""}{sz(size)}</w:rPr></w:style>'
        kn = '<w:keepNext/>'; return x.replace('</w:styles>', mk('SmallText', S * .82) + mk('SmallHead', S * .82, keep=kn, b='<w:b/>') + mk('AboutHead', 9, after=20, keep=kn, b='<w:b/>') + mk('Disclose', 8.2, self.t['muted']) + '</w:styles>')


class Nightline(Any, TP.Nightline):
    K = 'B'; S = 10; bars = (); heat = ()
    def pages_(self):
        d, t, W = self.d, self.t, self.width; art = fade(crop(photo('trails'), 210 / 297, .35, .55, 1.27).resize((1654, 2339)), '060C17', [(0, .55), (.16, .1), (.42, .12), (.68, .84), (1, .96)]); pale = 'B9C4D8'
        bg = lambda: self.p(self.art(art, 210, 297, (0, 0), 'City towers above curving light trails at night'), 'Header'); s1, n1, _ = self.fit(30, self.decision, 108, 2); s2, n2, z2 = self.fit(45, d['title'], W, 2); bw = 62 if len(self.decision) < 11 else 120
        x = self.p(self.run(self.sort, '<w:b/>' + WHITE) + self.tab + self.run(d['header'][1], WHITE), 'CoverTop') + self.gap(106 - (n1 - 1) * 10 - (n2 - 1) * z2 * .33)
        x += self.tbl([bw], [(self.cell(bw, self.p(self.run('Analysis result', WHITE), 'MetricLabel') + self.p(self.run(self.decision, WHITE + s1), 'Badge'), t['accent'], valign='center', pad=(3, 6, 3.5, 6)), {})]) + self.gap(8) + self.p(self.run(d['title'], WHITE + s2), 'CoverTitle') + self.p(self.run(d['headline'], col('D5DCEA')), 'CoverSubtitle')
        w = W / max(1, len(self.key)); x += self.tbl([w] * len(self.key), [(''.join(self.cell(w, self.p(self.run(a, col(pale)), 'MetricLabel') + self.p(self.run(v, WHITE + self.fit(21, v, w - 5)[0]), 'MetricNumber') + self.p(self.run(y, col(pale)), 'MetricNote'), borders=self.line('top', 'FFFFFF', 12), pad=(3, 0, 0, 4)) for a, v, y in self.key), {})])
        self.section(x, bg, lambda: self.foot(pale), (14, 20, 18, 20)); head = lambda: self.p(self.run(d['title'], '<w:b/>' + col(t['ink'])) + self.tab + self.field('STYLEREF "heading 1"', self.secs[0][1] if self.secs else ''), 'Header', pb('bottom', t['ink'], 6, 6))
        if not self.c.get('view'): self.section(self.plain_view(), head)
        else:
            pale = 'C5CEDF'; L, G = 98, 10; Rw = W - L - G; y = self.p(self.run('Our view', WHITE), 'PageTitle') + self.p(self.run(self.view, WHITE), 'Verdict')
            left = ''.join(self.p(self.run(g, WHITE), 'SideHead') + self.bullets(ps, 'FF8B70', WHITE) for g, ps in self.why).replace('<w:numId w:val="1"/>', '<w:numId w:val="90"/>') + self.gap(.5)
            right = self.confx(WHITE, col(pale)) + self.gap(4) + self.facts(Rw, .5, 'top', WHITE, '33425F') + (self.gap(3) + self.tbl([Rw], [(self.cell(Rw, self.figx(Rw - 6, 44), 'FFFFFF', pad=(1, 3, 1, 3)), {})]) + self.gap(.5) if d['fig'] else '')
            y += self.tbl([L, G, Rw], [(self.cell(L, left) + self.cell(G, self.p('')) + self.cell(Rw, right), {})]) + self.gap(4) + self.tbl([W], [(self.cell(W, self.rulex(WHITE), t['accent'], pad=(3.5, 5, 4, 5)), {})]) + self.gap(4) + self.about(col(pale))
            self.section(y, lambda: self.p(self.block(t['ink'], 0, 0, 210, 297) + self.run(d['title'], '<w:b/>' + WHITE) + self.tab + self.run(self.sort, col(pale)), 'Header'), lambda: self.foot(pale), (22, 20, 20, 20))
        self.section(self.body(), head, last=True)


class Broadsheet(Any, TP.Broadsheet):
    K = 'G'; app_pad = .62
    def plain_items(self, its, W): return TP.Template.items(self, its, W)
    def chart(self, n, w, h, caption, **k): return super().chart(n, w, h, caption, **{'bg': self.t['page'], **k})
    def pages_(self):
        d, t, W = self.d, self.t, self.width; im = crop(photo('geometric'), W / 88, .5, .55).resize((1400, round(1400 * 88 / W))).convert('L').convert('RGB'); im = Image.blend(im, Image.new('RGB', im.size, '#C9A98A'), .16); line = d['headline'] or d['title']
        x = self.p(self.run(self.sort, self.fit(40, self.sort, W)[0]), 'Masthead') + self.p(self.run(d['title'], '<w:b/>') + self.tab + self.run(d['header'][1]), 'Dateline') + self.p(self.run(line, self.fit(32, line, W, 2)[0]), 'CoverTitle') + self.p(self.art(im, W, 88, alt='Glass office towers seen from below, in black and white'), 'Picture') + self.gap(5); w = (W - 20) / 3
        a = self.p(self.run('Analysis result'), 'MetricLabel') + self.p(self.run(self.decision, col(t['accent']) + self.fit(34, self.decision, w, 4)[0]), 'Badge') + (self.confx() if self.conf else ''); b = self.p(self.run('Our view'), 'SideHead') + self.p(self.run(self.view), 'Verdict') if self.view else ''
        c = ''.join(self.p(self.run(k), 'MetricLabel') + self.p(self.run(v, self.fit(20, v, w)[0]), 'MetricNumber') + self.p(self.run(y), 'MetricNote', '' if (k, v, y) == self.key[-1] else pb('bottom', t['ink'], 4, 5)) + ('' if (k, v, y) == self.key[-1] else self.gap(2.5)) for k, v, y in self.key)
        x += self.columns([z for z in (a, b, c) if z], W, 5); head = lambda: self.p(self.paper() + self.run(d['title'], '<w:b/>' + col(t['ink'])) + self.tab + self.run(self.sort), 'Header', f'<w:pBdr><w:bottom w:val="double" w:sz="4" w:space="5" w:color="{t["ink"]}"/></w:pBdr>')
        self.section(x, lambda: self.p(self.paper(), 'Header'), None, (15, 18, 20, 18))
        if not self.c.get('view'): y = self.plain_view()
        else:
            y = self.columns([self.p(self.run(g), 'SideHead') + self.bullets(ps) for g, ps in self.why], W, 5) + self.gap(5); rule = self.p(self.run(self.rule[0], '<w:b/>' + col(t['accent'])), None, pb('top', t['accent'], 18, 5)) + ''.join(self.p(self.runs(p['runs']), 'RuleText') for p in self.rule[1])
            fw = 98 if d['fig'] else W / 2 + 12; ow = W - fw - 8; lf, rt = (self.figx(fw, 50), self.facts(ow, .54, 'top', right=True) + self.gap(3) + rule) if d['fig'] else (self.facts(fw, .5, 'top', right=True), rule); y += self.tbl([fw, 8, ow], [(self.cell(fw, lf) + self.cell(8, self.p('')) + self.cell(ow, rt), {})]) + self.gap(3) + self.about()
        self.section(y, head); self.section(self.body(), head, last=True)


class Mosaic(Any, TP.Mosaic):
    K = 'CG'; bars = ()
    def pages_(self):
        d, t = self.d, self.t; dark, teal, mint, sun = '0C3B3A', '0B7D70', 'DDECE6', t['accent']; im = ImageEnhance.Brightness(crop(photo('street'), 140 / 148, 1, .5)).enhance(1.25).resize((1400, 1480)); ink = t['ink']; P = (9, 9, 6, 6); k = self.key + [('', '', '')] * (4 - len(self.key))
        def bg(): return self.p(self.art(im, 140, 148, (0, 0), 'Tram tracks and a tram in a Hong Kong street at night') + self.block(sun, 140, 0, 70, 74) + self.block(teal, 140, 74, 70, 74) + self.block(dark, 0, 148, 210, 78) + self.block(mint, 0, 226, 70, 45) + self.block('FFFFFF', 70, 226, 70, 45) + self.block(teal, 140, 226, 70, 71), 'Header')
        def tile(a, v, y, c, m): return self.p(self.run(a, col(m)), 'MetricLabel') + self.p(self.run(v, col(c) + self.fit(24, v, 53)[0]), 'TileNumber') + self.p(self.run(y, col(m)), 'MetricNote')
        rows = [(self.cell(140, self.p(''), span=2) + self.cell(70, self.tbl([70], [(self.cell(70, self.p(self.run('Analysis result', col(ink)), 'MetricLabel') + self.p(self.run(self.decision, col(ink) + self.fit(44, self.decision, 50, 3)[0]), 'TileBig'), pad=P), {'height': 58.5}), (self.cell(70, tile(*k[0], 'FFFFFF', 'D6EEE9'), pad=P), {'height': 58})]) + self.gap(.2)), {'height': 148}),
                (self.cell(210, self.p(self.run(self.sort + '   ' + d['header'][1], col('A8D3C9')), 'MetricLabel') + self.p(self.run(d['title'], WHITE + self.fit(31, d['title'], 182, 2)[0]), 'CoverTitle') + self.p(self.run(d['headline'], col('D6EEE9')), 'CoverSubtitle'), valign='center', pad=(0, 9, 0, 16), span=3), {'height': 78}),
                (self.cell(70, tile(*k[1], ink, t['muted']), pad=(9, 9, 2, 5)) + self.cell(70, tile(*k[2], ink, t['muted']), pad=(9, 9, 2, 5)) + self.cell(70, tile(*k[3], 'FFFFFF', 'D6EEE9'), pad=(9, 9, 2, 5)), {'height': 50})]
        def foot(): return self.p(self.run(d['footer'], '<w:b/>') + self.tab + self.field('PAGE', '1', WHITE), 'Footer', f'<w:ind w:left="{B.dxa(9)}"/>') + self.p(self.run(d['header'][2]), 'Footer', f'<w:ind w:left="{B.dxa(9)}" w:right="{B.dxa(76)}"/>')
        self.section(self.tbl([70] * 3, rows), bg, foot, (-.3, 0, -3, 0)); W = self.width; g = 5; cw = (W - g) / 2; head = lambda: self.p(self.block(dark, 0, 0, 140, 5) + self.block(teal, 140, 0, 35, 5) + self.block(sun, 175, 0, 35, 5) + self.run(d['title'], '<w:b/>' + col(ink)) + self.tab + self.run(self.sort), 'Header')
        if not self.c.get('view'): y = self.plain_view()
        else:
            cards = [self.p(self.run(a), 'SideHead') + self.bullets(ps) for a, ps in self.why] + [self.p(self.run(self.rule[0], WHITE), 'SideHead') + ''.join(self.p(self.runs(p['runs'], WHITE), 'RuleText') for p in self.rule[1])]; order = [0, 2, 1, 3]; y = self.p(self.run('Our view'), 'PageTitle') + self.p(self.run(self.view), 'Verdict')
            tight = long_view(self.c)
            for i in (0, 2): y += self.tbl([cw, g, cw], [(''.join(self.cell(cw, cards[order[i + j]], dark if order[i + j] == 3 else t['tint'], pad=(3, 5, 2, 5) if tight else (5, 6, 4, 6)) + (self.cell(g, self.p('')) if not j else '') for j in (0, 1)), {})]) + self.gap(3 if tight else g)
            conf = self.p(self.run('Confidence'), 'MetricLabel') + self.p(self.run(self.conf[1]), 'TileNumber') + self.p(self.run(self.conf[2]), 'MetricNote'); lf, rt = (conf + self.gap(.5 if tight else 2) + self.facts(cw - 6, .5, pad=.6 if tight else 1.3), self.figx(cw, 30 if tight else 44)) if d['fig'] else (self.facts(cw - 6, .5), conf)
            y += self.tbl([cw, g, cw], [(self.cell(cw, lf, pad=(0, 0, 0, 6)) + self.cell(g, self.p('')) + self.cell(cw, rt), {})]) + self.gap(3) + self.about()
        self.section(y, head); self.section(self.body(), head, last=True)


class Gallery(Any, TP.Gallery):
    K = 'A'
    def hang(self, rows, first=True):
        """A paragraph that leads into a table or a figure stays with it."""
        keep = self.stay
        big = lambda x: '<w:tbl>' in x or '<w:drawing>' in x; return super().hang([(keep(a), keep(b)) if b and not big(b) and i + 1 < len(rows) and big(rows[i + 1][1]) else (a, b) for i, (a, b) in enumerate(rows)], first)
    def stay(self, x): return re.sub(r'<w:p>(<w:pPr>)?(<w:pStyle [^>]*/>)?(?!<w:keepNext/>)', lambda m: '<w:p><w:pPr>' + (m[2] or '') + '<w:keepNext/>' + ('' if m[1] else '</w:pPr>'), x)
    def parts(self):
        """As in the template, but a table with many columns or rows takes the full width of the page."""
        full, x = self.secs, ''; part = lambda n, h, its: (setattr(self, 'secs', [(n, h, its)]), TP.Gallery.body(self))[1]
        for n, h, its in full:
            i = next((i for i, (k, v) in enumerate(its) if k == 'table' and (len(v[0]) > 5 or len(v) > 13)), None)
            if i is None: x += part(n, h, its); continue
            a = i - 1 if i and its[i - 1][0] == 'caption' else i; b = i + 1
            while b < len(its) and its[b][0] == 'note': b += 1
            first = not a; before = '' if first else part(n, h, its[:a]); x += self.stay(before) if a and all(k == 'text' for k, _ in its[:a]) else before; x += (self.stay(self.heading(n, h).replace('<w:jc w:val="right"/>', '')) if first else '') + TP.Template.items(self, its[a:b], self.width) + self.gap(4)
            if b < len(its): x += part(n, h, its[b:]).replace(self.p(self.mark_head(n, self.run(n + engine.NB + engine.NB, col(self.t['mark_ink'])) + self.run(h)), 'Heading1'), self.p(''), 1)
        self.secs = full
        for _, h, _ in full:  # a long word in a heading stays on one line
            w = max(map(len, h.split()), default=0)
            if w > 12: x = x.replace(self.run(h), self.run(h, sz(17 * 12 / w)))
        return x
    def body(self):
        x = Gallery.parts
        if not self.last: return x(self) + self.gap(2) + self.about()
        all_, i = self.secs, int(self.last) - 1; self.secs = all_[:i]; y = x(self); self.secs = all_[i:]; self.inapp = True; y += self.p('', extra=BREAK + '<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>') + x(self); self.inapp = False; self.secs = all_; return y + self.gap(2) + self.about()
    def pages_(self):
        d, t = self.d, self.t; plum = t['head']; im = crop(photo('terracotta'), 118 / 297, .42, .5).resize((1000, 2517)); soft = 'E9D3DC'; bg = lambda: self.p(self.art(im, 118, 297, (92, 0), 'Terracotta apartment tower with rows of windows') + self.block(plum, 0, 0, 92, 297), 'Header')
        w = 70; x = self.p(self.run(self.sort, '<w:b/>' + WHITE), 'CoverTop') + self.p(self.run(d['header'][1], col(soft)), 'CoverTop') + self.gap(12) + self.p(self.run(d['title'], WHITE + self.fit(33, d['title'], w, 4)[0]), 'CoverTitle') + self.p(self.run(d['headline'], col(soft)), 'CoverSubtitle') + self.gap(4)
        x = self.tbl([w], [(self.cell(w, x), {'height': 96})]) + self.gap(.5) + self.tbl([110], [(self.cell(110, self.p(self.run('Analysis result', WHITE), 'MetricLabel') + self.p(self.run(self.decision, WHITE + self.fit(25, self.decision, 90)[0]), 'Badge'), t['accent'], valign='center', pad=(4, 14, 5, 5)), {'height': 18})], indent=-14) + self.gap(6)
        x += self.tbl([w], [(self.cell(w, self.p(self.run(a, col(soft)), 'MetricLabel') + self.p(self.run(v, WHITE), 'MetricNumber') + self.p(self.run(y, col(soft)), 'MetricNote'), borders=self.line('top', '86506A', 6), pad=(2.5, 0, 2.5, 0)), {}) for a, v, y in self.key])
        self.section(x, bg, lambda: self.p(self.run(d['footer'], '<w:b/>' + WHITE), 'Footer') + self.p(self.run(d['header'][2], col(soft)), 'Footer', f'<w:ind w:right="{B.dxa(210 - 18 - 14 - 72)}"/>'), (16, 18, 24, 14)); W = self.width; Rw = W - self.M - self.G
        head = lambda: self.p(self.block(t['accent'], 0, 0, 8, 300) + self.run(d['title'], '<w:b/>' + col(plum)) + self.tab + self.run(self.sort), 'Header')
        if not self.c.get('view'): y = self.plain_view()
        else:
            rows = [(self.p(self.run('Our view'), 'MarginHead'), self.p(self.run(self.view), 'Verdict'))] + [(self.p(self.run(g), 'MarginLabel'), self.bullets(ps)) for g, ps in self.why] + [(self.p(self.run(self.rule[0]), 'MarginLabel'), ''.join(self.p(self.runs(p['runs'], '<w:b/>' + col(t['mark_ink']))) for p in self.rule[1]))]; fs = d['facts']; n = 5 if len(fs) > 6 or len(fs) == 5 else 3; fw = Rw / n
            facts = self.tbl([fw] * n, [(''.join(self.cell(fw, self.p(self.runs(a), 'FactLabel') + self.p(self.runs(v, bold=''), 'FactValue'), t['tint'], pad=(2, 2, 1, 2.5)) for a, v in (fs[i:i + n] + [([], [])] * n)[:n]), {}) for i in range(0, len(fs), n)]) + self.gap(.5)
            rows += [(self.p(self.run('Confidence'), 'MarginLabel') + self.p(self.run(self.conf[1], col(t['mark_ink'])), 'MarginBig') + self.p(self.run(self.conf[2]), 'MarginNote'), facts)] + ([(self.p(self.run(d['fig']['caption']), 'MarginLabel') + self.p(self.runs(d['fig']['note']), 'MarginNote'), self.chart(1, Rw, 27 if long_view(self.c) else 44, d['fig']['caption']))] if d['fig'] else []); y = self.hang(rows) + self.gap(2) + self.about()
        self.section(y, head); self.section(self.body(), head, last=True)


class Panorama(Any, TP.Panorama):
    K = 'D'
    def pages_(self):
        d, t, W = self.d, self.t, self.width; h = 106; im = crop(photo('desk'), 297 / h, .5, .62).resize((2340, round(2340 * h / 297))); im = fade(im, '0A1F1A', [(0, .62), (.3, .08), (1, 0)]); bg = lambda: self.p(self.art(im, 297, h, (0, 0), 'Small plant on a sunlit office desk') + self.block('F2A93B', 0, h, 300, 2.2), 'Header')
        x = self.p(self.run(self.sort, '<w:b/>' + WHITE) + self.tab + self.run(d['header'][1], WHITE), 'CoverTop') + self.gap(82); g = 9; tw, dw = (108, 58) if self.key else (180, 76); mw = W - tw - dw - 2 * g
        a = self.p(self.run(d['title'], self.fit(38, d['title'], tw, 3)[0]), 'CoverTitle') + self.p(self.run(d['headline']), 'CoverSubtitle'); dec = self.p(self.run('Analysis result', WHITE), 'MetricLabel') + self.p(self.run(self.decision, WHITE + self.fit(27, self.decision, dw - 10, 4)[0]), 'Badge') + (self.gap(3) + self.confx(WHITE, col('D9EEE8')) if self.conf else '')
        half = mw / 2; ms = self.tbl([half, half], [(''.join(self.cell(half, self.p(self.run(k), 'MetricLabel') + self.p(self.run(v, self.fit(21, v, (half - 4) * .84)[0]), 'MetricNumber') + self.p(self.run(y), 'MetricNote'), borders=self.line('top', t['rule'], 6), pad=(2, 0, 4, 4)) for k, v, y in (self.key[i:i + 2] + [('', '', '')])[:2]), {}) for i in range(0, len(self.key), 2)]) + self.gap(.5)
        x += self.tbl([tw, g, dw, g, mw] if self.key else [tw, g, dw], [(self.cell(tw, a, pad=(14, 0, 0, 0)) + self.cell(g, self.p('')) + self.cell(dw, dec, t['accent'], pad=(5, 5, 5, 6)) + (self.cell(g, self.p('')) + self.cell(mw, ms, pad=(12, 0, 0, 0)) if self.key else ''), {'height': 57})]); self.section(x, bg, None, (12, 16, 16, 16))
        def head():
            links = [f'<w:hyperlink w:anchor="Section{n}">{self.run(s.split(": ")[0].replace(" ", NB))}</w:hyperlink>' for n, s, _ in self.secs]; return self.p(self.block(t['accent'], 0, 0, 300, 3) + self.run(d['title'].replace(' ', NB), '<w:b/>' + col(t['head'])) + self.run('     ') + self.run('     ').join(links), 'Header', pb('bottom', t['rule'], 6, 6))
        if not self.c.get('view'): y = self.plain_view()
        else:
            g = 8; c = (W - 3 * g) / 4 + 1; R4 = W - 3 * (c + g); cs = [c * 1.62, c * .62, c * .76] if long_view(self.c) else [c] * 3; y = self.p(self.run('Our view'), 'PageTitle') + self.p(self.run(self.view), 'Verdict'); cells, ws = '', []
            for c, (a, ps) in zip(cs, self.why): cells += self.cell(c, self.p(self.run(a), 'SideHead') + self.bullets(ps), borders=self.line('top', t['accent'], 24), pad=(3, 0, 0, 0)) + self.cell(g, self.p('')); ws += [c, g]
            y += self.tbl(ws + [R4], [(cells + self.cell(R4, self.facts(R4 - 8, .5, pad=.9) + self.gap(.5), t['tint'], pad=(3, 4, 2, 4)), {})]) + self.gap(3); lw = (W - 3 * g) / 2 + 2 + g if d['fig'] else W; rule = self.tbl([lw], [(self.cell(lw, self.rulex(WHITE), t['accent'], pad=(3.5, 8, 4, 6)), {})]) + self.gap(3) + self.about()
            y += self.tbl([lw, g, W - lw - g], [(self.cell(lw, rule) + self.cell(g, self.p('')) + self.cell(W - lw - g, self.figx(W - lw - g, 24 if long_view(self.c) else 34)), {})]) if d['fig'] else rule
        self.section(y, head, None, (25, 16, 16, 16)); full = self.width; self.width = (W - 12) / 2; x = self.body(); self.width = full; self.section(x, head, last=True, more=f'<w:cols w:num="2" w:space="{B.dxa(12)}"/>')


class Orbit(Any, TP.Orbit):
    K = 'P'; S = 10.5; PW = 116
    def text(self, v, W): return TP.Template.text(self, v, W)
    def pages_(self):
        d, t, W = self.d, self.t, self.width; art = self.cover_art(); soft = 'CFDDD4'; gold = 'E9C36A'; s1, n1, _ = self.fit(28, self.decision, W); s2, n2, z2 = self.fit(40, d['title'], W, 2)
        x = self.p(self.run(self.sort, '<w:b/>' + WHITE) + self.tab + self.run(d['header'][1], WHITE), 'CoverTop') + self.gap(154 - (n2 - 1) * z2 * .34) + self.p(self.run('Analysis result', col(soft)), 'MetricLabel') + self.p(self.run(self.decision, col(gold) + s1), 'MetricNumber') + self.gap(3) + self.p(self.run(d['title'], WHITE + s2), 'CoverTitle') + self.p(self.run(d['headline'], col(soft)), 'CoverSubtitle')
        w = W / max(1, len(self.key)); x += self.tbl([w] * len(self.key), [(''.join(self.cell(w, self.p(self.run(a, col(soft)), 'MetricLabel') + self.p(self.run(v, col(gold) + self.fit(20, v, (w - 5) * .84)[0]), 'MetricNumber') + self.p(self.run(y, col(soft)), 'MetricNote'), borders=self.line('top', t['accent'], 12), pad=(3, 0, 0, 5)) for a, v, y in self.key), {})]); self.section(x, lambda: self.p(self.art(art, 210, 297, (0, 0), 'Mountain at golden hour inside a circle with gold rings', 90), 'Header'), lambda: self.foot(soft), (13, 20, 20, 20))
        ring = Image.new('RGB', (900, 900), 'white'); q = ImageDraw.Draw(ring)
        for r_, wd, cc in ((420, 10, '#EFE6CC'), (340, 10, '#E3CF9B'), (260, 12, '#C8982E')): q.ellipse((900 - r_ - 60, 60 - r_, 900 + r_ - 60, 60 + r_), outline=cc, width=wd)
        head = lambda: self.p(self.art(ring, 42, 42, (168, 0)) + self.run(d['title'], '<w:b/>' + col(t['head'])) + self.run('     ' + self.sort), 'Header')
        if not self.c.get('view'): y = self.plain_view()
        else:
            g = 8; c = (W - 2 * g) / 3; cs = [c * 1.5, c * .68, c * .82] if long_view(self.c) else [c] * 3; half = (W - 10) / 2; y = self.p(self.run('Our view'), 'PageTitle') + self.p(self.run(self.view), 'Verdict')
            if d['fig']: y += self.panel(self.p(self.run(d['fig']['caption']), 'PanelTitle') + self.p(self.runs(d['fig']['note']), 'PanelNote'), self.chart(1, self.PW, 27 if long_view(self.c) else 44, d['fig']['caption'], bg=t['tint']))
            y += self.tbl([cs[0], g, cs[1], g, cs[2]], [(''.join(self.cell(cs[i], self.p(self.run(a), 'SideHead') + self.bullets(ps)) + (self.cell(g, self.p('')) if i < 2 else '') for i, (a, ps) in enumerate(self.why)), {})]) + self.gap(3)
            other = self.p(self.run(self.rule[0]), 'QuoteLabel') + ''.join(self.p(self.runs(p['runs']), 'Pull') for p in self.rule[1]) + self.confx(); y += self.tbl([half, 10, half], [(self.cell(half, self.facts(half)) + self.cell(10, self.p('')) + self.cell(half, other), {})]) + self.gap(3) + self.about()
        self.section(y, head, None, (24, 20, 18, 20)); self.section(self.body(), head, last=True)
    def figure(self, caption, W, note): return self.panel(self.p(self.run(caption), 'PanelTitle') + (self.p(self.runs(note['runs']), 'PanelNote') if note else ''), self.chart(2, W - 52, 58, caption, bg=self.t['tint']))


SET = {str(i): (k, f'{i}_{k.__name__}') for i, k in enumerate((Nightline, Broadsheet, Mosaic, Gallery, Panorama, Orbit), 1)}
