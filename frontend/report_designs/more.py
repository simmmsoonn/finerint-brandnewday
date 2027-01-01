"""Shared parts of Brick, Cobalt and Tide: colours, text styles and photo pages."""
import io
import published as Q, engine as E
from dusk import Dusk
from published import B
Q.FILES.update({'X': Q.FILES['A'], 'Y': Q.FILES['A'], 'Z': Q.FILES['B']})


class Base(Dusk):
    BG = 'FFFFFF'; HOT = ''; CHH = (70, 70, 50, 58); KEY = 'X'
    SH = 'E3E4EA'
    def tab_(self, rows, w, hi=None, dark=False):
        x = super().tab_(rows, w, hi, dark).replace('E3E4EA', self.SH)
        if hi is not None and self.head_fill: i = x.index('</w:tr>'); x = x[:i].replace(f'w:fill="{self.SH}"', f'w:fill="{self.head_fill}"') + x[i:]
        return x
    def card(self, name, x, y, w, h, *a):  # photo page with a white card, as one picture
        im = E.Image.open(io.BytesIO(self.shot_x(name, 210, 297, *a))); k = im.size[0] / 210; E.ImageDraw.Draw(im).rectangle((x * k, y * k, (x + w) * k, (y + h) * k), fill='white'); b = io.BytesIO(); im.save(b, 'JPEG', quality=91); return b.getvalue()
    def widths(self, rows, W):
        h = '|'.join(E.T(c) for c in rows[0][:2])
        k = {'Figure A|Figure B': (26, 25, 32, 32), 'Case|First-year growth': (17.4, 14.2, 14.7, 15.8, 12.8, 15, 15, 15), 'Date|Event': (24, 48, 18, 40), 'What|Why': (34, 40, 18, 24), 'Risk|Likelihood': (44, 22, 28, 26)}.get(h)
        return [z * W / sum(k) for z in k] if k else super().widths(rows, W)
    def shot_x(self, name, w, h, cx=.5, cy=.5, zoom=1, dark=0):
        im = E.crop(E.photo(name), w / h, cx, cy, zoom).convert('RGB'); px = (round(w * 9), round(h * 9)); im = im.resize(px) if im.size[0] > px[0] else im
        if dark: im = E.Image.blend(im, E.Image.new('RGB', im.size, '#101820'), dark)
        b = io.BytesIO(); im.save(b, 'JPEG', quality=91); return b.getvalue()
    def at_x(self, data, x, y, w, h, alt=''): return self.pic(data, 'jpeg', w, h, alt, at=(x, y))
    def foot_(self, w, white=False):
        x = self.footer(white); W0 = self.pw - self.MARG[1] - self.MARG[3]; tb = f'<w:tabs><w:tab w:val="clear" w:pos="{B.dxa(W0)}"/><w:tab w:val="right" w:pos="{B.dxa(w)}"/></w:tabs><w:ind w:right="0"/>'
        return x if abs(w - W0) < .1 else x.replace('<w:pStyle w:val="Footer"/>', '<w:pStyle w:val="Footer"/>' + tb)
    def put_x(self, xml, head, margins=None, white=False, last=False):
        m = margins or (self.top, self.right, self.bottom, self.left); w = self.pw - m[1] - m[3]
        s = self.sect([('header', 'default', self.part('header', head)), ('footer', 'default', self.part('footer', lambda: self.foot_(w, white)))], margins=m)
        self.out += xml + (s if last else self.p('', extra='<w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>' + s))
    def common_x(self, hf, hb, size=10):
        D = B.dxa; t = self.t; a = t['accent']; return {'BodyText': dict(size=size, line=1.22, after=7), 'TableText': dict(size=9.6, line=1.1), 'TableHead': dict(size=9.6, font='b', line=1.1, keep=True), 'ResultText': dict(size=9.6, line=1.1), 'SideHead': dict(size=size, font='b', c=a, keep=True, line=1.15, after=1), 'Note': dict(size=8, before=3, after=7, c=t['muted'], line=1.15), 'Caption': dict(size=10, font='b', after=4, keep=True),
                'CoverType': dict(size=11), 'CoverLabel': dict(size=9), 'CoverNumber': dict(size=18, font=hb, line=1.05), 'OpenLabel': dict(size=11, font='b', c=a, after=3), 'OpenLead': dict(size=14, font=hf, line=1.2, after=8), 'Rule': dict(size=3, line=1)}


