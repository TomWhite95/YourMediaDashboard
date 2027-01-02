"""EXPERIMENTAL. Libraries that people make themselves: board games, music, comics, anything.

A library is a name, a set of fields, and a place to look things up. Its entries are rows in the same table as everything else, with
its id (own-…) as their type. Friends get one only when it is ticked for them; see to_share and received. Nothing is imported into them, and they
have no guides.

Places to look are asked while somebody types a name to add, or when they press a button, one request at a time, and never more than about
one a second. The newer ones are described in files of their own: see services.py.
"""
import json, re, secrets, threading, time, urllib.error, urllib.request
import xml.etree.ElementTree as xml
from urllib.parse import quote, urlencode

import covers, lookup, services, shelf

ID = re.compile(r'own-[a-z0-9]{4,16}')
MOST, MOST_EXTRA = 12, 10
KINDS = ('text', 'number', 'date', 'textarea')
# The fields to choose from: usual label, kind. Status, categories, rating, dates and notes are always there.
FIELDS = {'creator': ('Made by', 'text'), 'genre': ('Genre', 'text'), 'platform': ('Format', 'text'), 'year': ('Year', 'number'), 'length': ('How much', 'number'),
          'series': ('Series', 'text'), 'series_number': ('Number in the series', 'number'), 'ownership': ('Ownership', 'text'), 'cost': ('Money spent', 'text'),
          'quote': ('Favourite quote', 'textarea'), 'review': ('Brief review', 'textarea'), 'links': ('Related links (one per line)', 'textarea')}
PRESETS = {
    'board': {'label': 'Board games', 'name': 'Board games', 'one': 'Board game', 'icon': '🎲', 'source': 'wikipedia', 'shape': 'square', 'unit': 'plays',
              'fields': {'creator': 'Designer', 'genre': 'Category', 'year': 'Year', 'length': 'Times played', 'ownership': 'Ownership'}, 'extra': [('Players', 'text'), ('Playing time (minutes)', 'number')]},
    'lego': {'label': 'LEGO', 'name': 'LEGO', 'one': 'LEGO set', 'icon': '🧱', 'source': 'rebrickable', 'shape': 'square', 'fit': 'blur', 'unit': 'pieces',
             'fields': {'genre': 'Theme', 'year': 'Year', 'length': 'Pieces', 'cost': 'Money spent'}, 'extra': [('Set number', 'text'), ('How many I have', 'number'), ('Box and instructions', 'text'), ('Missing pieces', 'textarea')],
             'statuses': [{'name': 'Sealed', 'like': 'Backlog'}, {'name': 'Building', 'like': 'In-Progress'}, {'name': 'Built', 'like': 'Completed'}, {'name': 'On display', 'like': 'Completed'}, {'name': 'In bits', 'like': 'On Hold'}]},
    'music': {'label': 'Music', 'name': 'Music', 'one': 'Album', 'icon': '🎵', 'source': 'musicbrainz', 'shape': 'square', 'unit': 'tracks',
              'fields': {'creator': 'Artist', 'genre': 'Genre', 'platform': 'Format', 'year': 'Release year', 'length': 'Tracks', 'review': 'Brief review'}, 'extra': [('Favourite track', 'text')]},
    'comics': {'label': 'Comics', 'name': 'Comics', 'one': 'Comic', 'icon': '💬', 'source': 'openlibrary', 'shape': 'poster', 'unit': 'pages',
               'fields': {'creator': 'Writer', 'genre': 'Genre', 'platform': 'Format', 'year': 'Year', 'length': 'Pages', 'series': 'Series', 'series_number': 'Issue or volume'}, 'extra': [('Artist', 'text'), ('Publisher', 'text')]},
    'anime': {'label': 'Anime', 'name': 'Anime', 'one': 'Anime', 'icon': '🌸', 'source': 'anime', 'shape': 'poster', 'unit': 'episodes',
              'fields': {'creator': 'Studio', 'genre': 'Genre', 'platform': 'Where I watch', 'year': 'Year', 'length': 'Episodes'}, 'extra': []},
    'podcasts': {'label': 'Podcasts', 'name': 'Podcasts', 'one': 'Podcast', 'icon': '🎙️', 'source': 'wikipedia', 'shape': 'square', 'unit': 'hours',
                 'fields': {'creator': 'Host', 'genre': 'Topic', 'platform': 'Where I listen', 'length': 'Hours', 'links': 'Links (one per line)'}, 'extra': []},
    'blank': {'label': 'Something else', 'name': '', 'one': '', 'icon': '✨', 'source': 'none', 'shape': 'poster', 'unit': 'hours', 'fields': {'creator': 'Made by', 'genre': 'Genre', 'year': 'Year'}, 'extra': []}}
