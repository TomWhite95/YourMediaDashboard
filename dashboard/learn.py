"""Learning how a game saves, while somebody plays: for saves with no names in them, and for guides that are ticked by hand.

Every time the game writes one of the chosen files, what changed is noted, with the time. So is every tick in the guide. An AI
can tell from the two together what each place in the file means. It only ever reads. What it notes stays in the dashboard's
data folder on this PC, apart from backups, and goes nowhere until the owner makes a pack for their AI.
"""
import json, os, re, shutil, threading, time
from pathlib import Path

import playsync as play, savekit

FOLDER = None  # set by app.py: data/play-learn
KNOWN = lambda item: True  # set by app.py: is that game still there, with its guide?
LOCK = threading.RLock()
MOST_EVENTS, MOST_CHANGES = 400, 600


def home(item): return FOLDER / str(int(item))


def load(item):
    try: d = json.loads((home(item) / 'log.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, AttributeError): return None
    return d if isinstance(d, dict) and isinstance(d.get('files'), list) else None


def store(item, d):
    part = home(item) / 'log.part'; part.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); os.replace(part, home(item) / 'log.json')


RULED = lambda title, program: None  # set by app.py: stops with the reason for a game with anti-cheat


def start(item, token, alone=False):
    p = savekit.get(token); RULED(p['title'], p['program'])
    if any(not f['spot'] for f in p['files']): raise ValueError('Choose the game’s program first.')
    with LOCK:
        stop(item); home(item).mkdir(parents=True)
        for n, f in enumerate(p['files']): (home(item) / f'{n}.last').write_bytes(f['raw'])
        store(item, {'title': p['title'], 'alone': alone, 'plain': any(savekit.readable(f) for f in p['files']), 'names': [savekit.label(f['path']) for f in p['files']][:3], 'program': p['program'], 'since': time.time(), 'files': [{'path': f['path'], 'newest': f['newest'], 'send': f['send'], 'stamp': None} for f in p['files']], 'events': []})


def stop(item):
    with LOCK:
        if FOLDER and home(item).is_dir(): shutil.rmtree(home(item), ignore_errors=True)


def items():
    try: return [int(x.name) for x in FOLDER.iterdir() if x.name.isdigit()]
    except (OSError, AttributeError): return []


def state(item):
    d = load(item) if FOLDER else None
    if not d: return None
    return {'alone': bool(d.get('alone')), 'plain': bool(d.get('plain')), 'names': d.get('names') or [], 'saves': sum('found' in e for e in d['events']), 'ticks': sum('tick' in e for e in d['events']), 'since': int(d['since'] * 1000), 'full': len(d['events']) >= MOST_EVENTS}


def ticked(item, fresh, gone=()):
    """Things ticked in the guide by hand just now, as [(id, title)], and ids that were unticked again."""
    if not (fresh or gone): return
    with LOCK:
        d = load(item)
        if not d: return
        d['events'] = [e for e in d['events'] if e.get('tick') not in gone]
        for i, name in fresh[:60]:
            if len(d['events']) < MOST_EVENTS: d['events'].append({'at': time.time(), 'tick': i, 'name': str(name)[:200]})
        store(item, d)


# ---- games somebody hasn't played yet: their save is looked for until it is there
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
        if not isinstance(w, dict) or time.time() - d['since'] > 14 * 86400: continue
        paths, program = likely(w['called'], w['appid'], w['key'], w['since'])
        if not paths or paths[0] in [f['path'] for f in d['files']]: continue
        token = savekit.take(paths, w['called'], program)
        if any(not f['spot'] for f in savekit.get(token)['files']): continue
        with LOCK:
            ticks = [e for e in (load(item) or {}).get('events', []) if 'tick' in e]; start(item, token, w); d = load(item); d['events'] = ticks; store(item, d)


def look(item):
    """One round: has the game written any of its files since last time?"""
    with LOCK:
        d = load(item)
        if not d or len(d['events']) >= MOST_EVENTS: return
        found, changed = {}, False
        for n, f in enumerate(d['files']):
            path = savekit.newest_like(f)
            try: info = play.Prefs(path[len(play.REGISTRY):].split('/')).stat() if path.startswith(play.REGISTRY) else Path(path).stat()
            except OSError: continue
            stamp = [path, info.st_mtime_ns, info.st_size]
            if f['stamp'] == stamp or 0 <= time.time() - info.st_mtime < 1.2: continue
            first = f['stamp'] is None; f['stamp'] = stamp; changed = True
            try: raw = savekit.read_file(path)
            except ValueError: continue
            last = home(item) / f'{n}.last'; old = last.read_bytes() if last.is_file() else b''
            if raw == old: continue
            last.write_bytes(raw)
            if not old: continue
            got = savekit.differs(savekit.examine(f['path'], old), savekit.examine(path, raw))
            for k, (a, b) in list((got or {'the file': ('one shape', 'another')}).items())[:MOST_CHANGES]: found[f'{n}|{k}'] = [a, b]
        if found: d['events'].append({'at': time.time(), 'found': found})
        if changed: store(item, d)


def to_token(item, title=''):
    """Everything learnt, ready for a pack: the files as they are now, and what happened."""
    d = load(item)
    if not d: raise ValueError('Nothing has been learnt for this game.')
    look(item); d = load(item); there = [savekit.newest_like(f) for f in d['files']]; token = savekit.take(there, title or d['title'], d['program']); p = savekit.get(token)
    p['played'] = [{'at': e['at'], 'found': {(int(k.split('|', 1)[0]), k.split('|', 1)[1]): tuple(v) for k, v in e['found'].items()}} if 'found' in e else e for e in d['events']]
    for f, was in zip(p['files'], d['files']): f['send'] = was['send'] or f['kind'] in ('bytes', 'names')
    return token


def watch():
    n = 0; every = 2 if os.environ.get('MEDIA_LEARN_TEST') else 40
    while True:
        n += 1
        if n % every == 0:
            try: seek()
            except Exception as error: print('Looking for a save failed:', type(error).__name__)
        time.sleep(1 if os.environ.get('MEDIA_LEARN_TEST') else 3)
        for item in items():
            try: look(item) if KNOWN(item) else stop(item)
            except Exception as error: print('Learning from a save failed:', type(error).__name__)
