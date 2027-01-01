"""Shared parts of the newer designs: photo backgrounds, side-by-side columns and tables."""
import io, re
import engine as E
from published import Pub, B, WH
from PIL import Image, ImageDraw, ImageFilter
INK, SUN, PALE, TINT = '262A46', 'C4602A', 'BFC2CE', 'F3F3F1'


def backdrop(name, h, cx=.5, cy=.5, bcx=.5, pw=210, ph=297, inset=15, r=15, shade=True):
    """One page picture: the sharp photo down to h mm with one round corner, over a dark blurred copy of itself."""
    k = 8; W, H = pw * k, ph * k; px = lambda v: round(v * k)
    back = E.crop(E.photo(name), W / H, bcx, .5).convert('RGB').resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(17)).resize((W, H), Image.BICUBIC)
    back = Image.blend(back, Image.new('RGB', (W, H), '#1B1E36'), .80)
    w = px(pw - inset); im = E.crop(E.photo(name), w / px(h), cx, cy).convert('RGB').resize((w, px(h)), Image.LANCZOS)
    if shade:
        g = Image.linear_gradient('L').resize(im.size); dark = Image.new('RGB', im.size, '#14162A')
        im = Image.composite(dark, im, g.point(lambda v: int(min(1, max(0, (v / 255 - .36) / .46)) ** .8 * 205))); top = g.transpose(Image.FLIP_TOP_BOTTOM).point(lambda v: int(max(0, (v / 255 - .70) / .30) * 190)); im = Image.composite(dark, im, top)
    m = Image.new('L', im.size, 255); d = ImageDraw.Draw(m); q = px(r); d.rectangle((w - q, px(h) - q, w, px(h)), fill=0); d.pieslice((w - 2 * q, px(h) - 2 * q, w - 1, px(h) - 1), 0, 90, fill=255)
    back.paste(im, (0, 0), m); b = io.BytesIO(); back.save(b, 'JPEG', quality=90); return b.getvalue()


