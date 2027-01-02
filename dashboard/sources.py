"""Where details and artwork come from, for each library, in the order somebody likes. Left alone, everything is as it always was.

Details start with the article that was picked. Another service only adds to it when it surely has the same thing: the same title, and the same year
where both say one. The first on the list wins, box by box.
"""
import json, re, urllib.error, urllib.request
from urllib.parse import quote, urlencode

import artwork, gametime, lookup

CHOICES = {'games': {'details': ('wikipedia', 'igdb'), 'covers': ('steamgriddb', 'wikipedia', 'igdb')}, 'movies': {'details': ('wikipedia', 'tmdb'), 'covers': ('wikipedia', 'tmdb')},
           'shows': {'details': ('wikipedia', 'tmdb'), 'covers': ('tvmaze', 'wikipedia', 'tmdb')}, 'books': {'details': ('wikipedia', 'openlibrary', 'googlebooks'), 'covers': ('openlibrary', 'wikipedia', 'googlebooks')}}
USUAL = {k: {'details': ('wikipedia',), 'covers': artwork.SOURCES[k]} for k in CHOICES}
NAMES = {**artwork.NAMES, 'igdb': 'IGDB', 'googlebooks': 'Google Books'}
GOOGLE = 'https://www.googleapis.com/books/v1/volumes'
chosen = {}  # app.py keeps this the same as what is stored


def ready(source): return gametime.ready() if source == 'igdb' else source not in artwork.KEYED or bool(artwork.key_for(source))
def order(kind, what): return tuple((chosen.get(kind) or {}).get(what) or USUAL[kind][what])
def mine(kind, what): return bool((chosen.get(kind) or {}).get(what))


def places(kind, shape='cover'):
    """Where covers are looked for. What needs a key that isn't there is still shown, so that it can be added, except for IGDB: that has a box of its own."""
    if shape != 'cover': return artwork.WALLPAPERS[kind]
    return tuple(s for s in order(kind, 'covers') if s != 'igdb' or ready('igdb'))


def set_order(kind, what, names):
    if kind not in CHOICES or what not in ('details', 'covers') or not isinstance(names, list) or any(n not in CHOICES[kind][what] for n in names) or len(set(names)) != len(names): raise ValueError('That isn’t one of the choices.')
    if not names: raise ValueError('Keep at least one switched on.')
    now = {k: dict(v) for k, v in chosen.items()}; now.setdefault(kind, {})[what] = list(names)
    if tuple(names) == USUAL[kind][what]: now[kind].pop(what)
    chosen.clear(); chosen.update({k: v for k, v in now.items() if v}); return chosen


def state():
    return {kind: {what: {'on': list(order(kind, what)), 'all': [{'id': s, 'name': 'Wikipedia and Wikidata' if s == 'wikipedia' and what == 'details' else NAMES[s], 'ready': ready(s)} for s in CHOICES[kind][what]], 'mine': mine(kind, what)} for what in ('details', 'covers')} for kind in CHOICES}


# ------------------------------------------------ asking them
def google(term, n=10):
    try:
        with urllib.request.urlopen(urllib.request.Request(GOOGLE + '?' + urlencode({'q': term, 'maxResults': n, 'printType': 'books'}), headers={'User-Agent': artwork.AGENT}), timeout=15) as r: rows = json.loads(r.read(3_000_000)).get('items')
    except urllib.error.HTTPError as e: raise ValueError('Google Books is limiting requests. Wait a minute and try again.' if e.code in (403, 429) else 'Google Books can’t be reached right now.') from None
    except (OSError, ValueError, AttributeError): raise ValueError('Google Books can’t be reached right now.') from None
    return [x['volumeInfo'] for x in rows or [] if isinstance(x, dict) and isinstance(x.get('volumeInfo'), dict)]


def images(source, kind, term):
    """[{'url', 'thumb', 'name', 'author'}] for the two that answer with the pictures straight away."""
    out = []
    if source == 'igdb':
        q = re.sub(r'["\\;]', ' ', term)[:150].strip()
        for g in gametime.ask('games', f'search "{q}"; fields name,first_release_date,cover.image_id; limit 12;'):
            pic = str((g.get('cover') or {}).get('image_id') or '') if isinstance(g.get('cover'), dict) else ''
            if re.fullmatch(r'[a-z0-9]{4,30}', pic): out.append({'url': f'https://images.igdb.com/igdb/image/upload/t_cover_big_2x/{pic}.jpg', 'thumb': f'https://images.igdb.com/igdb/image/upload/t_cover_big/{pic}.jpg', 'name': str(g.get('name'))[:150], 'author': ''})
    else:
        for b in google('intitle:' + term):
            pic = str((b.get('imageLinks') or {}).get('thumbnail') or '').replace('http://', 'https://', 1).replace('&edge=curl', '')
            if pic: out.append({'url': pic, 'thumb': pic, 'name': ', '.join(filter(None, [str(b.get('title') or ''), *(str(a) for a in (b.get('authors') or [])[:1])]))[:150], 'author': '', 'small': True})
    return [i for i in out if artwork.allowed(i['url']) and artwork.allowed(i['thumb'])]


def same(title, year, rows):
    """The one that surely is it, or None."""
    want = gametime.plain(title); hits = [r for r in rows if gametime.plain(r.get('title')) == want and (not year or not r.get('year') or abs(int(year) - int(r['year'])) <= 1)]
    return hits[0] if len(hits) == 1 or hits and (year and hits[0].get('year') == int(year)) else None


