"""Guide builder mode: listen to a game's saves while somebody plays, and let them say in a few words what they just did.

Save first, then report. Every report gets the save from before and the one from after, so what changed belongs to that one thing.
It looks for itself first: a save that is packed is opened, and names with a value ("TRAINING_OBJ1, state 3") are listed. When what
was reported changes such a value the same way each time, that value means done, for every name that is stored like it.

It only ever reads. Copies stay in data/guide-builder on this PC, apart from backups, until they are forgotten. Nothing goes to an
AI until the owner makes the pack.
"""
import difflib, hashlib, json, os, re, shutil, threading, time, zlib
from collections import Counter
from pathlib import Path

import learn, playsync as play, savekit
import catalogue, gamestats, lineup

FOLDER = None                    # set when the dashboard starts: data/guide-builder
GAME = lambda item: None         # set when the dashboard starts: {'title', 'appid'} of a game that is there, or None
RULED = lambda title: ''         # set when the dashboard starts: why a game can't be read, such as anti-cheat
UNLOCKS = lambda appid: None     # set when the dashboard starts: {name: when} of what Steam says is unlocked, or None
LOCK = threading.RLock()
ROOM, KEEP = 120 << 20, 400      # how much the copies may take, and how many saves are remembered
TELLING = re.compile(r'stat|done|complet|finish|unlock|beat|clear|won', re.I)
QUICK = bool(os.environ.get('MEDIA_LEARN_TEST'))
KINDS = {'start': 'Starting point', 'objective': 'Completed an objective', 'mission': 'Finished a mission', 'found': 'Found a collectible', 'kill': 'Killed an enemy', 'shot': 'Fired a weapon', 'hurt': 'Got hurt', 'reload': 'Reloaded', 'nothing': 'Nothing happened', 'other': '', 'steam': ''}
DONE = ('objective', 'mission', 'found')   # what a guide ticks. The others only help to find the way in a save without names
WANT = {'objective': 2, 'mission': 1, 'found': 1, 'nothing': 1, 'shot': 3, 'hurt': 3, 'kill': 3, 'reload': 2}
_seen, _maybe, _read, _looked = {}, {}, {}, {}
_diffs, _parts, _trail = {}, {}, {}   # what two saves differ in, that sorted by kind, and what the saves so far did: a save never changes again, so once is enough
_quiet = {}   # how many saves in a row nobody said anything about
WAKE = lambda: None   # Your Overlay is waiting for news: it needn't wait any longer
_notes, _said = {}, {}
MOST_PLACES = 1500000   # how many names with their values stay in memory, for all games together
RECENT = 120        # a save this fresh is the one that belongs to what you say now, when a game saves by itself
MANY = 8            # how many reports may wait for one save


def home(item): return FOLDER / str(int(item))
catalogue.HOME = lambda item: home(item)


def load(item):
    try: d = json.loads((home(item) / 'log.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, AttributeError): return None
    return whole(d) if isinstance(d, dict) and isinstance(d.get('saves'), list) and isinstance(d.get('reports'), list) else None


def whole(d): d = once(d); apart_files(d); return d


def same(s, name, sha, at): return s['sha'] == sha and s['name'] == name and abs(s['at'] - at) < 1


def once(d):
    """Every save one time. Until 11.21 they were all taken again each time the dashboard started."""
    keep, to = {}, {}
    for s in d['saves']: to[s['n']] = keep.setdefault((s['name'], s['sha'], round(s['at'], 3)), s)['n']
    if len(keep) == len(d['saves']): return moved_back(d)
    d['saves'] = list(keep.values()); ns = [s['n'] for s in d['saves']]
    for r in d['reports']:
        for k in ('from', 'to', 'after'): r[k] = to.get(r[k], r[k])
        if r['to'] and r['from'] is not None and r['from'] >= r['to']: r['from'] = max((n for n in ns if n < r['to']), default=r['from'])
    d['reports'].sort(key=lambda x: (x['to'] or 10 ** 9, x['n'])); return moved_back(d)


def moved_back(d):
    """What somebody says is always about the save that just happened, and everything before it. 11.21 and 11.22 could keep it for the
    next save instead, and then everything after it slid along too. Those go back to the save they were said after. Once."""
    if d.get('v') == 2: return d
    start = next((r['to'] for r in d['reports'] if r['kind'] == 'start'), None); begun = event_end(d, start) if start else 0; changed = False; have = {s['n'] for s in d['saves']}
    for r in d['reports']:
        if 'detail' in r and r['kind'] not in ('start', 'steam') and r.get('after') in have and r['after'] > begun and (r['to'] is None or r['to'] > event_end(d, r['after'])): r['to'] = r['after']; changed = True
    if changed: again_from(d); d['reports'].sort(key=lambda x: (x['to'] or 10 ** 9, x['n']))
    d['v'] = 2; return d


def apart_files(d):
    """Two files of one kind in one folder that the game writes together, such as save.dat and save_add.dat, are each a save of their own. Slots aren't: those come one at a time."""
    changed = False
    for w, one in enumerate(list(d['watch'])):
        if one['name']: continue
        mine = [s for s in d['saves'] if s['w'] == w]; pairs = Counter()
        for x, y in zip(mine, mine[1:]):
            if x['name'] != y['name'] and abs(x['at'] - y['at']) < 2: pairs[frozenset((x['name'], y['name']))] += 1
        for name in sorted({n for p, many in pairs.items() if many > 1 for n in p}):
            if len(d['watch']) >= 10: break
            d['watch'].append({**one, 'name': name}); changed = True
            for s in mine:
                if s['name'] == name: s['w'] = len(d['watch']) - 1
    return changed


def store(item, d):
    at = home(item); at.mkdir(parents=True, exist_ok=True); part = at / 'log.part'
    part.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); os.replace(part, at / 'log.json')


def items():
    try: return [int(x.name) for x in FOLDER.iterdir() if x.name.isdigit() and (x / 'log.json').is_file()]
    except (OSError, AttributeError): return []


def on(item):
    if not FOLDER or not (home(item) / 'log.json').is_file(): return False
    d = load(item); return bool(d and d['on'])


def used(item):
    """When something last happened with it, or 0 when it isn't listening."""
    try: return int((home(item) / 'log.json').stat().st_mtime * 1000) if on(item) else 0
    except OSError: return 0


def front(item, overlay=True):
    """Whether the game's page is the builder: until a guide was made from it. One that has a guide already keeps it, except in the overlay."""
    d = load(item) if FOLDER and (home(item) / 'log.json').is_file() else None
    if not d or not d['on'] or d.get('keep'): return False
    game = GAME(item) or {}; made = game.get('guide') or 0
    if made and not overlay: return False
    return not (d.get('packed') and made > d['packed'])


def start(item, steam=None, made=None):
    game = GAME(item)
    if not game: raise ValueError('Add the game to your library first.')
    why = RULED(game['title'])
    if why: raise ValueError(why)
    with LOCK:
        d = load(item) or {'title': game['title'], 'appid': game['appid'], 'since': time.time(), 'watch': [], 'saves': [], 'reports': [], 'next': 1, 'v': 2}
        d.pop('keep', None); d.update(on=True, title=game['title'], appid=game['appid'] or d.get('appid') or 0)
        if d.pop('packed', None): d.pop('said', None)
        if not d['watch']: d['since'] = time.time()
        if steam is not None: d['steam'] = bool(steam)
        if isinstance(made, dict): d['make'] = {k: v for k, v in made.items() if k in ('upgrade', 'basis', 'want', 'restyle', 'achievements', 'site')} if len(json.dumps(made)) < 9000 else {}
        store(item, d); _seen.pop(item, None)


def change(item, **what):
    with LOCK:
        d = need(item); d.update(what); store(item, d); return d


def finish(item):
    """The guide that was made here is turned on, so listening stops and everything is as it was before. What was said is kept."""
    d = load(item)
    if d and d['on'] and d.get('packed'): change(item, on=False); WAKE()


def need(item):
    d = load(item)
    if not d: raise ValueError('Turn on guide builder mode for this game first.')
    return d


def forget(item):
    with LOCK:
        shutil.rmtree(home(item), ignore_errors=True)
        for x in (_seen, _maybe, _looked, _notes, _said, _quiet, _trail): x.pop(item, None)
        for x in (_read, _diffs, _parts, _stat): x.clear()
        import matching; matching._kept.pop(item, None)


# ---------------------------------------------------------------- the saves

def watch_for(path):
    path = Path(path); return {'folder': str(path.parent), 'ext': path.suffix.lower(), 'name': '' if not side(path.name) and (path.suffix and savekit.slots([path.name]) or sum(x.suffix.lower() == path.suffix.lower() for x in path.parent.iterdir()) > 1) else path.name}


def side(name):
    """A file that lies next to the saves and isn't one: settings, a log, a picture."""
    return bool(savekit.NOT_A_SAVE.search(name) or savekit.OPTIONS.match(Path(name).stem) or re.search(r'config|setting|option', name, re.I))


ASIDE = {'.jpg', '.jpeg', '.png', '.bmp', '.tga', '.dds', '.txt', '.log', '.tmp', '.bak', '.old', '.ini', '.cfg', '.html', '.exe', '.dll', '.mp4', '.wav'}
HOMES = re.compile(r'profiles?|saves?|save ?games?|users?|slots?|players?', re.I)


def grow(item, d):
    """A game that writes several files when it saves, or a second profile next to the first. All of them are followed."""
    has = lambda folder, name: any(w['folder'] == folder and Path(name).suffix.lower() == w['ext'] and w['name'] in ('', name) for w in d['watch']); more = []
    for folder in list(dict.fromkeys(w['folder'] for w in d['watch'])):
        at = Path(folder); spots = [at]
        try:
            if HOMES.fullmatch(at.parent.name): spots += [x for x in list(at.parent.iterdir())[:40] if x.is_dir() and x != at]
            for spot in spots:
                for x in list(os.scandir(spot))[:400]:
                    if not x.is_file() or side(x.name) or Path(x.name).suffix.lower() in ASIDE or has(str(spot), x.name): continue
                    info = x.stat()
                    if info.st_mtime >= d['since'] and 200 <= info.st_size <= play.MOST: more.append(Path(x.path))
        except OSError: continue
    if not more: return d
    with LOCK:
        d = need(item); known = {(w['folder'], w['ext']) for w in d['watch']}
        for p in more:
            w = watch_for(p)
            if (w['folder'], w['ext']) not in known and len(d['watch']) < 8: d['watch'].append(w); known.add((w['folder'], w['ext']))
        store(item, d)
    return d


SAVE, NOT_MAIN = re.compile(r'save|slot|quick|auto|check|game|camp', re.I), re.compile(r'profile|info|meta|header|index|control|thumb', re.I)


def main_of(item, d):
    """Which of the followed files is the save itself: the one with names in it, or else the one that's called a save and has most in it."""
    best = {}
    for s in d['saves']: best[s['w']] = s
    def worth(s):
        o = opened(item, s); kind = o['kind'] if o else 'bytes'
        return ({'names': 2, 'lines': 2, 'bytes': 1}.get(kind, 5)) + 2 * bool(SAVE.search(s['name'])) - 2 * bool(NOT_MAIN.search(s['name'])), s['size']
    return max(best, key=lambda w: worth(best[w])) if best else 0


def right_program(title, appid, program):
    """The game's own program. "Hitman" is in the name of more than one game."""
    plain = lambda x: re.sub(r'[^a-z0-9]', '', str(x).lower()); want = plain(title)
    try: homes = savekit.game_homes(savekit.titles(title), appid)
    except Exception: return program
    near = [(difflib.SequenceMatcher(None, plain(Path(h).name), want).ratio(), str(h)) for h in homes]
    if program and any(plain(x) == want for x in Path(program).parts): return program
    if near and max(near)[0] > .9:
        found = savekit.program_in(Path(max(near)[1]))
        if found: return str(found)
    return program


def widen(item, d):
    """A game with only one save so far may write the next one under another name. Then every save of that kind is followed."""
    for n, w in enumerate(d['watch']):
        if not w['name'] or not w['ext'] or side(w['name']): continue
        try:
            begin = (Path(w['folder']) / w['name']).read_bytes()[:4] if (Path(w['folder']) / w['name']).is_file() else next((copy_of(item, s['sha'])[:4] for s in reversed(d['saves']) if s['w'] == n), b'')
            more = [x for x in os.scandir(w['folder']) if x.name != w['name'] and x.name.lower().endswith(w['ext']) and not side(x.name) and x.is_file() and x.stat().st_mtime >= d['since']]
            if not any(Path(x.path).read_bytes()[:4] == begin for x in more if x.stat().st_size <= play.MOST): continue
        except (OSError, TypeError): continue
        with LOCK: d = need(item); d['watch'][n]['name'] = ''; store(item, d)
    return d


def files_of(w):
    """The files one watch means, newest first, as {path: stamp}."""
    out = []
    try:
        for x in os.scandir(w['folder']):
            if not x.name.lower().endswith(w['ext']) or not w['ext'] and '.' in x.name or w['name'] and x.name != w['name']: continue
            if not w['name'] and side(x.name): continue
            info = x.stat()
            if x.is_file() and 2 <= info.st_size <= play.MOST: out.append((info.st_mtime_ns, info.st_size, x.path))
    except OSError: return {}
    return {p: (t, s) for t, s, p in sorted(out, reverse=True)[:120]}


def copy_of(item, sha):
    try: return zlib.decompress((home(item) / f'{sha}.z').read_bytes())
    except (OSError, zlib.error): return None


def add_save(item, d, w, path, raw, at):
    sha = hashlib.sha256(raw).hexdigest()[:32]
    if any(s['sha'] == sha and s['w'] == w for s in d['saves'][-3:]) or any(same(s, Path(path).name, sha, at) for s in d['saves']): return False   # the second: it was here before the dashboard started again
    home(item).mkdir(parents=True, exist_ok=True); file = home(item) / f'{sha}.z'
    if not file.is_file(): file.write_bytes(zlib.compress(raw, 6))
    d['saves'].append({'n': d['next'], 'w': w, 'name': Path(path).name, 'sha': sha, 'size': len(raw), 'at': at}); d['next'] += 1
    used = {s for r in d['reports'] for s in (r['from'], r['to'])} | {s['n'] for x in d.get('stats', []) for o in x['seen'] for s in files_at(d, o['n']).values()}; room = sum(x.stat().st_size for x in home(item).glob('*.z'))
    while room > ROOM or len(d['saves']) > KEEP:  # the oldest that no report needs goes first
        old = next((s for s in d['saves'][:-2] if s['n'] not in used), d['saves'][0]); d['saves'].remove(old)
        if not any(s['sha'] == old['sha'] for s in d['saves']):
            try: room -= (home(item) / f'{old["sha"]}.z').stat().st_size; (home(item) / f'{old["sha"]}.z').unlink()
            except OSError: pass
        if len(d['saves']) < 3: break
    return True


def add_finished(item, path, what='all'):
    """A save in which the game is finished. It only helps to work out what the owner's own save means: it's never progress, never ticks anything, and never goes to an AI."""
    raw = savekit.read_file(path); sha = hashlib.sha256(raw).hexdigest()[:32]; d = need(item)
    if not d['saves']: raise ValueError('Let the game save once first, so I can compare them.')
    mine = next((s for s in reversed(d['saves']) if s['w'] == main_of(item, d)), d['saves'][-1])
    if sha in {s['sha'] for s in d['saves']}: raise ValueError('That’s one of the saves I follow already.')
    file = home(item) / f'{sha}.z'; file.write_bytes(zlib.compress(raw, 6)); one = {'n': 0, 'w': mine['w'], 'name': Path(path).name, 'sha': sha, 'size': len(raw), 'at': os.path.getmtime(path), 'what': 'story' if what == 'story' else 'all'}
    a, b = opened(item, mine), opened(item, one); alike = bool(a and b) and a['kind'] == b['kind']
    if alike and a['kind'] in play.TREES: x, y = ({tuple('#' if isinstance(k, int) or str(k).isdigit() else k for k in at) for at in o['flat']} for o in (a, b)); alike = len(x & y) >= .3 * max(1, min(len(x), len(y)))
    if not alike: file.unlink(missing_ok=True); _read.pop(sha, None); raise ValueError('That doesn’t look like a save of this game.')
    drop_finished(item); change(item, done=one)


def drop_finished(item):
    d = need(item); old = d.get('done')
    if not old: return
    change(item, done=None); _read.pop(old['sha'], None)
    if not any(s['sha'] == old['sha'] for s in d['saves']): (home(item) / f'{old["sha"]}.z').unlink(missing_ok=True)


def begin(d):
    """The first save is where it starts."""
    if d['saves'] and not any(r['kind'] == 'start' for r in d['reports']):
        first = d['saves'][0]['n']
        if any(r['to'] and r['to'] <= event_end(d, first) for r in d['reports']): return
        d['reports'].insert(0, {'n': max((r['n'] for r in d['reports']), default=0) + 1, 'at': time.time(), 'kind': 'start', 'what': '', 'number': None, 'from': None, 'to': first, 'after': first})
        for r in d['reports'][1:]:
            if r['from'] is None: r['from'] = first
            r['after'] = max(r['after'] or 0, first) if r['to'] is None and not r['after'] else r['after']


def settle(d):
    """A report that was waiting for its save gets the first one that comes after it."""
    for r in d['reports']:
        if r['to'] is None:
            now = next((s for s in d['saves'] if s['n'] > (r['after'] or 0)), None)
            if now: r['to'] = now['n']


def look(item):
    """One look at the files. True when there was something new."""
    with LOCK: d = load(item)
    if not d or not d['on'] or not d['watch']: return False
    if any(w['name'] for w in d['watch']): d = widen(item, d)
    d = grow(item, d)
    first = item not in _seen; book = _seen.setdefault(item, {}); fresh = []
    for n, w in enumerate(d['watch']):
        now = files_of(w); own = {x['name'] for x in d['watch'] if x['name'] and x['folder'] == w['folder']} if not w['name'] else ()
        for path, stamp in now.items():
            if own and Path(path).name in own: continue   # it's followed by itself
            old = book.get(path)
            if first and stamp[0] / 1e9 < d['since']: book[path] = (*stamp, 'done'); continue
            if old == (*stamp, 'done'): continue
            if old != stamp and not QUICK: book[path] = stamp; continue   # it may still be writing: wait until it's the same twice
            try: raw = savekit.read_file(path)
            except ValueError: continue
            book[path] = (*stamp, 'done'); fresh.append((stamp[0], n, path, raw))
    if not fresh: return False
    with LOCK:
        d = need(item); got = False; apart_files(d)
        for t, n, path, raw in sorted(fresh, key=lambda x: x[:3]): got = add_save(item, d, n, path, raw, t / 1e9) or got
        if got:
            begin(d); was = sum(r['to'] is None for r in d['reports']); settle(d); steam_told(d)
            import checklist
            here = event_start(d, d['saves'][-1]['n'])
            if checklist.begins_here(d):
                if checklist.same_game(item, d): d['run'] = {**d['run'], 'n': 0}
                else: checklist.mark(d, here, True)
            elif d.get('jumped') != here and (many := checklist.jumped(item, d)): d['jumped'] = here; checklist.mark(d, here, old=True, jump=many)   # before the next one: another slot may miss a lot as well
            elif d.get('jumped') != here and new_game(item, d): checklist.mark(d, here)
            elif d.get('jumped') != here and checklist.went_back(item, d): checklist.mark(d, here, old=True)
            elif checklist.calm(item, d): d['calm'] = [*(d.get('calm') or []), event_end(d, d['saves'][-1]['n'])][-300:]
            store(item, d)
    if got:
        import quiet
        quiet.saved(item); after(item, was)
    return got


def new_game(item, d):
    """Whether the newest save is from a game that was started again: nearly everything went back. It says nothing about what somebody did, so there's nothing to ask."""
    if len(d['saves']) < 2 or not any(r['kind'] == 'start' for r in d['reports']): return False
    n = d['saves'][-1]['n']; end = event_end(d, n)
    if any(r['to'] and event_end(d, r['to']) == end for r in d['reports']): return False
    r = {'n': 0, 'kind': 'other', 'what': '', 'to': n, 'from': d['saves'][0]['n']}; got, _ = compare(item, d, {**r, 'from': prior(d, r)})
    if not got: return False
    if wiped(parts(got)): return True
    # A few things are enough when it's what was seen to go up before: another level resets things too, but not those.
    low = lambda was, now: play.number(was) is not None and (play.number(now) or 0) < play.number(was); went = {at for x in d['reports'] if x['to'] and x['kind'] not in ('start', 'steam') and not again_said(x) for at, (was, now) in (compare(item, d, {**x, 'from': prior(d, x)})[0] or {}).items() if low(now, was) and not noise(at, was, now)}
    last = opened(item, next((s for s in d['saves'] if s['n'] == prior(d, r)), d['saves'][0])) or {'flat': {}}; had = [at for at in went if play.number(last['flat'].get(at))]; back = [at for at in had if at in got and low(*got[at])]
    return len(back) >= 4 and len(back) >= .8 * len(had) and sum(low(*v) for v in got.values()) > 4 * sum(low(b, a) for a, b in got.values())


def again_said(r): return bool(r.get('auto')) or r['kind'] == 'other' and bool(re.search(r'\bnew (?:game|run|save)\b|\b(?:game|run) again\b|\bstart(?:ed)? (?:over|again)\b', r['what'], re.I))


def note(item, key, **what):
    """Something for the overlay to say. It says each once, and only while it's news."""
    _notes[item] = (_notes.get(item) or [])[-3:] + [{'key': key, 'at': time.time(), **what}]; WAKE()


def light(item):
    """The little status in the corner of the game: {'item', 'dot', 'title', 'sub'}, or None when it isn't listening."""
    d = load(item)
    if not d or not d['on'] or d.get('keep') or d.get('packed') and front(item) is False: return None
    t = think(item, d); yes = sum(v['v'] == 'yes' for v in t['kinds'].values()) + sum(stat_of(item, d, x)['v'] == 'found' for x in d.get('stats', [])); more = [v['name'] for v in t['kinds'].values() if v['v'] == 'maybe']
    title = {'not': 'Not enough yet', 'can': 'Nearly enough', 'ready': 'Ready for your AI', 'stop': 'This save can’t be read'}[t['stage']] if d['saves'] else 'Waiting for a save'
    sub = 'Let the game save once' if not d['saves'] else 'Tick this guide by hand' if t['stage'] == 'stop' else f'{yes} {"kind" if yes == 1 else "kinds"} found' + {'can': ', one more to go'}.get(t['stage'], '') if yes else {'can': 'One more thing to go', 'ready': 'Or carry on, for a fuller guide'}.get(t['stage'], 'Say what you did after a save')
    if d['saves'] and t['stage'] != 'stop' and catalogue.load(item):   # with a list, how much of it can tick says more
        import matching
        try: w = matching.can(item, d)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError): w = None
        if w and w['of']: t = {**t, 'stage': 'ready' if w['proven'] > 2 and w['can'] * 2 >= w['of'] else 'can' if w['can'] else 'not'}; sub = f'{w["can"]} of {w["of"]} can tick' if w['can'] else 'Nothing from your list found yet'; title = {'ready': 'Ready to build', 'can': 'Getting there', 'not': 'Not enough yet'}[t['stage']]
    return {'item': item, 'dot': t['stage'] if d['saves'] else 'not', 'title': title, 'sub': sub, 'game': d['title']}