SOURCES = {
    'none': ('Nowhere', 'You fill everything in yourself.'), 'wikipedia': ('Wikipedia', 'Works for almost anything. No key needed. Covers are often small.'),
    'musicbrainz': ('MusicBrainz', 'Albums, with artist, year and cover. No key needed.'), 'openlibrary': ('Open Library', 'Books and comics. No key needed.'),
    'anime': ('AniList: anime', 'Studio, episodes, genres and cover. No key needed.'), 'manga': ('AniList: manga', 'Author, chapters, genres and cover. No key needed.'),
    'tvmaze': ('TVmaze', 'TV shows. No key needed.'), 'bgg': ('BoardGameGeek', 'Designer, players, playing time and cover. Needs a free token of your own.'),
    'tmdb': ('TMDB', 'Films. Needs your free key.'), 'steamgriddb': ('SteamGridDB', 'Covers for games. Needs your free key.')}
KEYED = {'bgg': 'https://boardgamegeek.com/applications', 'tmdb': 'https://www.themoviedb.org/settings/api', 'steamgriddb': 'https://www.steamgriddb.com/profile/preferences/api'}
SOURCES |= {k: (s['name'], s['about']) for k, s in services.ALL.items()}; KEYED |= {k: s['key']['page'] for k, s in services.ALL.items() if s.get('key')}
MOST_STATUSES = 10
AGENT = 'YourMediaDashboard/4.0 ( https://github.com/TomWhite95/YourMediaDashboard )'  # MusicBrainz asks for a name and an address


def line(value, most): return ' '.join(''.join(c if c.isprintable() or c in '\u200d\ufe0f' else ' ' for c in str(value or '')).split())[:most]  # the two are what joins emoji


def label_of(value, most): return line(re.sub(r'[<>"`]', '', str(value or '')), most)  # shown all over the place, so nothing that could be markup


def preset_of(raw):
    """What it was started from, so a field that's unticked comes back under the name it had. Older libraries didn't keep it."""
    if raw.get('preset') in PRESETS: return raw['preset']
    if raw.get('source') in ('rebrickable', 'musicbrainz', 'anime', 'bgg'): return next(k for k, p in PRESETS.items() if p['source'] == raw['source'] or raw['source'] == 'bgg' and k == 'board')
    return 'blank'


