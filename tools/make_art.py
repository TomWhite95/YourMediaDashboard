#!/usr/bin/env python3
"""Draws every icon and the neutral hero artwork. Needs: pip install cairosvg pillow

One favicon per letter A-Z and digit 0-9 in the suite's "stack of cards" style,
plus a star for names that start with anything else. Output is committed, so you
only need to run this if you change the design.
"""
import io, math, random
from pathlib import Path
import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / 'dashboard' / 'static' / 'icons'
GREEN, SAGE, PINK, CREAM, SAND = '#355645', '#C2D6CA', '#FECDC3', '#FDF7ED', '#F7DEB6'
O = 'M32.5 25a8 9.5 0 1 0 0 19a8 9.5 0 1 0 0-19z'

GLYPHS = {
 'A': 'M25 44 32.5 25 40 44M28 38h9',
 'B': 'M27 25v19h7a5.3 5 0 0 0 0-10h-7M27 25h6a4.6 4.5 0 0 1 0 9',
 'C': 'M39.6 29a8.2 9.5 0 1 0 0 11',
 'D': 'M26.5 25v19h4.5c5.5 0 9-4 9-9.5S36.5 25 31 25z',
 'E': 'M39 25H27v19h12M27 34.5h10', 'F': 'M39 25H27v19M27 34.5h10',
 'G': 'M39.6 29a8.2 9.5 0 1 0 .9 7h-7', 'H': 'M26 25v19M39 25v19M26 34.5h13',
 'I': 'M27.5 25h10M32.5 25v19M27.5 44h10', 'J': 'M38 25v12.5a5.8 6.3 0 0 1-11.6 1',
 'K': 'M27 25v19M39.5 25 27 37M31.5 33 40 44', 'L': 'M27 25v19h12',
 'M': 'M25 44V25l7.5 11L40 25v19', 'N': 'M26 44V25l13 19V25', 'O': O,
 'P': 'M27 44V25h6.5a5.5 5.5 0 0 1 0 11H27', 'Q': O + 'M35 38.5l5.5 6.5',
 'R': 'M27 44V25h6.5a5.3 5.3 0 0 1 0 10.6H27M33 36l6.5 8',
 'S': 'M39 28.5c-1-2.3-3.4-3.5-6.4-3.5-3.8 0-6.3 1.9-6.3 4.7 0 6.3 13.2 3 13.2 9.6 0 3-2.8 4.7-6.8 4.7-3.5 0-6.2-1.3-7.2-4',
 'T': 'M32.5 25v19m-8-19h16', 'U': 'M26 25v11.5a6.5 7.5 0 0 0 13 0V25', 'V': 'M25 25l7.5 19L40 25',
 'W': 'M23.8 25l4 19 4.7-13 4.7 13 4-19', 'X': 'M26 25l13 19M39 25 26 44',
 'Y': 'M25.5 25l7 10 7-10M32.5 35v9', 'Z': 'M26 25h13L26 44h13',
 '0': O, '1': 'M28 29l5-4v19M28 44h10', '2': 'M26 30a6.4 5.5 0 0 1 12.8 0c0 4-4 6-12.8 14h13.4',
 '3': 'M26.5 25h12l-6.5 7.5c4.5 0 7.3 2.4 7.3 5.8a6.5 5.8 0 0 1-13 .8', '4': 'M36 44V25L25 39h15.5',
 '5': 'M38.5 25H28l-1 9c6-2.6 12.2-.3 12.2 4.6a6.6 5.8 0 0 1-13 .9', '6': 'M37 25.5c-8 2-10.7 8-10.7 12.5a6.4 6 0 1 0 1-3',
 '7': 'M26 25h13.5L31 44', '8': 'M32.5 34a5 4.5 0 1 0 0-9 5 4.5 0 1 0 0 9zM32.5 34a6 5 0 1 0 0 10 6 5 0 1 0 0-10z',
 '9': 'M28 43.5c8-2 10.7-8 10.7-12.5a6.4 6 0 1 0-1 3',
 'star': 'M32.5 25.5l2.7 5.9 6.3.7-4.7 4.3 1.3 6.3-5.6-3.2-5.6 3.2 1.3-6.3-4.7-4.3 6.3-.7z',
}

