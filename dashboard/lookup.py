"""Fills in an entry from Wikipedia.

Search uses Wikipedia's own API; most facts come from Wikidata, the structured database behind it, and
missing running times from the article's fact box. Episode lists and season lengths come from TVmaze.
Nothing is sent except the title the person typed.
"""
import json, re, time, unicodedata, urllib.error, urllib.request
from datetime import date
from urllib.parse import quote, urlencode

WIKIPEDIA, WIKIDATA = 'https://en.wikipedia.org/w/api.php', 'https://www.wikidata.org/w/api.php'
TVMAZE = 'https://api.tvmaze.com'
AGENT = 'YourMediaDashboard/1.6 (self-hosted personal library; one lookup per click)'
HINT = {'games': 'video game', 'books': 'book', 'movies': 'film', 'shows': 'television series'}
FITS = {'games': r'video game|computer game', 'books': r'\b(novel|novella|book|memoir|short stor|manga|comic|poem|play|trilogy|autobiograph|non-fiction|graphic)', 'movies': r'\b(film|movie|documentary)', 'shows': r'\b(tv|television|series|sitcom|miniseries|anime|drama|show)\b'}
# Which Wikidata properties answer each field, best first.
CREATOR = {'games': ('P178', 'P123'), 'books': ('P50',), 'movies': ('P57',), 'shows': ('P449', 'P750')}
MINUTES = {'Q7727': 1, 'Q25235': 60, 'Q11574': 1 / 60}


class Busy(ValueError):
    """Asked too much. wait: how many seconds Wikipedia wants to be left alone."""
    wait = 0


