"""Finding out what a barcode belongs to. The picture never gets here: the phone reads it, and only the digits are looked up.

Books go by their ISBN on Open Library, records by theirs on MusicBrainz, comics with both halves of the code on Metron, and the rest by the name a general
barcode service has for it. What somebody picked once for a code is remembered.
"""
import base64, json, os, re, threading, time, urllib.error, urllib.request
from urllib.parse import urlencode

import ownlibs, vault

LOCK, _last = threading.Lock(), {}
_TEST = os.environ.get('MEDIA_BARCODE_TEST', '') if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', os.environ.get('MEDIA_BARCODE_TEST', '')) else ''  # a stand-in, in the tests
AGENT = 'YourMediaDashboard/8 ( https://github.com/TomWhite95/YourMediaDashboard )'
NOISE = re.compile(r'''[\(\[][^()\[\]]*[\)\]]|\b(?:blu-?ray|dvd|4k|uhd|ultra hd|region (?:\d|free)|widescreen|full ?screen|playstation(?: ?\d| vita| portable)?|ps ?[1-5]|psp|xbox(?: ?(?:360|one|series x?\|?s?))?|nintendo(?: (?:switch|ds|3ds|wii u?|64|gamecube|game boy\w*))?|switch|wii u?|gamecube|pc(?: (?:cd|dvd)(?:-rom)?)?|video ?games?|brand new|new|sealed|used|import|edition disc|pre-?owned|free (?:uk )?(?:p&p|postage))\b''', re.I)


def digits(text): return re.sub(r'\D', '', str(text or ''))


def right(code):
    """Whether its last digit fits the others."""
    return len(code) in (8, 12, 13) and sum(int(c) * (3 if n % 2 else 1) for n, c in enumerate(reversed(code))) % 10 == 0


def parts(text):
    """(the long half, the small half) of what was scanned or typed, or ValueError."""
    bits = re.findall(r'\d+', str(text or '').replace('-', '')); code = bits[0] if bits else ''; small = bits[1] if len(bits) > 1 else ''
    if len(bits) > 2 or not small and len(code) in (17, 18): code, small = ''.join(bits)[:-5], ''.join(bits)[-5:]
    if len(code) == 10 and re.search(r'[\dxX]$', str(text)): code = from_old(str(text))
    elif len(code) == 9 and re.search(r'[xX]\s*$', str(text)): code = from_old(str(text))
    if len(bits) == 1 and len(code) in (14, 15): code, small = code[:-2], code[-2:]
    if len(code) == 12: code = '0' + code
    if code.startswith(('978', '979')): small = ''  # on a book that's its price
    if not right(code) or len(small) not in (0, 2, 5): raise ValueError('That isn’t a whole barcode. Scan it again, or type all of its digits.')
    return code, small


def from_old(text):
    """An ISBN of ten as one of thirteen."""
    nine = digits(text)[:9]; body = '978' + nine; return body + str(-sum(int(c) * (3 if n % 2 else 1) for n, c in enumerate(body)) % 10)


def web(url, name, pause=1.1, headers=None, missing=False):
    if _TEST: url, pause = url.replace('https:/', _TEST), 0
    with LOCK:
        wait = pause - (time.time() - _last.get(name, 0))
        if wait > 0: time.sleep(wait)
        _last[name] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept': 'application/json', **(headers or {})}), timeout=20) as r: d = json.loads(r.read(4_000_000))
    except urllib.error.HTTPError as e:
        if missing and e.code in (400, 404): return {}
        raise ValueError({401: f'{name} didn’t accept your name or password.', 403: f'{name} refused. Try again later.', 429: f'{name} has had enough questions for now. Type the name instead, or try again later.'}.get(e.code, f'{name} is busy. Try again later.')) from None
    except (OSError, ValueError): raise ValueError(f'{name} can’t be reached right now.') from None
    return d if isinstance(d, dict) else {}


def isbn(code):
    d = web('https://openlibrary.org/search.json?' + urlencode({'isbn': code, 'limit': 3, 'fields': 'key,title,author_name,first_publish_year,cover_i,number_of_pages_median'}), 'Open Library'); out = []
    for b in d.get('docs') or []:
        by = ', '.join(str(a) for a in (b.get('author_name') or [])[:2]); cover = f'https://covers.openlibrary.org/b/id/{b["cover_i"]}-L.jpg' if type(b.get('cover_i')) is int and b['cover_i'] > 0 else ''
        out.append(ownlibs.row(b.get('key'), b.get('title'), ' · '.join(filter(None, (by, str(b.get('first_publish_year') or '')))), {'creator': by, 'year': b.get('first_publish_year'), 'length': b.get('number_of_pages_median')}, cover, cover.replace('-L', '-M')))
    return out