def lights():
    out = []
    for i in items():
        try: x = light(i)
        except (ValueError, OSError, KeyError, TypeError): x = None
        if x: out.append(x)
    return out[:40]


def notes():
    now = time.time(); return [{'item': i, **{k: v for k, v in n.items() if k != 'at'}} for i, l in list(_notes.items()) for n in list(l) if now - n['at'] < 90]


def after(item, settled=None):
    """Tell the overlay when there's enough for the AI, once, and when a game that saves by itself has just done so. settled: how many reports were waiting for this save."""
    d = load(item)
    if not d or not d['on'] or d.get('keep'): return   # in a guide that's finished it only asks when you open it
    t = think(item, d); last = d['saves'][-1]['n'] if d['saves'] else 0
    if t['stage'] == 'ready' and not d.get('said'):
        change(item, said=True); note(item, f'ready-{int(d["since"])}', game=d['title'], head='Guide builder', sign='✓', title='Ready for your AI', desc='There’s enough in your saves now. Give it to your AI when you like.', stay=10); return
    v = check_of(item, d, t)
    if v['v'] == 'no' and d['saves'] and not d.get('told_no'): change(item, told_no=True); note(item, f'locked-{int(d["since"])}', game=d['title'], head='Guide builder', sign='!', title='This save can’t be read', desc='The game locks it. Your dashboard says what’s left to try.', stay=12); return
    if settled is None or d.get('packed') or t['stage'] == 'stop': return
    if len(d['reports']) == 1 and d['reports'][0]['kind'] == 'start' and last <= event_end(d, d['reports'][0]['to']): note(item, f'first-{int(d["since"])}-{last}', game=d['title'], head='Guide builder', sign='?', title='Found its save' + (', and I can read it' if v['v'] == 'yes' else ''), desc='I start from here. Just play, and I’ll ask what happened when it saves.' if v['v'] == 'yes' else 'I can’t tell yet how much is in it. Just play, and I’ll ask what happened when it saves.', stay=10, soon=True); return
    if any(r.get('auto') and r.get('answered') and r['what'] == 'Started a new game' and r['to'] and event_end(d, r['to']) == last for r in d['reports']): note(item, f'again-{int(d["since"])}-{last}', game=d['title'], head='Guide builder', sign='✓', title='Your new game, from here', desc='Play on. I’ll ask at the next save.', stay=6, soon=True); return
    if any(r.get('auto') and r['to'] and event_end(d, r['to']) == last for r in d['reports']): note(item, f'again-{int(d["since"])}-{last}', game=d['title'], head='Guide builder', sign='↺', title='A different save?', desc='It isn’t where the last one was. Your dashboard asks about it.', stay=7, soon=True); return
    if last in (d.get('calm') or []): return   # it knows all of that
    if still_same(item, d): return   # it wrote the same again, or only the time
    _quiet[item] = _quiet.get(item, 0) + 1
    if _quiet[item] <= 4 or time.time() - _said.get(item, 0) > 180:   # every save, until four in a row were left alone: that game saves all the time
        _said[item] = time.time(); note(item, f'saved-{int(d["since"])}-{last}', game=d['title'], head='New save', sign='?', title='Saved. What happened?', desc='', stay=7, soon=True, ask=True)


def check_of(item, d, t=None):
    """Can this save be read? {'v': 'wait' | 'yes' | 'maybe' | 'no', 'say', 'why'}. It takes a save to know, and an older one will do."""
    if not d['saves']: return {'v': 'wait', 'say': 'Waiting for a save', 'why': 'Start the game and save once. If there’s an older save on this PC, I look at that first.'}
    t = t or think(item, d); last = opened(item, d['saves'][-1]) or {}
    if t['light'] == 'red' or last.get('locked'): return {'v': 'no', 'say': 'This save is locked', 'why': 'The game scrambles it, so ' + ('nearly everything in it changes each time, whatever you do.' if len(d['saves']) > 1 else 'there’s nothing in it that anybody could recognise.')}
    if any((opened(item, s) or {}).get('kind') in play.TREES for s in d['saves'][-6:]): return {'v': 'yes', 'say': 'I can read this save', 'why': 'It has names in it, with what they are set to.'}
    if t['stage'] in ('ready', 'can') and (t['clues'] or any(stat_of(item, d, x)['v'] == 'found' for x in d.get('stats', []))): return {'v': 'yes', 'say': 'I can read this save', 'why': 'There are no clear names in it, but I found some of what you told me.'}
    return {'v': 'maybe', 'say': 'Not sure yet', 'why': 'There are no clear names in it. Many old games are like that. It often works, but I need a few saves from you before I know.'}


def seek(item):
    """Find out where the game saves, from what it wrote since listening began."""
    d = load(item)
    if not d or not d['on'] or d['watch'] and not d.get('guessed'): return
    if d['watch'] and any(s['at'] > d['since'] for s in d['saves']): change(item, guessed=False); return
    paths, program = learn.likely(d['title'], d['appid'], d['title'], d['since'])
    if not paths:
        found = savekit.just_saved(d['title'], d['appid'], max(1, min(12, (time.time() - d['since']) / 60 + .2))); sure = [x for x in found['files'] if x[0] not in found['loose'] and x[2] != 'settings' and x[3] >= d['since'] - 5]
        paths = [x[0] for x in sure[:3]]; _maybe[item] = [{'path': x[0], 'label': savekit.label(x[0]), 'what': x[2]} for x in found['files'] if x[3] >= d['since'] - 5 and x[2] != 'settings'][:6] if not paths else []
    if paths:
        if d.get('guessed'):
            with LOCK:
                d = need(item); d['guessed'] = False
                if len(d['reports']) < 2 and not {str(Path(p).parent) for p in paths} & {w['folder'] for w in d['watch']}: d.update(watch=[], saves=[], reports=[])
                store(item, d)
        use(item, paths, program)
    elif not d['watch']:
        old, program = learn.likely(d['title'], d['appid'], d['title'], 0)
        if old: use(item, old[:3], program); change(item, guessed=True)


def use(item, paths, program=None):
    with LOCK:
        d = need(item); had = {(w['folder'], w['ext']) for w in d['watch']}
        for p in paths:
            if str(p).startswith(play.REGISTRY): continue
            w = watch_for(p)
            if (w['folder'], w['ext']) not in had and len(d['watch']) < 4: d['watch'].append(w); had.add((w['folder'], w['ext']))
        if program: d['program'] = str(right_program(d['title'], d['appid'], program))
        if not d['watch']: raise ValueError('That one can’t be followed. Choose the save itself.')
        store(item, d); _seen.pop(item, None); _maybe.pop(item, None); _looked.pop(item, None)
    look(item)
    with LOCK:
        d = need(item)
        if not d['saves']:  # an older save is a starting point as well
            newest = max(((s[0], n, p) for n, w in enumerate(d['watch']) for p, s in files_of(w).items()), default=None)
            if newest: add_save(item, d, newest[1], newest[2], savekit.read_file(newest[2]), newest[0] / 1e9); begin(d); store(item, d)


def choose(item, n):
    rows = _maybe.get(item) or []
    if type(n) is not int or not 0 <= n < len(rows): raise ValueError('Look again: that list is out of date.')
    use(item, [rows[n]['path']])


# ---------------------------------------------------------------- what somebody did