def clean_one(raw, kept_id=''):
    """One library, checked. None when it has no name."""
    if not isinstance(raw, dict): return None
    name = label_of(raw.get('name'), 30); one = label_of(raw.get('one'), 30) or name; chosen = raw.get('fields') if isinstance(raw.get('fields'), dict) else {}
    if not name: return None
    extra, seen = [], set()
    for e in (raw.get('extra') if isinstance(raw.get('extra'), list) else [])[:MOST_EXTRA]:
        if not isinstance(e, dict) or not (label := label_of(e.get('label'), 40)): continue
        key = e.get('key') if isinstance(e.get('key'), str) and re.fullmatch(r'extra_\d{1,3}', e['key']) and e['key'] not in seen else ''
        extra.append({'key': key, 'label': label, 'kind': e.get('kind') if e.get('kind') in KINDS else 'text', **({'from': e['from']} if e.get('from') in DETAILS or e.get('from') == 'none' else {})}); seen.add(key)
    number = max([int(e['key'][6:]) for e in extra if e['key']] + [raw.get('next') - 1 if type(raw.get('next')) is int and 0 < raw['next'] < 900 else 0]) + 1
    for e in extra:  # a key is never used twice, so a new field can't show what an old one held
        if not e['key']: e['key'] = f'extra_{number}'; number += 1
    return {'id': kept_id or (raw.get('id') if isinstance(raw.get('id'), str) and ID.fullmatch(raw['id']) else 'own-' + secrets.token_hex(4)), 'name': name, 'one': one, 'icon': label_of(raw.get('icon'), 8) or '✨',
            'fields': {k: label_of(chosen[k], 40) or FIELDS[k][0] for k in FIELDS if k in chosen}, 'extra': extra, 'next': number, 'unit': label_of(raw.get('unit'), 16) or 'hours',
            'source': raw.get('source') if raw.get('source') in SOURCES else 'none', 'rotation': raw.get('rotation') is not False, 'off': raw.get('off') is True,
            'preset': preset_of(raw),
            **({'statuses': own} if (own := shelf.clean(raw.get('statuses'))[:MOST_STATUSES]) else {})}  # words of its own for how far something is, such as Sealed and Built


def clean(raw):
    out = {}
    for item in (raw if isinstance(raw, list) else [])[:MOST * 2]:  # those found again may come on top
        if (one := clean_one(item)) and one['id'] not in out: out[one['id']] = one
    return list(out.values())


def found_again(libraries, rows):
    """Entries whose library is gone, as after going back a version and forward again, or a backup of one without the other: they get one again.
    rows: (type, attributes). Returns the libraries, with those added."""
    known, lost = {l['id'] for l in libraries}, {}
    for kind, attrs in rows:
        if ID.fullmatch(kind) and kind not in known: lost.setdefault(kind, set()).update(attrs)
    for kind in sorted(lost)[:MOST]:
        extra = sorted((k for k in lost[kind] if re.fullmatch(r'extra_\d{1,3}', k)), key=lambda k: int(k[6:]))
        libraries = [*libraries, clean_one({'name': 'Found again' + (f' {len(libraries) + 1}' if libraries else ''), 'one': 'Entry', 'fields': {k: '' for k in FIELDS if k in lost[kind]}, 'extra': [{'key': k, 'label': 'Field ' + k[6:], 'kind': 'text'} for k in extra]}, kind)]
    return libraries


# ---------------------------------------------------------------- with friends

UNSHARED = ('cost', 'quote', 'review', 'links')  # as in the four usual libraries: these stay here
SHOWN = ('status', 'status_like', 'rating', 'start_date', 'completed_date', 'stopped_date', 'notes', *(k for k in FIELDS if k not in UNSHARED))


def to_share(lib): return {**{k: lib[k] for k in ('id', 'name', 'one', 'icon', 'unit')}, 'extra': [{k: e[k] for k in ('key', 'label', 'kind')} for e in lib['extra']], 'fields': {k: v for k, v in lib['fields'].items() if k not in UNSHARED}}


def shared_item(lib, id, title, attrs, cover, created, notes, status_like):
    """One entry as a friend gets it. Notes, and long texts of any kind, only when notes are shared."""
    keys = [k for k in SHOWN if k not in FIELDS or k in lib['fields']] + [e['key'] for e in lib['extra'] if notes or e['kind'] != 'textarea']
    out = {k: str(attrs[k])[:2500] for k in keys if isinstance(attrs.get(k), (str, int, float)) and (notes or k != 'notes')}
    return {**out, 'id': id, 'title': str(title)[:300], 'status_like': status_like, 'cover': bool(cover), 'cover_v': cover, 'created_at': str(created or '')}


