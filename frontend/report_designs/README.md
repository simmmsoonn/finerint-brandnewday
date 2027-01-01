# Report designs

The code behind the 12 report designs in `../sample_report_output` (`Template_1` to `Template_12`). It turns one content file into a Word report in the design you name.

| No. | Name | No. | Name |
|---|---|---|---|
| 1 | nightline | 7 | dusk |
| 2 | broadsheet | 8 | brick |
| 3 | mosaic | 9 | cobalt |
| 4 | gallery | 10 | tide |
| 5 | panorama | 11 | pine |
| 6 | orbit | 12 | graphite |

## The design and the content are separate

The code holds only the look: colours, photos, fonts and page layout. All words, figures, sections and links come from the content file. In the app, that content comes from the writer agent. The files in `sample_content` are examples, one for each type of report.

## How to run it

It needs Python 3 with Pillow and matplotlib.

```bash
python strict.py dusk sample_content/2_Listed_Equity_Tencent.json out.docx
```

Save the Word file as PDF from Microsoft Word, because other programs can place the pages differently.

## Fonts

The fonts are not included because they belong to Microsoft and Apple. By default the code uses the ones that come with Microsoft Word on a Mac. On another computer, set `REPORT_FONTS` to the folder with the Office fonts and `REPORT_SYSTEM_FONTS` to the folder with Arial.

## In the app

The app's design menu offers all twelve, and our own House Style. It draws them with its own code: `backend/app/export/designs.py` and `covers.py` for the PDF, and `frontend/src/styles/designs.css` for the editor. The photos there are smaller copies of the ones here.

Photo sources are in `../sample_report_output/photo-sources.md`.