def report(item, kind, what='', number=None, save=None):
    if kind not in KINDS or kind == 'steam': raise ValueError('Unknown request')
    what = ' '.join(str(what or '').split())[:160]
    if kind == 'other' and not what: raise ValueError('Say what happened first, in a few words.')
    if number is not None and (type(number) is not int or not 0 <= number < 10 ** 7): number = None
    with LOCK:
        d = need(item)
        if kind == 'start' and any(x['kind'] == 'start' for x in d['reports']) and save is None: return d['reports'][0]   # it starts by itself now
        if len(d['reports']) >= 200: raise ValueError('That’s plenty. Prepare the pack with these.')
        if save is not None:   # about a save from before, chosen from the list
            s = next((s for s in d['saves'] if s['n'] == save), None)
            if not s: raise ValueError('That save isn’t kept any more. Choose another one.')
            end = event_end(d, save); prior = max([x['to'] for x in d['reports'] if x['to'] and event_end(d, x['to']) < save] + [x['n'] for x in d['saves'] if x['w'] == s['w'] and x['n'] < save], default=None)
            for x in d['reports']:
                if x['to'] and x['to'] > end and (x['from'] or 0) < save: x['from'] = save
            d['reports'].append({'n': max((r['n'] for r in d['reports']), default=0) + 1, 'at': time.time(), 'kind': kind, 'what': what, 'number': number, 'from': None if kind == 'start' else prior, 'to': save, 'after': save})
            d['reports'].sort(key=lambda x: (x['to'] or 10 ** 9, x['n'])); store(item, d); out = next(x for x in d['reports'] if x['to'] == save and x['kind'] == kind)
        else: out = None
    if out: after(item); return out
    with LOCK:
        d = need(item)
        waiting, auto = sum(r['to'] is None for r in d['reports']), d.get('auto') is True
        if waiting and (not auto or kind == 'start'): raise ValueError('Save in the game first, so the last one has a save of its own. If you can’t, tick “This game saves by itself”.')
        if waiting >= MANY: raise ValueError('That’s a lot for one save. Let the game save first.')
        used = max((r['to'] for r in d['reports'] if r['to']), default=0); last = d['saves'][-1]['n'] if d['saves'] else 0; new = last > used
        if auto and kind != 'start' and (waiting or new and time.time() - d['saves'][-1]['at'] > RECENT): new, used = False, used or d['saves'][0]['n']   # it may have saved before that happened, so the next one is sure to have it
        before = used or next((s['n'] for s in reversed(d['saves'][:-1])), None) if new else used or last
        if kind == 'start': before = None
        d['reports'].append({'n': max((r['n'] for r in d['reports']), default=0) + 1, 'at': time.time(), 'kind': kind, 'what': what, 'number': number, 'from': before or None, 'to': last if new else None, 'after': last}); store(item, d); out = d['reports'][-1]
    after(item); return out


def prior(d, r):
    """The save right before a report's, which is the fairest one to compare it with. Or the last one somebody said something about, when they said that it covers the ones they skipped."""
    b = next((s for s in d['saves'] if s['n'] == r['to']), None)
    if not b or r['from'] is None: return r['from']
    first = event_start(d, b['n'])
    if r.get('span'):
        told = max([event_end(d, r['span'])] + [e for e in (event_end(d, x['to']) for x in d['reports'] if x['to'] and x['kind'] != 'steam') if e < first]); far = max((s['n'] for s in d['saves'] if s['n'] <= told and s['w'] == b['w']), default=None)
        if far is not None: return far
    return max((s['n'] for s in d['saves'] if s['n'] < first and s['w'] == b['w']), default=r['from'])


def event_start(d, n):
    """The number of the first file of the save that this one belongs to."""
    end = event_end(d, n); return min((s['n'] for s in d['saves'] if s['n'] <= n and event_end(d, s['n']) == end), default=n)


def told_of(d):
    """The saves that somebody said something about, by the number of their last file, oldest first. What Steam noted by itself doesn't count."""
    have = {s['n'] for s in d['saves']}; return sorted({event_end(d, x['to']) for x in d['reports'] if x['to'] and x['kind'] != 'steam'} | {n for n in d.get('calm') or [] if n in have})


def skipped(d, item=None):
    """(the last save somebody said something about, how many they left alone between that and the newest)."""
    if not d['saves']: return None, 0
    last = event_end(d, d['saves'][-1]['n']); told = [e for e in told_of(d) if e < last]
    return (told[-1], len({e for e in (event_end(d, s['n']) for s in d['saves'] if s['n'] > told[-1]) if told[-1] < e < last and not (item and still_same(item, d, e))})) if told else (None, 0)


def happened(item, things, save=None, covers=False, agreed=False):
    """Everything somebody did up to one save: [{'kind', 'what', 'detail', 'many'}]. That is the newest one, unless they say which. Never one that is still to come. covers: also what they did before the saves they skipped. agreed: they said yes to the very thing the save points at."""
    if not isinstance(things, list) or not 0 < len(things) <= 60: raise ValueError('Pick at least one thing first.')
    line = lambda v, most: ' '.join(str(v or '').split())[:most]; rows = []; book = catalogue.load(item)
    for x in things:
        kind = x.get('kind') if isinstance(x, dict) else ''
        if kind not in ('objective', 'mission', 'found', 'kill', 'nothing', 'other'): raise ValueError('Unknown request')
        what, many = line(x.get('what'), 60), x.get('many')
        if kind == 'other' and not what: raise ValueError('Say what kind of thing it was, in a word or two.')
        rows.append({'kind': kind, 'what': what if kind == 'other' else '', 'detail': '' if kind == 'nothing' else line(x.get('detail'), 160), **({'fact': x['fact']} if isinstance(x.get('fact'), str) and x['fact'] in ((book or {}).get('facts') or {}) else {}), 'many': many if type(many) is int and 0 < many < 1000 else 1, 'number': None, **({'own': True} if kind == 'other' else {}), **({'agreed': True} if agreed else {})})
    if any(x['kind'] == 'nothing' for x in rows) and len(rows) > 1: raise ValueError('It’s either nothing, or the other things.')
    with LOCK:
        d = need(item)
        if len(d['reports']) + len(rows) > 300: raise ValueError('That’s plenty. Prepare the pack with these.')
        if save is not None and not any(s['n'] == save for s in d['saves']): raise ValueError('That save isn’t kept any more. Choose another one.')
        if not d['saves']: raise ValueError('Let the game save once first.')
        last = d['saves'][-1]['n']; to = save if save is not None else last; end = event_end(d, to); start = next((x['to'] for x in d['reports'] if x['kind'] == 'start'), None)
        if start and event_end(d, start) == end: raise ValueError('That’s where I started listening. Let the game save once more first.')
        to = next((x['to'] for x in d['reports'] if x['to'] and x['kind'] != 'steam' and event_end(d, x['to']) == end), event_start(d, to))
        before = max((x for x in told_of(d) if x < event_start(d, to)), default=None) or d['saves'][0]['n']; span = next((x['span'] for x in d['reports'] if x['to'] == to and x.get('span')), before if covers and skipped(d)[1] and end == event_end(d, last) else None)
        if before == to: before = None
        n = max((x['n'] for x in d['reports'] + (d.get('bin') or [])), default=0)
        import checklist
        known = checklist.by_itself(item, d) if book and end == event_end(d, last) else {}; known = {i: n_ for i, n_ in known.items() if i not in {x.get('fact') for x in rows}}
        if known: rows[0]['known'] = known
        d['calm'] = [x for x in d.get('calm') or [] if x != end]
        for k, x in enumerate(rows): d['reports'].append({'n': n + 1 + k, 'at': time.time(), **x, 'from': before, 'to': to, 'after': last, **({'span': span} if span else {})})
        d['reports'].sort(key=lambda x: (x['to'] or 10 ** 9, x['n']))
        d['gone'] = [k for k in d.get('gone', []) if k not in {slot(x['kind'], x['what']) for x in rows}]; _quiet.pop(item, None); store(item, d)
    after(item); WAKE()


def drop(item, kind, what='', back=False):
    """A kind of thing that makes no sense in this game goes from the list, and what was reported stays. back: the other way round, or all of them without a kind."""
    key = slot(kind, ' '.join(str(what or '').split())[:60]) if kind in ('objective', 'mission', 'found', 'kill', 'other') else ''
    if not key and not back: raise ValueError('Unknown request')
    d = need(item); gone = [k for k in d.get('gone', []) if k != key] if key else []
    change(item, gone=gone if back else (gone + [key])[-60:])


def undo(item, n):
    with LOCK:
        d = need(item); out = [r for r in d['reports'] if r['n'] == n and r['kind'] != 'start']; d['reports'] = [r for r in d['reports'] if r['n'] != n]
        d['bin'] = (d.get('bin') or [])[-9:] + out; again_from(d); store(item, d)


def again_from(d):
    for r in d['reports']:
        if r['kind'] != 'start': r['from'] = max((x['to'] for x in d['reports'] if x['to'] and r['to'] and x['to'] < r['to']), default=r['from'])


def restore(item):
    """The last thing that was taken out comes back, at the save it belonged to."""
    with LOCK:
        d = need(item)
        if not d.get('bin'): raise ValueError('There’s nothing to put back.')
        r = d['bin'].pop()
        if any(x['n'] == r['n'] for x in d['reports']): r['n'] = max(x['n'] for x in d['reports']) + 1
        d['reports'].append(r); d['reports'].sort(key=lambda x: (x['to'] or 10 ** 9, x['n'])); again_from(d); settle(d); store(item, d)


def correct(item, n, what, detail, many):
    """Something somebody said, put right: how many, which one, and for a kind of their own what it's called."""
    line = lambda v, most: ' '.join(str(v or '').split())[:most]
    with LOCK:
        d = need(item); r = next((r for r in d['reports'] if r['n'] == n and r['kind'] not in ('start', 'nothing', 'steam')), None)
        if not r: raise ValueError('That one isn’t there any more.')
        if type(many) is not int or not 0 < many < 1000: raise ValueError('How many is a number from 1 to 999.')
        if r['kind'] == 'other':
            if not line(what, 60): raise ValueError('Say what kind of thing it was, in a word or two.')
            r['what'] = line(what, 60)
        if r.get('fact') and line(detail, 160) != (r.get('detail') or ''): del r['fact']   # another one
        r['detail'], r['many'] = line(detail, 160), many; store(item, d)
    WAKE()


def still_same(item, d, n=None):
    """Whether a save has nothing in it that the one before didn't have, as far as it can be read. Of one without names that can't be said."""
    s = next((s for s in reversed(d['saves']) if n is None or s['n'] == n), None)
    if not s or len(d['saves']) < 2: return False
    r = {'to': s['n'], 'from': d['saves'][0]['n'], 'kind': 'other', 'what': ''}; got, why = compare(item, d, {**r, 'from': prior(d, r)})
    return got is not None and why == '' and not parts(got)


def steam_told(d):
    """What Steam says was unlocked since the last look is a report by itself."""
    if not d.get('steam') or not d['appid']: return
    try: now = UNLOCKS(d['appid'])
    except Exception: return   # no internet, or a game Steam has nothing for
    if now is None: return
    had = d.get('unlocked')
    if had is not None and d['saves']:
        for name in [x for x in now if x not in had][:20]:
            last = d['saves'][-1]['n']; prior = [s['n'] for s in d['saves'][:-1]]
            d['reports'].append({'n': max((r['n'] for r in d['reports']), default=0) + 1, 'at': time.time(), 'kind': 'steam', 'what': name[:160], 'number': None, 'from': prior[-1] if prior else None, 'to': last, 'after': last})
    d['unlocked'] = sorted(now)[:3000]


def said(r):
    if r['kind'] == 'steam': return f'Steam unlocked “{r["what"]}”'
    name, which = sort_of(r), r.get('detail') or ('' if r['kind'] == 'other' else r['what'])
    return name + (f' × {r["many"]}' if r.get('many', 1) > 1 else '') + (f': {which}' if which else '') + (f' ({r["number"]})' if r.get('number') is not None else '')


def sort_of(r): return KINDS[r['kind']] or r['what']


def finishes(r):
    """Whether it's a thing a guide could tick. One of your own kinds is, except the end of a turn and the like."""
    return r['kind'] in DONE or bool(r.get('own')) and not re.search(r'\b(turn|day|week|round|wait|walk|lost|lose|died|death)', r['what'], re.I)


# ---------------------------------------------------------------- what the saves say

def opened(item, save):
    """{'kind', 'flat': {place: value}, 'level', 'f': what examine() gives} of one copy."""
    if save['sha'] in _read:
        _read[save['sha']] = _read.pop(save['sha']); return _read[save['sha']]   # the ones used last stay longest
    raw = copy_of(item, save['sha'])
    if raw is None: return None
    f = savekit.examine(save['name'], raw); flat = {}
    if f['kind'] in play.TREES: flat = {at: v for at, v in savekit.steps_in(f['tree'], f['kind'])}
    elif f['kind'] in ('names', 'lines'): flat = {(x,): 1 for x in list(f['tree'])[:4000]}
    out = {'kind': f['kind'], 'flat': dict(list(flat.items())[:60000]), 'level': level_of(raw) if any(isinstance(x, dict) and 'find' in x for x in f['steps']) else '', 'locked': f['kind'] == 'bytes' and savekit.scrambled(f['tree']), 'f': {**f, 'raw': b''}, 'stat': {'flat': flat if f['kind'] in play.TREES else {}, 'bytes': b'' if f['kind'] in play.TREES or not isinstance(f.get('plain'), bytes) else f['plain']}}
    _read[save['sha']] = out; total = sum(len(x['flat']) for x in _read.values())
    while len(_read) > 4 * KEEP or total > MOST_PLACES and len(_read) > 8: total -= len(_read.pop(next(iter(_read)))['flat'])
    return out


def level_of(raw):
    """The name of the level, when a save starts with it in plain text before the packed part."""
    found = re.search(rb'[a-z][a-z0-9_\-]{3,40}(?![A-Za-z ])', raw[:80]); return found.group().decode() if found else ''


def shape(at):
    """A place without the one name in it that differs from thing to thing."""
    if len(at) > 2: return ('*', *(('#' if isinstance(x, int) else x) for x in at[1:-2]), '*' if isinstance(at[-2], str) and not at[-2].isdigit() else '#', '#' if isinstance(at[-1], int) else at[-1])
    if len(at) > 1: return ('*', *(('#' if isinstance(x, int) else x) for x in at[1:]))
    return (re.sub(r'\d+', '#', str(at[0])),)


def small(v): n = play.number(v); return n is not None and 0 <= n < 1000


def event_end(d, n):
    """The number of the last file that was written along with this one: one save can be several files."""
    i = next((i for i, s in enumerate(d['saves']) if s['n'] == n), None)
    if i is None: return n
    seen, first, end = {d['saves'][i]['w']}, d['saves'][i]['at'], n
    for s in d['saves'][i + 1:]:
        if s['w'] in seen or s['at'] - first > (.008 if QUICK else 6): break
        seen.add(s['w']); end = s['n']
    return end


def others(item, d, r):
    """The rest of what was written with a report's save: [(watch, before, after)] of the files that differ."""
    by = {s['n']: s for s in d['saves']}; b = by.get(r['to'])
    if not b or r['from'] is None: return []
    start, end, out = event_end(d, r['from']), event_end(d, r['to']), []
    for w in range(len(d['watch'])):
        x, y = (max((s for s in d['saves'] if s['w'] == w and s['n'] <= n), key=lambda s: s['n'], default=None) for n in (start, end))
        if x and y and x['n'] != y['n']: out.append((w, x, y))
    return out