def received(raw):
    """A friend's own libraries, checked before anything is shown: (libraries, entries)."""
    libraries, items, seen = [], [], set()
    for one in (raw if isinstance(raw, list) else [])[:MOST * 2]:
        lib = clean_one(one)
        if not lib or not ID.fullmatch(str(one.get('id'))) or lib['id'] in seen: continue
        seen.add(lib['id']); known = {*SHOWN, 'created_at', *(e['key'] for e in lib['extra'])}
        look = covers.clean({'all': one.get('look')}).get('all') if isinstance(one.get('look'), dict) else None
        libraries.append({**to_share(lib), 'look': look})
        for i in (one.get('items') if isinstance(one.get('items'), list) else [])[:10000]:
            if isinstance(i, dict) and type(i.get('id')) is int and isinstance(i.get('title'), str): items.append({**{k: str(v)[:2500] for k, v in i.items() if k in known and isinstance(v, (str, int, float))}, 'id': i['id'], 'type': lib['id'], 'title': i['title'][:300], 'cover': i.get('cover') is True})
    return libraries, items


# ---------------------------------------------------------------- the places to look

LOCK, _last = threading.Lock(), {}


def ask(url, source, data=None, key='', again=True):
    """One polite request. Messages never hold the key or what the other side sent."""
    name = SOURCES[source][0].split(':')[0]
    with LOCK:
        wait = 1.1 - (time.time() - _last.get(name, 0))
        if wait > 0: time.sleep(wait)
        _last[name] = time.time()
    headers = {'User-Agent': AGENT, 'Accept': 'application/json, text/xml', **({'Content-Type': 'application/json'} if data else {}), **({'Authorization': 'Bearer ' + key} if key else {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=headers), timeout=20) as reply: return reply.read(8 * 1024 * 1024)
    except urllib.error.HTTPError as error:
        if error.code == 503 and again: time.sleep(3); return ask(url, source, data, key, False)  # MusicBrainz says so now and then, to anyone. Once more, not over and over
        raise ValueError({401: f'{name} did not accept your token. Check it, and that your application there is approved.', 403: f'{name} refused. It may have blocked requests from here for a while.',
                          429: f'{name} is limiting requests. Wait a few minutes and try again.', 503: f'{name} is busy. Wait a minute and try again.'}.get(error.code, f'{name} returned an error ({error.code}). Try again later.')) from None
    except OSError: raise ValueError(f'Could not reach {name} from this PC. Check its internet connection.') from None


def read(raw, name):
    try: value = json.loads(raw)
    except ValueError: value = None
    if not isinstance(value, dict): raise ValueError(f'{name} sent an unreadable reply. Try again later.')
    return value


def row(id, title, about, attrs, cover='', thumb=''):
    return {'id': str(id), 'title': line(title, 300), 'about': line(about, 140), 'attrs': {k: line(v, 300) for k, v in attrs.items() if v not in (None, '', 0)}, 'cover': str(cover or ''), 'thumb': str(thumb or cover or '')}


def some(values, most=3): return ', '.join(dict.fromkeys(line(v, 60) for v in values if v))[:200] if (values := list(values)[:most]) else ''


def musicbrainz(q, key):
    out = []
    for g in read(ask('https://musicbrainz.org/ws/2/release-group?' + urlencode({'query': q, 'dismax': 'true', 'fmt': 'json', 'limit': 12}), 'musicbrainz'), 'MusicBrainz').get('release-groups') or []:
        if not isinstance(g, dict) or not re.fullmatch(r'[0-9a-f-]{36}', str(g.get('id', ''))): continue
        artist = ''.join(f'{a.get("name") or ""}{a.get("joinphrase") or ""}' for a in g.get('artist-credit') or [] if isinstance(a, dict)); year = str(g.get('first-release-date') or '')[:4]
        tags = sorted((t for t in g.get('tags') or [] if isinstance(t, dict) and t.get('name')), key=lambda t: -(t.get('count') or 0)); at = f'https://coverartarchive.org/release-group/{g["id"]}/front-'
        out.append(row(g['id'], g.get('title'), ' · '.join(filter(None, (artist, g.get('primary-type'), year))), {'creator': artist, 'year': year, 'genre': some(t['name'].capitalize() for t in tags)}, at + '500', at + '250'))
    return out


def anilist(q, key, kind='ANIME'):
    ask_for = 'query($q:String,$t:MediaType){Page(perPage:12){media(search:$q,type:$t,isAdult:false,sort:SEARCH_MATCH){id title{english romaji} format startDate{year} genres episodes chapters coverImage{extraLarge medium} studios(isMain:true){nodes{name}} staff(perPage:4){edges{role node{name{full}}}}}}}'
    data = read(ask('https://graphql.anilist.co', 'anime', {'query': ask_for, 'variables': {'q': q, 't': kind}}), 'AniList'); out = []
    for m in (((data.get('data') or {}).get('Page') or {}).get('media') or []):
        name, cover, year = m.get('title') or {}, m.get('coverImage') or {}, (m.get('startDate') or {}).get('year')
        by = some(n.get('name') for n in ((m.get('studios') or {}).get('nodes') or [])) if kind == 'ANIME' else some((e.get('node') or {}).get('name', {}).get('full') for e in ((m.get('staff') or {}).get('edges') or []) if re.search(r'story|art\b', str(e.get('role')), re.I))
        out.append(row(m.get('id'), name.get('english') or name.get('romaji'), ' · '.join(filter(None, (str(m.get('format') or '').replace('_', ' ').capitalize().replace('Tv', 'TV'), str(year or ''), by))),
                       {'creator': by, 'year': year, 'genre': some(m.get('genres') or []), 'length': m.get('episodes') if kind == 'ANIME' else m.get('chapters')}, cover.get('extraLarge'), cover.get('medium')))
    return out


def openlibrary(q, key):
    out = []
    for b in read(ask('https://openlibrary.org/search.json?' + urlencode({'q': q, 'limit': 14, 'fields': 'key,title,author_name,first_publish_year,cover_i,number_of_pages_median'}), 'openlibrary'), 'Open Library').get('docs') or []:
        if not isinstance(b, dict): continue
        at = f'https://covers.openlibrary.org/b/id/{b["cover_i"]}-' if type(b.get('cover_i')) is int and b['cover_i'] > 0 else ''; by = some(b.get('author_name') or [], 2)
        out.append(row(b.get('key'), b.get('title'), ' · '.join(filter(None, (by, str(b.get('first_publish_year') or '')))), {'creator': by, 'year': b.get('first_publish_year'), 'length': b.get('number_of_pages_median')}, at and at + 'L.jpg', at and at + 'M.jpg'))
    return out


def tvmaze(q, key):
    raw = ask('https://api.tvmaze.com/search/shows?' + urlencode({'q': q}), 'tvmaze')
    try: rows = json.loads(raw)
    except ValueError: rows = None
    if not isinstance(rows, list): raise ValueError('TVmaze sent an unreadable reply. Try again later.')
    out = []
    for r in rows[:12]:
        s = r.get('show') if isinstance(r, dict) else None
        if not isinstance(s, dict): continue
        by = (s.get('network') or s.get('webChannel') or {}).get('name'); year = str(s.get('premiered') or '')[:4]; image = s.get('image') or {}
        out.append(row(s.get('id'), s.get('name'), ' · '.join(filter(None, (by, year))), {'creator': by, 'year': year, 'genre': some(s.get('genres') or [])}, image.get('original'), image.get('medium')))
    return out


def tmdb(q, key):
    old = re.fullmatch(r'[0-9a-f]{32}', key); out = []
    for m in (read(ask('https://api.themoviedb.org/3/search/movie?' + urlencode({'query': q, 'include_adult': 'false', **({'api_key': key} if old else {})}), 'tmdb', key='' if old else key), 'TMDB').get('results') or [])[:12]:
        path = m.get('poster_path') if isinstance(m, dict) and re.fullmatch(r'/[A-Za-z0-9]+\.(?:jpg|png)', str(m.get('poster_path') or '')) else ''; year = str(m.get('release_date') or '')[:4]
        out.append(row(m.get('id'), m.get('title'), year, {'year': year}, path and 'https://image.tmdb.org/t/p/w600_and_h900_bestv2' + path, path and 'https://image.tmdb.org/t/p/w220_and_h330_face' + path))
    return out


def tree(raw):
    if b'<!DOCTYPE' in raw[:2000] or b'<!ENTITY' in raw: raise ValueError('BoardGameGeek sent an unreadable reply. Try again later.')
    try: return xml.fromstring(raw)
    except xml.ParseError: raise ValueError('BoardGameGeek sent an unreadable reply. Try again later.') from None


def bgg(q, key):
    found = tree(ask('https://boardgamegeek.com/xmlapi2/search?' + urlencode({'query': q, 'type': 'boardgame'}), 'bgg', key=key)); exact = lookup.words(q)
    rows = sorted(((i.get('id'), (i.find('name') is not None and i.find('name').get('value')) or '') for i in found.findall('item') if str(i.get('id')).isdigit()), key=lambda r: (lookup.words(r[1]) != exact, len(r[1])))[:12]
    if not rows: return []
    out = []; value = lambda item, tag: (item.find(tag).get('value') if item.find(tag) is not None else '') or ''
    for item in tree(ask('https://boardgamegeek.com/xmlapi2/thing?id=' + ','.join(r[0] for r in rows), 'bgg', key=key)).findall('item'):
        name = next((n.get('value') for n in item.findall('name') if n.get('type') == 'primary'), ''); links = lambda kind: some(l.get('value') for l in item.findall('link') if l.get('type') == kind)
        low, high, by, year = value(item, 'minplayers'), value(item, 'maxplayers'), links('boardgamedesigner'), value(item, 'yearpublished')
        out.append(row(item.get('id'), name, ' · '.join(filter(None, (year, by))), {'creator': by, 'year': year if year != '0' else '', 'genre': links('boardgamecategory'), 'players': low if low == high else f'{low}-{high}', 'minutes': value(item, 'playingtime').strip('0') and value(item, 'playingtime')},
                       (item.findtext('image') or '').strip(), (item.findtext('thumbnail') or '').strip()))
    order = [r[0] for r in rows]; return sorted(out, key=lambda r: order.index(r['id']))


def wikipedia(q, hint):
    out = []
    for page in lookup.pages('own', q, pictures=True, hint=hint)[:12]:
        small, full = page.get('thumbnail') or {}, page.get('original') or {}; url = str(full.get('source') or '').split('?')[0]
        if url.lower().endswith('.svg') or (full.get('width') or 0) > 2000: url = str(small.get('source') or '').split('?')[0]
        about = str(page.get('description') or ''); out.append(row(page['pageprops']['wikibase_item'], lookup.bare(str(page.get('title', ''))), about, {'year': m.group() if (m := re.search(r'\b(?:1[5-9]|20)\d\d\b', about)) else ''}, url, str(small.get('source') or '').split('?')[0]))
    return out


FINDERS = {'musicbrainz': musicbrainz, 'openlibrary': openlibrary, 'anime': anilist, 'manga': lambda q, key: anilist(q, key, 'MANGA'), 'tvmaze': tvmaze, 'tmdb': tmdb, 'bgg': bgg}


def find(source, q, key='', hint=''):
    q = line(q, 150)
    if not q: raise ValueError('Enter a title first.')
    if source in KEYED and not key: raise ValueError(f'Add your free key for {SOURCES[source][0]} first.')
    if source == 'wikipedia': return wikipedia(q, hint)
    if source in services.ALL: return services.find(services.ALL[source], q, key)
    if source not in FINDERS: raise ValueError('This library has nowhere to look things up. Choose a place in its settings.')
    return [r for r in FINDERS[source](q, key) if r['title']]


# Who made it, on Wikidata: author, director, composer, performer, designer, developer, creator, presenter.
MAKERS = ('P50', 'P57', 'P175', 'P287', 'P178', 'P170', 'P86', 'P371', 'P123')


def facts(item):
    """More about one Wikipedia hit, for the fields it can answer."""
    if not re.fullmatch(r'Q\d{1,12}', str(item)): raise ValueError('Choose one from the list.')
    claims = ((lookup.get(lookup.WIKIDATA, {'action': 'wbgetentities', 'ids': item, 'props': 'claims'}).get('entities') or {}).get(item) or {}).get('claims') or {}
    makers = next((ids for p in MAKERS if (ids := lookup.ids(claims, p, 3))), []); genres = lookup.ids(claims, 'P136', 3); names = lookup.labels(dict.fromkeys([*makers, *genres])) if makers or genres else {}
    when = next((v for p in ('P577', 'P571', 'P580') for c in claims.get(p) or [] if (v := str((((c.get('mainsnak') or {}).get('datavalue') or {}).get('value') or {}).get('time') or '')[1:5]).isdigit()), '')
    return {k: v for k, v in {'creator': some(names.get(i) for i in makers), 'genre': some((names.get(i) or '').capitalize() for i in genres), 'year': when}.items() if v}


# What a place can tell, what it's called in the settings, and how people tend to name a field for it. Most particular first.
DETAILS = {'set_number': ('Set number', r'\bset\s*(?:number|no\b|nr\b|#)'), 'players': ('Players', r'\bplayers?\b'), 'minutes': ('Playing time', r'playing time|\bminutes\b'),
           'year': ('Year', r'\byear\b|\breleased?\b|came out|first published'), 'length': ('How much there is of it', r'\b(?:pieces|parts|bricks|pages|tracks|songs|episodes|chapters)\b|how (?:much|long|many pieces)'),
           'genre': ('Genre or theme', r'\bgenres?\b|\bthemes?\b|\btopic\b|\bcategory\b'), 'creator': ('Who made it', r'\b(?:designers?|authors?|writers?|artists?|bands?|composers?|studio|developers?|directors?|creators?|hosts?|makers?)\b|made by')}


def filled_from(field):
    """Which detail goes into a field of somebody's own: what they chose, or what its name says. '' is nothing."""
    chosen = field.get('from')
    if chosen: return '' if chosen == 'none' else chosen
    return next((k for k, (_, words) in DETAILS.items() if re.search(words, field['label'], re.I)), '')


def holds(field, value):
    """A field for numbers can't hold words, and a date isn't a year."""
    return field['kind'] in ('text', 'textarea') or field['kind'] == 'number' and bool(re.fullmatch(r'\d{1,9}(?:\.\d{1,2})?', str(value)))


def fitted(lib, attrs):
    """What a source found, under this library's own fields: the usual ones by their own key, and somebody's own by what they're for. One detail fills one field."""
    out, used = {k: v for k, v in attrs.items() if k in lib['fields']}, set()
    for own in (True, False):  # what was chosen goes first
        for e in lib['extra']:
            if bool(e.get('from')) != own or e['key'] in out or not (k := filled_from(e)) or k in used or k in out or not attrs.get(k) or not holds(e, attrs[k]): continue
            out[e['key']] = attrs[k]; used.add(k)
    for key in (services.ALL.get(lib['source']) or {}).get('extra', {}):
        if key not in used and attrs.get(key) and (field := field_for(lib, key)) and field not in out and not next(e for e in lib['extra'] if e['key'] == field).get('from'): out[field] = attrs[key]
    return out


def field_for(lib, key):
    """The field of this library that holds one of the extra boxes of its service, or ''."""
    names = (services.ALL.get(lib['source']) or {}).get('extra', {}).get(key) or (); return next((e['key'] for e in lib['extra'] if any(n in e['label'].lower() for n in names)), '')


def same_by(lib):
    """The field that tells whether you have something already, when a name isn't enough: there are several Millennium Falcons."""
    return field_for(lib, (services.ALL.get(lib['source']) or {}).get('same') or '')