def record(code):
    d = web('https://musicbrainz.org/ws/2/release?' + urlencode({'query': f'barcode:{code} OR barcode:{code.lstrip("0")}', 'fmt': 'json', 'limit': 5}), 'MusicBrainz'); out, seen = [], set()
    for r in d.get('releases') or []:
        group = (r.get('release-group') or {}).get('id') or ''
        if group in seen or not re.fullmatch(r'[0-9a-f-]{36}', group): continue
        seen.add(group); artist = ''.join(f'{a.get("name") or ""}{a.get("joinphrase") or ""}' for a in r.get('artist-credit') or [] if isinstance(a, dict)); year = str(r.get('date') or '')[:4]; form = next((m.get('format') for m in r.get('media') or [] if isinstance(m, dict) and m.get('format')), ''); at = f'https://coverartarchive.org/release-group/{group}/front-'
        out.append(ownlibs.row(group, r.get('title'), ' · '.join(filter(None, (artist, form, year))), {'creator': artist, 'year': year, 'platform': form, 'length': r.get('track-count')}, at + '500', at + '250'))
    return out


# ------------------------------------------------ comics
def metron_headers(k): return {'Authorization': 'Basic ' + base64.b64encode(f"{k['user']}:{k['secret']}".encode()).decode()}


def metron_connect(user, secret):
    k = {'user': str(user or '').strip(), 'secret': str(secret or '')}
    if not k['user'] or not k['secret'] or re.search(r'[\r\n:]', k['user']) or re.search(r'[\r\n]', k['secret']): raise ValueError('Fill in your name and password.')
    web('https://metron.cloud/api/issue/?upc=00000000000000000', 'Metron', 3.1, metron_headers(k)); vault.put('metron', k)


def comic(code, small):
    k = vault.get('metron')
    if not k.get('user'): raise ValueError('Connect Metron first. That’s where comics are looked up.')
    ask = lambda c: web('https://metron.cloud/api/issue/?' + urlencode({'upc': c + small}), 'Metron', 3.1, metron_headers(k)).get('results') or []
    rows = ask(code.removeprefix('0')) or (ask(code) if code[0] == '0' else []); out = []
    for r in rows[:12]:
        s = r.get('series') if isinstance(r.get('series'), dict) else {}; name = str(s.get('name') or ''); number = str(r.get('number') or ''); year = str(r.get('cover_date') or '')[:4]; cover = str(r.get('image') or '')
        out.append(ownlibs.row(r.get('id'), f'{name} #{number}' if name and number else r.get('issue') or name, ' · '.join(filter(None, (f'Series from {s["year_began"]}' if s.get('year_began') else '', year, printing(small)))), {'series': name, 'series_number': number, 'year': year}, cover, cover))
    return out


def printing(small):
    """The small half says it: 00121 is issue 1, second cover, first printing."""
    if len(small) != 5: return ''
    nth = lambda n: {'1': 'first', '2': 'second', '3': 'third', '4': 'fourth', '5': 'fifth'}.get(n, n + 'th'); return f'{nth(small[3])} cover, {nth(small[4])} printing' if small[3:] != '11' else ''


def run_of(titles, title):
    """'1 to 14, missing 9' for the series of this comic, out of the titles somebody has."""
    m = re.fullmatch(r'(.+) #(\d{1,4})', title.strip())
    if not m: return ''
    have = sorted({int(x.group(2)) for t in titles if (x := re.fullmatch(r'(.+) #(\d{1,4})', t.strip())) and x.group(1).lower() == m.group(1).lower()})
    if len(have) < 2: return ''
    gaps = [n for n in range(have[0], have[-1]) if n not in have]; return f'You have {len(have)} of {m.group(1)}, {have[0]} to {have[-1]}' + ('.' if not gaps else f', missing {", ".join(map(str, gaps[:12]))}{"…" if len(gaps) > 12 else ""}.')


# ------------------------------------------------ everything else
def tidy(name):
    """The name of the thing, without what a shop puts round it."""
    t = ' '.join(NOISE.sub(' ', str(name or '')).split()); t = re.sub(r'\s*[-–:|,/]\s*(?=[-–:|,/]|$)', '', t); return t.strip(' -–:|,/')[:150]


def called(code):
    """What a general barcode service calls it, or ''."""
    d = web('https://api.upcitemdb.com/prod/trial/lookup?' + urlencode({'upc': code.removeprefix('0') if code[0] == '0' else code}), 'UPCitemdb', 2, missing=True); rows = [i for i in d.get('items') or [] if isinstance(i, dict) and i.get('title')]; return str(rows[0]['title'])[:300] if rows else ''


def nearest(name, clean, hits):
    """The same name first, and of those the one from the year on the box. "Heat" isn't "The Heat"."""
    plain = lambda t: re.sub(r'\W+', ' ', re.sub(r'\s*\([^)]*\)\s*$', '', str(t or ''))).strip().casefold(); year = re.search(r'(?<!\d)(?:19|20)\d\d(?!\d)', name); year = year.group(0) if year else None; want = plain(clean)
    same = lambda h: plain(h.get('title')) == want; out = sorted(hits, key=lambda h: (not same(h), not (year and year in f"{h.get('title')} {h.get('about')}")))   # the rest keeps its order
    return out if not out or same(out[0]) else [{'id': '', 'title': clean, 'about': 'The name a shop gave it'}, *out]


def set_number(name):
    m = re.search(r'(?<!\d)(\d{4,6})(?!\d)', re.sub(r'\b\d+\s*(?:pcs|pieces?|teile)\b', '', name, flags=re.I)); return m.group(1) if m else ''
