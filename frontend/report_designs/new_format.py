"""Shared parts: turns the text in a content file into paragraphs and table cells."""
import re
import build_research as Q
from build_research import Research

Q.LEVEL.update({'True': '1B7A43', 'False': 'B3261E'})


def para(s):
    """'**bold** plain' -> the paragraph form build_research uses."""
    s = s.replace('[1, p.', '[1,\u00a0p.')
    runs = [(t, k % 2 == 1) for k, t in enumerate(re.split(r'\*\*', s)) if t]
    return {'runs': runs, 'text': s.replace('**', ''), 'style': '', 'bold': False}


def rows(t): return [[[para(c)] for c in r] for r in t]


class New(Research):
    def __init__(self, c):
        self.c = c; no = c['no']
        super().__init__({'title': c['title'], 'headline': c['headline'], 'header': [f"{c['decision']} | {c['title']} | {c['type']}", c['date'], c['status']], 'footer': 'Draft recommendation. Not advice. A person decides.'}, no)
        self.rating = c['decision']; self.figs = 0; self.tables = 0


    def small(self, x): return x.replace('w:val="TableText"', 'w:val="SmallText"').replace('w:val="TableHead"', 'w:val="SmallHead"')


    def numbers(self, v, noted):
        """A column of figures stays right-aligned when some of its cells say 'Not found'."""
        fig = re.compile(r'^\**\(?[\d.,]+[x%]?\)?\**$'); word = {'Not found': '–', 'Not comparable': '—', '**Not used**': '**– **'}
        cols = {j for j in range(1, len(v[0])) if any(r[j] in word for r in v[1:]) and sum(bool(fig.match(r[j])) for r in v[1:]) >= 2}
        x = self.table(rows([[word.get(c, c) if j in cols else c for j, c in enumerate(r)] for r in v]), noted)
        return x.replace('>–</w:t>', '>Not found</w:t>').replace('>—</w:t>', '>Not comparable</w:t>').replace('>– </w:t>', '>Not used</w:t>')

    def links(self, x):
        """'@site|address' in a table cell -> a link that shows the site name."""
        def one(m):
            site, url = m[1].split('|'); return f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> HYPERLINK "{url}" </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r>' + self.run(site, f'<w:color w:val="{self.t["ink"] if self.t["accent"] == "FFD21F" else self.t["accent"]}"/><w:u w:val="single"/>') + '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        return re.sub(r'<w:r>(?:(?!</w:r>).)*?<w:t[^>]*>@([^<]+)</w:t></w:r>', one, x)


    def styles(self):
        x = super().styles(); t = self.t; mk = lambda id, src, size: re.sub(r'<w:sz w:val="\d+"/><w:szCs w:val="\d+"/>', f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>', re.search(rf'<w:style w:type="paragraph" w:styleId="{src}">.*?</w:style>', x)[0].replace(f'w:styleId="{src}"', f'w:styleId="{id}"').replace('<w:name w:val="Table ' + src[5:] + '"/>', f'<w:name w:val="{id}"/>'))
        extra = mk('SmallText', 'TableText', 17) + mk('SmallHead', 'TableHead', 17) + mk('Disclose', 'TableText', 17).replace('Table Text', 'Disclose')
        return x.replace('</w:styles>', extra + '</w:styles>')


