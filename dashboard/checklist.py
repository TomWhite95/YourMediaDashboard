"""The catalogue as a checklist: what's done in the game that's being played now, what the newest save points at, and things somebody adds.

Ticking something here is a report like any other: it goes with the save that has just happened. What was done before the guide builder
listened is kept apart, because it says nothing about that save. A new game starts the checklist again, and nothing that was learnt is lost.
"""
import re, time

import catalogue as C, lineup, playsync as play
import builder as B

PLAIN = {C.token(w) for w in ('num', 'number', 'count', 'counter', 'counts', 'total', 'has', 'have', 'state', 'level', 'lvl', 'stat', 'stats', 'flag', 'flags', 'value', 'current', 'player', 'game', 'save', 'item', 'items', 'amount', 'done', 'complete', 'completed', 'finished', 'all', 'data', 'info')}
_hints = {}


# ---------------------------------------------------------------- which game this is

def older(r): return bool(r.get('older'))
def anew(r): return B.again_said(r) and not older(r)


def run_of(d):
    """The game that's being played now: {'n': the save it begins with, 'how': 'new' | 'on' | '', 'at'}. Without a word about it, that's everything since listening began."""
    own = d.get('run') if isinstance(d.get('run'), dict) else None; last = max((r for r in d['reports'] if r['to'] and anew(r)), key=lambda r: r['to'], default=None)
    if last and (not own or last['to'] > own['n']): return {'n': last['to'], 'how': 'new', 'at': next((s['at'] for s in d['saves'] if s['n'] == last['to']), last['at'])}
    return own or {'n': 0, 'how': '', 'at': d['since']}


def told_run(d):
    run = run_of(d); waits = bool(d['saves']) and run['how'] == 'new' and run['n'] > d['saves'][-1]['n']; ask = next((r for r in reversed(d['reports']) if r.get('auto') and not r.get('answered') and r['to'] and r['to'] >= run['n']), None)
    return {'how': run['how'], 'at': int(run['at'] * 1000), 'setup': bool(d.get('setup')), 'waits': waits, 'ask': bool(ask), 'jump': (ask or {}).get('jump', 0)}


def begin(item, how):
    """New game, or carrying on. Somebody can say so at any time."""
    with B.LOCK:
        d = B.need(item); real = [r for r in d['reports'] if r['kind'] != 'start' and r['to']]; last = B.event_start(d, d['saves'][-1]['n']) if d['saves'] else 0
        if how == 'on': d['run'] = {**run_of(d), 'how': 'on'}; d['setup'] = True
        else:
            fresh = bool(last) and not any(r['to'] and B.event_end(d, r['to']) == B.event_end(d, last) for r in d['reports'])
            old = bool(d['saves']) and not real and len(d['saves']) == 1 and d['saves'][0]['at'] < d['since'] - 600   # that one is from before, so the new game's first save is still to come
            n = d['saves'][-1]['n'] + 1 if old else 0 if not real else last if fresh else (d['saves'][-1]['n'] + 1 if d['saves'] else 0)
            d['run'] = {'n': n, 'how': 'new', 'at': time.time()}; d.pop('setup', None); d.pop('before', None)
            if n and n == last: mark(d, n, answered=True)
        for r in d['reports']:
            if r.get('auto'): r['answered'] = True
        B.store(item, d)
    B.WAKE()


def mark(d, n, answered=False, old=False, jump=0):
    """The save a new game begins with. It can't be compared with the one before it, so nothing is asked about it."""
    d['reports'].append({'n': max((x['n'] for x in d['reports'] + (d.get('bin') or [])), default=0) + 1, 'at': time.time(), 'kind': 'other', 'what': 'Loaded another save' if jump else 'Loaded an older save' if old else 'Started a new game', **({'older': True} if old else {}), **({'jump': jump} if jump else {}), 'detail': '', 'many': 1, 'auto': True, **({'answered': True} if answered else {}), 'from': max((s['n'] for s in d['saves'] if s['n'] < n), default=None), 'to': n, 'after': n})


