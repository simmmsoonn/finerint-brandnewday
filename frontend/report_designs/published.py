"""Shared parts: charts with an axis, paragraph styles and page set-up."""
import io, re
from pathlib import Path
import poster as P, new_format as F, engine as E
from build_research import B, charts
from new_format import para
from matplotlib import font_manager as fm
import matplotlib.pyplot as plt
from PIL import Image
WH = P.WH; DF = charts.D
col = lambda c: f'<w:color w:val="{c}"/>'
FILES = {'A': ('Franklin Gothic Book.ttf', 'Franklin Gothic Demi.ttf'), 'B': ('Aptos.ttf', 'Aptos-SemiBold.ttf'), 'C': ('GARA.ttf', 'GARABD.ttf'), 'D': ('Gill Sans MT.ttf', 'Gill Sans MT Bold.ttf')}
for k, fs in FILES.items():
    fm.fontManager.ttflist = [z for z in fm.fontManager.ttflist if z.name != fm.FontProperties(fname=str(DF / fs[0])).get_name()]; fm.fontManager.addfont(str(DF / fs[0]))


# ---- charts with an axis and light grid lines
def canvas(k, w, h, fs, bg):
    reg, bold = (fm.FontProperties(fname=str(DF / f)) for f in FILES[k]); plt.rcParams.update({'font.family': reg.get_name(), 'font.size': fs, 'axes.unicode_minus': True, 'hatch.linewidth': .6})
    fig, ax = plt.subplots(figsize=(w / 25.4, h / 25.4), dpi=400); fig.patch.set_facecolor(bg); ax.set_facecolor(bg); [ax.spines[z].set_visible(False) for z in ax.spines]; ax.tick_params(length=0, colors='#333333'); ax.set_axisbelow(True); return fig, ax, bold
def done(fig, bg):
    fig.tight_layout(pad=.15); b = io.BytesIO(); fig.savefig(b, dpi=400, facecolor=bg); plt.close(fig); return b.getvalue()
def bars(k, groups, series, cols, names, w, h, top, step, fs=8, bg='white', fmt='{:g}'):
    fig, ax, _ = canvas(k, w, h, fs, bg); n = len(series); bw = .62 / n if n > 1 else .36
    for j, (s, c) in enumerate(zip(series, cols)):
        xs = [i + (j - (n - 1) / 2) * bw for i in range(len(groups))]; ax.bar(xs, s, bw * .96, color='#' + c, zorder=2, label=names[j] if names else None)
        for x, v in zip(xs, s): ax.text(x, v + top * .012, fmt.format(v), ha='center', va='bottom', color='#222222', bbox=dict(boxstyle='square,pad=.06', fc=bg, ec='none'), zorder=3)
    ax.set_xticks(range(len(groups)), groups); ax.set_yticks(range(0, top + 1, step)); ax.set_ylim(0, top * 1.06); ax.grid(axis='y', color='#D6D8DA', lw=.5); ax.axhline(0, color='#555555', lw=.7)
    if names: ax.legend(frameon=False, loc='upper right', ncol=1, handlelength=1, handleheight=.9, fontsize=fs)
    alt = '; '.join(f'{g}: ' + ', '.join(f'{(names or [""])[j]} {s[i]:g}'.strip() for j, s in enumerate(series)) for i, g in enumerate(groups)).replace('\n', ' '); return done(fig, bg), alt


