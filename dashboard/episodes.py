"""Episode guides for TV: one page with every episode, its date and a short description, to tick off.

Episodes, dates and descriptions come from TVmaze (CC BY-SA 4.0). Descriptions it doesn't have are looked for in Wikipedia's
episode tables. No AI is involved. Every episode keeps TVmaze's own number for good, so a list that is brought up to date
never loses a tick. What a show page says is text to display, nothing more: all of it is cleaned here and escaped in the page.
"""
import html, json, re
from datetime import date, datetime, timedelta

import guides, lookup, several

STATUS = {'Ended': 'Ended', 'Running': 'Running', 'To Be Determined': 'To be decided', 'In Development': 'In development'}
MOST = 3000   # episodes in one guide


def plain(text, limit=420):
    """A description as one plain paragraph, cut at the end of a sentence."""
    text = html.unescape(re.sub(r'<[^>]*>', ' ', str(text or ''))); text = re.sub(r'\s+([.,;:!?])', r'\1', ' '.join(re.sub(r'[\x00-\x1f\x7f]', ' ', text).split()))
    if len(text) <= limit: return text
    cut = text[:limit]; end = max(cut.rfind('. '), cut.rfind('! '), cut.rfind('? '))
    return cut[:end + 1] if end > limit // 3 else cut[:cut.rfind(' ')].rstrip(' ,;:-') + '…'


def day(value): return value if re.fullmatch(r'\d{4}-\d\d-\d\d', str(value or '')) else ''


# ---------------------------------------------------------------- what TVmaze has

def show_of(maze):
    if not re.fullmatch(r'\d{1,9}', str(maze or '')): raise ValueError('Choose a show first.')
    show = several.tv(f'/shows/{maze}')
    if type(show.get('id')) is not int or not show.get('name'): raise ValueError('TVmaze doesn’t know that show.')
    return show


def episodes_of(maze):
    """Every episode and special, in the order they were shown."""
    out, today = [], date.today().isoformat()
    for e in several.tv(f'/shows/{maze}/episodes', {'specials': 1}).get('rows') or []:
        if not isinstance(e, dict) or type(e.get('id')) is not int or type(e.get('season')) is not int: continue
        number = e.get('number') if type(e.get('number')) is int else None; when = day(e.get('airdate'))
        row = {'id': f'tvm-{e["id"]}', 's': e['season'], 'n': number, 'title': plain(e.get('name'), 160) or (f'Episode {number}' if number else 'Special'), 'date': when, 'about': plain(e.get('summary'))}
        if type(e.get('runtime')) in (int, float) and 0 < e['runtime'] < 2000: row['min'] = round(e['runtime'])
        # The exact moment, only where it still matters: so "available" starts when it does, whatever the time zone. Most streaming
        # shows have no time on TVmaze, which then fills in noon where the show is from. That isn't when it's out, so the date counts.
        if when and re.fullmatch(r'\d\d:\d\d', str(e.get('airtime') or '')) and when >= (date.today() - timedelta(days=2)).isoformat() and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d', str(e.get('airstamp') or '')) and abs((date.fromisoformat(e['airstamp'][:10]) - date.fromisoformat(when)).days) <= 1: row['from'] = e['airstamp']
        out.append(row)
    out = [e for _, e in sorted(enumerate(out), key=lambda x: (x[1]['s'], x[0]))]
    # An old episode nobody wrote a date for is out, if a later one in its season is.
    for i, e in enumerate(out):
        if not e['date'] and any(x['s'] == e['s'] and x['date'] and x['date'] <= today for x in out[i + 1:]): e['out'] = True
    return out


def look(maze):
    """A show and its seasons, to choose from."""
    show, rows = show_of(maze), episodes_of(maze); seasons = {}; now = datetime.now().astimezone()
    for e in rows:
        if e['n'] is None: continue
        s = seasons.setdefault(e['s'], {'number': e['s'], 'year': '', 'episodes': 0, 'out': 0}); s['episodes'] += 1; s['out'] += is_out(e, now); s['year'] = s['year'] or e['date'][:4]
    return {**several.show_card(show), 'status': STATUS.get(show.get('status'), ''), 'seasons': [seasons[n] for n in sorted(seasons)], 'specials': sum(e['n'] is None for e in rows)}