def compare(item, d, r):
    """{place: (before, after)} for one report, or None with the reason."""
    by = {s['n']: s for s in d['saves']}; a, b = by.get(r['from']), by.get(r['to'])
    if a and b:
        key = (item, d['since'], tuple((s['w'], s['sha']) for s in d['saves'] if a['n'] <= s['n'] <= event_end(d, a['n'])), tuple((s['w'], s['sha']) for s in d['saves'] if a['n'] < s['n'] <= event_end(d, b['n'])), a['sha'], b['sha'], main_of(item, d), len(d['watch']))
        if key in _diffs: _diffs[key] = _diffs.pop(key); return _diffs[key]
        out = compare_(item, d, r); _diffs[key] = out
        while len(_diffs) > 700: _diffs.pop(next(iter(_diffs)))
        return out
    return compare_(item, d, r)


def compare_(item, d, r):
    by = {s['n']: s for s in d['saves']}; a, b = by.get(r['from']), by.get(r['to'])
    if not b: return None, 'waiting' if r['to'] is None else 'gone'
    if not a: return None, 'first'
    x, y = opened(item, a), opened(item, b)
    if not x or not y: return None, 'gone'
    if x['level'] != y['level']: return None, 'level'
    ends = [d['watch'][s['w']]['ext'] if s['w'] < len(d['watch']) else '' for s in (a, b)]
    pairs = others(item, d, r)
    if a['w'] != b['w'] and x['level'] and ends[0] == ends[1] and x['kind'] == y['kind']: pairs = [(b['w'], a, b)] + [p for p in pairs if p[0] != b['w'] and p[0] != a['w']]   # an autosave folder next to the ordinary one holds the same kind of file
    if not pairs: return ({}, '') if a['w'] == b['w'] else (None, 'other')
    got, sizes, main, crowd = {}, [], main_of(item, d), False
    lead = next((opened(item, s) for s in reversed(d['saves']) if s['w'] == main), None); plain = bool(lead and lead['kind'] in play.TREES)   # with names and values in the save itself, bits of text in the files next to it only confuse
    for w, p, q in pairs:
        x, y = opened(item, p), opened(item, q)
        if plain and y and y['kind'] in ('names', 'lines', 'bytes') and any(z[0] == main for z in pairs) or plain and y and y['kind'] == 'names':
            if x and x['kind'] != y['kind'] or x and sum(bool(re.fullmatch(r'[A-Za-z][A-Za-z]{2}[\w .:\-/]{2,}', str(at[0]))) for at in x['flat'].keys() ^ y['flat'].keys()) > 2: crowd = True   # it did change, in a way I can't read
            continue
        if not x or not y or x['kind'] != y['kind']: continue
        if y['kind'] == 'bytes':
            p, q = x['f']['plain'], y['f']['plain']; same = len(p) == len(q); many = sum(m != n for m, n in zip(p, q)) + abs(len(p) - len(q)) if max(len(p), len(q)) <= 4 << 20 else -1
            if not same and many > 0:
                many = min(many, apart(p, q))
                if many > .2 * len(q) and len(q) <= 2 << 20: blocks = lineup.line_up(p, q); many = min(many, max(1, len(q) - round(lineup.alike(p, q, blocks) * len(q))))   # with many little changes all over, the pieces above hardly ever stay whole
            sizes.append((w != main, ('bytes', many, max(len(p), len(q)), same))); continue
        here = {at: (x['flat'].get(at), y['flat'].get(at)) for at in {**y['flat'], **x['flat']} if x['flat'].get(at) != y['flat'].get(at)}
        if y['kind'] in ('names', 'lines') and len(here) > 40: crowd = True; continue   # a list of sounds and pictures that happened to be loaded
        got.update(here)
    if got or not sizes: return got, 'crowd' if crowd and not parts(got) else ''
    return {}, min(sizes, key=lambda z: z[0])[1]


def apart(p, q, step=64):
    """How many bytes differ when something was put in between, so that all that follows has moved along."""
    have = {p[i:i + step] for i in range(0, len(p) - step, step)}; i = kept = 0
    while i <= len(q) - step:
        if q[i:i + step] in have: kept += step; i += step
        else: i += 1
        if i - kept > 60000: break
    return max(1, len(q) - kept)


def think(item, d=None):
    """Everything worked out so far: how each report turned out, what done looks like, and which names there are."""
    d = d or need(item); key = (len(d['saves']), d['saves'][-1]['n'] if d['saves'] else 0, tuple((r['n'], r['from'], r['to'], said(r)) for r in d['reports']), tuple((x['name'], tuple((o['n'], o['v']) for o in x['seen'])) for x in d.get('stats', [])))
    if item in _looked and _looked[item][0] == key: return _looked[item][1]
    near = [(q, *compare(item, d, q)) for q in ({**r, 'from': prior(d, r)} for r in d['reports'])]; far = [(r, *compare(item, d, r)) if r['from'] != q['from'] else (q, got, why) for r, (q, got, why) in zip(d['reports'], near)]
    out = reason(item, d, near)
    if any(a[0]['from'] != b[0]['from'] for a, b in zip(near, far)):
        wide = reason(item, d, far)
        if wide['rule'] and (not out['rule'] or wide['rule']['agree'] > out['rule']['agree']): out = wide
        rule = out['rule']; hit = lambda x: bool(rule and x[1] and any(shape(at) == rule['form'] and str(now) == rule['done'] and was != now for at, (was, now) in x[1].items()))
        calm = min((w[1] for x, _, w in near if x['kind'] == 'nothing' and isinstance(w, tuple) and w[1] >= 0), default=0)
        still = lambda x: not x[1] and (not isinstance(x[2], tuple) or 0 <= x[2][1] <= calm)
        rows = [b if hit(b) and not hit(a) or still(a) and not still(b) and b[2] != 'level' else a for a, b in zip(near, far)]
        out = reason(item, d, rows)
    _looked[item] = (key, out); return out


def trail(item, saves):
    """Values somebody saw change again afterwards aren't where a thing ends up, such as "this is the one you're on". Only the new saves are looked at."""
    ns = [(s['n'], s['sha']) for s, _ in saves]; kept = _trail.get(item)
    if not kept or ns[:len(kept[0])] != kept[0]: kept = ([], {}, Counter())
    before, left = kept[1], kept[2]
    for s, o in saves[len(kept[0]):]:
        for at, v in o['flat'].items():
            if not small(v): continue
            k = (s['w'], o['level'], at)
            if k in before and before[k] != v: left[(shape(at), str(before[k]))] += 1
            before[k] = v
    _trail[item] = (ns, before, left)
    while len(_trail) > 6: _trail.pop(next(iter(_trail)))
    return left


def reason(item, d, rows):
    """think(), for one way of pairing every report with an earlier save."""
    saves = [(s, o) for s, o in ((s, opened(item, s)) for s in d['saves'][-120:]) if o]; left, votes, against = trail(item, saves), {}, Counter()
    groups = {}
    for r, got, why in rows: groups.setdefault((r['from'], r['to']) if r['to'] is not None else ('waits', r['n']), []).append((r, got, why))
    ends = {g: sum(r.get('many', 1) for r, _, _ in all_ if finishes(r)) for g, all_ in groups.items()}; sure = {g for g, all_ in groups.items() if any(r['kind'] in DONE for r, _, _ in all_)}
    for g, all_ in groups.items():
        got = all_[0][1]
        if not got or wiped(parts(got)): continue
        counts = {r.get('many', 1) for r, _, _ in all_} | {sum(x.get('many', 1) for x, _, _ in all_ if sort_of(x) == sort_of(r)) for r, _, _ in all_}
        yes, said_no = any(finishes(r) or r['kind'] in ('other', 'steam') for r, _, _ in all_), set()
        for at, (was, now) in got.items():
            if now is None or not small(now) or was == now or noise(at, was, now): continue
            step = (play.number(now) or 0) - (play.number(was) or 0)
            if step > 1 and step in counts and was is not None: continue
            k = (shape(at), str(now))
            if yes: votes.setdefault(k, {}).setdefault(g, []).append(at)
            else: said_no.add(k)
        against.update(said_no)
    told = [g for g, all_ in groups.items() if all_[0][1] is not None and g in sure]; rule = None
    good = [(sum(bool(ends[g]) for g in by), -sum(map(len, by.values())), k) for k, by in votes.items() if len(by) > 2 * against[k] and not left[k] and (play.number(k[1]) or play.number(k[1]) == 0 and sum(bool(ends[g]) for g in by) > 1)]
    good = [g for g in good if g[0]]
    def steadfast(k):
        """Of all the things of this form that changed in those saves, how many went to this value? Among values that go up and down by chance it's only a few."""
        hits = total = 0; other = set()
        for g in votes[k]:
            for at, (was, now) in groups[g][0][1].items():
                if shape(at) == k[0] and now is not None and was != now: total += 1; hits += str(now) == k[1]; other.add(str(now))
        return hits >= .3 * total and len(other) < 6 + hits
    good = [g for g in good if steadfast(g[2])]
    wide = Counter(shape(at) for _, o in saves[-3:] for at in o['flat']); good = [g for g in good if len(g[2][0]) == 1 and ('#' in g[2][0][0] or not saves or saves[-1][1]['kind'] not in play.TREES) or len(g[2][0]) > 1 and max((sum(shape(at) == g[2][0] for at in o['flat']) for _, o in saves), default=0) > 1]   # a way of saying done is shared by more than one thing
    if good:  # when several say the same, the one that most names have
        agree, spread, (form, value) = max(good, key=lambda g: (g[0], g[1], bool(TELLING.search(str(g[2][0][-1]))), wide[g[2][0]], str(g[2])))
        told = list(dict.fromkeys(told + [g for g in votes[(form, value)] if ends[g]]))
        if agree >= max(1, .5 * len(told)) and -spread <= 3 * sum(max(1, ends[g]) for g in votes[(form, value)]): rule = {'form': form, 'field': form[-1] if len(form) > 1 else '', 'done': value, 'agree': agree, 'of': len(told)}
    names, levels = {}, []
    for s, o in saves:
        if o['level'] and o['level'] not in levels: levels.append(o['level'])
        if not rule: continue
        for at, v in o['flat'].items():
            if shape(at) != rule['form'] or not small(v): continue
            one = names.setdefault((o['level'], at), {'name': str(at[0]) if len(at) < 3 else ' '.join(map(str, at[:-1])), 'level': o['level'], 'at': list(at), 'done': False}); one['value'] = str(v); one['done'] = one['done'] or str(v) == rule['done']
    main = main_of(item, d); last = next((o for s, o in reversed(saves) if s['w'] == main), saves[-1][1] if saves else None); verdict = judge(rows, last, rule, d)
    # what there's proof of, one kind at a time: knowing objectives says nothing about collectables
    proof = {}
    for kind in DONE:
        mine = [g for g, all_ in groups.items() if g[0] != 'waits' and any(r['kind'] == kind for r, _, _ in all_)]
        seen = [g for g in mine if rule and sum(shape(at) == rule['form'] and str(now) == rule['done'] and was != now for at, (was, now) in (groups[g][0][1] or {}).items()) >= ends[g]]
        proof[kind] = 'yes' if seen or kind == 'mission' and len(levels) > 1 else 'tried' if mine else 'no'
    clues = {q['to'] for q, got, why in rows if q['to'] is not None and clue(q, got, alike(q, d))}
    fills, backs = odd_ones(rows, saves); backs |= {r['to'] for r, _, _ in rows if again_said(r) and r['to']}; kinds = sift(item, d, [x for x in rows if not again_said(x[0])], fills, backs, bool(saves) and saves[-1][1]['kind'] not in play.TREES, left)
    for k in DONE:
        if proof[k] == 'yes' and k in kinds: kinds[k].update(v='yes', say='It keeps this')
    nums = [(x['name'], stat_of(item, d, x)) for x in d.get('stats', [])]
    for k, v in kinds.items():
        who = [n for n, g in nums if g['v'] in ('found', 'likely') and k.startswith('own-') and gamestats.words(k[4:]) & gamestats.words(n)]
        if v['v'] != 'yes' and len(who) == 1: v.update(v='yes', say='It keeps this', where=who)
    sure_ = [k for k, v in kinds.items() if v['v'] == 'yes']; sure_ = [k for k in sure_ if any(finishes(r) for r, _, _ in rows if slot(r['kind'], r['what']) == k)]; spans = {r['to'] for r, got, _ in rows if got and slot(r['kind'], r['what']) in sure_}
    out = {'item': item, 'fills': fills, 'backs': backs, 'kinds': kinds, 'clues': len(clues), 'rows': rows, 'rule': rule, 'names': list(names.values()), 'levels': levels, 'proof': proof, **verdict, **stage(verdict, rows, len(told), rule, last, d, len(clues), len(sure_) if len(spans) > 1 else min(1, len(sure_)), max((sum(r['to'] is not None and slot(r['kind'], r['what']) == k for r, _, _ in rows) for k in sure_), default=0) if len(spans) > 2 else 0, [g['v'] for _, g in nums].count('found')), 'kind': last['kind'] if last else ''}
    return out


def judge(rows, last, rule, d):
    if not last: return {'light': '', 'say': '', 'hint': 'Save in the game once, so I know where its saves are.'}
    many = [w for _, _, w in rows if isinstance(w, tuple)]; quiet = [w for r, _, w in rows if isinstance(w, tuple) and r['kind'] == 'nothing']; count = Counter(r['kind'] for r in d['reports'] if r['to'])
    if last['locked'] or any(w[1] > .4 * w[2] for w in quiet) or len(many) > 2 and all(w[1] > .6 * w[2] for w in many):
        names = len({s['name'] for s in d['saves']})
        return {'light': 'red', 'say': 'This save can’t be read', 'hint': 'The game scrambles it, so nearly everything changes every time. Reporting more won’t help. ' + ('Its file names still say something, so your AI can try those for the missions.' if names > 2 else 'Tick this guide yourself, or let Steam do it if the game is there.')}
    if last['kind'] in play.TREES or last['kind'] == 'names' or last['kind'] == 'lines':
        if rule: return {'light': 'green', 'say': 'I can read this, and I know what done looks like', 'hint': 'Worth trying now.' + (' One more objective would make it surer.' if rule['agree'] < 2 else '')}
        tried = sum(count[k] for k in DONE)
        if tried > 2: return {'light': 'amber', 'say': 'I can read this, but not where objectives are', 'hint': 'Your reports go to your AI with what changed each time. It can often tell.'}
        return {'light': 'green', 'say': 'I can read this save', 'hint': 'Complete an objective, save, and tell me. That’s the one that counts most.'}
    most = again(d)[:1]; short = []
    if not most: short.append('the same kind of thing, two or three times. For example, finish something and say what it was')
    elif most[0]['many'] < 3: short.append(f'“{most[0]["say"]}” {3 - most[0]["many"]} more {"time" if most[0]["many"] == 2 else "times"}')
    if not count['nothing']: short.append('one save where nothing happened')
    return {'light': 'amber', 'say': 'No names in it, so I need your help', 'hint': 'Most useful now: ' + ', and '.join(short) + '.' if short else 'That’s plenty of examples. Worth trying now.'}


