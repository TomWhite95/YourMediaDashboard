"""Learning how a game saves, while somebody plays. It goes on for as long as they like, also when their guide ticks itself already.

Every time the game writes one of the chosen files, it's laid next to the copy from before (lineup.py), and what changed is
counted, place by place. What changes nearly every time, such as the clock, is known as noise that way. Around everything that
gets ticked, by hand or because Steam unlocked it, the copies from just before and just after are kept, with what changed
between them. Nothing here ticks anything, and what has no name stays without one.

It only ever reads. What it notes stays in data/play-learn on this PC, apart from backups, and goes nowhere until the owner
makes a pack for their AI. Only forget() deletes it, and there's a limit to the room it takes: the oldest copies go first, and
what was noted about them stays.
"""
import hashlib, json, os, re, shutil, threading, time, zlib
from array import array
from pathlib import Path

import lineup, playsync as play, savekit

FOLDER = None  # set by core.py: data/play-learn
KNOWN = lambda item: True  # set by app.py: True to go on, False to leave it for now (no guide, or anti-cheat), None when the game is gone
AFTER = lambda item: None  # set by app.py: what's done with it once a session is over
RULED = lambda title, program: None  # set by app.py: stops with the reason for a game with anti-cheat
ALLOWED = lambda: True  # set by app.py: the owner's switch for all games, under Settings
LOCK = threading.RLock()
ROOM = int(os.environ.get('MEDIA_LEARN_ROOM', 100 * 1024 * 1024))  # for each game
MOST_TICKS, MOST_PLACES, MOST_NAMES, MOST_FILES = 5000, 400, 30000, 12
SETTLE = 6  # files written this many seconds after each other are one save
_open, _told, _watched = {}, {}, {}


# ---------------------------------------------------------------- what is kept, and how

def home(item): return FOLDER / str(int(item))
def there(item): return bool(FOLDER) and ((home(item) / 'learnt.z').is_file() or (home(item) / 'log.json').is_file())


def items():
    try: return [int(x.name) for x in FOLDER.iterdir() if x.name.isdigit()]
    except (OSError, AttributeError): return []


def new_ledger(size): return {'times': bytearray(size), 'last': array('H', bytes(2 * size)), 'was': bytearray(size)}


def load(item):
    """Everything about one game. Kept in memory for the two that were used last."""
    with LOCK:
        if item in _open: _open[item] = _open.pop(item); return _open[item]
        d = None
        try:
            raw = zlib.decompress((home(item) / 'learnt.z').read_bytes()); n = int.from_bytes(raw[:8], 'little'); d = json.loads(raw[8:8 + n]); at = 8 + n
            for f in books(d):
                size = f.pop('ledger', 0)
                if size: f['L'] = {'times': bytearray(raw[at:at + size]), 'last': array('H', raw[at + size:at + 3 * size]), 'was': bytearray(raw[at + 3 * size:at + 4 * size])}; at += 4 * size
        except (OSError, ValueError, TypeError, KeyError, AttributeError, zlib.error): d = older(item)
        if d is None: return None
        if 'lanes' not in d:  # noted before it could tell two playthroughs apart
            d['lanes'] = [{**new_lane(1), 'at': d['moments'][-1]['at'] if d['moments'] else 0, 'times': d['saves'], 'path': d['files'][0]['path'] if d['files'] else ''}]; d['lane'] = 1
        _open[item] = d
        while len(_open) > 2: del _open[next(iter(_open))]
        return d


