"""Which place in a save stands for which thing in the list, going by what somebody said they did.

A game keeps things of one kind together: a row of switches, one for each mission, or a counter that goes up. Such a row is found when as
many of its switches went on, save after save, as somebody said they did. Then it says something about the rest of the row as well: the
things that aren't done yet. Those are likely, never sure, and don't tick anything until a save proves them.

A wrong answer is worse than none. So a row has to fit every save that says something about it, and it's tried out as well: each save is
left out in turn, worked out from the others, and compared with what was really said. That's the percentage on the page.
"""
import bisect, json, re, time
from collections import Counter

import gamemap, lineup, playsync as play, savekit
import builder as B, catalogue as C, gamestats

GOOD = re.compile(r'done|complet|finish|clear|beat|won|win|collect|found|pick|got|unlock_?ed|achiev|earned|passed|solved|killed|defeat', re.I)
BAD = re.compile(r'avail|visible|activ|current|start|seen|shown|new|hint|tutorial|intro|enter|visit|open|spawn|loaded|cutscene|notif|selected|playing', re.I)
TOGETHER = (('story', 'side'), ('story', 'side', 'challenge'), ('story', 'challenge'), ('side', 'challenge'), ('objective', 'story'))
MOST_PARTS = 1000     # how many of one kind a guide can count
_kept, _runs = {}, {}


# ---------------------------------------------------------------- what was said, and what changed

def group_of(c, r):
    """(which kind of thing a report is about, the thing itself if that's known)."""
    i = C.of_report(c, r) if c else None
    if i: k = c['facts'][i]['kind']; return ('n', i) if k == 'number' else k, i
    if r['kind'] == 'mission': return 'story', None
    if r['kind'] == 'objective': return 'objective', None
    if r['kind'] == 'found':
        counted = [i for i, f in c['facts'].items() if f['kind'] == 'number' and i.startswith('number/collect/')] if c else []
        return (('n', counted[0]), counted[0]) if len(counted) == 1 and not any(f['kind'] == 'collect' for f in c['facts'].values()) else ('collect', None)
    if r['kind'] == 'kill': return ('own', 'Enemies beaten'), None
    return ('own', ' '.join(r['what'].split())), None


def said_so_far(item, d, c):
    """[{'to', 'got', 'why', 'things': [(kind of thing, which, how many)]}]: one for each save somebody said something about and that can be compared with the one before."""
    t = B.think(item, d); out = {}
    for r, got, why in t['rows']:
        if r['to'] is None or r['kind'] in ('start', 'steam') or why in ('gone', 'first', 'other', 'level', 'crowd', 'waiting'): continue
        one = out.setdefault(r['to'], {'to': r['to'], 'from': r['from'], 'got': got or {}, 'why': why, 'things': [], 'skip': set(), 'agreed': set()})
        for i in r.get('known') or {}:
            if c and i in c['facts']: one['skip'].add(('n', i) if c['facts'][i]['kind'] == 'number' else c['facts'][i]['kind'])
        if r['kind'] != 'nothing':
            g, i = group_of(c, r); one['things'].append((g, i, r.get('many', 1)))
            if r.get('agreed') and i: one['agreed'].add(i)
            if c and (n := C.also_counts(c, r, i)): one['things'].append((('n', n), n, r.get('many', 1)))
    return [s for s in out.values() if not B.wiped(B.parts(s['got'])) and s['to'] not in t['backs']], t


def apart(spans, g): return [s for s in spans if g not in s.get('skip', ())]   # not the saves in which it filled that in by itself


def said(s, groups): return sum(n for g, _, n in s['things'] if g in groups)


# ---------------------------------------------------------------- rows of switches in a save with names

def bits_of(name): return re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+', str(name))


def rows_in(places):
    """{place: the row it's in}. places: every place there is, in the order of the file. A row is what stays the same when one part of the place differs."""
    many, ways = Counter(), {}
    for at in places:
        mine = []
        if len(at) > 1:
            for i in range(len(at)): mine.append((*at[:i], ..., *at[i + 1:]))
        else:
            words = bits_of(at[0]); flat = re.sub(r'\d+', '#', str(at[0]))
            if flat != at[0]: mine.append(('=', flat))
            if len(words) > 1: mine += [('>', words[0], words[-1] if len(words) > 2 else ''), ('>', '', words[-1])] + ([('>', words[0], '')] if len(words) > 2 else [])
        ways[at] = mine; many.update(mine)
    return {at: max(mine, key=lambda k: (many[k] > 2, many[k] if len(at) > 1 or k[0] == '=' else 0, k[0] == '=', many[k])) if mine else (at,) for at, mine in ways.items()}


def was_off(v): return v is None or v is False or v == '' or play.number(v) == 0
def plain_value(v): return v is not None and (isinstance(v, bool) or play.number(v) is not None and float(play.number(v)).is_integer() and 0 <= play.number(v) < 1000 or isinstance(v, str) and 0 < len(v) < 24)


def went_back(d):
    """The saves with which a new game began, or an older one or another slot was loaded. Nothing that changed there was done by anybody."""
    ends = {B.event_end(d, x['to']) for x in d['reports'] if x['to'] and B.again_said(x)}; return {s['n'] for s in d['saves'] if B.event_end(d, s['n']) in ends}


def with_names(item, d, spans, saves):
    """Every way to say "done" that a save with names could have: [{'key', 'flips': {save: [place]}, 'places', 'value'}], and every counter: [{'at', 'moves': {save: by how much}}]."""
    newest = {}; order = {}; text = saves[-1][1]['kind'] == 'names'
    for s, o in saves:
        for at, v in o['flat'].items(): newest[at] = v; order.setdefault(at, len(order))
    for s in spans:
        for at in s['got']: order.setdefault(at, len(order))
    rows = rows_in(order); inside = {}
    for at in order: inside.setdefault(rows[at], []).append(at)
    left, steps = Counter(), 0   # how often something left a value again: done doesn't do that
    last = {}; again = went_back(d)
    for s, o in saves[-160:]:
        k = (s['w'], o['level']); steps += 1
        if k in last and last[k] is not o and s['n'] not in again:
            a, b = last[k]['flat'], o['flat']; gone = [(at, v) for at, v in a.items() if at in b and b[at] != v or at not in b]
            back = sum(at in b and not was_off(v) and was_off(b[at]) for at, v in gone); on = sum(at in b and was_off(v) and not was_off(b[at]) for at, v in gone)
            if not (back > 6 and back > 2 * on or back > 1 and not on):   # that would be a new game, or an older save
                for at, v in gone:
                    if not was_off(v) and at in rows and at in b: left[(rows[at], str(v))] += 1; left[at] += 1
        last[k] = o
    found, counters = {}, {}
    for s in spans:
        for at, (was, now) in s['got'].items():
            if at not in rows or B.noise(at, was, now) or text and not re.fullmatch(r'[A-Za-z][A-Za-z]{2}[\w .:\-/]{2,}', str(at[0])): continue
            a, b = play.number(was), play.number(now)
            if not isinstance(now, bool) and b is not None and (a is not None and b > a or was is None and b > 0) and float(b - (a or 0)).is_integer(): counters.setdefault(at, {})[s['to']] = int(b - (a or 0))
            if plain_value(now) and str(was) != str(now) and (was_off(was) or plain_value(was)):
                found.setdefault((rows[at], str(now), was_off(now)), {}).setdefault(s['to'], []).append(at)
    out = []
    for (row, value, off), flips in found.items():
        if off and not any(was_off(newest.get(at)) is False for at in inside[row]) and len(inside[row]) < 3: continue
        if left[(row, value)] > .1 * sum(map(len, flips.values())): continue
        rest = [at for at in inside[row] if plain_value(newest.get(at)) or at in {x for y in flips.values() for x in y}]
        out.append({'key': (row, value), 'flips': {t: sorted(ats, key=order.get) for t, ats in flips.items()}, 'places': rest, 'value': next(newest[at] if str(newest.get(at)) == value else s_ for ats in flips.values() for at in ats for s_ in [value]), 'words': ' '.join(str(x) for x in row if isinstance(x, str)), 'names': True, 'off': off})
    good = [{'at': at, 'moves': m, 'words': ' '.join(str(x) for x in at), 'now': play.number(newest.get(at)), 'names': True} for at, m in counters.items() if not left[at] or sum(m.values()) and left[at] <= len(m) + steps]
    return out, good, newest, order