def again(d):
    """What was reported so far, most often first: [{'kind', 'what', 'say', 'many'}]."""
    seen = {}
    for r in d['reports']:
        if r['kind'] in ('start', 'nothing', 'steam') or again_said(r): continue
        key = (r['kind'], re.sub(r'[^\w]+', ' ', r['what'].lower()).strip() if r['kind'] == 'other' else ''); one = seen.setdefault(key, {'kind': r['kind'], 'what': r['what'] if r['kind'] == 'other' else '', 'say': sort_of(r), 'many': 0}); one['many'] += r['to'] is not None
    return sorted(seen.values(), key=lambda x: -x['many'])


def stage(v, rows, told, rule, last, d, clues=0, kept=0, often=0, nums=0):
    """The one thing whoever is playing wants to know: is it time to give it to the AI? 'not', 'can', 'ready' or 'stop'."""
    started = any(r['kind'] == 'start' or r['to'] for r in d['reports']); done = sum(finishes(r) and r['to'] is not None for r in d['reports'])
    if v['light'] == 'red' and not nums: return {'stage': 'stop', 'head': 'Give up on this save', 'next': v['hint']}
    if not last: return {'stage': 'not', 'head': 'Not yet', 'next': 'Play, and let the game save or save it yourself.'}
    if rule and rule['agree'] > 1: return {'stage': 'ready', 'head': 'Ready. Give it to your AI now', 'next': 'Your reports agree on what done looks like.'}
    if clues > 1: return {'stage': 'ready', 'head': 'Ready. Give it to your AI now', 'next': 'What you named and counted is in the save, more than once.'}
    if nums > 1 or nums and kept: return {'stage': 'ready', 'head': 'Ready. Give it to your AI now', 'next': f'I found {nums} of the numbers you typed' + (', and more of what you did.' if kept else '. More of them make a fuller guide.')}
    if nums: return {'stage': 'can', 'head': 'You can, but it may miss things', 'next': 'I found one of the numbers you typed. One more, or something you did, and it’s ready.'}
    if kept > 1 or often > 2: return {'stage': 'ready', 'head': 'Ready. Give it to your AI now', 'next': f'{kept} {"kind" if kept == 1 else "kinds"} of thing you did {"is" if kept == 1 else "are"} in the save. More kinds make a fuller guide, but you can stop here.'}
    if rule or clues or kept: return {'stage': 'can', 'head': 'You can, but it may miss things', 'next': 'It has seen one kind of thing so far. One more that it can find, and it’s ready.' if kept else 'It has only seen one example. Tell it one more thing you finished, and it’s ready.'}
    if last['kind'] in play.TREES or last['kind'] in ('names', 'lines'):
        if done > 2 and told > 1: return {'stage': 'can', 'head': 'You can, but it may miss things', 'next': 'I can read the save, but I can’t find objectives in it. Your AI might, from what you reported.'}
        return {'stage': 'not', 'head': 'Not yet', 'next': 'Do something you’d want a tick for, save, and say what it was.' if not done else 'I haven’t found where it keeps that yet. One more thing you’d want a tick for, please.'}
    if v['hint'].startswith('Most useful'): return {'stage': 'not', 'head': 'Not yet', 'next': 'There are no names in this save, so I need more examples. ' + v['hint']}
    return {'stage': 'can', 'head': 'You can, but it may miss things', 'next': 'That’s plenty of examples, but there are no names in this save. Your AI has to work it out from them.'}


# ---------------------------------------------------------------- sorting what changed, in a save with names

PLACE = re.compile(r'pos(?:ition)?[_ ]?(?:[xyz]|l?\d+[xyz])|(?:^|_)[xyz]$|coord|rotation|angle|camera|velocity|heading|health$|timer?$|timestamp|seconds|playtime|play_time|played|date$|version|checksum|hash$|guid|uuid|seed$', re.I)


def noise(at, was, now):
    """Where you stand, how late it is: it changes every time, and says nothing about what you did."""
    last = next((str(x) for x in reversed(at) if isinstance(x, str) and not x.isdigit()), '')
    if PLACE.search(last): return True
    return any(isinstance(v, float) and v != int(v) if isinstance(v, float) and v == v and abs(v) < 1e15 else False for v in (was, now))


def family(at):
    """The name that things of one kind share: fishboneState for every fishbone."""
    if len(at) == 1: return (re.sub(r'\d+$', '#', str(at[0])) if re.search(r'\D\d{2,}$', str(at[0])) else str(at[0]),)
    if isinstance(at[-1], str) and not at[-1].isdigit() and TELLING.search(at[-1]) and len(at) == 2: return ('*', at[-1])
    out = tuple('#' if isinstance(x, int) or str(x).isdigit() else str(x) for x in at[:-1] ) + (('#',) if isinstance(at[-1], int) or str(at[-1]).isdigit() else ())
    return out


def way(was, now):
    a, b = play.number(was), play.number(now)
    if isinstance(was, bool) or isinstance(now, bool): return 'on' if b else 'off'
    if a is not None and b is not None: return 'up' if b > a else 'down'
    return 'new' if was is None else 'gone' if now is None else 'set'


def tidy_number(v):
    if v is None: return '–'
    if isinstance(v, bool): return 'yes' if v else 'no'
    return str(int(v)) if isinstance(v, float) and v == v and abs(v) < 1e15 and v == int(v) else str(v)[:40]


def parts(got):
    """What changed, put together by kind: [{'key', 'way', 'n', 'by', 'say', 'name'}], the plainest first. Places and clocks are left out."""
    if got is not None and id(got) in _parts and _parts[id(got)][0] is got: return _parts[id(got)][1]
    out = parts_(got)
    if got is not None:
        _parts[id(got)] = (got, out)
        while len(_parts) > 700: _parts.pop(next(iter(_parts)))
    return out


def parts_(got):
    groups = {}; crowd = sum(a is None and len(at) == 1 and not (play.number(b) == 0 and not isinstance(b, str)) for at, (a, b) in (got or {}).items()) > 12
    for at, (a, b) in (got or {}).items():
        if a is None and play.number(b) == 0 and not isinstance(b, str): continue   # a name that turns up with a 0 behind it: the game only got its list ready
        if not noise(at, a, b): groups.setdefault((((re.match(r'[A-Za-z]+?(?=[A-Z_\d]|$)|.', str(at[0])).group() + '…',) if crowd and a is None and len(at) == 1 and not TELLING.search(str(at[0])) else family(at)), way(a, b)), []).append((at, a, b))
    out = []
    for (key, how), rows in groups.items():
        name = ' › '.join(x for x in key if x not in ('#', '*')) or str(rows[0][0][0]); at, a, b = rows[0]; x, y = play.number(a), play.number(b)
        by = abs(y - x) if len(rows) == 1 and x is not None and y is not None and not isinstance(b, bool) else len(rows)
        say = f'{called(at)}: {tidy_number(a)} → {tidy_number(b)}' if len(rows) == 1 else f'{name}: {len(rows)} ' + {'on': 'more ticked', 'off': 'unticked', 'up': 'went up', 'down': 'went down', 'new': 'new', 'gone': 'gone', 'set': 'changed'}[how]
        out.append({'spots': [(v[0], 'off' if play.number(v[2]) == 0 else 'on') for v in rows if isinstance(v[2], bool) or play.number(v[2]) == 0 and play.number(v[1])], 'at': at, 'ends': y, 'count': len(rows) > 1 or x is not None and y is not None and not isinstance(a, bool) and not isinstance(b, bool), 'key': key, 'way': how, 'n': len(rows), 'by': by, 'say': say, 'name': name, 'words': ' '.join(str(v) for r_ in rows[:40] for v in r_[0])})
    # a total, and the list that it counts: once is enough
    keep = []
    for p in sorted(out, key=lambda p: (p['n'] > 1, len(p['name']))):
        if p['by'] > 1 and any(q['by'] == p['by'] and q['way'] in ('up', 'on') and p['way'] in ('up', 'on') and q['name'][:4].lower() == p['name'][:4].lower() for q in keep): next(q for q in keep if q['by'] == p['by'] and q['name'][:4].lower() == p['name'][:4].lower()).setdefault('also', []).append((p['key'], p['way'])); continue
        keep.append(p)
    return keep


def wiped(ps):
    """A new game: nearly everything went back at once."""
    back = sum(p['way'] in ('off', 'down', 'gone') for p in ps); return len(ps) > 6 and back > 2 * (len(ps) - back)


LIKE = {'mission': r'mission|level|chapter|episode|stage|race|round', 'objective': r'objective|goal|task|quest|mission', 'found': r'collect|found|pick|secret|relic|item|treasure', 'kill': r'kill|enem|slain|frag|defeat'}
WORDS = [(r'\b(die[ds]?|dead|death|los[et] (?:a |one |my )?li(?:fe|ves)|killed me)\b', ((r'\bli(?:ves|fe)\b', 'down'), (r'death|died|dead', 'up'))), (r'\bgame ?over\b|\bcontinued?\b', ((r'\bli(?:ves|fe)\b', 'up'), (r'game ?over|continue', 'up'))), (r'\b(won|win|victory|beat)\b', ((r'\bw[io]n|victor|beat|defeat', 'up'),)), (r'\b(money|cash|gold|coins?)\b', ((r'money|cash|gold|coin|credit', 'up'),))]
SPOTS = {'checkpoint', 'tutorial', 'level', 'chapter', 'meet', 'met', 'scene', 'intro', 'map', 'cutscene'}   # where you are, or who you met: never a kill or a thing you picked up
PLAIN = {'reached', 'started', 'ended', 'took', 'made', 'with', 'from', 'into', 'that', 'this', 'some', 'done', 'have', 'been', 'lost', 'level', 'game', 'collected', 'completed', 'finished', 'found', 'talked', 'unlocked', 'opened', 'another', 'next', 'first', 'save', 'new'}


def slot(kind, what): return 'own-' + ' '.join(what.lower().split()) if kind == 'other' else kind


def stem(w): return re.sub(r'(?<=\w\w)(ies|es|s|ed|ing)$', '', w)


def tokens(text):
    """The words in a name such as holeRats or hole_rats_2: {'hole', 'rat'}."""
    return {stem(w.lower()) for w in re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])', str(text)) if len(w) > 2}


def named(p, kind, what, detail=''):
    """Whether what changed is called what somebody called it."""
    down = p['way'] in ('off', 'down', 'gone'); text = p['words']; low = ' '.join(re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])', text)).lower() + ' ' + text.lower()
    if kind != 'other' and kind in LIKE and not down and (re.search(LIKE[kind], low) or kind == 'found' and (p['way'] == 'on' and p['n'] > 4 or p['by'] > 4 and any(w == 'on' for _, w in p.get('also', ())))): return True
    for said_, has in WORDS:
        if kind == 'other' and re.search(said_, what.lower()):
            for name, how in has:
                if re.search(name, low): return down if how == 'down' else not down
    if down: return False
    mine = {stem(w) for w in re.findall(r'[a-z]{3,}', f'{what} {detail}'.lower()) if w not in PLAIN and w not in COMMON}; plain = re.sub(r'[^a-z0-9]+', '', text.lower())
    return bool(mine & tokens(text)) or any(len(w) > 3 and w in plain for w in mine)


def expected(ps, kind, what, detail='', keys=()):
    """(how many of something the save counted, in its own words), as far as it can tell. None when it can't."""
    if re.search(WORDS[1][0], what.lower()): return None   # a game over is one game over, however many lives come back
    keys = set(map(tuple, keys)); all_ = lambda p: {(p['key'], p['way'])} | set(p.get('also', ()))
    good = [p for p in ps if (all_(p) & keys if keys else named(p, kind, what, detail))]
    good = [p for p in good if p['count']]
    return (int(good[0]['by']), good[0]['say']) if good and good[0]['by'] == int(good[0]['by']) and good[0]['by'] < 1000 else None


def odd_ones(rows, saves):
    """(saves where something filled up again, like lives after a game over: {to: part}, saves where things went back, as when an older save is loaded: {to})."""
    seen = {}; ways = {}; fills, backs = {}, set()
    for r, got, why in rows:
        if r['to'] is None or r['to'] in seen or not got: continue
        seen[r['to']] = parts(got)
        for p in seen[r['to']] if not wiped(seen[r['to']]) else (): ways.setdefault(p['key'], {}).setdefault(p['way'], set()).add(r['to'])
    top = {}
    for _, o in saves:
        for at, v in o['flat'].items():
            if len(at) == 1 and play.number(v) is not None and not isinstance(v, bool): top[at] = max(top.get(at, play.number(v)), play.number(v))
    for to, ps in seen.items():
        if wiped(ps): continue
        full = [p for p in ps if p['way'] == 'up' and p['n'] == 1 and p['count'] and p['by'] > 1 and len(ways[p['key']].get('down', set()) - {to}) >= len(ways[p['key']]['up']) and p['ends'] == top.get(p['at'])]
        if full: fills[to] = full[0]
        lost = [p for p in ps if p['way'] in ('down', 'off') and (ways[p['key']].get('up', set()) | ways[p['key']].get('on', set())) - {to}]
        if len(lost) > 1 and not any(p['way'] in ('up', 'on') for p in ps if p not in full): backs.add(to)
    return fills, backs


