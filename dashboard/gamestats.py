"""Where a save keeps a number that the game shows on its screen.

Somebody types what they read there after a save, such as 143. Every place in that save that says 143 could be it. After the next save it says
150, and only the places that said 143 before and say 150 now are left. Two or three times is mostly enough. It works for any game and needs no names.

`also` are other saves of the same game: what a place is counted from has to be in those too.

Nothing here knows about games or files: it gets the bytes, or the names with their values, and the numbers.
"""
import bisect, math, re, struct

# How a whole number can be written. The commonest first, which is also what a place is called when more than one fits.
WHOLE = (('u32', 4, '<I'), ('u16', 2, '<H'), ('u8', 1, '<B'), ('f32', 4, '<f'), ('f64', 8, '<d'), ('b32', 4, '>I'), ('b16', 2, '>H'))
MANY = 60000      # more places than this says nothing: the number is too common
WHY = {'sec': 'in seconds', 'min': 'in minutes', 'ms': 'in thousandths of a second', 'x10': 'times 10', 'x100': 'times 100', 'x1000': 'times 1,000', 'share': 'as a part of 1'}


def meanings(text):
    """What a number on a screen can be in a save: {'plain': (lowest, highest), 'x1000': …}. '12.4' can be 12,400 metres, and '1:05:00' 3,900 seconds."""
    t = re.sub(r'[\s\u00a0_]', '', str(text)).strip('£$€¥+').replace('−', '-')
    m = re.fullmatch(r'(\d{1,5}):([0-5]?\d)(?::([0-5]?\d))?', t)
    if m:
        a, b, c = int(m[1]), int(m[2]), m[3]
        if c is not None: s = a * 3600 + b * 60 + int(c); return {'sec': (s, s + .999), 'ms': (s * 1000, s * 1000 + 999)}
        return {'sec': (a * 60 + b, a * 60 + b + .999), 'min': (a * 60 + b, a * 60 + b + .999), 'sec ': (a * 3600 + b * 60, a * 3600 + b * 60 + 59.999), 'ms': ((a * 60 + b) * 1000, (a * 60 + b) * 1000 + 999)}
    share = t.endswith('%'); t = re.sub(r'(%|km/h|mph|km|mi|kg|m|s|h)$', '', t, flags=re.I)
    if re.fullmatch(r'\d{1,3}(?:[,.\'’]\d{3})+', t) and not re.fullmatch(r'0[.,]\d{3}', t): t = re.sub(r"[,.'’]", '', t)   # 12,450 is twelve thousand
    t = t.replace(',', '.')
    if not re.fullmatch(r'\d{1,15}(?:\.\d{1,4})?', t): raise ValueError('Type a number the way the game shows it, such as 143 or 12,450.')
    v = float(t); places = len(t.split('.')[1]) if '.' in t else 0
    if share: return {'plain': (v, v) if not places else (v - 10 ** -places, v + 10 ** -places), 'share': ((v - 1) / 100, (v + 1) / 100)}
    if not places: return {'plain': (v, v), 'x100': (v * 100, v * 100 + 99), 'x1000': (v * 1000, v * 1000 + 999)}
    e = 10 ** -places; return {'plain': (v - e, v + e), **{k: (round((v - e) * n, 3), round((v + e) * n, 3)) for k, n in (('x10', 10), ('x100', 100), ('x1000', 1000))}}


def shown(text): return next(iter(meanings(text).values()))[0]


def spans(lo, hi, size):
    """The numbers from lo to hi as rows of bytes, the biggest part first: [[(from, to), …], …]. Three or four rows cover any range."""
    a, b = lo.to_bytes(size, 'big'), hi.to_bytes(size, 'big'); n = next((k for k in range(size) if a[k] != b[k]), size); front = [(x, x) for x in a[:n]]
    if n == size: return [front]
    if n == size - 1: return [front + [(a[n], b[n])]]
    out = []; rest = [(0, 255)] * (size - n - 1)
    if any(a[n + 1:]): out += spans(lo, int.from_bytes(a[:n + 1] + b'\xff' * (size - n - 1), 'big'), size); first = a[n] + 1
    else: first = a[n]
    if any(x != 255 for x in b[n + 1:]): out += spans(int.from_bytes(b[:n + 1] + bytes(size - n - 1), 'big'), hi, size); last = b[n] - 1
    else: last = b[n]
    if first <= last: out.append(front + [(first, last)] + rest)
    return out