def older(item):
    """What a version before 5.1 noted: its ticks, and what it saw change, as it wrote that down."""
    try: old = json.loads((home(item) / 'log.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, AttributeError): return None
    if not isinstance(old, dict) or not isinstance(old.get('files'), list): return None
    events = [e for e in old.get('events') or [] if isinstance(e, dict)]
    return {'v': 2, 'title': str(old.get('title') or ''), 'alone': old.get('alone') or False, 'plain': bool(old.get('plain')), 'names': old.get('names') or [], 'program': old.get('program'), 'since': old.get('since') or time.time(), 'off': False,
            'files': [file_of(f['path'], f.get('newest'), f.get('send')) for f in old['files'] if isinstance(f, dict) and f.get('path')], 'saves': 0, 'when': [], 'moments': [], 'windows': {},
            'events': [{'at': e['at'], 'tick': e['tick'], 'name': e.get('name', ''), 'by': 'hand', 'from': None, 'to': None} for e in events if 'tick' in e], 'earlier': events if any('found' in e for e in events) else []}


def file_of(path, newest, send, words=True, skip=(), card=''): return {'path': str(path), 'newest': bool(newest), 'send': bool(send), 'words': bool(words), 'skip': list(skip), 'stamp': None, 'sha': None, 'kind': None, 'card': card, 'steps': [], 'names': {}, 'moved': None, 'seen': 0, 'odd': 0, 'strange': 0, 'blind': False}


def store(item, d):
    """In one go, so that it is all there or not at all."""
    blobs = []
    def bare(f):
        L = f.get('L')
        if L: blobs.extend([bytes(L['times']), L['last'].tobytes(), bytes(L['was'])])
        return {**{k: v for k, v in f.items() if k != 'L'}, 'ledger': len(L['times']) if L else 0}
    files = [bare(f) for f in d['files']]; lanes = [{**l, **({'parked': {**l['parked'], 'files': [bare(f) for f in l['parked']['files']]}} if l.get('parked') else {})} for l in d['lanes']]
    head = json.dumps({**d, 'files': files, 'lanes': lanes}, ensure_ascii=False).encode(); home(item).mkdir(parents=True, exist_ok=True)
    part = home(item) / 'learnt.part'; part.write_bytes(zlib.compress(b''.join([len(head).to_bytes(8, 'little'), head, *blobs]), 3)); os.replace(part, home(item) / 'learnt.z')
    _open.pop(item, None); _open[item] = d; _told[item] = sum_up(item, d); _watched[item] = watched(d)


# ---- One playthrough is not another. In some games there's a save for each faction, or two people play. Each has notes of its own, and what's compared is always
# a save with an earlier one of the same playthrough. What comes out of it goes together again in notes(). Only one lane is open at a time: the rest is parked.
MINE, MOST_LANES = ('sha', 'L', 'moved', 'seen', 'odd', 'names', 'cut'), 24


def new_lane(n): return {'id': n, 'path': '', 'at': 0, 'times': 0, 'out': False, 'gaps': []}
def books(d): return [*d['files'], *(f for l in d.get('lanes') or [] if l.get('parked') for f in l['parked']['files'])]
def lane_of(d, n=None): return next(l for l in d['lanes'] if l['id'] == (d['lane'] if n is None else n))
def blank(): return {'sha': None, 'moved': None, 'seen': 0, 'odd': 0, 'names': {}}


def turn_to(d, n):
    """Open the notes of another playthrough."""
    if d['lane'] == n: return
    lane_of(d)['parked'] = {'moments': d['moments'], 'windows': d['windows'], 'files': [{k: f.pop(k) for k in MINE if k in f} for f in d['files']]}
    got = lane_of(d, n).pop('parked', None) or {'moments': [], 'windows': {}, 'files': []}; d['moments'], d['windows'], d['lane'] = got['moments'], got['windows'], n
    for i, f in enumerate(d['files']): f.update({**blank(), **(got['files'][i] if i < len(got['files']) else {})})


def moments_of(d, n): return d['moments'] if n == d['lane'] else (lane_of(d, n).get('parked') or {'moments': []})['moments']


def in_lane(d, n, do):
    """Do something in another playthrough's notes, and come back."""
    was = d['lane']; turn_to(d, n)
    try: return do()
    finally: turn_to(d, was)


def gap_of(f, raw, old):
    """How much of this save wasn't in that earlier one, from 0 to 1. None when they can't be compared."""
    if raw == old: return 0.
    try: (a, x), (b, y) = inside(f, old), inside(f, raw)
    except ValueError: return None
    if b is not None: return 1. if not b else 1 - lineup.alike(a, b, lineup.line_up(a, b))
    return 1 - sum(k in x and x[k] == v and type(x[k]) is type(v) for k, v in y.items()) / max(1, len(y), len(x))


def lane_for(item, d, fresh, path):
    """Which playthrough this save goes on from: the one it's most like. Another file name says little, as many games write a new file every time."""
    main = min((n for n in fresh if d['files'][n]['kind']), default=None)
    if main is None: return d['lane']
    f, raw = d['files'][main], fresh[main][0]; near, best = [], None
    copy = lambda sha: copy_of(item, sha) if sha else None
    def fits(l, gap):
        low = sorted(l['gaps']); usual = low[int(.8 * (len(low) - 1))] if low else None; here = l['path'] == path
        if usual is None: return gap <= (.8 if here else .5) or not l['gaps'] and l['times'] < 2 and gap > .8 and here
        if usual > .8: return True  # it never looks like the time before, locked perhaps: there's nothing to tell them apart by
        return gap <= max(3 * min(usual, .12) + .02, 1.3 * usual, .04, min(.5, 4 * usual) if here else 0)
    for l in sorted(d['lanes'], key=lambda l: (l['path'] != path, -l['at'])):
        ms = moments_of(d, l['id']); shas = list(dict.fromkeys(m['copies'][main] for m in reversed(ms[-4:]) if main < len(m['copies']) and m['copies'][main]))
        if not shas:
            if l['id'] == d['lane'] and len(d['lanes']) == 1: return l['id']
            continue
        gap = gap_of(f, raw, copy(shas[0]) or b'')
        if gap is None: continue
        if gap <= .05 and fits(l, gap): l['gaps'] = [*l['gaps'], round(gap, 4)][-12:]; return l['id']
        # Is it more like one from before that? Then two playthroughs were taken for one, or an older save was loaded: it goes on from there.
        older = [(g, s) for s in shas[1:] if (old := copy(s)) is not None and (g := gap_of(f, raw, old)) is not None]; low = min(older, default=None)
        if low and low[0] < .5 * gap: near.append((low[0], l, low[1]))
        near.append((gap, l, None))
    near.sort(key=lambda x: x[0] * (.6 if x[1]['path'] == path else 1))
    for gap, l, sha in near:
        if sha:
            n = add_lane(d); at = next(i for i, m in enumerate(moments_of(d, l['id'])) if main < len(m['copies']) and m['copies'][main] == sha); m = moments_of(d, l['id'])[at]; to = lane_of(d, n); to['gaps'] = [round(gap, 4)]; l['gaps'] = l['gaps'][:-1]; to['path'] = path
            to['parked'] = {'moments': [{**m, 'copies': list(m['copies'])}], 'windows': {}, 'files': [{**blank(), 'sha': c} for c in m['copies']]}; return n
        if fits(l, gap): l['gaps'] = [*l['gaps'], round(gap, 4)][-12:]; return l['id']
    if not near: return d['lane']
    return add_lane(d)


def add_lane(d):
    """One more playthrough. The oldest one that taught nothing makes room."""
    if len(d['lanes']) >= MOST_LANES:
        used = {e.get('lane') for e in d['events']}; old = min((l for l in d['lanes'] if l['id'] != d['lane'] and not l['out']), key=lambda l: (l['id'] in used, l['at']), default=None)
        if old: d['lanes'].remove(old); d['events'] = [e for e in d['events'] if e.get('lane') != old['id']]
    n = max(l['id'] for l in d['lanes']) + 1; d['lanes'].append(new_lane(n)); return n


def saves_seen(d):
    """The saves it learns from, for the page: one line for each file, the newest first."""
    out = {}
    for l in sorted(d['lanes'], key=lambda l: -l['at']):
        if not l['times']: continue
        one = out.setdefault((l['path'].lower(), l['out']), {'id': l['id'], 'name': savekit.label(l['path']).rpartition(' › ')[2].rpartition('/')[2] or 'save', 'path': l['path'], 'at': int(l['at'] * 1000), 'times': 0, 'out': bool(l['out'])}); one['times'] += l['times']
    return list(out.values())


def leave(item, n=None, path='', out=True):
    """Somebody else's save: nothing is learnt from it any more, or it's put back."""
    if not there(item): return
    with LOCK:
        d = load(item)
        if not d: return
        path = str(path or next((l['path'] for l in d['lanes'] if l['id'] == n), '')).lower(); hit = [l for l in d['lanes'] if l['id'] == n or path and l['path'].lower() == path]
        if not hit and path and out: k = add_lane(d); lane_of(d, k).update(path=path, out=True, at=time.time())
        for l in hit: l['out'] = bool(out)
        left = [l for l in d['lanes'] if not l['out']]
        if not left: left = [lane_of(d, add_lane(d))]
        turn_to(d, max(left, key=lambda l: l['at'])['id'])
        for f in d['files']: f['stamp'] = None
        store(item, d)


def sum_up(item, d):
    return {'files': saves_seen(d), 'alone': bool(d.get('alone')), 'plain': bool(d.get('plain')), 'names': d.get('names') or [], 'saves': d['saves'] + sum('found' in e for e in d.get('earlier') or ()), 'ticks': len(d['events']), 'since': int(d['since'] * 1000), 'off': bool(d.get('off')),
            'full': len(d['events']) >= MOST_TICKS, 'room': room(item), 'most': ROOM, 'blind': bool(d['files']) and all(f['blind'] for f in d['files'])}


def state(item):
    """What the guide's page shows. Asked for every few seconds, so never in the way of the work itself."""
    if not there(item): return None
    if item not in _told:
        with LOCK:
            d = load(item)
            if not d: return None
            _told[item] = sum_up(item, d)
    return dict(_told[item])


def ticks_of(item):
    """The IDs that were ticked while a save was there to learn from."""
    with LOCK:
        d = load(item) if there(item) else None; return list(dict.fromkeys(e['tick'] for e in d['events'] if e.get('from') and e.get('to') is not None)) if d else []


def room(item):
    try: return sum(x.stat().st_size for x in home(item).rglob('*') if x.is_file())
    except OSError: return 0


def copy_of(item, sha):
    try: return zlib.decompress((home(item) / 'copies' / f'{sha}.z').read_bytes())
    except (OSError, zlib.error, TypeError): return None


def keep_copy(item, raw):
    sha = hashlib.sha256(raw).hexdigest()[:24]; file = home(item) / 'copies' / f'{sha}.z'
    if not file.is_file(): file.parent.mkdir(parents=True, exist_ok=True); part = file.with_suffix('.part'); part.write_bytes(zlib.compress(raw, 6)); os.replace(part, file)
    return sha


# ---------------------------------------------------------------- starting, resting and forgetting

def allowed():
    if not ALLOWED(): raise ValueError('Learning is switched off for every game. You can switch it on in Settings, under Guides.')


def start(item, token, alone=False, find=()):
    """Learn from these files. What was learnt before stays, and goes on with them."""
    allowed()
    p = savekit.get(token); RULED(p['title'], p['program'])
    if any(not f['spot'] for f in p['files']): raise ValueError('Choose the game’s program first.')
    with LOCK:
        d = load(item) or {'v': 2, 'since': time.time(), 'files': [], 'saves': 0, 'when': [], 'moments': [], 'windows': {}, 'events': [], 'earlier': [], 'lanes': [new_lane(1)], 'lane': 1}
        d.update(title=p['title'], alone=alone, plain=any(savekit.readable(f) for f in p['files']), names=[savekit.label(f['path']) for f in p['files']][:3], program=p['program'] or d.get('program'), off=False)
        had = {f['path'].lower() for f in d['files']}  # those keep their number, as the notes go by it
        d['files'] = [*d['files'], *(file_of(f['path'], f['newest'], f['send'], f['words'], f['skip'], savekit.card_of(f['steps'])) for f in p['files'] if f['path'].lower() not in had)][:MOST_FILES]
        for f in d['files']:
            f['stamp'] = None; f.pop('stamps', None)
            for path, how in find:  # which files a guide's map means, so that it keeps to those
                if f['path'].lower() == path.lower(): f['find'] = how
        store(item, d); look(item)


def rest(item, off=True):
    """Stop for now, or go on. Everything noted stays."""
    with LOCK:
        d = load(item)
        if not d or bool(d.get('off')) == bool(off): return
        d['off'] = bool(off)
        for f in d['files']: f['stamp'] = None
        store(item, d)


def forget(item):
    with LOCK:
        for x in (_open, _told, _watched): x.pop(item, None)
        if FOLDER and home(item).is_dir(): shutil.rmtree(home(item), ignore_errors=True)


def again(item, wait=False):
    """The game starts from nothing. What changes between the old game's last save and the new one's first says nothing about any single thing, so it isn't
    counted, and no tick is laid next to it. What was learnt before stays. wait: the old game may save a few more times first, so until arrived() says
    that the new one is there, nothing counts."""
    if not there(item): return
    look(item)
    with LOCK:
        d = load(item)
        if not d: return
        d['cut'] = d['saves'] + 1; d['hold'] = 20 if wait else 0
        for e in d['events']:
            if e['to'] is None: e['from'] = None
        for f in books(d): f['cut'] = True
        store(item, d)


def arrived(item):
    """The new game is there: from its first save on, everything counts again."""
    if not there(item): return
    with LOCK:
        d = load(item)
        if d and d.get('hold'): d['hold'] = 0; store(item, d)


def follow_map(item, title, chart, folder, program):
    """Learn from the files a guide's map reads. False when there is nothing in them to learn from."""
    paths, find = [], []
    for s in chart['sources']:
        if s['format'] == 'files': continue
        try: found = play.saves(s, folder)
        except (OSError, ValueError): continue
        if found and str(found[0][2]) not in paths: paths.append(str(found[0][2])); find.append((str(found[0][2]), {'in': s['in'], 'file': s['file'], 'every': bool(s['all']), 'folder': str(folder or '')}))
    if not paths: return False
    try: token = savekit.take(paths[:MOST_FILES], title, program)
    except ValueError: return False
    if any(not f['spot'] for f in savekit.get(token)['files']) or all(f['locked'] for f in savekit.get(token)['files']): return False
    start(item, token, find=find); return True


# ---------------------------------------------------------------- ticks

def ticked(item, fresh, gone=(), by='hand'):
    """Things ticked just now, as [(id, title)] or [(id, title, when)], and ids that were unticked again. Only written down here: the next round makes sense of it."""
    if not (fresh or gone) or not ALLOWED() or not there(item) or (state(item) or {}).get('off'): return
    lines = [json.dumps({'tick': x[0], 'name': str(x[1])[:200], 'by': by, 'at': x[2] if len(x) > 2 and x[2] else time.time()}, ensure_ascii=False) for x in list(fresh)[:60]] + [json.dumps({'gone': i}) for i in list(gone)[:500]]
    try:
        with open(home(item) / 'ticks.new', 'a', encoding='utf-8') as f: f.write('\n'.join(lines) + '\n')
    except OSError: pass


def near(by): return 300 if by == 'hand' else 90


def around(d, at, by):
    """(the playthrough somebody was in at that moment, the save to compare from, the one to compare with), as far as those are there."""
    every = sorted((m['at'], l['id']) for l in d['lanes'] for m in moments_of(d, l['id']) if m['n'] >= d.get('cut', 0)); before = [x for x in every if x[0] <= at + 2]; later = next((x for x in every if x[0] > at + 2), None)
    # A save from a moment ago says which one was played. If the last one was longer ago, the next one does.
    lane = before[-1][1] if before and (at - before[-1][0] < near(by) or not later) else later[1] if later else d['lane']
    ms = moments_of(d, lane); was = [m for m in ms if m['at'] <= at + 2 and m['n'] >= d.get('cut', 0)]
    first = was[-2] if len(was) > 1 and at - was[-1]['at'] < near(by) else was[-1] if was else None
    return lane, first and first['n'], next((m['n'] for m in ms if m['at'] > at + 2), None)


def take_ticks(item, d):
    """The ticks since last time. Each belongs to the saves around it."""
    new = home(item) / 'ticks.new'; mine = home(item) / 'ticks.now'
    try:
        if not mine.is_file(): os.replace(new, mine)
        rows = [json.loads(x) for x in mine.read_text(encoding='utf-8').splitlines() if x.strip()]
    except (OSError, ValueError): rows = []
    for r in rows:
        if 'gone' in r: d['events'] = [e for e in d['events'] if e['tick'] != r['gone'] or e['by'] != 'hand']; continue
        if len(d['events']) >= MOST_TICKS or any(e['tick'] == r['tick'] for e in d['events']): continue
        # The game may have saved just before the tick, or it still will. So from the save before the last one, if that was recent, to the next one.
        # An unlock tells the moment itself, so for that only a save of a minute or so before counts as recent.
        lane, first, after = around(d, r['at'], r['by'])
        d['events'].append({'at': r['at'], 'tick': r['tick'], 'name': r['name'], 'by': r['by'], 'from': first, 'to': after, 'lane': lane})
        if first and after: in_lane(d, lane, lambda: window(item, d, first, after))
    d['events'].sort(key=lambda e: e['at'])
    return bool(rows), mine


# ---------------------------------------------------------------- one round

def split_steps(steps): return [(s, None) if isinstance(s, str) else next(iter(s.items())) for s in steps]


def inside(f, raw):
    """(the bytes, or None; {place: value}) of one copy. ValueError when it isn't what this file was before."""
    if f['kind'] in ('bytes', 'names'):
        try: b = play.unpack(raw, split_steps(f['steps']))
        except Exception as error: raise ValueError('not the expected save') from error
        return b, {json.dumps(['text', x], ensure_ascii=False): 'there' for x in list(play.texts(b))[:3000] if not savekit.private(x)} if f['kind'] == 'names' else {}
    got = savekit.examine(f['path'], raw)
    if got['kind'] != f['kind']: raise ValueError('not the expected save')
    if f['kind'] == 'lines': return None, {json.dumps(['line', x[:200]], ensure_ascii=False): 'there' for x in got['tree'][:MOST_NAMES] if x.strip() and not savekit.private(x)}
    return None, by_name(got['tree'], f['kind'], f['words'], f['skip'])


SELF = ('id', 'name', 'key', 'guid', 'uid', 'tag', 'type', 'title')


def by_name(tree, kind, words=True, skip=()):
    """{place: value}. An entry of a list that says who it is goes by that, not by its number, as lists grow."""
    out = {}
    def turn(node, at):
        if len(out) >= MOST_NAMES or len(at) > 28: return
        if isinstance(node, dict):
            for k, v in node.items():
                if (at or k not in skip) and not savekit.private(k): turn(v, at + [k])
        elif isinstance(node, list):
            who = next((k for k in SELF if len(node) > 1 and all(isinstance(x, dict) and isinstance(x.get(k), (str, int)) and not isinstance(x.get(k), bool) for x in node) and len({x[k] for x in node}) == len(node) and not any(savekit.private(x[k]) for x in node)), None)
            for i, v in enumerate(node): turn(v, at + [{who: v[who]} if who else i])
        else: out[json.dumps(at, ensure_ascii=False)] = value(at, node)
    def value(at, v):
        if v is None or isinstance(v, (bool, int, float)): return v
        text = savekit.say(v, words); last = next((k for k in reversed(at) if isinstance(k, str)), '')
        return 'text' if text[:1] == '"' and savekit.PERSON.search(last.lstrip('@')) and not any(not isinstance(k, str) for k in at) else text  # the name of whoever plays
    if kind == 'xml': return {json.dumps(list(k), ensure_ascii=False): value(list(k), v) for k, v in list(savekit.places('xml', tree, None).items())[:MOST_NAMES] if not (k and k[0] in skip) and not any(savekit.private(x) for x in k)}
    turn(tree, []); return out


def stamp_of(path):
    info = play.Prefs(path[len(play.REGISTRY):].split('/')).stat() if path.startswith(play.REGISTRY) else Path(path).stat()
    return [path, info.st_mtime_ns, info.st_size], info.st_mtime


def watched(d): return [] if d.get('off') else [{**{k: f.get(k) for k in ('path', 'newest', 'stamp', 'find')}, 'stamps': dict(f.get('stamps') or {}), 'out': left_out(d)} for f in d['files'] if not f['blind']]
def left_out(d): used = {l['path'].lower() for l in d['lanes'] if not l['out']}; return {l['path'].lower() for l in d['lanes'] if l['out']} - used


def written(f, out=()):
    """The files that were written since last time, oldest first, as [(path, stamp, when)]. Usually only the newest one counts; a guide that reads every save means all of them."""
    how = f.get('find'); every = bool(how and how['every'])
    if how:
        try: paths = [str(x[2]) for x in play.saves(how, how['folder']) if str(x[2]).lower() not in out]
        except (OSError, ValueError): paths = []
    elif not f['newest'] or f['path'].startswith(play.REGISTRY): paths = [f['path']] if f['path'].lower() not in out else []
    else:
        try: paths = [str(x) for x in sorted((x for x in Path(f['path']).parent.iterdir() if savekit.group(x) == savekit.group(f['path']) and str(x).lower() not in out and x.is_file()), key=lambda x: -x.stat().st_mtime)]
        except OSError: paths = [f['path']]
    got = []
    for path in paths[:60 if every else 1]:
        try: stamp, when = stamp_of(path)
        except OSError: continue
        if (f.get('stamps') or {}).get(path) != stamp[1:] if every else f['stamp'] != stamp: got.append((path, stamp, when))
    return got[::-1]


def now_at(d, f):
    """The newest file of this kind that isn't left out: the one the notes speak of."""
    return next((p for p, _, _ in reversed(written({**f, 'stamp': None, 'stamps': None}, left_out(d)))), f['path'])


def quiet(item):
    """Nothing to do, found out without opening the notes: this is asked every three seconds for every game."""
    if item not in _watched or (home(item) / 'ticks.new').is_file() or (home(item) / 'ticks.now').is_file(): return False
    return not any(written(f, f['out']) for f in _watched[item])


def look(item):
    """Has the game written any of its files since last time? And has anything been ticked?"""
    if not ALLOWED() or quiet(item): return
    with LOCK:
        d = load(item)
        if not d or d.get('off'): return
        rounds, changed, out = {}, False, left_out(d)
        for n, f in enumerate(d['files']):
            if f['blind']: continue
            for path, stamp, when in written(f, out):
                if 0 <= time.time() - when < 1.2: continue
                try: raw = savekit.read_file(path, f.get('card', ''))
                except ValueError: continue
                if not path.startswith(play.REGISTRY) and not f.get('card') and len(raw) != stamp[2]: continue  # in the middle of it: next time
                f['stamp'] = stamp; changed = True
                if (f.get('find') or {}).get('every'): f['stamps'] = {**(f.get('stamps') or {}), path: stamp[1:]}; rounds.setdefault((when, path), {})[n] = (raw, when, path)
                elif hashlib.sha256(raw).hexdigest()[:24] != f['sha']: rounds.setdefault((0, ''), {})[n] = (raw, when, path)
        ticks, done = take_ticks(item, d)  # those from before this save
        for key in sorted(rounds): take_save(item, d, rounds[key])
        if rounds or changed or ticks: tidy(item, d); store(item, d)
        done.unlink(missing_ok=True); _watched[item] = watched(d)


def take_save(item, d, fresh):
    if d.get('hold'): d['hold'] -= 1; d['cut'] = d['saves'] + 1
    at = min(time.time(), max(x[1] for x in fresh.values())); path = fresh[min(fresh)][2]; turn_to(d, lane_for(item, d, fresh, path)); mine = lane_of(d)
    if mine['out']: mine.update(at=at, path=path); return  # somebody else's
    if all(hashlib.sha256(x[0]).hexdigest()[:24] == d['files'][n]['sha'] for n, x in fresh.items()): mine.update(at=max(at, mine['at']), path=path); return
    last = d['moments'][-1] if d['moments'] else None
    same = bool(last) and at - last['at'] < SETTLE and not set(fresh) & set(last['new']) and not any(e['at'] > last['at'] for e in d['events'])  # the rest of the same save
    mine.update(at=at, path=path)
    if not same: mine['times'] += 1; d['saves'] += 1; d['when'].append(round(at, 1)); d['moments'].append({'n': d['saves'], 'at': at, 'copies': list(last['copies']) if last else [None] * len(d['files']), 'new': []})
    now = d['moments'][-1]; d['windows'] = {k: w for k, w in d['windows'].items() if w['to'] != now['n']}; now['copies'] += [None] * (len(d['files']) - len(now['copies'])); now['new'] += list(fresh)
    for n, (raw, *_) in fresh.items():
        f = d['files'][n]; old = copy_of(item, f['sha']) if f['sha'] else None
        if f['kind'] is None: got = savekit.examine(f['path'], raw, f.get('card', '')); f['kind'], f['steps'] = got['kind'], got['steps']
        try: b, named = inside(f, raw)
        except ValueError:  # another shape than before: only when it stays that way is it looked at anew
            f['strange'] += 1; now['copies'][n] = f['sha']
            if f['strange'] > 2: f.update(kind=None, steps=[], names={}, moved=None, strange=0, sha=None, stamp=None); f.pop('L', None)
            continue
        f['strange'] = 0
        try: a, was = inside(f, old) if old is not None else (None, None)
        except ValueError: a, was = None, None
        cut = f.get('cut', False)
        if cut and not d.get('hold'): del f['cut']
        if b is not None: bytes_moved(d, n, a, b, d['saves'], not cut)
        if not cut and (f['kind'] not in ('bytes', 'names') or f['kind'] == 'names'): names_changed(f, was, named, d['saves'])
        if f['blind']: now['copies'][n] = None; continue
        f['sha'] = now['copies'][n] = keep_copy(item, raw)
    for e in d['events']:
        if e['to'] is not None or now['at'] <= e['at'] - 2: continue
        if e.get('lane') != d['lane']:  # it was put down to the last playthrough that was saved. This is the first save since, so it belongs here
            if any(l['id'] == e.get('lane') for l in d['lanes']) and any(e['at'] - near(e['by']) < m['at'] <= e['at'] + 2 for m in moments_of(d, e['lane'])): continue
            e['lane'] = d['lane']; was = [m for m in d['moments'] if m['at'] <= e['at'] + 2 and m['n'] != now['n'] and m['n'] >= d.get('cut', 0)]; e['from'] = was[-1]['n'] if was else None
        if e['from'] is not None and now['n'] > e['from']: e['to'] = now['n']
    for a, b in {(e['from'], e['to']) for e in d['events'] if e['from'] and e['to'] and e.get('lane') == d['lane']}: window(item, d, a, b)


def bytes_moved(d, n, a, b, save, count=True):
    """Count what changed, and take everything that was noted along to where it is now."""
    f = d['files'][n]; L = f.get('L')
    if a is None or not L or len(L['times']) != len(a): f['L'] = new_ledger(len(b)); f['moved'] = len(b); return
    f['seen'] += count; blocks = lineup.line_up(a, b); like = lineup.alike(a, b, blocks)
    if like < .2 and len(b) > 64:  # nothing like it: another game, or locked anew each time
        f['odd'] += count
        if f['odd'] >= 4 and f['odd'] == f['seen']: f['blind'] = True; f.pop('L', None); return
        names = lineup.Names(a, [(b, lineup.Moves([]))])
        def to(at, size):
            got = names.reach(at); spot = lineup.follow(b, *got[:2]) if got else None
            return spot if spot is not None and spot + size <= len(b) else None
        f['L'] = new_ledger(len(b)); f['moved'] = 0; carry(d, n, to); return
    moves = lineup.Moves(blocks); size = len(b)
    if moves.still and len(a) == size: times, last, was = L['times'], L['last'], L['was']
    else:
        fresh = new_ledger(size); times, last, was = fresh['times'], fresh['last'], fresh['was']
        for i, j, m in blocks: times[j:j + m] = L['times'][i:i + m]; last[j:j + m] = L['last'][i:i + m]; was[j:j + m] = L['was'][i:i + m]
        f['L'] = fresh; f['moved'] = min(f['moved'] if f['moved'] is not None else size, next((min(i, j) for i, j, _ in blocks if i != j), min(len(a), size)))
        carry(d, n, moves.to)
    if not count: return
    mark = min(save, 65535)
    for j, m, i in lineup.runs(a, b, blocks):
        for k in range(m): times[j + k] = min(250, times[j + k] + 1)
        last[j:j + m] = array('H', [mark]) * m; was[j:j + m] = a[i:i + m]


def carry(d, n, to):
    for w in d['windows'].values():
        got = w['files'].get(str(n))
        if not got: continue
        kept = []
        for r in got['runs']:
            at = to(r[0], r[1])
            if at is None: got['lost'] = got.get('lost', 0) + 1
            else: kept.append([at, *r[1:]])
        got['runs'] = kept


def names_changed(f, was, now, save):
    if was is None: return
    book = f['names']
    for k in {**was, **now}:
        a, b = was.get(k, 'not there'), now.get(k, 'gone')
        if a == b and type(a) is type(b): continue
        if k in book: one = book[k]; one[0] += 1; one[2] = save; one[4] = b
        elif len(book) < MOST_NAMES: book[k] = [1, save, save, a, b]


# ---------------------------------------------------------------- what changed around a tick

def switch(was, now):
    """Whether it looks like something being switched on: 0 yes, 1 a small count or a single bit, 2 anything else. was and now: bytes."""
    a, b = int.from_bytes(was, 'little'), int.from_bytes(now, 'little')
    return 0 if (a, b) == (0, 1) else 1 if len(was) == 1 and (a < b < 100 or bin(a ^ b).count('1') == 1 and b > a) else 2


def telling(runs):
    """How likely each of these places is to mean something, lowest first. Switches sit among switches; noise sits among noise."""
    pages = {}
    for at, _, was, now in runs:
        a, b = bytes.fromhex(was), bytes.fromhex(now); one = pages.setdefault(at // 128, [0, 0]); one[0] += 1; one[1] += len(a) == 1 and max(a[0], b[0]) <= 1
    def rank(r):
        near = [pages[k] for k in (r[0] // 128 - 1, r[0] // 128, r[0] // 128 + 1) if k in pages]; total = sum(m[0] for m in near)
        return switch(bytes.fromhex(r[2]), bytes.fromhex(r[3])) + (0 if total < 4 or sum(m[1] for m in near) >= .5 * total else 3 if total < 60 else 6)
    return rank


def window(item, d, first, last):
    """What changed between two saves, noted once however many ticks fall in it."""
    key = f'{first}-{last}'
    if key in d['windows'] or first == last: return d['windows'].get(key)
    a, b = (next((m for m in d['moments'] if m['n'] == x), None) for x in (first, last))
    if not a or not b: return None
    out = {}
    for n, f in enumerate(d['files']):
        old, new = (m['copies'][n] if n < len(m['copies']) else None for m in (a, b))
        if not old or not new or old == new or f['blind']: continue
        x, y = copy_of(item, old), copy_of(item, new)
        if x is None or y is None: continue
        try: (xb, xn), (yb, yn) = inside(f, x), inside(f, y)
        except ValueError: continue
        got = {'runs': [], 'more': 0, 'named': {}}
        if xb is not None:
            rows = lineup.runs(xb, yb, lineup.line_up(xb, yb)); times = f.get('L', {}).get('times') or b''
            if new != f['sha']:  # the file has moved on since: say it as it is now
                now = copy_of(item, f['sha']); zb = inside(f, now)[0] if now else None
                to = lineup.Moves(lineup.line_up(yb, zb)).to if zb is not None else lambda at, n: None
            else: to = lambda at, n: at
            found = [[p, m, xb[i:i + min(m, 16)].hex(), yb[j:j + min(m, 16)].hex()] for j, m, i in rows if (p := to(j, m)) is not None]
            rank = telling(found); found.sort(key=lambda r: (rank(r), max(times[r[0]:r[0] + r[1]], default=0), r[1], r[0])); got['runs'], got['more'] = sorted(found[:MOST_PLACES]), max(0, len(found) - MOST_PLACES)
        names = {k: [xn.get(k, 'not there'), yn.get(k, 'gone')] for k in {**xn, **yn} if xn.get(k, play.GONE) != yn.get(k, play.GONE)}
        got['named'] = dict(sorted(names.items(), key=lambda kv: (f['names'].get(kv[0]) or [0])[0])[:MOST_PLACES]); got['more'] += max(0, len(names) - MOST_PLACES)
        out[str(n)] = got
    d['windows'][key] = {'from': first, 'to': last, 'files': out}; return d['windows'][key]


def tidy(item, d):
    """Only the copies that are still of use, and never more than there's room for."""
    waits_ = {e['from'] for e in d['events'] if e['from'] and e['to'] is None}; each = [d, *(l['parked'] for l in d['lanes'] if l.get('parked'))]
    def keep():
        for p in each:
            used = {x for w in p['windows'].values() if not w.get('thin') for x in (w['from'], w['to'])}; tail = {m['n'] for i, m in enumerate(reversed(p['moments'])) if i < 3 or i < 12 and p['moments'][-1]['at'] - m['at'] < 1800}  # Steam's website can tell about an unlock long after
            p['moments'] = [m for m in p['moments'] if m['n'] in used | tail | waits_]
        want = {c for p in each for m in p['moments'] for c in m['copies'] if c} | {f['sha'] for f in books(d) if f.get('sha')}; size = 0
        try: files = list((home(item) / 'copies').iterdir())
        except OSError: return 0
        for x in files:
            if x.name[:-2] in want and x.suffix == '.z': size += x.stat().st_size
            else: x.unlink(missing_ok=True)
        return size
    size = keep()
    for w in sorted((w for p in each for w in p['windows'].values()), key=lambda w: w['from']):
        if size <= ROOM: break
        if not w.get('thin'): w['thin'] = True; size = keep()


# ---------------------------------------------------------------- what it comes to

def noisy(times, saves): return times >= 4 and times >= .4 * saves


def in_turn(rows):
    """Among those that are equally likely, one from every part of the file in turn, so that no part takes all the room."""
    out, i = [], 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j][0] == rows[i][0]: j += 1
        parts, turn = {}, []
        for r in rows[i:j]: k = (r[4], r[3] // 4096); turn.append((parts.get(k, 0) // 4, len(turn), r)); parts[k] = parts.get(k, 0) + 1
        out += [r for _, _, r in sorted(turn, key=lambda t: t[:2])]; i = j
    return out


def covered(f, chart, raw):
    """What the guide's own map reads in this file already: (bytes as [from, to), names)."""
    spans, names = [], set()
    if not chart or not raw: return spans, names
    for s in chart['sources']:
        if s['format'] in ('tables', 'bytes') and f['kind'] in ('bytes', 'names') and s['items']:
            try: b = play.unpack(raw, s['unpack']); spans += [(first // 8, (first + many + 7) // 8) for _, _, first, many in play.spots(b, s)]
            except Exception: continue
        elif s['format'] == 'lines' and s['items']: names |= {k for _, keys, _ in s['items'].values() for k in keys}
        elif s['format'] in play.TREES and s['items']:
            for name, key, _ in s['items'].values(): w = s['read'][name]; names.add(json.dumps([*w['at'], *(key if w['by'] == 'path' else [{str(w['id'][-1]): key}] if w['by'] == 'id' else [key]), *w['field']], ensure_ascii=False))
    return sorted(spans), names


def said(b): return ' '.join(f'{x}' for x in b) if len(b) <= 8 else b.hex(' ')


def notes(item, chart=None):
    """Everything learnt so far, put in order: what changed with each tick, and what else happened that has no name yet."""
    with LOCK:
        look(item); d = load(item)
        if not d: raise ValueError('Nothing has been learnt for this game.')
        main = d['lane']; got = notes_of(item, d, chart); pages = {main: got.pop('pages')}
        for l in list(d['lanes']):
            if l['id'] == main or l['out'] or not l['times']: continue
            one = in_lane(d, l['id'], lambda: notes_of(item, d, chart)); pages[l['id']] = one.pop('pages'); join(d, got, one, pages[main])
        if len(pages) > 1: settle(got, pages, main)
        return got


def spot_in(page, p):
    """Where a place that was seen in one playthrough is in another one's save: {file, at}, or None when there's no telling."""
    b = page[p['file']]['b'] if p['file'] < len(page) else None
    if b is None or not p.get('read'): return None
    at = lineup.follow(b, p['read'], p['key']); return at if at is not None and 0 <= at <= len(b) - p.get('size', 1) else None


def join(d, got, one, page):
    """Put what another playthrough taught next to the rest. Its places are said as they are in the save that was played last, as that's the one everybody looks in afterwards."""
    def moved(p):
        if 'at' not in p: return p
        at = spot_in(page, p); return None if at is None or not p.get('sure') else {**p, 'at': at, 'mapped': any(x < at + p['size'] and at < y for x, y in page[p['file']]['spans'])}
    for t in one['ticks']:
        if any(x['tick'] == t['tick'] for x in got['ticks']): continue
        rows = [moved(p) for p in t['places']]; got['ticks'].append({**t, 'clear': bool(t['clear'] and rows and rows[0]), 'places': [p for p in rows if p], 'more': t['more'] + sum(p is None for p in rows)})
    had = {(u['file'], u.get('at', u['say'])) for u in got['unknown']}
    for u in one['unknown']:
        if (p := moved(u)) and (k := (p['file'], p.get('at', p['say']))) not in had and len(got['unknown']) < 3000: had.add(k); got['unknown'].append(p)
    got['unknowns'] = max(got['unknowns'], len(got['unknown'])); got['noise'] = max(got['noise'], one['noise'])


def settle(got, pages, main):
    """What changes all the time in one playthrough means nothing in another one either. And one place can't belong to two ticks."""
    def loud(p):
        for page in pages.values():
            if 'at' in p:
                at = spot_in(page, p); f = page[p['file']] if p['file'] < len(page) else None
                if at is not None and f['times'] and noisy(max(f['times'][at:at + p['size']], default=0), f['saves']): return True
            elif p['file'] < len(page) and noisy((page[p['file']]['book'].get(p['say']) or [0])[0], page[p['file']]['saves']): return True
        return False
    whose = {}
    for t in got['ticks']:
        first = t['places'][0] if t['places'] else None; t['places'] = [p for p in t['places'] if not loud(p)]; t['clear'] = bool(t['clear'] and first and t['places'] and t['places'][0] is first)
        if t['clear']: whose.setdefault((first['file'], first.get('at', first['say'])), []).append(t)
    for ts in whose.values():
        if len(ts) > 1:
            for t in ts: t['clear'] = False
    got['ticks'].sort(key=lambda t: t['at']); seen = set(whose); got['unknown'] = [u for u in got['unknown'] if (u['file'], u.get('at', u['say'])) not in seen and not loud(u)]


def notes_of(item, d, chart=None):
    """notes() for the playthrough that's open."""
    if d:
        mine = [e for e in d['events'] if e.get('lane', d['lane']) == d['lane'] or not any(l['id'] == e.get('lane') for l in d['lanes'])]; saves = lane_of(d)['times']
        last = d['moments'][-1]['n'] if d['moments'] else 0
        extra = {(e['from'], last): window(item, {**d, 'windows': dict(d['windows'])}, e['from'], last) for e in mine if e['from'] and e['to'] is None and e['from'] != last}  # nothing was saved after it yet
        files = []
        for n, f in enumerate(d['files']):
            raw = copy_of(item, f['sha']) if f['sha'] else None; b = None
            if raw is not None and f['kind'] in ('bytes', 'names'):
                try: b = inside(f, raw)[0]
                except ValueError: b = None
            others = []
            if b is not None:
                for sha in dict.fromkeys(m['copies'][n] for m in d['moments'][:-1] if n < len(m['copies']) and m['copies'][n]):
                    if len(others) == 4 or sha == f['sha']: continue
                    try: others.append(inside(f, copy_of(item, sha) or b'')[0])
                    except ValueError: pass
            spans, names = covered(f, chart, raw); files.append({'b': b, 'where': lineup.Names(b, [(x, lineup.Moves(lineup.line_up(b, x))) for x in others], f['moved'] or 0) if b is not None else None, 'spans': spans, 'names': names})
        def in_map(n, at, size): return any(x < at + size and at < y for x, y in files[n]['spans'])
        def place(n, at, size, was, now, times, last=0):
            got = files[n]['where'].reach(at); way = files[n]['where'].reach(at, True) if got and 'after' not in got[0] else None
            return {**({'better': [way[0], way[1]]} if way and way[2] else {}), 'file': n, 'at': at, 'size': size, 'say': lineup.told(got, at), 'read': got and got[0], 'key': got and got[1], 'sure': bool(got and got[2]), 'was': was, 'now': now, 'times': times, 'mapped': in_map(n, at, size), **({'when': d['when'][last - 1]} if 0 < last <= len(d['when']) else {})}
        seen = {}
        for w in [*d['windows'].values(), *[x for x in extra.values() if x]]:
            for n, got in w['files'].items():
                for r in got['runs']: seen[(n, r[0])] = seen.get((n, r[0]), 0) + 1
                for k in got['named']: seen[(n, k)] = seen.get((n, k), 0) + 1
        sets = []
        for e in mine:
            w = d['windows'].get(f'{e["from"]}-{e["to"]}') if e['to'] else extra.get((e['from'], last)); rows, more = [], 0
            for n, got in (w or {'files': {}})['files'].items():
                f = d['files'][int(n)]; L = f.get('L'); more += got['more'] + got.get('lost', 0); rank = telling(got['runs'])
                for at, size, was, now in got['runs']:
                    times = max(L['times'][at:at + size], default=0) if L else 0
                    if noisy(times, saves): continue
                    rows.append((rank([at, size, was, now]) + (0 if times == 1 else 2 if times else 4) + seen[(n, at)] - 1, times, size, at, int(n), said(bytes.fromhex(was)) + (' …' if size > 16 else ''), said(bytes.fromhex(now)) + (' …' if size > 16 else ''), None))
                for k, (was, now) in got['named'].items():
                    times = (f['names'].get(k) or [1])[0]
                    if noisy(times, saves): continue
                    rows.append((times + seen[(n, k)] - 2 + (0 if f['kind'] != 'names' else 1 if re.search(r'[a-z]{3}.*[_\d ]|[A-Z][a-z]{3}', k[9:]) else 6), times, 1, 0, int(n), was, now, k))
            rows.sort(key=lambda r: (r[0], r[2], r[4], r[3])); more += max(0, len(rows) - 200); rows = in_turn(rows)[:200]
            where = {r: files[r[4]]['where'].reach(r[3]) for r in rows if r[7] is None}  # what no map could point at comes last
            rows = sorted(((r[0] + (2 if r in where and not (where[r] and where[r][2]) else 0), *r[1:]) for r in rows), key=lambda r: r[0]); sets.append((e, w, rows, more))
        # What clearly belongs to one tick can't be another one's. What's left between two stays open, and is listed without a name too.
        spot = lambda r: (r[4], r[7] if r[7] is not None else r[3]); known = set(play.covers(chart)) if chart else set(); best = [{spot(r) for r in rows if r[0] == rows[0][0]} if e['tick'] not in known else set() for e, _, rows, _ in sets]; mine, open_ = {}, set()
        # Two ticks in one go, and one thing that fits both: it only belongs to the first when the other one has something of its own that fits as well.
        bases = [{spot(r): r[0] - seen.get((str(r[4]), spot(r)[1]), 1) for r in rows} for _, _, rows, _ in sets]; often = {}
        for base in bases:
            for x in base: often[x] = often.get(x, 0) + 1
        for i, base in enumerate(bases):
            alone = min((v for x, v in base.items() if often[x] == 1), default=99)
            for x, v in base.items():
                if often[x] > 1 and v < alone and v <= min(base.values()): open_.add(x)
        while True:
            sure = {n: next(iter(left)) for n, group in enumerate(best) if n not in mine and len(left := group - set(mine.values())) == 1 and not left & open_ and len(group) <= 12}
            both = {s for s in sure.values() if list(sure.values()).count(s) > 1}  # two ticks and one place: whose it is stays open
            if both: sure = {n: s for n, s in sure.items() if s not in both}; open_ |= both
            if not sure: break
            mine.update(sure)
        used = set(mine.values()); ticks = []
        for i, (e, w, rows, more) in enumerate(sets):
            rows.sort(key=lambda r: r[0] + (5 if spot(r) in used and mine.get(i) != spot(r) else 0)); more += max(0, len(rows) - 60)
            ticks.append({'at': e['at'], 'tick': e['tick'], 'name': e['name'], 'by': e['by'], 'saved': e['to'] is not None, 'copies': bool(w) and not w.get('thin'), 'more': more, 'clear': i in mine,
                          'places': [place(n, at, size, was, now, times, d['files'][n]['L']['last'][at] if d['files'][n].get('L') and at < len(d['files'][n]['L']['last']) else 0) if k is None else {'file': n, 'say': k, 'was': was, 'now': now, 'times': times, 'mapped': k in files[n]['names']} for _, times, size, at, n, was, now, k in rows[:60]]})
        unknown, noise = [], 0
        for n, f in enumerate(d['files']):
            L, b = f.get('L'), files[n]['b']
            if L and b is not None and len(L['times']) == len(b):
                top = max(4, int(.4 * saves) + 1); noise += sum(m.end() - m.start() for m in re.finditer(b'[' + re.escape(bytes([min(top, 250)])) + b'-\xff]+', bytes(L['times']), re.S))
                once = [(m.start(), m.end() - m.start()) for m in re.finditer(rb'[\x01-\x03]+', bytes(L['times']), re.S)]; rank = telling([(at, size, L['was'][at:at + size].hex(), b[at:at + size].hex()) for at, size in once if size <= 8])
                for at, size in once:
                    if size <= 8 and not in_map(n, at, size) and (n, at) not in used: times = max(L['times'][at:at + size]); unknown.append((rank((at, size, L['was'][at:at + size].hex(), b[at:at + size].hex())) + times - 1, times, L['last'][at], n, at, size, said(L['was'][at:at + size]), said(b[at:at + size])))
            for k, (times, first, at_, was, now) in f['names'].items():
                if noisy(times, saves): noise += 1
                elif times <= 3 and k not in files[n]['names'] and (n, k) not in used: unknown.append((times - 1, times, at_, n, k, 1, was, now))
        unknown.sort(key=lambda u: (u[0], u[5], u[2])); when = lambda save: d['when'][save - 1] if 0 < save <= len(d['when']) else None
        pages = [{'b': x['b'], 'spans': x['spans'], 'times': bytes(f['L']['times']) if f.get('L') and x['b'] is not None and len(f['L']['times']) == len(x['b']) else b'', 'book': f['names'], 'saves': saves} for f, x in zip(d['files'], files)]
        return {'pages': pages, 'title': d['title'], 'saves': d['saves'], 'since': d['since'], 'noise': noise, 'ticks': ticks, 'earlier': d.get('earlier') or [], 'unknowns': len(unknown),
                'unknown': [{**(place(n, at, size, was, now, times) if type(at) is int else {'file': n, 'say': at, 'was': was, 'now': now, 'times': times}), 'when': when(save)} for _, times, save, n, at, size, was, now in unknown[:3000]]}


def to_token(item, title='', chart=None):
    """Everything learnt, ready for a pack: the files as they are now, and what happened."""
    d = load(item) if FOLDER else None
    if not d: raise ValueError('Nothing has been learnt for this game.')
    got = notes(item, chart); d = load(item); there_ = [now_at(d, f) for f in d['files']]; token = savekit.take(there_, title or d['title'], d['program']); p = savekit.get(token)
    p['learnt'] = got; p['played'] = [*got['earlier'], *got['ticks']]
    for f, was in zip(p['files'], d['files']): f['send'] = was['send'] or f['kind'] in ('bytes', 'names')
    return token


# ---------------------------------------------------------------- games somebody hasn't played yet: their save is looked for until it is there

FIND = lambda key: None  # set by app.py: the game with that title that has a guide without a map, as its number


def plain(title): return ' '.join(re.findall(r'\w+', str(title or '').lower()))[:150]


def waits():
    try: d = json.loads((FOLDER / 'waiting.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError): return {}
    return d if isinstance(d, dict) else {}


def wait(title, called='', appid=0):
    """Look out for the first save of this game. `called` is what to look for, when that's only an expansion."""
    if not plain(title): raise ValueError('Type the name of the game first.')
    with LOCK:
        d = waits(); d.pop(plain(title), None); d[plain(title)] = {'called': str(called or title)[:250], 'appid': int(appid or 0), 'since': time.time()}; keep(dict(list(d.items())[-40:]))


def unwait(title):
    with LOCK:
        d = waits()
        if d.pop(plain(title), None): keep(d)


def keep(d):
    FOLDER.mkdir(parents=True, exist_ok=True); part = FOLDER / 'waiting.part'; part.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); os.replace(part, FOLDER / 'waiting.json')


def likely(called, appid, title, since):
    """The files that hold progress, among those written since then."""
    known = play.remembered(title); found = savekit.look_for(called, appid, (known or [None])[0]); files, own = found['files'], found['own']
    ticks = [n for n in sorted(savekit.picks(found)) if files[n][3] >= since - 5 and (len(found['parts']) < 2 or files[n][4] in ('', None, found['part']))]
    return [files[n][0] for n in ticks][:6], (known or [None])[0] or next((x for h in own if (x := savekit.program_in(h))), None)


def seek():
    """One round for the games that wait, and for what was found lately: a settings file often comes before the save itself."""
    if not ALLOWED(): return
    for key, w in waits().items():
        item = FIND(key)
        if not item: continue
        paths, program = likely(w['called'], w['appid'], key, w['since'])
        if not paths: continue
        token = savekit.take(paths, w['called'], program)
        if any(not f['spot'] for f in savekit.get(token)['files']): continue
        if all(f['locked'] for f in savekit.get(token)['files']):
            with LOCK:
                d = waits()
                if key in d and not d[key].get('locked'): d[key]['locked'] = True; keep(d)
            continue
        with LOCK:
            if key in waits(): start(item, token, {'called': w['called'], 'appid': w['appid'], 'key': key, 'since': w['since']}); unwait(key)
    for item in items():
        d = load(item); w = d and d.get('alone')
        if not isinstance(w, dict) or d.get('off') or time.time() - d['since'] > 14 * 86400: continue
        paths, program = likely(w['called'], w['appid'], w['key'], w['since'])
        if not paths or paths[0] in [f['path'] for f in d['files']]: continue
        token = savekit.take(paths, w['called'], program)
        if any(not f['spot'] for f in savekit.get(token)['files']): continue
        start(item, token, w)


def watch():
    n = 0; every = 2 if os.environ.get('MEDIA_LEARN_TEST') else 40
    while True:
        n += 1
        if n % every == 0:
            try: seek()
            except Exception as error: print('Looking for a save failed:', type(error).__name__)
        time.sleep(1 if os.environ.get('MEDIA_LEARN_TEST') else 3)
        for item in items():
            try:
                here = KNOWN(item)
                if here: look(item); AFTER(item)
                elif here is None: forget(item)
            except Exception as error: print('Learning from a save failed:', type(error).__name__)