def sift(item, d, rows, fills=None, backs=(), partly=False, left=()):
    """For every kind of thing somebody reported, whether the save keeps it: {slot: {'v': 'yes' | 'maybe' | 'no', 'say', 'keys', 'times', 'where'}}."""
    spans, kinds, fills = {}, {}, fills or {}
    for r, got, why in rows:
        if r['to'] is None or r['kind'] in ('start', 'steam') or why in ('gone', 'first', 'other', 'level', 'crowd'): continue
        one = spans.setdefault(r['to'], {'got': got, 'why': why, 'parts': parts(got) if got else [], 'said': {}})
        if r['kind'] != 'nothing': one['said'].setdefault(slot(r['kind'], r['what']), []).append(r)
    good = {t: s for t, s in spans.items() if not wiped(s['parts']) and t not in backs}; all_ = lambda p: {(p['key'], p['way'])} | set(p.get('also', ())); marks = lambda s: {k for p in s['parts'] for k in all_(p)}
    for t, s in spans.items():
        for k, rs in s['said'].items():
            one = kinds.setdefault(k, {'kind': rs[0]['kind'], 'what': rs[0]['what'], 'say': sort_of(rs[0]), 'at': [], 'times': 0}); one['times'] += 1
            if t in good: one['at'].append(t)
    seen_ways = {}
    for s in good.values():
        for p in s['parts']: seen_ways.setdefault(shape(p['at']), set()).add(p['way'])
    # values that go up and down, or come back from where they were, are chance
    swings = lambda form, how: {'up', 'down'} <= seen_ways.get(form, set()) or {'on', 'off'} <= seen_ways.get(form, set()) or bool(left and any(left[(form, v)] for v in (('0', 'False', '0.0') if how in ('off', 'down') else ('True',))))
    both_ways = {}   # the same for one thing: a counter that also went down isn't one, except when a new game began
    for s in spans.values():
        if not wiped(s['parts']):
            for m in marks(s): both_ways.setdefault(m[0], set()).add(m[1])
    turned = {(k, w) for k, ws in both_ways.items() if {'up', 'down'} <= ws or {'on', 'off'} <= ws for w in ws}
    out, label = {}, {}
    for s in good.values():
        for p in s['parts']:
            for k in all_(p): label.setdefault(k, p['name'])
    claims = {k: {m for s in good.values() for p in s['parts'] if named(p, x['kind'], x['what']) for m in all_(p)} for k, x in kinds.items()}
    for k, x in kinds.items():
        down = {m for m in claims[k] if m[1] == 'down'}   # lives that filled up again say nothing about how often you died
        at = [t for t in x['at'] if not (t in fills and any(m[0] == fills[t]['key'] for m in down))]; byte = [t for t in at if isinstance(good[t]['why'], tuple)]; names = [t for t in at if t not in byte]; keys, v = set(), 'maybe'
        put = lambda v, keys=(): out.__setitem__(k, {'v': v, 'say': {'yes': 'It keeps this', 'maybe': 'Not sure yet', 'no': 'Not kept. Don’t bother'}[v], 'keys': sorted(keys, key=str), 'times': x['times'], 'name': x['say'], 'where': list(dict.fromkeys(label[m] for m in sorted(keys, key=str) if m in label))[:2]})
        if not names: put('no' if len(byte) > 3 and all(good[t]['why'][1] == 0 for t in byte) else 'maybe'); continue
        many = {t: sum(r.get('many', 1) for r in good[t]['said'][k]) for t in names}; words = ' '.join(r.get('detail') or '' for t in names for r in good[t]['said'][k])
        every = set.intersection(*(marks(good[t]) for t in names)); rest = [marks(s) for t, s in good.items() if t not in names and s['got'] is not None and not isinstance(s['why'], tuple)]
        name = {m for t in names for p in good[t]['parts'] if named(p, x['kind'], x['what'], words) for m in all_(p)}; hits = [t for t in names if marks(good[t]) & name]
        taken = {m for z, c in claims.items() if z != k for m in c} | {(p['key'], p['way']) for s in good.values() for p in s['parts'] if tokens(p['words']) & SPOTS and not tokens(p['words']) & tokens(x['say'].lower()) and x['kind'] not in ('mission', 'objective')}
        steady = {(p['key'], p['way']) for p in good[names[0]]['parts'] if p['count'] and p['way'] in ('up', 'on')}
        for t in names: steady &= {(p['key'], p['way']) for p in good[t]['parts'] if p['count'] and p['by'] == many[t]}
        steady -= taken | turned; own = {m for m in every if not any(m in z for z in rest)} - taken - turned
        word = {m for t in names for p in good[t]['parts'] if x['kind'] == 'other' and named(p, 'other', x['what'], words) or tokens(words) & tokens(p['words']) for m in all_(p)}
        off_ = [t for t in hits if not any(all_(p) & name and (all_(p) & word or not p['count'] or p['by'] == many[t] or p['way'] == 'on') for p in good[t]['parts'])]   # called "items", and it went up by 5 for one dog tag
        if len(hits) * 2 > len(names) and len(off_) * 2 >= len(hits): put('maybe', ())
        elif len(hits) * 2 > len(names): put('yes', name)
        elif steady and (len(names) > 1 or max(many.values()) > 2): put('yes', steady & own or steady) if steady & own and (rest or len(names) > 2 or max(many.values()) > 2) or len(steady) == 1 and (max(many.values()) > 2 or len(names) > 2) else put('maybe', steady)
        elif len(names) > 1 and rest and own: put('yes', own)
        elif len(names) > 1 and not every or len(names) > 2 and len(rest) > 1 and not own: put('no')
        else: put('maybe')
        if out[k]['v'] == 'maybe' and len(names) > 2:
            ended = [{(shape(at_), w_) for p in good[t]['parts'] for at_, w_ in p['spots'] if not all_(p) & taken} for t in names]; both = set.intersection(*ended) if ended else set(); else_ = [{x for p in s['parts'] for x in ((shape(a_), w_) for a_, w_ in p['spots'])} for t, s in good.items() if t not in names]
            both = {m for m in both if (len(m[0]) > 1 or '#' in m[0][0]) and not swings(m[0], m[1])} - {m for z in else_ for m in z}
            if both: put('yes', {(p['key'], p['way']) for t in names for p in good[t]['parts'] if any((shape(a_), w_) in both for a_, w_ in p['spots'])})
        if out[k]['v'] == 'no':
            loose = [{(shape(p['at']), p['way']) for p in good[t]['parts'] if not all_(p) & taken} for t in names]; same = set.intersection(*loose) if loose else set(); quiet = [{(shape(p['at']), p['way']) for p in s['parts']} for t, s in good.items() if t not in names]
            gone_ = {m for m in same if m[1] in ('off', 'down', 'on', 'up') and not any(m in q for q in quiet) and not swings(m[0], m[1])}
            if gone_ and len(names) > 1: put('yes' if len(names) > 2 else 'maybe', {(p['key'], p['way']) for t in names for p in good[t]['parts'] if (shape(p['at']), p['way']) in gone_})
            elif sum(not x for x in loose) < 2 or len(names) < 3 or partly: put('maybe')
    return out


def counts(item, d, rows):
    """What the save keeps track of by itself, as far as it moved while somebody played: the names of it."""
    seen = {}
    for r, got, why in rows:
        ps = parts(got) if got else []
        if wiped(ps): continue
        for p in ps: seen.setdefault(p['name'], p)
    return list(seen)[:24]


# ---------------------------------------------------------------- numbers that the game shows

def files_at(d, n):
    """{file: save} of everything the game had written up to a save: what wasn't written again is still true."""
    end = event_end(d, n); out = {}
    for s in d['saves']:
        if s['n'] <= end: out[f'{s["w"]}/{s["name"]}'] = s
    lone = {}   # of slots, each with a name of its own, only the newest counts
    for k, s in out.items(): lone[s['w']] = max(lone.get(s['w'], (0, '')), (s['n'], k))
    return {str(w): out[k] for w, (_, k) in lone.items()}


def stat_files(item, d, n): return {w: o['stat'] for w, o in ((w, opened(item, s)) for w, s in files_at(d, n).items()) if o}


def stats(item, values, save=None):
    """What the game's own screen says right after a save: [{'name', 'value'}]."""
    line = lambda v, most: ' '.join(str(v if v is not None else '').split())[:most]
    if not isinstance(values, list) or not 0 < len(values) <= 60 or any(not isinstance(v, dict) for v in values): raise ValueError('Fill in at least one number.')
    rows = [(line(v.get('name'), 60), line(v.get('value'), 24)) for v in values]
    for name, v in rows:
        if not name: raise ValueError('Say what the number is, such as Cars stolen.')
        try: gamestats.meanings(v)
        except ValueError: raise ValueError(f'“{v}” for {name} isn’t a number I can use. Type it the way the game shows it, such as 143, 12,450 or 3:45:10.')
    if len({n.lower() for n, _ in rows}) < len(rows): raise ValueError('The same name is there twice.')
    with LOCK:
        d = need(item)
        if not d['saves']: raise ValueError('Let the game save once first.')
        if save is not None and not any(s['n'] == save for s in d['saves']): raise ValueError('That save isn’t kept any more. Let the game save again.')
        n = event_end(d, save if save is not None else d['saves'][-1]['n']); d.setdefault('stats', [])
        for name, v in rows:
            one = next((x for x in d['stats'] if x['name'].lower() == name.lower()), None)
            if not one:
                if len(d['stats']) >= 60: raise ValueError('That’s 60 of them, which is as many as I can follow. Remove one first.')
                one = {'name': name, 'seen': []}; d['stats'].append(one)
            one['seen'] = sorted([o for o in one['seen'] if event_end(d, o['n']) != n] + [{'n': n, 'v': v, 'at': time.time()}], key=lambda o: o['n'])[-12:]
        _quiet.pop(item, None); store(item, d)
    after(item); WAKE()


def stat_out(item, name, n=None):
    """One number that was typed wrong goes, or the whole thing."""
    with LOCK:
        d = need(item); one = next((x for x in d.get('stats', []) if x['name'] == name), None)
        if not one: raise ValueError('That one isn’t there any more.')
        if n is not None: one['seen'] = [o for o in one['seen'] if o['n'] != n]
        if n is None or not one['seen']: d['stats'].remove(one)
        store(item, d)
    WAKE()


_stat = {}


def stat_of(item, d, x):
    """Where one of those numbers is, as far as it can be told now."""
    have = {s['n'] for s in d['saves']}; seen = [o for o in x['seen'] if o['n'] in have]; key = (item, d['since'], x['name'], tuple((o['v'], tuple(sorted((w, s['sha']) for w, s in files_at(d, o['n']).items()))) for o in seen))
    if key not in _stat:
        if not seen: return {'v': 'no', 'n': 0, 'place': None, 'odd': None, 'many': 0}
        _stat[key] = {**gamestats.result(x['name'], [(stat_files(item, d, o['n']), o['v']) for o in seen], [stat_files(item, d, s['n']) for s in d['saves'][1:][-6:]]), 'seen': seen}
        while len(_stat) > 300: _stat.pop(next(iter(_stat)))
    return _stat[key]


def stat_says(item, d, x, n):
    """What a number that was found is in some save. None when it can't be told, or when the save keeps it in another unit."""
    g = stat_of(item, d, x)
    if not g['place'] or g['place']['unit'] != 'plain': return None
    v = gamestats.of(stat_files(item, d, n), g['place']); return None if v is None else int(v) if v == int(v) else round(v, 2)


def stat_moves(item, d, a, b):
    """{name: (before, after)} of the numbers that were found, between two saves."""
    out = {}
    for x in d.get('stats', []):
        if stat_of(item, d, x)['v'] not in ('found', 'likely'): continue
        p, q = stat_says(item, d, x, a), stat_says(item, d, x, b)
        if p is not None and q is not None and p != q: out[x['name']] = (p, q)
    return out


def stat_list(item, d):
    out = []; last = d['saves'][-1]['n'] if d['saves'] else 0
    for x in d.get('stats', []):
        g = stat_of(item, d, x); one = x['seen'][-1]; v = g['v']; many = f'{g["n"]:,}'
        say = {'found': 'Found it', 'likely': 'Probably found it. Update it once more, when it has changed, to be sure', 'left': f'{many} possible {"place" if g["n"] == 1 else "places"} left. Update it again when it has changed', 'common': 'Too small or too common to look for yet. Update it when it’s a bigger number',
               'no': 'I can’t find it in this save' + ('. The number may be wrong, or the game keeps it another way' if g['many'] > 1 or len(x['seen']) > 1 else ' as that number. Check it, or try once more after the next save')}[v]
        odd = g.get('seen', [])[g['odd']] if g.get('odd') is not None else None; now = stat_says(item, d, x, last) if v in ('found', 'likely') and last else None
        if v == 'found' and g['place'].get('sum', 1) > 1: say += f', as {g["place"]["sum"]} numbers in a row that the game adds up'
        short = {'found': '✓ Found', 'likely': 'Probably found', 'left': f'{many} {"place" if g["n"] == 1 else "places"} left' if g['n'] < 1000 else 'Lots of places left', 'common': 'Too small yet', 'no': 'Not found'}[v]
        out.append({'name': x['name'], 'v': v, 'say': say, 'short': short, 'last': one['v'], 'at': int(next((s['at'] for s in d['saves'] if s['n'] == one['n']), one['at']) * 1000), 'n': one['n'], 'times': len(x['seen']), 'now': now, 'where': ' › '.join(map(str, g['place']['at'])) if g['place'] and g['place']['by'] == 'name' else '', 'odd': {'n': odd['n'], 'v': odd['v']} if odd else None})
    return out


def stat_tell(item, d):
    """The same for the AI, as something it can put in a save map."""
    rows = []; order = {str(k): w for k, w in enumerate(d['watch'])}
    for x in d.get('stats', []):
        g = stat_of(item, d, x); c = g['place']
        if not c: continue
        w = order.get(c['file']) or {}; file = w.get('name') or '*' + w.get('ext', ''); sure = '' if g['v'] == 'found' else ' (likely, not certain)'
        read = ', '.join(f'{o["v"]}' for o in g['seen'])
        if c['by'] == 'name': how = f'the name {json.dumps(list(c["at"]), ensure_ascii=False)}'
        else:
            how = {'at': c['at'], 'size': c['size']}
            if c['code'][0] == '>': how['big'] = True
            if c['code'][1] in 'fd': how['float'] = True
            if c['by'] == 'end': how['end'] = True
            if c['by'] == 'after': how['after'] = c['mark'].decode('ascii')
            if c['by'] == 'code': how['bytes'] = c['mark'].hex()
            if c.get('sum', 1) > 1: how['sum'] = c['sum']
            how = '`"format": "bytes"`, after the same `unpack` as the rest, with `' + json.dumps(how) + '` in `read`'
        rows.append(f'- **{x["name"]}**{sure}: `{file}`, {how}' + (f'. The save keeps it {gamestats.WHY.get(c["unit"].strip(), "another way")}' if c['unit'] != 'plain' else '') + f'. The game showed {read}.')
    if not rows: return ''
    return '**Numbers the game shows on its own screen, and where the save keeps them.** I typed them in after a save, and these are the places that had the right number every time. Use them for things like “run over 100”, with `"values": [100, 4000000000]`, and pick amounts that can really be reached. A file can have a second entry in `sources` when it needs another `format`.\n\n' + '\n'.join(rows)


def newest(item, d, skip=False):
    """What moved in the newest save, whether or not somebody has said anything about it."""
    if len(d['saves']) < 2: return []
    r = {'to': d['saves'][-1]['n'], 'from': d['saves'][0]['n'], 'kind': 'other', 'what': ''}
    if skip: r['span'] = skipped(d)[0]
    was = prior(d, r); got, why = compare(item, d, {**r, 'from': was}); ps = parts(got) if got else []; own = [f'{k}: {a} → {b}' for k, (a, b) in stat_moves(item, d, was, r['to']).items() if not any(p['say'].endswith(f': {a} → {b}') for p in ps)]
    return ['Nearly everything went back, like a new game'] if wiped(ps) else own[:5] + [p['say'] for p in ps[:5]] + ([f'and {len(ps) - 5} more'] if len(ps) > 5 else [])


def counted_now(item, d, t, skip=False):
    """What the newest save says about each kind, before somebody has to count it: {slot: {'n', 'say'}}."""
    if len(d['saves']) < 2: return {}
    r = {'to': d['saves'][-1]['n'], 'from': d['saves'][0]['n'], 'kind': 'other', 'what': '', **({'span': skipped(d)[0]} if skip else {})}
    got, why = compare(item, d, {**r, 'from': prior(d, r)}); ps = parts(got) if got else []; out = {}
    if wiped(ps): return out
    was = prior(d, r); moves = stat_moves(item, d, was, r['to'])
    kinds = {**{k: {'kind': k, 'what': '', 'v': '', 'keys': []} for k in DONE}, **{slot(x['kind'], x['what']): {'kind': x['kind'], 'what': x['what'], 'v': '', 'keys': []} for x in again(d)}}
    import matching
    for k, x in kinds.items():
        row = matching.counted(item, d, x, got) if got else None
        if row and len(row[1]) == 1: out[k] = {'n': row[0], 'say': ''}; continue
        if row: continue   # two kinds share that row, so it can't say how many of this one
        mine = [b - a for n, (a, b) in moves.items() if x['kind'] == 'other' and gamestats.words(x['what']) & gamestats.words(n) and 0 < b - a < 1000 and b - a == int(b - a)]
        if len(mine) == 1: out[k] = {'n': int(mine[0]), 'say': ''}; continue
        have = t['kinds'].get(k, {}); hit = expected(ps, x['kind'], x['what'], '', have.get('keys', []) if have.get('v') == 'yes' else [])
        if hit: out[k] = {'n': hit[0], 'say': hit[1]}
        elif have.get('v') == 'yes' and not any({(p['key'], p['way'])} | set(p.get('also', ())) & set(map(tuple, have['keys'])) for p in ps if (p['key'], p['way']) in set(map(tuple, have['keys'])) or set(p.get('also', ())) & set(map(tuple, have['keys']))): out[k] = {'n': 0, 'say': ''}
    return out