class Brick(Base):
    """Bank research guide: light title over a full-width photo band, then full-width evidence under a rule."""
    KEY = 'X'; demi = 'Franklin Gothic Demi'; MARG = (27, 18, 20, 18); G = 8; pad_y = 2.1; CHH = (104, 102, 50, 58); SH = 'F6E9DF'
    LOOK = dict(font='Franklin Gothic Book', head_font='Book Antiqua', size=10.3, ink='2A211D', muted='6F625B', rule='DDD2C8', accent='8C3219', bar='DDC3B2', chart='8C3219', tint='F8F2EB')
    PH = [('mm', .5, .5, 1), ('desk', .4, .6, 1), ('terracotta', .6, .3, 1.5), ('sand', .5, .55, 1)]
    def sheet(self):
        t = self.t; D = B.dxa; rt = f'<w:tabs><w:tab w:val="right" w:pos="{D(self.width)}"/></w:tabs>'; H = 'Book Antiqua'
        return {**self.common_x(H, H, 10.3), 'NavLine': dict(size=8.5, c=t['muted'], ppr=f'<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="6" w:color="{t["rule"]}"/></w:pBdr>' + rt), 'CoverTop': dict(size=11, ppr=rt), 'CoverTitle': dict(size=46, font=H, line=.95, after=4), 'CoverSubtitle': dict(size=16, font=H, line=1.15, c=t['accent']),
                'OpenTitle': dict(size=27, font=H, line=1.05, after=2), 'Heading1': dict(size=17, font=H, after=3, c=t['ink'], keep=True, line=1.05, post=self.outline())}


class Cobalt(Base):
    """A rail down the left of every page holds the menu, headings and notes; evidence stays on the right."""
    KEY = 'Y'; demi = 'Franklin Gothic Demi'; RAIL = 66; MARG = (20, 15, 20, 76); G = 7; pad_y = 2.1; CHH = (112, 112, 54, 58); SH = 'E1E8F8'; BL = '1B3A8F'
    LOOK = dict(font='Franklin Gothic Book', head_font='Franklin Gothic Book', size=10.3, ink='1A2233', muted='5A6478', rule='D3D9E6', accent='1B3A8F', bar='B4C2E4', chart='1B3A8F', tint='EAEEF8')
    head_fill = '1B3A8F'; head_ink = 'FFFFFF'; head_rule = 0
    PH = [('glass_navy', .32, .5, 1), ('glass_blue', .45, .5, 1), ('geometric', .35, .5, 1.1), ('glass_cyan', .4, .5, 1)]
    def table(self, rows, noted=False): return self._table(rows, self.width, noted)
    def sheet(self):
        t = self.t; D = B.dxa; fr = f'<w:framePr w:w="{D(46)}" w:hSpace="0" w:wrap="around" w:vAnchor="page" w:hAnchor="page" w:x="{D(15)}" w:y="{D(248)}"/>'; F = 'Franklin Gothic Book'
        return {**self.common_x(F, 'b', 10.8), 'Footer': dict(size=7.1, c=t['muted'], line=1.08, ppr=f'<w:tabs><w:tab w:val="right" w:pos="{D(119)}"/></w:tabs>', post=f'<w:ind w:right="-{D(9)}"/>'), 'Band': dict(size=9, ppr=f'<w:tabs><w:tab w:val="right" w:pos="{D(180)}"/></w:tabs>'), 'RailMenu': dict(size=8.8, after=4, ppr=fr), 'CoverTitle': dict(size=37, font='b', line=.95), 'CoverSubtitle': dict(size=14, line=1.18), 'OpenLead': dict(size=15, line=1.24, after=8), 'OpenTitle': dict(size=29, font='b', line=1, c=t['accent']), 'Heading1': dict(size=15, font='b', after=4, c=t['accent'], keep=True, line=1.02, post=self.outline()), 'Caption': dict(size=10, font='b', after=4, line=1.12)}


class Tide(Base):
    """Full-page sea photos with a white card; evidence in pale cards with its caption on the right."""
    KEY = 'Z'; demi = 'Aptos SemiBold'; MARG = (30, 15, 20, 15); G = 8; pad_y = 2.0; CHH = (112, 110, 45, 51); SH = 'D2E5E4'; HOT = 'D4573A'; BG = 'EAF3F2'
    LOOK = dict(font='Aptos', head_font='Century Gothic', size=10, ink='17323A', muted='587077', rule='C6D8D8', accent='0B5563', bar='9CC4C6', chart='0B5563', tint='EAF3F2')
    PH = [('sea_calm', .55, .5, 1), ('sea_split', .28, .5, 1), ('sea_top', .5, .9, 1.3), ('sea_calm', .2, .9, 1.5)]
    def sheet(self):
        t = self.t; D = B.dxa; H = 'Century Gothic'; tabs = '<w:tabs>' + ''.join(f'<w:tab w:val="left" w:pos="{D(z)}"/>' for z in (35, 74, 109, 155)) + '</w:tabs>'
        return {**self.common_x(H, H, 10), 'NavBand': dict(size=8, ppr=tabs, before=-0), 'CoverTitle': dict(size=35, font=H, line=1, after=5, c=t['accent']), 'CoverSubtitle': dict(size=14, font=H, line=1.25, after=14), 'CoverNumber': dict(size=17, font=H, line=1.05), 'OpenLead': dict(size=12.5, font=H, line=1.28, after=8), 'OpenTitle': dict(size=24, font=H, line=1.1, c=t['accent']), 'Heading1': dict(size=15, font=H, after=5, c=t['accent'], keep=True, line=1.08, post=self.outline()), 'PanelHead': dict(size=10, font='b', line=1.15, after=3)}


SET = {'12': (Brick, '12_Brick'), '13': (Cobalt, '13_Cobalt'), '14': (Tide, '14_Tide')}
