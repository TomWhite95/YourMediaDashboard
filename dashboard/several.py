"""Adding several at once: a list of titles, or many seasons of a show.

First every line is looked up, so the person sees what was found and picks. Adding is instant. Covers and the remaining facts
come afterwards, one entry at a time, so nobody's website is flooded: always the first cover the usual search would show.
Shows and their seasons come from TVmaze; games, books and films from Wikipedia and the artwork places set up in Settings.
"""
import json, os, re, threading, time
import artwork, gametime, lookup, sources

_TEST = os.environ.get('MEDIA_TV_TEST', '')  # the tests' stand-in for TVmaze and Wikipedia, on this PC only
if _TEST.startswith('http://127.0.0.1:'): lookup.TVMAZE = artwork.TVMAZE = _TEST; lookup.WIKIPEDIA = _TEST + '/wiki'; lookup.WIKIDATA = _TEST + '/wikidata'
MAX_LINES, MAX_ENTRIES, MAX_COVER = 100, 500, 6 * 1024 * 1024
PACE = 0 if _TEST else .55     # TVmaze allows 20 questions in 10 seconds
_lock, _last, _kept = threading.Lock(), [0.0], {}
_LIST = r'\d{1,4}(?:\s*(?:-|–|—|to)\s*\d{1,4})?(?:\s*(?:,|&|and)\s*\d{1,4}(?:\s*(?:-|–|—|to)\s*\d{1,4})?)*'


def tv(path, params=None):
    """An answer from TVmaze, kept for an hour: forty seasons of one show are one question."""
    key = path + '?' + repr(sorted((params or {}).items())); held = _kept.get(key)
    if held and time.time() - held[0] < 3600: return held[1]
    with _lock:
        time.sleep(max(0, _last[0] + PACE - time.monotonic())); _last[0] = time.monotonic()
    data = artwork.call('tvmaze', path, params)
    if len(_kept) > 300: _kept.clear()
    _kept[key] = (time.time(), data); return data


def once(name, ask, *args, **more):
    """Keeps an answer for an hour, so looking again after a busy moment only asks for what is still missing."""
    key = (name, *args); held = _kept.get(key)
    if held and time.time() - held[0] < 3600: return held[1]
    found = ask(*args, **more)
    if len(_kept) > 300: _kept.clear()
    _kept[key] = (time.time(), found); return found


def articles(kind, title): return once('pages', lookup.pages, kind, title, pictures=True)


def numbers(text):
    """'1-3, 7' as [1, 2, 3, 7]."""
    out = set()
    for a, b in re.findall(r'(\d{1,4})(?:\s*(?:-|–|—|to)\s*(\d{1,4}))?', str(text or '')):
        a, b = int(a), int(b or a)
        if b < a: a, b = b, a
        if b - a < 200: out.update(range(a, b + 1))
    return sorted(out)[:MAX_ENTRIES]


def split(line, kind):
    """(title, seasons): seasons is None when nothing was said about them, 'all', or a list of numbers.

    A lone number stays part of the name, since plenty of shows end in one. "Season 2", "S1-4", "1-10" and "1, 3" are seasons.
    """
    line = ' '.join(re.sub(r'^\s*(?:[-*•]|\d{1,3}[.)])\s+', '', str(line or '')).split())[:300]
    if kind != 'shows': return line, None
    if m := re.fullmatch(r'(.+?)[\s,:(–-]+(?:all|every)(?:\s+(?:the\s+)?(?:seasons?|series))?\)?', line, re.I): return m.group(1), 'all'
    if m := re.fullmatch(rf'(.+?)[\s,:(–-]+(?:seasons?|series|s)\s*({_LIST})\)?', line, re.I): return m.group(1), numbers(m.group(2))
    if m := re.fullmatch(rf'(.+?)[\s,:(–]+({_LIST})\)?', line, re.I):
        found = numbers(m.group(2))
        if len(found) > 1 and found[-1] < 100: return m.group(1), found
    return line, None


