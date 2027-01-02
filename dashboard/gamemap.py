"""One save map for each game: what there is to know about it, and where in the save each thing is.

A map is made of facts. A fact is one true thing about a game, such as "The mission The Slaver is finished". It has an ID of its
own, story/the-slaver, that belongs to the game and never to a guide. Guides point at facts and dress them up as they like, so
one map serves any number of guides, in any style.

Where a fact is, is said the way playsync.py already understands, and checked by the very same rules. Only what is sure has a
place. A guess is kept apart, under "maybe", and can never tick anything. Nothing here opens a save by itself, and nothing from
somebody's save is ever part of a map: only names and places.

The format is explained in docs/SAVE-MAPS.md.
"""
import copy, hashlib, json, math, os, re, threading, time, unicodedata
from pathlib import Path

import noai, playsync as play, savekit, saverows

FOLDER = None  # set by core.py: data/play-maps
LOCK = threading.RLock()
KINDS = (*noai.KINDS, 'number')
SURE = ('you', 'twice', 'taken')  # the owner said so, two clues agreed, or it came with a map or a guide
TEXT = {'game': 150, 'platform': 60, 'store': 60, 'build': 120, 'tested': 20, 'notes': 600}
MOST_FACTS, MOST_BYTES = 5000, 3 * 1024 * 1024
TESTED = ('', 'hardly', 'partly', 'mostly', 'finished')


