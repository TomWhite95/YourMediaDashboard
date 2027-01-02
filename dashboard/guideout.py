"""A guide as a file to share: the page as it is, without the owner's artwork and without anything they said ticks wrong."""
import json, re, unicodedata

import guides, remake

MAP = re.compile(rb'(<script\b[^>]*\bid="play-sync"[^>]*>)(.*?)(</script>)', re.S)
ICONS = re.compile(rb'<script\b[^>]*\bid="achievement-icons"[^>]*>.*?</script>', re.S)
PICTURE = re.compile(rb'data:image/(?:jpeg|png|webp|gif|avif);base64,[A-Za-z0-9+/=]{8000,}')


def name(title):
    plain = unicodedata.normalize('NFKD', re.sub(r"['’]", '', str(title))).encode('ascii', 'ignore').decode().lower()
    return (re.sub(r'[^a-z0-9]+', '-', plain).strip('-')[:80].strip('-') or 'my') + '-tracker.html'


def without(block, out):
    """The save map without those achievements. None when nothing is left of it."""
    m = json.loads(block)
    if isinstance(m.get('links'), dict): m['links'] = {i: r for i, r in m['links'].items() if i not in out}; left = m['links']
    else:
        for s in m['sources']:
            if isinstance(s.get('items'), dict): s['items'] = {i: r for i, r in s['items'].items() if i not in out}
        left = any(s.get('items') != {} for s in m['sources'])
    if isinstance(m.get('names'), dict): m['names'] = {i: n for i, n in m['names'].items() if i not in out}
    return json.dumps(m, ensure_ascii=False, indent=1).replace('<', '\\u003c').encode() if left else None


def page(raw, out=()):
    """(the page, how many pictures are still in it)"""
    raw = remake.SLOT.sub(lambda m: m.group(1) + b'{}' + m.group(3), raw).replace(guides.HOME.encode() + b'"', b'http://127.0.0.1:8790"')
    found = MAP.search(raw)
    if out and found and any(json.dumps(i).encode() in found.group(2) for i in out):
        try: new = without(found.group(2).decode('utf-8'), set(out)); raw = raw[:found.start()] + (found.group(1) + b'\n' + new + b'\n' + found.group(3) if new else b'') + raw[found.end():]
        except (ValueError, KeyError, TypeError, AttributeError): pass
    return raw, len(PICTURE.findall(ICONS.sub(b'', raw)))
