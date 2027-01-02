"""Cover and wallpaper search through official APIs.

  games            SteamGridDB (the person's own free key), Wikipedia
  films            Wikipedia, TMDB (the person's own free key)
  shows            TVmaze, Wikipedia, TMDB (the person's own free key)
  books            Open Library, Wikipedia

Everything except SteamGridDB and TMDB works without a key.

Keys are kept in data/art-config.json. They are never sent back to the browser and are left out
of backups. A chosen picture is saved by the normal entry form, which fits covers to 600 x 900.
"""
import json, os, re, secrets, urllib.error, urllib.request
from datetime import datetime, timedelta
from urllib.parse import quote, urlencode, urlsplit

import covers as frames, lookup, ownlibs, services

ART_CONFIG = None  # set by app.py to a file in the data folder
SGDB, TMDB, BOOKS, TVMAZE = 'https://www.steamgriddb.com/api/v2', 'https://api.themoviedb.org/3', 'https://openlibrary.org', 'https://api.tvmaze.com'
NAMES = {'steamgriddb': 'SteamGridDB', 'tmdb': 'TMDB', 'openlibrary': 'Open Library', 'wikipedia': 'Wikipedia', 'tvmaze': 'TVmaze', 'steam': 'Steam', 'musicbrainz': 'MusicBrainz', 'anime': 'AniList', 'manga': 'AniList', 'bgg': 'BoardGameGeek', 'igdb': 'IGDB', 'googlebooks': 'Google Books', **{k: s['name'] for k, s in services.ALL.items()}}
KEYED = ('steamgriddb', 'tmdb', 'bgg', *(k for k, s in services.ALL.items() if s.get('key')))
SOURCES = {'games': ('steamgriddb', 'wikipedia'), 'movies': ('wikipedia', 'tmdb'), 'shows': ('tvmaze', 'wikipedia', 'tmdb'), 'books': ('openlibrary', 'wikipedia')}
WALLPAPERS = {'games': ('steamgriddb',), 'movies': ('tmdb',), 'shows': ('tvmaze', 'tmdb'), 'books': ()}
# Pictures may only come from these places. Open Library keeps its covers on archive.org.
HOSTS = ('steamgriddb.com', 'image.tmdb.org', 'covers.openlibrary.org', 'archive.org', 'upload.wikimedia.org', 'thumb.wikimedia.org', 'static.tvmaze.com', 'shared.steamstatic.com', 'coverartarchive.org', 's4.anilist.co', 'cf.geekdo-images.com', 'images.igdb.com', 'books.google.com', 'metron.cloud', 'versedb.com', *(h for s in services.ALL.values() for h in s['pictures']))
API_HOSTS = ('steamgriddb.com', 'api.themoviedb.org', 'openlibrary.org', 'api.tvmaze.com')
MAX_IMAGE = 25 * 1024 * 1024
AGENT = 'YourMediaDashboard/1.6 (self-hosted personal library)'


def allowed(url, hosts=None):
    hosts = hosts or HOSTS
    try: u = urlsplit(url); host = (u.hostname or '').lower(); port = u.port
    except ValueError: return False
    return u.scheme == 'https' and port in (None, 443) and not u.username and any(host == h or host.endswith('.' + h) for h in hosts)


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl, HOSTS + API_HOSTS): raise ValueError('That picture site sent an unexpected redirect')
        again = super().redirect_request(req, fp, code, msg, headers, newurl)
        if again and urlsplit(newurl).hostname != urlsplit(req.full_url).hostname: again.headers.pop('Authorization', None)  # a key never leaves its own site
        return again