def icon_svg(key):
    title = 'Your Media Dashboard' if key == 'star' else f'Your Media Dashboard: {key}'
    width = 3.2 if key == 'star' else 3.8 if key in 'BMW568QRG' else 4.3
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
<title>{title}</title>
<rect x="2" y="2" width="60" height="60" rx="15" fill="{GREEN}"/>
<rect x="11" y="17" width="25" height="35" rx="4" fill="{SAGE}" transform="rotate(-12 23.5 34.5)"/>
<rect x="23" y="13" width="27" height="37" rx="4" fill="{PINK}" transform="rotate(10 36.5 31.5)"/>
<rect x="20" y="17.5" width="25" height="34" rx="4" fill="{CREAM}" stroke="{GREEN}" stroke-width="1.4"/>
<path d="{GLYPHS[key]}" fill="none" stroke="{GREEN}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="51" cy="13" r="5" fill="{SAND}"/>
</svg>
'''

def png(svg, size):
    return Image.open(io.BytesIO(cairosvg.svg2png(svg.encode(), output_width=size, output_height=size))).convert('RGBA')

def icons():
    ICONS.mkdir(parents=True, exist_ok=True)
    for key in GLYPHS:
        svg = icon_svg(key)
        (ICONS / f'{key}.svg').write_text(svg, encoding='utf-8')
        sizes = [16, 24, 32, 48, 64, 256]
        frames = [png(svg, s) for s in sizes]
        frames[-1].save(ICONS / f'{key}.ico', sizes=[(s, s) for s in sizes], append_images=frames[:-1])
        png(svg, 180).save(ICONS / f'{key}.png')

def motif(kind, w, h, ink, rng):
    """Invented, generic cover pictures. Nothing here depicts a real title."""
    cx = w / 2
    if kind == 'peaks':
        return f'<path d="M0 {h*.8} {w*.3} {h*.38} {w*.52} {h*.66} {w*.72} {h*.45} {w} {h*.8}V{h}H0z" fill="{ink}"/><circle cx="{w*.72}" cy="{h*.24}" r="{w*.11}" fill="{ink}" opacity=".7"/>'
    if kind == 'moon':
        return f'<circle cx="{cx}" cy="{h*.42}" r="{w*.3}" fill="{ink}"/><circle cx="{cx+w*.13}" cy="{h*.36}" r="{w*.25}" fill="#000" opacity=".35"/>'
    if kind == 'planet':
        return f'<circle cx="{cx}" cy="{h*.42}" r="{w*.22}" fill="{ink}"/><ellipse cx="{cx}" cy="{h*.42}" rx="{w*.42}" ry="{w*.1}" fill="none" stroke="{ink}" stroke-width="5" transform="rotate(-18 {cx} {h*.42})"/>'
    if kind == 'tower':
        return f'<path d="M{w*.34} {h*.85}V{h*.4}h{w*.06}v-{h*.07}h{w*.07}v{h*.07}h{w*.06}v-{h*.07}h{w*.07}v{h*.07}h{w*.06}V{h*.85}z" fill="{ink}"/><path d="M0 {h*.85}h{w}V{h}H0z" fill="{ink}" opacity=".6"/>'
    if kind == 'road':
        return f'<path d="M{w*.44} {h*.4}h{w*.12}L{w*.95} {h}H{w*.05}z" fill="{ink}"/><path d="M{cx} {h*.45}V{h}" stroke="#000" opacity=".45" stroke-width="5" stroke-dasharray="16 14"/><circle cx="{cx}" cy="{h*.32}" r="{w*.14}" fill="{ink}" opacity=".65"/>'
    if kind == 'waves':
        return ''.join(f'<path d="M0 {h*(.5+i*.13)}q{w*.25} -{h*.09} {w*.5} 0t{w*.5} 0" fill="none" stroke="{ink}" stroke-width="9" opacity="{1-i*.24}"/>' for i in range(4))
    if kind == 'gem':
        return f'<path d="M{cx} {h*.2} {w*.78} {h*.42} {cx} {h*.72} {w*.22} {h*.42}z" fill="{ink}"/><path d="M{w*.22} {h*.42}h{w*.56}M{cx} {h*.2}l-{w*.1} {h*.22} {w*.1} {h*.3} {w*.1}-{h*.3}z" stroke="#000" opacity=".35" stroke-width="3" fill="none"/>'
    if kind == 'trees':
        return ''.join(f'<path d="M{w*x} {h*y}l{w*.14} {h*.34}h-{w*.28}z" fill="{ink}" opacity="{o}"/>' for x, y, o in [(.3, .4, .8), (.55, .3, 1), (.76, .46, .7)]) + f'<path d="M0 {h*.74}h{w}V{h}H0z" fill="{ink}" opacity=".5"/>'
    if kind == 'book':
        return f'<path d="M{cx} {h*.34}q-{w*.2}-{h*.07}-{w*.34} 0v{h*.32}q{w*.14}-{h*.07} {w*.34} 0q{w*.2}-{h*.07} {w*.34} 0v-{h*.32}q-{w*.14}-{h*.07}-{w*.34} 0z" fill="{ink}"/><path d="M{cx} {h*.34}v{h*.32}" stroke="#000" opacity=".4" stroke-width="4"/>'
    return f'<rect x="{w*.18}" y="{h*.34}" width="{w*.64}" height="{h*.28}" rx="8" fill="{ink}"/><path d="M{w*.44} {h*.41}v{h*.14}l{w*.15}-{h*.07}z" fill="#000" opacity=".5"/>'

def hero(target):
    rng = random.Random(11)
    W, H, w, h, gap = 2000, 770, 196, 286, 20
    kinds = ['peaks', 'moon', 'planet', 'tower', 'road', 'waves', 'gem', 'trees', 'book', 'film']
    pairs = [('#355645', '#C2D6CA'), ('#7d3f38', '#FECDC3'), ('#6e5528', '#F7DEB6'), ('#2f4a63', '#bed3f4'),
             ('#56395c', '#e8cfe3'), ('#1f2a2e', '#d78173'), ('#46624f', '#FDF7ED'), ('#823a2f', '#F7DEB6')]
    tiles, last = [], []
    for row in range(-1, 5):
        for col in range(-2, 13):
            kind = rng.choice([k for k in kinds if k not in last[-3:]]); last.append(kind)
            bg, ink = rng.choice(pairs)
            x, y = col * (w + gap) + (row % 2) * 70, row * (h + gap)
            bars = f'<rect x="{w*.16}" y="{h*.88}" width="{w*rng.uniform(.34,.66)}" height="9" rx="4" fill="{ink}" opacity=".85"/>'
            tiles.append(f'<g transform="translate({x} {y})"><svg width="{w}" height="{h}"><rect width="{w}" height="{h}" rx="13" fill="{bg}"/>{motif(kind, w, h, ink, rng)}{bars}</svg></g>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs><linearGradient id="s" x1="0" x2="1"><stop offset="0" stop-color="#101d1a" stop-opacity=".78"/><stop offset=".55" stop-color="#101d1a" stop-opacity=".5"/><stop offset="1" stop-color="#101d1a" stop-opacity=".3"/></linearGradient></defs>
<rect width="{W}" height="{H}" fill="#14231f"/><g transform="rotate(-11 1000 385) translate(-60 -170)">{''.join(tiles)}</g><rect width="{W}" height="{H}" fill="url(#s)"/></svg>'''
    im = Image.open(io.BytesIO(cairosvg.svg2png(svg.encode(), output_width=W))).convert('RGB')
    for t in target:
        t.parent.mkdir(parents=True, exist_ok=True); im.save(t, quality=80, method=5)

if __name__ == '__main__':
    icons()
    hero([ROOT / 'dashboard/static/assets/games-hero.webp', ROOT / 'wishlist/public/media-games-hero.webp'])
    print('Icons and hero artwork written.')