def get(address, params):
    request = urllib.request.Request(address + '?' + urlencode({**params, 'format': 'json', 'formatversion': 2}), headers={'User-Agent': AGENT, 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=15) as reply: data = json.loads(reply.read(12 * 1024 * 1024))
    except urllib.error.HTTPError as error:
        if error.code == 429:
            busy = Busy('Wikipedia is busy. Wait a minute and try again.'); after = str(error.headers.get('Retry-After') or ''); busy.wait = int(after) if after.isdigit() else 0; raise busy
        raise ValueError(f'Wikipedia returned an error ({error.code}). Try again later.')
    except (OSError, ValueError): raise ValueError('Could not reach Wikipedia from this PC. Check its internet connection.')
    if not isinstance(data, dict) or 'error' in data: raise ValueError('Wikipedia could not complete that search.')
    return data


def words(text):
    text = unicodedata.normalize('NFKD', str(text)).lower()
    return set(re.findall(r'\w+', ''.join(c for c in text if not unicodedata.combining(c)))) - {'the', 'a', 'an', 'of', 'and'}


def bare(title): return re.sub(r'\s*\([^()]*\)\s*$', '', title)


def pages(kind, title, pictures=False, hint=''):
    """Wikipedia articles that fit, best first. hint: what sort of thing it is, for a library somebody made themselves."""
    title = ' '.join(str(title or '').split())[:150]
    if not title: raise ValueError('Enter a title first.')
    if kind not in HINT and kind != 'own': raise ValueError('Unknown library')
    fits = FITS.get(kind) or '|'.join(rf'\b{re.escape(w)}' for w in words(hint)) or r'(?!)'
    data = get(WIKIPEDIA, {'action': 'query', 'generator': 'search', 'gsrsearch': f'{title} {HINT.get(kind, hint)}'.strip(), 'gsrlimit': 14, 'prop': 'pageprops|description' + ('|pageimages' if pictures else ''), 'ppprop': 'wikibase_item',
        **({'piprop': 'thumbnail|original', 'pithumbsize': 600, 'pilimit': 50, 'pilicense': 'any'} if pictures else {})})
    asked, found = words(title), []
    for page in data.get('query', {}).get('pages', []):
        item = page.get('pageprops', {}).get('wikibase_item', '')
        if not re.fullmatch(r'Q\d{1,12}', item): continue
        name, about = str(page.get('title', '')), str(page.get('description') or '')
        have = words(bare(name)); shared = len(asked & have)
        score = 4 * shared / max(len(asked), 1) + shared / max(len(have), 1) + 2.5 * bool(re.search(fits, f'{about} {name}', re.I)) - .05 * page.get('index', 14)
        if re.search(r'\b(franchise|soundtrack|list of|character|characters|disambiguation|series by|video game series|book series|film series)\b', f'{about} {name}', re.I) and kind != 'shows': score -= 1.5
        if shared: found.append((score, page))
    return [page for _, page in sorted(found, key=lambda f: -f[0])]


def steam_item(appid):
    """The Wikidata entry that lists this Steam game number, or None. A number can't be mistaken for another game the way a title can."""
    rows = get(WIKIDATA, {'action': 'query', 'list': 'search', 'srsearch': f'haswbstatement:P1733={int(appid)}', 'srlimit': 2}).get('query', {}).get('search', [])
    names = [str(r.get('title', '')) for r in rows if isinstance(r, dict)]
    return names[0] if len(names) == 1 and re.fullmatch(r'Q\d{1,12}', names[0]) else None


def calmly(address, params, pause=1):
    """For work in the background: a breath before each request, and patience when Wikipedia is busy."""
    for turn in range(4):
        time.sleep(pause)
        try: return get(address, params)
        except Busy as busy:
            if turn == 3: raise
            time.sleep(min(90, max(busy.wait, 8 * 2 ** turn)) * min(pause, 1))


def steam_batch(appids, pause=1):
    """Wikidata's entries for many Steam games in a few requests: {'items': {appid: entry or None}, 'entities': …, 'names': …}, for details() to use.

    Raises ValueError when Wikipedia can't be reached. Returns None when the answer can't be trusted, so each is asked on its own.
    """
    appids = list(dict.fromkeys(int(a) for a in appids)); listed, entities, names = [], {}, {}
    for start in range(0, len(appids), 16):   # a search may be 300 characters long
        rows = calmly(WIKIDATA, {'action': 'query', 'list': 'search', 'srsearch': 'haswbstatement:' + '|'.join(f'P1733={a}' for a in appids[start:start + 16]), 'srlimit': 50}, pause).get('query', {}).get('search', [])
        listed += [t for r in rows if isinstance(r, dict) and re.fullmatch(r'Q\d{1,12}', t := str(r.get('title', '')))]
    if len(appids) > 4 and not listed: return None
    for start in range(0, len(listed), 50): entities.update(calmly(WIKIDATA, {'action': 'wbgetentities', 'ids': '|'.join(listed[start:start + 50]), 'props': 'claims|sitelinks', 'sitefilter': 'enwiki'}, pause).get('entities', {}))
    owners, wanted = {}, []
    for item, entity in entities.items():
        claims = entity.get('claims') or {}
        for claim in claims.get('P1733') or []:
            number = str(((claim.get('mainsnak') or {}).get('datavalue') or {}).get('value', ''))
            if number.isdigit() and item not in owners.setdefault(int(number), []): owners[int(number)].append(item)
        wanted += [i for prop, limit in (*((p, 2) for p in CREATOR['games']), ('P136', 3), ('P179', 1), ('P400', 20)) for i in ids(claims, prop, limit)]
    names.update(labels(dict.fromkeys(wanted), lambda a, p: calmly(a, p, pause)))
    return {'items': {a: owners[a][0] if len(owners.get(a, [])) == 1 else None for a in appids}, 'entities': entities, 'names': names}


def labels(wanted, ask=None):
    wanted, names = list(wanted), {}
    for start in range(0, len(wanted), 50):
        for key, value in (ask or get)(WIKIDATA, {'action': 'wbgetentities', 'ids': '|'.join(wanted[start:start + 50]), 'props': 'labels', 'languages': 'en|mul'}).get('entities', {}).items():
            found = value.get('labels') or {}; names[key] = (found.get('en') or found.get('mul') or {}).get('value', '')
    return names


def search(kind, title):
    return [{'id': p['pageprops']['wikibase_item'], 'title': str(p.get('title', '')), 'about': str(p.get('description') or '')[:140]} for p in pages(kind, title)[:6]]


def fact_box(page):
    """The article's infobox as {name: text}, for the few facts Wikidata often lacks."""
    rows = get(WIKIPEDIA, {'action': 'query', 'titles': page, 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main', 'rvsection': 0}).get('query', {}).get('pages', [])
    try: text = rows[0]['revisions'][0]['slots']['main']['content']
    except (IndexError, KeyError, TypeError): return {}
    text = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>', '', text, flags=re.S)
    return {k.strip().lower(): v.strip() for k, v in re.findall(r'^\s*\|\s*([\w ]+?)\s*=\s*(.*)$', text, re.M)}


def minutes_in(text):
    """'169 minutes', '59–71 minutes', '{{Duration|h=2|m=49}}' or '2 hours 49 minutes'. A range counts as its middle."""
    text = str(text or '').replace('&nbsp;', ' ').replace('&ndash;', '–').lower()
    if m := re.search(r'\{\{\s*duration\s*\|([^}]*)', text):
        parts = dict(re.findall(r'\b([hms])\s*=\s*(\d+)', m.group(1))); total = int(parts.get('h', 0)) * 60 + int(parts.get('m', 0))
        return total or None
    if m := re.search(r'(\d+)\s*(?:hours?|hrs?|h)\b\D{0,6}(?:(\d+)\s*(?:minutes?|mins?|m)\b)?', text): return int(m.group(1)) * 60 + int(m.group(2) or 0)
    if m := re.search(r'(\d+)(?:\s*[–-]\s*(\d+))?\s*(?:minutes?|mins?)\b', text): return (int(m.group(1)) + int(m.group(2) or m.group(1))) / 2
    return None


def hours(minutes): return f'{minutes / 60:.2f}'.rstrip('0').rstrip('.')


def tv_get(path):
    request = urllib.request.Request(TVMAZE + path, headers={'User-Agent': AGENT, 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=15) as reply: return json.loads(reply.read(12 * 1024 * 1024))
    except (OSError, ValueError): return None  # an extra: the entry is still filled in without it


def seasons(maze, imdb, title):
    """[{number, year, episodes, hours}] for a show, counting only episodes that have been shown."""
    show = None
    if re.fullmatch(r'\d{1,9}', maze): show = {'id': int(maze)}
    elif re.fullmatch(r'tt\d{5,10}', imdb): show = tv_get('/lookup/shows?' + urlencode({'imdb': imdb}))
    if not isinstance(show, dict):
        # By name only when the name is the same one, so another show's numbers never slip in.
        show = tv_get('/singlesearch/shows?' + urlencode({'q': title}))
        if not isinstance(show, dict) or words(show.get('name', '')) != words(title): return []
    if type(show.get('id')) is not int: return []
    return season_rows(tv_get(f'/shows/{show["id"]}/episodes'))


def season_rows(episodes):
    found, today = {}, date.today().isoformat()
    for e in episodes or []:
        if not isinstance(e, dict) or type(e.get('season')) is not int or not str(e.get('airdate') or '') or str(e['airdate']) > today: continue
        row = found.setdefault(e['season'], {'number': e['season'], 'year': str(e['airdate'])[:4], 'episodes': 0, 'timed': 0, 'minutes': 0, 'first': str(e['airdate']), 'last': str(e['airdate'])})
        row['episodes'] += 1; row['first'] = min(row['first'], str(e['airdate'])); row['last'] = max(row['last'], str(e['airdate']))
        if type(e.get('runtime')) in (int, float) and e['runtime'] > 0: row['timed'] += 1; row['minutes'] += e['runtime']
    out = []
    for number in sorted(found):
        row = found[number]
        # A few episodes without a running time count as average ones.
        total = row['minutes'] / row['timed'] * row['episodes'] if row['timed'] * 2 >= row['episodes'] and row['timed'] else 0
        out.append({'number': number, 'year': row['year'], 'episodes': row['episodes'], 'hours': hours(total) if total else '', 'first': row['first'], 'last': row['last']})
    return out


def best(claims, prop):
    """Values of a property, preferred ones only when there are any; retracted ones never."""
    rows = [c for c in (claims.get(prop) or []) if c.get('rank') != 'deprecated' and c.get('mainsnak', {}).get('snaktype') == 'value']
    rows = [c for c in rows if c.get('rank') == 'preferred'] or rows
    return [(c['mainsnak']['datavalue']['value'], c.get('qualifiers') or {}) for c in rows if 'datavalue' in c['mainsnak']]


def ids(claims, prop, limit): return [v['id'] for v, _ in best(claims, prop) if isinstance(v, dict) and re.fullmatch(r'Q\d+', str(v.get('id', '')))][:limit]


def years(claims, prop): return [int(m.group(1)) for v, _ in best(claims, prop) if isinstance(v, dict) and (m := re.match(r'\+(\d{4})-', str(v.get('time', '')))) and v.get('precision', 0) >= 9]


def days(claims, prop):
    """Dates of a property as precisely as they are known: 2014-11-05, 2014-11 or 2014."""
    out = []
    for v, _ in best(claims, prop):
        m = re.match(r'\+(\d{4})-(\d\d)-(\d\d)', str(v.get('time', ''))) if isinstance(v, dict) else None
        if m and v.get('precision', 0) >= 9: out.append('-'.join(m.groups()[:{9: 1, 10: 2}.get(v['precision'], 3)]))
    return out


def amount(value):
    try: return float(value['amount']), str(value.get('unit', '')).rsplit('/', 1)[-1]
    except (KeyError, TypeError, ValueError): return None, ''


def details(kind, item, title='', ready=None):
    """{'attrs': …, 'platforms': […]} ready for the entry form. Only what Wikidata really states."""
    if kind not in HINT or not re.fullmatch(r'Q\d{1,12}', str(item)): raise ValueError('Unknown entry')
    entity = ready['entities'].get(item, {}) if ready else get(WIKIDATA, {'action': 'wbgetentities', 'ids': item, 'props': 'claims|sitelinks', 'sitefilter': 'enwiki'}).get('entities', {}).get(item, {})
    claims = entity.get('claims') or {}
    creator = next((found for prop in CREATOR[kind] if (found := ids(claims, prop, 2))), [])
    genre, series, platforms = ids(claims, 'P136', 3), ids(claims, 'P179', 1), ids(claims, 'P400', 20) if kind == 'games' else []
    wanted = list(dict.fromkeys(creator + genre + series + platforms)); names = ready['names'] if ready else labels(wanted)
    named = lambda keys: [names[k] for k in keys if names.get(k)]
    attrs = {'creator': ', '.join(named(creator))}
    tidy = lambda g: re.sub(r'\s+(video game|film|movie|fiction|television series|series)$', '', g) or g
    attrs['genre'] = ', '.join(dict.fromkeys(g[:1].upper() + g[1:] for g in (tidy(g) for g in named(genre))))
    when = years(claims, 'P580') or years(claims, 'P577') if kind == 'shows' else years(claims, 'P577') or years(claims, 'P571')
    if when: attrs['year'] = str(min(when))
    if kind == 'movies':
        minutes = [n * MINUTES[unit] for v, _ in best(claims, 'P2047') for n, unit in [amount(v)] if n and unit in MINUTES]
        if minutes and 1 <= minutes[0] < 2000: attrs['length'] = hours(minutes[0])
    if kind == 'books':
        pages = [n for v, _ in best(claims, 'P1104') for n, _ in [amount(v)] if n and n >= 1]
        if pages: attrs['length'] = str(int(pages[0]))
    if kind != 'games' and series:
        attrs['series'] = ', '.join(named(series))
        for value, extra in best(claims, 'P179'):
            place = next((q['datavalue']['value'] for q in extra.get('P1545', []) if 'datavalue' in q), '')
            if value.get('id') == series[0] and re.fullmatch(r'[\w.\-]{1,8}', str(place)): attrs['series_number'] = str(place)
    page = ((entity.get('sitelinks') or {}).get('enwiki') or {}).get('title', '')
    box = fact_box(page) if page and kind != 'games' and not attrs.get('length') and kind != 'shows' else {}
    if kind == 'movies' and (found := minutes_in(box.get('runtime') or box.get('running time'))) and found < 2000: attrs['length'] = hours(found)
    if kind == 'books' and (m := re.search(r'\b(\d{1,2},\d{3}|\d{2,5})\b', box.get('pages', ''))): attrs['length'] = m.group(1).replace(',', '')
    out = []
    if kind == 'shows':
        text = lambda prop: next((str(v) for v, _ in best(claims, prop) if isinstance(v, str)), '')
        out = seasons(text('P8600'), text('P345'), bare(page or title))
        total = sum(float(s['hours']) for s in out if s['hours']) if out and all(s['hours'] for s in out) else 0
        if not total:
            episodes = next((n for v, _ in best(claims, 'P1113') for n, _ in [amount(v)] if n and n >= 1), None); each = next((n * MINUTES[unit] for v, _ in best(claims, 'P2047') for n, unit in [amount(v)] if n and unit in MINUTES), None)
            if page and not (episodes and each):
                box = fact_box(page); number = re.search(r'\d+', box.get('num_episodes', '').replace(',', ''))
                episodes, each = episodes or (int(number.group()) if number else None), each or minutes_in(box.get('runtime'))
            total = episodes * each / 60 if episodes and each else 0
        if 0 < total < 20000: attrs['length'] = hours(total * 60)
    if kind == 'shows':
        begun, ended = days(claims, 'P580') or days(claims, 'P577'), days(claims, 'P582')
        released = {'first': out[0]['first'] if out else min(begun, default=''), 'last': out[-1]['last'] if out else max(ended, default='')}
    else:
        dates = days(claims, 'P577'); day = min([d for d in dates if len(d) == 10] or dates, default='')
        released = {'first': day, 'last': day}
    if page: attrs['links'] = 'Wikipedia | https://en.wikipedia.org/wiki/' + quote(page.replace(' ', '_'), safe="_-.~()!*',:@")
    return {'title': bare(page or title), 'attrs': {k: v[:300] for k, v in attrs.items() if v}, 'platforms': sorted(named(platforms), key=str.lower), 'seasons': out, 'released': released,
            'steam': [int(v) for v, _ in best(claims, 'P1733') if str(v).isdigit()] if kind == 'games' else []}