# ---------------------------------------------------------------- what Wikipedia can add

def templates(text, name):
    """[(where, {field: value})] for every {{name …}} in an article, with templates and links inside the values left whole."""
    out = []
    for m in re.finditer(r'\{\{\s*' + name + r'(?:/sublist)?\s*(?=\|)', text, re.I):
        depth, i, parts, start = 2, m.end(), [], m.end()
        while i < len(text) and depth:
            two = text[i:i + 2]
            if two in ('{{', '[['): depth += 2; i += 2; continue
            if two in ('}}', ']]'):
                depth -= 2
                if not depth: parts.append(text[start:i])
                i += 2; continue
            if text[i] == '|' and depth == 2: parts.append(text[start:i]); start = i + 1
            i += 1
        out.append((m.start(), {k.strip().lower(): v.strip() for k, sep, v in (p.partition('=') for p in parts) if sep}))
    return out


def unwiki(text):
    text = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>', '', str(text or ''), flags=re.S)
    for _ in range(4): text = re.sub(r'\{\{[^{}]*\}\}', '', text)
    text = re.sub(r'\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]', r'\1', text); text = re.sub(r'\[https?://\S+ ([^\]]*)\]', r'\1', text)
    return plain(re.sub(r"'{2,}", '', text), 300)


def wiki_tables(name, seasons):
    """{(season, number): (title, description)} from the articles that would hold them."""
    names = [name, f'{name} (TV series)', f'List of {name} episodes'] + [t for n in seasons[:12] for t in (f'{name} season {n}', f'{name} (season {n})', f'{name} series {n}')]
    rows = lookup.get(lookup.WIKIPEDIA, {'action': 'query', 'titles': '|'.join(dict.fromkeys(t.replace('|', ' ') for t in names)), 'redirects': 1, 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main'}).get('query', {}).get('pages', [])
    out = {}
    for page in rows:
        try: text, title = page['revisions'][0]['slots']['main']['content'], str(page['title'])
        except (KeyError, IndexError, TypeError): continue
        own = re.search(r'\b(?:season|series) (\d{1,3})\b', title, re.I); heads = [(m.start(), int(m.group(1))) for m in re.finditer(r'^=+[^=\n]*?\b(?:season|series)\s+(\d{1,3})\b[^=\n]*=+\s*$', text, re.I | re.M)]
        for at, f in templates(text, 'episode list'):
            season = int(own.group(1)) if own else next((n for where, n in reversed(heads) if where < at), 1 if len(seasons) == 1 and not heads else None)
            number = re.match(r'\d+', f.get('episodenumber2') or f.get('episodenumber') or ''); about = unwiki(f.get('shortsummary'))
            if season is not None and number and about: out.setdefault((season, int(number.group())), (unwiki(f.get('title') or f.get('rtitle')), about))
    return out


def fill_gaps(name, rows):
    """Adds missing descriptions, but only for a season whose episode names agree. Another show of the same name never slips in."""
    empty = [e for e in rows if not e['about'] and e['n'] is not None and e['date'] and e['date'] <= date.today().isoformat()]
    if not empty: return 0
    try: tables = wiki_tables(name, sorted({e['s'] for e in empty}))
    except ValueError: return 0   # an extra: the guide is fine without it
    same, count = lambda a, b: bool(lookup.words(a)) and lookup.words(a) == lookup.words(b), 0
    for season in {e['s'] for e in empty}:
        both = [(e, tables[(season, e['n'])]) for e in rows if e['s'] == season and (season, e['n']) in tables]
        agree = [x for x in both if same(x[0]['title'], x[1][0])]
        if len(agree) * 2 < len(both) or not agree: continue
        for e, (_, about) in agree:
            if not e['about']: e['about'] = about; e['wiki'] = True; count += 1
    return count


# ---------------------------------------------------------------- the guide

def choose(rows, seasons, specials):
    wanted = None if seasons == 'all' else set(seasons)
    return [e for e in rows if (wanted is None or e['s'] in wanted) and (specials or e['n'] is not None)]


def tidy(choice):
    """{'maze', 'seasons', 'specials', 'fresh'} from what a page sent."""
    maze, seasons = str(choice.get('id') or ''), choice.get('seasons')
    if not re.fullmatch(r'\d{1,9}', maze): raise ValueError('Choose a show first.')
    if seasons != 'all':
        if not isinstance(seasons, list) or not seasons or len(seasons) > 500 or any(type(n) is not int or not 0 <= n <= 9999 for n in seasons): raise ValueError('Tick at least one season.')
        seasons = sorted(set(seasons))
    return {'maze': int(maze), 'seasons': seasons, 'specials': choice.get('specials') is True, 'fresh': choice.get('fresh') is not False}


def make(choice, before=None):
    """{'html', 'file', 'data'} for one show. before: the facts of the guide it replaces, whose descriptions and numbers carry on."""
    show = show_of(choice['maze']); rows = choose(episodes_of(choice['maze']), choice['seasons'], choice['specials'])
    if not rows: raise ValueError('TVmaze has no episodes for that yet. Try again once some are announced.')
    if len(rows) > MOST: raise ValueError(f'That’s {len(rows):,} episodes, too many for one guide. Choose “Some seasons”, and tick the ones you’re watching.')
    if before:
        old = {e['id']: e for e in before['episodes']}; place = {(e['s'], e['n']): e for e in before['episodes'] if e['n'] is not None}; now = {e['id'] for e in rows}
        for e in rows:
            was = old.get(e['id']) or place.get((e['s'], e['n']))
            if was and was['id'] not in now: e['id'] = was['id']   # listed again under another number: still the same episode to you
            if was and not e['about'] and was.get('about'): e['about'] = was['about']; e.update({'wiki': True} if was.get('wiki') else {})
    else: fill_gaps(str(show['name']), rows)
    name = plain(show['name'], 150); one = f'{"Season" if choice["seasons"][0] else "Specials"} {choice["seasons"][0] or ""}'.strip() if choice['seasons'] != 'all' and len(choice['seasons']) == 1 else ''
    data = {'show': name, **choice, 'one': one, 'status': show.get('status') if show.get('status') in STATUS else '', 'checked': date.today().isoformat(), 'episodes': rows}
    code = f'tv-{choice["maze"]}'; text = guides.wrap('episodes', 'episodes', f'{name}: {one}' if one else name, code, {'episode-data': data}, 'An episode guide, made in Your Media Dashboard with facts from TVmaze.')
    text = text.replace('Any wide image of the game', 'Any wide image of the show').replace('Search SteamGridDB for both', 'Search for both')
    return {'html': text, 'file': f'{re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "show"}-episodes.html', 'data': data}


def read(raw):
    """The facts inside a guide that was made here, or None."""
    found = re.search(rb'<script\b[^>]*\bid="episode-data"[^>]*>(.*?)</script>', raw or b'', re.S)
    try: data = json.loads(found.group(1)) if found else None
    except ValueError: return None
    if not isinstance(data, dict) or type(data.get('maze')) is not int or not isinstance(data.get('episodes'), list) or not 0 < len(data['episodes']) <= MOST: return None
    for e in data['episodes']:
        if not isinstance(e, dict) or not re.fullmatch(r'tvm-\d{1,12}', str(e.get('id'))) or type(e.get('s')) is not int or not (e.get('n') is None or type(e['n']) is int) or not isinstance(e.get('title'), str) or not (e.get('date') == '' or day(e.get('date'))): return None
    try: return {**data, **tidy({'id': data['maze'], 'seasons': data.get('seasons'), 'specials': data.get('specials'), 'fresh': data.get('fresh')}), 'status': data.get('status') if data.get('status') in STATUS else ''}
    except ValueError: return None


def key(data): return f'tv-{data["maze"]}-tracker-v1'


def ticks(data, storage):
    """{episode: when} out of a guide's saved state."""
    try: done = json.loads((storage or {}).get(key(data)) or '{}').get('done')
    except (ValueError, AttributeError, TypeError): done = None
    return done if isinstance(done, dict) else {}


def is_out(e, now=None):
    now = now or datetime.now().astimezone()
    if e.get('out'): return True
    if not e.get('date'): return False
    try: moment = datetime.fromisoformat(e['from']) if e.get('from') else None
    except ValueError: moment = None
    return now >= moment if moment else now.date().isoformat() >= e['date']


def progress(data, storage):
    """What the dashboard shows: how many are watched, and which could be next.

    next holds the first unwatched episode after the furthest one watched, then the first unwatched one of all. Which of the two
    counts depends on the day, so the page decides when it is looked at.
    """
    rows, done = data['episodes'], ticks(data, storage); seen = [e['id'] in done for e in rows]; count = sum(seen)
    furthest = max((i for i, s in enumerate(seen) if s), default=-1); left = [i for i, s in enumerate(seen) if not s]
    picks = dict.fromkeys(([i for i in left if i > furthest][:1]) + left[:1])
    whole = count == len(rows) and (data['status'] == 'Ended' or data.get('seasons') != 'all')   # nothing left, now or later
    return {'mode': 'episodes', 'core': None, 'core_pct': None, 'optional': None, 'optional_pct': None, 'episodes': {'done': count, 'total': len(rows)}, 'episodes_pct': 100 * count // len(rows),
            'next': [{k: rows[i][k] for k in ('id', 's', 'n', 'title', 'date', 'from', 'out') if k in rows[i]} for i in picks], 'ended': data['status'] == 'Ended', 'finished': whole}


def upcoming(data, storage, now=None):
    """The one to watch now: {'next': episode, 'left': how many are out and unwatched}, or None when there is nothing."""
    now = now or datetime.now().astimezone(); rows, done = data['episodes'], ticks(data, storage)
    ready = [i for i, e in enumerate(rows) if e['id'] not in done and is_out(e, now)]
    if not ready: return None
    furthest = max((i for i, e in enumerate(rows) if e['id'] in done), default=-1)
    return {'next': rows[next((i for i in ready if i > furthest), ready[0])], 'left': len(ready)}


def tick(data, storage, wanted, on=True):
    """The saved state with some episodes ticked or unticked, everything else in it as it was."""
    try: kept = json.loads((storage or {}).get(key(data)) or '{}')
    except (ValueError, TypeError): kept = {}
    kept = kept if isinstance(kept, dict) else {}; done = dict(ticks(data, storage)); now = datetime.now().astimezone().isoformat(timespec='seconds')
    for e in wanted:
        if on: done.setdefault(e, now)
        else: done.pop(e, None)
    return {**(storage or {}), key(data): json.dumps({**kept, 'done': done}, ensure_ascii=False)}


def stale(data):
    """Whether a list may have grown since it was last checked. Once a day at most, and once more for a guide from 5.0.0 or
    older: its times ("at") can be the noon TVmaze fills in, and its own page still goes by them."""
    now = datetime.now().astimezone()
    return data['fresh'] and (any('at' in e for e in data['episodes']) or data.get('checked') != date.today().isoformat() and (data['status'] != 'Ended' or not all(is_out(e, now) for e in data['episodes'])))


def renew(raw):
    """(page, facts, how many were added) with the newest list. The caller keeps the artwork; ticks live elsewhere."""
    before = read(raw)
    if not before: raise ValueError('That guide wasn’t made here, so its list can’t be updated.')
    made = make({k: before[k] for k in ('maze', 'seasons', 'specials', 'fresh')}, before); have = {e['id'] for e in before['episodes']}
    if len(made['data']['episodes']) * 2 < len(have): raise ValueError('TVmaze sent far fewer episodes than before, so your guide was left as it is. Try again later.')
    return made['html'], made['data'], sum(e['id'] not in have for e in made['data']['episodes'])
