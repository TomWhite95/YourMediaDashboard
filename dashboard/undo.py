"""Taking back what a save ticked, for any guide.

A guide keeps its progress as text of its own making, and only the guide knows what it means. So what is noted is the difference
the save made to it: this was added here, that was changed there. Taking it back undoes exactly that, and leaves everything
else, such as what was ticked by hand since.
"""
import json, os, re, threading, time

FOLDER = None  # set by core.py: data/play-undo
LOCK = threading.RLock()
MOST, GONE = 60, '\0gone'


def file(item): return FOLDER / f'{int(item)}.json'


def load(item, title):
    try: d = json.loads(file(item).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError, AttributeError): return []
    return d['batches'] if isinstance(d, dict) and d.get('title') == title and isinstance(d.get('batches'), list) else []


def store(item, title, batches):
    if not batches: file(item).unlink(missing_ok=True); return
    FOLDER.mkdir(parents=True, exist_ok=True); part = file(item).with_suffix('.part'); part.write_text(json.dumps({'title': title, 'batches': batches[-MOST:]}, ensure_ascii=False), encoding='utf-8'); os.replace(part, file(item))


def name_of(x):
    """What tells one thing in a list from another."""
    if isinstance(x, (str, int, float, bool)) or x is None: return json.dumps(x)
    if isinstance(x, dict) and isinstance(x.get('id'), (str, int)): return 'id:' + str(x['id'])
    return 'all:' + json.dumps(x, sort_keys=True)


def differ(a, b, path=()):
    """[[where, what it was, what it became]] between two things from JSON."""
    if type(a) is type(b) and a == b: return []
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in dict.fromkeys([*a, *b]) for x in ([[[*path, k], GONE, b[k]]] if k not in a else [[[*path, k], a[k], GONE]] if k not in b else differ(a[k], b[k], (*path, k)))]
    if isinstance(a, list) and isinstance(b, list):
        was, now = {name_of(x): x for x in a}, {name_of(x): x for x in b}
        if len(was) == len(a) and len(now) == len(b):
            return [[[*path, ['+', k]], GONE, x] for k, x in now.items() if k not in was] + [[[*path, ['+', k]], x, GONE] for k, x in was.items() if k not in now] + [x for k in now if k in was and k.startswith('id:') for x in differ(was[k], now[k], (*path, ['+', k]))]
    return [[list(path), a, b]]


def parse(text):
    try: return json.loads(text)
    except (ValueError, TypeError): return text


def note(item, title, before, after, names):
    """Remember what one reading of the save did. before and after: {key: text} of the guide's own progress."""
    changes = []
    for key in dict.fromkeys([*before, *after]):
        a, b = before.get(key), after.get(key)
        if a == b: continue
        if a is None and isinstance(parse(b), dict): changes += [[key, *one, 'json'] for one in differ({}, parse(b))]
        elif a is None or b is None: changes.append([key, [], GONE if a is None else a, GONE if b is None else b, 'text'])
        else:
            x, y = parse(a), parse(b); plain = isinstance(x, str) or isinstance(y, str)
            changes += [[key, [], a, b, 'text']] if plain else [[key, *one, 'json'] for one in differ(x, y)]
    if not changes: return
    known = set(names); ticked = []
    for _, path, old, new, _ in changes:
        if new == GONE: continue
        for x in [*path, new]:
            x = x[1] if isinstance(x, list) and len(x) == 2 and x[0] == '+' else x
            x = x[3:] if isinstance(x, str) and x.startswith('id:') else parse(x) if isinstance(x, str) and x.startswith('"') else x
            if isinstance(x, str) and x in known and x not in ticked: ticked.append(x)
            if isinstance(x, dict) and len(x) < 5000: ticked += [k for k in x if k in known and k not in ticked]
    if not ticked: return  # only the time it was read
    with LOCK: store(item, title, [*load(item, title), {'at': int(time.time() * 1000), 'ids': ticked[:3000], 'changes': changes}])


def put_back(root, path, old, new):
    """Undo one change, when what is there is still what the save made of it."""
    if not path: return old if root == new else root
    at = root
    for step in path[:-1]:
        if isinstance(step, list): at = next((x for x in at if name_of(x) == step[1]), None) if isinstance(at, list) else None
        else: at = at.get(step) if isinstance(at, dict) else None
        if at is None: return root
    last = path[-1]
    if isinstance(last, list):
        if not isinstance(at, list): return root
        spot = next((i for i, x in enumerate(at) if name_of(x) == last[1]), None)
        if old == GONE and spot is not None: del at[spot]
        elif new == GONE and spot is None: at.append(old)
    elif isinstance(at, dict):
        now = at.get(last, GONE)
        if type(now) is type(new) and now == new or isinstance(now, dict) and isinstance(new, dict) and old == GONE and set(now) == set(new):
            if old == GONE: at.pop(last, None)
            else: at[last] = old
    return root