def line(text, limit): return ' '.join(re.sub(r'<[^>]*>', '', ''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in str(text if text is not None else ''))).split())[:limit]
def plain(text): return ' '.join(w for w in re.findall(r'\w+', unicodedata.normalize('NFKD', str(text or '').lower().replace('’', '').replace("'", ''))) if w not in ('the', 'a', 'an'))
def slug(text, limit=60): return re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', str(text or '')).encode('ascii', 'ignore').decode().lower().replace("'", '')).strip('-')[:limit].strip('-') or 'x'
def key_of(game): return slug(re.sub(r' (?:game of year|goty|(?:complete|gold|deluxe|ultimate|premium|standard) edition)(?: edition)?$', '', plain(re.sub(r'[™®©]|\((?:19|20)\d\d\)', ' ', str(game or '')))), 80)
def same(x): return json.dumps(x, sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------- checking one

def check(raw):
    """A map, rebuilt from the parts we know. ValueError, in plain words, when it isn't one. It may come from anybody."""
    if not isinstance(raw, dict) or raw.get('format') != 'save-map': raise ValueError('That isn’t a save map.')
    if raw.get('v') != 1: raise ValueError('That save map was made by a newer version. Update your dashboard first.')
    out = {'format': 'save-map', 'v': 1, **{k: line(raw.get(k), n) for k, n in TEXT.items()}}
    if not plain(out['game']): raise ValueError('The map doesn’t say which game it’s for.')
    if out['tested'] not in TESTED: out['tested'] = ''
    out['by'] = list(dict.fromkeys(x for x in (line(b, 60) for b in (raw.get('by') if isinstance(raw.get('by'), list) else [])[:50]) if x)); out['cites'] = [x for x in (line(c, 300) for c in (raw.get('cites') if isinstance(raw.get('cites'), list) else [])[:40]) if x]
    out['exe'] = raw['exe'] if isinstance(raw.get('exe'), str) and len(raw['exe']) <= 400 else None
    facts, sources = raw.get('facts'), raw.get('sources', [])
    if not isinstance(facts, dict) or len(facts) > MOST_FACTS: raise ValueError(f'A map has up to {MOST_FACTS} facts.')
    if not isinstance(sources, list) or len(sources) > 12: raise ValueError('A map reads up to 12 files.')
    out['sources'] = [{k: copy.deepcopy(s[k]) for k in ('in', 'file', 'format', 'unpack', 'all', 'tables', 'read') if k in s} for s in sources if isinstance(s, dict)]
    if len(out['sources']) != len(sources): raise ValueError('One of the files in the map isn’t described properly.')
    out['facts'] = {}
    for i, f in facts.items():
        if not (isinstance(i, str) and len(i) <= 120 and play.FACT.fullmatch(i) and isinstance(f, dict)): raise ValueError(f'“{line(i, 60)}” isn’t a proper ID. It looks like story/the-harbour.')
        name = line(f.get('name'), 160)
        if not name: raise ValueError(f'“{i}” has no name.')
        one = {'name': name, **({'safe': line(f['safe'], 160)} if line(f.get('safe'), 160) else {}), 'kind': f['kind'] if f.get('kind') in KINDS else 'side', **({'total': f['total']} if type(f.get('total')) is int and 0 < f['total'] < 10 ** 7 else {}), 'places': spots(f.get('places'), i, out['sources'])}
        if one['places']: one['sure'] = f['sure'] if f.get('sure') in SURE else 'taken'
        if isinstance(f.get('maybe'), list): one['maybe'] = [{'places': spots(m.get('places'), i, out['sources']), 'why': [{'by': line(w.get('by'), 20), 'at': w['at'] if type(w.get('at')) in (int, float) and 0 < w['at'] < 1e11 else 0, **({'of': line(w['of'], 160)} if w.get('of') else {})} for w in (m.get('why') if isinstance(m.get('why'), list) else [])[:20] if isinstance(w, dict)]} for m in f['maybe'][:6] if isinstance(m, dict)]; one['maybe'] = [m for m in one['maybe'] if m['places']]
        if isinstance(f.get('argue'), list) and not one['places']: one['argue'] = [a for a in (spots(a, i, out['sources']) for a in f['argue'][:6]) if a]
        for k in ('maybe', 'argue'):
            if k in one and not one[k]: del one[k]
        if f.get('rough') is True: one['rough'] = True  # only named after an ID in a guide, so any other name is better
        no = [line(x, 160) for x in (f.get('no') if isinstance(f.get('no'), list) else [])[:40]]
        if no: one['no'] = no
        if isinstance(f.get('also'), list) and (also := [x for x in (line(a, 160) for a in f['also'][:8]) if x and x != name]): one['also'] = also
        out['facts'][i] = one
    together(out)
    if out['sources'] and all(s.get('in', 'game') != 'game' for s in out['sources']): out['exe'] = None  # nothing is read from the game's own folder, so nobody has to say where that is
    try: play.explain(as_reader(out, {i: f['places'] for i, f in out['facts'].items() if f['places']})) if any(f['places'] for f in out['facts'].values()) else None
    except play.Bad as why: raise ValueError(f'That map has a mistake: {why}.') from None
    # Guesses are held to the same rules, so that saying yes to one can't bring in anything else.
    for i, f in out['facts'].items():
        for k in ('maybe', 'argue'):
            good = []
            for m in f.get(k, []):
                try: play.explain(as_reader(out, {i: m['places'] if k == 'maybe' else m})); good.append(m)
                except play.Bad: pass
            if good: f[k] = good
            else: f.pop(k, None)
    return tidy(out)


def spots(raw, fact, sources):
    """[[which file, entry of "read", which one (, bit)]]: more than one only when any of them will do."""
    if raw in (None, []): return []
    if not isinstance(raw, list) or len(raw) > 60: raise ValueError(f'“{fact}” has a place that can’t be understood.')
    for p in raw:
        if not (isinstance(p, list) and len(p) in (3, 4) and type(p[0]) is int and 0 <= p[0] < len(sources) and isinstance(p[1], str) and isinstance(sources[p[0]].get('read'), dict) and p[1] in sources[p[0]]['read']): raise ValueError(f'“{fact}” has a place that can’t be understood.')
    return [list(p) for p in raw]


def together(m):
    """A file that is named more than once is one file."""
    first, moved, kept = {}, {}, []
    for n, s in enumerate(m['sources']):
        read = s.get('read') if isinstance(s.get('read'), dict) else {}; head = same({k: v for k, v in s.items() if k != 'read'})
        if head not in first: first[head] = len(kept); kept.append({**s, 'read': dict(read)}); moved.update({(n, k): (first[head], k) for k in read}); continue
        at = first[head]; into = kept[at]['read']
        for k, w in read.items():
            name = next((x for x, v in into.items() if same(v) == same(w)), None)
            if name is None:
                name, i = k, 2
                while name in into: name = f'{k[:50]}~{i}'; i += 1
                into[name] = w
            moved[(n, k)] = (at, name)
    if len(kept) == len(m['sources']): return
    m['sources'] = kept
    for f in m['facts'].values():
        for places in (f['places'], *(x['places'] for x in f.get('maybe', [])), *f.get('argue', [])):
            for p in places: p[0], p[1] = moved[(p[0], p[1])]


def tidy(m):
    """Nothing in it that no fact uses any more."""
    used = {}
    for f in m['facts'].values():
        for places in (f['places'], *(x['places'] for x in f.get('maybe', [])), *f.get('argue', [])):
            for p in places: used.setdefault(p[0], set()).add(p[1])
    for n, s in enumerate(m['sources']): s['read'] = {k: v for k, v in s.get('read', {}).items() if k in used.get(n, ())}
    return m


def as_reader(m, places):
    """The places of some facts as a map playsync.py can use. places: {fact: [place]}."""
    sources = []
    for n, s in enumerate(m['sources']):
        layers = []  # any one of several places will do, and a guide's map takes one for each time it names a file
        for i, many in places.items():
            for k, p in enumerate([p for p in many if p[0] == n]):
                if k == len(layers): layers.append({})
                layers[k][i] = p[1:]
        for items in layers: sources.append({**{k: v for k, v in s.items() if k != 'read'}, 'read': {k: v for k, v in s['read'].items() if k in {p[0] for p in items.values()}}, 'items': items})
    return {'version': 2, 'game': m['game'], **({'exe': m['exe']} if m.get('exe') else {}), 'sources': sources}


PASSED = re.compile(r'\b(?:mission|chapter|level|act|episode|stage|part|objective)s? (?:\d+|[ivx]+)\b', re.I)


def kind_for(name): return 'story' if PASSED.search(name) else noai.kind_of(name)
def grades(m, f):
    """5 for something with five medals or levels to it, or 0 for what is only done or not."""
    tops = [v[1] for p in f['places'] if isinstance(v := m['sources'][p[0]]['read'][p[1]].get('values'), list) and len(v) == 2 and v[0] == 1 and type(v[1]) is int]
    return max(tops) if tops and f['kind'] != 'number' and 1 < max(tops) <= 100 and m['sources'][f['places'][0][0]]['read'][f['places'][0][1]].get('kind') in (None, 'medal') and m['sources'][f['places'][0][0]].get('format') != 'bytes' else 0


def ticks(m): return {i: f for i, f in m['facts'].items() if f['places']}
def mapped(m): return sum(bool(f['places']) for f in m['facts'].values())
def rev(m): return hashlib.sha256(same({'s': m['sources'], 'f': {i: f['places'] for i, f in m['facts'].items()}}).encode()).hexdigest()[:12]
def blank(game, platform='', by=()): return {'format': 'save-map', 'v': 1, 'game': line(game, 150), 'platform': line(platform, 60), 'store': '', 'build': '', 'tested': '', 'notes': '', 'by': list(by), 'cites': [], 'exe': None, 'sources': [], 'facts': {}}


# ---------------------------------------------------------------- kept on this PC

def file(game): return FOLDER / f'{key_of(game)}.json'


def load(game):
    try: return check(json.loads(file(game).read_text(encoding='utf-8')))
    except (OSError, ValueError, TypeError, AttributeError, RecursionError): return None


def save(m):
    with LOCK:
        m = check(m); FOLDER.mkdir(parents=True, exist_ok=True); at = file(m['game']); part = at.with_suffix('.part'); part.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8'); os.replace(part, at); return m


def drop(game):
    with LOCK: file(game).unlink(missing_ok=True)


def names():
    try: return [x.stem for x in FOLDER.glob('*.json')]
    except (OSError, AttributeError): return []


def read_text(text):
    """A map somebody pasted or chose as a file: all of it, or the JSON somewhere in what an AI wrote."""
    text = str(text or '')
    if len(text) > MOST_BYTES: raise ValueError('That’s too big to be a save map.')
    start, end = text.find('{'), text.rfind('}')
    if start < 0 or end < start: raise ValueError('There is no save map in that. It starts with { and ends with }.')
    try: return json.loads(text[start:end + 1])
    except (ValueError, RecursionError) as error: raise ValueError(f'That isn’t complete, or has a typing mistake in it: {error}. Copy it again, or ask your AI for it once more.'[:300]) from None


# ---------------------------------------------------------------- facts

def new_id(m, kind, name):
    """An ID is for good: it's never given to something else, and stays when the name changes."""
    base = f'{kind}/{slug(name)}'; out, n = base, 2
    while out in m['facts']: out = f'{base}-{n}'; n += 1
    return out


WORDS = {'finish', 'finished', 'complete', 'completed', 'mission', 'quest', 'beat', 'win', 'won', 'get', 'find', 'found', 'all', 'of', 'in', 'on', 'and', 'to', 'is', 'game', 'level', 'chapter', 'part', 'with', 'for', 'at', 'done', 'story', 'side', 'defeat', 'kill', 'unlock', 'reach'}


def meaning(name): return {w for w in plain(name).split() if w not in WORDS and (len(w) > 2 or w.isdigit())}


def alike(a, b):
    """Whether two names can stand for the same thing."""
    if plain(a) == plain(b): return True
    x, y = meaning(a), meaning(b)
    if {w for w in x if w.isdigit()} != {w for w in y if w.isdigit()}: return False
    return bool(x and y) and len(x & y) >= max(1, .6 * min(len(x), len(y)))


DOING = re.compile(r'(?:complete|finish|win|beat|defeat|kill|find|collect|get|reach|destroy|rescue|save|clear|unlock|earn|open|build|buy|take|capture|visit|solve|craft|upgrade|learn)\b(?! an? (?:key )?objective)', re.I)


def about(name):
    """The words that say what to do, from "Case Closed - Finish The Slaver"."""
    head, dash, tail = str(name).partition(' - '); return tail.strip() if dash and len(tail.strip()) > 3 else head.strip()


def find(m, name, spare=()):
    """The fact this name stands for, when only one fits."""
    said = about(name); fits = [i for i, f in m['facts'].items() if i not in spare and any(plain(x) == plain(said) or plain(x) == plain(name) for x in (f['name'], *f.get('also', [])))]
    if len(fits) == 1: return fits[0]
    fits = [i for i, f in m['facts'].items() if i not in spare and any(alike(said, x) for x in (f['name'], *f.get('also', [])))]; return fits[0] if len(fits) == 1 else None


# ---------------------------------------------------------------- out of a guide, and into one

def rough_name(i, start=''):
    """Something to call a fact when all there is is the ID in a guide."""
    words_ = re.sub(r'[-_]+', ' ', i.removeprefix(start).strip('-') or i).split(); words_ = words_[1:] if len(words_) > 1 and words_[0] in (*KINDS, 'ach', 'obj', 'main') else words_
    return line(' '.join(words_), 160).capitalize() or i


def without(r): return {k: v for k, v in r.items() if k not in ('values', 'kind')}


def from_guide(raw, titles=None, game='', platform='', by=()):
    """(map, {achievement: rule}) from the save map a guide brings, whatever its version. raw: the JSON in its play-sync block."""
    chart = play.explain(raw); start = os.path.commonprefix([i for s in chart['sources'] for i in (s['items'] or ())]).rpartition('-')[0]; titles = {**{k: v for k, v in (raw.get('names') or {}).items() if isinstance(v, str)}, **{k: v for k, v in (titles or {}).items() if v}}; m = blank(game or chart['game'], platform, by); m['exe'] = raw.get('exe')
    if raw['version'] == 3:
        m['sources'] = [{k: v for k, v in s.items() if k != 'items'} for s in raw['sources']]
        for i, f in raw['facts'].items(): m['facts'][i] = {'name': line((f or {}).get('name') if isinstance(f, dict) else f, 160) or i, **({'safe': f['safe']} if isinstance(f, dict) and f.get('safe') else {}), 'kind': f['kind'] if isinstance(f, dict) and f.get('kind') in KINDS else i.split('/')[0] if i.split('/')[0] in KINDS else 'side', 'places': [[n, *s['items'][i]] for n, s in enumerate(raw['sources']) if i in s['items']]}
        return check(m), copy.deepcopy(raw['links'])
    many = raw['sources'] if raw['version'] == 2 else [{'format': 'tables', **{k: raw[k] for k in ('file', 'tables', 'read', 'items')}}]; m['sources'] = [{k: copy.deepcopy(v) for k, v in s.items() if k not in ('items', 'add', 'cut')} for s in many]
    # What reads the same place is one thing, even when guides ask for different amounts of it.
    where, wants = {}, {}
    for n, s in enumerate(many):
        if not isinstance(s['items'], dict): continue  # a list the game keeps by ID already, without places
        for i, p in s['items'].items(): where.setdefault(i, []).append([n, *p]); wants.setdefault(i, []).append(same([{k: v for k, v in s.items() if k in ('in', 'file', 'format', 'unpack', 'all')}, without(s['read'].get(p[0], {})), p[1:]]))
    groups = {}
    for i, w in wants.items(): groups.setdefault('|'.join(sorted(w)), []).append(i)
    links = {}
    for ids in groups.values():
        limits = {i: tuple(m['sources'][p[0]]['read'].get(p[1], {}).get('values') or ()) for i in ids for p in where[i]}; steps = {v for v in limits.values() if len(v) == 2}
        counted = len(steps) > 1 or any(v[0] > 1 and v[1] >= 1000 for v in steps); first = min(ids, key=lambda i: (not titles.get(i), not DOING.match(about(titles.get(i, ''))), len(about(titles.get(i, '')))))
        name = line(about(titles[first]), 160) if titles.get(first) else rough_name(first, start); places = where[first]
        if counted:  # a number, kept as a number: one guide asks for five, another for ten
            places = [list(p) for p in places]
            for p in places:
                read = m['sources'][p[0]]['read']; entry = f'{p[1]}-number'; read[entry] = {**without(read.get(p[1], {})), 'values': [1, 2 ** 53]}; p[1] = entry
        kind = 'number' if counted else kind_for(name); i = new_id(m, kind, name); m['facts'][i] = {'name': name, 'kind': kind, 'places': places, 'sure': 'taken', **({} if titles.get(first) else {'rough': True})}
        also = [line(about(titles[x]), 160) for x in ids if titles.get(x) and plain(about(titles[x])) != plain(name)][:8]
        if also: m['facts'][i]['also'] = also
        for x in ids: links[x] = {'fact': i, 'least': limits[x][0]} if counted and limits.get(x) else i
    return check(m), links


def block(m, links, titles):
    """What a guide carries: its own copy of the facts it uses, so that it works anywhere and never changes by itself."""
    used = {f for r in links.values() for f in (play.facts_in(play.rule(r, m['facts'])))}; reader = as_reader(m, {i: m['facts'][i]['places'] for i in used if m['facts'][i]['places']})
    return {**reader, 'version': 3, 'map': {'id': key_of(m['game']), 'rev': rev(m), 'by': m['by'][:20]}, 'facts': {i: {k: m['facts'][i][k] for k in ('name', 'safe', 'kind') if m['facts'][i].get(k)} for i in m['facts'] if i in used}, 'links': links, 'names': {i: line(titles.get(i, ''), 200) for i in links if titles.get(i)}}


def fill(raw, title=''):
    """A guide's block that only says which achievement means which fact, as an AI writes it: with the places from the map on this PC. None when it's complete already, or not one of these."""
    if not isinstance(raw, dict) or raw.get('version') != 3 or raw.get('sources') or not isinstance(raw.get('links'), dict): return None
    name = raw.get('game') or (raw.get('map') or {}).get('id') if isinstance(raw.get('map'), (dict, type(None))) else raw.get('game'); m = load(title) or load(name)
    if not m: raise ValueError(f'This guide goes with the save map of {line(name, 80) or "a game"}, and that isn’t on this PC. Get the map first, or make the guide again from Make a guide.')
    unknown = [f for r in raw['links'].values() for f in ([r] if isinstance(r, str) else r if isinstance(r, list) else next((r[k] for k in ('all', 'any', 'some') if isinstance(r.get(k), list)), [r.get('fact')]) if isinstance(r, dict) else [None]) if f not in m['facts']]
    links = raw['links'] if not unknown else {i: r for i, r in raw['links'].items() if usable(r, m)}
    if not links: raise ValueError('None of the achievements in this guide point at something the save map knows.')
    return block(m, links, raw.get('names') if isinstance(raw.get('names'), dict) else {})


def usable(r, m):
    try: play.rule(r, m['facts']); return True
    except play.Bad: return False


def complete(page, title=''):
    """A guide's page, with its save map filled in when it only had the links. The page itself when there's nothing to do."""
    found = play.SLOT.search(page)
    if not found or b'"links"' not in found.group(1): return page
    try: raw = json.loads(found.group(1))
    except (ValueError, RecursionError): return page
    try: full = fill(raw, title)
    except play.Bad: return page
    return page if full is None else put(page, full)


def put(page, full):
    found = play.SLOT.search(page); text = b'\n' + json.dumps(full, ensure_ascii=False).replace('<', '\\u003c').encode() + b'\n'
    return page[:found.start(1)] + text + page[found.end(1):]


def better(raw, m):
    """How many more achievements of a guide could tick themselves with this map than with the copy it carries."""
    if not isinstance(raw, dict) or raw.get('version') != 3 or not m or (raw.get('map') or {}).get('rev') == rev(m): return 0
    try: was = len(play.covers(play.explain(raw)))
    except play.Bad: was = 0
    placed = ticks(m); links = [play.rule(r, m['facts']) for r in raw['links'].values() if usable(r, m)]; return max(0, sum(play.could(r, placed) for r in links) - was)


# ---------------------------------------------------------------- two maps into one

def spans(m, places, raws):
    """Where some places really are, in the saves on this PC: the same spot can be said in more than one way. raws: {which file, as in where_of(): its bytes}."""
    out = set()
    for p in places:
        s = m['sources'][p[0]]; at = where_of(s); out.add(same([at, without(s['read'][p[1]]), p[2:]]))
        if at not in raws or s['format'] not in ('bytes', 'tables'): continue
        try:
            src = play.explain(as_reader(m, {'x': [p]}))['sources'][0]; b = raws.get(('open', at))
            if b is None: b = raws[('open', at)] = play.unpack(raws[at], src['unpack'])
            out |= {f'{at}@{first}' for _, _, first, _ in play.spots(b, src)}
        except (play.Bad, ValueError, Exception): continue
    return out


def where_of(s):
    """Which file it is, however the way to it is written: Steam's folder can be reached from the game's own, too. In the game's own folder it takes
    the whole way, because an expansion often has saves of its own in folders laid out just like the game's."""
    way = re.sub(r'\d{6,}', '*', str(s.get('file', ''))).lower().split('/'); own = s.get('in', 'game') == 'game' and not {'userdata', '..'} & set(way)
    return same([way if own else way[-2:], s.get('unpack', [])])


def one_file(a, b): return where_of(a) == where_of(b) and all(a.get(k) == b.get(k) for k in ('format', 'all', 'tables'))


def bring(m, other, places):
    """Another map's places, said in this one."""
    out = []
    for p in places:
        s = other['sources'][p[0]]; head = {k: v for k, v in s.items() if k != 'read'}; n = next((i for i, mine in enumerate(m['sources']) if one_file(mine, s)), None)
        if n is None:
            if len(m['sources']) >= 12: raise ValueError('Together they’d read more files than a map can.')
            m['sources'].append({**copy.deepcopy(head), 'read': {}}); n = len(m['sources']) - 1
        read = m['sources'][n]['read']; way = s['read'][p[1]]; name = next((k for k, v in read.items() if same(v) == same(way)), None)
        if name is None:
            name, i = p[1], 2
            while name in read: name = f'{p[1][:50]}~{i}'; i += 1
            read[name] = copy.deepcopy(way)
        out.append([n, name, *copy.deepcopy(p[2:])])
    return out


def meanings(*maps):
    """Compares two names of facts: 'same', 'first' or 'second' for the one that is only a number in a row, such as "Story mission 6", or 'other'."""
    names_ = [{w for x in (f['name'], *f.get('also', [])) for w in meaning(x)} for m in maps for f in m['facts'].values()]; often = {}
    for ws in names_:
        for w in ws: often[w] = often.get(w, 0) + 1
    own = lambda f: {w for x in (f['name'], *f.get('also', [])) for w in meaning(x) if not w.isdigit() and often.get(w, 0) <= 3}; digits = lambda f: {w for w in meaning(f['name']) if w.isdigit()}
    def compare(f, g):
        if any(plain(x) == plain(y) for x in (f['name'], *f.get('also', [])) for y in (g['name'], *g.get('also', []))): return 'same'
        x, y = own(f), own(g)
        if x & y: return 'same'
        if not x and not y and digits(f) != digits(g): return 'other' if digits(f) and digits(g) else 'first' if digits(f) else 'second'
        return 'first' if not x else 'second' if not y else 'other'  # which one is the vague one
    return compare


def join(a, b, raws=None):
    """(both maps in one, what came of it). The same place with the same meaning makes both surer. Where they disagree, both are kept and neither ticks."""
    if key_of(a['game']) != key_of(b['game']): raise ValueError(f'Those are maps of different games: {a["game"]} and {b["game"]}.')
    raws = raws or {}; m = copy.deepcopy(a); told = {'surer': 0, 'named': 0, 'placed': 0, 'new': 0, 'argue': 0}
    if m.get('exe') is None: m['exe'] = b.get('exe')
    for s in m['sources']:  # a folder Windows or Steam knows is found on every PC, so it's the better way to a file
        o = next((o for o in b['sources'] if one_file(s, o)), None)
        if o and s.get('in', 'game') == 'game' and o.get('in', 'game') != 'game': s['in'], s['file'] = o['in'], o['file']
    mine = {i: spans(a, f['places'], raws) for i, f in a['facts'].items()}; taken = set(); compare = meanings(a, b)
    for j, f in b['facts'].items():
        theirs = spans(b, f['places'], raws); by_place = next((i for i, s in mine.items() if i not in taken and s & theirs), None) if theirs else None
        fits = [i for i, x in a['facts'].items() if i not in taken and compare(x, f) == 'same'] if not by_place else []; exact = [i for i in fits if i == j or any(plain(x) == plain(f['name']) for x in (a['facts'][i]['name'], *a['facts'][i].get('also', [])))]; by_name = exact[0] if exact else fits[0] if len(fits) == 1 and not (f['places'] and a['facts'][fits[0]]['places']) else None  # names that are only alike, in two places, are two things
        if by_place:
            i = by_place; one = m['facts'][i]
            if (how := compare(a['facts'][i], f)) != 'other':
                one['sure'] = 'you' if one.get('sure') == 'you' else 'twice' if how == 'same' else one.get('sure', 'taken'); told['surer' if how == 'same' else 'named'] += 1
                if how in ('first', 'second') and plain(one['name']) != plain(f['name']):  # "Story mission 6" is a fine name without spoilers for "The Slaver"
                    vague, clear = (one, f) if how == 'first' else (f, one)
                    if not one.get('safe'): one['safe'] = vague['name']
                    if how == 'first': one['name'] = clear['name']; one.pop('rough', None); one.update({'rough': True} if clear.get('rough') else {})
                    taken.add(i); continue
            else:  # one place, two meanings: nobody can say which until a save does
                one['argue'] = [one['places']]; one['places'] = []; one.pop('sure', None); k = j if j not in m['facts'] else new_id(m, f['kind'], f['name']); m['facts'][k] = {**{x: copy.deepcopy(f[x]) for x in ('name', 'safe', 'kind', 'also', 'rough') if x in f}, 'places': [], 'argue': [bring(m, b, f['places'])]}; told['argue'] += 1; taken.add(k)
            taken.add(i); also(one, f); continue
        if by_name:
            i = by_name; one = m['facts'][i]; taken.add(i); also(one, f)
            if 'safe' not in one and f.get('safe'): one['safe'] = f['safe']
            if not f['places']: continue
            if not one['places'] and not one.get('argue'): one['places'] = bring(m, b, f['places']); one['sure'] = f.get('sure', 'taken'); one.pop('maybe', None); told['placed'] += 1
            elif one['places']: one['argue'] = [one['places'], bring(m, b, f['places'])]; one['places'] = []; one.pop('sure', None); told['argue'] += 1
            continue
        k = j if j not in m['facts'] else new_id(m, f['kind'], f['name']); m['facts'][k] = {**{x: copy.deepcopy(f[x]) for x in ('name', 'safe', 'kind', 'also', 'sure', 'rough') if x in f}, 'places': bring(m, b, f['places'])}; taken.add(k); told['new'] += 1
    m['by'] = list(dict.fromkeys([*a['by'], *b['by']])); m['cites'] = list(dict.fromkeys([*a['cites'], *b['cites']]))[:40]
    return check(m), told


def also(one, f):
    if one.get('rough') and not f.get('rough'): one['also'] = [one['name'], *one.get('also', [])][:8]; one['name'] = f['name']; one.pop('rough')
    names_ = [x for x in (f['name'], *f.get('also', [])) if x != one['name'] and x not in one.get('also', [])]
    if names_: one['also'] = [*one.get('also', []), *names_][:8]


def settle(m, fact, n):
    """One of two places that disagree is the right one. n: which. None: neither."""
    f = m['facts'].get(fact)
    if not f or not f.get('argue'): raise ValueError('There’s nothing to decide about that one.')
    right = f['argue'][n] if type(n) is int and 0 <= n < len(f['argue']) else None; del f['argue']
    if right:
        f['places'], f['sure'] = right, 'you'; mine = {same(p) for p in right}
        for other in m['facts'].values():  # the one that claimed the same place was wrong
            if other is not f and other.get('argue') and any(same(p) in mine for a in other['argue'] for p in a): other['argue'] = [a for a in other['argue'] if not any(same(p) in mine for p in a)] or None
            if other.get('argue', 0) is None: del other['argue']
    return m


# ---------------------------------------------------------------- names from what happened: clues

def file_of(files, place):
    """The first lines of the source a place belongs to. A save full of numbers can have words in it as well: those are read one way, and the numbers another."""
    src = files[place['file']] if place['file'] < len(files) else None
    return {**src, 'format': 'bytes'} if src and place.get('read') and src['format'] not in ('bytes', 'tables') else src


def entry(m, files, place, wide=1):
    """A place from the notes, said the way a map does. files: [the first lines of each file's source]."""
    if not place.get('read') and not isinstance(place.get('say'), str): return None
    src = file_of(files, place)
    if not src: return None
    n = next((i for i, s in enumerate(m['sources']) if same({k: v for k, v in s.items() if k != 'read'}) == same(src)), None)
    if n is None:
        if len(m['sources']) >= 12: return None
        m['sources'].append({**copy.deepcopy(src), 'read': {}}); n = len(m['sources']) - 1
    read = m['sources'][n]['read']
    def named(way):
        name = next((k for k, v in read.items() if same(v) == same(way)), None)
        if name is None:
            i = len(read) + 1
            while f'p{i}' in read: i += 1
            name = f'p{i}'; read[name] = way
        return name
    if place.get('read'):
        way, key = place.get('better') or (place['read'], place['key'])  # counted from a name in the file, wherever there is one: the start of the file is only right until something before it grows
        return [n, named({**way, 'size': 1, 'values': [1, 255]}), key or 0]
    try: at = json.loads(place['say'])
    except ValueError: return None
    if src['format'] == 'lines': return [n, named({'match': 'part'}), at[-1]] if at and at[0] in ('text', 'line') else None
    if all(isinstance(x, (str, int)) for x in at): return [n, named({'at': []}), at]
    who = [i for i, x in enumerate(at) if isinstance(x, dict)]
    if len(who) != 1: return None
    (field, name), = at[who[0]].items(); return [n, named({'at': at[:who[0]], 'by': 'id', 'id': field, 'field': at[who[0] + 1:]}), name]


def like_a_switch(p): return p.get('size', 1) == 1 and p['times'] == 1 and str(p['was']) in ('0', 'False', 'not there', 'None') and str(p['now']) not in ('0', 'False', 'gone', 'None')


def clues(m, got, files, links=None, titles=None, raws=None):
    """What a playthrough says about facts without a place. Changes the map; gives the facts that became a match.

    got: learn.notes(). files: the first lines of each file's source, in the order of the notes. links: which fact each of the
    guide's achievements stands for, where that's known. One clue makes a suggestion. A second one that agrees makes it a match.
    """
    links, raws = links or {}, raws or {}; fresh = []; aim = {}; order = [t for t in got['ticks'] if t['places']]; placed = [spans(m, f['places'], raws) for f in m['facts'].values() if f['places']]
    for t in order:
        r = links.get(t['tick']); i = r if isinstance(r, str) and r in m['facts'] else None
        if r is not None and i is None: continue  # stands for several things, or for a number: not for one place
        aim[t['tick']] = i or find(m, t['name'])
    free = lambda p: not p.get('mapped') and p.get('sure', True)
    anchors = set(); sets = {t['tick']: [{**p, 'top': n == 0 and t.get('clear')} for n, p in enumerate(t['places']) if free(p) and like_a_switch(p)] for t in order if t['tick'] in aim and not (aim[t['tick']] and m['facts'][aim[t['tick']]]['places'])}
    for t in order:  # what's known already shows where the list is
        f = m['facts'].get(aim.get(t['tick']) or '')
        if f and f['places']:
            here = spans(m, f['places'], raws); hits = [p for p in t['places'] if p.get('read') and f'{where_of(files[p["file"]])}@{p["at"] * 8}' in here]
            if len(hits) == 1: sets[t['tick']] = [{**p, 'top': p is hits[0], 'anchor': p is hits[0]} for p in t['places'] if p is hits[0] or like_a_switch(p) and p.get('read') and saverows.home_of(p) == saverows.home_of(hits[0]) and abs(p['at'] - hits[0]['at']) < saverows.NEAR]; anchors.add(t['tick'])
            else: sets[t['tick']] = [{**p, 'top': False} for p in t['places'] if like_a_switch(p)]; anchors.add(t['tick'])  # known, but not seen here: what changed with it may still be its own
    owners, moment = {}, {t['tick']: (t['at'], t['by']) for t in order}
    for t, ps in sets.items():
        for p in ps: p['when'] = p.get('when') or moment[t][0]; owners.setdefault((p['file'], p.get('at', p['say'])), set()).add(t)
    seen = {(p['file'], p.get('at', p['say'])) for t in got['ticks'] for p in t['places']}; loose = [u for u in got.get('unknown', []) if u.get('read') and like_a_switch(u) and (u['file'], u['at']) not in seen]
    for ps in sets.values():
        for p in ps: p['shared'] = not p.get('anchor') and len(owners[(p['file'], p.get('at', p['say']))]) > 1  # two ticks, one place: whose it is can't be said
    kinds = {t['tick']: m['facts'][aim[t['tick']]]['kind'] if aim.get(t['tick']) else kind_for(about(t['name'])) for t in order if t['tick'] in sets}; rows, open_ = {}, set()
    for kind in {*kinds.values(), None}:
        got_, left = saverows.rows_of({t: ps for t, ps in sets.items() if kind in (None, kinds[t])}, loose, got.get('saves', 0), set(sets) - anchors, kinds, moment); open_ |= left
        for t, p in got_.items():
            if rows.setdefault(t, p) is not p and (rows[t]['file'], rows[t]['at']) != (p['file'], p['at']): open_.add(t)
    rows = {t: p for t, p in rows.items() if t not in open_}
    for t in order:
        if t['tick'] not in sets or t['tick'] in anchors: continue
        in_row = rows.get(t['tick']); top = in_row or t['tick'] not in open_ and next((p for p in sets[t['tick']] if p.get('top') and not p['shared']), None)
        if not top: continue
        i = aim[t['tick']] or new_id(m, kinds[t['tick']], about(t['name']))
        spot = entry(m, files, top)
        if not spot or any(spans(m, [spot], raws) & s for s in placed): continue
        if i not in m['facts']: m['facts'][i] = {'name': line(about(t['name']), 160), 'kind': kinds[t['tick']], 'places': []}; aim[t['tick']] = i
        why = [{'by': t['by'], 'at': int(t['at']), 'of': line(t['name'], 160)}] + ([{'by': 'row', 'at': 0, 'of': f'{len(rows)} of a kind' + (f', {in_row["agree"]} places each' if in_row['agree'] > 1 else '')}] if in_row else [])
        if named := says(top, m['facts'][i]['name']): why.append({'by': 'name', 'at': 0, 'of': named})
        if suggest(m, i, [spot], why, raws): fresh.append(i)
    # A name in the save that fits one thing on the checklist, and nothing else, is a clue as well.
    named = [u for u in got.get('unknown', []) if not u.get('read') and not u.get('mapped') and like_a_switch(u)][:400]; spare = [i for i, f in m['facts'].items() if not f['places'] and not f.get('argue')]
    for u in named:
        fits = [i for i in spare if says(u, m['facts'][i]['name'])]
        if len(fits) == 1 and sum(bool(says(v, m['facts'][fits[0]]['name'])) for v in named) == 1 and (spot := entry(m, files, u)) and suggest(m, fits[0], [spot], [{'by': 'name', 'at': 0, 'of': says(u, m['facts'][fits[0]]['name'])}], raws): fresh.append(fits[0])
    return fresh


def says(place, name):
    """The save itself names it: ["levels", {"name": "harbour"}, "done"] next to "Harbour Lights"."""
    if place.get('read'): return ''
    try: at = json.loads(place['say'])
    except (ValueError, KeyError): return ''
    words = [str(next(iter(x.values()))) if isinstance(x, dict) else str(x) for x in at[1:] if not isinstance(x, int)]
    return next((line(w, 80) for w in words if meaning(re.sub(r'(?<=[a-z])(?=[A-Z])|[_\W]+', ' ', w)) & meaning(name)), '')


def suggest(m, i, places, why, raws=None):
    """Add clues to a guess. True when it has become a match: two that agree, from different directions, and none that says otherwise."""
    f = m['facts'][i]
    if f['places'] or f.get('argue') or same(places) in f.get('no', []): return False
    here = spans(m, places, raws or {}); g = next((g for g in f.get('maybe', []) if spans(m, g['places'], raws or {}) & here), None)
    if not g: g = {'places': places, 'why': []}; f.setdefault('maybe', []).append(g); f['maybe'] = f['maybe'][-6:]
    for w in why:
        if not any((x['by'], x.get('of') if w['by'] not in ('row', 'name') else '') == (w['by'], w.get('of') if w['by'] not in ('row', 'name') else '') for x in g['why']): g['why'].append(w)
    if len({('tick', x.get('of')) if x['by'] in ('hand', 'steam', 'retro') else x['by'] for x in g['why']}) >= 2 and len(f['maybe']) == 1: f['places'], f['sure'] = g['places'], 'twice'; del f['maybe']; return True
    return False


def answer(m, i, yes, n=0):
    """The owner says whether a guess is right."""
    f = m['facts'].get(i)
    if not f or not f.get('maybe') or not 0 <= n < len(f['maybe']): raise ValueError('There’s no guess to answer for that one any more.')
    g = f['maybe'].pop(n)
    if yes: f['places'], f['sure'] = g['places'], 'you'; f.pop('maybe', None)
    else:
        f['no'] = [*f.get('no', []), same(g['places'])][-40:]
        if not f['maybe']: del f['maybe']
    return m


def not_there(m, i):
    """The owner says a place is wrong: it's taken away, and never suggested for this again."""
    f = m['facts'][i]; f['no'] = [*f.get('no', []), same(f['places'])][-40:]; f['places'] = []; f.pop('sure', None); f.pop('argue', None); return m


def finished(m, done):
    """A save from a finished game shows everything done at once. done: {fact: whether its guess says so}. A guess that says no is wrong; one that says yes has one more clue."""
    gone, good = 0, []
    for i, f in list(m['facts'].items()):
        for n in range(len(f.get('maybe', [])) - 1, -1, -1):
            if (i, n) not in done: continue
            if not done[(i, n)]: answer(m, i, False, n); gone += 1
            elif suggest(m, i, f['maybe'][n]['places'], [{'by': 'finished', 'at': int(time.time())}]): good.append(i); break
    return good, gone


def neighbours(m, raws):
    """Lists the map knows three or more of, for saying what an unknown between them probably is. raws: as for join()."""
    out = []
    for n, s in enumerate(m['sources']):
        if s['format'] != 'bytes': continue
        homes = {}
        for i, f in m['facts'].items():
            for p in f['places']:
                w = s['read'].get(p[1]) if p[0] == n else None
                if not w or not w.get('size'): continue
                key = 0 if w.get('named') else p[2]; at = w.get('at', 0) + key * (w.get('step') or w['size']); homes.setdefault((w.get('after'), p[2] if w.get('named') else None), {})[at] = (i, p)
        for (after, second), known in homes.items():
            at = sorted(known)
            if len(at) < 3: continue
            step = math.gcd(*[b - a for a, b in zip(at, at[1:])])
            if not 4 <= step <= 1024 or (at[-1] - at[0]) // step >= 5000: continue
            here = [int(x.rpartition('@')[2]) for x in spans(m, [known[at[0]][1]], raws) if re.search(r'@\d+$', x)]
            out.append({'source': n, 'after': after, 'key': second, 'step': step, 'first': at[0], 'known': {a: i for a, (i, _) in known.items()}, 'base': here[0] // 8 - at[0] if here else None, 'reads': {p[1] for _, p in known.values()}})
    return out


def probably(m, u, files, rows):
    """What an unknown place next to known ones is likely to be: (kind, the facts of that kind still without a place, its place in that list)."""
    if type(u.get('at')) is not int or not u.get('read') or u['file'] >= len(files): return '', [], None
    for r in rows:
        s = m['sources'][r['source']]
        if not one_file(s, file_of(files, u)): continue
        if r['base'] is not None: at = u['at'] - r['base']
        elif (r['after'], r['key']) == (u['read'].get('after'), u.get('key')): at = u['read']['at']
        else: continue
        if (at - r['first']) % r['step'] or not min(r['known']) - 40 * r['step'] <= at <= max(r['known']) + 40 * r['step']: continue
        near = sorted(r['known'], key=lambda x: abs(x - at))[:5]; kinds = [m['facts'][r['known'][x]]['kind'] for x in near]; kind = max(set(kinds), key=kinds.count); group = [r['known'][x].rpartition('/')[0] for x in near]; best = max(set(group), key=group.count); spot = None
        for name in sorted(r['reads']):  # the way its neighbours are found is the surest way to this one
            w = s['read'][name]; step = w.get('step') or w['size']
            if not w.get('named') and at >= w.get('at', 0) and (at - w.get('at', 0)) % step == 0: spot = {'source': {k: v for k, v in s.items() if k != 'read'}, 'read': w, 'key': (at - w.get('at', 0)) // step}; break
        return kind, [i for i, f in m['facts'].items() if not f['places'] and (i.rpartition('/')[0] == best or f['kind'] == kind)], spot
    return '', [], None


def name_it(m, u, files, fact='', name='', kind='side', spot=None):
    """The owner knows what an unknown was: one of the facts still missing, or something new."""
    if fact and fact not in m['facts']: raise ValueError('That one isn’t in the checklist any more.')
    places = bring(m, {'sources': [{**spot['source'], 'read': {'list': spot['read']}}]}, [[0, 'list', spot['key']]]) if spot else [x] if (x := entry(m, files, u)) else []
    if not places: raise ValueError('That place can’t be used in a map: it moves about, and there’s no name near it to count from.')
    if not fact:
        if not line(name, 160): raise ValueError('Say what it was first.')
        fact = find(m, name) or new_id(m, kind if kind in KINDS else 'side', name); m['facts'].setdefault(fact, {'name': line(name, 160), 'kind': kind if kind in KINDS else 'side', 'places': []})
    f = m['facts'][fact]
    if f['places']: raise ValueError(f'“{f["name"]}” has a place already.')
    f['places'], f['sure'] = places, 'you'; f.pop('maybe', None); f.pop('argue', None); return fact


# ---------------------------------------------------------------- for sharing

def to_share(m, by=''):
    """The map as others get it: names and places. No guesses, no answers, and nothing about when anybody played."""
    out = copy.deepcopy(m)
    for f in out['facts'].values(): f.pop('maybe', None); f.pop('no', None)
    if line(by, 60): out['by'] = list(dict.fromkeys([*out['by'], line(by, 60)]))
    if any(savekit.private(x) for f in out['facts'].values() for x in (f['name'], f.get('safe', ''), *f.get('also', []))): raise ValueError('One of the names has something private in it, such as an e-mail address or your Windows name. Change it first.')
    for s in out['sources']:
        for part in str(s.get('file', '')).split('/'):
            if savekit.private(part) or savekit.number_like(part) and s.get('in') == 'steam' and part == str(s['file']).split('/')[0]: raise ValueError('The place of the save has something private in it, so it can’t be shared as it is.')
    return check(out)