# ---------------------------------------------------------------- the same in a save without names

def without_names(item, d, spans, saves):
    """Switches in a save that is only bytes: single bits, and bytes that went from 0 to something small, said as they are in the newest save."""
    main = B.main_of(item, d); mine = [(s, o) for s, o in saves if s['w'] == main and o['kind'] in ('bytes', 'names') and isinstance(o['f'].get('plain'), bytes)]
    if not mine or max(len(o['f']['plain']) for _, o in mine) > 2 << 20: return [], [], None
    z = mine[-1][1]['f']['plain']; by = {s['n']: o['f']['plain'] for s, o in mine}; names = {id(o['f']['plain']): s['sha'] for s, o in mine}; line = {}
    def moves(b):
        k = id(b)
        if k not in line: line[k] = lineup.Moves(lineup.line_up(b, z)) if b is not z else lineup.Moves([(0, 0, len(z))])
        return line[k]
    def changed(a, b):
        to = moves(b).to; key = (names[id(a)], names[id(b)])
        if key not in _runs:   # what changed between two saves stays the same, only where it is in the newest one doesn't
            while len(_runs) > 150: _runs.pop(next(iter(_runs)))
            _runs[key] = [(j + k, a[i + k], b[j + k]) for j, n, i in lineup.runs(a, b, lineup.line_up(a, b)) if n <= 64 for k in range(n) if a[i + k] != b[j + k]]
        if moves(b).still: return _runs[key]
        return [(at, was, now) for j, was, now in _runs[key] if (at := to(j)) is not None]
    times, back, pairs = Counter(), set(), 0; recent = mine[-40:]
    again = went_back(d)
    for (p, x), (q, y) in zip(recent, recent[1:]):
        if q['n'] in again: continue
        moved = changed(x['f']['plain'], y['f']['plain']); pairs += 1; times.update({at for at, _, _ in moved}); back |= {at for at, was, now in moved if was & ~now}
    loud = {at for at, n in times.items() if n >= 4 and n >= .4 * pairs and at in back}   # a byte that only ever gets more bits is full of switches
    units = {}
    near = lambda n: max((k for k in by if k <= n), default=None)
    for s in spans:
        end = B.event_end(d, s['to']); a, b = near(s['from']) if s['from'] is not None else None, near(end)
        if a is None or b is None or a == b: units[s['to']] = {}; continue
        got = [(at, was, now) for at, was, now in changed(by[a], by[b]) if at not in loud]
        if len(got) > 6000: continue   # nothing can be told from that
        its = units[s['to']] = {}   # {(what sort of switch, how it looks when it's on): where}
        for at, was, now in got:
            if was == 0 and 0 < now < 100: its.setdefault(('byte', now), []).append(at)
            if not was & ~now: its.setdefault(('bit', 1), []).extend(at * 8 + k for k in range(8) if (now & ~was) >> k & 1)
        for ats in its.values(): ats.sort()
    return units, (z, moves, by), loud


def rows_of_bytes(units, spans, groups, total=0):
    """The rows of bits or bytes in which exactly as many went on, each time, as somebody said."""
    told = [s for s in spans if s['to'] in units]; want = {s['to']: said(s, groups) for s in told}; yes = [t for t, n in want.items() if n]
    if len(yes) < 2 or sum(want.values()) < 3: return []
    seen, out = set(), []
    for sort in ('byte', 'bit'):
        first = min(yes, key=lambda t: sum(len(ats) for k, ats in units[t].items() if k[0] == sort))
        for value in (sorted(k[1] for k in units[first] if k[0] == sort) if sort == 'byte' else [1]):
            here = {t: us.get((sort, value), []) for t, us in units.items()}
            if any(len(here[t]) < want[t] for t in yes): continue
            by_size = sorted(yes, key=lambda t: len(here[t]))
            for step in ([1] if sort == 'bit' else range(256, 0, -1)):
                rests = {at % step for at in here[first]}   # only those with enough of them in every save that needs some
                for t in by_size:
                    if not rests: break
                    some = Counter(at % step for at in here[t]); rests = {x for x in rests if some[x] >= want[t]}
                if not rests: continue
                rows_ = {x: {t: [] for t in here} for x in rests}
                for t, ats in here.items():
                    for at in ats:
                        if at % step in rows_: rows_[at % step][t].append(at)
                for rest, row in rows_.items():
                    base = sorted(at for at in row[first])
                    reach = (total or 400) * step if step > 1 or sort == 'bit' else (total or 400)
                    for start in (base if len(base) > want[first] else base[:1]):
                        low, high = start - reach, start + reach
                        if any(bisect.bisect_right(row[t], high) - bisect.bisect_left(row[t], low) != want[t] for t in by_size) or any(bisect.bisect_right(row[t], high) - bisect.bisect_left(row[t], low) != n for t, n in want.items() if not n): continue
                        got = {t: ats[bisect.bisect_left(ats, low):bisect.bisect_right(ats, high)] for t, ats in row.items()}
                        key = tuple(sorted((t, tuple(v)) for t, v in got.items() if v))
                        if key in seen: continue
                        seen.add(key); spread = sorted(at for v in got.values() for at in v); others = sum(len(v) for v in here.values()) / max(1, max((max(v) for v in here.values() if v), default=1) - min((min(v) for v in here.values() if v), default=0))
                        # how often such a row would turn up for no reason: so many switches lie about in each of those saves
                        chance = 1.0
                        for t in want: wide = min(high, len(range(low, high))); mean = max(1e-6, len(here[t]) * min(1, 2 * reach / max(1, (max(here[t], default=1) - min(here[t], default=0)) or 1)) / step); chance *= min(1, mean ** want[t]) * 2.718 ** -min(mean, 50)
                        out.append({'sort': sort, 'value': value, 'step': step, 'flips': {t: v for t, v in got.items() if v}, 'low': spread[0], 'high': spread[-1], 'chance': chance * 256})
    return sorted(out, key=lambda x: x['chance'])


# ---------------------------------------------------------------- which of them it is

def fits(model, spans, groups, counter=False, loose=False):
    """(saves it's right about, saves it's wrong about) for one row or counter and some kinds of things. loose: it's called just what somebody calls it, so it
    only has to move when they say so. People count wrong, and forget to mention things."""
    good, wrong = [], []
    for s in spans:
        want = said(s, groups); n = model['moves'].get(s['to'], 0) if counter else len(model['flips'].get(s['to'], ()))
        if want and (n == want or loose and n): good.append(s['to'])
        elif want or n and not loose: wrong.append(s['to'])
    return good, wrong


def called(words, names):
    """Whether a row or a counter is called what somebody calls such things."""
    its = {C.token(w) for w in bits_of(words) if len(w) > 2}; low = re.sub(r'[^a-z]', '', words.lower())
    return any((C.words(n) & its) or any(len(w) > 4 and w in low for w in C.words(n)) for n in names)


LIKE = {'story': ('mission', 'story', 'chapter', 'quest', 'level', 'campaign', 'stage'), 'side': ('side', 'optional', 'quest', 'activity', 'mission'), 'challenge': ('challenge', 'race', 'trial', 'boss', 'stage', 'event'), 'collect': ('collectible', 'secret', 'item', 'pickup', 'relic'), 'build': ('upgrade', 'skill', 'perk', 'ability', 'weapon'), 'online': ('online', 'coop'), 'objective': ('objective', 'goal', 'task')}


def names_for(c, g):
    if isinstance(g, tuple): return [c['facts'][g[1]]['name'], g[1].split('/')[-1]] if g[0] == 'n' else [g[1]]
    return LIKE.get(g, (g,))


