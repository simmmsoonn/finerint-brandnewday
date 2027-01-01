"""Six research report templates. Run: python3 templates.py [1-6 ...]"""
from engine import *
from PIL import ImageEnhance
pb = lambda side, c, n, sp=4: f'<w:pBdr><w:{side} w:val="single" w:sz="{n}" w:space="{sp}" w:color="{c}"/></w:pBdr>'


class Nightline(Template):
    """Full-page night photo, one dark summary page, then clean white pages with heavy headings."""
    no = 5; name = 'Nightline'; S = 10.5; margins = (27, 20, 20, 20); bars = ('Price',); bar_ink = 'bar'; heat = ('Change',); head_rule = 18
    look = dict(font='Aptos', head_font='Aptos', head_bold=True, ink='0B1526', muted='56617A', rule='D3D9E3', head='0B1526', accent='E4472B', on_accent='FFFFFF', mark_ink='C93A20', tint='EFF2F7', bar='AEB9CC', chart='0B1526', bad='C62F17')
    def more(self, st):
        t = self.t; return {'CoverTitle': st('CoverTitle', 45, 0, 6, .9, head=True), 'Verdict': st('Verdict', 17, 0, 12, 1.12), 'PageTitle': st('PageTitle', 40, 0, 6, 1, head=True, keep=True), 'SideHead': st('SideHead', 14, 9, 4, 1.05, rpr='<w:b/>', keep=True, ppr=pb('top', '5B6B8A', 6, 6)), 'Heading1': st('Heading1', 26, 20, 6, 1, head=True, c=t['head'], keep=True, name='heading 1', post='<w:outlineLvl w:val="0"/>')}


class Broadsheet(Template):
    """A financial newspaper: warm paper, big serif headlines, thin rules and columns."""
    no = 2; name = 'Broadsheet'; S = 10; margins = (27, 18, 20, 18); wide = 1.06; fig_h = 50; heat = (); top_rule = None; head_rule = 6; end_rule = 12; pad_y = 1.35
    look = dict(font='Georgia', head_font='Georgia', head_bold=True, ink='1E1A17', muted='6A5E54', rule='D9C9B6', head='1E1A17', accent='9B1B30', on_accent='FFFFFF', mark_ink='9B1B30', tint='FBE8D6', bar='CDB9A3', chart='9B1B30', bg='FFF5EA', page='FFF5EA', bad='1E1A17', good='2E6B4F', warn='A4560B')
    def paper(self): return self.block(self.t['page'], 0, 0, 210, 297)
    def level(self, word): return self.run(word, '<w:b/>' + col((self.t['good'], self.t['warn'], '9B1B30')[RANK[word]]))
    def columns(self, parts, W, g=7):
        """Side by side, with a thin rule between them."""
        n = len(parts); w = (W - g * 2 * (n - 1)) / n; ws = []; c = ''
        for i, p in enumerate(parts):
            cw = w + (g if i < n - 1 else 0) + (g if i else 0); ws.append(cw); c += self.cell(cw, p, borders=self.line('left', self.t['ink'], 4) if i else '', pad=(0, g if i else 0, 0, g if i < n - 1 else 0))
        return self.tbl(ws, [(c, {})])
    def heading(self, n, h): return self.p(self.mark_head(n, self.run(h)), 'Heading1')
    def versus(self, h, r, W):
        t = self.t; k = '<w:keepNext/>'; big = lambda j: self.p(self.run(h[j]), 'MetricLabel', k) + self.p(self.runs(R.one(r[j]), bold=''), 'VersusText', k) + self.p(self.run(h[j + 2]), 'MetricLabel', k) + self.p(self.runs(R.one(r[j + 2])))
        return self.columns([big(0), big(1)], W, 6)
    def more(self, st):
        t = self.t; b = '<w:b/>'; tabs = self.tabs
        return {'Masthead': st('Masthead', 40, 0, 4, 1, head=True, c=t['accent'], ppr=f'<w:pBdr><w:top w:val="single" w:sz="36" w:space="6" w:color="{t["ink"]}"/></w:pBdr>'), 'Dateline': st('Dateline', 11, 0, 12, 1.1, ppr=f'<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="{t["ink"]}"/><w:bottom w:val="single" w:sz="4" w:space="4" w:color="{t["ink"]}"/></w:pBdr>' + tabs),
                'CoverTitle': st('CoverTitle', 32, 0, 12, 1, head=True, c=t['ink']), 'Badge': st('Badge', 34, 0, 9, 1, head=True), 'Verdict': st('Verdict', 11.5, 0, 0, 1.22), 'SideHead': st('SideHead', 14, 0, 5, 1.05, rpr=b, keep=True), 'MetricNumber': st('MetricNumber', 21, 0, 1, 1, head=True, c=t['ink']),
                'Heading1': st('Heading1', 22, 20, 7, 1.02, head=True, c=t['head'], keep=True, name='heading 1', ppr=f'<w:pBdr><w:top w:val="single" w:sz="18" w:space="6" w:color="{t["ink"]}"/></w:pBdr>', post='<w:outlineLvl w:val="0"/>'), 'VersusText': st('VersusText', 14, 0, 7, 1.12, rpr=b), 'ListBullet': st('ListBullet', 10, 0, 5, 1.14, name='List Bullet'), 'RuleText': st('RuleText', 11.5, 0, 0, 1.15)}


