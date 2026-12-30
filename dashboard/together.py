"""FriendSync: a game, a show or a movie that two linked friends tick off together.

One of them asks, the other says yes on their own dashboard, and from then on what either of them ticks is ticked for the other. Only
that one thing is linked. Both sides are the same: each dashboard decides for itself what happens in it.

What goes along in the snapshot for a friend, once a minute, is one packet for each thing linked with them:

    say     yes, no, end, or away when it can't take part for now (it was made private, say)
    guide   what tells whether both have the same guide, never the guide itself
    out     the ticks they haven't had yet, each with a number. got is the last number of theirs that arrived here
    had     what was ticked before, only when the other side asked for it

So nothing is lost when one of the two PCs is off: ticks wait until the other side has said it got them.

What a tick is:
    movies  it was watched, which is its status
    shows   an episode, by TVmaze's own number, so two guides made separately still match
    games   a place in what the guide keeps for itself, such as ticks > m3-secret. Only the very same guide has the same places

What arrives is never trusted. It can only change a tick, in the one entry that is linked, in a list the guide keeps already. Steam's
and RetroAchievements' own achievements are left out, because those have to be earned. Everything a friend ticked or unticked is kept in
a list, and can be undone.

Unticking goes along too, with one rule: a friend can only take away what they put there. So each side keeps what is ticked here only
because of the friend (theirs). What somebody did by hand, or what their own save says is done, is theirs to keep, whatever the friend does.
Lowering a medal is the same thing. A guide that is started again, reset or replaced isn't unticking: from there on it counts as another
run, and what was ticked for the friend in the one before can't be taken back any more.
"""
import hashlib, json, re, secrets, threading, time
from datetime import datetime, timedelta, timezone

import again, episodes, remake, steam

TYPES = ('games', 'shows', 'movies')
ID = re.compile(r'[0-9a-f]{16}')
STAMP = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,9})?)?(Z|[+-]\d\d:?\d\d)?')
# What guides keep next to the ticks: what is open, shown, chosen, where somebody was. None of it is something that was done.
ASIDE = re.compile(r'(rev|reveal|reveals|revealed|revealAll|shown|spoilers?|open|opened|closed|fold|folds|folded|collapsed?|hide|hidden|dismiss|dismissed|skip|skipped|pins?|pinned|favs?|favou?rites?|notes?|comments?|choices?|choice|last|resume|filters?|sort|ui|view|set|settings|options|prefs?|auto|fromSave|play|off|read|prompt|notify|art|look|theme|sync|saveSync|v|version|game|app|expand\w*|show\w*|visited|tips?|hints?|warn\w*|asked|told|help|tour|welcome)', re.I)
# Lists a guide works out by itself from what is ticked. The other guide does the same sum.
WORKED_OUT = re.compile(r'(earned\w*|award\w*|achieved|ach|achievements?|unlocked|unlocks)', re.I)
NEVER = {'__proto__', 'constructor', 'prototype', 'toString', 'valueOf', 'hasOwnProperty'}
MOST_LINKS, MOST_OUT, MOST_HAD, MOST_TOKENS = 60, 400, 6000, 20000
LOCK = threading.RLock()
MANY = 5  # so many gone at once, with nothing left, is a guide that was emptied and not somebody unticking


