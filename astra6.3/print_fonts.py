"""Embed metric-compatible fonts for consistent fabrication and bench drawings."""
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pathlib import Path
for style in ['Regular','Bold']:
    files=list(Path('/usr/share/fonts').rglob('LiberationSans-'+style+'.ttf'))
    pdfmetrics.registerFont(TTFont('OrbitSans'+('' if style=='Regular' else '-Bold'),str(files[0])))
