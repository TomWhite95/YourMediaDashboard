"""The colour scheme. Someone picks a main colour and a background, and the whole look follows.

Every colour in the stylesheets keeps its own lightness and takes the hue and strength of the picked one, so text
stays as readable as it was in the creator's scheme. Warm accents (peach, gold, red for warnings) stay as they are.
"""
import functools, math, re

CREATOR = {'main': '#436050', 'back': '#fdf7ed'}
TOKEN = re.compile(r'#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(\s*,[^)]*)?\)')


def clean(value):
    """{'main', 'back'}, or None for the creator's own colours."""
    if not isinstance(value, dict): return None
    out = {k: str(value.get(k) or CREATOR[k]).lower() for k in CREATOR}
    return out if all(re.fullmatch('#[0-9a-f]{6}', v) for v in out.values()) and out != CREATOR else None


def to_lch(rgb):
    r, g, b = [(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (x / 255 for x in rgb)]
    l, m, s = [max(v, 0) ** (1 / 3) for v in (.4122214708 * r + .5363325363 * g + .0514459929 * b, .2119034982 * r + .6806995451 * g + .1073969566 * b, .0883024619 * r + .2817188376 * g + .6299787005 * b)]
    L, a, b = .2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def to_rgb(L, C, H):
    while True:  # less strong until a screen can show it
        a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
        l, m, s = [v ** 3 for v in (L + .3963377774 * a + .2158037573 * b, L - .1055613458 * a - .0638541728 * b, L - .0894841775 * a - 1.291485548 * b)]
        out = (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s)
        if C < .002 or all(-.0005 <= v <= 1.0005 for v in out): break
        C *= .94
    return [round(255 * min(1, max(0, 12.92 * v if v <= .0031308 else 1.055 * max(v, 0) ** (1 / 2.4) - .055))) for v in out]


def luminance(rgb):
    r, g, b = [(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (x / 255 for x in rgb)]
    return .2126 * r + .7152 * g + .0722 * b


def shift(rgb, picks):
    L, C, H = to_lch(rgb)
    if C < .004 or not 60 <= H <= 185: return rgb  # greys, peach, red and blue belong to nobody
    if H < 118:
        if L < .93 or C > .045: return rgb  # sand and gold
        part = 'back'
    else: part = 'main'
    _, base, _ = to_lch(bytes.fromhex(CREATOR[part][1:])); _, strength, hue = picks[part]
    if strength < .004: hue, strength = H, 0
    C = min(C * min(strength / base, 3.6), .17)
    # The same L looks brighter in some hues. Match what the eye measures as contrast instead.
    want, low, high = luminance(rgb), max(0, L - .14), min(1, L + .14)
    for _ in range(14):
        L = (low + high) / 2; out = to_rgb(L, C, hue)
        if luminance(out) < want: low = L
        else: high = L
    return out


@functools.lru_cache(24)
def recolour(text, main, back):
    picks = {'main': to_lch(bytes.fromhex(main[1:])), 'back': to_lch(bytes.fromhex(back[1:]))}
    if main == CREATOR['main']: picks['main'] = None
    if back == CREATOR['back']: picks['back'] = None
    done = {}
    def swap(rgb):
        if rgb not in done:
            L, C, H = to_lch(rgb); mine = picks['back' if H < 118 else 'main']
            done[rgb] = tuple(rgb if mine is None else shift(rgb, {'main': picks['main'], 'back': picks['back']}))
        return done[rgb]
    def one(m):
        found = m.group(0)
        if found[0] != '#':
            rgb = tuple(int(v) for v in m.groups()[:3]); new = swap(rgb) if max(rgb) < 256 else rgb
            return found if new == rgb else f'{found[:found.index("(")]}({new[0]},{new[1]},{new[2]}{m.group(4) or ""})'
        digits = found[1:]; digits = ''.join(c * 2 for c in digits) if len(digits) < 5 else digits
        rgb = tuple(bytes.fromhex(digits[:6])); new = swap(rgb)
        return found if new == rgb else '#' + bytes(new).hex() + digits[6:]
    return TOKEN.sub(one, text)


def paint(text, theme): return recolour(text, theme['main'], theme['back']) if theme else text
def tag(theme): return theme['main'][1:] + '-' + theme['back'][1:] if theme else 'creator'