def text(value, limit=300): return str(value or '')[:limit]
def show_card(show):
    image = show.get('image') if isinstance(show.get('image'), dict) else {}; home = show.get('network') or show.get('webChannel') or {}
    return {'id': str(show['id']), 'title': text(show.get('name')), 'year': text(show.get('premiered'), 4), 'about': text(home.get('name') if isinstance(home, dict) else '', 80), 'thumb': usable(image.get('medium'))}


def usable(url):
    url = str(url or ''); return url if artwork.allowed(url) or _TEST and url.startswith(_TEST) else ''


def seasons(show_id):
    if not re.fullmatch(r'\d{1,9}', str(show_id)): raise ValueError('Unknown show')
    return lookup.season_rows(tv(f'/shows/{show_id}/episodes').get('rows'))


def find(kind, line, with_seasons=True):
    """What one typed line could mean: {'line', 'title', 'wanted', 'hits', 'seasons'}. The first hit is the likeliest."""
    title, wanted = split(line, kind); out = {'line': text(line), 'title': title, 'wanted': wanted, 'hits': [], 'seasons': []}
    if not title: return out
    if kind == 'shows':
        rows = [r['show'] for r in tv('/search/shows', {'q': title[:150]}).get('rows', []) if isinstance(r, dict) and isinstance(r.get('show'), dict) and type(r['show'].get('id')) is int]
        same = [s for s in rows if lookup.words(s.get('name', '')) == lookup.words(title)]
        out['hits'] = [show_card(s) for s in (same + [s for s in rows if s not in same])[:8]]
        if out['hits'] and with_seasons: out['seasons'] = seasons(out['hits'][0]['id'])
        return out
    for page in articles(kind, title)[:6]:
        about = str(page.get('description') or ''); year = re.search(r'\b(1[89]\d\d|20\d\d)\b', about)
        out['hits'].append({'id': page['pageprops']['wikibase_item'], 'title': text(lookup.bare(str(page.get('title', '')))), 'year': year.group(1) if year else '', 'about': about[:120], 'thumb': usable(artwork.picture((page.get('thumbnail') or {}).get('source')))})
    return out


def surely(kind, title):
    """The one thing that has exactly this name, or ''. Two with the same name, such as a remake, aren't sure enough."""
    same = lambda a: re.sub(r'[^\w]+', ' ', str(a).casefold()).strip()
    hits = [h for h in find(kind, title, False)['hits'] if same(h['title']) == same(title)]
    return hits[0]['id'] if len(hits) == 1 else ''


# ---------------------------------------------------------------- afterwards: the first cover, and what is still empty
def fetch(url, source):
    if not usable(url): return None
    try: raw = artwork.download(url, artwork.MAX_IMAGE, source)
    except ValueError as error:
        if 'limiting' in str(error) or 'Could not reach' in str(error): raise
        return None
    good = raw[:3] == b'\xff\xd8\xff' or raw[:8] == b'\x89PNG\r\n\x1a\n' or raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'
    return raw if good and len(raw) <= MAX_COVER else None


def first_of(images, source):
    for image in images:
        for size in ('original', 'medium'):
            if raw := fetch(image.get(size), source): return raw
    return None


def show_cover(show, number):
    """The season's own poster, or else the show's."""
    images = []
    if number is not None: images += [s['image'] for s in tv(f'/shows/{show["id"]}/seasons').get('rows', []) if isinstance(s, dict) and s.get('number') == number and isinstance(s.get('image'), dict)]
    if isinstance(show.get('image'), dict): images.append(show['image'])
    return first_of(images, 'tvmaze')


def the_cover(show, title, number):
    """A season's own picture is always TVmaze's. For a whole show, somebody may have put another place first."""
    return (number is None and sources.mine('shows', 'covers') and first_cover('shows', title, '')) or show_cover(show, number)


