"""How covers look: their shape, and what happens to a picture of another shape. The pictures themselves are never changed.

{} means as it has always been: 600 x 900, stretched to fit. 'all' is for every library, and a library's own name for just that one.
"""
import math, re

SHAPES = {'poster': (600, 900), 'tall': (660, 930), 'square': (1024, 1024), 'wide': (920, 430)}
FITS = ('stretch', 'crop', 'blur')
KEY = re.compile(r'all|games|books|movies|shows|own-[a-z0-9]{4,16}')
# What SteamGridDB keeps, by shape, largest first. A shape of someone's own gets whichever is closest.
GRIDS = {'poster': '600x900', 'tall': '660x930,342x482', 'square': '1024x1024,512x512', 'wide': '920x430,460x215'}


def clean(raw):
    out = {}
    for key, look in (raw.items() if isinstance(raw, dict) else ()):
        if not isinstance(look, dict) or not KEY.fullmatch(str(key)) or len(out) > 40: continue
        shape = look.get('shape') if look.get('shape') in (*SHAPES, 'custom') else 'poster'; one = {'shape': shape, 'fit': look.get('fit') if look.get('fit') in FITS else 'stretch'}
        if shape == 'custom':
            w, h = look.get('w'), look.get('h')
            if type(w) is not int or type(h) is not int or not (50 <= w <= 4000 and 50 <= h <= 4000 and 1 / 4 <= w / h <= 4): continue
            one |= {'w': w, 'h': h}
        out[str(key)] = one
    if out.get('all') == {'shape': 'poster', 'fit': 'stretch'}: del out['all']  # as it was: nothing to remember
    return out


def size(looks, kind):
    look = looks.get(kind) or looks.get('all') or {'shape': 'poster'}
    return (look['w'], look['h']) if look['shape'] == 'custom' else SHAPES[look['shape']]


def nearest(looks, kind):
    """The shape SteamGridDB has that is closest to what this library shows."""
    w, h = size(looks, kind); return min(SHAPES, key=lambda s: abs(math.log(w / h) - math.log(SHAPES[s][0] / SHAPES[s][1])))