def places(b, low, high, form, size, code):
    """Every place in these bytes that holds a number from low to high, written one way. None when there are too many to say anything."""
    top = {'B': 255, 'H': 65535, 'I': 2 ** 32 - 1}.get(code[1])
    if top is not None: lo, hi = max(0, math.ceil(low)), min(top, math.floor(high))
    else:   # numbers with a point in them, above 0, stand in the same order as the bytes they're made of
        kind = '>' + code[1]; read = lambda v: int.from_bytes(struct.pack(kind, v), 'big'); lo, hi = read(max(0., low)), read(max(0., high))
    if lo > hi: return []
    one = lambda x: re.escape(bytes([x[0]])) if x[0] == x[1] else b'[\\x%02x-\\x%02x]' % x if x != (0, 255) else b'.'
    rows = [r if code[0] == '>' else r[::-1] for r in spans(lo, hi, size)]; out = []
    if lo == hi:
        key = bytes(x for x, _ in rows[0]); at = b.find(key)
        while at >= 0:
            out.append(at)
            if len(out) > MANY: return None
            at = b.find(key, at + 1)
        return out
    slow = []
    for r in rows:   # the bytes that are always the same are looked for first, which is far quicker
        same = [i for i, x in enumerate(r) if x[0] == x[1]]; key = bytes(r[i][0] for i in same)
        if not any(key): slow.append(r); continue
        at = b.find(key); first = same[0]
        while at >= 0:
            p = at - first
            if 0 <= p <= len(b) - size and all(x[0] <= b[p + i] <= x[1] for i, x in enumerate(r)):
                out.append(p)
                if len(out) > MANY: return None
            at = b.find(key, at + 1)
    if not slow: return sorted(out)
    rows = slow
    for m in re.finditer(b'(?=' + b'|'.join(b''.join(map(one, r)) for r in rows) + b')', b, re.S):
        out.append(m.start())
        if len(out) > MANY: return None
    return sorted(out)


class Marks:
    """Text in a file that is there only once, to count from. A place after a name stays right when something in front of it grows."""
    def __init__(self, b):
        found = {}
        for m in re.finditer(rb'[A-Za-z_][A-Za-z0-9_.]{4,60}', b): found.setdefault(m.group(), []).append(m.end())
        self.b, self.at = b, {k: v[0] for k, v in found.items() if len(v) == 1}; self.ends = sorted((v, k) for k, v in self.at.items())
    def before(self, at):
        i = bisect.bisect_right(self.ends, (at, b'\xff')) - 1
        if i < 0 or at - self.ends[i][0] > 63: return None
        end, mark = self.ends[i]; return (mark, at - end) if self.b.find(mark) == end - len(mark) else None   # a guide looks for the first one


def marks_of(f):
    if 'found' not in f: f['found'] = Marks(f['bytes'])
    return f['found']


def value(b, at, size, code):
    if not 0 <= at <= len(b) - size: return None
    v, = struct.unpack_from(code, b, at); return v if v == v else None


def only(f, mark):
    """Where some bytes are, when they're there exactly once. -1 otherwise."""
    kept = f.setdefault('once', {})
    if mark not in kept:
        at = f['bytes'].find(mark); kept[mark] = at if at >= 0 and f['bytes'].find(mark, at + 1) < 0 else -1
    return kept[mark]


def near(b, at, files, name):
    """Bytes close to a place that every one of these files has exactly once. A block of numbers can slide along when something is added in front of it, and those slide with it."""
    out = []
    for size, kinds, step in ((8, 6, 4), (16, 7, 4), (32, 4, 8), (48, 3, 8)):   # a code of the game's own first, then a longer row that says less
        for far in range(size, 720, step):
            for start in (at - far, at + far - size + 4):
                if not 0 <= start <= len(b) - size: continue
                mark = b[start:start + size]
                if len(set(mark)) < kinds or mark.count(0) > size * 3 // 4: continue
                if all(only(f[name], mark) >= 0 for f in files if name in f and f[name]['bytes']): out.append((mark, at - start - size))
                if len(out) > 5: return out
    return out


def drift(f, g):
    """How far each part of one file has slid in another: [(place, by how much)], one for every 512 bytes that has something to go by. Worked out once for two files."""
    kept = f.setdefault('drift', {}); key = id(g['bytes'])
    if key not in kept:
        out, b = [], f['bytes']
        for at in range(0, len(b) - 12, 512):
            for start in (at, at + 100, at + 212, at + 340):
                mark = b[start:start + 12]
                if len(set(mark)) < 6: continue
                p = only(f, mark)
                if p < 0: continue
                q = only(g, mark)
                if q >= 0: out.append((p, q - p)); break
        kept[key] = out
    return kept[key]


def slides(f, g, at):
    """What a place in one file can be in another, by the parts around it."""
    d = drift(f, g); i = bisect.bisect(d, (at, 1 << 40)); return {at + d[j][1] for j in range(max(0, i - 3), min(len(d), i + 3))}