def take_back(item, title, storage, last=False):
    """(the guide's progress without what the save did, how many things)"""
    with LOCK:
        batches = load(item, title)
        if not batches: raise ValueError('There is nothing to undo.')
        some = batches[-1:] if last else batches; out = dict(storage)
        for batch in reversed(some):
            for key, path, old, new, how in reversed(batch['changes']):
                if how == 'text':
                    if out.get(key, GONE) == new: out.pop(key, None) if old == GONE else out.__setitem__(key, old)
                    continue
                if key not in out: continue
                now = parse(out[key])
                if isinstance(now, str): continue
                out[key] = json.dumps(put_back(now, path, old, new), ensure_ascii=False, separators=(',', ':'))
        store(item, title, [] if not last else batches[:-1]); return out, len({i for b in some for i in b['ids']})


def recent(item, title, names, leave=(), most=60):
    """What ticked itself, the last one first: [{id, name, at}]."""
    out = {}
    for b in reversed(load(item, title)):
        for i in reversed(b['ids']):
            if i not in out and i not in leave: out[i] = {'id': i, 'name': names.get(i) or '', 'at': b['at']}
    return list(out.values())[:most]


def without(now, path, new, i):
    """One thing out of what the save added at a place. (what's there now, what of the change is left, whether it was in it)"""
    mine = lambda x: isinstance(x, list) and len(x) == 2 and x[0] == '+' and x[1] in ('id:' + i, json.dumps(i))
    if any(x == i or mine(x) for x in path): return put_back(now, path, GONE, new), None, True
    at = now
    for step in path:
        at = next((x for x in at if name_of(x) == step[1]), None) if isinstance(step, list) and isinstance(at, list) else at.get(step) if isinstance(at, dict) and not isinstance(step, list) else None
    if isinstance(new, dict) and i in new:
        if isinstance(at, dict): at.pop(i, None)
        return now, {k: v for k, v in new.items() if k != i}, True
    if isinstance(new, list) and any(name_of(x) in ('id:' + i, json.dumps(i)) for x in new):
        if isinstance(at, list): at[:] = [x for x in at if name_of(x) not in ('id:' + i, json.dumps(i))]
        return now, [x for x in new if name_of(x) not in ('id:' + i, json.dumps(i))], True
    if isinstance(new, dict):  # the save's first tick can make several lists in one go
        found = False
        for k, v in list(new.items()):
            now, rest, here = without(now, (*path, k), v, i)
            if here: new = {**new, k: rest}; found = True
        return now, new, found
    return now, new, False


def untick(item, title, storage, i):
    """(the guide's progress without one thing the save ticked, whether it was found)"""
    with LOCK:
        batches = load(item, title); out = dict(storage); found = False
        for b in batches:
            if i not in b['ids']: continue
            keep = []
            for key, path, old, new, how in b['changes']:
                now = parse(out[key]) if how != 'text' and key in out else None
                if new == GONE or now is None or isinstance(now, str): keep.append([key, path, old, new, how]); continue
                if old != GONE and any(x == i or isinstance(x, list) and x[1:] in (['id:' + i], [json.dumps(i)]) for x in path): out[key] = json.dumps(put_back(now, path, old, new), ensure_ascii=False, separators=(',', ':')); found = True; continue
                now, rest, here = without(now, path, new, i)
                if not here: keep.append([key, path, old, new, how]); continue
                found = True; out[key] = json.dumps(now, ensure_ascii=False, separators=(',', ':'))
                if rest is not None: keep.append([key, path, old, rest, how])
            b['changes'] = keep; b['ids'] = [x for x in b['ids'] if x != i]
        store(item, title, [b for b in batches if b['ids']]); return out, found


def told(item, title, names):
    """What the page shows: the last time, and everything together."""
    batches = load(item, title)
    if not batches: return None
    say = lambda ids: [names.get(i) or i for i in ids]
    every = list(dict.fromkeys(i for b in batches for i in b['ids']))
    return {'all': len(every), 'since': batches[0]['at'], 'times': len(batches), 'last': {'at': batches[-1]['at'], 'count': len(batches[-1]['ids']), 'names': say(batches[-1]['ids'])[:6]}}