def filled_now(item, d):
    """When something filled up again in the newest save: ['lives', 2, 7]. It's most likely a game over."""
    if len(d['saves']) < 3: return None
    last = d['saves'][-1]['n']; fake = {'n': 0, 'to': last, 'from': d['saves'][0]['n'], 'kind': 'other', 'what': ''}; rows = []
    for s in d['saves'][1:][-25:]:
        r = {**fake, 'to': s['n']}; r['from'] = prior(d, r); rows.append((r, *compare(item, d, r)))
    p = odd_ones(rows, [(s, o) for s, o in ((s, opened(item, s)) for s in d['saves'][-60:]) if o])[0].get(last); return [p['name'], tidy_number(p['ends'] - p['by']), tidy_number(p['ends'])] if p else None


def called(at): return str(at[0]) if len(at) == 1 or len(at) == 2 and re.search(r'stat|done|complet|finish|unlock|flag|value|progress', str(at[-1]), re.I) else ' › '.join(map(str, at[:-1] if len(at) > 2 else at))


def lines_of(r, got, why, rule, kinds=None):
    """What one report turned out to be, in plain words."""
    if why == 'waiting': return ['Noted. Now save in the game.'], 'wait'
    if why == 'first': return ['Your starting point.' if r['kind'] == 'start' else 'There was no save before this one, so there’s nothing to compare it with.'], ''
    if why == 'crowd': return ['Many names came or went at once, so I can’t tell which one this was.'], ''
    if why == 'level': return ['Another level was loaded in between, so nearly everything changed.'], ''
    if why in ('gone', 'other'): return ['The saves around it aren’t there any more.' if why == 'gone' else 'The first save of this kind, so there’s nothing before it to compare with. It’s the new starting point.'], ''
    if isinstance(why, tuple): return [f'{why[1]:,} of {why[2]:,} bytes changed.' if why[1] >= 0 else 'Too big to compare byte by byte.'], ''
    show = tidy_number; best = [f'{called(at)}: {show(a)} → {show(b)}' for at, (a, b) in got.items() if rule and shape(at) == rule['form'] and str(b) == rule['done']]
    found = clue(r, got)
    if found:
        plain = lambda x: re.sub(r'[^a-z0-9]+', '', str(x).lower()); words = [plain(w) for w in clue_words(r)]
        spot = [f'{called(at)}: {show(a)} → {show(b)}' for at, (a, b) in got.items() if (any(w in plain(' '.join(map(str, at))) for w in words) if found[0] == 'name' else went_up(at, a, b, found[1]))]
        if spot: return spot[:4], 'good'
    ps = parts(got) if got else []; mine = set(map(tuple, (kinds or {}).get(slot(r['kind'], r['what']), {}).get('keys', []))); hit = [p for p in ps if (p['key'], p['way']) in mine]
    if hit and not wiped(ps): return list(dict.fromkeys((best[:2] if finishes(r) else []) + [p['say'] for p in hit]))[:4], 'good'
    if best and finishes(r): return best[:4], 'good'
    if not got: return ['Nothing I can read changed.'], ''
    if wiped(ps): return ['Nearly everything went back to the start, like a new game.'], ''
    return [p['say'] for p in ps[:5]] + ([f'and {len(ps) - 5} more kinds of change.'] if len(ps) > 5 else []) or ['Nothing in it that says what you did.'], ''


def story(item, d):
    """The saves so far, newest first: when, which one, and what was said about it."""
    main, out = main_of(item, d), []; about = {}
    for r in d['reports']:
        if r['to']: about.setdefault(event_end(d, r['to']), []).append(said(r))
    often = Counter(s['name'] for s in d['saves'])   # a name that is used every time says nothing about one save
    done = set(); under = [(event_end(d, r['span']), event_start(d, r['to'])) for r in d['reports'] if r.get('span') and r['to']]
    for s in reversed(d['saves']):
        end = event_end(d, s['n'])
        if s['w'] != main and any(x['w'] == main and x['n'] <= end and event_end(d, x['n']) == end for x in d['saves']) or end in done: continue
        done.add(end); stem = Path(s['name']).stem; name = '' if often[s['name']] > 1 or savekit.slots([s['name']]) or re.fullmatch(r'(?:auto|quick)?[ _-]*(?:save|game|slot|check ?point|profile|campaign)?s?[ _-]*\d*', stem, re.I) or not re.search(r'[A-Za-z]{3}', stem) else re.sub(r'[_-]+', ' ', stem).strip()
        out.append({'n': s['n'], 'name': s['name'], 'at': int(s['at'] * 1000), 'level': (opened(item, s) or {}).get('level', '') if len(out) < 8 else '', 'said': about.get(end, []), 'covered': any(a < end < b for a, b in under), 'same': not about.get(end) and still_same(item, d, s['n']), 'guess': name if not about.get(end) else ''})
        if len(out) == 12: break
    return out


def main_near(item, d, n):
    """The save itself, out of the files that were written along with this one."""
    main, end = main_of(item, d), event_end(d, n); near = [s['n'] for s in d['saves'] if n <= s['n'] <= end and s['w'] == main]
    return near[0] if near else n


COMMON = {'unsure', 'unknown', 'not sure', 'no idea', 'mission', 'level', 'first', 'second', 'third', 'final', 'against', 'which', 'enemy', 'game', 'after', 'before', 'found', 'finished', 'completed', 'objective', 'north', 'south', 'state', 'value', 'player'}


def clue_words(r):
    """What to look for in the save, from the name somebody gave: all of it first, and then the longer words in it."""
    out = [w.strip() for w in re.split(r'[,;/]| and ', (r.get('detail') or '').lower()) if len(w.strip()) > 3]
    return [w for w in dict.fromkeys(out + [x for w in out for x in re.findall(r"[^\W_]{5,}", w)]) if w not in COMMON]


def went_up(at, a, b, many):
    """A counter that went up by just this many. How far along something is ("state") isn't a counter, and a small step from anywhere is too easily chance."""
    a, b, last = play.number(a), play.number(b), str(at[-1]).lower()
    if a is None or b is None or b - a != many or re.search(r'stat(e|us)$|flag|time|date|version', last): return False
    return many > 4 or a == 0 or bool(re.search(r'count|found|total|kill|num|collect|got|amount', ' '.join(map(str, at)).lower()))


def clue(r, got, alike=0):
    """A name or a number somebody gave that is in what changed: ('name' | 'number', it), or None. alike: how many of the same kind were said for this save."""
    if not got: return None
    words = clue_words(r)
    plain = lambda x: re.sub(r'[^a-z0-9]+', '', str(x).lower())
    for w in words:
        if len(plain(w)) > 3 and any(plain(w) in plain(' '.join(map(str, at))) for at in got): return 'name', w
    for many in {r.get('many', 1), alike}:
        if many > 1 and any(went_up(at, a, b, many) for at, (a, b) in got.items()): return 'number', many
    return None


def alike(r, d): return sum(x.get('many', 1) for x in d['reports'] if x['to'] == r['to'] and sort_of(x) == sort_of(r))


def worth(r, got, why, rule, base, d=None, kinds=None, fills=None, backs=()):
    """Whether one report helps, and why not: ('good' | 'some' | 'poor' | '', what to say). base: how much changes when nothing happens."""
    if r['kind'] == 'start' or why in ('waiting', 'first', 'gone'): return '', ''
    if r.get('older'): return 'good', 'Not the save before it, so this says nothing about what you did. I go on from there.'
    if again_said(r): return 'good', 'A new game. I keep what I learnt before, and go on from here.'
    if why == 'level': return ('some', 'Useful for missions: another level was loaded.') if r['kind'] == 'mission' else ('poor', 'Another level was loaded in between. Save, do one thing, and save again in the same level.')
    if why == 'crowd': return 'some', 'I can read the names in this save, but not what’s behind them. Your AI may see more in it.'
    if why == 'other': return 'poor', 'It came with the first save of its kind. Say it again after the next one.'
    if r['kind'] == 'nothing': return 'good', 'Useful: this is what changes by itself.'
    if isinstance(why, tuple):
        many = why[1]
        if many < 0: return 'poor', 'Too big to compare.'
        if many <= max(1500, 4 * base): return 'good', 'Useful: only a little changed.'
        if many <= max(6000, 12 * base): return 'some', 'Of some use: quite a lot changed at once.'
        return 'poor', 'Too much happened at once to tell what was what. A save right before it and one right after would help, or the same thing a few more times.'
    found = clue(r, got, alike(r, d) if d else 0)
    if found: return 'good', f'Useful: “{found[1]}” is in the save by name.' if found[0] == 'name' else f'Useful: a number went up by exactly {found[1]}.'
    ps = parts(got) if got else []; one = (kinds or {}).get(slot(r['kind'], r['what']))
    if got and wiped(ps): return 'some', 'A new game. I keep what I learnt before, and go on from here.'
    if r['to'] in backs: return 'some', 'It looks like you loaded an older save, so this doesn’t count for or against anything.'
    full = (fills or {}).get(r['to'])
    if full and re.search(WORDS[0][0], r['what'].lower()): return 'some', f'“{full["name"]}” filled up again here, like a game over, so I can’t count how often it was.'
    if one and one['v'] == 'yes' and any((p['key'], p['way']) in set(map(tuple, one['keys'])) for p in ps): return 'good', 'Useful: I can see it in the save.'
    if one and one['v'] == 'no': return 'poor', 'I can’t find this in the save. You may as well stop reporting it.'
    if not isinstance(why, tuple) and not finishes(r) and r['kind'] == 'kill':
        before = sum(x['kind'] == 'kill' and x['to'] is not None for x in d['reports']) if d else 0
        return 'poor', 'I can’t see this in the save.' + (' You may as well stop reporting it.' if before > 1 else '')
    if d and r['kind'] not in ('objective', 'mission') and any(x['to'] == r['to'] and x['kind'] in ('objective', 'mission') for x in d['reports'] if x['to'] is not None): return ('some', 'Of some use: something changed, but it came with something you finished, so I can’t tell which is which.') if got else ('poor', 'Nothing I can read changed. Either the game doesn’t keep this, or it saved before it happened.')
    if rule and finishes(r) and got and any(shape(at) == rule['form'] and str(now) == rule['done'] and was != now for at, (was, now) in got.items()): return 'good', 'Useful: I can see it in the save.'
    if not got: return 'poor', 'Nothing I can read changed. Either the game doesn’t keep this, or it saved before it happened.'
    if len(ps) > 25: return 'poor', 'Too many different things changed to tell which one this was. Say it again after another save.'
    if one and one['v'] == 'maybe': return 'some', 'Of some use: say it once more after another save, and I can tell if the game keeps it.'
    return ('some', 'Of some use: something changed, but I’m not sure what it means yet.') if r['kind'] in DONE or r['kind'] in ('other', 'steam') else ('some', 'Of some use: it shows what isn’t an objective.')


def off(r, got, d, t, item):
    """How many the save counted, when that isn't what somebody said. 0 when it's the same, or when it can't tell."""
    if r['kind'] in ('start', 'nothing', 'steam') or not got or r['to'] in t['backs'] or r['to'] in t['fills'] and re.search(WORDS[0][0], r['what'].lower()): return 0
    ps = parts(got); key = slot(r['kind'], r['what']); have = t['kinds'].get(key, {})
    if wiped(ps) or sum(slot(x['kind'], x['what']) == key for x in d['reports'] if x['to'] == r['to']) != 1: return 0
    import matching
    row = matching.counted(item, d, r, got)
    if row:   # the list says which switches these are, so nothing else has to be counted
        told = sum(x.get('many', 1) for x in d['reports'] if x['to'] == r['to'] and matching.group_of(matching.C.load(item), x)[0] in row[1]); return row[0] - told + r.get('many', 1) if len(row[1]) == 1 and row[0] and row[0] > told - r.get('many', 1) and row[0] != told else 0
    hit = expected(ps, r['kind'], r['what'], r.get('detail') or '', have.get('keys', [])) if have.get('v') == 'yes' else None
    return hit[0] if hit and hit[0] and hit[0] != r.get('many', 1) else 0


def known_things(d):
    """How many things the save map of this game on this PC knows, for a list to begin with."""
    import gamemap
    m = gamemap.load(d['title']) if gamemap.FOLDER else None; return sum(not catalogue.part_of(i) for i in m['facts']) if m else 0


def made_of(item):
    import guidemake
    try: return guidemake.told(item)
    except (ValueError, KeyError, TypeError, OSError): return None