class Mosaic(Template):
    """A cover built from tiles, then cards, dot scales and small bars inside the tables."""
    no = 6; name = 'Mosaic'; S = 9.5; wide = 1.18; margins = (25, 18, 20, 18); dots = True; bars = ('Weight',); head_fill = '0C3B3A'; head_ink = 'FFFFFF'; zebra = 'F1F6F3'; row_rule = ''; head_rule = 0; heat = ()
    look = dict(font='Century Gothic', head_font='Century Gothic', head_bold=True, ink='0C2B2A', muted='4C6462', rule='CFDDD8', head='0C3B3A', accent='F6B31B', on_accent='0C2B2A', mark_ink='0B6B62', tint='E9F2EE', bar='A9C4BC', chart='0B7D70', good='0B7D70', warn='B25A00', bad='B4301F')
    def heading(self, n, h):
        t = self.t; k = '<w:keepNext/>'; q = 11
        return self.gap(5).replace('<w:pPr>', '<w:pPr>' + k) + self.tbl([q, self.width - q], [(self.cell(q, self.p(self.run(n), 'HeadNumber'), t['accent'], valign='center') + self.cell(self.width - q, self.p(self.mark_head(n, self.run(h)), 'Heading1'), valign='center', pad=(0, 4, 0, 0)), {'height': q})]) + self.gap(3).replace('<w:pPr>', '<w:pPr>' + k)
    def versus(self, h, r, W):
        t = self.t; g = 5; w = (W - g) / 2; k = '<w:keepNext/>'
        c = lambda j: self.cell(w, self.p(self.run(h[j]), 'MetricLabel', k) + self.p(self.runs(R.one(r[j]), bold=''), 'VersusText', k), t['tint'], valign='center', pad=(4, 6, 4, 6)); l = lambda j: self.cell(w, self.p(self.run(h[j], WHITE), 'MetricLabel') + self.p(self.runs(R.one(r[j]), WHITE), 'TableText'), self.head_fill, pad=(3.5, 6, 4, 6))
        e = self.cell(g, self.p('')); return self.tbl([w, g, w], [(c(0) + e + c(1), {}), (l(2) + e + l(3), {})]) + self.gap(1)
    def more(self, st):
        t = self.t; b = '<w:b/>'; return {'TileBig': st('TileBig', 46, 6, 0, 1, head=True), 'TileNumber': st('TileNumber', 24, 4, 3, 1, head=True), 'CoverTitle': st('CoverTitle', 31, 5, 7, 1, head=True), 'CoverSubtitle': st('CoverSubtitle', 13.5, 0, 0, 1.15), 'HeadNumber': st('HeadNumber', 17, 0, 0, 1, head=True, c=t['ink'], ppr='', post='<w:jc w:val="center"/>', keep=True), 'Verdict': st('Verdict', 13, 0, 10, 1.15, c=t['mark_ink'], rpr=b),
                'Heading1': st('Heading1', 20, 0, 0, 1, head=True, c=t['head'], keep=True, name='heading 1', post='<w:outlineLvl w:val="0"/>'), 'SideHead': st('SideHead', 12.5, 0, 4, 1.05, rpr=b, keep=True), 'TableHead': st('TableHead', 8.5, 0, 0, 1.05, rpr=b, keep=True), 'ResultText': st('ResultText', 10, 0, 0, 1, rpr=b)}


