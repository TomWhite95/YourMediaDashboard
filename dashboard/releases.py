"""When something comes out: for the calendar, and only for what is on a waiting list or up next.

Shows come from TVmaze. Films come from TMDB when there is a key for it, because that knows dates per country, and otherwise from
Wikidata, like books and games. Only the title is sent. What is found here is a hint: a date typed by hand always wins.
"""
import re
from datetime import date, timedelta
from urllib.parse import unquote

import artwork, layout, lookup, several

PARTIAL = re.compile(r'\d{4}(-\d\d(-\d\d)?)?')
CINEMA = {1: 'First shown', 2: 'In a few cinemas', 3: 'In cinemas', 4: 'To stream or buy', 5: 'On disc'}


def key(row, attrs, season, country):
    """Changes when a new look is needed: another title, year, season or country."""
    return '|'.join((row['type'], lookup.bare(row['title']).lower(), str(attrs.get('year') or ''), str(season or ''), country))


def article(kind, title, attrs):
    """The Wikidata number that goes with an entry: from its own Wikipedia link, or an article with exactly that name and a year that fits."""
    link = re.search(r'https?://en\.(?:m\.)?wikipedia\.org/wiki/([^\s#?|]+)', str(attrs.get('links') or ''))
    if link:
        rows = lookup.get(lookup.WIKIPEDIA, {'action': 'query', 'titles': unquote(link.group(1)).replace('_', ' '), 'redirects': 1, 'prop': 'pageprops', 'ppprop': 'wikibase_item'}).get('query', {}).get('pages', [])
        found = (rows[0].get('pageprops') or {}).get('wikibase_item', '') if rows else ''
        if re.fullmatch(r'Q\d{1,12}', found): return found
    year = int(attrs['year']) if re.fullmatch(r'(19|20)\d\d', str(attrs.get('year') or '')) else None
    for page in several.articles(kind, title):
        if lookup.words(lookup.bare(str(page.get('title', '')))) != lookup.words(lookup.bare(title)) or not re.search(lookup.FITS[kind], f'{page.get("description") or ""} {page.get("title")}', re.I): continue
        said = re.search(r'\b(19\d\d|20\d\d)\b', f'{page.get("title")} {page.get("description") or ""}')
        if year and said and abs(int(said.group(1)) - year) > 1: continue
        return page['pageprops']['wikibase_item']
    return ''


def wikidata(item, country):
    """The release day in that country if it is known, or else worldwide, or else the first one there is."""
    claims = (lookup.get(lookup.WIKIDATA, {'action': 'wbgetentities', 'ids': item, 'props': 'claims'}).get('entities', {}).get(item, {}) or {}).get('claims') or {}
    here, ranked = layout.COUNTRIES.get(country, ('', ''))[1], []
    for value, extra in lookup.best(claims, 'P577'):
        m = re.match(r'\+(\d{4})-(\d\d)-(\d\d)', str(value.get('time', ''))) if isinstance(value, dict) else None
        if not m or value.get('precision', 0) < 9: continue
        when = '-'.join(m.groups()[:{9: 1, 10: 2}.get(value['precision'], 3)])
        places = [q['datavalue']['value'].get('id') for q in extra.get('P291', []) if isinstance((q.get('datavalue') or {}).get('value'), dict)]
        ranked.append((0 if here and here in places else 1 if 'Q13780930' in places or not places else 2, -len(when), when))
    return [{'date': min(ranked)[2], 'what': 'Out'}] if ranked else []


def film(title, attrs, country, token):
    """Dates from TMDB for one country. None: it doesn't know the film, so somewhere else can be tried."""
    year = str(attrs.get('year') or '')
    rows = artwork.call('tmdb', '/search/movie', {'query': lookup.bare(title), **({'year': year} if re.fullmatch(r'(19|20)\d\d', year) else {})}, token).get('results') or []
    hit = next((r for r in rows if isinstance(r, dict) and type(r.get('id')) is int and lookup.words(lookup.bare(title)) in (lookup.words(r.get('title', '')), lookup.words(r.get('original_title', '')))), None)
    if not hit: return None
    for part in artwork.call('tmdb', f'/movie/{hit["id"]}/release_dates', {}, token).get('results') or []:
        if part.get('iso_3166_1') != country: continue
        first = {}
        for r in part.get('release_dates') or []:
            when = str(r.get('release_date') or '')[:10]
            if r.get('type') in (3, 4, 5) and re.fullmatch(r'\d{4}-\d\d-\d\d', when) and when < first.get(r['type'], '9'): first[r['type']] = when
        if first: return [{'date': when, 'what': CINEMA[kind]} for kind, when in sorted(first.items())]
    when = str(hit.get('release_date') or ''); return [{'date': when, 'what': 'Out'}] if re.fullmatch(r'\d{4}-\d\d-\d\d', when) else []


def show(title, attrs, season):
    """What is announced for a show without a guide: the episodes from a month ago on."""
    linked = re.search(r'tvmaze\.com/shows/(\d{1,9})', str(attrs.get('links') or '')); name = lookup.words(lookup.bare(title))
    if linked: maze = int(linked.group(1))
    else:
        rows = [r['show'] for r in several.tv('/search/shows', {'q': lookup.bare(title)[:150]}).get('rows', []) if isinstance(r, dict) and isinstance(r.get('show'), dict)]
        maze = next((s['id'] for s in rows if type(s.get('id')) is int and lookup.words(s.get('name', '')) == name), None)
        if maze is None: return []
    out, since = [], (date.today() - timedelta(days=31)).isoformat()
    for e in several.tv(f'/shows/{maze}/episodes').get('rows') or []:
        when = str(e.get('airdate') or '') if isinstance(e, dict) else ''
        if type(e.get('season')) is not int or type(e.get('number')) is not int or not re.fullmatch(r'\d{4}-\d\d-\d\d', when) or when < since or season not in (None, e['season']): continue
        out.append({'date': when, 'what': f'Season {e["season"]} starts' if e['number'] == 1 else f'S{e["season"]} E{e["number"]}', 's': e['season'], 'n': e['number'], 'title': str(e.get('name') or '')[:160]})
    return out[:200]


def find(row, attrs, season, country, token=''):
    """Every date found for one entry: [{'date', 'what', …}]. Raises ValueError when a website is busy or can't be reached."""
    kind, title = row['type'], row['title']
    if kind == 'shows': return show(title, attrs, season)
    if kind == 'movies' and token:
        found = film(title, attrs, country or 'US', token)
        if found is not None: return found
    item = article(kind, title, attrs); return wikidata(item, country) if item else []


def settled(events, today=None):
    """Whether there is nothing left to look for: everything has a full date that is well in the past."""
    today = today or date.today(); past = (today - timedelta(days=10)).isoformat()
    return bool(events) and all(len(e['date']) == 10 and e['date'] < past for e in events)
