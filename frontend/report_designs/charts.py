"""The fonts the charts are drawn with. They come with Microsoft Word, so they are not in this folder."""
import os
from pathlib import Path
import matplotlib; matplotlib.use('Agg')
from matplotlib import font_manager as fm
D = Path(os.environ.get('REPORT_FONTS', '/Applications/Microsoft Word.app/Contents/Resources/DFonts'))  # Aptos, Calibri, Century Gothic, Franklin Gothic, Garamond, Gill Sans MT
SYSTEM = Path(os.environ.get('REPORT_SYSTEM_FONTS', '/System/Library/Fonts/Supplemental'))  # Arial, Georgia
for f in D.glob('*.tt[fc]'):
    if f.name.lower().startswith(('aptos', 'calibri')):
        try: fm.fontManager.addfont(str(f))
        except Exception: pass
