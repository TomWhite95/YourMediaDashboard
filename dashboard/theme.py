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


# ---------------------------------------------------------------- dark mode
# The same stylesheet, read again with every colour's job in mind: what lies behind (a page, a card), what is written on it,
# and the lines between. Light surfaces turn dark, dark words turn light, and buttons and pictures keep the look they had.
# static/look.js does the same inside guides. tests/test_look.py holds the two together.

MODES = ('light', 'dark', 'auto')
PIECE = re.compile(r'/\*.*?\*/|url\(\s*"[^"]*"\s*\)|url\(\s*\'[^\']*\'\s*\)|url\([^)]*\)|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[{};]', re.S)
COLOUR = re.compile(r'url\([^)]*\)|#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})(?:\s*[,/]\s*([\d.]+%?))?\s*\)|(?<![\w#.-])(?:white|black)(?![\w(-])')
WRITING = re.compile(r'(?:-webkit-text-fill-|-webkit-text-stroke-|text-decoration-|caret-)?color|text-decoration')
RULES = re.compile(r'border|outline|column-rule|text-emphasis')
SHADE = re.compile(r'(?:-webkit-)?(?:box-shadow|text-shadow|filter|backdrop-filter)')


def mode(value): return value if value in MODES else 'light'


def night(rgb, alpha, job):
    """One colour after dark. job: 'surface', 'picture' (a gradient), 'text', 'star' (one that may not be lit), 'fill' (a drawn shape), 'line' or 'shadow'."""
    L, C, H = to_lch(rgb)
    if job == 'shadow': return rgb if L < .8 or alpha < .5 else tuple(to_rgb(.3, min(C, .03), H))
    if job == 'fill': job = 'text' if L < .7 or L > .985 else 'line'
    if job == 'star':
        if .7 <= L < .93: return tuple(to_rgb(.5, min(C, .05), H))  # faint on a light page: faint on a dark one
        job = 'text'
    if job == 'text': M = .93 if L < .3 else .93 - (L - .3) * .85 if L < .7 else L
    elif job == 'line': M = L if alpha < .5 and L > .9 else max(L, .55) if L < .62 else .32 + max(0, .96 - L) * .5
    elif L >= .62: M = L if alpha < .35 else .205 + (L - .96) * 1.25 if L >= .96 else .255 + (.96 - L)
    elif L < .4 and .25 < alpha <= .9: M = min(L, .13)
    elif .2 <= L < .36 and alpha > .9 and job != 'picture': M = .36 + (L - .2) * .1
    else: M = L
    if M == L: return rgb
    return tuple(to_rgb(M, min(C * (.9 if job == 'text' else .55 if L >= .96 else .75), .13 if job == 'text' else .055), H))


INKED = re.compile(r'''((fill|stroke)=\\?["']%23)([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])''')  # drawings kept inside a stylesheet


def _swap(value, job):
    def one(m):
        found = m.group(0)
        if found[:4] == 'url(': return found if 'svg' not in found else INKED.sub(lambda x: x.group(1) + _swap('#' + x.group(3), 'surface' if x.group(2) == 'fill' else 'text')[1:], found)
        if found in ('white', 'black'): rgb, alpha, tail = ((255,) * 3 if found == 'white' else (0,) * 3), 1.0, None
        elif found[0] == '#':
            d = found[1:]; d = ''.join(c * 2 for c in d) if len(d) < 5 else d
            rgb = tuple(bytes.fromhex(d[:6])); alpha = int(d[6:], 16) / 255 if len(d) == 8 else 1.0; tail = d[6:]
        else:
            rgb = tuple(min(255, int(v)) for v in m.groups()[:3]); a = m.group(4) or '1'
            alpha = float(a[:-1]) / 100 if a[-1] == '%' else float(a); tail = None
        new = night(rgb, alpha, job)
        if tuple(new) == rgb: return found
        if found[:3] == 'rgb': return f'rgba({new[0]},{new[1]},{new[2]},{m.group(4) or 1})'
        return '#' + bytes(new).hex() + (tail or '')
    return COLOUR.sub(one, value)


def _names(value, tail): return re.sub(r'var\(\s*(--[\w-]+)\s*(\)|,)', lambda m: f'var({m.group(1)}{tail},var({m.group(1)}))' if m.group(2) == ')' else f'var({m.group(1)}{tail},', value)


def _declare(text, star=False):
    name, colon, value = text.partition(':'); prop = re.sub(r'/\*.*?\*/', '', name, flags=re.S).strip().lower()
    if not colon or 'light-dark(' in value: return text
    if prop.startswith('--'):
        if re.search(r'\d(?:px|em)\b', value): return name + ':' + _swap(value, 'shadow')
        if not COLOUR.search(value) and 'var(' not in value: return text
        plain, bare = value.rstrip(), prop
        return f'{name}:{_swap(plain, "surface")};{bare}-tx:{_names(_swap(plain, "text"), "-tx")};{bare}-ln:{_names(_swap(plain, "line"), "-ln")};{bare}-fl:{_names(_swap(plain, "fill"), "-fl")}'
    if WRITING.fullmatch(prop): return name + ':' + _names(_swap(value, 'star' if star else 'text'), '-tx')
    if prop in ('fill', 'stroke'): return name + ':' + _names(_swap(value, 'fill'), '-fl')
    if RULES.match(prop): return name + ':' + _names(_swap(value, 'line'), '-ln')
    if SHADE.fullmatch(prop): return name + ':' + _swap(value, 'shadow')
    return name + ':' + _swap(value, 'picture' if 'gradient(' in value else 'surface') if prop.startswith(('background', 'accent-color', 'scrollbar-color')) else text


@functools.lru_cache(24)
def dark(css):
    out, start, star = [], 0, False
    for m in PIECE.finditer(css):
        if m.group(0) not in ('{', '}', ';'): continue
        part = css[start:m.start()]
        if m.group(0) == '{': star = 'star' in part.lower()
        out.append(part if m.group(0) == '{' else _declare(part, star)); out.append(m.group(0)); start = m.end()
    # Words coloured on the spot, style="color:var(--muted)", are pointed at the after-dark version too.
    names = dict.fromkeys(re.findall(r'(--[\w-]+)-tx:', ''.join(out)))
    spots = ''.join(','.join(f'[style{w}color:var({n})"]' for w in ('^="', '*=";', '*=" ')) + f'{{color:var({n}-tx)!important}}' for n in names)
    return ''.join(out) + css[start:] + '\n:root{color-scheme:dark}' + spots + '\n'


def wear(css, theme, how, extra=''):
    """A stylesheet in someone's colours, for light, dark, or whichever their device asks for."""
    css = paint(css, theme)
    if how == 'light': return css
    night_css = dark(css) + extra
    return night_css if how == 'dark' else css + '\n@media (prefers-color-scheme:dark){' + night_css + '}'
