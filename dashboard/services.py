"""Places to look things up, each described in a small file instead of in the code. Rebrickable, for LEGO, is the first.

These come with the dashboard, in dashboard/services/*.json. Somebody can add a file of their own too, in Settings, after they've seen which address it
uses. A file decides where the dashboard goes and what it takes along, so what it may say is checked, it can't take the place of one that's here, it only
ever gets its own key, and an address on your own network is refused. How to write one: docs/SERVICES.md.

    id, name, about    what it's called, and one line about it
    site, hint         its home page, and what to type in the search box
    address            where it answers. Every path below comes after it, and nothing it says leads anywhere else
    pause              seconds between two questions, never less than one
    pictures           the hosts its pictures come from
    key                page: where people get one of their own. how: in words. header and value: how it is sent, {key} in it
    search             path, ask (what goes after the ?, {q} is what was typed) and rows (where the results are)
    number             for things that go by a number: digits (fewest, most), first (what's behind a number typed without it), path ({number})
    lists              names that only come as a number, such as themes. Fetched once, kept for so many days. above: what it is part of
    row                id, title, about (parts of one line), cover, thumb, first (rows without it come last), into (box: value)
    extra              boxes that aren't one of the usual fields, and what such a field is called in a library
    same               the box that tells whether you have this one already

A value is a name in the answer ("year", "image.small"), words with names in them ("{num_parts} pieces", empty when one is missing),
{"from": name, "most": 2} for the first of a list, or {"list": "themes", "id": name} for something from one of the lists.
"""
import ipaddress, json, os, re, socket, threading, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

import lookup

HERE = Path(__file__).resolve().parent / 'services'
KEEP = None  # set by core.py: a folder in the data folder, for the lists
AGENT = 'YourMediaDashboard/6.2 ( https://github.com/TomWhite95/YourMediaDashboard )'
LOCK, _last, _lists = threading.RLock(), {}, {}
HOST = r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}'
MOST = 12
_TEST = os.environ.get('MEDIA_SERVICES_TEST', '') if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', os.environ.get('MEDIA_SERVICES_TEST', '')) else ''


def line(value, most): return ' '.join(''.join(c if c.isprintable() else ' ' for c in str(value if value is not None else '')).split())[:most]


# ---------------------------------------------------------------- the files

def checked(raw):
    """One file, or ValueError with what's wrong with it."""
    def need(good, why):
        if not good: raise ValueError(why)
    word = lambda v, most=200: isinstance(v, str) and 0 < len(v) <= most and v.isprintable()
    web = lambda v: word(v) and re.fullmatch(rf'https://{HOST}(?:/[\w./~%-]*)?', v)
    path = lambda v: word(v) and v.startswith('/') and not v.startswith('//') and '..' not in v and re.fullmatch(r'[\w./{}-]+', v)
    def value(v):
        if isinstance(v, str): return word(v)
        return isinstance(v, dict) and (word(v.get('from')) and set(v) <= {'from', 'most'} and type(v.get('most', 3)) is int or v.get('list') in raw.get('lists', {}) and word(v.get('id')) and set(v) == {'list', 'id'})
    asks = lambda a: isinstance(a, dict) and all(word(k, 40) and isinstance(x, str) and len(x) <= 100 for k, x in a.items())
    need(isinstance(raw, dict), 'not a description of a service'); need(re.fullmatch(r'[a-z][a-z0-9]{2,30}', str(raw.get('id'))), 'id'); need(word(raw.get('name'), 40) and word(raw.get('about')), 'name or about')
    need(web(raw.get('address')) and web(raw.get('site')), 'address or site'); need(type(raw.get('pause')) in (int, float) and raw['pause'] >= 1, 'pause'); need(word(raw.get('hint', 'x')), 'hint')
    need(isinstance(raw.get('pictures'), list) and all(isinstance(h, str) and re.fullmatch(HOST, h) for h in raw['pictures']), 'pictures')
    if key := raw.get('key'): need(isinstance(key, dict) and web(key.get('page')) and word(key.get('how')) and re.fullmatch(r'[A-Za-z-]{3,40}', str(key.get('header'))) and word(key.get('value'), 40) and '{key}' in key['value'], 'key')
    lists = raw.get('lists', {}); need(isinstance(lists, dict) and all(isinstance(l, dict) and path(l.get('path')) and asks(l.get('ask', {})) and word(l.get('rows')) and word(l.get('id')) and word(l.get('name')) and word(l.get('above', 'x')) and type(l.get('days')) is int and l['days'] > 0 for l in lists.values()), 'lists')
    find = raw.get('search'); need(isinstance(find, dict) and path(find.get('path')) and asks(find.get('ask', {})) and word(find.get('rows')), 'search')
    if n := raw.get('number'): need(isinstance(n, dict) and path(n.get('path')) and '{number}' in n['path'] and isinstance(n.get('digits'), list) and len(n['digits']) == 2 and all(type(d) is int and 0 < d < 20 for d in n['digits']) and re.fullmatch(r'(-\d{1,2})?', n.get('first', '')), 'number')
    row = raw.get('row'); need(isinstance(row, dict) and value(row.get('id')) and value(row.get('title')) and isinstance(row.get('about'), list) and all(map(value, row['about'])) and all(value(row[k]) for k in ('cover', 'thumb', 'first') if k in row) and isinstance(row.get('into'), dict) and all(re.fullmatch('[a-z_]{2,30}', k) and value(v) for k, v in row['into'].items()), 'row')
    extra = raw.get('extra', {}); need(isinstance(extra, dict) and all(k in row['into'] and isinstance(v, list) and all(word(w, 40) for w in v) for k, v in extra.items()), 'extra'); need(raw.get('same') is None or raw['same'] in row['into'], 'same')
    return raw


