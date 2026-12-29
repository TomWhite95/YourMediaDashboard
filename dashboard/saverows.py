"""Which place in a save stands for which tick, going by the list that several ticks point into.

A game keeps things of one kind in a list, the same distance apart. One tick on its own has many places it could stand for. Several
that all point into one list, at the same spot in every row, hardly do that by chance. Places that always change together, at the same
distances, count as one thing: four of them agreeing is a stronger clue than one.

A wrong answer is worse than none, so everything here is about what could look like an answer and isn't one:
  - something the save knows nothing about, ticked while something else in the save changed;
  - a list of what can be done next, which changes at the same moments as the list of what has been done;
  - a list that only fills up in the order things were done.
"""
import math

NEAR = 256  # the longest row that's looked for
RARE = math.log(1e-4)


def home_of(p): return (p['file'], (p['read'] or {}).get('after'), p.get('key'))
def spot(p): return p['at']


def lists(sets, shortest=4):
    """sets: {tick: {spot: place}} within one part of a file. Gives [(chance, step, {tick: spot})]: rows of one length that many of them fit in."""
    sets = {t: ps for t, ps in sets.items() if ps}; out = []
    if len(sets) < 3: return out
    for step in range(shortest, NEAR + 1):
        left = {}
        for t, ps in sets.items():
            for at in ps: left.setdefault(at % step, {}).setdefault(t, []).append(at)
        for hits in left.values():
            once = {t: at[0] for t, at in hits.items() if len(at) == 1 and not sets[t][at[0]].get('shared')}
            if len(once) < 3 or len(once) < .6 * (len(sets) - sum(any(sets[t][x].get('shared') for x in at) for t, at in hits.items())): continue
            spread = max(once.values()) - min(once.values())
            if spread > step * 5000 or spread == 0: continue
            chance = sum(math.log(max(1e-9, 1 - (1 - 1 / step) ** len(sets[t]))) for t in list(once)[1:]) + math.log(step * 256)  # so many steps and places were tried
            if chance < RARE: out.append((chance, step, once))
    return sorted(out, key=lambda x: (x[0], x[1]))


def pairs(sets):
    """Distances that turn up again and again between two places of one tick: {distance: {tick: {the first of the two: its place}}}."""
    far = {}
    for t, ps in sets.items():
        at = sorted(ps)
        for i, x in enumerate(at):
            for y in at[i + 1:]:
                if y - x >= NEAR: break
                far.setdefault(y - x, {}).setdefault(t, {})[x] = ps[x]
    return {d: hits for d, hits in sorted(far.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:60] if len(hits) >= 3}