def download(url, limit, source, headers=None):
    name = NAMES[source]
    request = urllib.request.Request(url, headers={'User-Agent': AGENT, 'Accept': 'application/json' if headers is not None else 'image/*', **(headers or {})})
    try:
        with urllib.request.build_opener(Redirects).open(request, timeout=20) as r: raw = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        if headers and e.code in (401, 403): raise ValueError(f'{name} did not accept the API key. Check it and enter it again.')
        if e.code == 401: raise ValueError(f'{name} did not accept the API key. Check it and enter it again.')
        if e.code == 404: raise ValueError(f'{name} has nothing for that.')
        if e.code == 429: raise ValueError(f'{name} is limiting requests. Wait a minute and try again.')
        raise ValueError(f'{name} returned an error ({e.code}). Try again later.')
    except OSError: raise ValueError(f'Could not reach {name} from this PC. Check its internet connection.')
    if len(raw) > limit: raise ValueError('That picture is too large. Choose another one.')
    return raw


def call(source, path, params=None, key=''):
    """One API request, answered as a dictionary."""
    params, headers = dict(params or {}), {}
    if source == 'steamgriddb': base, headers['Authorization'] = SGDB, 'Bearer ' + key
    elif source == 'tmdb':
        base = TMDB
        # TMDB gives everyone a short "API key" and a long "read access token". Either will do.
        if re.fullmatch(r'[0-9a-f]{32}', key): params['api_key'] = key
        else: headers['Authorization'] = 'Bearer ' + key
    else: base = {'openlibrary': BOOKS, 'tvmaze': TVMAZE}[source]
    raw = download(base + path + ('?' + urlencode(params) if params else ''), (40 if source == 'tvmaze' else 6) * 1024 * 1024, source, headers)   # a soap has thousands of episodes
    try: data = json.loads(raw)
    except ValueError: data = None
    if source == 'tvmaze' and isinstance(data, list): return {'rows': data}
    if not isinstance(data, dict) or source == 'steamgriddb' and not (data.get('success') and isinstance(data.get('data'), list)): raise ValueError(f'{NAMES[source]} sent an unreadable reply. Try again later.')
    return data


# ---------------------------------------------------------------- keys

def config():
    try: value = json.loads(ART_CONFIG.read_text(encoding='utf-8'))
    except (OSError, ValueError): return {}
    return value if isinstance(value, dict) else {}


def key_for(source):
    value = config().get(source + '_key', '')
    return value if isinstance(value, str) else ''


def save_key(source, key, check=True):
    key = key.strip() if isinstance(key, str) else ''
    if source not in KEYED or not re.fullmatch(r'[A-Za-z0-9_.\-]{16,900}', key): raise ValueError(f'That does not look like a {NAMES.get(source, "valid")} API key.')
    if not check: pass
    elif source == 'steamgriddb': call(source, '/search/autocomplete/portal', key=key)
    elif source == 'bgg': ownlibs.find('bgg', 'Catan', key)
    elif source in services.ALL: services.check(services.ALL[source], key)
    else: call(source, '/configuration', key=key)
    write_config({**config(), source + '_key': key})


def remove_key(source): write_config({k: v for k, v in config().items() if k != source + '_key'})


def write_config(value):
    temporary = ART_CONFIG.with_name('art-config.' + secrets.token_hex(6) + '.tmp')
    temporary.write_text(json.dumps(value), encoding='utf-8'); os.replace(temporary, ART_CONFIG)


# ---------------------------------------------------------------- searching

def year_of(text): return int(text[:4]) if re.match(r'\d{4}', str(text or '')) else None
def whole(value): return value if type(value) is int else None


def default(kind, shape='cover'):
    """The place to look first: one with a saved key, otherwise one that needs none."""
    import sources
    names = sources.places(kind, shape)
    if shape == 'cover' and sources.mine(kind, 'covers'): return next((s for s in names if sources.ready(s)), names[0])
    return next((s for s in names if s in KEYED and key_for(s)), None) or next((s for s in names if s not in KEYED), names[0] if names else '')


def picture(url): return str(url or '').split('?')[0]