def all_of(folder=HERE):
    """{id: description} of the files that come with the dashboard."""
    out = {}
    for file in sorted(folder.glob('*.json')) if folder.is_dir() else ():
        one = checked(json.loads(file.read_text(encoding='utf-8')))
        if one['id'] != file.stem: raise ValueError(f'{file.name} has another name inside')
        out[one['id']] = one
    return out


ALL = all_of()
OURS = frozenset(ALL)
MINE = None  # set by core.py: a folder in the data folder, for the ones somebody added


def outside(host):
    """Refuses a name that leads to this PC or the home network."""
    try: found = {i[4][0] for i in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except OSError: raise ValueError(f'{host} can’t be found.') from None
    if not found or any(not ipaddress.ip_address(a.split('%')[0]).is_global for a in found): raise ValueError(f'{host} is on your own network, so it isn’t used.')


def read_mine(text):
    """A file somebody wants to add, checked."""
    try: one = checked(json.loads(text))
    except ValueError as e: raise ValueError('That file doesn’t describe a service' + ('.' if 'JSON' in type(e).__name__ else f': something is wrong with its {e}.')) from None
    if one['id'] in OURS or one['name'].lower() in {ALL[k]['name'].lower() for k in OURS} or one['id'] in ('wikipedia', 'tmdb', 'igdb', 'steamgriddb', 'tvmaze', 'openlibrary', 'googlebooks', 'musicbrainz', 'bgg', 'anime', 'manga', 'steam', 'none', 'art'): raise ValueError('The dashboard has a service with that name already.')
    if len(one['pictures']) > 5: raise ValueError('That file names more than five places for pictures.')
    return one


def mine():
    """The ones somebody added, without any that no longer pass."""
    out = {}
    for file in sorted(MINE.glob('*.json')) if MINE and MINE.is_dir() else ():
        try: one = read_mine(file.read_text(encoding='utf-8'))
        except (OSError, ValueError): continue
        if one['id'] == file.stem: out[one['id']] = one
    return out


def add_mine(text):
    one = read_mine(text); outside(urlsplit(one['address']).hostname); MINE.mkdir(parents=True, exist_ok=True); part = MINE / (one['id'] + '.part'); part.write_text(json.dumps(one, ensure_ascii=False, indent=1), encoding='utf-8'); part.replace(MINE / (one['id'] + '.json')); return one


def drop_mine(name):
    if not re.fullmatch(r'[a-z][a-z0-9]{2,30}', str(name)) or name in OURS: raise ValueError('That one can’t be taken away.')
    (MINE / f'{name}.json').unlink(missing_ok=True)


# ---------------------------------------------------------------- asking

class Stay(urllib.request.HTTPRedirectHandler):
    """A key goes to its own service and nowhere else, so an answer that sends us to another place is refused."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a, b = urlsplit(req.full_url), urlsplit(newurl)
        if b.scheme != 'https' or (a.hostname, a.port) != (b.hostname, b.port): raise ValueError('That site sent an unexpected answer. Try again later.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def send(request): return urllib.request.build_opener(Stay).open(request, timeout=20)  # tests put a stand-in here


def ask(s, path, params, key, missing=False):
    """One polite question, answered as a dictionary. Messages never hold the key. missing: None when it has no such thing."""
    if ALL.get(s['id']) is s and s['id'] not in OURS and not _TEST: outside(urlsplit(s['address']).hostname)
    name = s['name']; headers = {'User-Agent': AGENT, 'Accept': 'application/json'}
    if s.get('key'): headers[s['key']['header']] = s['key']['value'].replace('{key}', key)
    with LOCK:
        wait = (.05 if _TEST else s['pause']) - (time.time() - _last.get(s['id'], 0))
        if wait > 0: time.sleep(wait)
        _last[s['id']] = time.time()
    try:
        with send(urllib.request.Request((f'{_TEST}/{s["id"]}' if _TEST else s['address']) + path + ('?' + urlencode(params) if params else ''), headers=headers)) as reply: raw = reply.read(8 * 1024 * 1024)
    except urllib.error.HTTPError as error:
        if error.code == 404 and missing: return None
        raise ValueError({401: f'{name} did not accept your key. Check it and enter it again.', 403: f'{name} did not accept your key. Check it and enter it again.', 429: f'{name} is limiting requests. Wait a minute and try again.'}.get(
            error.code, f'{name} is busy. Wait a minute and try again.' if error.code >= 500 else f'{name} returned an error ({error.code}). Try again later.')) from None
    except OSError: raise ValueError(f'Could not reach {name} from this PC. Check its internet connection.') from None
    try: value = json.loads(raw)
    except ValueError: value = None
    if not isinstance(value, dict): raise ValueError(f'{name} sent an unreadable reply. Try again later.')
    return value


# ---------------------------------------------------------------- reading the answer

def pick(row, name):
    for step in name.split('.'): row = row.get(step) if isinstance(row, dict) else None
    return row


def words(v): return '' if v is None or v is True or v is False or v == 0 or isinstance(v, (dict, list)) else line(v, 300)


def value(v, row, lists):
    if isinstance(v, dict) and 'list' in v:
        at, names, seen = str(pick(row, v['id'])), lists.get(v['list']) or {}, []
        while at in names and at not in seen and len(seen) < 6: seen.append(at); at = str(names[at][1])
        return ', '.join(dict.fromkeys(names[i][0] for i in reversed(seen)))[:200]
    if isinstance(v, dict): some = pick(row, v['from']); return ', '.join(dict.fromkeys(line(x, 60) for x in (some if isinstance(some, list) else [])[:v.get('most', 3)] if words(x)))[:200]
    if '{' not in v: return words(pick(row, v))
    parts = {n: words(pick(row, n)) for n in re.findall(r'\{([\w.]+)\}', v)}
    return re.sub(r'\{([\w.]+)\}', lambda m: parts[m.group(1)], v) if all(parts.values()) else ''


def rows_of(s, reply, name):
    rows = pick(reply, name)
    if not isinstance(rows, list): raise ValueError(f'{s["name"]} sent an unreadable reply. Try again later.')
    return [r for r in rows if isinstance(r, dict)]


def names_of(s, key, need=(), fresh=False):
    """The lists of a service: {list: {id: [name, what it's part of]}}. Kept on this PC, and asked for again after a while, or when there's something new in it."""
    file = KEEP / f'{s["id"]}.json' if KEEP else None; kept = _lists.get(s['id'])
    if kept is None:
        try: kept = json.loads(file.read_text(encoding='utf-8')) if file else {}
        except (OSError, ValueError): kept = {}
        kept = _lists[s['id']] = kept if isinstance(kept, dict) else {}
    for name, l in s.get('lists', {}).items():
        had = kept.get(name) if isinstance(kept.get(name), dict) and isinstance(kept[name].get('names'), dict) else None; age = time.time() - had['at'] if had else 0
        lacks = had and age > 86400 and any(list_ == name and i not in had['names'] for list_, i in need)
        if had and not fresh and age < l['days'] * 86400 and not lacks: continue
        try: rows = rows_of(s, ask(s, l['path'], l.get('ask'), key), l['rows'])
        except ValueError:
            if fresh or not had: raise
            continue  # the old one will do
        kept[name] = {'at': time.time(), 'names': {str(pick(r, l['id'])): [line(pick(r, l['name']), 80), str(pick(r, l['above'])) if l.get('above') else ''] for r in rows if words(pick(r, l['name']))}}
        if file: file.parent.mkdir(parents=True, exist_ok=True); part = file.with_suffix('.part'); part.write_text(json.dumps(kept, ensure_ascii=False), encoding='utf-8'); part.replace(file)
    return {name: v['names'] for name, v in kept.items() if name in s.get('lists', {})}


def number_in(s, q):
    """75192 out of "75192", "75192-1", "set 75192" or "LEGO #75192". '' when somebody typed a name."""
    n = s.get('number'); m = n and re.fullmatch(r'(?:[^\W\d_]{2,8}[\s.:]*){0,2}#?\s*(\d{%d,%d}(?:-\d{1,2})?)' % tuple(n['digits']), q.strip()); return m.group(1) if m else ''


def find(s, q, key=''):
    """What was found: [{'id', 'title', 'about', 'attrs', 'cover', 'thumb'}], the likeliest first."""
    number = number_in(s, q); full = number if '-' in number else number + s['number'].get('first', '') if number else ''; r = s['row']; id_ = lambda x: words(pick(x, r['id']))
    rows = rows_of(s, ask(s, s['search']['path'], {k: v.replace('{q}', number or q) for k, v in s['search'].get('ask', {}).items()}, key), s['search']['rows'])
    if number:
        right = [x for x in rows if id_(x) == full or id_(x).split('-')[0] == number]
        if not any(id_(x) == full for x in right) and (one := ask(s, s['number']['path'].replace('{number}', quote(full)), None, key, missing=True)): right.insert(0, one)  # so many have it somewhere in their number that it wasn't among them
        rows = sorted(right, key=lambda x: id_(x) != full) or rows
    else: exact = lookup.words(q); rows = sorted(rows, key=lambda x: (lookup.words(words(pick(x, r['title']))) != exact, bool(r.get('first')) and not value(r['first'], x, {})))
    rows = [x for x in rows if id_(x) and words(pick(x, r['title']))][:MOST]
    if not rows: return []
    need = {(v['list'], str(pick(x, v['id']))) for v in [*r['about'], *r['into'].values()] if isinstance(v, dict) and 'list' in v for x in rows}
    try: lists = names_of(s, key, need)
    except ValueError: lists = {}  # without its theme a set is still a set
    out = []
    for x in rows:
        cover = value(r['cover'], x, lists) if 'cover' in r else ''
        out.append({'id': id_(x), 'title': value(r['title'], x, lists), 'about': line(' · '.join(filter(None, (value(v, x, lists) for v in r['about']))), 140), 'attrs': {k: w for k, v in r['into'].items() if (w := value(v, x, lists))}, 'cover': cover, 'thumb': value(r['thumb'], x, lists) if 'thumb' in r else cover})
    return out


def check(s, key):
    """Whether a key is right. Raises with the reason when it isn't."""
    if s.get('lists'): names_of(s, key, fresh=True)
    else: ask(s, s['search']['path'], {k: v.replace('{q}', 'a') for k, v in s['search'].get('ask', {}).items()}, key)
