#!/usr/bin/env python3
"""Draws the sample covers in dashboard/samples. Needs: pip install cairosvg pillow, and Playwright with Chrome.

Game covers are cut from the scenes drawn for the sample guides. The others are plain patterns.
Nothing here is, or imitates, the official artwork of any title.
"""
import io, random, re, sys
from pathlib import Path
from urllib.parse import unquote_to_bytes
import base64, cairosvg
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_art import motif

SAMPLES = Path(__file__).resolve().parent.parent / 'dashboard' / 'samples'
GAMES = {'commandos-3': .74, 'shadow-of-mordor': .82, 'lego-star-wars': .775}   # where the subject sits, left to right
OTHERS = {'metropolis': ('tower', '#1f2a2e', '#d9b06a'), 'nosferatu': ('moon', '#2b2f45', '#e6dcc4'), 'planet-earth': ('planet', '#2f4a63', '#bed3f4'),
          'fawlty-towers': ('road', '#7d3f38', '#FECDC3'), 'dracula': ('peaks', '#56202a', '#F7DEB6'), 'the-time-machine': ('waves', '#355645', '#C2D6CA')}


def scene(name):
    page = (SAMPLES / f'{name}-tracker.html').read_text(encoding='utf-8')
    head, data = re.search(r'data:(image/svg\+xml[^,]*),([^"\')]+)', page).groups()
    svg = base64.b64decode(data) if 'base64' in head else unquote_to_bytes(data)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox']); page = browser.new_page(viewport={'width': 3000, 'height': 900})
        page.set_content(f'<body style="margin:0"><img style="display:block;width:3000px;height:900px;object-fit:cover" src="data:image/svg+xml;base64,{base64.b64encode(svg).decode()}">'); page.wait_for_timeout(500)
        shot = page.screenshot(); browser.close()
    return Image.open(io.BytesIO(shot)).convert('RGB')


def save(image, name, quality=82): image.save(SAMPLES / f'{name}.webp', 'WEBP', quality=quality, method=6)


if __name__ == '__main__':
    for name, at in GAMES.items():
        wide = scene(name); x = min(int(at * 3000) - 300, 2400); save(wide.crop((x, 0, x + 600, 900)), name)
        save(wide.crop((1400, 0, 3000, 900)), name + '-wide', 76)
    for name, (kind, back, ink) in OTHERS.items():
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 900"><rect width="600" height="900" fill="{back}"/>{motif(kind, 600, 900, ink, random.Random(3))}</svg>'
        save(Image.open(io.BytesIO(cairosvg.svg2png(svg.encode(), output_width=600))).convert('RGB'), name)