def search(kind, term, key, source=None):
    source, found = source or SOURCES[kind][0], []
    if source in ('igdb', 'googlebooks'):
        import sources
        return {'found': [], 'images': sources.images(source, kind, term)}
    if source == 'wikipedia':
        # One picture per article, so the articles themselves are the choices.
        out = []
        for page in lookup.pages(kind, term, pictures=True):
            small, full = (page.get('thumbnail') or {}), (page.get('original') or {})
            pick = small if picture(full.get('source')).lower().endswith('.svg') or (whole(full.get('width')) or 0) > 2000 else full
            url = picture(pick.get('source'))
            if url and allowed(url): out.append({'url': url, 'thumb': picture(small.get('source')) or url, 'author': '', 'name': str(page.get('title', ''))[:150], 'small': (whole(pick.get('width')) or 0) < 500})
        return {'found': [], 'images': out[:12]}
    if source == 'tvmaze':
        for r in call('tvmaze', '/search/shows', {'q': term})['rows'][:12]:
            show = r.get('show') if isinstance(r, dict) else None
            if isinstance(show, dict) and whole(show.get('id')) is not None: found.append((str(show['id']), show.get('name'), year_of(show.get('premiered'))))
    elif source == 'steamgriddb':
        for g in call('steamgriddb', '/search/autocomplete/' + quote(term, safe=''), key=key)['data'][:15]:
            if not isinstance(g, dict) or whole(g.get('id')) is None: continue
            released = whole(g.get('release_date'))
            found.append((str(g['id']), g.get('name'), (datetime(1970, 1, 1) + timedelta(seconds=released)).year if released is not None and abs(released) < 10 ** 10 else None))
    elif source == 'tmdb':
        for r in (call('tmdb', '/search/' + ('movie' if kind == 'movies' else 'tv'), {'query': term, 'include_adult': 'false'}, key).get('results') or [])[:15]:
            if isinstance(r, dict) and whole(r.get('id')) is not None: found.append((str(r['id']), r.get('title') or r.get('name'), year_of(r.get('release_date') or r.get('first_air_date'))))
    else:
        for b in (call('openlibrary', '/search.json', {'q': term, 'limit': 15, 'fields': 'key,title,author_name,first_publish_year,cover_i'}).get('docs') or []):
            work = re.fullmatch(r'/works/(OL\d+W)', str(b.get('key', '')))
            if work and whole(b.get('cover_i')) is not None:
                author = (b.get('author_name') or [''])[0]; found.append((work.group(1), f'{b.get("title", "")}{", " + author if author else ""}', whole(b.get('first_publish_year'))))
    return {'found': [{'id': i, 'name': str(n or '')[:300], 'year': y} for i, n, y in found]}


def shape_of(kind): return 'poster'  # app.py puts the person's own choice here; see covers.py