class Gallery(Template):
    """Colour panel beside a tall photo; inside, headings and captions hang in a side margin."""
    no = 8; name = 'Gallery'; S = 10.5; margins = (27, 18, 20, 18); heat = ('Rent on new leases', 'Change'); row_rule = None; head_rule = 6; M, G = 43, 7
    look = dict(font='Franklin Gothic Book', head_font='Franklin Gothic Demi', head_bold=False, ink='2B1B22', muted='6F5B62', rule='DDD2CF', head='4A1631', accent='D96B2B', on_accent='FFFFFF', mark_ink='B14E14', tint='F8F1EC', bar='CDB7AE', chart='4A1631', bad='B3261E', good='2D7A55')
    def hang(self, rows, first=True):
        """Rows of (margin text, main text). A thin line runs above each one."""
        M, G = self.M, self.G; W = self.width - M - G; out = []
        for a, b in rows:
            ln = self.line('top', self.t['head'], 12) if 'MarginHead' in a or 'Heading1' in a else self.line('top', self.t['rule'], 6)
            out.append((self.cell(M, a or self.p(''), borders=ln, pad=(2.6, 0, 3, 0)) + self.cell(G, self.p(''), borders=ln) + self.cell(W, b, borders=ln, pad=(2.6, 0, 3.4, 0)), {}))
        return self.tbl([M, G, W], out)
    def body(self):
        W = self.width - self.M - self.G; x = ''
        for n, h, its in self.secs:
            rows, i, a = [], 0, self.p(self.mark_head(n, self.run(n + NB + NB, col(self.t['mark_ink'])) + self.run(h)), 'Heading1')
            while i < len(its):
                k, v = its[i]; side, main = '', ''
                if k == 'caption':
                    side += self.p(self.run(v), 'MarginLabel'); i += 1; k2, v2 = its[i]; main = self.chart(2, W, 58, v) if k2 == 'image' else self.table(v2, W); i += 1
                elif k == 'table': main = self.table(v, W); i += 1
                elif k == 'bullet':
                    while i < len(its) and its[i][0] == 'bullet': main += self.bullets([its[i][1]]); i += 1
                else: main = self.text(v, W); i += 1
                while i < len(its) and its[i][0] == 'note': side += self.p(self.runs(its[i][1]['runs']), 'MarginNote'); i += 1
                rows.append((a + side, main + (self.gap(.5) if main.endswith('</w:tbl>') else ''))); a = ''
            x += self.hang(rows) + self.gap(5)
        return x
    def more(self, st):
        t = self.t; r = '<w:jc w:val="right"/>'; b = '<w:b/>'
        return {'CoverTitle': st('CoverTitle', 34, 0, 8, .95, head=True), 'CoverSubtitle': st('CoverSubtitle', 15, 0, 0, 1.12), 'Badge': st('Badge', 25, 0, 0, 1, head=True), 'MetricNumber': st('MetricNumber', 21, 0, 0, 1, head=True), 'Verdict': st('Verdict', 15.5, 0, 2, 1.12, c=t['head']),
                'MarginHead': st('MarginHead', 21, 0, 4, 1, head=True, c=t['head'], post=r), 'Heading1': st('Heading1', 17, 0, 6, 1.02, head=True, c=t['head'], keep=False, name='heading 1', post=r + '<w:outlineLvl w:val="0"/>'), 'MarginLabel': st('MarginLabel', 10.5, 0, 3, 1.08, rpr=b, c=t['ink'], post=r), 'MarginBig': st('MarginBig', 21, 0, 2, 1, head=True, post=r), 'MarginNote': st('MarginNote', 9, 0, 3, 1.1, c=t['muted'], post=r)}


class Panorama(Template):
    """Landscape pages for reading on a screen: wide photo, three-part summary, two flowing columns and a menu of links."""
    no = 3; name = 'Panorama'; S = 10; page = (297, 210); margins = (27, 16, 18, 16); wide = .95; short = {'Conditions and next steps': 'Next steps', 'What we couldn’t confirm': 'Not confirmed'}; head_rule = 0; head_fill = 'E3EEE9'; pad_y = 1.35
    look = dict(font='Gill Sans MT', head_font='Gill Sans MT', head_bold=True, ink='15231F', muted='53645E', rule='D2DDD8', head='0F4D43', accent='0F4D43', on_accent='FFFFFF', mark_ink='0F6B5B', tint='F0F5F2', bar='AFC6BE', chart='0F6B5B', bad='C0392B', good='1F7A4D', warn='A85B00')
    def heading(self, n, h): return self.p(self.mark_head(n, self.run(n + NB + NB, col('C77A0A')) + self.run(h)), 'Heading1')
    def more(self, st):
        t = self.t; b = '<w:b/>'; return {'CoverTitle': st('CoverTitle', 40, 0, 5, .95, head=True, c=t['head']), 'CoverSubtitle': st('CoverSubtitle', 17, 0, 0, 1.1, c=t['muted']), 'Badge': st('Badge', 27, 0, 0, .95, head=True), 'Verdict': st('Verdict', 16, 0, 7, 1.1, c=t['mark_ink']), 'SideHead': st('SideHead', 14, 0, 4, 1.05, rpr=b, keep=True), 'BigRule': st('BigRule', 16, 0, 0, 1.12),
                'Heading1': st('Heading1', 20, 14, 5, 1.02, head=True, c=t['head'], keep=True, name='heading 1', ppr=pb('top', t['accent'], 18, 5), post='<w:outlineLvl w:val="0"/>'), 'ListBullet': st('ListBullet', 11, 0, 4, 1.1, name='List Bullet')}


