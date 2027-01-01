"""The icons a guide has drawn for its own achievements, for Your Overlay's pop-ups. They are pictures in a guide somebody else's program may have written,
so only plain drawings are passed on, and the overlay shows them as an image, in which nothing can run or load."""
import base64, json, re
from xml.etree import ElementTree

BIG, MOST = 12_000, 2_000_000
SHAPES = {'svg', 'g', 'path', 'circle', 'ellipse', 'rect', 'line', 'polyline', 'polygon', 'use', 'defs', 'symbol', 'title', 'lineargradient', 'radialgradient', 'stop', 'clippath', 'mask'}
BLOCK = re.compile(rb'<script\b[^>]*\bid=["\']achievement-icons["\'][^>]*>(.*?)</script>', re.S | re.I)
PICTURE = re.compile(r'data:image/(?:png|webp);base64,[A-Za-z0-9+/]{20,60000}={0,2}')
SVG = 'http://www.w3.org/2000/svg'
_kept = {}


def clean(text):
    """The drawing itself, or None when there's more in it than a drawing."""
    text = str(text or '').strip()
    if text.startswith('data:image/svg+xml'):
        head, _, body = text.partition(',')
        try: text = base64.b64decode(body, validate=True).decode('utf-8') if head.endswith(';base64') else __import__('urllib.parse').parse.unquote(body)
        except (ValueError, UnicodeDecodeError): return None
    if not 20 < len(text) <= BIG or not re.match(r'<svg\b', text, re.I) or '<!' in text or '<?' in text or '&' in re.sub(r'&(?:amp|lt|gt|quot|apos|#\d+);', '', text): return None
    if not re.search(r'<svg\b[^>]*\sxmlns=', text): text = re.sub(r'<svg\b', f"<svg xmlns='{SVG}'", text, count=1)   # an image without it shows nothing
    try: top = ElementTree.fromstring(text)
    except (ElementTree.ParseError, ValueError): return None
    for el in top.iter():
        name = str(el.tag).split('}')[-1].lower()
        if name not in SHAPES: return None
        for k, v in el.attrib.items():
            k = k.split('}')[-1].lower()
            if k.startswith('on') or k == 'href' and not v.startswith('#') or re.search(r'url\((?!\s*[\'"]?#)|javascript:|expression\(', v, re.I): return None
    return text


def block(raw):
    """{key: drawing as it stands in the guide}."""
    found = BLOCK.search(raw)
    if found and len(found.group(1)) < MOST:
        try: d = json.loads(found.group(1).decode('utf-8', 'replace'))
        except (ValueError, RecursionError): d = {}
        icons = d.get('icons') if isinstance(d, dict) and isinstance(d.get('icons'), dict) else d
        if isinstance(icons, dict): return {str(k): v for k, v in list(icons.items())[:4000] if isinstance(v, str)}
    out = {}   # drawn in the page itself, under the same names
    text = raw.decode('utf-8', 'replace') if b'-iconunlocked' in raw else ''
    for m in re.finditer(r'<(svg|symbol)\b([^>]*?)\sid=["\']([\w.-]{1,200}-iconunlocked)["\']([^>]*)>(.*?)</\1>', text, re.S):
        if len(m[5]) < BIG:
            view = re.search(r'viewBox=["\'][^"\']{3,60}["\']', m[2] + m[4], re.I); more = '' if m[1] == 'symbol' else re.sub(r'\s(?:class|style|width|height|aria-\w+|role|hidden|focusable)(?:=(?:"[^"]*"|\'[^\']*\'))?', '', m[2] + m[4])
            out[m[3]] = f"<svg xmlns='{SVG}' {view[0] if view else 'viewBox=' + chr(39) + '0 0 48 48' + chr(39)}>{m[5]}</svg>" if m[1] == 'symbol' else f'<svg{more}>{m[5]}</svg>'
    return out


def icon(file, one):
    """The icon of one achievement as a picture that can be shown right away, or ''."""
    try: stamp = (file.stat().st_mtime_ns, file.stat().st_size)
    except OSError: return ''
    key = str(file)
    if _kept.get(key, (None,))[0] != stamp:
        while len(_kept) > 8: _kept.pop(next(iter(_kept)))
        try: _kept[key] = (stamp, block(file.read_bytes()))
        except OSError: return ''
    all_ = _kept[key][1]; v = all_.get(f'{one}-iconunlocked') or all_.get(str(one))
    if not v: return ''
    if PICTURE.fullmatch(v): return v
    v = clean(v); return 'data:image/svg+xml;base64,' + base64.b64encode(v.encode()).decode() if v else ''


_worn = {}


def colour(file):
    """The guide's own main colour, for the ring round the icon, or ''."""
    try: stamp = (file.stat().st_mtime_ns, file.stat().st_size)
    except OSError: return ''
    if _worn.get(str(file), (None,))[0] != stamp:
        while len(_worn) > 60: _worn.pop(next(iter(_worn)))
        try: found = re.search(rb'--accent\s*:\s*(#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3}))\s*[;}]', file.read_bytes())
        except OSError: return ''
        h = found[1].decode().lower() if found else ''; _worn[str(file)] = (stamp, '#' + ''.join(c * 2 for c in h[1:]) if len(h) == 4 else h)
    return _worn[str(file)][1]