def images(kind, item, shape, page, key, source=None, season=None):
    source, out, more, note = source or SOURCES[kind][0], [], False, ''
    if source == 'tvmaze':
        if not re.fullmatch(r'\d{1,12}', item): raise ValueError('Invalid artwork request')
        if shape == 'cover':
            seasons = [s for s in call('tvmaze', f'/shows/{item}/seasons')['rows'] if isinstance(s, dict) and isinstance(s.get('image'), dict)]
            seasons.sort(key=lambda s: (str(s.get('number')) != str(season), whole(s.get('number')) or 0))
            covers = [(s['image'], f'Season {s.get("number")}') for s in seasons]
        rows = [i for i in call('tvmaze', f'/shows/{item}/images')['rows'] if isinstance(i, dict) and i.get('type') == {'cover': 'poster', 'hero': 'background', 'logo': 'typography'}[shape]]
        rows.sort(key=lambda i: not i.get('main'))
        found = [({size: (value or {}).get('url') for size, value in (i.get('resolutions') or {}).items() if isinstance(value, dict)}, 'Whole show') for i in rows]
        if shape == 'cover': found = covers + found if season else found + covers
        for image, name in found:
            full = image.get('original') or image.get('medium')
            if full: out.append({'url': str(full), 'thumb': str(image.get('medium') or full), 'author': '', 'name': name if shape == 'cover' else ''})
        out, more = out[page * 24:page * 24 + 24], len(out) > (page + 1) * 24
    elif source == 'steamgriddb':
        if not re.fullmatch(r'\d{1,12}', item): raise ValueError('Invalid artwork request')
        params = {'types': 'static', 'nsfw': 'false', 'page': page, **({'dimensions': frames.GRIDS[shape_of(kind)]} if shape == 'cover' else {})}
        place = {'cover': '/grids', 'hero': '/heroes', 'logo': '/logos'}[shape] + '/game/' + item
        data = call('steamgriddb', place, params, key)
        if shape == 'cover' and not data['data'] and shape_of(kind) != 'poster':  # nobody has made one that size: posters, then
            first = whole(data.get('total')) in (0, None) and page == 0; data = call('steamgriddb', place, {**params, 'dimensions': '600x900'}, key); note = 'SteamGridDB has none of this game in your size, so these are 600 × 900.' if first and data['data'] else ''
        for i in data['data']:
            if isinstance(i, dict):
                author = i.get('author') if isinstance(i.get('author'), dict) else {}
                out.append({'url': str(i.get('url', '')), 'thumb': str(i.get('thumb', '')), 'author': str(author.get('name') or '')[:80]})
        total, limit = whole(data.get('total')), whole(data.get('limit'))
        more = bool(total and limit and (page + 1) * limit < total)
    elif source == 'tmdb':
        if not re.fullmatch(r'\d{1,12}', item): raise ValueError('Invalid artwork request')
        data = call('tmdb', f'/{"movie" if kind == "movies" else "tv"}/{item}/images', {'include_image_language': 'en,null'}, key)
        rows = [i for i in data.get({'cover': 'posters', 'hero': 'backdrops', 'logo': 'logos'}[shape]) or [] if isinstance(i, dict) and re.fullmatch(r'/[A-Za-z0-9]+\.(?:jpg|png)', str(i.get('file_path', '')))]
        # Posters with the title on them first; wallpapers without writing first.
        rows.sort(key=lambda i: (i.get('iso_639_1') != 'en') if shape != 'hero' else (i.get('iso_639_1') is not None))
        big, small = ('w600_and_h900_bestv2', 'w220_and_h330_face') if shape == 'cover' else ('w500', 'w300') if shape == 'logo' else ('w1280', 'w300')
        out = [{'url': f'https://image.tmdb.org/t/p/{big}{i["file_path"]}', 'thumb': f'https://image.tmdb.org/t/p/{small}{i["file_path"]}', 'author': ''} for i in rows[page * 24:page * 24 + 24]]
        more = len(rows) > (page + 1) * 24
    else:
        if not re.fullmatch(r'OL\d{1,12}W', item) or shape != 'cover': raise ValueError('Invalid artwork request')
        data = call('openlibrary', f'/works/{item}/editions.json', {'limit': 50, 'offset': page * 50}); covers = []
        if page == 0: covers += [c for c in call('openlibrary', f'/works/{item}.json').get('covers') or []]
        for edition in data.get('entries') or []: covers += (edition.get('covers') or [])[:1] if isinstance(edition, dict) else []
        out = [{'url': f'https://covers.openlibrary.org/b/id/{c}-L.jpg', 'thumb': f'https://covers.openlibrary.org/b/id/{c}-M.jpg', 'author': ''} for c in dict.fromkeys(covers) if whole(c) and c > 0][:36]
        more = (page + 1) * 50 < (whole(data.get('size')) or 0)
    return {'images': [i for i in out if allowed(i['url']) and allowed(i['thumb'])], 'more': more, **({'note': note} if note else {})}


def own_of(kind): return None  # app.py puts the lookup of a library somebody made here; see ownlibs.py


def own_places(lib): return list(dict.fromkeys(s for s in (lib['source'], 'wikipedia') if s != 'none'))