def begins_here(d):
    """Somebody said that they started again, and this is the first save since."""
    run = d.get('run') or {}
    if run.get('how') != 'new' or not run.get('n') or not d['saves']: return False
    here = B.event_start(d, d['saves'][-1]['n']); return here >= run['n'] and not any(s['n'] >= run['n'] and s['n'] < here for s in d['saves']) and not any(r['to'] and B.event_end(d, r['to']) == B.event_end(d, here) for r in d['reports'])


def went_back(item, d):
    """Something that was proven to be done isn't any more in the newest save, so an older one was loaded."""
    import matching
    c = C.load(item)
    if not c or len(d['saves']) < 3: return False
    n = d['saves'][-1]['n']; end = B.event_end(d, n)
    if any(r['to'] and B.event_end(d, r['to']) == end for r in d['reports']): return False
    w = matching.work(item, {**d, 'saves': [s for s in d['saves'] if s['n'] <= n and B.event_end(d, s['n']) != end]}); r = {'n': 0, 'kind': 'other', 'what': '', 'to': n, 'from': d['saves'][0]['n']}; got, _ = B.compare(item, d, {**r, 'from': B.prior(d, r)}); got = got or {}
    return any((p['v'] == 'proven' or p.get('why') == 'seen') and isinstance(p.get('at'), tuple) and p['at'] in got and not p['row'].get('off') and str(got[p['at']][0]) == str(p['row']['value']) and matching.was_off(got[p['at']][1]) for i, p in w['facts'].items() if i in c['facts'])


def jumped(item, d):
    """How many things in the list the newest save says were done at once, when that's more than anybody does between two saves: another slot, most likely."""
    import matching
    c = C.load(item)
    if not c or len(d['saves']) < 4: return 0
    n = d['saves'][-1]['n']; end = B.event_end(d, n)
    if any(r['to'] and B.event_end(d, r['to']) == end for r in d['reports']): return 0
    w = matching.work(item, {**d, 'saves': [s for s in d['saves'] if B.event_end(d, s['n']) != end]}); r = {'n': 0, 'kind': 'other', 'what': '', 'to': n, 'from': d['saves'][0]['n']}; got, _ = B.compare(item, d, {**r, 'from': B.prior(d, r)}); got = got or {}
    many = sum(isinstance(p.get('at'), tuple) and p['at'] in got and str(got[p['at']][1]) == str(p['row']['value']) and matching.was_off(got[p['at']][0]) for i, p in w['facts'].items() if i in c['facts'] and not p['row'].get('off')); return many if many >= 5 else 0


def same_game(item, d):
    """Whether the first save after somebody said "New game" simply goes on from the one before: then that was the new game already."""
    r = {'n': 0, 'kind': 'other', 'what': '', 'to': d['saves'][-1]['n'], 'from': d['saves'][0]['n']}; got, _ = B.compare(item, d, {**r, 'from': B.prior(d, r)})
    return bool(got) and not any(play.number(a) is not None and (play.number(z) or 0) < play.number(a) for a, z in got.values())


def answer(item, what):
    """After a save went back: was that a new game, or an older save?"""
    with B.LOCK:
        d = B.need(item); r = next((r for r in reversed(d['reports']) if r.get('auto') and not r.get('answered') and r['to']), None)
        if not r: return
        r['answered'] = True
        if r.get('jump') and what != 'older': d['reports'] = [x for x in d['reports'] if x is not r]   # it was all done after all, so the question comes back
        elif what == 'older': r.update(older=True, what=r['what'] if r.get('jump') else 'Loaded an older save')
        else: r.pop('older', None); r['what'] = 'Started a new game'; d.pop('before', None); d.pop('setup', None)
        B.store(item, d)
    B.WAKE()


# ---------------------------------------------------------------- done before listening