def first_cover(kind, title, item):
    """The first cover from the place the artwork search would open with, then from the others."""
    start = artwork.default(kind); places = [start] + [s for s in sources.places(kind) if s != start and sources.ready(s)]
    asked = lookup.words(title)
    for source in places:
        if source in artwork.KEYED and not artwork.key_for(source): continue
        if source == 'wikipedia':
            page = next((p for p in articles(kind, title) if p['pageprops']['wikibase_item'] == item), None)
            if raw := fetch(artwork.picture(((page or {}).get('thumbnail') or {}).get('source')), source): return raw
            continue
        if source in ('igdb', 'googlebooks'):
            hit = next((i for i in sources.images(source, kind, title) if gametime.plain(i['name'].split(',')[0]) == gametime.plain(title)), None)
            if hit and (raw := fetch(hit['url'], source) or fetch(hit['thumb'], source)): return raw
            continue
        found = next((f for f in artwork.search(kind, title, artwork.key_for(source), source)['found'] if len(asked & lookup.words(f['name'])) >= max(1, .6 * len(asked))), None)
        if not found: continue
        for image in artwork.images(kind, found['id'], 'cover', 0, artwork.key_for(source), source)['images'][:3]:
            if raw := fetch(image['url'], source) or fetch(image['thumb'], source): return raw
    return None


def details(kind, item, title):
    """What the article says, and then what the services somebody chose add to it."""
    found = once('details', lookup.details, kind, item, title)
    return once('more-' + json.dumps(sources.chosen.get(kind), sort_keys=True), lambda *_: sources.add_to(kind, title, found), kind, item, title) if kind in sources.CHOICES and sources.mine(kind, 'details') else found


def facts(kind, title, item):
    """What is known about the one that was picked, in the shape of lookup.details. A show comes from TVmaze, with its seasons."""
    if kind != 'shows':
        if not re.fullmatch(r'Q\d{1,12}', item): raise ValueError('Unknown entry')
        return details(kind, item, title)
    found = fill(kind, title, item, has_cover=True)
    if found['again']: raise ValueError(found['again'])
    rows = seasons(item); hours = [float(r['hours']) for r in rows if r['hours']]; attrs = found['attrs']
    if rows and len(hours) == len(rows): attrs['length'] = lookup.hours(sum(hours) * 60)
    return {'title': title, 'attrs': attrs, 'platforms': [], 'seasons': rows, 'steam': [], 'released': {'first': rows[0]['first'] if rows else '', 'last': rows[-1]['last'] if rows else ''}}


def cover(kind, title, item, number=None):
    """The picture's bytes, or None. A busy website is a ValueError, as everywhere."""
    if kind == 'shows': return the_cover(tv(f'/shows/{item}'), title, number) if re.fullmatch(r'\d{1,9}', item) else None
    return first_cover(kind, title, item) if kind in artwork.SOURCES and re.fullmatch(r'Q\d{1,12}', item) else None


def fill(kind, title, item, number=None, has_cover=False):
    """{'attrs', 'cover', 'again'} for one entry. again: a website is busy or can't be reached, so ask later."""
    attrs, cover, again = {}, None, ''
    try:
        if kind == 'shows':
            if not re.fullmatch(r'\d{1,9}', item): return {'attrs': {}, 'cover': None, 'again': ''}
            show = tv(f'/shows/{item}'); home = show.get('network') or show.get('webChannel') or {}
            attrs = {'creator': text(home.get('name') if isinstance(home, dict) else ''), 'genre': ', '.join(text(g, 40) for g in show.get('genres') or [] if isinstance(g, str))[:300], 'links': f'TVmaze | https://www.tvmaze.com/shows/{item}'}
            if number is None: attrs['year'] = text(show.get('premiered'), 4)
            attrs = sources.add_to(kind, title, {'attrs': attrs})['attrs'] if number is None else attrs
            if not has_cover: cover = the_cover(show, title, number)
        elif re.fullmatch(r'Q\d{1,12}', item):
            attrs = details(kind, item, title)['attrs']
            if not has_cover: cover = first_cover(kind, title, item)
    except ValueError as error:
        again = str(error) if re.search('limiting|busy|reach', str(error)) else ''
    return {'attrs': {k: v for k, v in attrs.items() if v}, 'cover': cover, 'again': again}