def art_route(app, p, q, method):
    kind = q.get('type', ['games'])[0]; own = own_of(kind)
    if kind not in SOURCES and not own: raise ValueError('Unknown library')
    shape = q.get('shape', ['cover'])[0]
    if p == '/api/art/key' and method in ('POST', 'DELETE') and (asked := q.get('source', [''])[0]) in ownlibs.KEYED and asked not in SOURCES.get(kind, ()):  # for a library of your own, which may not be there yet
        save_key(asked, app.parse_body(10000).get('key', '')) if method == 'POST' else remove_key(asked); app.result({'configured': method == 'POST'}); return
    if own:
        if shape != 'cover': raise ValueError('Invalid artwork request')
        places = own_places(own); source = q.get('source', [''])[0] or next((s for s in places if s not in KEYED or key_for(s)), places[0])
        if source not in places: raise ValueError('Unknown artwork source')
        if p == '/api/art/status' and method == 'GET': app.result({'source': source, 'sources': [{'id': s, 'name': NAMES[s], 'key': s in KEYED, 'configured': s not in KEYED or bool(key_for(s))} for s in places]}); return
        if p == '/api/art/search' and method == 'GET' and source != 'steamgriddb':
            rows = ownlibs.find(source, q.get('q', [''])[0], key_for(source), own['one'])
            app.result({'found': [], 'images': [{'url': r['cover'], 'thumb': r['thumb'], 'author': '', 'name': ' · '.join(filter(None, (r['title'], r['about'])))[:150]} for r in rows if allowed(r['cover']) and allowed(r['thumb'])]}); return
        SOURCES_NOW = places
    else:
        import sources
        SOURCES_NOW = (*SOURCES[kind], *sources.places(kind))
    if shape not in ('cover', 'hero', 'logo') or shape == 'logo' and kind not in ('games', 'shows'): raise ValueError('Invalid artwork request')
    source = q.get('source', [''])[0] or (source if own else default(kind, 'hero' if shape == 'logo' else shape))
    if source not in SOURCES_NOW: raise ValueError('Unknown artwork source')
    key = key_for(source)
    if p == '/api/art/status' and method == 'GET':
        places = sources.places(kind, shape)
        app.result({'source': source, 'sources': [{'id': s, 'name': NAMES[s], 'key': s in KEYED, 'configured': s not in KEYED or bool(key_for(s))} for s in places]}); return
    if p == '/api/art/key' and method == 'DELETE' and source in KEYED: remove_key(source); app.result({'configured': False}); return
    if p == '/api/art/key' and method == 'POST': save_key(source, app.parse_body(10000).get('key', '')); app.result({'configured': True}); return
    if method != 'GET': app.error('Not found', 404); return
    if p == '/api/art/file':
        url = q.get('url', [''])[0]
        if not allowed(url): raise ValueError('Only pictures from the built-in searches can be downloaded here.')
        raw = download(url, MAX_IMAGE, source)
        kinds = ((b'\xff\xd8\xff', 'image/jpeg'), (b'\x89PNG\r\n\x1a\n', 'image/png'))
        ctype = next((c for start, c in kinds if raw.startswith(start)), 'image/webp' if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' else None)
        if not ctype: raise ValueError('That file is not a supported picture.')
        app.send_file(raw, ctype, 'artwork', attachment=False); return
    if source in KEYED and not key: raise ValueError(f'Add your {NAMES[source]} API key first.')
    if p == '/api/art/search':
        term = q.get('q', [''])[0].strip()[:150]
        if not term: raise ValueError('Enter a title to search for.')
        app.result(search(kind, term, key, source)); return
    if p == '/api/art/images':
        page, season = q.get('page', ['0'])[0], q.get('season', [''])[0]
        if not re.fullmatch(r'\d{1,4}', page) or not re.fullmatch(r'\d{0,3}', season) or source in ('wikipedia', 'igdb', 'googlebooks'): raise ValueError('Invalid artwork request')
        app.result(images(kind, q.get('id', [''])[0], shape, int(page), key, source, season)); return
    app.error('Not found', 404)
