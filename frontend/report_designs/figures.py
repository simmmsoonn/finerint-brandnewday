"""Draws whatever figure the content file describes, in the colours and font of the design. No data is kept here."""
import math
import published as Q


RED, GREEN = '#A3262A', '#1B7A43'
num = lambda v: f'{v:g}'.replace('-', '−')


def nice(x):
    k = 10 ** math.floor(math.log10(x)); return next(m * k for m in (1, 2, 2.5, 5, 10) if m * k >= x - 1e-9)


def draw(font, s, light, dark, w, h, fs=9, bg='white'):
    """s is the figure from the content file, w and h are in mm. Returns the picture and its words for a screen reader."""
    L, D = '#' + light, '#' + dark; tone = {'main': D, 'light': L, 'bad': RED}; k = s['kind']
    if k == 'range': return value_range(font, s, dark, w, h, fs, bg)
    fig, ax, bold = Q.canvas(font, w, h, fs, bg); halo = dict(boxstyle='square,pad=.06', fc=bg, ec='none'); alt = ''
    if k == 'bars' and len(s['series']) > 1:
        Q.plt.close(fig); top = max(max(v) for v in s['series']); step = nice(top / 3); n = math.ceil(top / step - .02); f = lambda v: int(v) if v == int(v) else v
        cols = [light, dark] if len(s['series']) == 2 else [light, dark, '7A7F87', 'A9AEB5']
        return Q.bars(font, s['groups'], s['series'], cols, s['names'], w, h, int(step * n) if step >= 1 else step * n, int(step) if step >= 1 else step, fs, bg)
    if k == 'bars':
        y = s['series'][0]; n = len(y); lab = s.get('labels') or [num(v) for v in y]; t = s.get('tones') or ['main'] * n; ln = s.get('line'); top = max(y + ([ln['at']] if ln else [])); lo = min(0, min(y)); span = top - lo
        ax.bar(range(n), y, .62, color=[tone[z] for z in t], zorder=2); ax.axhline(0, color='#555555', lw=.7, zorder=3); ax.set_yticks([]); ax.set_xlim(-.55, n - .45); ax.set_ylim(lo - (span * .2 if lo < 0 else 0), top + span * .14)
        for i, (v, z) in enumerate(zip(y, lab)): ax.text(i, v + (span * .02 if v >= 0 else -span * .02), z, ha='center', va='bottom' if v >= 0 else 'top', color='#222222', bbox=halo, zorder=5)
        if ln: c = GREEN if ln.get('good') else RED; ax.axhline(ln['at'], color=c, lw=1, ls=(0, (4, 2.5)), zorder=4); ax.set_title('- - -  ' + ln['label'], loc='right', fontsize=fs, color=c, pad=4)
        ax.set_xticks(range(n), s['groups']); alt = '; '.join(f'{g} {z}' for g, z in zip(s['groups'], lab)) + (f". Line: {ln['label']}" if ln else '')
    elif k == 'rows':
        y = s['values']; n = len(y); t = s.get('tones') or ['main'] * n; ax.barh(range(n), y, .58, color=[tone[z] for z in t]); ax.invert_yaxis(); ax.set_yticks(range(n), s['groups']); ax.set_xticks([]); ax.set_xlim(0, max(y) * 1.14)
        for i, z in enumerate(s['labels']): ax.text(y[i] + max(y) * .01, i, z, va='center')
        alt = '; '.join(f'{g} {z}' for g, z in zip(s['groups'], s['labels']))
    elif k == 'parts':
        big = max(sum(p[0] for p in r['parts']) for r in s['rows']); n = len(s['rows'])
        for i, r in enumerate(s['rows']):
            x = 0
            for v, z, t in r['parts']:
                ax.barh(i, v, .5, left=x, color=tone[t])
                if v < big * .25: ax.text(x, i - .29, z, ha='left', va='bottom')
                else: ax.text(x + v / 2, i, z, ha='center', va='center', color=ink_on(tone[t]))
                x += v
        ax.set_ylim(n - .6, -.6); ax.set_yticks(range(n), [r['name'] for r in s['rows']]); ax.set_xticks([]); ax.set_xlim(0, big); alt = '. '.join(f"{r['name']}: " + ', '.join(p[1] for p in r['parts']) for r in s['rows'])
    elif k == 'line':
        xs, ys = zip(*s['points']); ax.plot(xs, ys, color=D, lw=1.1, solid_joinstyle='round', zorder=3); a, b = min(xs), max(xs); ax.set_xlim(a, b + (b - a) * .015); top = max(ys); ax.set_ylim(0, top * 1.1); st = nice(top / 4); ax.set_yticks([st * i for i in range(int(top / st) + 1)], [f'{st * i:g}' + s.get('unit', '') for i in range(int(top / st) + 1)]); ax.grid(axis='y', color='#D6D8DA', lw=.5); ax.set_xticks(s['ticks'])
        for v, z, t in s['levels']: c = RED if t == 'bad' else '#9A5400'; ax.axhline(v, color=c, lw=.9, ls=(0, (4, 2.5)), zorder=2); ax.text(s['ticks'][1], v + top * .015, z, color=c, va='bottom', zorder=4)
        ax.plot(xs[-1], ys[-1], 'o', color=RED, ms=5, zorder=5)
    return Q.done(fig, bg), (s.get('alt') or alt).replace('\n', ' ')


def ink_on(c): r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5)); return '#222222' if .299 * r + .587 * g + .114 * b > 150 else 'white'


def value_range(font, s, c, w, h, fs, bg):
    """One bar for each method from low to high, a mark for the middle, one line for today's price."""
    fig, ax, _ = Q.canvas(font, w, h, fs, bg); B = s['bars']; n = len(B); lo = min([b[1] for b in B] + [s['price']]); hi = max([b[3] for b in B] + [s['price']]); st = nice((hi - lo) / 5); a = math.floor(lo / st) * st; z = math.ceil(hi / st) * st; u = (z - a) / 250; x0 = a - 95 * u
    f = lambda v: f'{v:,}'
    for i, (name, l, m, r, full) in enumerate(B):
        ax.barh(i, r - l, .26, left=l, color='#' + c if full else bg, edgecolor='#' + c, lw=.9, hatch=None if full else '/////', zorder=2); ax.plot([m] * 2, [i - .22, i + .22], color='#111111', lw=2.2, zorder=4, solid_capstyle='butt')
        for v, ha, d in ((l, 'right', -3 * u), (r, 'left', 3 * u)): ax.text(v + d, i, f(v), ha=ha, va='center', bbox=dict(boxstyle='square,pad=.08', fc=bg, ec='none'), zorder=3)
        ax.text(m, i - .24, f(m), ha='center', va='bottom', zorder=5, bbox=dict(boxstyle='square,pad=.05', fc=bg, ec='none')); ax.text(x0, i, name, va='center', linespacing=1.3)
    ticks = [a + st * i for i in range(round((z - a) / st) + 1)]; ax.set_xlim(x0, z + 5 * u); ax.set_ylim(n - .5, -.85); ax.set_yticks([]); ax.set_xticks(ticks)
    for v in ticks: ax.plot([v, v], [n - .5, -.6], color='#D6D8DA', lw=.5, zorder=0)
    ax.plot([s['price']] * 2, [n - .5, -.58], color=RED, lw=1, ls=(0, (4, 2.5)), zorder=5); ax.text(s['price'], -.64, s['price_label'], ha='center', va='bottom', color=RED); return Q.done(fig, bg), s['alt']