def now_ms(): return int(time.time() * 1000)
def stamp(ms=None): return datetime.fromtimestamp((ms or now_ms()) / 1000, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.') + f'{(ms or now_ms()) % 1000:03d}Z'
def text(value, most): return ' '.join(''.join(c for c in str(value if isinstance(value, str) else '')[:most * 3] if c.isprintable()).split())[:most]
def load(raw, usual):
    try: value = json.loads(raw or '')
    except (ValueError, TypeError): return usual
    return value if isinstance(value, type(usual)) else usual


# ---------------------------------------------------------------- the ticks in what a guide keeps

def table(c):
    c.execute('CREATE TABLE IF NOT EXISTS friendsync (id TEXT PRIMARY KEY, data TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS friendsync_out (n INTEGER PRIMARY KEY AUTOINCREMENT, link TEXT NOT NULL, tick TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS friendsync_in (n INTEGER PRIMARY KEY AUTOINCREMENT, link TEXT NOT NULL, theirs INTEGER NOT NULL, state TEXT NOT NULL, at INTEGER NOT NULL, tick TEXT NOT NULL)')
    c.execute('CREATE INDEX IF NOT EXISTS friendsync_in_link ON friendsync_in(link,state)')
    c.execute('CREATE TABLE IF NOT EXISTS friendsync_log (rev INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL, tick TEXT NOT NULL, on_ INTEGER NOT NULL)')


def good_value(v):
    """What may stand for a tick: true, a medal or a number of things, or when it was."""
    if v is True: return True
    if type(v) in (int, float): return 0 < v <= 100000 and v == v
    if not isinstance(v, str) or not STAMP.fullmatch(v): return False
    try: when = datetime.fromisoformat(v.replace('Z', '+00:00'))
    except ValueError: return False
    return when.replace(tzinfo=when.tzinfo or timezone.utc) < datetime.now(timezone.utc) + timedelta(days=2)


def step_ok(s): return isinstance(s, str) and 0 < len(s) <= 140 and s.isprintable() and s not in NEVER


def clean_place(t):
    """A place in what a guide keeps: [its name for it, list, …, ID]. The last can be ['+', ID], for a plain list of IDs."""
    if not isinstance(t, list) or not 2 <= len(t) <= 8: return None
    last = t[-1]
    if isinstance(last, list): last = last[1] if len(last) == 2 and last[0] == '+' else None
    if not step_ok(last) or not all(step_ok(s) for s in t[:-1]) or any(ASIDE.fullmatch(s) for s in t[1:-1]): return None
    return t


class Marks:
    """Reads the ticks of one guide, and puts them there."""
    def __init__(self, raw, official=()):
        self.page = raw.decode('utf-8', 'replace'); self.names, self.earned = {}, set(); self.official = set(official)
        try:
            g = remake.Guide(raw); self.earned = set(g.ids); self.names = {k: v['name'] for k, v in g.parts.items()} | {r['id']: r['title'] for r in g.rows}
            # What only an official one is made of counts as part of it: ticking all of that would earn it as well.
            self.official |= {i for r in g.rows if r['id'] in self.official for i in r['made']} - {i for r in g.rows if r['id'] not in self.official for i in r['made']}
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError): pass
        self.seen = {}

    def known(self, s):
        """Is this one of the guide's IDs? Settings and such are plain words."""
        if s in self.names: return True
        if s not in self.seen:
            if len(self.seen) > 20000: self.seen.clear()
            self.seen[s] = bool(re.search(r'[-:._\d]', s)) and not STAMP.fullmatch(s) and len(s) > 2 and s in self.page
        return self.seen[s]
    def counted(self, s): return self.known(s) or any(f'{q}{s}{q}' in self.page for q in '"\'')  # {"bow": 3}: a level in something with a plain name

    def name(self, place):
        for s in reversed(place):
            s = s[1] if isinstance(s, list) else s
            if s in self.names: return self.names[s]
        return ''

    def what(self, place):
        """The ID a place is about: the last one the guide knows."""
        return next((s for s in ((x[1] if isinstance(x, list) else x) for x in reversed(place[1:])) if self.known(s)), '') or (place[-1] if len(place) > 2 and isinstance(place[-1], str) and self.counted(place[-1]) else '')

    def of(self, storage, all_=False):
        """{place as text: what is there}. all_: also what the guide works out by itself."""
        out = {}
        def walk(v, path, deep, known):
            if len(out) >= MOST_TOKENS: return
            if isinstance(v, dict):
                if deep < 7:
                    for k, x in v.items():
                        if step_ok(k) and not (ASIDE.fullmatch(k) and not known): walk(x, [*path, k], deep + 1, known or self.known(k))
            elif isinstance(v, list):
                if len(path) > 1:
                    for x in v[:5000]:
                        if step_ok(x) and self.known(x): out[json.dumps([*path, ['+', x]], ensure_ascii=False)] = True
            elif good_value(v) and (known or type(v) in (int, float) and len(path) > 2 and self.counted(path[-1])): out[json.dumps(path, ensure_ascii=False)] = v
        for key, value in (storage or {}).items():
            if not step_ok(key) or key == 'gamerscore' or key.startswith('media-dashboard-'): continue
            held = load(value, {}) if isinstance(value, str) else value
            if not isinstance(held, dict): continue
            by_hand = any(isinstance(v, (dict, list)) and not WORKED_OUT.fullmatch(k) and not ASIDE.fullmatch(k) for k, v in held.items())
            for k, v in held.items():
                if ASIDE.fullmatch(k) or not step_ok(k) or not all_ and by_hand and WORKED_OUT.fullmatch(k): continue
                walk(v, [key, k], 1, self.known(k))
        if not self.official: return out
        return {t: v for t, v in out.items() if not any((s[1] if isinstance(s, list) else s) in self.official for s in json.loads(t))}

    @staticmethod
    def get(storage, place):
        at = load(storage.get(place[0]), {}) if isinstance(storage.get(place[0]), str) else storage.get(place[0])
        for s in place[1:]:
            if isinstance(s, list): return isinstance(at, list) and s[1] in at
            at = at.get(s) if isinstance(at, dict) else None
        return at

    @staticmethod
    def put(storage, place, value, new=False):
        """(what the guide keeps with one tick more, whether that worked). It only goes in a list the guide has already.
        new: the friend has the very same guide, so a list that it only makes with its first tick may be made here too."""
        raw = storage.get(place[0], '{}' if new and storage else None); held = load(raw, {}) if isinstance(raw, str) else raw
        if not isinstance(held, dict): return storage, False
        held = json.loads(json.dumps(held)); at = held
        for n, s in enumerate(place[1:-1]):
            if s not in at:
                if n == 0 and not new: return storage, False
                at[s] = [] if isinstance(place[n + 2], list) else {}
            at = at[s]
            if not isinstance(at, list if isinstance(place[n + 2], list) else dict): return storage, False
        last = place[-1]
        if isinstance(last, list):
            if not isinstance(at, list): return storage, False
            if last[1] not in at: at.append(last[1])
        else:
            was = at.get(last)
            if isinstance(was, (dict, list)): return storage, False
            if type(was) in (int, float) and type(value) in (int, float): at[last] = max(was, value)
            elif not was: at[last] = value
        return {**storage, place[0]: json.dumps(held, ensure_ascii=False) if isinstance(raw, str) else held}, True

    @staticmethod
    def drop(storage, place):
        raw = storage.get(place[0]); held = load(raw, {}) if isinstance(raw, str) else raw
        if not isinstance(held, dict): return storage
        held = json.loads(json.dumps(held)); at, way = held, []
        for s in place[1:-1]:
            if not isinstance(at, dict) or s not in at: return storage
            way.append((at, s)); at = at[s]
        last = place[-1]
        if isinstance(last, list):
            if isinstance(at, list) and last[1] in at: at.remove(last[1])
        elif isinstance(at, dict): at.pop(last, None)
        for over, s in reversed(way[1:]):  # {"m3": {"at": …}} without its time says it was done
            if over[s] == {}: over.pop(s)
            else: break
        return {**storage, place[0]: json.dumps(held, ensure_ascii=False) if isinstance(raw, str) else held}


def print_of(raw, slot):
    """What a guide is, whoever has it: the file without the artwork somebody chose for it."""
    return hashlib.sha256(slot.sub(lambda m: m.group(1) + m.group(3), raw, count=1)).hexdigest()[:20]


# ---------------------------------------------------------------- what arrives

def clean_tick(kind, raw):
    """One tick from a friend, or None. kind: movies, shows or games."""
    if not isinstance(raw, dict): return None
    what, value, at = raw.get('t'), raw.get('v', True), raw.get('at')
    if kind == 'movies': what = 'watched' if what == 'watched' else None
    elif isinstance(what, str): what = what if kind == 'shows' and re.fullmatch(r'tvm-\d{1,12}', what) else None
    else: what = clean_place(what)
    if what is None: return None
    rest = {'name': text(raw.get('name'), 200), 'at': at if type(at) is int and 0 < at < now_ms() + 2 * 86400000 else now_ms()}
    if raw.get('off') is True: to = raw.get('to'); return {'t': what, 'off': True, 'to': to if type(to) in (int, float) and good_value(to) else None, **rest}  # 6.1.0 sees v: false, and skips it
    return {'t': what, 'v': value, **rest} if good_value(value) else None


def whole(n): return n if type(n) is int and 0 <= n < 2 ** 31 else 0
def is_number(v): return type(v) in (int, float)


def clean(raw):
    """What a friend's dashboard says about one thing we link, or None."""
    if not isinstance(raw, dict) or not isinstance(raw.get('id'), str) or not ID.fullmatch(raw['id']) or raw.get('say') not in ('yes', 'no', 'end', 'away'): return None
    if raw['say'] != 'yes': return {'id': raw['id'], 'say': raw['say'], 'host': raw.get('host') is True}
    kind = raw.get('type')
    if kind not in TYPES or type(raw.get('item')) is not int or not text(raw.get('title'), 300): return None
    g = raw.get('guide') if isinstance(raw.get('guide'), dict) else {}; guide = None
    if g.get('kind') == 'shows' and type(g.get('maze')) is int:
        guide = {'kind': 'shows', 'maze': g['maze'], 'seasons': 'all' if g.get('seasons') == 'all' else [s for s in g['seasons'][:100] if type(s) is int and 0 <= s < 10000] if isinstance(g.get('seasons'), list) else 'all', 'specials': g.get('specials') is True, 'count': g.get('count') if type(g.get('count')) is int else 0}
    elif g.get('kind') == 'games' and isinstance(g.get('mark'), str) and re.fullmatch('[0-9a-f]{20}', g['mark']):
        ids = g.get('ids') if isinstance(g.get('ids'), list) else []
        guide = {'kind': 'games', 'mark': g['mark'], 'code': text(g.get('code'), 80), 'count': g.get('count') if type(g.get('count')) is int else 0, 'ids': {i for i in ids[:MOST_TOKENS] if isinstance(i, str) and re.fullmatch('[0-9a-f]{8}', i)}}
    row = lambda x: {**one, 'n': x['n'], 'run': whole(x.get('run'))} if type(x.get('n')) is int and 0 < x['n'] < 2 ** 53 and (one := clean_tick(kind, x)) else {'n': x['n'], 't': None} if type(x.get('n')) is int and 0 < x['n'] < 2 ** 53 else None
    return {'id': raw['id'], 'say': 'yes', 'host': raw.get('host') is True, 'item': raw['item'], 'type': kind, 'title': text(raw['title'], 300), 'year': text(raw.get('year'), 4), 'season': text(raw.get('season'), 8), 'guide': guide,
            'got': raw['got'] if type(raw.get('got')) is int else 0, 'want': raw.get('want') is True, 'out': sorted([r for x in (raw.get('out') if isinstance(raw.get('out'), list) else [])[:MOST_OUT] if isinstance(x, dict) and (r := row(x))], key=lambda r: r['n']),
            'had': [{**t, 'run': whole(x.get('run'))} for x in raw['had'][:MOST_HAD] if (t := clean_tick(kind, x)) and not t.get('off')] if isinstance(raw.get('had'), list) else None}


