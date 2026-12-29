"""Laying two copies of a save next to each other, when things have moved in between.

Many games write their save anew each time. One thing more in a list, and everything after it moves up. Byte 4889 is then
something else than it was. So two copies are lined up by the pieces that are the same in both, the way a proofreader would,
and a place is said as "so far after this marker": a piece of the file that stays, such as the name of a part.

Only compares bytes. Nothing here opens a file.
"""
import bisect, re
from itertools import accumulate
from operator import eq

TOO_BIG = 16 * 1024 * 1024  # above this only files that keep their length are compared
NAME = re.compile(rb'[A-Za-z_][A-Za-z0-9_]{3,40}')
PART = re.compile(rb'[A-Z]{4,}')  # what programs call the parts of a file: a number in front of it can look like one more letter
WORD = re.compile(rb'[A-Z]{4,}[0-9]*|[A-Za-z][a-z]{3,}\w*|[A-Za-z]+_\w{3,}')


def shared(a, b, k, step):
    """[(place in a, place in b)] of pieces that are in both exactly once, in the same order in both."""
    mine, twice = {}, set()
    for p in range(0, len(a) - k + 1, step):
        c = a[p:p + k]
        if c in mine: twice.add(c)
        elif len(set(c)) > 4: mine[c] = p
    for c in twice: mine.pop(c, None)
    found = {}
    for j in [j for j in range(len(b) - k + 1) if b[j:j + k] in mine]: c = b[j:j + k]; found[c] = -1 if c in found else j
    pairs = sorted((mine[c], j) for c, j in found.items() if j >= 0); ends, last, before = [], [], []
    for n, (_, j) in enumerate(pairs):  # the longest row in which both go up
        at = bisect.bisect_left(ends, j); before.append(last[at - 1] if at else None)
        if at == len(ends): ends.append(j); last.append(n)
        else: ends[at] = j; last[at] = n
    out, n = [], last[-1] if last else None
    while n is not None: out.append(pairs[n]); n = before[n]
    return out[::-1]


def split(a, b):
    """How many bytes at the start of two unlike pieces belong together; the rest of the shorter one belongs at the end."""
    m = min(len(a), len(b))
    if not m: return 0, 0
    front = [0, *accumulate(map(eq, a[:m], b[:m]))]; back = [0, *accumulate(map(eq, a[::-1][:m], b[::-1][:m]))]
    best = max(range(m, -1, -1), key=lambda t: front[t] + back[m - t]); return best, front[best] + back[m - best]