def choose(c, models, counters, spans, g):
    """The row or the counter that goes with one kind of thing: {'row' | 'counter', 'groups', 'good', 'wrong', 'sure'}, or None."""
    told = [s for s in spans if said(s, (g,))]
    if not told: return None
    best = None; all_ = []; number = isinstance(g, tuple); total = (c['facts'][g[1]].get('total') or 0) if number and g[0] == 'n' and c else 0; size = total or (sum(f['kind'] == g for f in c['facts'].values()) if c and not number else 0)
    for m in models:
        if not any(m['flips'].get(s['to']) for s in told): continue
        for groups in ((g,), *(() if number else (x for x in TOGETHER if g in x))):
            good, wrong = fits(m, spans, groups); mine = [t for t in good if any(s['to'] == t and said(s, (g,)) for s in told)]
            if not mine or len(wrong) > .34 * len(good): continue
            big = max(said(s, groups) for s in spans if s['to'] in good); named = called(m['words'], [n for x in groups for n in names_for(c or {'facts': {}}, x)]); whole = bool(size) and len(m['places']) == size if len(groups) == 1 else bool(c) and len(m['places']) == sum(f['kind'] in groups for f in c['facts'].values())
            score = 2 * len(good) - 3 * len(wrong) + min(big, 6) * .5 + 1.5 * named + 2.5 * whole + 3 * bool(GOOD.search(m['words'])) - 6 * bool(BAD.search(m['words'])) - .4 * (len(groups) - 1) - (2 if total and len(m['places']) < .5 * total else 0)
            its = [(i, at) for s in told if s['to'] in good for h, i, _ in s['things'] if h == g and i and c for at in m['flips'].get(s['to'], [])] if isinstance(m['places'][0] if m['places'] else None, tuple) else []
            by_name = any(name_words(c, i) & {C.token(b) for y in at if isinstance(y, str) for b in bits_of(y)} for i, at in its); sure = len(good) + (big > 2) + named + whole + 1.5 * by_name + (len(m['places']) > 2) * .5; score += 2 * by_name
            if sure < 2: continue   # one switch that happened to go on
            one = {'row': m, 'groups': groups, 'good': good, 'wrong': wrong, 'sure': sure, 'score': score}
            all_.append(one)
            if not best or one['score'] > best['score']: best = one
    if best: its = {at for v in best['row']['flips'].values() for at in v}; best['twin'] = any(o is not best and o['score'] > best['score'] - 1 and not its & {at for v in o['row']['flips'].values() for at in v} for o in all_)
    if number:
        ties = []
        for m in counters:
            named = called(m['words'], names_for(c or {'facts': {}}, g)); good, wrong = fits(m, spans, (g,), True); exact = len(good)
            if named: good, wrong = fits(m, spans, (g,), True, True)
            if not good or len(wrong) > .25 * len(good) or total and m['now'] is not None and m['now'] > total: continue
            exact -= .02 * len(m['words']); big = max(said(s, (g,)) for s in told if s['to'] in good); ties.append({'counter': m, 'groups': (g,), 'good': good, 'wrong': wrong, 'named': named, 'sure': len(good) + (big > 2) + 1.5 * named, 'score': len(good) + exact - 3 * len(wrong) + 3 * named + (big > 2) + .001 * min(m['now'] or 0, 999)})
        if ties:
            ties.sort(key=lambda x: -x['score']); top = ties[0]; rivals = [x for x in ties[1:] if x['score'] > top['score'] - 1 and x['named'] == top['named']]
            if len(rivals) > 6 and not top['named'] and top['sure'] < 4: top = None   # anything could be it
            elif rivals and not top['named'] and any(x['counter']['moves'] != top['counter']['moves'] for x in rivals): top['sure'] -= 1
            if top:   # called just that, or else nothing else may move the same way
                just = lambda x: {C.token(w) for w in bits_of(str(next((y for y in reversed(x['counter']['at']) if isinstance(y, str)), ''))) if len(w) > 2} <= set().union(*(C.words(n) for n in names_for(c or {'facts': {}}, g)))
                top['twin'] = bool(rivals) and not (just(top) and not any(just(x) for x in rivals))
            if top and (not best or not (best['row'].get('names') is False) and (total == 0 or len(best['row']['places']) != total) or top['score'] > best['score'] + 2): best = top
    return best


# ---------------------------------------------------------------- everything together

def said_kinds(d, c, t):
    """{('n', ID): (the counter, whether it's sure)}: numbers whose counter the guide builder found from the words somebody used."""
    out = {}
    for r, got, _ in t['rows']:
        i = C.of_report(c, r) if c and r['to'] is not None else None; one = t['kinds'].get(B.slot(r['kind'], r['what'])) if i else None
        if not one or c['facts'][i]['kind'] != 'number' or one['v'] != 'yes': continue
        up = [tuple(k) for k, how in one['keys'] if how == 'up']
        for p in B.parts(got) if got else []:
            if tuple(p['key']) in up and p['n'] == 1 and p['way'] == 'up' and len(p['at']) and ('n', i) not in out: out[('n', i)] = (p['at'], False)
    return out


def counted(item, d, x, got):
    """(how many the row for this kind of thing says went on, the kinds in that row) between two saves. None when there's no such row yet, so other ways of counting have to do."""
    c = C.load(item)
    if not c: return None
    g, _ = group_of(c, {'detail': '', 'many': 1, **x}); f = work(item, d)['found'].get(g)
    if f and 'counter' in f and f['sure'] >= 2 and isinstance(f['counter']['at'], tuple):
        was, now = (got or {}).get(f['counter']['at'], (0, 0)); return max(0, int((play.number(now) or 0) - (play.number(was) or 0))), f['groups']
    if not f or 'row' not in f or f['sure'] < 2 or not f['row'].get('names'): return None
    its = set(f['row']['places']); return sum(at in its and (was_off(now) if f['row'].get('off') else str(now) == str(f['row']['value'])) and str(was) != str(now) for at, (was, now) in (got or {}).items()), f['groups']


def tidy_id(name): return gamemap.slug(name, 50)


def work(item, d=None):
    """{'found': {kind of thing: what choose() says}, 'facts': {ID: {'v': 'proven' | 'likely', 'at', 'value', 'why'}}, 'counts': {ID: …}, 'tests': {kind: (right, of)}, …}"""
    d = d or B.need(item); c = C.load(item); key = (len(d['saves']), d['saves'][-1]['n'] if d['saves'] else 0, tuple((r['n'], r['to'], B.said(r), r.get('fact'), r.get('agreed')) for r in d['reports']), json.dumps([d.get('stats', []), d.get('done'), d.get('before'), d.get('run'), [x.get('older') for x in d['reports'] if x.get('auto')]], sort_keys=True), c['at'] if c else 0, len(c['facts']) if c else 0)
    if item in _kept and _kept[item][0] == key: return _kept[item][1]
    out = work_(item, d, c); _kept[item] = (key, out); return out