class Together:
    def __init__(self, db, write, peers, *, file, slot, code, kept_from, episode, status, watched, like, sample, on, from_save=lambda row: ()):
        """write: the lock everything that changes the database takes. file(row) → the guide. episode(c, item, id, on) ticks one.
        watched(c, row, when) marks a movie as watched and says what it was before. kept_from(friend, item): the friend may not see it.
        from_save(row): what the owner's own save says is done, as the guide's IDs."""
        self.db, self.write, self.peers = db, write, peers
        self.file, self.slot, self.code, self.kept_from, self.episode, self.status, self.watched, self.like, self.sample, self.on = file, slot, code, kept_from, episode, status, watched, like, sample, on
        self.read, self.from_save, self.handed = {}, from_save, {}  # handed: the last number that went out to a friend, for each thing linked

    # ---------------------------------------------------------------- what's linked
    def links(self, c): return {r['id']: load(r['data'], {}) for r in c.execute('SELECT id,data FROM friendsync')}
    def save(self, c, id_, link): c.execute('INSERT INTO friendsync(id,data) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data', (id_, json.dumps(link, ensure_ascii=False)))
    def forget(self, c, id_): [c.execute(f'DELETE FROM {t} WHERE {k}=?', (id_,)) for t, k in (('friendsync', 'id'), ('friendsync_out', 'link'), ('friendsync_in', 'link'))]
    def friend(self, fid): return next((f for f in self.peers.friends() if f['id'] == fid), None) if self.on() else None
    @staticmethod
    def called(f): return f['gamertag'] or f['name']

    def told(self, fid):
        """{id: packet} of what this friend's dashboard says, or None when it's a version from before this."""
        said = (self.peers.snapshot_of(fid) or {}).get('friendsync')
        if not isinstance(said, dict) or not isinstance(said.get('links'), list): return None
        had = self.read.get(('told', fid))
        if had and had[0] is said: return had[1]
        out = {p['id']: p for p in map(clean, said['links'][:MOST_LINKS * 3]) if p}; self.read['told', fid] = (said, out); return out

    def entry(self, c, item): return c.execute('SELECT * FROM items WHERE id=?', (item,)).fetchone() if type(item) is int else None

    def facts(self, row):
        """What there is to know about somebody's guide: {'kind', …} and, for games, how to read it. None without one."""
        file = self.file(row) if row and row['type'] in ('games', 'shows') else None
        try: at = (file.stat().st_mtime_ns, file.stat().st_size)
        except (OSError, AttributeError): return None
        had = self.read.get(str(file))
        if had and had[0] == at: return had[1]
        raw = file.read_bytes(); show = episodes.read(raw) if row['type'] == 'shows' else None
        if show: value = {'kind': 'shows', 'maze': show['maze'], 'seasons': show.get('seasons') or 'all', 'specials': bool(show.get('specials')), 'count': len(show['episodes']), 'show': show}
        else:
            site = steam.guide_map(file); marks = Marks(raw, [a['id'] for a in site['achievements']] if site else ()); own = {k: v for k, v in marks.names.items() if k not in marks.official}
            value = {'kind': 'games', 'mark': print_of(raw, self.slot), 'code': (self.code(raw) or b'').decode('ascii', 'ignore'), 'count': len(own), 'ids': {hashlib.sha256(f'{k}|{v}'.encode()).hexdigest()[:8]: k for k, v in own.items()}, 'marks': marks, 'only': bool(site) and not own, 'site': site['site'] if site else ''}
        if len(self.read) > 400: self.read.clear()
        self.read[str(file)] = (at, value); return value

    @staticmethod
    def match(kind, mine, theirs):
        """same, close (another version of it), other, or none when one of us has no guide."""
        if kind == 'movies': return 'same'
        if not mine or not theirs: return 'none'
        if mine['kind'] != theirs['kind']: return 'other'
        if mine['kind'] == 'shows': return 'same' if mine['maze'] == theirs['maze'] else 'other'
        if mine['mark'] == theirs['mark']: return 'same'
        both = len(set(mine['ids']) & theirs['ids']); least = min(len(mine['ids']), len(theirs['ids']))
        return 'close' if mine['code'] and mine['code'] == theirs['code'] and least and both >= least * .8 else 'other'

    # ---------------------------------------------------------------- my own ticks
    def ticks(self, row, facts, all_=False):
        """{tick as text: its value} of one entry."""
        if row['type'] == 'movies': return {'"watched"': True} if self.like(self.status(row)) == 'Completed' else {}
        if not facts: return {}
        state = load(row['guide_state'], {})
        if facts['kind'] == 'shows': known = {e['id'] for e in facts['show']['episodes']}; return {json.dumps(k): v if good_value(v) else True for k, v in episodes.ticks(facts['show'], state).items() if k in known}
        return facts['marks'].of(state, all_)

    def name(self, row, facts, what, other=''):
        if row['type'] == 'movies': return row['title']
        if facts and facts['kind'] == 'shows':
            e = next((e for e in facts['show']['episodes'] if e['id'] == what), None)
            return self.say_episode(e) if e else other
        return (facts['marks'].name(what) if facts and isinstance(what, list) else '') or other or (what[-1] if isinstance(what, list) and isinstance(what[-1], str) else '')
    @staticmethod
    def about(facts, tick):
        """Guides can note one thing in two lists, such as done and when. That's one thing to the person."""
        what = tick['t']; return (facts['marks'].what(what) if facts and facts['kind'] == 'games' else '') or json.dumps(what) if isinstance(what, list) else what
    def lines(self, row, facts, rows):
        """What the friend ticked or unticked, the last first, one line for each thing."""
        out = {}
        for r in rows:
            t = json.loads(r['tick']); key = (self.about(facts, t), bool(t.get('off')))
            if key not in out: out[key] = {'n': r['n'], 'at': r['at'], 'name': (self.name(row, facts, t['t'], t['name']) if row else '') or t['name'], 'old': bool(t.get('old')), 'off': bool(t.get('off')), 'left': t['left'] if is_number(t.get('left')) else None}
        return list(out.values())
    @staticmethod
    def say_episode(e): return (f'S{e["s"]} E{e["n"]}' if e.get('n') is not None else 'Special') + (f' · {e["title"]}' if e.get('title') else '')

    def active(self, link, told):
        """Both said yes, and it isn't over."""
        return not link.get('ended') and bool(told) and told['say'] == 'yes'

    def notice(self, item=None, quiet=False, wiped=False, meant=False):
        """Looks at what I ticked and unticked since last time, wherever I did that, and puts it ready for the friend. quiet: nothing is sent,
        such as when a save is read for the first time. wiped: the guide's own Reset was just pressed. meant: they were unticked on purpose, however many."""
        if not self.on(): return False
        with LOCK, self.write, self.db() as c:
            all_ = self.links(c); some = [(k, l) for k, l in all_.items() if not l.get('ended') and (item is None or l.get('item') == item)]
            if not some: return False
            c.execute('BEGIN IMMEDIATE'); fresh = False
            for id_, link in some:
                fresh |= self.look(c, id_, link, quiet, wiped, meant)
                if link.get('met') and not link.get('ended') and c.execute("SELECT 1 FROM friendsync_in WHERE link=? AND state='wait'", (id_,)).fetchone(): self.waiting(c, id_, link)  # the guide may have grown
        if fresh: self.peers.wake.set()
        return fresh

    def theirs(self, c, id_, link):
        """{tick as text: [what I had there myself before, in which run of theirs it came]}: what's ticked here because of the friend."""
        kept = link.get('theirs')
        if isinstance(kept, dict): return {t: v if isinstance(v, list) and len(v) == 2 else [None, 0] for t, v in kept.items()}
        out = {t: [None, 0] for t in kept or []}  # from 6.1.0, which only had their names
        for r in c.execute("SELECT tick FROM friendsync_in WHERE link=? AND state='done' ORDER BY n DESC", (id_,)) if out else ():
            tick = json.loads(r['tick']); token = json.dumps(tick.get('t'), ensure_ascii=False)
            if token in out: out[token][0] = tick['was'] if is_number(tick.get('was')) else None
        return out

    @staticmethod
    def still_there(facts, token):
        """Whether my guide has this at all. An episode that went with its season wasn't unticked."""
        return not facts or facts['kind'] != 'shows' or any(e['id'] == json.loads(token) for e in facts['show']['episodes'])

    def look(self, c, id_, link, quiet=False, wiped=False, meant=False):
        row = self.entry(c, link['item'])
        if not row: self.over(c, id_, link, 'me'); return False  # deleted
        facts, turn = self.facts(row), again.rev(c, link['item']); now = self.ticks(row, facts); guide = facts and (facts.get('mark') or facts.get('maze')); known = link.get('known'); before = json.dumps(link, sort_keys=True)
        told = (self.told(link['friend']) or {}).get(id_); on = self.active(link, told); theirs = self.theirs(c, id_, link); run = whole(link.get('run'))
        up = lambda a, b: is_number(a) and is_number(b) and a > b
        new = [] if known is None else [t for t in now if t not in known or up(now[t], known[t])]
        gone = [t for t in known or {} if t not in now and self.still_there(facts, t)]; less = [t for t in now if t in (known or {}) and up(known[t], now[t])]
        off = set(link.get('off') or []) - set(now)
        things = {self.about(facts, {'t': json.loads(t)}) for t in gone}
        # Another guide, or the same one started again or emptied: what is there now is where it begins, and nobody unticked anything.
        other = known is not None and (link.get('turn') != turn or link.get('guide') != guide)
        emptied = bool(things) and row['type'] != 'movies' and (not row['guide_state'] or wiped and (len(things) > 1 or not now) or not meant and row['type'] == 'games' and len(things) >= MANY and not now)
        if other: new = []
        if other or emptied: gone, less, off = [], [], set(); run += 1
        off |= {t for t in gone if t in theirs}
        sent, f = False, self.friend(link['friend']); on = on or bool(link.get('met') and told and told['say'] == 'away')  # theirs is private for now: mine wait
        goes = on and not quiet and not link.get('quiet') and f and not self.kept_from(f, link['item'])
        tell = lambda t: {'t': json.loads(t), 'name': self.name(row, facts, json.loads(t)), 'at': now_ms(), 'run': run}
        for t in new[:MOST_OUT * 4] if goes else (): self.queue(c, id_, t, {**tell(t), 'v': now[t]}, t in (known or {})); sent = True
        for t in [*gone, *less]:
            if t in theirs and t in gone: continue  # they did that themselves
            sent |= self.queue(c, id_, t, {**tell(t), 'off': True, 'v': False, 'to': now.get(t)}, True, goes)
        for t in [*new, *less]: theirs.pop(t, None)  # changed by hand here, so it's mine now
        away = {} if other or emptied else {t: v for t, v in (known or {}).items() if not self.still_there(facts, t)}  # with a season that isn't in my guide now. It may come back
        now_known = {**away, **{t: v if is_number(v) else 1 for t, v in now.items()}}; link.update(known=now_known, off=sorted(off), turn=turn, guide=guide, run=run, theirs={t: v for t, v in theirs.items() if t in now_known}, yes=[t for t in link.get('yes') or [] if t in now_known])
        if json.dumps(link, sort_keys=True) != before: self.save(c, id_, link)
        return sent

    def queue(self, c, id_, token, say, had, goes=True):
        """One change, ready for the friend. Whatever still waited about the same thing is out of date. What never left this PC is as if it never
        happened, so taking it back sends nothing. had: they may have an earlier version of it."""
        rows = [(r['n'], json.loads(r['tick'])) for r in c.execute('SELECT n,tick FROM friendsync_out WHERE link=? ORDER BY n', (id_,)).fetchall()]; rows = [(n, t) for n, t in rows if json.dumps(t.get('t'), ensure_ascii=False) == token]
        if rows and all(n > self.handed.get(id_, 2 ** 62) for n, _ in rows): had = bool(rows[0][1].get('off') or rows[0][1].get('had'))
        if say.get('off'):
            c.executemany('DELETE FROM friendsync_out WHERE n=?', [(n,) for n, _ in rows])
            if not had: say = {**{k: v for k, v in say.items() if k not in ('off', 'to')}, 'v': say['to']} if is_number(say['to']) else None  # a medal lowered before they heard of it
            if not say or not goes: return False
        else: c.executemany('DELETE FROM friendsync_out WHERE n=?', [(n,) for n, _ in rows])
        c.execute('INSERT INTO friendsync_out(link,tick) VALUES(?,?)', (id_, json.dumps({**say, 'had': had}, ensure_ascii=False))); return True

    # ---------------------------------------------------------------- what goes to a friend
    def for_friend(self, friend):
        """What goes along in the snapshot for this friend."""
        fid, out = friend['id'], []; self.notice(); told = self.told(fid) or {}
        with self.db() as c:
            for id_, link in self.links(c).items():
                if link['friend'] != fid: continue
                one = {'id': id_, 'host': link['host']}
                if link.get('ended'):
                    if link['ended'] != 'them': out.append({**one, 'say': 'no' if link['ended'] == 'no' else 'end'})
                    continue
                row = self.entry(c, link['item'])
                if not row: out.append({**one, 'say': 'end'}); continue
                if self.kept_from(friend, row['id']): out.append({**one, 'say': 'away'}); continue
                facts, theirs, attrs = self.facts(row), told.get(id_), load(row['attrs'], {}); guide = None
                if facts and facts['kind'] == 'shows': guide = {k: facts[k] for k in ('kind', 'maze', 'seasons', 'specials', 'count')}
                elif facts:
                    guide = {k: facts[k] for k in ('kind', 'mark', 'code', 'count')}; g = (theirs or {}).get('guide')
                    if g and g['kind'] == 'games' and g['mark'] != facts['mark'] and g['code'] == facts['code']: guide['ids'] = sorted(facts['ids'])  # two versions of it: which parts are the same?
                packet = {**one, 'say': 'yes', 'item': row['id'], 'type': row['type'], 'title': row['title'], 'year': str(attrs.get('year') or '')[:4], 'season': str(attrs.get('series_number') or '')[:8] if row['type'] == 'shows' and attrs.get('scope') != 'Whole show' else '', 'guide': guide, 'got': link.get('seen', 0), 'want': bool(link.get('old')) and not link.get('olddone')}
                if self.active(link, theirs):
                    with LOCK: rows = c.execute('SELECT n,tick FROM friendsync_out WHERE link=? ORDER BY n LIMIT ?', (id_, MOST_OUT)).fetchall(); self.handed[id_] = max([self.handed.get(id_, 0), *(r['n'] for r in rows)])
                    packet['out'] = [{'n': r['n'], **{k: v for k, v in json.loads(r['tick']).items() if k != 'had'}} for r in rows]
                    if theirs.get('want'): packet['had'] = [{'t': (w := json.loads(t)), 'v': v, 'name': self.name(row, facts, w), 'at': 1, 'run': whole(link.get('run'))} for t, v in list(self.ticks(row, facts, True).items())[:MOST_HAD]]
                out.append(packet)
        return {'v': 1, 'links': out}

    # ---------------------------------------------------------------- what came from a friend
    def arrived(self, fid):
        """Their dashboard has sent something new."""
        if not self.on(): return
        told = self.told(fid)
        if told is None: return
        with LOCK, self.write, self.db() as c:
            mine = [(k, l) for k, l in self.links(c).items() if l['friend'] == fid]
            if not mine: return
            c.execute('BEGIN IMMEDIATE')
            for id_, link in mine:
                said = told.get(id_)
                if link.get('ended'):
                    # A "no" has done its work once the one who asked has taken the question back.
                    if link['ended'] == 'no' and not link['host'] and (not said or said['say'] in ('end', 'no')): self.forget(c, id_)
                    elif link.get('hidden') and not said: self.forget(c, id_)
                    continue
                if not said:
                    if link.get('met'): self.over(c, id_, link, 'them')
                    continue
                if said['say'] in ('no', 'end'): self.over(c, id_, link, 'no' if said['say'] == 'no' else 'them'); continue
                if said['say'] == 'away': continue
                self.look(c, id_, link)
                if not link.get('met'): link['met'] = now_ms(); self.save(c, id_, link); c.execute('DELETE FROM friendsync_out WHERE link=?', (id_,))
                c.execute('DELETE FROM friendsync_out WHERE link=? AND n<=?', (id_, said['got'])); seen = link.get('seen', 0)
                for x in said['out']:
                    if x['n'] <= seen: continue
                    seen = x['n']
                    if x['t'] is not None: self.take(c, id_, link, x)
                if said['had'] is not None and link.get('old') and not link.get('olddone'):
                    for x in said['had']: self.take(c, id_, link, x, old=True)
                    link['olddone'] = True
                link['seen'] = seen; self.save(c, id_, link); self.waiting(c, id_, link)

    def over(self, c, id_, link, who):
        link['ended'] = who; link['at_end'] = now_ms(); self.save(c, id_, link); c.execute('DELETE FROM friendsync_out WHERE link=?', (id_,)); c.execute("DELETE FROM friendsync_in WHERE link=? AND state IN ('wait','ask')", (id_,))

    def take(self, c, id_, link, x, old=False):
        """One thing the friend ticked or unticked."""
        token = json.dumps(x['t'], ensure_ascii=False); known = link.get('known') or {}; ask = link.get('how') == 'ask' and not old
        there = [r for r in c.execute("SELECT n,tick FROM friendsync_in WHERE link=? AND state IN ('wait','ask')", (id_,)).fetchall() if json.dumps(json.loads(r['tick'])['t'], ensure_ascii=False) == token]
        if old and (token in (link.get('off') or []) or there): return
        c.executemany("UPDATE friendsync_in SET state='no' WHERE n=?", [(r['n'],) for r in there])  # the last word is what counts
        if x.get('off'):
            held = self.theirs(c, id_, link).get(token); raises = is_number(x['to']) and is_number(known.get(token)) and known[token] < x['to']
            if token not in known or not raises and (not held or held[1] != x['run'] or token in (link.get('yes') or []) and not ask): return  # not there, or mine
            tick = {k: x[k] for k in ('t', 'off', 'to', 'name', 'at', 'run')}
        else:
            if token in known and not is_number(x['v']): return
            tick = {k: x[k] for k in ('t', 'v', 'name', 'at', 'run')}; link['off'] = [t for t in link.get('off') or [] if t != token]
            if old: tick['old'] = True
        c.execute('INSERT INTO friendsync_in(link,theirs,state,at,tick) VALUES(?,?,?,?,?)', (id_, x.get('n') or 0, 'ask' if ask else 'wait', now_ms(), json.dumps(tick, ensure_ascii=False)))

    def done_before(self, c, id_, token, only=''):
        """The numbers of what is in the list already about this very tick. only: 'off' for what they unticked."""
        return [r['n'] for r in c.execute("SELECT n,tick FROM friendsync_in WHERE link=? AND state='done' ORDER BY n", (id_,)).fetchall() if json.dumps((t := json.loads(r['tick']))['t'], ensure_ascii=False) == token and (not only or t.get('off'))]

    def waiting(self, c, id_, link):
        """Everything that can be done now. The rest waits: for the guide to be opened once, or for an episode that isn't in it yet."""
        rows = c.execute("SELECT * FROM friendsync_in WHERE link=? AND state='wait' ORDER BY n", (id_,)).fetchall()
        row = self.entry(c, link['item']) if rows else None
        if not row: return 0
        facts = self.facts(row); told = (self.told(link['friend']) or {}).get(id_); state = self.match(row['type'], facts, (told or {}).get('guide')); known, theirs, done = dict(link.get('known') or {}), self.theirs(c, id_, link), 0
        if state not in ('same', 'close'): return 0
        storage = load(row['guide_state'], {}); changed = False; logged = []; mine = None
        for r in rows:
            tick = json.loads(r['tick']); what, token, off = tick['t'], json.dumps(tick['t'], ensure_ascii=False), bool(tick.get('off')); end = None; held = theirs.get(token); own = None
            if off and row['type'] == 'games' and held:
                if mine is None: mine = set(self.from_save(row) or ())  # what my own save says is done stays, whoever ticked it first
                if facts['marks'].what(what) in mine: theirs.pop(token, None); held = None
            if row['type'] == 'movies':
                attrs = lambda: {k: str(v) for k, v in load(row['attrs'], {}).items() if k in ('status', 'completed_date', 'rating') and str(v or '')}
                seen = self.like(self.status(row)) == 'Completed'
                if off:
                    if not seen or not held or attrs() != held[0] and (held[0] is not None or attrs().get('rating')): end = 'no'  # they gave it a rating or a day of their own, so they saw it too
                    else:
                        was = next((json.loads(x['tick']).get('before') for x in c.execute("SELECT tick FROM friendsync_in WHERE link=? AND state='done' ORDER BY n DESC", (id_,)) if 'before' in json.loads(x['tick'])), None)
                        tick['after'] = {k: v for k, v in attrs().items() if k != 'rating'}; self.watched(c, row, 0, was or {}); row = self.entry(c, link['item']); end = 'done'
                elif seen: end = 'mine'
                else: tick['before'] = self.watched(c, row, tick['at']); row = self.entry(c, link['item']); end, own = 'done', attrs()
            elif facts['kind'] == 'shows':
                has = isinstance(what, str) and what in episodes.ticks(facts['show'], storage)
                if not isinstance(what, str) or off and not (has and held): end = 'no'
                elif has and not off: end = 'mine'
                elif any(e['id'] == what for e in facts['show']['episodes']): self.episode(c, row, what, not off); row = self.entry(c, link['item']); storage = load(row['guide_state'], {}); end = 'done'
            else:
                marks = facts['marks']; place = clean_place(what) if isinstance(what, list) else None; id_of = marks.what(place) if place else ''
                if not id_of or any((s[1] if isinstance(s, list) else s) in marks.official for s in place): end = 'no'
                elif state == 'close' and not any(k == id_of and h in told['guide']['ids'] for h, k in facts['ids'].items()): end = 'no'  # only the other version has this one
                elif off:
                    was = marks.get(storage, place); most = max([v for v in (held[0] if held else was, tick['to']) if is_number(v)], default=None)
                    if not was or not held and not (is_number(was) and is_number(most) and most > was) or most == was: end = 'no'
                    else:
                        storage = marks.drop(storage, place)
                        if most is not None: storage = marks.put(storage, place, most, True)[0]
                        tick['was'], tick['left'] = was, most; end = 'done'; changed = True; logged.append(({'t': what, 'was': most}, 0))
                else:
                    was = marks.get(storage, place); storage, ok = marks.put(storage, place, tick['v'], state == 'same')
                    if ok: now = marks.get(storage, place); end = 'mine' if was and was == now else 'done'; tick['was'] = own = was if is_number(was) else None
                    if end == 'done': changed = True; logged.append((tick, 1))
            if end is None: continue
            if end == 'done':
                c.executemany("UPDATE friendsync_in SET state='past' WHERE n=?", [(n,) for n in self.done_before(c, id_, token, '' if off else 'off')]); done += 1
                if off and tick.get('left') is None: known.pop(token, None); theirs.pop(token, None)
                elif off:
                    known[token] = tick['left']
                    if held and held[0] == tick['left']: theirs.pop(token, None)
                else: known[token] = tick['v'] if is_number(tick['v']) else 1; theirs.setdefault(token, [own, whole(tick.get('run'))])
            c.execute('UPDATE friendsync_in SET state=?,at=?,tick=? WHERE n=?', (end, now_ms(), json.dumps(tick, ensure_ascii=False), r['n']))
        if changed:
            c.execute('UPDATE items SET guide_state=? WHERE id=?', (json.dumps(storage, ensure_ascii=False), row['id'])); c.executemany('INSERT INTO friendsync_log(item_id,tick,on_) VALUES(?,?,?)', [(row['id'], json.dumps(t, ensure_ascii=False), on) for t, on in logged]); link['settle'] = True
        link['known'], link['theirs'] = known, theirs; self.save(c, id_, link); return done

    # ---------------------------------------------------------------- a guide that is open
    def rev(self, c, item): return c.execute('SELECT COALESCE(MAX(rev),0) FROM friendsync_log WHERE item_id=?', (item,)).fetchone()[0]
    def linked(self, c, item): return next(((k, l) for k, l in self.links(c).items() if l.get('item') == item and not l.get('ended')), (None, None)) if self.on() else (None, None)

    def since(self, c, item, storage, rev):
        """A guide that was open all along doesn't know what a friend ticked in the meantime, so that is put back into what it saves."""
        if type(rev) is not int: return storage
        for r in c.execute('SELECT tick,on_ FROM friendsync_log WHERE item_id=? AND rev>? ORDER BY rev', (item, rev)).fetchall():
            t = json.loads(r['tick'])
            if r['on_']: storage = Marks.put(storage, t['t'], t['v'], True)[0]
            elif type(t.get('was')) in (int, float): storage = Marks.put(Marks.drop(storage, t['t']), t['t'], t['was'])[0]
            else: storage = Marks.drop(storage, t['t'])
        return storage

    def saved(self, item, rev, quiet=False, wiped=False):
        """The guide of a game has just saved, so its lists are there and its score is right again."""
        if not self.on(): return
        self.notice(item, quiet, wiped)
        with LOCK, self.write, self.db() as c:
            id_, link = self.linked(c, item)
            if not link: return
            c.execute('BEGIN IMMEDIATE')
            if link.get('settle') and (type(rev) is not int or rev >= self.rev(c, item)): link['settle'] = False; self.save(c, id_, link)
            self.waiting(c, id_, link)

    def told_page(self, item):
        """For the page around an open guide: is there anything new in it?"""
        with self.db() as c:
            id_, link = self.linked(c, item); rev = self.rev(c, item); f = self.friend(link['friend']) if link else None
            if not f: return {'rev': rev, 'say': ''}
            rows = c.execute("SELECT * FROM friendsync_in WHERE link=? AND state='done' AND at>? ORDER BY n DESC", (id_, now_ms() - 120000)).fetchall(); row = self.entry(c, item); rows = self.lines(row, self.facts(row), rows)
            on, off = [r for r in rows if not r['off']], [r for r in rows if r['off']]; say = lambda some, word: '' if not some else f'{word} “{some[0]["name"]}” for you both' if len(some) == 1 else f'{word} {len(some)} things for you both'
            both = ', and '.join(filter(None, (say(on, 'ticked'), say(off, 'unticked')))); return {'rev': rev, 'say': f'{self.called(f)} {both}' if both else ''}

    # ---------------------------------------------------------------- for the page
    def page(self):
        if not self.on(): return {'on': False, 'links': [], 'asked': [], 'friends': [], 'settle': []}
        self.notice(); friends = {f['id']: f for f in self.peers.friends()}; links, settle = [], []
        with self.db() as c:
            for id_, link in self.links(c).items():
                if link.get('ended') == 'no' and not link['host'] or link.get('hidden'): continue
                row = self.entry(c, link['item']); f = friends.get(link['friend']); told = (self.told(link['friend']) or {}).get(id_) if f else None; name = self.called(f) if f else link['name']; facts = self.facts(row) if row else None
                ended = link.get('ended') or ('' if row and f else 'gone')
                state = {'me': 'stopped', 'them': 'left', 'no': 'no', 'gone': 'gone'}[ended] if ended else 'asked' if not told else 'away' if told['say'] == 'away' or self.kept_from(f, row['id']) else 'on'
                fit = self.match(row['type'], facts, told.get('guide')) if state == 'on' else ''
                rows = c.execute("SELECT * FROM friendsync_in WHERE link=? AND state IN ('done','wait','ask') ORDER BY n DESC", (id_,)).fetchall()
                done, ask = (self.lines(row, facts, [r for r in rows if r['state'] == want]) for want in ('done', 'ask')); ticked, gone = ([x for x in done if x['off'] is off] for off in (False, True))
                if link.get('settle') and state == 'on' and row['type'] == 'games' and facts: settle.append(row['id'])
                elif state == 'on' and row['type'] == 'games' and facts and any(r['state'] == 'wait' for r in rows) and not row['guide_state']: settle.append(row['id'])
                links.append({'id': id_, 'item': link['item'] if row else None, 'type': link['type'], 'title': row['title'] if row else link['title'], 'friend': link['friend'], 'name': name, 'host': link['host'], 'state': state, 'fit': fit, 'site': (facts or {}).get('site', ''), 'mine': bool(facts), 'theirs': bool(told and told.get('guide')), 'shared': f is not None and bool((self.peers.snapshot_of(link['friend']) or {}).get('copies')) and bool(f.get('url')),
                              'how': link.get('how', 'tick'), 'quiet': bool(link.get('quiet')), 'old': bool(link.get('old')), 'ticked': ticked[:200], 'many': len(ticked), 'gone': gone[:200], 'gone_many': len(gone), 'ask': ask[:100], 'waits': sum(r['state'] == 'wait' for r in rows), 'began': link['at']})
            asked = [a for f in friends.values() for a in self.invites(c, f)]
        links.sort(key=lambda l: (l['state'] not in ('on', 'asked', 'away'), l['title'].lower()))
        return {'on': True, 'links': links, 'asked': asked, 'settle': settle, 'friends': [{'id': f['id'], 'name': self.called(f), 'ready': self.told(f['id']) is not None} for f in friends.values() if f.get('linked')]}

    def invites(self, c, friend):
        """What this friend asks me, with what I have of it."""
        out, mine = [], self.links(c)
        for id_, p in (self.told(friend['id']) or {}).items():
            if not p['host'] or p['say'] != 'yes' or id_ in mine: continue
            row = self.same(c, p); facts = self.facts(row) if row else None; busy = next((l for l in mine.values() if row and l.get('item') == row['id'] and not l.get('ended') and l['friend'] != friend['id']), None)
            out.append({'id': id_, 'friend': friend['id'], 'name': self.called(friend), 'type': p['type'], 'title': p['title'], 'season': p['season'], 'item': p['item'], 'mine': row['id'] if row else None, 'private': bool(row) and self.kept_from(friend, row['id']), 'busy': bool(busy),
                        'guide': bool(p['guide']), 'fit': self.match(p['type'], facts, p['guide']) if row and facts else 'none', 'shared': bool((self.peers.snapshot_of(friend['id']) or {}).get('copies')) and bool(friend.get('url'))})
        return out

    def same(self, c, p):
        """My own entry for what a friend links, or None. A show goes by TVmaze's number first, and then by its name."""
        import importer
        rows = [r for r in c.execute('SELECT * FROM items WHERE type=? ORDER BY id', (p['type'],)) if r['id'] not in self.sample(c)]; key = importer.entry_key(p['type'], p['title'], p['season'] or None); taken = {l['item'] for l in self.links(c).values() if not l.get('ended')}
        if p['type'] == 'shows' and p['guide'] and p['guide']['kind'] == 'shows':
            found = [r for r in rows if (f := self.facts(r)) and f['kind'] == 'shows' and f['maze'] == p['guide']['maze']]
            if found: return next((r for r in found if (str(load(r['attrs'], {}).get('series_number') or '') if load(r['attrs'], {}).get('scope') != 'Whole show' else '') == p['season']), None) or next((r for r in found if r['id'] not in taken), found[0])
        return next((r for r in rows if importer.entry_key(r['type'], r['title'], load(r['attrs'], {}).get('series_number') if p['season'] else None) == key), None)

    # ---------------------------------------------------------------- doing things
    def fit_to_link(self, c, friend, row):
        """Whether this entry can take part. Raises with the reason."""
        who = self.called(friend)
        if not row or row['type'] not in TYPES: raise ValueError('Only a game, a TV show or a movie can be linked.')
        if row['id'] in self.sample(c): raise ValueError('That’s a sample entry. Link something of your own.')
        if self.kept_from(friend, row['id']): raise ValueError(f'{who} can’t see this one. Take off Private, or share that library with {who} first.')
        if any(l.get('item') == row['id'] and not l.get('ended') and l['friend'] != friend['id'] for l in self.links(c).values()): raise ValueError('This one is already linked with another friend. One friend at a time for now.')
        facts = self.facts(row)
        if facts and facts.get('only'): raise ValueError(f'Everything in this guide is {facts["site"]}’s own, and those have to be earned. There’s nothing of your own to tick together.')

    def ask(self, d):
        """I want to link something with a friend."""
        f = self.friend(d.get('friend'))
        if not f or not f.get('linked'): raise ValueError('Choose a friend.')
        if self.told(f['id']) is None: raise ValueError(f'{self.called(f)} needs to update their dashboard to 6.1.0 first.')
        with LOCK, self.write, self.db() as c:
            row = self.entry(c, d.get('item')); self.fit_to_link(c, f, row); links = self.links(c)
            if sum(not l.get('ended') for l in links.values()) >= MOST_LINKS: raise ValueError(f'You can link up to {MOST_LINKS} things. Stop an old one first.')
            if any(l.get('item') == row['id'] and not l.get('ended') for l in links.values()): raise ValueError('This one is linked already.')
            both = next((a for a in self.invites(c, f) if a['mine'] == row['id']), None)
        if both: return self.answer({'id': both['id'], 'yes': True, 'how': d.get('how'), 'old': d.get('old')})
        return self.begin(secrets.token_hex(8), f, row, True, d)

    def begin(self, id_, f, row, host, d):
        with LOCK, self.write, self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for k, l in self.links(c).items():
                if l.get('item') == row['id'] and l.get('ended'): self.forget(c, k)
                elif l.get('item') == row['id'] and k != id_: self.over(c, k, l, 'me')  # my own question about the same thing, which their question answers
            link = {'friend': f['id'], 'name': self.called(f), 'item': row['id'], 'type': row['type'], 'title': row['title'], 'host': host, 'how': 'ask' if d.get('how') == 'ask' else 'tick', 'old': d.get('old') is True, 'at': now_ms()}
            self.save(c, id_, link); self.look(c, id_, link, True)
        if not host: self.arrived(f['id'])
        self.peers.wake.set(); return id_

    def invite(self, id_):
        with self.db() as c:
            for f in self.peers.friends() if self.on() else ():
                one = next((a for a in self.invites(c, f) if a['id'] == id_), None)
                if one: return f, one, self.told(f['id'])[id_]
        raise ValueError('That invitation is gone. Your friend may have taken it back.')

    def answer(self, d, bring=None):
        """Yes or no to a friend. bring(friend, invitation) makes sure the entry and its guide are here, and says what went wrong."""
        f, one, packet = self.invite(d.get('id') if isinstance(d.get('id'), str) else '')
        if d.get('yes') is not True:
            with LOCK, self.write, self.db() as c: self.save(c, one['id'], {'friend': f['id'], 'name': one['name'], 'item': None, 'type': one['type'], 'title': one['title'], 'host': False, 'ended': 'no', 'at': now_ms()})
            self.peers.wake.set(); return None
        if one['private']: raise ValueError(f'This one is private or {one["name"]} doesn’t get that library, so it can’t be linked. Change that first, and then accept.')
        if one['busy']: raise ValueError('This one is already linked with another friend. One friend at a time for now.')
        item = bring(f, one, packet) if bring else one['mine']
        with self.db() as c: row = self.entry(c, item); self.fit_to_link(c, f, row)
        return self.begin(one['id'], f, row, False, d)

    def change(self, d):
        """Stop it, set how it works, undo what a friend ticked, or answer "Did you?"."""
        do = d.get('do')
        with LOCK, self.write, self.db() as c:
            c.execute('BEGIN IMMEDIATE'); id_ = d.get('id') if isinstance(d.get('id'), str) else ''; link = self.links(c).get(id_)
            if not link: raise ValueError('That’s gone. Reload the page.')
            if do == 'stop' and not link.get('ended'): self.over(c, id_, link, 'me')
            elif do == 'forget' and (link.get('ended') or not self.friend(link['friend'])):
                if link.get('ended') == 'me' and id_ in (self.told(link['friend']) or {}): link['hidden'] = True; self.save(c, id_, link)  # their dashboard still has to hear it
                else: self.forget(c, id_)
            elif do == 'set':
                if d.get('how') in ('tick', 'ask'):
                    link['how'] = d['how']
                    if d['how'] == 'tick':
                        for r in c.execute("SELECT n,tick FROM friendsync_in WHERE link=? AND state='ask'", (id_,)).fetchall():  # what I said I'd done too isn't theirs to take away
                            t = json.loads(r['tick']); c.execute('UPDATE friendsync_in SET state=? WHERE n=?', ('no' if t.get('off') and json.dumps(t['t'], ensure_ascii=False) in (link.get('yes') or []) else 'wait', r['n']))
                if isinstance(d.get('quiet'), bool):
                    if link.get('quiet') and not d['quiet']: self.look(c, id_, link, True)
                    link['quiet'] = d['quiet']
                if d.get('old') is True: link['old'], link['olddone'] = True, False
                self.save(c, id_, link); self.waiting(c, id_, link)
            elif do == 'did':
                rows = self.with_same(c, link, c.execute("SELECT * FROM friendsync_in WHERE link=? AND state='ask' ORDER BY n DESC", (id_,)).fetchall(), d.get('n'), d.get('off')); yes = d.get('yes') is True; theirs = self.theirs(c, id_, link)
                for r in rows:
                    t = json.loads(r['tick']); token = json.dumps(t['t'], ensure_ascii=False)
                    if t.get('off') and not yes: theirs.pop(token, None)  # "I did do it": then it's mine
                    elif not t.get('off') and yes: link['yes'] = [*(x for x in link.get('yes') or [] if x != token), token]
                    c.execute('UPDATE friendsync_in SET state=? WHERE n=?', ('wait' if yes else 'no', r['n']))
                link['theirs'] = theirs; self.save(c, id_, link); self.waiting(c, id_, link)
            elif do == 'undo': self.undo(c, id_, link, d.get('n') if type(d.get('n')) is int else None, d.get('off') is True)
            else: raise ValueError('Unknown action')
        self.peers.wake.set()

    def with_same(self, c, link, rows, n, off=None):
        """All of them, or the one with this number and whatever is about the same thing. off: only what they unticked, or only what they ticked."""
        if type(n) is not int: return [r for r in rows if type(off) is not bool or bool(json.loads(r['tick']).get('off')) is off]
        row = self.entry(c, link['item']); facts = self.facts(row) if row else None; one = next((self.about(facts, json.loads(r['tick'])) for r in rows if r['n'] == n), None)
        return [r for r in rows if one is not None and self.about(facts, json.loads(r['tick'])) == one]

    def undo(self, c, id_, link, n, off=False):
        """Takes back what the friend ticked here, or puts back what they unticked. Only for me: they keep theirs the way it is."""
        rows = self.with_same(c, link, c.execute("SELECT * FROM friendsync_in WHERE link=? AND state='done' ORDER BY n DESC", (id_,)).fetchall(), n, off); row = self.entry(c, link['item'])
        if not rows or not row: raise ValueError('There’s nothing to undo.')
        facts = self.facts(row); storage = load(row['guide_state'], {}); off, known, theirs, changed, log = set(link.get('off') or []), dict(link.get('known') or {}), self.theirs(c, id_, link), False, lambda t, on: c.execute('INSERT INTO friendsync_log(item_id,tick,on_) VALUES(?,?,?)', (row['id'], json.dumps(t, ensure_ascii=False), on))
        for r in rows:
            tick = json.loads(r['tick']); what, token = tick['t'], json.dumps(tick['t'], ensure_ascii=False); back = bool(tick.get('off')); held = 1 if back else None
            if row['type'] == 'movies': self.watched(c, row, 0, tick.get('before') or {}) if not back else self.watched(c, row, 1, tick.get('after') or {}); row = self.entry(c, link['item'])
            elif isinstance(what, str):
                if facts and facts['kind'] == 'shows' and any(e['id'] == what for e in facts['show']['episodes']): self.episode(c, row, what, back); row = self.entry(c, link['item'])
            else:
                was = tick.get('was'); storage = Marks.drop(storage, what); changed = True
                if back or is_number(was): storage = Marks.put(storage, what, was or True, True)[0]; held = was if is_number(was) else 1
                log({'t': what, 'v': was or True}, 1) if back else log(tick, 0)
            theirs.pop(token, None)  # what is there now is there because I say so
            if held is None: known.pop(token, None); off.add(token)
            else: known[token] = held; off.discard(token)
            c.execute("UPDATE friendsync_in SET state='undone' WHERE n=?", (r['n'],))
        if changed: c.execute('UPDATE items SET guide_state=? WHERE id=?', (json.dumps(storage, ensure_ascii=False), row['id'])); link['settle'] = True
        link.update(off=sorted(off), known=known, theirs=theirs); self.save(c, id_, link)