def rows_of(b, total, size, code):
    """Every unbroken row of 2 to 12 counters that add up to a number: [(place, how many)]. Rows don't start or end with a 0."""
    out = []
    for shift in range(size):
        part = b[shift:]; part = part[:len(part) // size * size]; total_, seen, last = 0, {}, -1; seen[0] = [0]; v_ = [x for x, in struct.iter_unpack(code, part)]
        for i, v in enumerate(v_):
            if v > total: total_, seen = 0, {0: [i + 1]}; continue
            total_ += v
            if v:
                for start in reversed(seen.get(total_ - total, ())):
                    n = i + 1 - start
                    if n > 12: break
                    if n > 1 and v_[start]: out.append((shift + start * size, n))
                    if len(out) > 4000: return None
                seen.setdefault(total_, []).append(i + 1)
    return out


def spot(f, c):
    """Where a candidate is in this file."""
    if c['by'] == 'start': return c['at']
    if c['by'] == 'end': return len(f['bytes']) + c['at']
    if c['by'] == 'code':
        at = only(f, c['mark']); return at + len(c['mark']) + c['at'] if at >= 0 else -1
    at = marks_of(f).at.get(c['mark']); return at + c['at'] if at is not None else -1


def fits(v, r): return v is not None and r[0] <= v <= r[1]


def of(files, c):
    """What a place says in a set of files, or None."""
    f = files.get(c['file'])
    if not f: return None
    if c['by'] == 'name': v = f['flat'].get(c['at']); return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    if not f['bytes']: return None
    at = spot(f, c)
    if c.get('sum', 1) < 2: return value(f['bytes'], at, c['size'], c['code'])
    row = [value(f['bytes'], at + i * c['size'], c['size'], c['code']) for i in range(c['sum'])]; return None if at < 0 or None in row else sum(row)


def search(seen, also=(), deep=True):
    """seen: [(files, text)] for one number, the oldest first, with files {name: {'flat', 'bytes'}}. The places that fit every time, and whether it was too common to say."""
    ways = [meanings(t) for _, t in seen]; shared = [k for k in ways[0] if all(k in w for w in ways)]; common = False; left = {}
    for k in shared:
        if k != 'plain' and left: break   # as it's shown comes first. Only when that's nowhere, another unit
        main = max(range(len(seen)), key=lambda i: ways[i][k][0]); files, _ = seen[main]; low, high = ways[main][k]
        for name, f in files.items():
            for at, v in f['flat'].items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high:
                    c = {'file': name, 'by': 'name', 'at': at, 'unit': k}
                    if all(fits(of(fs, c), w[k]) for (fs, _), w in zip(seen, ways)): left[(name, at)] = c
            b = f['bytes']
            if not b: continue
            for form, size, code in WHOLE:
                if k != 'plain' and form in ('u8', 'b16', 'b32'): continue
                # every file's own places first: what they have in common is found at once, however big the save is
                every = [None] * len(seen); gone = False
                for i in sorted(range(len(seen)), key=lambda i: -ways[i][k][0]):   # the biggest number is in the fewest places
                    fs = seen[i][0]; every[i] = places(fs[name]['bytes'], *ways[i][k], form, size, code) if name in fs and fs[name]['bytes'] else []
                    if every[i] == []: gone = True; break
                if gone: continue
                known = [i for i, x in enumerate(every) if x is not None]
                if not known: common = True; continue
                few = min(known, key=lambda i: len(every[i])); size_ = lambda i: len(seen[i][0][name]['bytes']); sets = {}
                for by, back in (('start', lambda i: 0), ('end', size_)): sets[by] = set.intersection(*({at - back(i) for at in every[i]} for i in known))
                found = [{'by': by, 'at': at} for by in ('start', 'end') for at in sorted(sets[by])]
                if len(seen) > 1 and len(every[few]) < 5000 and not found:
                    m = marks_of(seen[few][0][name])
                    found = [{'by': 'after', 'mark': near[0], 'at': near[1]} for near in map(m.before, every[few]) if near]
                for w_ in found:
                    c = {'file': name, 'size': size, 'code': code, 'form': form, 'unit': k, **w_}; at = spot(f, c); byte = at + size - 1 if code[0] == '>' else at   # the same number can be read more than one way: it's one place
                    if (name, byte) not in left and (w_['by'] != 'after' and len(known) == len(seen) or all(fits(of(fs, c), w[k]) for (fs, _), w in zip(seen, ways))): left[(name, byte)] = c
    if left or len(seen) < 2 or not deep: return list(left.values()), common
    # nowhere in a fixed place: did the whole block slide along? Or is it a total, that the game only adds up to show it?
    if 'plain' not in shared or any(w['plain'][0] != w['plain'][1] or w['plain'][0] != int(w['plain'][0]) for w in ways): return [], common
    want = [int(w['plain'][0]) for w in ways]; first = max(range(len(seen)), key=lambda i: want[i]); every_ = [fs for fs, _ in seen] + list(also)
    def slid(name, f, hits, size, code, form, many=lambda h: 1):
        def there(fs, at, n, v):
            row = [value(fs[name]['bytes'], at + i * size, size, code) for i in range(n)]; return None not in row and sum(row) == v
        for h in hits:
            at = h[0] if isinstance(h, tuple) else h; n = many(h)
            if not all(name in fs and fs[name]['bytes'] and (fs[name] is f or any(there(fs, x, n, v) for x in {at, at + len(fs[name]['bytes']) - len(f['bytes'])} | slides(f, fs[name], at))) for (fs, _), v in zip(seen, want)): continue   # nearly all of them end here
            ways_ = ([{'by': 'start', 'at': at}, {'by': 'end', 'at': at - len(f['bytes'])}] if n > 1 else []) + [{'by': 'code', 'mark': m, 'at': d} for m, d in near(f['bytes'], at, every_, name)]
            for w_ in ways_:
                c = {'file': name, 'size': size, 'code': code, 'form': form, 'unit': 'plain', **w_, **({'sum': n} if n > 1 else {})}
                if all(of(fs, c) == v for (fs, _), v in zip(seen, want)): left.setdefault((name, at + (size - 1 if code[0] == '>' else 0), n), c); break
    big = [(name, f) for name, f in seen[first][0].items() if f['bytes'] and len(f['bytes']) < 6 << 20]
    for name, f in big:
        for form, size, code in WHOLE:
            hits = places(f['bytes'], want[first], want[first], form, size, code) if size > 1 else []
            if hits and len(hits) < 1500: slid(name, f, hits, size, code, form)
    if left: return list(left.values()), common
    if want[first] > 20:
        for name, f in big:
            if len(f['bytes']) > 700000: continue   # it would take too long, and there's more chance of a lucky one
            for form, size, code in (('u32', 4, '<I'), ('u16', 2, '<H'), ('b32', 4, '>I')):
                hits = rows_of(f['bytes'], want[first], size, code)
                if hits: slid(name, f, hits, size, code, form, lambda h: h[1])
                if left: return list(left.values()), common
    return list(left.values()), common


def words(text): return {re.sub(r'(?<=\w\w)(ies|es|s|ed|ing)$', '', w.lower()) for w in re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])', str(text)) if len(w) > 2}