class Orbit(Template):
    """Circles: a round photo with gold rings, a gauge, and charts in tinted panels with the caption at the side."""
    no = 7; name = 'Orbit'; S = 11; margins = (27, 20, 20, 20); wide = .92; head_rule = 12; end_rule = 12; heat = ('Change',); dots = True
    look = dict(font='Calibri', head_font='Cambria', head_bold=True, ink='1A2420', muted='5D665F', rule='D9D6C8', head='12372A', accent='C8982E', on_accent='1A2420', mark_ink='8A6410', tint='F5F2E7', bar='CFC9B3', chart='12372A', trace='12372A', bad='A8321F', good='2D7A55', warn='A86A00')
    def cover_art(self):
        k = 10; W, H = 210 * k, 297 * k; im = Image.new('RGB', (W, H), '#12372A'); d = ImageDraw.Draw(im); cx, cy, r = 132 * k, 97 * k, 74 * k
        for q, w, c in ((126, 5, '#24503F'), (110, 7, '#3A6450'), (97, 9, '#7F7A3C'), (83, 14, '#C8982E')): d.ellipse((cx - q * k, cy - q * k, cx + q * k, cy + q * k), outline=c, width=w)
        ph = crop(photo('golden'), 1, .6, .42).resize((2 * r, 2 * r)); m = Image.new('L', (4 * r, 4 * r), 0); ImageDraw.Draw(m).ellipse((0, 0, 4 * r - 1, 4 * r - 1), fill=255); im.paste(ph, (cx - r, cy - r), m.resize((2 * r, 2 * r)))
        return im
    def panel(self, side, main, sw=46):
        """A tinted panel across the page: caption at the side, chart on the right."""
        t = self.t; W = self.width; return self.tbl([sw, W - sw], [(self.cell(sw, side, t['tint'], pad=(6, 5, 5, 6), borders=self.line('top', t['accent'], 18)) + self.cell(W - sw, main, t['tint'], valign='center', pad=(5, 5, 5, 0), borders=self.line('top', t['accent'], 18)), {})]) + self.gap(5)
    def heading(self, n, h): return self.p(self.mark_head(n, self.run(n + NB + NB, col(self.t['accent'])) + self.run(h)), 'Heading1')
    def more(self, st):
        t = self.t; r = '<w:jc w:val="right"/>'; b = '<w:b/>'; rule = lambda s: pb(s, t['accent'], 12, 6)
        return {'CoverTitle': st('CoverTitle', 42, 0, 6, .95, head=True), 'CoverSubtitle': st('CoverSubtitle', 17, 0, 14, 1.1), 'MetricNumber': st('MetricNumber', 22, 0, 1, 1, head=True, c=t['head']), 'Verdict': st('Verdict', 15, 0, 9, 1.12, c=t['head']), 'PageTitle': st('PageTitle', 34, 0, 5, 1, head=True, c=t['head'], keep=True),
                'PanelTitle': st('PanelTitle', 12, 0, 4, 1.08, rpr=b, c=t['ink'], post=r), 'PanelNumber': st('PanelNumber', 30, 0, 3, 1, head=True, c=t['head'], post=r), 'PanelNote': st('PanelNote', 9.5, 0, 0, 1.1, c=t['muted'], post=r), 'QuoteLabel': st('QuoteLabel', 13, 6, 2, 1.1, rpr=b, c=t['mark_ink'], ppr=rule('top'), keep=True), 'Pull': st('Pull', 13, 0, 8, 1.15, c=t['head'], ppr=rule('bottom')),
                'Heading1': st('Heading1', 24, 18, 6, 1.02, head=True, c=t['head'], keep=True, name='heading 1', post='<w:outlineLvl w:val="0"/>'), 'SideHead': st('SideHead', 13.5, 0, 4, 1.05, rpr=b, c=t['head'], keep=True)}