def work_(item, d, c):
    book = c or {'facts': {}}; spans, t = said_so_far(item, d, c); saves = [(s, o) for s, o in ((s, B.opened(item, s)) for s in d['saves'][-160:]) if o]
    out = {'found': {}, 'facts': {}, 'counts': {}, 'tests': {}, 'extra': {}, 'odd': [], 'spans': len(spans), 'names': False}
    if not saves or t['stage'] == 'stop': numbers(item, d, c, out); return out
    last = next(o for s, o in reversed(saves) if s['w'] == B.main_of(item, d)) if any(s['w'] == B.main_of(item, d) for s, _ in saves) else saves[-1][1]
    out['flat'] = last['flat']; seen_ = said_kinds(d, c, t); groups = list(dict.fromkeys(g for s in spans for g, _, _ in s['things'])); tree = last['kind'] in play.TREES or last['kind'] == 'lines'; out['names'] = tree
    def by_name(least=0):
        models, counters, newest, order = with_names(item, d, spans, saves); pick = lambda spans_: (lambda g: choose(c, models, counters, apart(spans_, g), g))
        for g in groups:
            if g not in out['found'] and (x := pick(spans)(g)) and x['sure'] >= least: out['found'][g] = x; out['tests'][g] = tried(g, spans, lambda rest, g=g: pick(rest)(g))
            elif g not in out['tests']: out['tests'][g] = tried(g, spans, lambda rest: None)
    if tree: by_name()
    else:
        units, more, loud = without_names(item, d, spans, saves) if spans else ({}, None, None)
        if more:
            z, moves, by = more; start_ = by[min(by)]; to_start = lineup.Moves(lineup.line_up(z, start_)).to if start_ is not z else lambda at: at
            def began(r):
                """Whether the switch right before a row was on when listening began, as it is in a row of what's unlocked."""
                at = min(at for v in r['flips'].values() for at in v) - r['step']; there = to_start(at // 8 if r['sort'] == 'bit' else at) if at >= 0 else None
                return there is not None and bool(start_[there] >> at % 8 & 1 if r['sort'] == 'bit' else start_[there] == r['value'])
            def search(spans_, g):
                spans_ = apart(spans_, g)
                total = book['facts'][g[1]].get('total', 0) if isinstance(g, tuple) and g[0] == 'n' else 0
                for gs in ((g,), *(() if isinstance(g, tuple) else (x for x in TOGETHER if g in x and all(any(said(s, (y,)) for s in spans_) for y in x)))):
                    rows = rows_of_bytes(units, spans_, gs, total)
                    if not rows or rows[0]['chance'] > .002: continue
                    r, twin, shaky = pick_row(rows, spans_, g, c, began); good, wrong = fits(r, [s for s in spans_ if s['to'] in units], gs); return {'row': {**r, 'names': False, 'words': '', 'places': []}, 'groups': gs, 'good': good, 'wrong': wrong, 'twin': twin, 'shaky': shaky, 'sure': min(4, len(good) + (r['chance'] < 1e-5)), 'score': 0, 'total': total}
                return None
            for g in groups:
                if (x := search(spans, g)): spread(x, z, loud, x['total'] or sum(f['kind'] in x['groups'] for f in book['facts'].values())); out['found'][g] = x
                if g in out['found']: out['tests'][g] = tried(g, [s for s in spans if s['to'] in units], lambda rest, g=g: search(rest, g), lambda r, t: sum(abs(at - r['low']) <= r['step'] * 400 and (at - r['low']) % r['step'] == 0 for at in units.get(t, {}).get((r['sort'], r['value']), ())))
            out['bytes'] = (z, by, moves)
        if last['kind'] == 'names' and any(g not in out['found'] for g in groups): by_name(3)   # bits of text among the bytes: only when they say it more than once
    for g, x in out['found'].items(): place(book, apart(spans, g), g, x, out)
    for g, x in out['found'].items():
        odd = sum(book['facts'][o['id']]['kind'] == g for o in out['odd'])
        if x.get('twin'): out['tests'][g] = None
        elif odd and out['tests'].get(g): right, of = out['tests'][g]; out['tests'][g] = (max(0, right - odd), of)
    out['odd'] = [o for o in out['odd'] if out['facts'].get(o['id'], {}).get('v') != 'proven']
    for g, (at, sure) in seen_.items():   # what the guide builder saw go together by itself, in a save with names
        if g[1] not in out['counts'] and tree: out['counts'][g[1]] = {'v': 'proven' if sure else 'likely', 'at': at, 'n': 1}
    if c and tree: by_its_name(c, newest_of(saves), out); by_ai(c, spans, out['flat'], out); not_these(c, out)
    if c: agreed(c, spans, out)
    if c and d.get('done'): with_finished(item, d, c, saves, out, tree)
    if c and tree and d.get('before'):   # done before listening began, so its switch has to be on already
        import checklist
        for i in checklist.before_of(d):
            if out['facts'].get(i, {}).get('v') == 'likely' and 'at' in out['facts'][i] and not is_done(out, i): del out['facts'][i]
    levels(item, d, c, saves, spans, out); numbers(item, d, c, out); return out


def newest_of(saves):
    out = {}
    for _, o in saves[-12:]: out.update(o['flat'])
    return out


def by_its_name(c, newest, out):
    """Things nobody has done yet, but whose very name is in the save: meetHenri, brokenVases. Only a guess until it's seen."""
    used = {p['at'] for p in out['facts'].values() if 'at' in p} | {q['at'] for q in out['counts'].values() if 'at' in q}; flags, counts = {}, {}
    for at, v in newest.items():
        n = play.number(v); last = next((x for x in reversed(at) if isinstance(x, str)), '')
        if n is None or at in used or not 0 <= n < 10 ** 7 or B.noise(at, 0, v) or isinstance(at[-1], int): continue
        words = {C.token(b) for y in at if isinstance(y, str) for b in bits_of(y) if len(b) > 2 and not b.isdigit()}
        if isinstance(v, bool) or n in (0, 1): flags[at] = (words, bool(BAD.search(last)))
        if not isinstance(v, bool): counts[at] = words
    often = Counter(w for ws, _ in flags.values() for w in ws); theirs = Counter(w for i in c['facts'] for w in name_words(c, i))
    for i, f in c['facts'].items():
        words = name_words(c, i)
        if f['kind'] == 'number':
            fit = [at for at, ws in counts.items() if words and words <= ws and len(ws) <= len(words) + 1]
            if i not in out['counts'] and len(fit) == 1 and (len(words) > 1 or len(next(iter(words))) > 4): out['counts'][i] = {'v': 'likely', 'at': fit[0], 'n': 0}
            continue
        if i in out['facts'] or not words: continue
        fit = [at for at, (ws, bad) in flags.items() if not bad and any(often[w] <= 2 and theirs[w] <= 2 and len(w) > 3 for w in words & ws) and len(words & ws) >= min(2, len(words))]
        if len(fit) == 1: out['facts'][i] = {'v': 'likely', 'at': fit[0], 'row': {'value': 'True' if isinstance(newest[fit[0]], bool) else '1', 'off': False, 'flips': {}, 'places': [fit[0]]}, 'why': 'named'}


def with_finished(item, d, c, saves, out, tree):
    """A save in which everything's done says which guesses can't be right, and where a whole row nobody has said anything about must be. It proves nothing by itself, so nothing ticks because of it."""
    x = d['done']; o = B.opened(item, x)
    if not o: return
    mine = {i for i, f in c['facts'].items() if x['what'] == 'all' or f['kind'] == 'story'}; put = {i: p for i, p in out['facts'].items() if i in mine and 'at' in p}
    if not tree:
        if 'bytes' not in out or not isinstance(o['f'].get('plain'), bytes): return
        z, f = out['bytes'][0], o['f']['plain']; to = lineup.Moves(lineup.line_up(z, f)).to
        def on(at, row):
            bit = row['sort'] == 'bit'; there = to(at // 8 if bit else at); return None if there is None else bool(f[there] >> at % 8 & 1) if bit else f[there] == row['value']
        parts = [(at, q['row']) for i, q in out['counts'].items() if i in mine and 'parts' in q for ats in q['row']['flips'].values() for at in ats]; known = [on(at, row) for at, row in [(p['at'], p['row']) for p in put.values() if p['v'] == 'proven'] + parts]
        if not known or sum(k is True for k in known) < .9 * len(known): return   # the two can't be compared
        for i, q in out['counts'].items():
            if i in mine and 'parts' in q:
                its = [at for at in q['parts'] if on(at, q['row'])]
                if len(its) == c['facts'].get(i, {}).get('total'): q.update(parts=its, whole=True, also=True, **({'v': 'proven'} if q.get('seen') and set(q['seen']) <= set(its) else {}))
        for i, p in put.items():
            if (v := on(p['at'], p['row'])): p['also'] = True
            elif v is False and p['v'] == 'likely': del out['facts'][i]
        return
    flat, newest = o['flat'], newest_of(saves)
    def on(p): return None if p['at'] not in flat else was_off(flat[p['at']]) if p['row'].get('off') else str(flat[p['at']]) == str(p['row']['value'])
    if any(p['v'] == 'proven' and on(p) is False for p in put.values()): return   # it isn't finished, or it's another game
    for i, p in put.items():
        if (v := on(p)): p['also'] = True
        elif v is False and p['v'] == 'likely': del out['facts'][i]
    total = lambda i: c['facts'][i].get('total') or 0
    for i, q in list(out['counts'].items()):
        if i in mine and 'at' in q and total(i) and q['at'] in flat:
            n = play.number(flat[q['at']])
            if n == total(i): q['also'] = True
            elif q['v'] == 'likely': del out['counts'][i]
    used = {p['at'] for p in out['facts'].values() if 'at' in p} | {q['at'] for q in out['counts'].values() if 'at' in q} | {at for q in out['counts'].values() for at in q.get('parts', ()) if isinstance(at, tuple)}
    rows = {}
    for at, row in rows_in(flat).items():
        if at not in used: rows.setdefault(row, []).append(at)
    whole = []   # rows in which every switch is on in that save, and not yet in this one
    for row, ats in rows.items():
        values = {str(flat[at]) for at in ats}; words = ' '.join(str(w) for w in row if isinstance(w, str))
        if len(ats) > 2 and len(values) == 1 and plain_value(flat[ats[0]]) and not was_off(flat[ats[0]]) and any(was_off(newest.get(at)) for at in ats) and not BAD.search(words): whole.append((row, ats, next(iter(values)), words))
    def one(size, names):
        fit = [w for w in whole if len(w[1]) == size and w[1][0] not in used]; best = [w for w in fit if called(w[3], names)] or [w for w in fit if GOOD.search(w[3])] or fit
        return best[0] if len(best) == 1 else None
    for kind in dict.fromkeys(f['kind'] for f in c['facts'].values()):
        ids = [i for i, f in c['facts'].items() if f['kind'] == kind and i in mine]
        if kind == 'number' or len(ids) < 3 or any(i in out['facts'] for i in ids): continue
        w = one(len(ids), names_for(c, kind))
        if not w or not any(isinstance(part, int) or re.search(r'\d', str(part)) for part in w[1][0]): continue   # in what order they are is only known from a number
        row = {'value': w[2], 'off': False, 'flips': {}, 'places': w[1]}; out['facts'].update({i: {'v': 'likely', 'at': at, 'row': row, 'why': 'finished', 'also': True} for i, at in zip(ids, w[1])}); used.update(w[1])
    for i in [i for i, f in c['facts'].items() if f['kind'] == 'number' and i in mine and total(i) > 4 and i not in out['counts']]:
        fit = [at for at, v in flat.items() if at not in used and not isinstance(v, bool) and play.number(v) == total(i) and (play.number(newest.get(at)) or 0) < total(i)]; best = [at for at in fit if called(' '.join(str(x) for x in at), names_for(c, ('n', i)))] or fit
        if len(best) == 1: out['counts'][i] = {'v': 'likely', 'at': best[0], 'n': 0, 'also': True}; used.add(best[0]); continue
        if (w := one(total(i), names_for(c, ('n', i)))): row = {'value': w[2], 'off': False, 'flips': {}, 'places': w[1], 'names': True}; out['counts'][i] = {'v': 'likely', 'parts': w[1], 'row': row, 'n': 0, 'whole': True, 'also': True}; used.update(w[1])


def named_so(at, name):
    """Whether a place has exactly the words of a name, in whatever order: brokenVases, and Vases broken."""
    last = next((y for y in reversed(at) if isinstance(y, str)), '') if isinstance(at, tuple) else ''; its = {C.token(b) for b in bits_of(last) if len(b) > 2 and not b.isdigit()}; return bool(its) and its == C.words(name)


def by_ai(c, spans, flat, out):
    """What an AI said a name in the save stands for. A guess, until a save shows it happen when somebody says it did."""
    import savenames
    for i, f in c['facts'].items():
        at = savenames.place_of(f.get('save'), flat)
        if at is None: continue
        if f['kind'] == 'number':
            cur = out['counts'].get(i)
            if cur and cur['v'] == 'proven': continue
            row = {'value': 'True' if isinstance(flat[at[0]], bool) else '1', 'off': False, 'flips': {}, 'places': at, 'names': True} if isinstance(at, list) else None
            def moved(s): return sum(x in s['got'] and str(s['got'][x][1]) == row['value'] and was_off(s['got'][x][0]) for x in at) if row else (play.number(s['got'][at][1]) or 0) - (play.number(s['got'][at][0]) or 0) if at in s['got'] else 0
            told = [(sum(n for g, _, n in s['things'] if g == ('n', i)), moved(s)) for s in apart(spans, ('n', i))]; seen = [n for n, m in told if n]
            v = 'proven' if seen and all(n == m for n, m in told if n) else 'likely'
            if seen and v == 'likely' and cur: continue   # what was seen says something else
            if row and len(at) > MOST_PARTS: continue
            out['counts'][i] = {'v': v, 'n': len(seen), 'ai': True, **({'parts': at, 'row': row, 'whole': True} if row else {'at': at})}
        elif not isinstance(at, list):
            n = play.number(flat[at]); cur = out['facts'].get(i)
            if n not in (0, 1) or cur and cur['v'] == 'proven': continue
            value = 'True' if isinstance(flat[at], bool) else '1'; seen = any(i in [x for _, x, _ in s['things']] and at in s['got'] and str(s['got'][at][1]) == value and was_off(s['got'][at][0]) for s in spans)
            if any(p.get('at') == at and p['v'] == 'proven' for p in out['facts'].values()): continue
            if cur and cur.get('why') == 'seen' and cur.get('at') != at and not seen: continue
            out['facts'][i] = {'v': 'proven' if seen else 'likely', 'at': at, 'row': {'value': value, 'off': False, 'flips': {}, 'places': [at]}, 'why': 'seen' if seen else 'ai', 'ai': True}


def agreed(c, spans, out):
    """Something that only happens once, and somebody said yes to it when the guide asked about that very switch. There won't be a second time to prove it."""
    for s in spans:
        for i in s['agreed']:
            p = out['facts'].get(i)
            if not p or p['v'] == 'proven' or 'at' not in p or p.get('twin'): continue
            at = p['at']; went = was_off(s['got'][at][0]) and not was_off(s['got'][at][1]) if isinstance(at, tuple) and at in s['got'] else at in p['row']['flips'].get(s['to'], ())
            if went and not any(q.get('at') == at and q['v'] == 'proven' for q in out['facts'].values()): p.update(v='proven', why='seen')


def not_these(c, out):
    """Somebody said no to it: that place isn't tried for that thing again."""
    for i, at in c.get('no') or []:
        for part in ('facts', 'counts'):
            p = out[part].get(i)
            if p and p['v'] != 'proven' and '/'.join(map(str, p['at'] if isinstance(p.get('at'), tuple) else ())) == at: del out[part][i]


def called_just(at, words):
    """Whether a place in a save is called just what the thing is called: dog_show, and Dog Show."""
    last = next((y for y in reversed(at) if isinstance(y, str)), '') if isinstance(at, tuple) else ''; its = {C.token(b) for b in bits_of(last) if len(b) > 2 and not b.isdigit()}
    return bool(its) and its <= words and (len(its) > 1 or len(next(iter(its))) > 4)


def spread(x, z, loud, total):
    """How far a row of bytes or bits goes on. Where it begins isn't known until its first or last one is done, so as many more are taken along at both ends as there can be, as long as they're all still off."""
    r = x['row']; step, low, high = r['step'], r['low'], r['high']; have = (high - low) // step + 1; spare = min(max(0, total - have), (MOST_PARTS - have) // 2); bit = r['sort'] == 'bit'
    def off(at): return 0 <= at < len(z) * (8 if bit else 1) and (not z[at // 8] >> at % 8 & 1 if bit else z[at] in (0, r['value'])) and (at // 8 if bit else at) not in loud
    for way in (1, -1):
        for _ in range(spare):
            if not off((high if way > 0 else low) + way * step): break
            if way > 0: high += step
            else: low -= step
    r['places'] = list(range(low, high + 1, step)); r['whole'] = bool(total) and len(r['places']) == total


def tried(g, spans, again, count=None):
    """(how often it was right, out of how many): every save in which that kind of thing was said is left out once, and worked out from the others."""
    spans = apart(spans, g); right = many = 0; mine = [s for s in spans if said(s, (g,))]
    if len(mine) < 3: return None
    for s in spans[-25 if count else -60:]:
        x = again([o for o in spans if o is not s])
        if not x:
            many += bool(said(s, (g,))); continue
        n = count(x['row'], s['to']) if count else x['counter']['moves'].get(s['to'], 0) if 'counter' in x else len(x['row']['flips'].get(s['to'], ())); want = said(s, x['groups'])
        if want or n: many += 1; right += n == want
    return right, many


def where_of(r): return {at if r['sort'] == 'byte' else at // 8 for v in r['flips'].values() for at in v}


def steady(r, spans, g, c):
    """Whether the switches of a row are in the order of the list: True, False, or None when too little is known."""
    if isinstance(g, tuple) or not c: return None
    ids = [i for i, f in c['facts'].items() if f['kind'] == g]; pairs = []
    for s in spans:
        its = [i for h, i, n in s['things'] if h == g and i in ids]; on = r['flips'].get(s['to'], ())
        if len(its) == len(on) == 1 and len(s['things']) == sum(h == g for h, _, _ in s['things']) or len(its) == len(on) == 1: pairs.append((ids.index(its[0]), on[0]))
    if len(pairs) < 3: return None
    gaps = {(b - a) / (j - i) for (i, a), (j, b) in zip(pairs, pairs[1:]) if i != j}; return len(gaps) == 1 and gaps != {0}


def pick_row(rows, spans, g, c, first):
    """(the row, whether another one fits just as well, the places in it that aren't certain). first: whether a switch was on when listening began. A row in the order of the list goes before one that isn't."""
    good = {}
    for r in rows[:300]:
        if r['chance'] <= .002: good.setdefault(frozenset(where_of(r)), r)   # a byte that goes from 0 to 1 is also a bit that goes on: that's one row
    good = list(good.values()); order = {id(r): steady(r, spans, g, c) for r in good}
    if any(order.values()): good = [r for r in good if order[id(r)] is not False]
    before = {id(r): first(r) for r in good}; good.sort(key=lambda r: (before[id(r)], r['chance'])); best = good[0]; mine = where_of(best); twin, shaky = False, set()
    for r in good[1:]:
        its = where_of(r)
        if its == mine: continue
        if len(its & mine) * 2 >= len(mine): shaky |= mine - its; continue   # the same row, with another switch in one of the saves
        a, b = sorted(mine), sorted(its)
        if r['step'] == best['step'] and len(a) == len(b) and len({y - x for x, y in zip(a, b)}) == 1 and abs(b[0] - a[0]) < best['step'] and not before[id(best)] and not before[id(r)]: continue   # two parts of the same record, that say the same
        twin = True
    return best, twin, {at for v in best['flips'].values() for at in v if (at if best['sort'] == 'byte' else at // 8) in shaky}


def place(c, spans, g, x, out):
    """Which switch in the row is which thing in the list."""
    sure = 'proven' if len(x['good']) >= 2 and len(x['good']) > len(x['wrong']) and not x.get('twin') else 'likely'; twin = {'twin': True} if x.get('twin') else {}
    if isinstance(g, tuple):
        i = g[1] if g[0] == 'n' else f'number/stats/{tidy_id(g[1])}'
        if g[0] != 'n':
            if i in c['facts'] or i in out['extra']: return
            out['extra'][i] = {'name': g[1], 'kind': 'number'}
        if 'counter' in x and sure == 'likely' and x['good'] and not twin and len(x['good']) > len(x['wrong']) and named_so(x['counter']['at'], out['extra'].get(i, c['facts'].get(i, {})).get('name', '')): sure = 'proven'   # brokenVases, and Vases broken
        if 'counter' in x: out['counts'][i] = {'v': sure, 'at': x['counter']['at'], 'n': len(x['good']), **twin}
        elif 2 < len(x['row']['places']) <= MOST_PARTS:
            # Where a row ends is only known when it's just as long as it should be, or when it's called that. Until then, only the switches that were seen count.
            row = x['row']; whole = len(row['places']) == c['facts'].get(i, {}).get('total'); sure_ = bool(row.get('names')) and (whole or called(row['words'], names_for(c, g))); seen = sorted({at for t, v in row['flips'].items() if t in x['good'] for at in v if at not in x.get('shaky', ())}, key=row['places'].index) if sure == 'proven' else []
            out['counts'][i] = {'v': sure if sure_ else 'likely', 'parts': row['places'], 'row': row, 'n': len(x['good']), 'whole': whole, **({'seen': seen} if seen else {}), **twin}
        return
    row = x['row']; mine = [i for i, f in c['facts'].items() if f['kind'] in x['groups']]; put, taken = {}, {}
    def give(i, at, v, why):
        if i in put or at in taken or i in out['facts'] and out['facts'][i]['v'] == 'proven': return
        if v == 'proven' and at in x.get('shaky', ()): v = 'likely'
        if v == 'likely' and why == 'seen' and not x.get('twin') and called_just(at, name_words(c, i)): v = 'proven'   # it happened, and it's called that too
        put[i] = {'v': v, 'at': at, 'row': row, 'why': why}; taken[at] = i
    for s in spans:   # one thing, one switch
        its = [i for h, i, n in s['things'] if h in x['groups']]; on = row['flips'].get(s['to'], [])
        if s['to'] in x['good'] and len(its) == 1 and len(on) == 1 and its[0]: give(its[0], on[0], sure, 'seen')
    text = lambda at: {C.token(b) for y in at if isinstance(y, str) for b in bits_of(y) if not b.isdigit()} if isinstance(at, tuple) else set(); often = Counter(w for at in row['places'] for w in text(at)); common = Counter(w for i in mine for w in name_words(c, i))
    def best(ids, ats):
        """Pairs whose names have something of their own in common, and nothing else has."""
        got, has = {}, {}; most = max(2, .05 * len(row['places']))
        for at in ats:
            for w in text(at):
                if often[w] <= most and common[w] <= 2: has.setdefault(w, []).append(at)
        for i in ids:
            score = Counter()
            for w in name_words(c, i):
                for at in has.get(w, ()): score[at] += 1 / (often[w] + common[w])
            top = sorted(score.items(), key=lambda kv: -kv[1])[:2]
            if top and top[0][1] > .2 and (len(top) < 2 or top[0][1] > 1.3 * top[1][1]): got[i] = top[0][0]
        return {i: at for i, at in got.items() if list(got.values()).count(at) == 1}
    for s in spans:   # several at once: by name, and what's left over when there is one left
        its = [i for h, i, n in s['things'] if h in x['groups'] and i and i not in put]; on = [at for at in row['flips'].get(s['to'], []) if at not in taken]
        if s['to'] not in x['good'] or not its or not on: continue
        for i, at in (best(its, on) if isinstance(on[0], tuple) else {}).items(): give(i, at, sure, 'seen')
        its = [i for i in its if i not in put]; on = [at for at in on if at not in taken]
        if len(its) == len(on) == 1: give(its[0], on[0], sure, 'seen')
        elif len(its) == len(on): [give(i, at, 'likely', 'order') for i, at in zip(sorted(its, key=mine.index), on)]
    # One that isn't where the others say it should be was most likely said wrong. It has to be looked at first.
    for kind in x['groups']:
        ids = [i for i in mine if c['facts'][i]['kind'] == kind]; place_ = {at: n for n, at in enumerate(row['places'])}
        if not isinstance(row['places'][0] if row['places'] else None, tuple): place_ = {at: (at - row['low']) // row['step'] for at in taken}
        gap = {i: place_[p['at']] - ids.index(i) for i, p in put.items() if i in ids and p['why'] == 'seen' and p['at'] in place_ and not called_just(p['at'], name_words(c, i))}; many = Counter(gap.values())
        if len(gap) < 2 or len(many) < 2: continue
        (shift, top), = many.most_common(1); right = c.get('right') or []
        if top >= 3 and top >= .6 * len(gap):
            for i in [i for i, n in gap.items() if n != shift and i not in right]:
                at = put[i]['at']; n = place_[at] - shift; j = ids[n] if 0 <= n < len(ids) else None; del put[i]; del taken[at]; out['odd'].append({'id': i, 'as': j if j and j not in put else None})
        elif len(gap) == 2:
            for i in gap: put[i]['v'] = 'likely'
    seen = {i: p['at'] for i, p in put.items() if p['why'] == 'seen'}
    if not seen and x['sure'] < 2: out['facts'].update(put); return
    open_ = [at for at in row['places'] if at not in taken]
    if open_ and isinstance(open_[0], tuple):
        for i, at in best([i for i in mine if i not in put], open_).items(): give(i, at, 'likely', 'name')
    spot = {at: n for n, at in enumerate(row['places'])}
    for kind in x['groups']:   # in the same order as the list
        ids = [i for i in mine if c['facts'][i]['kind'] == kind]; known = [(ids.index(i), spot[p['at']]) for i, p in put.items() if i in ids and p['at'] in spot and p['why'] in ('seen', 'name')]
        if len(known) < 2 and not (len(known) == 1 and len(ids) == len(row['places'])) or len({b - a for a, b in known}) != 1: continue
        shift = known[0][1] - known[0][0]
        for n, i in enumerate(ids):
            if i not in put and 0 <= n + shift < len(row['places']): give(i, row['places'][n + shift], 'likely', 'order')
        # Two missions in one save: which is which doesn't show from that save alone. When three others are all in the order of the list, it does.
        steady_ = [i for i, p in put.items() if i in ids and p['why'] == 'seen' and p['v'] == 'proven' and p['at'] in spot]
        if len(steady_) > 2 and sure == 'proven' and all(spot[put[i]['at']] - ids.index(i) == shift for i in steady_):
            for i, p in put.items():
                if i in ids and p['v'] == 'likely' and p['why'] == 'order' and spot.get(p['at']) == ids.index(i) + shift and p['at'] not in x.get('shaky', ()) and any(p['at'] in row['flips'].get(s['to'], ()) and any(j == i for _, j, _ in s['things']) for s in spans): p.update(v='proven', why='seen')
    out['facts'].update({i: p for i, p in put.items() if i not in out['facts'] or p['v'] == 'proven'})


def name_words(c, i):
    """The words in a name. Numbers aren't names: whether "mission 3" is the third or the fourth in a save only shows from the order."""
    f = c['facts'][i]; return {w for x in (f['name'], f.get('safe', ''), i.split('/')[-1].replace('-', ' ')) for w in C.words(x) if not w.isdigit()}


def levels(item, d, c, saves, spans, out):
    """In a game whose saves say which level they are from, a save in a later level means the ones before it are finished."""
    seen = []
    for _, o in saves:
        if o['level'] and o['level'] not in seen: seen.append(o['level'])
    if not c or len(seen) < 2: return
    story = [i for i, f in c['facts'].items() if f['kind'] == 'story']; whose = {}
    for name in seen:
        low = re.sub(r'[^a-z0-9]', '', name.lower()); fit = [i for i in story if any((p := re.sub(r'[^a-z0-9]', '', x.lower())) and len(p) > 3 and (p in low or low in p) for x in (c['facts'][i]['name'], i.split('/')[-1]))]
        if len(fit) == 1 and fit[0] not in whose.values(): whose[name] = fit[0]
    for n, name in enumerate(seen[:-1]):
        if (i := whose.get(name)) and out['facts'].get(i, {}).get('v') != 'proven': out['facts'][i] = {'v': 'proven', 'later': seen[n + 1:], 'why': 'later'}


def numbers(item, d, c, out):
    """What was found with Update stats."""
    for x in d.get('stats', []):
        g = B.stat_of(item, d, x)
        if g['v'] not in ('found', 'likely') or not g['place'] or g['place']['unit'] != 'plain': continue
        i = C.find(c, x['name'], ('number',)) if c else None
        if not i: i = f'number/stats/{tidy_id(x["name"])}'; out['extra'][i] = {'name': x['name'], 'kind': 'number'}
        if out['counts'].get(i, {}).get('v') != 'proven' or g['v'] == 'found': out['counts'][i] = {'v': 'proven' if g['v'] == 'found' else 'likely', 'stat': g['place'], 'n': len(x['seen'])}


# ---------------------------------------------------------------- for the page

def percent(tests): return None if not tests or tests[1] < 4 else round(100 * tests[0] / tests[1])


WHY = {'ai': 'Your AI linked it to a name in the save', 'seen': 'I saw it happen', 'name': 'Its name is in the save, next to ones I saw', 'order': 'Same place in the row as in the list', 'later': 'You played on in a later level', 'named': 'Its name is in the save', 'finished': 'All of them are done in your finished save'}


def can(item, d=None):
    """What can tick so far, one kind at a time."""
    d = d or B.load(item); c = C.load(item)
    if not d or not d['saves']: return None
    w = work(item, d); book = {**(c['facts'] if c else {}), **w['extra']}; out = []
    if not book: return {'groups': [], 'can': 0, 'of': 0, 'proven': 0, 'hint': ''}
    lost = {k for k, v in B.think(item, d)['kinds'].items() if v['v'] == 'no'}
    for kind, label in C.KINDS.items():
        ids = [i for i, f in book.items() if f['kind'] == kind]
        if not ids: continue
        if kind == 'number':
            for i in ids:
                f, g = book[i], w['counts'].get(i); test = w['tests'].get(('n', i)) or w['tests'].get(('own', f['name'])); told = sum(said(s, (('n', i),)) for s in said_so_far(item, d, c)[0]) if not g else 0
                out.append({'id': i, 'kind': kind, 'label': f['name'], 'of': 1, 'proven': int(bool(g) and g['v'] == 'proven'), 'likely': int(bool(g) and g['v'] == 'likely'), 'total': f.get('total', 0), 'n': said_times(d, c, i), 'say': ('The count can tick' if g['v'] == 'proven' else 'Two places fit' if g.get('twin') else f'{len(g["seen"])} found so far can tick' if g.get('seen') else 'Probably found the count') if g else 'Not in the save, as far as I can tell' if B.slot('other', f['name']) in lost else 'Said, but not found yet' if told else 'Not seen yet', 'pct': percent(test), 'tests': list(test) if test else None, 'rows': []})
            continue
        odd = {o['id'] for o in w['odd']}
        rows = [{'id': i, 'name': book[i]['name'], 'safe': book[i].get('safe', ''), 'v': w['facts'].get(i, {}).get('v', 'no'), 'why': ('Two places in the save fit' if w['found'].get(kind, {}).get('twin') and w['facts'].get(i) else WHY.get(w['facts'].get(i, {}).get('why'), '')) + ('. Done in your finished save too' if w['facts'].get(i, {}).get('also') and w['facts'][i].get('why') != 'finished' else ''), 'done': is_done(w, i) and w['facts'][i]['v'] == 'proven', 'odd': i in odd} for i in ids]; proven, likely = sum(r['v'] == 'proven' for r in rows), sum(r['v'] == 'likely' for r in rows); test = next((w['tests'][g] for g in w['tests'] if g == kind), None); said_ = sum(any(h == kind for h, _, _ in s['things']) for s in said_so_far(item, d, c)[0])
        out.append({'id': kind, 'kind': kind, 'label': label, 'of': len(ids), 'proven': proven, 'likely': likely, 'now': sum(r['done'] for r in rows), 'total': 0, 'n': said_, 'say': f'{proven + likely} of {len(ids)} can tick' if proven + likely else 'Not in the save, as far as I can tell' if kind == 'collect' and 'found' in lost or kind == 'story' and 'mission' in lost else 'Said, but not found yet' if said_ else 'Not seen yet', 'pct': percent(test), 'tests': list(test) if test else None, 'twin': bool(w['found'].get(kind, {}).get('twin')), 'rows': rows})
    ready = sum(g['proven'] + g['likely'] for g in out); return {'groups': out, 'odd': [{'id': o['id'], 'name': book[o['id']]['name'], 'as': o['as'], 'asName': book[o['as']]['name'] if o['as'] else '', 'r': max((r['n'] for r in d['reports'] if r['to'] and C.of_report(c, r) == o['id']), default=0)} for o in w['odd'][:5]] if c else [], 'can': ready, 'of': sum(g['of'] for g in out), 'proven': sum(g['proven'] for g in out), 'hint': hint(out, c)}


def said_times(d, c, i): return sum(r['to'] is not None and bool(c) and C.of_report(c, r) == i for r in d['reports'])


def is_done(w, i):
    """Whether it's done in the game that's being played now. After a new game that's nothing, whatever was done before."""
    p = w['facts'].get(i)
    if not p or 'at' not in p: return bool(p) and p['v'] == 'proven'
    at, row = p['at'], p['row']
    if isinstance(at, tuple): return at in w.get('flat', {}) and (was_off(w['flat'][at]) if row.get('off') else str(w['flat'][at]) == str(row['value']))
    z = w['bytes'][0]; return bool(z[at // 8] >> at % 8 & 1) if row['sort'] == 'bit' else z[at] == row['value']


def hint(groups, c):
    """The one thing that would teach it most, for whoever wants to know. Never a name, and never something that has to be done."""
    if not c: return ''
    want = [g for g in groups if not g['proven'] and g['kind'] in ('story', 'side', 'challenge', 'collect', 'number')]; weak = [g for g in groups if g['likely'] and not g['proven']]
    one = next((g for g in weak), None) or next((g for g in want if g['n']), None) or (max(want, key=lambda g: (g['of'], g['total'])) if want else None)
    if not one: return ''
    what = f'one more for “{one["label"]}”' if one['kind'] == 'number' else f'one {"more " if one["n"] else ""}{C.ONE[one["kind"]]}'
    return f'Most useful next, if you happen to: {what}, then a save.'


# ---------------------------------------------------------------- into the game's save map

def files_for(item, d):
    """(the first lines of the map for each file that's followed, {which one: its number})."""
    paths = []
    for n, w in enumerate(d['watch']):
        now = B.files_of(w)
        if now: paths.append((next(iter(now)), n, w))
    if not paths: raise ValueError('The saves aren’t there any more. Save in the game again.')
    main = B.main_of(item, d); paths.sort(key=lambda x: x[1] != main); paths = paths[:savekit.MOST_FILES]
    program = d.get('program') or next(iter(play.remembered(d['title'])), None)
    p = savekit.get(savekit.take([x[0] for x in paths], d['title'], str(B.right_program(d['title'], d['appid'], program)) if program else None)); out, which = [], {}
    for f, (_, n, w) in zip(p['files'], paths):
        if not f['spot']: raise ValueError('I need to know which program the game is, to say where its saves are. Press “Choose the game” first.')
        if not w['name'] and not f['known']: f['known'] = {'every': '*' + w['ext'], 'label': 'your saves', 'tell': ''}
        src = savekit.source(f)
        if not (d['saves'] and any((B.opened(item, s) or {}).get('level') for s in d['saves'][-3:])): src.pop('all', None)   # slots: the newest one is the game that's being played
        which[n] = len(out); out.append(src)
    return out, which, next(('/'.join(f['spot']['exe']) if isinstance(f['spot']['exe'], (list, tuple)) else f['spot']['exe'] for f in p['files'] if f['spot'] and f['spot'].get('exe')), None)


def value_of(v, off=False):
    n = play.number(v)
    if off or v is False: return {'values': [0, 0]}
    return {'is': [str(v)]} if n is None else {'values': [int(n), int(n)]}


def to_map(item, d=None):
    """Everything that was worked out, as a save map: the list with its places. What's only likely goes in as a guess, which never ticks."""
    d = d or B.need(item); c = C.load(item); w = work(item, d); files, which, exe = files_for(item, d); m = gamemap.blank(d['title']); m['exe'] = exe; m['sources'] = [{**f, 'read': {}} for f in files]; owner = {}
    for n in which:
        s = next((s for s in reversed(d['saves']) if s['w'] == n), None); o = B.opened(item, s) if s else None
        for at in (o or {'flat': {}})['flat']: owner.setdefault(at, which[n])
    main = which.get(B.main_of(item, d), 0); names = None; m['cites'] = (c or {}).get('cites') or []
    def entry(n, how, fmt=None):
        if fmt and m['sources'][n]['format'] != fmt:
            k = next((k for k, s in enumerate(m['sources']) if gamemap.same({**{x: y for x, y in s.items() if x != 'read'}}) == gamemap.same({**{x: y for x, y in m['sources'][n].items() if x != 'read'}, 'format': fmt, **({'all': True} if fmt == 'lines' else {}), **{}})), None)
            if k is None: new = {**{x: y for x, y in m['sources'][n].items() if x != 'read'}, 'format': fmt, 'read': {}}; (new.pop('unpack', None), new.update(all=True)) if fmt == 'lines' else None; m['sources'].append(new); k = len(m['sources']) - 1
            n = k
        read = m['sources'][n]['read']; name = next((k for k, v in read.items() if gamemap.same(v) == gamemap.same(how)), None)
        if name is None: name = f'p{len(read) + 1}'; read[name] = how
        return n, name
    def spot(at, row=None):
        if isinstance(at, tuple) and at and at[0] == 'level': n, name = entry(main, {'match': 'part'}, 'lines'); return [n, name, at[1]]
        if isinstance(at, tuple):
            n = owner.get(at, main)
            if m['sources'][n]['format'] == 'lines': n, name = entry(n, {'match': 'part'}); return [n, name, at[0]]
            n, name = entry(n, {'at': [], **(value_of(row['value'], row.get('off')) if row else {'values': [1, 2 ** 53]})}); return [n, name, list(at)]
        nonlocal names
        z, by, moves = w['bytes']
        if names is None:
            others = [x for x in list(by.values())[:-1] if x != z][-4:]; names = lineup.Names(z, [(x, lineup.Moves(lineup.line_up(z, x))) for x in others], len(z) if all(len(x) == len(z) and lineup.Moves(lineup.line_up(z, x)).still for x in others) else 0)
        bit = row['sort'] == 'bit'; way = names.reach(at // 8 if bit else at)
        if not way or not way[2]: return None
        how, key, _ = way; at_ = how.pop('at'); fixed = 'after' not in how
        if bit: n, name = entry(main, {**how, 'at': 0 if fixed else at_, 'bits': 1, 'step': 1} if not how.get('named') else {**how, 'at': at_, 'bits': 1}, 'bytes'); return [n, name, key if key and how.get('named') else (at if fixed else at % 8)]
        n, name = entry(main, {**how, 'at': 0 if fixed else at_, 'size': 1, 'step': 1, 'values': [row['value'], row['value']]}, 'bytes'); return [n, name, key if key and how.get('named') else at if fixed else 0]
    now = time.time(); book = {**(c['facts'] if c else {}), **w['extra']}
    for i, f in book.items():
        one = m['facts'][i] = {'name': f['name'], **({'safe': f['safe']} if f.get('safe') else {}), 'kind': f['kind'], 'places': [], **({'total': f['total']} if f.get('total') else {})}; p = w['facts'].get(i); q = w['counts'].get(i)
        if p: at = [spot(('level', p['later']))] if 'later' in p else [spot(p['at'], p['row'])]
        elif q and 'parts' not in q: at = [stat_spot(q['stat'], entry, which, main)] if 'stat' in q else [spot(q['at'])]
        else: at = []
        at = [x for x in at if x]
        if at and (p or q)['v'] == 'proven': one.update(places=at, sure='twice')
        elif at: one['maybe'] = [{'places': at, 'why': [{'by': 'row', 'at': now}]}]
        if q and 'parts' in q and (q['v'] == 'proven' or q.get('seen')):
            slug = i.split('/')[-1][:50]
            for n, at_ in enumerate((q['parts'] if q['v'] == 'proven' else q['seen'])[:MOST_PARTS], 1):
                if (x := spot(at_, q['row'])): m['facts'][f'collect/parts-{slug}/{n:04}'] = {'name': f'{f["name"]}, {n}', 'kind': 'collect', 'places': [x], 'sure': 'twice'}
    m['sources'] = m['sources'][:12]; return gamemap.check(m)


def stat_spot(p, entry, which, main):
    n = which.get(int(p['file']), main) if str(p['file']).isdigit() else main
    if p['by'] == 'name': n, name = entry(n, {'at': [], 'values': [1, 2 ** 53]}); return [n, name, list(p['at'])]
    how = {'at': p['at'], 'size': p['size'], 'values': [1, 2 ** 53 if p['size'] > 4 else 2 ** 32 - 1]}
    if p['code'][0] == '>': how['big'] = True
    if p['code'][1] in 'fd': how['float'] = True
    if p['by'] == 'end': how['end'] = True
    if p['by'] == 'after': how['after'] = p['mark'].decode('ascii')
    if p['by'] == 'code': how['bytes'] = p['mark'].hex()
    if p.get('sum', 1) > 1: how['sum'] = p['sum']
    n, name = entry(n, how, 'bytes'); return [n, name, 0]


def parts_of(m, i):
    """The switches that make up a count, in a map."""
    slug = i.split('/')[-1][:50]; return [k for k in m['facts'] if k.startswith(f'collect/parts-{slug}/')]