def result(name, seen, also=()):
    """{'v': 'found' | 'likely' | 'left' | 'common' | 'no', 'n', 'place', 'odd'} for one number with a name."""
    left, common = search(seen, also); many = len({shown(t) for _, t in seen}); size = max((len(f['bytes']) + 8 * len(f['flat']) for fs, _ in seen for f in fs.values()), default=0); most = max(shown(t) for _, t in seen)
    mine = words(name); called = [c for c in left if c['by'] == 'name' and mine & words(' '.join(map(str, c['at'])))]
    if called: left = called + [c for c in left if c not in called]
    odd = None
    if not left and not common and len(seen) > 2:   # one wrong number spoils it: which one, if there's only one that does?
        for i in range(len(seen)):
            rest = seen[:i] + seen[i + 1:]; l, _ = search(rest, also, size < 400000)
            if 0 < len(l) < 4 and len({shown(t) for _, t in rest}) > 1: odd = i if odd is None else -1
        if odd == -1: odd = None
    if not left: v = 'common' if common else 'no'
    elif any(c.get('sum') for c in left): v = 'found' if many > 2 and len(left) < 4 else 'left'   # numbers can add up by luck: three different totals, or it isn't sure
    elif called and (many > 1 or most > 4) and len(called) < 3: v = 'found'
    elif len(left) == 1 and (many > 2 or many > 1 and most > 19 and size < 65536): v = 'found'
    elif len(left) < 5 and many > 2: v = 'found'   # the same number kept twice: any of them will do
    elif len(left) == 1 and (many > 1 or most > 999): v = 'likely'
    else: v = 'left'
    if v in ('found', 'likely') and left[0]['by'] in ('start', 'end') and also:   # it stood still so far. When the block slid in another save, the code next to it is the surer way
        c = left[0]; f = seen[-1][0].get(c['file']); every = [fs for fs, _ in seen] + list(also)
        if f and f['bytes'] and len(f['bytes']) < 6 << 20:
            for mark, far in near(f['bytes'], spot(f, c), every, c['file']):
                other = {**c, 'by': 'code', 'mark': mark, 'at': far}
                if all(of(fs, other) == of(fs, c) for fs, _ in seen):
                    if any(of(fs, other) != of(fs, c) for fs in also): left[0] = other
                    break
    return {'v': v, 'n': len(left), 'place': left[0] if left and v in ('found', 'likely') else None, 'odd': odd, 'many': many}