def before_of(d): x = d.get('before'); return set(x['ids']) if isinstance(x, dict) and x.get('run') == run_of(d)['n'] else set()


def before(item, ids, on):
    c = C.load(item) or {'facts': {}}; ids = [i for i in ids if isinstance(i, str) and i in c['facts'] and c['facts'][i]['kind'] != 'number'] if isinstance(ids, list) else []
    with B.LOCK: d = B.need(item); have = before_of(d); have = have | set(ids) if on else have - set(ids); d['before'] = {'run': run_of(d)['n'], 'ids': sorted(have)}; B.store(item, d)


def ready(item): B.change(item, setup=False)


# ---------------------------------------------------------------- what's done

def on_now(w, i):
    """Whether the save itself says so: True, False, or None when that isn't known."""
    import matching
    p = w['facts'].get(i); return None if not p or 'at' not in p else matching.is_done(w, i)


def count_now(w, i):
    """What the save says a counter is at, once that has been proven."""
    q = w['counts'].get(i); flat = w.get('flat') or {}
    if not q or q['v'] != 'proven': return None
    if 'parts' in q:
        row = q['row']
        if q['parts'] and isinstance(q['parts'][0], tuple): return sum(str(flat.get(at)) == str(row['value']) for at in q['parts'])
        z = w['bytes'][0]; return sum(z[at // 8] >> at % 8 & 1 if row['sort'] == 'bit' else z[at] == row['value'] for at in q['parts'])
    n = play.number(flat.get(q['at'])) if 'at' in q else None; return int(n) if n is not None and 0 <= n < 10 ** 9 else None


def progress(item, d, c, w):
    """{ID: {'n': how often it was said, 'r': the newest report about it, 'b': done before, 's': the save says it's done, 'now': what the counter is at}} for the game that's being played now."""
    run = run_of(d); out = {}; back = max((r['to'] for r in d['reports'] if older(r) and r['to'] and r['to'] >= run['n']), default=0)
    for r in d['reports']:
        if not r['to'] or r['to'] < run['n'] or r['kind'] in ('start', 'nothing', 'steam') or B.again_said(r): continue
        for i in {C.of_report(c, r)} - {None}:
            one = out.setdefault(i, {'n': 0, 'to': 0}); one['n'] += r.get('many', 1)
            if r['to'] >= one['to']: one.update(r=r['n'], to=r['to'])
    for i in before_of(d): out.setdefault(i, {'n': 0, 'to': 0})['b'] = True
    for i, f in c['facts'].items():
        if f['kind'] == 'number':
            if (n := count_now(w, i)) is not None: out.setdefault(i, {'n': 0, 'to': 0})['now'] = n
        elif w['facts'].get(i, {}).get('v') == 'proven' and on_now(w, i): out.setdefault(i, {'n': 0, 'to': 0})['s'] = True
    if back:   # an older save was loaded: what it hasn't got isn't done any more
        for i in [i for i, x in out.items() if c['facts'][i]['kind'] != 'number' and x['to'] < back and not x.get('b') and i in w['facts'] and on_now(w, i) is False]: del out[i]
    return {i: {k: v for k, v in x.items() if k != 'to'} for i, x in out.items()}


# ---------------------------------------------------------------- what the newest save points at

def words_of(at):
    import matching
    return {C.token(b) for y in at if isinstance(y, str) for b in matching.bits_of(y) if len(b) > 2 and not b.isdigit()} - PLAIN


def hints(item, d, c, w, skip=False):
    """[{'id', 'n', 'sure', 'say'}]: things in the list that the newest save seems to say. Only ever a suggestion: somebody has to say yes."""
    key = (item, skip, len(d['saves']), d['saves'][-1]['n'], tuple((r['n'], r['to'], B.said(r)) for r in d['reports']), c['at'], len(c['facts']), str(d.get('run')), str(d.get('before')))
    if _hints.get((item, skip), (None,))[0] == key: return _hints[(item, skip)][1]
    out = (lambda l: {'ask': [x for x in l if not x['sure']][:12], 'self': [x for x in l if x['sure']]})(hints_(item, d, c, w, skip)); _hints[(item, skip)] = (key, out); return out


def hints_(item, d, c, w, skip):
    import matching
    r = {'n': 0, 'to': d['saves'][-1]['n'], 'from': d['saves'][0]['n'], 'kind': 'other', 'what': '', **({'span': B.skipped(d)[0]} if skip else {})}; was_ = B.prior(d, r)
    got, _ = B.compare(item, d, {**r, 'from': was_}); got = got or {}; out = {}; taken = set()
    if got and B.wiped(B.parts(got)): return []
    no = {(i, at) for i, at in c.get('no') or []}
    done = {i for i, x in progress(item, d, c, w).items() if x['n'] or x.get('b')}; num = lambda v: play.number(v) or 0
    up = lambda at: (lambda a, b: b - a if b > a and float(b - a).is_integer() and b - a < 1000 else 0)(num(got[at][0]), num(got[at][1]))
    show = lambda at: f'{B.called(at)}: {B.tidy_number(got[at][0])} → {B.tidy_number(got[at][1])}'
    def put(i, n, sure, say, at_=''):
        if n > 0 and i not in out and (c['facts'][i]['kind'] == 'number' or i not in done or sure): out[i] = {'id': i, 'n': int(n) if c['facts'][i]['kind'] == 'number' else 1, 'sure': sure, 'say': say, 'at': at_}
    old = None
    if 'bytes' in w:   # a save without names: the switches that were matched already
        z, by, _ = w['bytes']; near = max((k for k in by if k <= (was_ or 0)), default=None)
        if near is not None and by[near] is not z: to = lineup.Moves(lineup.line_up(z, by[near])).to; old = (by[near], to)
    def went(at, row):
        if isinstance(at, tuple): return at in got and (matching.was_off(got[at][1]) if row.get('off') else str(got[at][1]) == str(row['value'])) and not (str(got[at][0]) == str(row['value']) and not row.get('off'))
        if not old: return False
        z = w['bytes'][0]; bit = row['sort'] == 'bit'; there = old[1](at // 8 if bit else at)
        if there is None: return False
        return bool(z[at // 8] >> at % 8 & 1 and not old[0][there] >> at % 8 & 1) if bit else z[at] == row['value'] != old[0][there]
    for i, p in w['facts'].items():
        if i in c['facts'] and 'at' in p and p['at'] not in taken:
            if isinstance(p['at'], tuple): taken.add(p['at'])
            if went(p['at'], p['row']): put(i, 1, p['v'] == 'proven', show(p['at']) if isinstance(p['at'], tuple) else 'a switch in the save')
    for i, q in w['counts'].items():
        if i not in c['facts']: continue
        if 'parts' in q:
            n = sum(went(at, q['row']) for at in q['parts']); taken |= {at for at in q['parts'] if isinstance(at, tuple)}; put(i, n, q['v'] == 'proven', f'{n} went on')
        elif 'at' in q:
            taken.add(q['at'])
            if q['at'] in got: put(i, up(q['at']), q['v'] == 'proven', show(q['at']))
    named = {i: C.words(f['name']) for i, f in c['facts'].items()}
    for at in got:   # called something like it: holeRats, and rats thrown into the graveyard holes
        its = words_of(at)
        if at in taken or not its or not any(len(x) > 2 for x in its) or not up(at) and not (matching.was_off(got[at][0]) and not matching.was_off(got[at][1])): continue
        fit = sorted((len(ws ^ its), i) for i, ws in named.items() if its <= ws and (len(its) > 1 or len(ws) == 1 or len(next(iter(its))) > 4) and (up(at) if c['facts'][i]['kind'] == 'number' else matching.was_off(got[at][0])))
        fit = [x for x in fit if (x[1], '/'.join(map(str, at))) not in no]
        if fit and (len(fit) == 1 or fit[0][0] < fit[1][0]): put(fit[0][1], up(at) if c['facts'][fit[0][1]]['kind'] == 'number' else 1, False, show(at), '/'.join(map(str, at)))
    return sorted(out.values(), key=lambda x: not x['sure'])


# ---------------------------------------------------------------- the list itself

def calm(item, d):
    """Whether the newest save has nothing in it to ask about: all that moved is known already, or never meant anything. Only for a save with names."""
    import matching
    c = C.load(item)
    if not c or len(d['saves']) < 2: return False
    n = d['saves'][-1]['n']; end = B.event_end(d, n)
    if any(r['to'] and B.event_end(d, r['to']) == end for r in d['reports']): return False
    w = matching.work(item, d)
    if 'bytes' in w or not w.get('flat'): return False
    h = hints(item, d, c, w)
    if h['ask'] or not h['self']: return False
    r = {'n': 0, 'to': n, 'from': d['saves'][0]['n'], 'kind': 'other', 'what': ''}; got, _ = B.compare(item, d, {**r, 'from': B.prior(d, r)}); got = got or {}
    known = {p['at'] for p in w['facts'].values() if p['v'] == 'proven' and isinstance(p.get('at'), tuple)} | {q['at'] for q in w['counts'].values() if q['v'] == 'proven' and 'at' in q} | {at for q in w['counts'].values() if q['v'] == 'proven' for at in q.get('parts', ()) if isinstance(at, tuple)}
    steps = {(x['n'], y) for x in h['self'] for y in C.words(c['facts'][x['id']]['name'])}; shape = lambda at: tuple('*' if isinstance(y, int) else re.sub(r'\d+', '#', str(y)) for y in at)
    often = {}   # what moved before while nothing was ever made of it, such as checkpoints
    for q in d['reports']:
        if q['to'] and q['kind'] != 'start':
            for x in {shape(at) for at in (B.compare(item, d, {**q, 'from': B.prior(d, q)})[0] or {})}: often.setdefault(x, set()).add(q['to'])
    for at, (was, now) in got.items():
        a, z = play.number(was), play.number(now)
        if at in known or z is None or z <= (a or 0) or not float(z).is_integer() or B.noise(at, was, now) or len(often.get(shape(at), ())) >= 2: continue
        if any(z - (a or 0) == n_ and y in {re.sub(r'l$', '', t) for t in words_of(at)} | words_of(at) for n_, y in steps): continue   # the same count once more, for one level
        return False
    return True


def by_itself(item, d):
    """{ID: how many}: what the newest save says of things that are proven. Nobody has to say those."""
    import matching
    c = C.load(item)
    if not c or len(d['saves']) < 2: return {}
    return {x['id']: x['n'] for x in hints(item, d, c, matching.work(item, d), bool(B.skipped(d, item)[1]))['self']}


def no(item, i):
    """What the save points at isn't that. It isn't asked again for the same place."""
    import matching
    c = C.load(item); d = B.need(item)
    if not c or i not in c['facts']: return
    w = matching.work(item, d); p = w['facts'].get(i) or w['counts'].get(i); at = '/'.join(map(str, p['at'])) if p and isinstance(p.get('at'), tuple) else next((x['at'] for skip in (False, True) for x in hints(item, d, c, w, skip)['ask'] if x['id'] == i), '')
    if at: c['no'] = [*(c.get('no') or []), [i, at]][-200:]; c['at'] = time.time(); C.save(item, c)


def own(item, name, kind, total=None):
    """Something somebody adds: ticked once, or counted."""
    c = C.load(item)
    if not c: raise ValueError('Add a catalogue first.')
    name = ' '.join(str(name or '').split())[:120]
    if len(name) < 2: raise ValueError('Give it a name first.')
    if kind not in C.KINDS: raise ValueError('Unknown request')
    if total not in (None, ''):
        if not re.fullmatch(r'\d{1,6}', str(total).strip()): raise ValueError('How many there are has to be a whole number. Leave it empty if there’s no end to it.')
        total = int(total)
    had = set(c['facts'])
    if len(had) >= C.MOST: raise ValueError(f'A list can have up to {C.MOST:,} things in it.')
    if any(C.gamemap.plain(f['name']) == C.gamemap.plain(name) and (f['kind'] == 'number') == (kind == 'number') for f in c['facts'].values()) or not C.add(c['facts'], '', name, '', kind, '', total if kind == 'number' and total else None): raise ValueError('That’s in the list already.')
    i = next(x for x in c['facts'] if x not in had); c['facts'][i]['own'] = True
    probe = C.gamemap.blank('x'); probe['facts'] = {i: {'name': name, 'kind': c['facts'][i]['kind']}}; C.gamemap.check(probe); c['at'] = time.time(); C.save(item, c)


def right(item, i):
    """One that isn't where the others are, and is right all the same."""
    c = C.load(item)
    if c and i in c['facts']: c['right'] = sorted({*(c.get('right') or []), i})[-200:]; c['at'] = time.time(); C.save(item, c)


def swap(item, n, i):
    """It was another one: the report goes to that."""
    c = C.load(item)
    with B.LOCK:
        d = B.need(item); r = next((r for r in d['reports'] if r['n'] == n and r['kind'] not in ('start', 'nothing', 'steam')), None)
        if not c or i not in c['facts'] or not r: raise ValueError('That one isn’t there any more.')
        r['fact'] = i; r['detail'] = c['facts'][i]['name'][:160]; B.store(item, d)
    B.WAKE()


def cut(item, i):
    """Something that isn't in the game after all goes out of the list. It can come back."""
    c = C.load(item)
    if not c or i not in c['facts']: return
    if len(c['facts']) < 2: raise ValueError('That’s the last one. Take the whole catalogue out instead.')
    ids = list(c['facts']); c['cut'] = (c.get('cut') or [])[-19:] + [[i, ids.index(i), c['facts'].pop(i)]]; c['at'] = time.time(); C.save(item, c)


def put_back(item):
    c = C.load(item)
    if not c or not c.get('cut'): return
    i, n, f = c['cut'].pop(); rows = list(c['facts'].items())
    if i not in c['facts']: rows.insert(n, (i, f)); c['facts'] = dict(rows)
    c['at'] = time.time(); C.save(item, c)


def told(item, d, fresh):
    """Everything the page needs for it, or None without a list."""
    import matching
    c = C.load(item)
    if not c or not d['saves']: return {'run': told_run(d), 'done': {}, 'hints': [], 'hintsAll': [], 'self': [], 'cut': ''} if c else None
    w = matching.work(item, d); gone = c.get('cut') or []; one, all_ = hints(item, d, c, w), hints(item, d, c, w, True) if B.skipped(d, item)[1] else None; first = len(d['saves']) < 2 or any(r['kind'] == 'start' and r['to'] and B.event_end(d, r['to']) == B.event_end(d, d['saves'][-1]['n']) for r in d['reports'])
    end = B.event_end(d, d['saves'][-1]['n']); told_ = {C.of_report(c, r) for r in d['reports'] if r['to'] and r['kind'] != 'start' and B.event_end(d, r['to']) == end}
    return {'run': told_run(d), 'done': progress(item, d, c, w), 'hints': one['ask'] if fresh else [], 'hintsAll': all_['ask'] if fresh and all_ else [], 'self': [] if first or told_run(d)['ask'] else [{'name': c['facts'][x['id']]['name'], 'n': x['n'], 'count': c['facts'][x['id']]['kind'] == 'number'} for x in (all_ or one)['self'] if x['id'] not in told_], 'cut': gone[-1][2]['name'] if gone else ''}