class Dusk(Pub):
    K = 'B'; demi = 'Aptos SemiBold'; MARG = (30, 15, 20, 15); G = 7; pad_y = 1.9
    LOOK = dict(font='Aptos', head_font='Aptos Light', size=9.8, ink='23242B', muted='63656E', rule='CBCCD0', accent=INK, bar=PALE, chart=INK, tint=TINT)
    def __init__(self, c):
        super().__init__(c); self.C = (self.width - 2 * self.G) / 3; self.W2 = 2 * self.C + self.G; self.out = ''; s = None; self.sec = {}
        n = 0; self.app = []; rec = False
        for k, v in c['body']:
            if k == 'tcap': n += 1; v = f'Table {n}. {v}'
            if k == 'appendix': rec = True; continue
            if rec: self.app.append((k, v)); continue
            if k == 'h': s = self.sec.setdefault(v, [])
            elif s is not None: s.append((k, v))
    # ---- pieces
    def grid(self, cells, ws, fill=None, bleed=False, top=0, bottom=0):
        g = self.G; w, x = [], ''; n = len(ws)
        for i, (c, z) in enumerate(zip(cells, ws)):
            if i: w.append(g); x += self.cell(g, self.p('', 'Small'), fill)
            l = self.left if bleed and i == 0 else 0; r = self.right if bleed and i == n - 1 else 0
            w.append(z + l + r); x += self.cell(z + l + r, c, fill, pad=(top, l, bottom, r))
        return self.tbl(w, [(x, {})], indent=-self.left if bleed else 0)
    COLS = {'RMB billion|2021': (42, 20, 17, 17, 22), 'Company|Why it is similar': (36, 42, 16, 24), 'Check|Result': (32, 18, 18, 50), 'Figure A|Figure B': (28, 28, 34, 28)}
    def widths(self, rows, W):
        k = self.COLS.get('|'.join(E.T(c) for c in rows[0][:2])); return [z * W / sum(k) for z in k] if k else super().widths(rows, W)
    def tab_(self, rows, w, hi=None, dark=False):
        k = self.width; self.width = w; x = self.links(self.numbers(rows, False)); self.width = k
        if hi is not None:
            def shade(m):
                cs = re.split(r'(?=<w:tc>)', m[0]); c = cs[hi + 1]; s = f'<w:shd w:val="clear" w:color="auto" w:fill="E3E4EA"/>'; c = re.sub(r'<w:shd [^>]*/>', '', c)
                cs[hi + 1] = c.replace('</w:tcBorders>', '</w:tcBorders>' + s, 1) if '</w:tcBorders>' in c else c.replace('<w:tcMar>', s + '<w:tcMar>', 1); return ''.join(cs)
            x = re.sub(r'<w:tr[ >].*?</w:tr>', shade, x, flags=re.S)
        if dark:
            x = re.sub(r'w:val="(TableText|TableHead|ResultText|SmallText|SmallHead)"', lambda m: f'w:val="{"HeadDark" if "Head" in m[1] else "TextDark"}"', x)
            x = re.sub(r'(<w:(?:top|bottom|left|right) [^>]*w:color=")[0-9A-F]{6}', r'\g<1>7C80A0', x); x = re.sub(r'<w:color w:val="[0-9A-F]{6}"/>', WH, x)
        return x + self.gap(.5)
    # ---- pages
    def sheet(self):
        D = B.dxa; W = self.width; AL = 'Aptos Light'; rt = f'<w:tabs><w:tab w:val="right" w:pos="{D(W)}"/></w:tabs>'; R = '<w:jc w:val="right"/>'; stops = (35, 74, 109, 155)
        nav = lambda c: f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="7" w:color="{c}"/></w:pBdr><w:tabs>' + ''.join(f'<w:tab w:val="left" w:pos="{D(z)}"/>' for z in stops) + '</w:tabs>'
        rule = lambda s, c, n=4, sp=5: f'<w:pBdr><w:{s} w:val="single" w:sz="{n}" w:space="{sp}" w:color="{c}"/></w:pBdr>'; w = 'FFFFFF'; soft = 'DADBE6'
        return {'Nav': dict(size=8, ppr=nav('9A9CA6')), 'NavDark': dict(size=8, ppr=nav('C9CAD6'), c=w), 'CoverTop': dict(size=11, ppr=rt.replace(str(D(W)), str(D(W - 6)))), 'CoverTitle': dict(size=50, font=AL, line=.95, after=4), 'CoverSubtitle': dict(size=17, font=AL, line=1.12, after=17), 'CoverLabel': dict(size=9), 'CoverNumber': dict(size=17, font=AL, line=1.05),
                'OpenLabel': dict(size=11, font='b', after=3), 'OpenTitle': dict(size=29, font=AL, line=.98), 'OpenLead': dict(size=15, font=AL, line=1.14, after=8), 'BodyDark': dict(size=10.5, line=1.2, after=8, c=w), 'SideDark': dict(size=10.5, font='b', c='F0B48E', keep=True, line=1.15, after=1), 'NoteDark': dict(size=8, c=soft, before=3), 'HeadDark': dict(size=9.2, font='b', c=w, keep=True), 'TextDark': dict(size=9.2, c=w, line=1.08), 'HeadGap': dict(size=18, line=1, after=6),
                'Heading1': dict(size=18, font=AL, before=0, after=6, c='23242B', keep=True, line=1, post=self.outline()), 'SideHead': dict(size=10.5, font='b', c=SUN, keep=True, line=1.15, after=1), 'BodyText': dict(size=10.5, line=1.22, after=8), 'TableText': dict(size=9.4, line=1.1), 'TableHead': dict(size=9.4, font='b', line=1.1, keep=True), 'ResultText': dict(size=9.4, line=1.1), 'PanelHead': dict(size=10, font='b', ppr=rule('top', '77787F'), line=1.12, after=3, post=R), 'PanelSub': dict(size=9.2, line=1.15, after=4, post=R), 'PanelNote': dict(size=8, line=1.15, c=self.t['muted'], post=R), 'Caption': dict(size=9.8, font='b', before=0, after=4, keep=True), 'Note': dict(size=8, before=3, after=7, c=self.t['muted'], line=1.15)}