class Pub(P.Poster):
    K = ''; LOOK = {}; MARG = (22, 18, 20, 18); IND = 40; demi = None; page = (210, 297); field = E.Template.field; row_rule = None; rng_h = 46; fig_h = 48; tcol = 0
    def __init__(self, c):
        super().__init__(c); base = dict(page='FFFFFF', good='1B7A43', warn='9A5400', bad='A3262A', mark_shade=None, on_accent='FFFFFF', head_bold=False)
        self.t = {**self.t, **base, **self.LOOK}; self.t['mark_ink'] = self.t['head'] = self.t['accent']; self.pw, self.ph = self.page; self.top, self.right, self.bottom, self.left = self.MARG; self.width = self.pw - self.left - self.right
    def pic(self, data, ext, w, h, *a, **k): return super().pic(data, ext, w - self.tcol if self.tcol and w == self.width else w, h, *a, **k)
    def level(self, w): return self.run(w, '<w:b/>' + col(self.t[('good', 'warn', 'bad')[E.RANK[w]]]))
    def table(self, rows, noted=False):
        keep = self.width; self.width -= self.tcol; x = super().table(rows, noted); self.width = keep
        return x.replace('<w:tblInd w:w="0"', f'<w:tblInd w:w="{B.dxa(self.tcol)}"', 1) if self.tcol else x
    def picture(self, png_alt, w, h, cap=''): png, alt = png_alt; return self.p(self.pic(png, 'png', w, h, f'{cap} {alt}'), 'Picture')
    def kv(self, rows, w, split=.56, rule=None):
        t = self.t; a = w * split; ln = self.line('bottom', rule or t['rule'], 4)
        return self.tbl([a, w - a], [(self.cell(a, self.p(self.run(k), 'KvLabel'), borders=ln, pad=(.85, 0, .85, 1)) + self.cell(w - a, self.p(self.run(v), 'KvValue'), borders=ln, pad=(.85, 0, .85, 0)), {}) for k, v in rows])
    tab = E.Template.tab
    first_margins = None; first_white = False; break_body = True
    def save(self, out):
        if self.demi:  # families whose bold is a separate font
            for p in self.parts: p.xml = self.bold(p.xml)
        super().save(out)
    def bold(self, x):
        f = f'<w:rFonts w:ascii="{self.demi}" w:hAnsi="{self.demi}" w:cs="{self.demi}"/>'; return re.sub(r'<w:rPr>((?:(?!</w:rPr>).)*?)<w:b/>', rf'<w:rPr>{f}\1', x)
    def styles(self):
        t = self.t; x = super().styles(); D = B.dxa; body = t['font']; tabs = f'<w:tabs><w:tab w:val="right" w:pos="{D(self.width)}"/></w:tabs>'; S = t['size']; ind = f'<w:ind w:left="{D(self.IND)}"/>'; names = {'Heading1': 'heading 1', 'Caption': 'caption', 'Header': 'header', 'Footer': 'footer'}
        def st(id, size, before=0, after=0, line=1.1, font=None, c=None, ppr='', post='', keep=False, it=False):
            f = font or body; b = ''
            if f == 'b': f, b = (self.demi, '') if self.demi else (body, '<w:b/>')
            return (f'<w:style w:type="paragraph" w:styleId="{id}"><w:name w:val="{names.get(id) or re.sub("(?<=[a-z])(?=[A-Z])", " ", id)}"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>{"<w:keepNext/><w:keepLines/>" if keep else ""}{ppr}<w:spacing w:before="{round(before * 20)}" w:after="{round(after * 20)}" w:line="{round(line * 240)}" w:lineRule="auto"/>{post}</w:pPr>'
                    f'<w:rPr><w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}"/>{b}{"<w:i/>" if it else ""}' + (col(c) if c else '') + f'<w:sz w:val="{round(size * 2)}"/><w:szCs w:val="{round(size * 2)}"/></w:rPr></w:style>')
        m = t['muted']; a = t['accent']; out = '<w:outlineLvl w:val="0"/>'
        spec = {'KvLabel': dict(size=S - 1.3), 'KvValue': dict(size=S - 1.3, post='<w:jc w:val="right"/>'), 'BodyInset': dict(size=S, after=7, line=1.2, post=ind), 'NoteInset': dict(size=S - 2, before=3, after=8, c=m), 'Note': dict(size=S - 2, before=3, after=5, c=m), 'BodyText': dict(size=S, after=7, line=1.2), 'Small': dict(size=S - 1.3, line=1.12),
                'SideHead': dict(size=S + .3, font='b', keep=True, line=1.15), 'Caption': dict(size=S - .3, before=8, after=3, font='b', keep=True), 'TableHead': dict(size=S - 1.2, font='b', keep=True, line=1.05), 'TableText': dict(size=S - 1.2, line=1.08), 'ResultText': dict(size=S - 1.2, line=1.08), 'SmallText': dict(size=S - 1.7, line=1.05), 'SmallHead': dict(size=S - 1.7, font='b', keep=True, line=1.05), 'Disclose': dict(size=S - 2, line=1.1, c=m), 'MetricLabel': dict(size=S - 1, after=1, font='b'),
                'Header': dict(size=S - 1.5, ppr=tabs, c=m), 'Footer': dict(size=S - 2.5, ppr=tabs, c=m, line=1.08), 'Picture': dict(size=S, line=1), 'Heading1': dict(size=16, before=16, after=5, c=a, keep=True, post=out), **self.sheet()}
        for k in spec: x = re.sub(rf'<w:style w:type="paragraph" w:styleId="{k}">.*?</w:style>', '', x)
        x = x.replace('</w:styles>', ''.join(st(k, **v) for k, v in spec.items()) + '</w:styles>'); return self.bold(x) if self.demi else x
    def outline(self): return '<w:outlineLvl w:val="0"/>'


class Broker(Pub):
    K = 'A'; demi = 'Franklin Gothic Demi'; IND = 56; pad_y = .95; MARG = (23, 15, 19, 15)
    LOOK = dict(font='Franklin Gothic Book', head_font='Franklin Gothic Book', size=10, ink='1D1D1D', muted='5A5F66', rule='CDD2D8', accent='1B365D', bar='AAB6C6', chart='1B365D', tint='EEF1F5')
    break_body = True


class Outlook(Pub):
    K = 'B'; demi = 'Aptos SemiBold'; IND = 52; MARG = (26, 16, 19, 16); first_margins = (14, 16, 19, 16); first_white = True; PHOTO = ('hk_fog', .42)
    LOOK = dict(font='Aptos Light', head_font='Aptos Light', size=10, ink='1C1C1A', muted='5F5F58', rule='C9C9C1', accent='5B5314', bar='C3BF9F', chart='5B5314', tint='F1F1EE')


class Committee(Pub):
    K = 'C'; IND = 12; MARG = (23, 27, 21, 27); first_margins = (22, 27, 21, 27); tcol = 12; rng_h = 44; fig_h = 37; row_rule = ''; head_rule = 6; end_rule = 8; pad_y = .95
    LOOK = dict(font='Garamond', head_font='Garamond', head_bold=True, size=11.5, ink='111111', muted='555555', rule='A5A5A5', accent='111111', bar='C4C4C4', chart='8A8A8A', tint='F2F2F2', good='111111', warn='111111', bad='111111')
    break_body = False


class Chartbook(Pub):
    K = 'D'; page = (297, 210); MARG = (22, 15, 17, 26); IND = 86; first_margins = (20, 15, 18, 26); rng_h = 50; fig_h = 43; pad_y = .85
    LOOK = dict(font='Gill Sans MT', head_font='Gill Sans MT', head_bold=True, size=10.5, ink='222222', muted='5A5F62', rule='C9CDCF', accent='1F4E5F', bar='B3C3C9', chart='1F4E5F', tint='EEF2F3')