def state(item, here=False):
    d = load(item)
    if not d: game = GAME(item); return {'on': False, 'title': game['title'] if game else '', 'started': False}
    t = think(item, d); used = max(told_of(d), default=0); last = d['saves'][-1] if d['saves'] else None; since, left = skipped(d, item); fresh_ = bool(last and event_end(d, last['n']) > used); waiting = next((said(r) for r in d['reports'] if r['to'] is None), ''); count = Counter(r['kind'] for r in d['reports'] if r['to'])
    base = min((w[1] for x, _, w in t['rows'] if x['kind'] == 'nothing' and isinstance(w, tuple) and w[1] >= 0), default=0); tale = story(item, d); kinds = t['kinds']
    waits = [said(r) for r in d['reports'] if r['to'] is None]; shared = Counter(r['to'] for r in d['reports'] if r['to']); names = {}
    for x in t['names']: names.setdefault(x['level'], []).append({k: x[k] for k in ('name', 'value', 'done')})
    import checklist, matching, savenames
    try: kept_names = len(savenames.of(item, d)[0])
    except (ValueError, KeyError, TypeError, IndexError, AttributeError): kept_names = 0
    try: check = checklist.told(item, d, fresh_)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error: print('Guide builder, checklist:', type(error).__name__, str(error)[:160]); check = None
    try: able = matching.can(item, d)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error: print('Guide builder, matching:', type(error).__name__, str(error)[:160]); able = None
    return {'on': d['on'], 'started': True, 'title': d['title'], 'check': check_of(item, d, t), 'way': d.get('way') or '', 'list': catalogue.told(item), 'knows': known_things(d) if not catalogue.load(item) else 0, 'design': made_of(item), 'listed': (GAME(item) or {}).get('listed', False), 'able': able, 'tick': check, 'kept': kept_names, 'linked': sum(bool(f.get('save')) for f in ((catalogue.load(item) or {}).get('facts') or {}).values()), 'calms': [x['n'] for x in tale if event_end(d, x['n']) in (d.get('calm') or [])], 'done': {k: d['done'][k] for k in ('name', 'what')} if d.get('done') else None, 'steam': bool(d.get('steam')), 'send': d.get('send', True), 'auto': d.get('auto') is True, 'waits': waits, 'stage': t['stage'], 'head': t['head'], 'next': t['next'], 'proof': t['proof'], 'packed': int(d['packed'] * 1000) if d.get('packed') else 0, 'fresh': sum(r['to'] is not None and r['kind'] != 'start' and r['at'] > d['packed'] for r in d['reports']) if d.get('packed') else 0, 'told': sum(r['kind'] != 'start' for r in d['reports']), 'stats': stat_list(item, d), 'make': d.get('make') or {}, 'story': tale, 'files': sorted({s['name'] for s in d['saves'] if tale and any(s['n'] <= n <= event_end(d, s['n']) or n <= s['n'] <= event_end(d, n) for n in [tale[0]['n']])}), 'repeat': [{'kind': x['kind'], 'what': x['what'], 'say': x['say'], 'many': x['many']} for x in again(d) if x['kind'] == 'other' and slot('other', x['what']) not in d.get('gone', [])][:14], 'gone': d.get('gone', []), 'bin': said(d['bin'][-1]) if d.get('bin') else '', 'kinds': {k: {'v': v['v'], 'say': v['say'], 'where': v['where'], 'times': v['times'], 'name': v['name']} for k, v in kinds.items()}, 'counts': counts(item, d, t['rows']), 'moved': newest(item, d) if fresh_ else [], 'movedAll': newest(item, d, True) if fresh_ and left else [], 'expect': counted_now(item, d, t) if fresh_ else {}, 'expectAll': counted_now(item, d, t, True) if fresh_ and left else {}, 'skipped': left if fresh_ else 0, 'sinceAt': next((int(s['at'] * 1000) for s in d['saves'] if s['n'] == since), 0) if since else 0, 'refill': filled_now(item, d) if fresh_ else None, 'fair': any(r['to'] and prior(d, r) != r['from'] for r in d['reports']), 'made': d['on'] and not front(item), 'appid': d['appid'], 'found': bool(d['watch']), 'where': [savekit.label(Path(w['folder']) / (w['name'] or '*' + w['ext'])) for w in d['watch']] if here else [], 'maybe': [{'n': n, 'label': x['label'], 'what': x['what']} for n, x in enumerate(_maybe.get(item) or [])] if here else [],
            'saves': len(d['saves']), 'last': {'name': last['name'], 'ago': max(0, round(time.time() - last['at'])), 'new': fresh_, 'n': event_start(d, last['n']), 'at': int(last['at'] * 1000), 'calm': event_end(d, last['n']) in (d.get('calm') or []), 'again': any(r.get('auto') and r['to'] and event_end(d, r['to']) == event_end(d, last['n']) for r in d['reports']), 'same': sum(s['name'] == last['name'] for s in d['saves']) > 1, 'say': any(r['kind'] == 'start' and r['to'] and event_end(d, r['to']) < event_end(d, last['n']) for r in d['reports']) or not any(r['kind'] == 'start' for r in d['reports']) and len(d['saves']) > 1, 'level': (opened(item, last) or {}).get('level', '')} if last else None, 'waiting': waiting, 'since': d['since'],
            'light': t['light'], 'say': t['say'], 'hint': t['hint'], 'rule': {**{k: t['rule'][k] for k in ('field', 'agree', 'of')}, 'done': {'True': 'yes', 'False': 'no'}.get(t['rule']['done'], t['rule']['done'])} if t['rule'] else None, 'levels': [{'level': k, 'names': v[:200]} for k, v in names.items()], 'plain': t['kind'] in play.TREES or t['kind'] in ('names', 'lines'),
            'count': dict(count), 'want': WANT, 'reports': [{'n': r['n'], 'save': r['to'], 'of': next((s['name'] for s in d['saves'] if s['n'] == main_near(item, d, r['to'])), '') if r['to'] else '', 'said': said(r), 'fix': {'kind': r['kind'], 'what': r['what'], 'detail': r.get('detail') or '', 'many': r.get('many', 1)}, 'at': int(r['at'] * 1000), **dict(zip(('lines', 'tone'), lines_of(r, got, why, t['rule'], kinds))), **dict(zip(('worth', 'why'), worth(r, got, why, t['rule'], base, d, kinds, t['fills'], t['backs']))), 'with': max(0, shared[r['to']] - 1) if r['to'] else 0, 'off': off(r, got, d, t, item), 'covers': bool(r.get('span')), 'saved': next((int(s['at'] * 1000) for s in d['saves'] if s['n'] == r['to']), 0) if r['to'] else 0} for r, got, why in reversed(t['rows'])][:60], 'ready': any(r['to'] for r in d['reports']) or bool(t['names'])}


# ---------------------------------------------------------------- the pack

def to_token(item):
    """The save and everything that was reported, the way Make a guide wants them."""
    d = need(item); t = think(item, d)
    if not d['saves']: raise ValueError('There’s no save yet. Save in the game first.')
    paths = []
    for w in d['watch']:
        now = files_of(w)
        if now: paths.append((next(iter(now)), w))
    if not paths: raise ValueError('The saves aren’t there any more. Save in the game again.')
    main = main_of(item, d); order = {id(w): n for n, w in enumerate(d['watch'])}; paths.sort(key=lambda x: order[id(x[1])] != main); paths = paths[:savekit.MOST_FILES]
    ws = {order[id(w)]: n for n, (_, w) in enumerate(paths)}
    token = savekit.take([p for p, _ in paths], d['title'], str(right_program(d['title'], d['appid'], d.get('program'))) if d.get('program') else None); p = savekit.get(token); p['builder'] = item
    for f, (_, w) in zip(p['files'], paths):
        if not w['name'] and not f['known']: f['known'] = {'every': '*' + w['ext'], 'label': 'your saves', 'tell': tell(d, t)}
        elif not f['known']: f['known'] = {'label': 'your save', 'tell': tell(d, t)}
        if f['kind'] in play.TREES: f['send'] = False
    known = lambda key: bool(t['rule'] and t['rule']['field']) and key.endswith(', ' + json.dumps(t['rule']['field'], ensure_ascii=False) + ']')
    base = min((w[1] for x, _, w in t['rows'] if x['kind'] == 'nothing' and isinstance(w, tuple) and w[1] >= 0), default=0); groups = {}
    for row in t['rows']:
        if row[0]['to'] is not None and row[0]['kind'] != 'start': groups.setdefault((row[0]['from'], row[0]['to']), []).append(row)
    for all_ in groups.values():
        r, got, why = all_[0]
        a_, b_ = (next((s for s in d['saves'] if s['n'] == n), None) for n in (r['from'], r['to'])); a, b = (opened(item, s) if s else None for s in (a_, b_)); found = {}
        if a and b and why not in ('level', 'other'):
            for w, x, y in [(ws.get(b_['w'], 0), a, b)] if a_['w'] != b_['w'] else [(ws.get(w, 0), opened(item, x), opened(item, y)) for w, x, y in others(item, d, r)]:
                diff = savekit.differs(x['f'], y['f'], True) if x and y else None
                if diff and (len(diff) <= 400 or x['kind'] in play.TREES): found.update({(w, k): v for k, v in diff.items()})
        if all(x['kind'] == 'nothing' for x, _, _ in all_): p['noise'] |= {k for k in found if not known(k[1])}
        if t['rule'] and len(found) > 40: found = {k: v for k, v in found.items() if k[1].endswith(json.dumps(t['rule']['field'], ensure_ascii=False) + ']')} or found
        p['lessons'].append({'what': ' and '.join(said(x) for x, _, _ in all_) + (' (all of it before this one save, so what changed belongs to them together)' if len(all_) > 1 else '') + (' (a lot happened at once here, so go by the other reports first)' if worth(r, got, why, t['rule'], base, d)[0] == 'poor' and why not in ('level', 'other') and (got or isinstance(why, tuple)) else '') + {'level': ' (another level was loaded, so the saves were not compared)', 'other': ' (the game wrote another file, so the saves were not compared)'}.get(why, ''), 'found': found})
    if t['kind'] == 'bytes' and t['light'] != 'red':  # no names: the AI gets the saves around each report
        extra, room = {}, 9 << 20
        for r, _, _ in [x for x in t['rows'] if x[0]['to']][-24:]:
            for word, n in (('before', r['from']), ('after', r['to'])):
                s = next((s for s in d['saves'] if s['n'] == n), None); raw = copy_of(item, s['sha']) if s else None
                if raw and len(raw) <= room: extra[f'Report {r["n"]:02} {word} - {re.sub(r"[^A-Za-z0-9 ]", "", said(r))[:40].strip()}{Path(s["name"]).suffix}'] = raw; room -= len(raw)
        p['extra'] = extra
    if t['kind'] != 'bytes' and d.get('send', True): p['samples'] = samples(item, d, t)
    with LOCK: d = need(item); d['packed'] = time.time(); store(item, d)
    return token


def samples(item, d, t):
    """{name: {'raw', 'level', 'done', 'not'}}: a few of the saves themselves, so the AI can try its map on them. Of each level the one that got furthest, and the one where it began."""
    seen = {}; rule = t['rule']
    for s in d['saves']:
        o = opened(item, s)
        if o and not o['locked']: seen.setdefault(o['level'], []).append((s, [str(at[0]) if len(at) < 3 else ' '.join(map(str, at[:-1])) for at, v in o['flat'].items() if rule and shape(at) == rule['form'] and str(v) == rule['done']], [str(at[0]) if len(at) < 3 else ' '.join(map(str, at[:-1])) for at, v in o['flat'].items() if rule and shape(at) == rule['form'] and small(v) and str(v) != rule['done']]))
    chosen = []
    for level, rows in list(seen.items())[-10:]: chosen.append(max(rows, key=lambda x: (len(x[1]), x[0]['n'])))
    if seen:
        start = min(next(iter(seen.values())), key=lambda x: (len(x[1]), x[0]['n']))
        if start not in chosen: chosen.insert(0, start)
    main = main_of(item, d); have = {s['n'] for s, _, _ in chosen}   # what else is written along with it, at the start and now
    for w in range(len(d['watch'])):
        mine = [s for s in d['saves'] if s['w'] == w]
        if w != main and mine and not (opened(item, mine[-1]) or {}).get('level'):
            for s in dict.fromkeys(x['n'] for x in (mine[0], mine[-1])):
                if s not in have and len(chosen) < 14: chosen.append((next(x for x in mine if x['n'] == s), [], []))
    out, room = {}, 9 << 20
    for s, done, no in chosen:
        raw = copy_of(item, s['sha']); level = (opened(item, s) or {}).get('level', '')
        if raw is None or len(raw) > room: continue
        room -= len(raw); out[f'Save {len(out) + 1} - ' + (f'{level} - ' if level else '') + re.sub(r'[^\w.\- ()]', '_', s['name'])[-60:] + '.bin'] = {'raw': raw, 'level': level, 'done': done, 'not': no}
    return out


def tell(d, t):
    out = ['I played with my dashboard listening, saved after each thing I did, and said what it was. What changed is under “What I did, and what changed”.' + ' One save can hold several things I did. A number after × says how many of it, so look for as many things that changed, or a number that went up by that much. What comes after the colon is which one, in my own words.']
    if t['rule']:
        r = t['rule']; done_ = int(play.number(r['done']) or 0); field = json.dumps(r['field'], ensure_ascii=False); few = 'time' if r['agree'] == 1 else 'times'
        out.append((f'**It found out what done looks like.** In every entry that has {field}, the value {done_} means done: {r["agree"]} of the {r["of"]} saves in which I had just finished something agree, and it never went back. ' if r['field'] else f'**It found out what done looks like.** Names written like `{r["form"][0]}` become {done_} when they are done: {r["agree"]} {few} out of {r["of"]}. ') + f'So use `{{"done": {{"at": [], "values": [{done_}, {done_}]}}}}` in `read`, and items such as `["done", {json.dumps(next((x["at"] for x in t["names"]), ["NAME", r["field"]]), ensure_ascii=False)}]`. The rule holds for the same kind of name in levels I haven’t reached: you may map those when a source you can name says what they are called. Say in your final message which ones my saves proved and which come from a source.')
        by = {}
        for x in t['names']: by.setdefault(x['level'] or 'all levels', []).append(f'{x["name"]} {"(done)" if x["done"] else "(not yet)"}')
        out.append('Every one seen so far, in all my saves together. The list further on is only the newest save, and a save only has the level it was made in. ' + ' '.join(f'**{k}:** {", ".join(v[:150])}.' for k, v in by.items()))
        out.append('These are short codes, not titles. Look up what each objective really is, in a walkthrough or the game’s own text, and use that. Don’t show the codes in the tracker.')
    elif t['light'] == 'red': out.append('The file itself is scrambled by the game, so don’t try to read it. Only the names of the files, and that a new one appeared, can tell anything.')
    if len(t['levels']) > 0:
        out.append(f'**Which level a save is from** stands at the start of the file, before the packed part, in plain text: {", ".join("`" + x + "`" for x in t["levels"])} so far. To use it, add a second entry to `sources` for the same `file` with `"all": true`, without `unpack`, and with `"format": "lines"`. A save in a later level means the ones before it are finished, so give the item all later level names: `["line", ["{t["levels"][-1]}", "…"]]`. Look up the level names of the rest, in order. **The last objective of a level may never show as done**, because the level ends before I can save again. So for the last one of each level, add its ID to this source as well, with the later level names.')
    kept = [(v, k) for k, v in t['kinds'].items() if v['v'] == 'yes' and v['keys']]
    if kept:
        words = {'up': 'goes up', 'down': 'goes down', 'on': 'becomes true', 'off': 'becomes false', 'new': 'appears', 'gone': 'disappears', 'set': 'changes'}; label = lambda key: ' › '.join(str(x) for x in key if x not in ('#', '*')) or str(key[-1])
        who = {slot(r['kind'], r['what']): sort_of(r) for r in d['reports']}
        out.append('**What seems to go with what**, from comparing those saves. Check it against the changes themselves: ' + '; '.join(f'{who.get(k, k)}: ' + ', '.join(dict.fromkeys(f'`{label(key)}` {words[how]}' for key, how in v['keys'][:4])) for v, k in kept[:20]) + '.')
    if any(how in ('off', 'down') for v, _ in kept for _, how in v['keys']): out.append('Something that becomes false or goes to 0 when it’s done is read with `"values": [0, 0]`. A name that isn’t in the save yet doesn’t count as done.')
    if (more := stat_tell(t['item'], d)): out.append(more)
    own = counts(0, d, t['rows'])
    if own: out.append('These moved while I played, so the save keeps track of them: ' + ', '.join(f'`{x}`' for x in own if '`' not in x) + '. The full list of names in the save has the rest, also what I haven’t done yet. Use those too when the name is clear.')
    names = list(dict.fromkeys(s['name'] for s in d['saves']))[-12:]; out.append('Files it wrote, in order: ' + ', '.join(f'`{x}`' for x in names if '`' not in x) + '. I may have chosen some of these names myself, so don’t go by them unless they clearly come from the game.')
    return '\n\n'.join(out)


# ---------------------------------------------------------------- always there

def watch():
    n = 0
    while True:
        n += 1; time.sleep(.4 if QUICK else 1.5)
        for item in items():
            try:
                if not on(item): continue
                if GAME(item) is None: forget(item); continue
                if n % (3 if QUICK else 8) == 0: seek(item)
                look(item)
            except Exception as error: print('Guide builder mode:', type(error).__name__, str(error)[:120])