def families(sets, whole_file=False):
    """Every list that fits in one part of a file: (chance, step, where a row begins, distances, whether it needs each tick to stand out). In a
    whole file, only those where several places change together in each row: one alone would drown in the rest."""
    out = []
    if not whole_file: return [(chance, step, next(iter(once.values())), [0]) for chance, step, once in lists(sets)[:12]]
    for d, hits in pairs(sets).items():
        for chance, step, once in lists(hits, max(4, d // 2))[:3]:
            near = {}
            for t, at in once.items():
                for y in sets[t]:
                    if abs(y - at) < step: near[y - at] = near.get(y - at, 0) + 1
            offs = sorted(o for o, n in near.items() if n >= .8 * len(once)); first = next(iter(once.values()))
            if len(offs) < 2: continue
            whole = {at for ps in sets.values() for at in ps if all(at + o in ps for o in offs)}
            for n in (3, 2):  # rows can be a half or a third as long as they seem, when it so happens that only every second one is done
                if step % n == 0 and step // n > offs[-1] - offs[0] and sum((at - first) % (step // n) == 0 for at in whole) > sum((at - first) % step == 0 for at in whole): step //= n; break
            out.append((chance - 5 * len(once), step, first, offs))
    return sorted(out, key=lambda f: f[:2])


def settle(ticks, info, step, first, offs, low, high):
    """Which row of a list is whose: ({tick: its rows}, {tick: the one that must be it}, rows that are nobody's).

    A tick comes just after the game saved, or just before it will. What somebody does is the same nearly every time, and shows where only one
    row fits. After that, only that side counts. A row that two ticks could have stays open."""
    rows = {t: {at for at in ps if low <= at <= high and (at - first) % step == 0 and all(at + o in ps for o in offs)} for t, ps in ticks.items()}
    known = {next((at for at in rows[t] if any(ps[at + o].get('anchor') for o in offs)), None): t for t, ps in ticks.items()}; known.pop(None, None)
    rows = {t: {at for at in ats if known.get(at, t) == t and (at in known or t not in known.values())} for t, ats in rows.items()}
    every = set().union(*rows.values()) if rows else set(); owners = lambda rows: {at: sum(at in ats for ats in rows.values()) for at in every}; many = owners(rows)
    side = lambda t, at: (ticks[t][at].get('when') or 0) > info[t][0] + 2; way = {}
    for t, ats in rows.items():
        if len(ats) == 1 and many[next(iter(ats))] == 1 and t in info: way.setdefault(info[t][1], []).append(side(t, next(iter(ats))))
    habit = {by: later for by, seen in way.items() for later in (True, False) if seen.count(later) >= 3 and seen.count(later) >= .9 * len(seen)}
    mine = {t: {at for at in ats if at in known or t not in info or info[t][1] not in habit or side(t, at) == habit[info[t][1]]} for t, ats in rows.items()}; many = owners(mine)
    return mine, {t: next(iter(ats)) for t, ats in mine.items() if len(ats) == 1 and many[next(iter(ats))] == 1}, {at for at in every if not many[at]}


def earlier(a, b, step, when):
    """Whether what's at spot a of a row always comes before what's at spot b of that row. Where a row begins isn't known, so both ways are tried. 1: before. -1: after. 0: can't be said."""
    first = {}
    for at, t in when.items(): first.setdefault(at % step, {})[at] = t
    A, B, said = first.get(a % step, {}), first.get(b % step, {}), set()
    for rel in {(b - a) % step, (b - a) % step - step}:
        both = [(t, B[at + rel]) for at, t in A.items() if at + rel in B]; less = sum(x < y for x, y in both); more = sum(x > y for x, y in both)
        if less >= 4 and not more: said.add(1)
        if more >= 4 and not less: said.add(-1)
    return said.pop() if len(said) == 1 else 0


def alike(a, b):
    """Whether two lists say the same thing: the same rows, or always equally far from each other."""
    both = [t for t in a['picks'] if t in b['picks']]
    if len(both) < 3: return None if not both else False
    return len({round(b['picks'][t] / b['step'] - a['picks'][t] / a['step'], 6) for t in both}) == 1 or (a['home'][0] == b['home'][0] and all({a['picks'][t] + o for o in a['offs']} & {b['picks'][t] + o for o in b['offs']} for t in both))


def rows_of(sets, loose=(), saves=0, asked=None, kinds=None, info=None):
    """({tick: its place}, the ticks that are left open on purpose).

    sets: {tick: [places that look like a switch]}, each with 'when' it changed. loose: places like that which changed while nothing was ticked.
    asked: the ticks to answer for. The others only help to find the list. kinds: {tick: what kind of thing it is}. info: {tick: (when, by what)}.
    """
    info = info or {}; homes, spare, when, found = {}, {}, {}, []
    for t, ps in sets.items():
        for p in ps:
            for h in (home_of(p), (p['file'],)) if p.get('read') else (): homes.setdefault(h, {}).setdefault(t, {})[spot(p)] = p; when.setdefault(h, {}).setdefault(spot(p), p.get('when') or 0)
    for p in loose:
        for h in (home_of(p), (p['file'],)) if p.get('read') else (): spare.setdefault(h, {})[spot(p)] = p; when.setdefault(h, {}).setdefault(spot(p), p.get('when') or 0)

    def sides(ticks):
        """Everything around a tick, only what came before it, and only what came after."""
        for side in (None, False, True) if info else (None,):
            some = {t: {at: p for at, p in ps.items() if side is None or p.get('anchor') or t not in info or ((p.get('when') or 0) > info[t][0] + 2) == side} for t, ps in ticks.items()}; many = {}
            for ps in some.values():
                for at in ps: many[at] = many.get(at, 0) + 1
            yield {t: {at: {**p, 'shared': many[at] > 1 and not p.get('anchor')} for at, p in ps.items()} for t, ps in some.items()}

    for home, ticks in sorted(homes.items(), key=lambda kv: (len(kv[0]), str(kv[0]))):
        kept = [f for f in found if f['home'][0] == home[0]]; had = len(kept); seen = set(); wide = len(home) == 1
        for chance, step, first, offs in sorted((f for some in sides(ticks) for f in families(some, wide)), key=lambda f: f[:2]):
            if (step, first % step, *offs) in seen: continue
            seen.add((step, first % step, *offs)); span = [at for ps in ticks.values() for at in ps if (at - first) % step == 0 and all(at + o in ps for o in offs)]
            if wide: low, high = -1, 1 << 62
            else: ats = sorted(span); cut = len(ats) // 8; ats = ats[cut:len(ats) - cut] or ats; low, high = min(ats) - max(2 * step, (max(ats) - min(ats)) // 2), max(ats) + max(2 * step, (max(ats) - min(ats)) // 2)  # one byte that happens to fit, far away, isn't the list
            rows, picks, nobody = settle(ticks, info, step, first, offs, low, high)
            if len(picks) < 3: continue
            if wide:
                stray = (sum(all(at + o in ps for o in offs) and (at - first) % step != 0 for ps in ticks.values() for at in ps) + 1) / (len(ticks) + 1) / step  # how often such a thing would be in this list for no reason
                if stray * (len(ticks) - len(picks) + 1) > .1: continue
                sure = set(picks)
            else:
                # Something that isn't in the save at all can still have a byte that happens to fit the list, so each one has to stand out by itself as well.
                parts = [step // n for n in (2, 3) if step % n == 0 and step // n >= 8]
                sure = {t for t, at in picks.items() if (len(ticks[t]) <= .03 * step or ticks[t][at].get('top')) and all(sum((x - at) % d == 0 for x in ticks[t]) == 1 for d in parts)}
            f = {'home': home, 'chance': chance, 'step': step, 'first': first, 'offs': offs, 'picks': picks, 'sure': sure, 'rows': rows, 'nobody': nobody, 'low': low, 'high': high}
            if any(alike(g, f) for g in kept): continue  # the same list, said another way
            kept.append(f)
        found += kept[had:]
    # What opens up when something is done changes at the same moments. In a row that has both, being done is what comes last.
    out = set()
    for i, a in enumerate(found):
        for j, b in enumerate(found[:i]):
            if (same := alike(a, b)) is None: continue
            if same: out.add(i); continue
            order = earlier(a['first'], b['first'], a['step'], when[(a['home'][0],)]) if (a['home'][0], a['step']) == (b['home'][0], b['step']) else 0
            out |= {i} if order == 1 else {j} if order == -1 else {i, j}
    left = {t for i in out for t in found[i]['picks']}; answer = {}
    for i, f in enumerate(found):
        if i in out: continue
        ticks, step, home, first, offs, picks = homes[f['home']], f['step'], f['home'], f['first'], f['offs'], f['picks']
        done = sorted(picks, key=lambda t: ticks[t][picks[t]].get('when') or 0); order = [picks[t] for t in done]
        if len(order) > 3 and all(y - x == step for x, y in zip(order, order[1:])) and len({str(ticks[t][picks[t]]['now']) for t in done}) > 1: left |= set(done); continue  # a diary, not a checklist
        # Rows that changed while nothing was ticked. If there are many, one of them may have changed just when something else was ticked.
        near = [at for at in spare.get(home, {}) if f['low'] <= at <= f['high']]
        if len(offs) > 1: idle = sum((at - first) % step == 0 and all(at + o in spare[home] for o in offs) for at in near)
        else: idle = sum((at - first) % step == 0 for at in near); idle -= (len(near) - idle) / (step - 1)
        group = {}
        for t, ats in f['rows'].items():  # more rows than ticks in one go: the rest had no tick
            whole = set().union({t}, *(g for u, g in group.items() if f['rows'][u] & ats))
            for u in whole: group[u] = whole
        idle += len(f['nobody']) + sum(max(0, len(set().union(*(f['rows'][u] for u in g))) - len(g)) for g in {id(g): g for g in group.values()}.values())
        # A kind that's hardly ever in this list isn't kept there, so the odd one that seems to be is there by chance.
        kind = (kinds or {}).get; all_, in_ = {}, {}
        for t in sets: all_[kind(t)] = all_.get(kind(t), 0) + 1; in_[kind(t)] = in_.get(kind(t), 0) + bool(f['rows'].get(t))
        odd = {k for k in all_ if in_[k] < 3 or in_[k] < .6 * all_[k]}
        others = sum(not f['rows'].get(t) for t in sets if kind(t) not in odd and (asked is None or t in asked))  # what this list knows nothing about, though it could have
        if (idle + 1) * others > (.04 if idle >= 1 else .2) * max(saves, 1): left |= set(done); continue
        def why_not(o):
            late = sum(earlier(first + o, first + x, step, when[(home[0],)]) == 1 for x in offs if x != o); known = sum(bool(ticks[t].get(at + o, {}).get('anchor')) for t, at in picks.items())
            return late > 0, -known, sum((at - first - o) % step == 0 for at in near), o
        o = min(offs, key=why_not)
        left |= {t for t in f['sure'] if kind(t) in odd}
        for t in f['sure']:
            if kind(t) not in odd: answer.setdefault(t, {**ticks[t][picks[t] + o], 'agree': len(offs)})
    return answer, left - set(answer)