def names(rows, key='name', most=3): return ', '.join(dict.fromkeys(str(r[key]).strip() for r in rows or [] if isinstance(r, dict) and r.get(key)))[:300] if most is None else ', '.join(list(dict.fromkeys(str(r[key]).strip() for r in rows or [] if isinstance(r, dict) and r.get(key)))[:most])[:300]


def ask(source, kind, title, year=''):
    """{field: value} from one service, or {} when it doesn't surely have it."""
    year = str(year or '')[:4]; year = year if year.isdigit() else ''
    if source == 'tmdb':
        key = artwork.key_for('tmdb'); what = 'movie' if kind == 'movies' else 'tv'; rows = [{'id': r['id'], 'title': r.get('title') or r.get('name'), 'year': artwork.year_of(r.get('release_date') or r.get('first_air_date'))} for r in artwork.call('tmdb', '/search/' + what, {'query': title, 'include_adult': 'false'}, key).get('results') or [] if isinstance(r, dict) and type(r.get('id')) is int]
        hit = same(title, year, rows)
        if not hit: return {}
        d = artwork.call('tmdb', f'/{what}/{hit["id"]}', {'append_to_response': 'credits'}, key); out = {'genre': names(d.get('genres')), 'year': str(hit['year'] or '')}
        if kind == 'movies': out |= {'creator': names([c for c in (d.get('credits') or {}).get('crew') or [] if isinstance(c, dict) and c.get('job') == 'Director'], most=2), 'length': lookup.hours(d['runtime']) if type(d.get('runtime')) is int and d['runtime'] > 0 else '', 'series': re.sub(r'\s+Collection$', '', str((d.get('belongs_to_collection') or {}).get('name') or '')), 'released': str(d.get('release_date') or '')}
        else: out['creator'] = names(d.get('networks'), most=1)
        return {k: v for k, v in out.items() if v}
    if source == 'igdb':
        q = re.sub(r'["\\;]', ' ', title)[:150].strip(); rows = gametime.ask('games', f'search "{q}"; fields name,first_release_date,genres.name,franchises.name,involved_companies.developer,involved_companies.company.name; limit 15;'); when = lambda r: r.get('first_release_date') if type(r.get('first_release_date')) is int else None
        from datetime import datetime, timedelta
        day = lambda r: (datetime(1970, 1, 1) + timedelta(seconds=when(r))) if when(r) is not None else None
        hit = same(title, year, [{'title': r.get('name'), 'year': day(r).year if day(r) else None, 'row': r} for r in rows])
        if not hit: return {}
        r = hit['row']; made = [c['company'] for c in r.get('involved_companies') or [] if isinstance(c, dict) and c.get('developer') and isinstance(c.get('company'), dict)]
        return {k: v for k, v in {'genre': names(r.get('genres')), 'creator': names(made, most=2), 'series': names(r.get('franchises'), most=1), 'year': str(hit['year'] or ''), 'released': f'{day(r):%Y-%m-%d}' if day(r) else ''}.items() if v}
    if source == 'openlibrary':
        rows = [{'title': b.get('title'), 'year': b.get('first_publish_year') if type(b.get('first_publish_year')) is int else None, 'row': b} for b in artwork.call('openlibrary', '/search.json', {'q': title, 'limit': 15, 'fields': 'title,author_name,first_publish_year,number_of_pages_median'}).get('docs') or [] if isinstance(b, dict)]
        hit = same(title, year, rows)
        return {k: v for k, v in {'creator': ', '.join(str(a) for a in (hit['row'].get('author_name') or [])[:2]), 'year': str(hit['year'] or ''), 'length': str(hit['row'].get('number_of_pages_median') or '')}.items() if v} if hit else {}
    if source == 'googlebooks':
        rows = [{'title': b.get('title'), 'year': artwork.year_of(b.get('publishedDate')), 'row': b} for b in google('intitle:' + title)]; want = gametime.plain(title); hit = next((r for r in rows if gametime.plain(r['title']) == want and r['row'].get('authors')), None)  # every edition is there, so the year says nothing
        return {k: v for k, v in {'creator': ', '.join(str(a) for a in hit['row']['authors'][:2]), 'genre': ', '.join(str(c) for c in (hit['row'].get('categories') or [])[:2]), 'length': str(hit['row'].get('pageCount') or '')}.items() if v} if hit else {}
    return {}


def add_to(kind, title, found):
    """found, as lookup.details gives it, with what the chosen services say. One that's down is left out."""
    if kind not in CHOICES or not mine(kind, 'details'): return found
    attrs, out, released = found.get('attrs') or {}, {}, found.get('released'); late = {}
    for source in order(kind, 'details'):
        if source == 'wikipedia': got = attrs
        elif not ready(source): continue
        else:
            try: got = ask(source, kind, lookup.bare(title), attrs.get('year', ''))
            except ValueError: continue
            late = late or ({'day': got['released']} if got.get('released') and not out.get('year') else {}); got = {k: v for k, v in got.items() if k != 'released'}
            if kind == 'shows': got.pop('length', None)
        for k, v in got.items(): out.setdefault(k, v)
    if 'links' in attrs: out.setdefault('links', attrs['links'])
    if 'wikipedia' not in order(kind, 'details') and kind == 'shows' and attrs.get('length'): out.setdefault('length', attrs['length'])
    if late and isinstance(released, dict) and kind != 'shows' and re.fullmatch(r'\d{4}-\d\d-\d\d', late['day']): found = {**found, 'released': {'first': late['day'], 'last': late['day']}}
    return {**found, 'attrs': {k: v[:300] for k, v in out.items() if v}}