def line_up(a, b):
    """[(from in a, from in b, how long)]: the stretches that belong together. What isn't in one was added, taken out or rewritten."""
    if a == b: return [(0, 0, len(a))] if a else []
    if max(len(a), len(b)) > TOO_BIG: return [(0, 0, len(a))] if len(a) == len(b) else []
    small = max(len(a), len(b)) < 4096; k = 8 if small else 16
    if len(a) == len(b) and sum(map(eq, a, b)) > .97 * len(a): return [(0, 0, len(a))]
    points = shared(a, b, k, max(1, len(a) // 32768)); rows = []
    for i, j in points:
        if rows and rows[-1][2] == j - i: rows[-1][1] = i + k; rows[-1][3] += 1
        else: rows.append([i, i + k, j - i, 1])
    # One lone piece that disagrees with what's on both sides of it is chance.
    keep = [r for n, r in enumerate(rows) if r[3] > 1 or small or not (0 < n < len(rows) - 1 and rows[n - 1][2] == rows[n + 1][2])]
    whole = [[0, 0, 0, 0], *keep, [len(a), len(a), len(b) - len(a), 0]]; out = []
    def add(i, j, n):
        if n <= 0: return
        if out and out[-1][0] + out[-1][2] == i and out[-1][1] + out[-1][2] == j: out[-1][2] += n
        else: out.append([i, j, n])
    for left, right in zip(whole, whole[1:]):
        add(left[0], left[0] + left[2], left[1] - left[0]); i, i2, j, j2 = left[1], right[0], left[1] + left[2], right[0] + right[2]
        if i2 < i or j2 < j: continue  # they overlap by a few bytes: the later one goes on from there
        x, y = a[i:i2], b[j:j2]; m = min(len(x), len(y)); first, same = split(x, y) if len(x) != len(y) else (m, sum(map(eq, x, y)))
        if m > 64 and same < .5 * m: continue  # written anew altogether
        add(i, j, first); add(i2 - (m - first), j2 - (m - first), m - first)
    clean = []
    for i, j, n in out:  # never the same byte twice
        if clean: over = max(clean[-1][0] + clean[-1][2] - i, clean[-1][1] + clean[-1][2] - j, 0); i, j, n = i + over, j + over, n - over
        if n > 0: clean.append([i, j, n])
    return [tuple(x) for x in clean]


def runs(a, b, blocks):
    """[(from in b, how long, from in a)] of what differs inside the stretches that belong together."""
    out = []
    def add(i, j, n):
        if n <= 64:
            t = 0
            while t < n:
                if a[i + t] == b[j + t]: t += 1; continue
                e = t
                while e < n and a[i + e] != b[j + e]: e += 1
                if out and out[-1][0] + out[-1][1] == j + t and out[-1][2] + out[-1][1] == i + t: out[-1][1] += e - t
                else: out.append([j + t, e - t, i + t])
                t = e
            return
        size = 64 if n <= 4096 else 4096
        for t in range(0, n, size):
            m = min(size, n - t)
            if a[i + t:i + t + m] != b[j + t:j + t + m]: add(i + t, j + t, m)
    for i, j, n in blocks: add(i, j, n)
    return [tuple(x) for x in out]


def fresh(b, blocks):
    """[(from in b, how long)] of what wasn't in the old copy in any form."""
    out, at = [], 0
    for _, j, n in blocks:
        if j > at: out.append((at, j - at))
        at = j + n
    return out + ([(at, len(b) - at)] if at < len(b) else [])


class Moves:
    """Where a place in the old copy is in the new one."""
    def __init__(self, blocks): self.blocks, self.starts = blocks, [b[0] for b in blocks]; self.still = all(i == j for i, j, _ in blocks)
    def to(self, at, n=1):
        k = bisect.bisect_right(self.starts, at) - 1
        if k < 0: return None
        i, j, m = self.blocks[k]; return at - i + j if at + n <= i + m else None


def alike(a, b, blocks):
    """How much of the new copy was in the old one, from 0 to 1."""
    return (sum(n for _, _, n in blocks) - sum(n for _, n, _ in runs(a, b, blocks))) / max(1, len(b))


# ---------------------------------------------------------------- saying where a place is

def markers(b, others=()):
    """[(place, text)] of names that are in every copy the same number of times: the ones worth counting from."""
    def seen(x):
        out = {}
        for m in NAME.finditer(x):
            part = PART.search(m.group()); name, at = (part.group(), m.start() + part.start()) if part and not WORD.fullmatch(m.group()) else (m.group(), m.start())
            if len(name) > 4 and x[at + len(name):at + len(name) + 3] == b'\0\0\0' and name.isupper(): name = name[:-1]  # a number comes next, and its first byte looks like a letter for now
            out.setdefault(name, []).append(at)
        return out
    here = seen(b); others = [seen(x) for x in others]; good = {name: spots for name, spots in here.items() if len(spots) <= 200 and all(len(x.get(name, ())) == len(spots) for x in others)}
    solid = {name: spots for name, spots in good.items() if WORD.fullmatch(name)}  # the rest is letters by chance, and only used when there's nothing better
    return sorted((at, name) for name, spots in (solid or good).items() for at in spots)


def after(b, name, key=None):
    """Where the text ends that a map counts from: the first one of this name, or from there on the first one of key."""
    at = b.find(name.encode())
    if at >= 0 and key: at += len(name.encode()); at = b.find(key.encode(), at)
    return None if at < 0 else at + len((key or name).encode())


def follow(b, way, key):
    """The place such a way leads to in this copy, or None."""
    start = after(b, way['after'], key) if 'after' in way else 0
    return start + way['at'] if start is not None and 0 <= start + way['at'] < len(b) else None


class Names:
    """Says where places are in one copy, in the way a map does: (entry for "read", the name it goes on to or None).

    fixed: up to here nothing has ever moved, so counting from the start of the file is right. others: [(another copy, Moves
    from this one to that)], where the same way has to lead to the same thing.
    """
    def __init__(self, b, others=(), fixed=0): self.b, self.others, self.fixed, self.marks = b, others, fixed, markers(b, [x for x, _ in others]); self.routes, self.ends = {}, {}

    def route(self, n):
        """How a map gets to this name: (first name, second or None). It can only find the first of a name, or the first after another."""
        spot, name = self.marks[n]
        if self.b.find(name) == spot: return name.decode(), None
        last = self.b.rfind(name, 0, spot); m = n - 1; steps = 0
        while m >= 0 and self.marks[m][0] >= last and steps < 400:
            first, other = self.marks[m]; m -= 1; steps += 1
            if self.b.find(other) == first and self.b.find(name, first + len(other)) == spot: return other.decode(), name.decode()
        return None

    def reach(self, at, named=False):
        """(entry, second name, whether it held in every copy), or None when there's no name to count from."""
        if at < self.fixed and not named: return {'at': at}, None, True  # named: from a name all the same, for a map that has to go on working when the file grows
        n = bisect.bisect_right(self.marks, (at, b'\xff')) - 1; tried, first = set(), None
        while n >= 0 and len(tried) < 8 and at - self.marks[n][0] < 1 << 20:
            spot, name = self.marks[n]; n -= 1
            if spot + len(name) > at or name in tried: continue
            tried.add(name)
            if n + 1 not in self.routes:
                self.routes[n + 1] = got = self.route(n + 1)
                if got: self.ends[got] = [after(x, *got) for x, _ in self.others]
            got = self.routes[n + 1]
            if not got: continue
            way = {**({'named': True} if got[1] else {}), 'after': got[0], 'at': at - spot - len(name)}; first = first or (way, got[1], False)
            if all((there := moves.to(at)) is None or end is not None and end + way['at'] == there for (_, moves), end in zip(self.others, self.ends[got])): return way, got[1], True
        return first


def told(got, at):
    """The same in words."""
    way, key, sure = got or (None, None, False)
    if way is None: return f'byte {at} (it moves, and there is no name near it to count from)'
    if 'after' not in way: return f'byte {way["at"]}'
    return (f'after "{way["after"]}", ' + (f'then after "{key}", ' if key else '')) + f'{way["at"]:+d}' + ('' if sure else ' (not in the same place every time)')
