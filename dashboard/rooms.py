"""Challenges of your own making: clubs, contests and personal challenges, for any library. Championships in Gamerscore are in clubs.py.

  solo      just you, against a number: "10 books this year"
  contest   with friends: who finishes the most, the longest, or gets to a number first
  club      everyone reads, watches or plays the same thing, and rates it; then the next person picks

Whoever sets one up hosts it, the same way as a championship, and friends join only by accepting on their own dashboard. The difference
is who counts: each player's own dashboard works out what counts for them and sends just that. So it also works for libraries that
aren't shared, or that somebody made themselves. What they agreed to is remembered: if the host changes what counts, nothing more is
sent until they accept again.

    host -> player   'hosting': one packet per challenge that player was asked for. Until they accept, it holds no scores.
    player -> host   'answers': yes or no, a small picture, what counts for them, what they pick and what they thought of it.

What arrives is never trusted: clean() and clean_data() rebuild it from the parts they know. Old versions pass over all of this.
"""
import hashlib, json, re, secrets, threading, time
from calendar import monthrange
from datetime import date, timedelta

from clubs import DAY, ID, PID, line, picture, whole

TYPES = ('games', 'books', 'movies', 'shows')
MODES = ('solo', 'contest', 'club')
KINDS = {'finished': ('Things finished', 'How many you complete'), 'hours': ('Time or pages', 'Hours, or pages for books, of what you complete'), 'longest': ('The biggest one', 'The longest single thing you complete'),
         'rated': ('Finished and rated', 'Only counts with a star rating'), 'score': ('Gamerscore', 'Points from achievements in your guides'), 'unlocks': ('Achievements unlocked', 'How many, whatever they’re worth')}
GOALS = ('most', 'first', 'aim')
EVERY = ('', 'week', 'month', 'year')
MOST_ROOMS, MOST_PLAYERS, MOST_ROWS, NAMED, MOST_WINDOWS = 30, 30, 2000, 150, 60
KEY = re.compile(r'\d{4}(?:-(?:W\d\d|\d\d))?')
LOCK = threading.RLock()

STARTERS = [
    {'id': 'book-club', 'icon': '📚', 'name': 'Book club', 'text': 'One of you picks a book, everyone reads it, and next month the pick moves on.', 'room': {'mode': 'club', 'types': ['books'], 'every': 'month', 'pick': 'turns', 'hide': 'me'}},
    {'id': 'film-club', 'icon': '🎬', 'name': 'Film club', 'text': 'The same, with a film a week.', 'room': {'mode': 'club', 'types': ['movies'], 'every': 'week', 'pick': 'turns', 'hide': 'me'}},
    {'id': 'game-club', 'icon': '🎮', 'name': 'Game club', 'text': 'One game a month, chosen in turns. No excuses.', 'room': {'mode': 'club', 'types': ['games'], 'every': 'month', 'pick': 'turns', 'hide': 'me'}},
    {'id': 'sofa', 'icon': '🛋️', 'name': 'Sofa championship', 'text': 'Who watches the most films in a month? A new round every month.', 'room': {'mode': 'contest', 'types': ['movies'], 'kind': 'finished', 'goal': 'most', 'every': 'month', 'titles': ['Lord of the Sofa'], 'last': 'Goes Outside Too Much'}},
    {'id': 'reading', 'icon': '📖', 'name': 'Reading challenge', 'text': 'Everyone tries to read 10 books in a year. Congratulate the winner, mock the loser.', 'room': {'mode': 'contest', 'types': ['books'], 'kind': 'finished', 'goal': 'aim', 'target': 10, 'span': 'year', 'titles': ['Properly Well Read'], 'last': 'Waiting for the Film'}},
    {'id': 'biggest', 'icon': '🏔️', 'name': 'Biggest game', 'text': 'Who can finish the longest game this year?', 'room': {'mode': 'contest', 'types': ['games'], 'kind': 'longest', 'goal': 'most', 'span': 'year', 'titles': ['Has Seen the Credits'], 'last': 'Skipped the Side Quests'}},
    {'id': 'race', 'icon': '🏁', 'name': 'Backlog race', 'text': 'First to finish five games wins. Dust them off.', 'room': {'mode': 'contest', 'types': ['games'], 'kind': 'finished', 'goal': 'first', 'target': 5, 'span': 'open', 'titles': ['Backlog Slayer'], 'last': 'Just Bought Another One'}},
    {'id': 'mine', 'icon': '🎯', 'name': 'A challenge for me', 'text': '“This year I want to read 10 books.” It keeps count, and tells you if you’re on target.', 'room': {'mode': 'solo', 'types': ['books'], 'kind': 'finished', 'goal': 'aim', 'target': 10, 'span': 'year'}},
    {'id': 'blank', 'icon': '✨', 'name': 'Start from nothing', 'text': 'Your own rules, from top to bottom.', 'room': {'mode': 'contest', 'types': [], 'kind': 'finished', 'goal': 'most', 'span': 'month'}}]


def day(value): return value if isinstance(value, str) and DAY.fullmatch(value) and parse(value) else ''
def parse(value):
    try: return date.fromisoformat(value)
    except (ValueError, TypeError): return None


# ---------------------------------------------------------------- periods

def reach(when):
    """The first and last day a date can mean: '2026-05' is all of May."""
    m = re.fullmatch(r'(\d{4})(?:-(\d\d))?(?:-(\d\d))?', str(when or ''))
    if not m: return None
    y, mo, d = m.groups()
    if d: return (when, when) if parse(when) else None
    if mo: return (f'{y}-{mo}-01', f'{y}-{mo}-{monthrange(int(y), int(mo))[1]:02d}') if '01' <= mo <= '12' and int(y) else None
    return f'{y}-01-01', f'{y}-12-31'


def inside(when, window):
    """Does this date certainly fall in the window? A thing finished "in 2026" counts for the year, not for any one month."""
    r = reach(when); return bool(r) and (not window['start'] or r[0] >= window['start']) and (not window['end'] or r[1] <= window['end'])


def period(every, when):
    """The week, month or year around a day: (key, first day, last day)."""
    d = parse(when)
    if every == 'week': first = d - timedelta(d.weekday()); y, w, _ = d.isocalendar(); return f'{y}-W{w:02d}', first.isoformat(), (first + timedelta(6)).isoformat()
    if every == 'month': return when[:7], when[:7] + '-01', f'{when[:7]}-{monthrange(d.year, d.month)[1]:02d}'
    return when[:4], when[:4] + '-01-01', when[:4] + '-12-31'


def windows(room, today):
    """Every round so far, newest first. One that doesn't repeat has just the one."""
    start, end = room['start'], room['end']
    if not room['every']: return [{'key': 'all', 'start': start, 'end': end}]
    out, at = [], min(today, end) if end else today; floor = start or room.get('made') or at
    if at < floor: at = floor
    while len(out) < MOST_WINDOWS and at >= floor:
        key, first, last = period(room['every'], at)
        out.append({'key': key, 'start': max(first, floor), 'end': min(last, end) if end else last}); at = (parse(first) - timedelta(1)).isoformat()
    return out


def following(room, today):
    """The next round's key, or '' when there isn't one."""
    if not room['every']: return ''
    now = windows(room, today)[0]; after = (parse(period(room['every'], now['start'])[2]) + timedelta(1)).isoformat()
    return '' if room['end'] and after > room['end'] else period(room['every'], after)[0]


# ---------------------------------------------------------------- what counts for one player

def terms(room): return hashlib.sha256(json.dumps([room['mode'], sorted(room['types']), (room.get('own') or {}).get('name', '') if room['types'] == ['own'] else '', room['kind'] if room['mode'] != 'club' else '']).encode()).hexdigest()[:16]
def same(title): return ' '.join(re.findall(r'[^\W_]+', str(title or '').lower().replace('’', '').replace("'", '')))
def milli(value):
    try: n = float(str(value).replace(',', '').strip())
    except ValueError: return 0
    return round(n * 1000) if 0 < n < 1e6 else 0
def stars(value):
    try: n = float(str(value or '').strip())
    except ValueError: return 0
    return round(n * 2) / 2 if .5 <= n <= 5 else 0


def counts(room, lib, gaming, library):
    """[[day, thousandths, title, library]], newest first: what this player did that counts."""
    kind, out = room['kind'], []
    if kind in ('score', 'unlocks'):
        days = {}
        for a in gaming.get('achievements') or []:
            when = str(a.get('date') or '')[:10]; points = a.get('points')
            if day(when) and (not room['start'] or when >= room['start']): days[when] = days.get(when, 0) + (1000 if kind == 'unlocks' else round(points * 1000) if type(points) in (int, float) and 0 <= points <= 1e7 else 0)
        return [[d, n, '', 'games'] for d, n in sorted(days.items(), reverse=True)][:MOST_ROWS]
    kinds = {lib} if room['types'] == ['own'] else set(room['types'])
    for i in library:
        if i.get('type') not in kinds or i.get('status_like') != 'Completed' or not reach(i.get('completed_date')): continue
        if room['start'] and reach(i['completed_date'])[1] < room['start']: continue
        amount = milli(i.get('length')) if kind in ('hours', 'longest') else 1000
        if amount and not (kind == 'rated' and not stars(i.get('rating'))): out.append([i['completed_date'], amount, line(i.get('title'), 120), 'own' if i['type'] not in TYPES else i['type']])
    out.sort(key=lambda r: r[0], reverse=True); return [[d, n, t if k < NAMED else '', where] for k, (d, n, t, where) in enumerate(out[:MOST_ROWS])]


def reading(room, lib, rounds, wrote, library):
    """How this player got on with each pick: {key: {'state', 'date', 'stars', 'text'}}. From their library, and from what they wrote in the club."""
    out = {}; kinds = {lib} if room['types'] == ['own'] else set(TYPES)
    for r in rounds:
        pick, mine = r.get('pick'), wrote.get(r['key']) or {}
        if not pick: continue
        want = same(pick['title']); found = [i for i in library if i.get('type') in kinds and (room['types'] == ['own'] or i['type'] == pick['type']) and same(i.get('title')) == want]
        best = next((i for i in found if i.get('status_like') == 'Completed'), None) or next((i for i in found if i.get('status_like') == 'In-Progress'), None) or (found[0] if found else None)
        state = 'done' if mine.get('done') or best and best.get('status_like') == 'Completed' else 'doing' if best and best.get('status_like') == 'In-Progress' else 'have' if best else 'none'
        out[r['key']] = {'state': state, 'date': (best or {}).get('completed_date') or '' if state == 'done' else '', 'stars': mine.get('stars') or (stars((best or {}).get('rating')) if state == 'done' else 0), 'text': mine.get('text', '') if state == 'done' else ''}
    return out


def pick_of(raw, types):
    """What somebody picked, or None."""
    raw = raw if isinstance(raw, dict) else {}; title = line(raw.get('title'), 150); kind = raw.get('type')
    return {'title': title, 'type': kind if kind in types else types[0], 'creator': line(raw.get('creator'), 100), 'year': line(raw.get('year'), 4), 'note': line(raw.get('note'), 300), 'at': whole(raw.get('at'), 10 ** 11)} if title and types else None


def clean_data(raw):
    raw = raw if isinstance(raw, dict) else {}; rows = raw.get('rows') if isinstance(raw.get('rows'), list) else []; rounds = raw.get('rounds') if isinstance(raw.get('rounds'), dict) else {}
    num = lambda v: v if type(v) in (int, float) and v in [n / 2 for n in range(11)] else 0
    return {'rows': [[r[0], whole(r[1], 10 ** 10), line(r[2], 120), r[3] if r[3] in (*TYPES, 'own') else 'games'] for r in rows[:MOST_ROWS] if isinstance(r, list) and len(r) == 4 and isinstance(r[0], str) and reach(r[0])],
            'rounds': {k: {'state': v.get('state') if v.get('state') in ('done', 'doing', 'have') else 'none', 'date': v['date'] if isinstance(v.get('date'), str) and reach(v['date']) else '', 'stars': num(v.get('stars')), 'text': words(v.get('text'))} for k, v in list(rounds.items())[:MOST_WINDOWS] if isinstance(k, str) and KEY.fullmatch(k) and isinstance(v, dict)}}


def words(value):
    """A short review. Line breaks stay."""
    text = str(value if isinstance(value, str) else '')[:4000].replace('\r', ''); return '\n'.join(' '.join(''.join(c for c in row if c.isprintable()).split()) for row in text.split('\n')).strip()[:2000]


def clean(raw):
    """One challenge as another dashboard describes it, or None."""
    if not isinstance(raw, dict) or not isinstance(raw.get('id'), str) or not ID.fullmatch(raw['id']) or not isinstance(raw.get('you'), str) or not PID.fullmatch(raw['you']): return None
    try: room = rules(raw)
    except ValueError: return None
    players, seen = [], set()
    for p in (raw.get('players') if isinstance(raw.get('players'), list) else [])[:MOST_PLAYERS]:
        if not isinstance(p, dict) or not isinstance(p.get('pid'), str) or not PID.fullmatch(p['pid']) or p['pid'] in seen: continue
        seen.add(p['pid']); state = p.get('state') if p.get('state') in ('in', 'no') else 'asked'
        players.append({'pid': p['pid'], 'name': line(p.get('name'), 64) or 'Player', 'state': state, 'face': picture(p.get('face')), 'data': clean_data(p['data']) if state == 'in' and isinstance(p.get('data'), dict) else None})
    rounds = []
    for r in (raw.get('rounds') if isinstance(raw.get('rounds'), list) else [])[:MOST_WINDOWS + 1]:
        if isinstance(r, dict) and isinstance(r.get('key'), str) and KEY.fullmatch(r['key']): rounds.append({'key': r['key'], 'by': r['by'] if r.get('by') in seen else '', 'pick': pick_of(r.get('pick'), room['types'])})
    return {**room, 'id': raw['id'], 'you': raw['you'], 'pic': picture(raw.get('pic')), 'players': players, 'rounds': rounds}


def rules(d):
    """The settings of a challenge, checked. Used for one that's being made here and for one that arrives."""
    if d.get('mode') not in MODES: raise ValueError('Choose what kind it is.')
    mode, name = d['mode'], line(d.get('name'), 60)
    if not name: raise ValueError('Give it a name first.')
    types = d.get('types') if isinstance(d.get('types'), list) else []; own = d.get('own') if isinstance(d.get('own'), dict) else {}
    types = ['own'] if types == ['own'] else [t for t in TYPES if t in types]
    if not types: raise ValueError('Choose at least one library.')
    own = {'name': line(own.get('name'), 40), 'one': line(own.get('one'), 40), 'icon': line(own.get('icon'), 8), 'unit': line(own.get('unit'), 16)} if types == ['own'] else None
    if own and not own['name']: raise ValueError('Choose at least one library.')
    kind = d.get('kind') if d.get('kind') in KINDS else 'finished'
    if mode != 'club':
        if kind in ('score', 'unlocks') and types != ['games']: raise ValueError('Achievements only come from games, so choose just Games.')
        if kind in ('hours', 'longest') and 'books' in types and len(types) > 1: raise ValueError('Books are counted in pages, so they can’t be mixed with hours. Choose just Books, or leave them out.')
    goal = d.get('goal') if d.get('goal') in GOALS else 'most'; target = whole(d.get('target'), 10 ** 6)
    if mode == 'solo': goal = 'aim'
    if mode != 'club' and goal != 'most' and not target: raise ValueError('Fill in the number to aim for.')
    every = d.get('every') if d.get('every') in EVERY else ''; start, end = day(d.get('start')), day(d.get('end'))
    if mode == 'club' and every not in ('week', 'month'): every = 'month'
    if (mode == 'club' or every) and not start: raise ValueError('Fill in when it starts.')
    if start and end and end < start: raise ValueError('It can’t end before it starts.')
    titles = [line(t, 40) for t in (d.get('titles') if isinstance(d.get('titles'), list) else [])[:20]]
    while titles and not titles[-1]: titles.pop()
    return {'mode': mode, 'name': name, 'icon': line(d.get('icon'), 8) or {'club': '📚', 'solo': '🎯'}.get(mode, '🏁'), 'types': types, 'own': own, 'kind': kind if mode != 'club' else 'finished', 'goal': goal if mode != 'club' else 'most', 'target': target if goal != 'most' and mode != 'club' else 0, 'every': every, 'start': start, 'end': end,
            'titles': titles if mode == 'contest' else [], 'last': line(d.get('last'), 40) if mode == 'contest' else '', 'pick': 'host' if d.get('pick') == 'host' else 'turns', 'hide': d.get('hide') if d.get('hide') in ('all', 'no') else 'me'}


# ---------------------------------------------------------------- working it out

def tally(room, data, window):
    """(points in thousandths, the day the target was reached) for one player in one round."""
    rows = [r for r in data['rows'] if inside(r[0], window)]
    if room['kind'] == 'longest': total = max((r[1] for r in rows), default=0)
    else: total = sum(r[1] for r in rows)
    if not room['target']: return total, ''
    so_far = 0
    for r in sorted(rows, key=lambda r: reach(r[0])[1]):
        so_far = max(so_far, r[1]) if room['kind'] == 'longest' else so_far + r[1]
        if so_far >= room['target'] * 1000: return total, reach(r[0])[1]
    return total, ''


def board(room, window):
    """Everyone who's in, best first, with their place. Level scores share one."""
    out = []
    for p in room['players']:
        if p['state'] != 'in' or p['data'] is None: continue
        score, on = tally(room, p['data'], window); out.append({'pid': p['pid'], 'name': p['name'], 'score': score, 'reached': on})
    rank = lambda p: (0, p['reached'], 0) if room['goal'] == 'first' and p['reached'] else (1, '', -p['score'])
    out.sort(key=lambda p: (rank(p), p['name'].lower()))
    for n, p in enumerate(out): p['place'] = out[n - 1]['place'] if n and rank(out[n - 1]) == rank(p) else n + 1
    lowest = max((p['place'] for p in out), default=1)
    for p in out: p['title'] = room['last'] if room['last'] and len(out) > 1 and p['place'] == lowest > 1 else room['titles'][p['place'] - 1] if p['place'] <= len(room['titles']) and (p['score'] or p['reached']) else ''
    return out


def over(room, window, list_, today): return bool(window['end'] and window['end'] < today) or room['goal'] == 'first' and any(p['reached'] and p['reached'] < today for p in list_)
def winners(room, list_): return [p for p in list_ if p['place'] == 1 and (p['score'] or p['reached'])]


def pace(room, window, score, today):
    """Is somebody on target? {'need', 'should', 'ahead', 'days', 'each'}: thousandths, and days for each one that's left."""
    goal = room['target'] * 1000
    if not goal or room['kind'] == 'longest': return None
    out = {'left': max(0, goal - score), 'done': score >= goal, 'days': None, 'ahead': None, 'each': None}
    start, end = parse(window['start']), parse(window['end']); now = parse(today)
    if not start or not end or now < start: return out
    span = (end - start).days + 1; gone = min(span, (now - start).days); out['days'] = max(0, (end - now).days + 1)
    out['ahead'] = score - goal * gone // span
    if out['left'] and out['days']: out['each'] = round(out['days'] / (out['left'] / 1000), 1)
    return out


def view(room, today):
    """What the page shows, worked out."""
    unit = 'pages' if room['types'] == ['books'] else (room['own'] or {}).get('unit') or 'hours' if room['types'] == ['own'] else 'hours'
    room = {**room, 'unit': {'score': 'G', 'hours': unit, 'longest': unit}.get(room['kind'], ''), 'over': bool(room['end'] and room['end'] < today), 'soon': bool(room['start'] and room['start'] > today)}
    if room['mode'] == 'club':
        now, after = windows(room, today)[0]['key'], following(room, today); here = [p for p in room['players'] if p['state'] == 'in']
        for r in room['rounds']:
            marks = [p['data']['rounds'].get(r['key'], {}).get('stars') for p in here if p['data']]; marks = [m for m in marks if m]
            r.update(when='over' if room['over'] or r['key'] < now else 'now' if r['key'] == now else 'next', stars=round(sum(marks) / len(marks), 1) if marks else 0, done=sum(1 for p in here if (p['data'] or {'rounds': {}})['rounds'].get(r['key'], {}).get('state') == 'done'))
        room['rounds'] = [r for r in room['rounds'] if r['key'] <= (after or now)]; room['now'] = now
        room['players'] = [{**p, 'in': p['state'] == 'in'} for p in room['players']]; return room
    all_, shown = windows(room, today), []
    for w in all_:
        list_ = board(room, w); done = over(room, w, list_, today); won = winners(room, list_) if done else []
        shown.append({**w, 'board': list_, 'over': done, 'won': [p['pid'] for p in won]})
    room['now'], room['past'] = shown[0], [{k: w[k] for k in ('key', 'start', 'end', 'won')} | {'board': [{k: p[k] for k in ('pid', 'name', 'score', 'place')} for p in w['board'][:5]]} for w in shown[1:]]
    wins = {}
    for w in shown:
        for pid in w['won']: wins[pid] = wins.get(pid, 0) + 1
    room['wins'] = wins if room['every'] else {}
    you = next((p for p in shown[0]['board'] if p['pid'] == room['you']), None); room['pace'] = pace(room, shown[0], you['score'], today) if you else None
    feed = [{'pid': p['pid'], 'name': p['name'], 'date': r[0], 'amount': r[1], 'title': r[2], 'type': r[3]} for p in room['players'] if p['data'] for r in p['data']['rows'][:40] if inside(r[0], {'start': room['start'], 'end': room['end']})]
    room['feed'] = sorted(feed, key=lambda f: f['date'], reverse=True)[:40]
    room['players'] = [{**{k: v for k, v in p.items() if k != 'data'}, 'in': p['state'] == 'in'} for p in room['players']]; return room


class Rooms:
    def __init__(self, load, store, peers, name, own, libs, today=lambda: date.today().isoformat(), friends_on=lambda: True):
        """own() -> (gaming, every entry of every library of mine). libs() -> my own-made libraries. Neither has anything private in it."""
        self.load, self.store, self.peers, self.name, self.own, self.libs, self.today, self.on = load, store, peers, name, own, libs, today, friends_on

    def hosted(self): return {k: v for k, v in (self.load('challenges') or {}).items() if ID.fullmatch(k)}
    def answers(self): return {k: v for k, v in (self.load('challenge_answers') or {}).items() if ID.fullmatch(k)}
    def friends(self): return self.peers.friends() if self.on() else []
    def told(self, fid): value = (self.peers.snapshot_of(fid) or {}).get('challenges'); return value if isinstance(value, dict) else None

    def reply(self, fid, cid):
        said = (self.told(fid) or {}).get('answers'); one = said.get(cid) if isinstance(said, dict) else None; one = one if isinstance(one, dict) else {}
        return {'answer': one.get('answer') if one.get('answer') in ('yes', 'no') else '', 'agreed': one.get('agreed'), 'face': picture(one.get('face')), 'data': one.get('data'), 'picks': one.get('picks') if isinstance(one.get('picks'), dict) else {}}

    # ---------------------------------------------------------------- the host's side
    def players(self, cid, room):
        """[(friend id or None, pid, name, state, reply)]"""
        names = {f['id']: f['gamertag'] or f['name'] for f in self.friends()}; mine = terms(room); out = [(None, room['pid'], self.name(), 'in', {})]
        for fid, pid in room['members'].items():
            if fid not in names: continue
            said = self.reply(fid, cid); out.append((fid, pid, names[fid], 'no' if said['answer'] == 'no' else 'in' if said['answer'] == 'yes' and said['agreed'] == mine else 'asked', said))
        return out

    def settle(self, cid, room, players):
        """For a club: takes in what players picked, and gives out the turns for this round and the next. Turns are kept, so they don't move."""
        if room['mode'] != 'club' or room['end'] and room['end'] < self.today(): return room
        rounds, before = room.setdefault('rounds', {}), json.dumps(room.get('rounds')); now, after = windows(room, self.today())[0]['key'], following(room, self.today()); here = [p[1] for p in players if p[3] == 'in']
        for key in filter(None, (now, after)):
            r = rounds.setdefault(key, {'by': '', 'pick': None, 'skipped': []})
            twice = key == after and len(here) > 1 and r['by'] == rounds[now]['by']  # given out before anybody else had joined
            if r['pick'] or r['by'] in here and not twice: continue
            if room['pick'] == 'host': r['by'] = room['pid']; continue
            had = {p: sorted(k for k, x in rounds.items() if x['by'] == p and k != key) for p in here}; free = [p for p in here if p not in r['skipped']] or here
            r['by'] = min(free, key=lambda p: (had[p][-1] if had[p] else '', here.index(p)))  # whose last turn was longest ago; someone new comes first, once
        for fid, pid, _, state, said in players:
            if fid is None or state != 'in': continue
            for key, raw in said['picks'].items():
                r = rounds.get(key) if key in (now, after) else None; pick = pick_of(raw, room['types'])
                if r and r['by'] == pid and pick and pick['at'] > (r['pick'] or {}).get('at', 0): r['pick'] = pick
        for key in sorted(rounds)[:-MOST_WINDOWS]: rounds.pop(key)
        if json.dumps(rounds) != before: hosted = self.hosted(); hosted[cid] = room; self.store('challenges', hosted)
        return room

    def packet(self, cid, room, viewer):
        """The challenge as one of its players may see it. viewer: a friend's id, or None for me."""
        with LOCK: players = self.players(cid, room); room = self.settle(cid, room, players)
        full = viewer is None or any(p[0] == viewer and p[3] == 'in' for p in players); rounds = [{'key': k, 'by': r['by'], 'pick': r['pick']} for k, r in sorted((room.get('rounds') or {}).items(), reverse=True)] if room['mode'] == 'club' else []
        out = []
        for fid, pid, name, state, said in players:
            data = None
            if full and state == 'in': data = self.count(room, room.get('lib', ''), rounds, room.get('wrote') or {}) if fid is None else clean_data(said['data'])
            out.append({'pid': pid, 'name': name, 'state': state, 'face': (room.get('face', '') if fid is None else said['face']) if full else '', 'data': data})
        me = room['pid'] if viewer is None else room['members'][viewer]
        if room['mode'] == 'club' and room['hide'] != 'no':
            # What others thought stays out of the packet itself until it may be read.
            done = lambda p, k: ((p['data'] or {}).get('rounds') or {}).get(k, {}).get('state') == 'done'; inn = [p for p in out if p['state'] == 'in']; mine = next((p for p in out if p['pid'] == me), None)
            for r in rounds:
                if (all(done(p, r['key']) for p in inn) if room['hide'] == 'all' else mine and done(mine, r['key'])) or room['hide'] == 'all' and r['key'] < windows(room, self.today())[0]['key'] and mine and done(mine, r['key']): continue
                for p in out:
                    if p is not mine and p['data'] and r['key'] in p['data']['rounds']: had = p['data']['rounds'][r['key']]; p['data']['rounds'][r['key']] = {**had, 'stars': 0, 'text': ''}
        return {'id': cid, 'you': me, **{k: room.get(k) for k in ('mode', 'name', 'icon', 'pic', 'types', 'own', 'kind', 'goal', 'target', 'every', 'start', 'end', 'titles', 'last', 'pick', 'hide')}, 'players': out, 'rounds': rounds}

    def count(self, room, lib, rounds, wrote):
        gaming, library = self.own()
        return {'rows': [], 'rounds': reading(room, lib, rounds, wrote, library)} if room['mode'] == 'club' else {'rows': counts(room, lib, gaming, library), 'rounds': {}}

    def for_friend(self, friend):
        """What goes along in the snapshot for this friend."""
        fid, out = friend['id'], {}
        hosting = [self.packet(cid, room, fid) for cid, room in self.hosted().items() if fid in room['members']]
        said = self.answers()
        for raw in ((self.told(fid) or {}).get('hosting') or [])[:MOST_ROOMS]:
            room = clean(raw); mine = said.get(room['id']) if room else None
            if not mine: continue
            answer = {'answer': mine['answer'], 'agreed': mine.get('agreed', '')}
            # Only what was agreed to. Different rules need a new yes.
            if mine['answer'] == 'yes' and mine.get('agreed') == terms(room): answer.update(face=mine.get('face', ''), picks=mine.get('picks') or {}, data=self.count(room, mine.get('lib', ''), room['rounds'], mine.get('wrote') or {}))
            out[room['id']] = answer
        return {'v': 1, 'hosting': hosting, 'answers': out}

    # ---------------------------------------------------------------- for the page
    def all(self):
        out, today = [], self.today()
        for cid, room in self.hosted().items():
            packet = clean(self.packet(cid, room, None))
            if packet: out.append({**view(packet, today), 'mine': True, 'host': self.name(), 'friend': None, 'answer': 'yes', 'members': list(room['members']), 'lib': room.get('lib', ''), 'home': room.get('home') is not False, 'wrote': room.get('wrote') or {}})
        said = self.answers(); seen = {c['id'] for c in out}
        for friend in self.friends():
            told = (self.told(friend['id']) or {}).get('hosting')
            for raw in (told if isinstance(told, list) else [])[:MOST_ROOMS]:
                room = clean(raw)
                if not room or room['id'] in seen: continue
                seen.add(room['id']); mine = said.get(room['id']) or {}; changed = mine.get('answer') == 'yes' and mine.get('agreed') != terms(room); answer = '' if changed else mine.get('answer', '')
                if answer == 'yes':  # what I did just now shows straight away, before the host has passed it on
                    for p in room['players']:
                        if p['pid'] == room['you']: p['state'] = 'in'; p['data'] = self.count(room, mine.get('lib', ''), room['rounds'], mine.get('wrote') or {})
                    for r in room['rounds']:
                        pick = pick_of((mine.get('picks') or {}).get(r['key']), room['types'])
                        if pick and r['by'] == room['you'] and pick['at'] > (r['pick'] or {}).get('at', 0): r['pick'] = pick
                out.append({**view(room, today), 'mine': False, 'host': friend['gamertag'] or friend['name'], 'friend': friend['id'], 'answer': answer, 'changed': changed, 'lib': mine.get('lib', ''), 'home': mine.get('home') is not False, 'wrote': mine.get('wrote') or {}})
        return out

    def page(self):
        return {'rooms': self.all(), 'kinds': {k: list(v) for k, v in KINDS.items()}, 'starters': STARTERS, 'friends_on': bool(self.on()), 'today': self.today(),
                'friends': [{'id': f['id'], 'name': f['gamertag'] or f['name'], 'ready': self.told(f['id']) is not None} for f in self.friends() if f.get('linked')]}

    def save(self, d):
        """Set one up, or change it. Players who are already in stay in, unless what counts has changed."""
        with LOCK:
            hosted = self.hosted(); cid = d.get('id'); old = hosted.get(cid) if isinstance(cid, str) else None
            if cid and not old: raise ValueError('That challenge is gone. Reload the page.')
            if not old and len(hosted) >= MOST_ROOMS: raise ValueError(f'You can have up to {MOST_ROOMS} challenges. Delete an old one first.')
            d = dict(d); lib = ''
            if isinstance(d.get('types'), list) and len(d['types']) == 1 and d['types'][0] not in TYPES:
                mine = next((l for l in self.libs() if l['id'] == d['types'][0]), None)
                if not mine: raise ValueError('Choose at least one library.')
                lib, d['types'], d['own'] = mine['id'], ['own'], mine
            room = rules(d); members = {}
            if old and old['mode'] != room['mode']: raise ValueError('Make a new one for that. This one can’t change into it.')
            if room['mode'] != 'solo':
                known = {f['id'] for f in self.friends() if f.get('linked')}; wanted = [f for f in dict.fromkeys(f for f in (d.get('members') if isinstance(d.get('members'), list) else []) if isinstance(f, str)) if f in known][:MOST_PLAYERS - 1]; had = (old or {}).get('members', {})
                if not wanted: raise ValueError('Choose at least one friend.')
                if any(self.told(f) is None and f not in had for f in wanted): raise ValueError('One of those friends needs to update their dashboard to 5.0 first.')
                members = {f: had.get(f) or secrets.token_hex(6) for f in wanted}
            room.update(pic=picture(d.get('pic')), lib=lib, members=members, pid=(old or {}).get('pid') or secrets.token_hex(6), face=picture(d.get('face')) or (old or {}).get('face', ''), home=(old or {}).get('home', True), made=(old or {}).get('made') or self.today(), rounds=(old or {}).get('rounds') or {}, wrote=(old or {}).get('wrote') or {})
            if room['mode'] == 'club' and old and old['every'] != room['every']: room['rounds'] = {}
            cid = cid or secrets.token_hex(8); hosted[cid] = room; self.store('challenges', hosted)
        self.peers.wake.set(); return cid

    def delete(self, cid):
        with LOCK:
            hosted = self.hosted()
            if not hosted.pop(cid if isinstance(cid, str) else '', None): raise ValueError('Only whoever set it up can delete it.')
            self.store('challenges', hosted)
        self.peers.wake.set()

    def find(self, cid):
        """(mine: bool, the challenge as I see it)"""
        for room in self.all():
            if room['id'] == cid: return room
        raise ValueError('That challenge is gone. Reload the page.')

    def answer(self, cid, yes, face='', lib=''):
        room = self.find(cid)
        if room['mine']: raise ValueError('You set this one up yourself.')
        if yes and room['types'] == ['own'] and lib not in {l['id'] for l in self.libs()}: raise ValueError(f'Choose which of your libraries counts as {room["own"]["name"]}.')
        with LOCK:
            said = self.answers(); said[cid] = {**said.get(cid, {}), 'answer': 'yes' if yes else 'no', 'agreed': terms(room) if yes else '', 'face': picture(face) if yes else '', 'lib': lib if yes and room['types'] == ['own'] else ''}
            self.store('challenge_answers', dict(list(said.items())[-200:]))
        self.peers.wake.set()

    def change(self, cid, edit):
        """Changes my own part of a challenge, wherever that's kept."""
        room = self.find(cid)
        if room['answer'] != 'yes': raise ValueError('Accept it first.')
        key = 'challenges' if room['mine'] else 'challenge_answers'
        with LOCK: kept = self.load(key) or {}; edit(kept[cid], room); self.store(key, kept)
        self.peers.wake.set()

    def home(self, cid, on): self.change(cid, lambda mine, room: mine.update(home=bool(on)))

    def pick(self, cid, key, raw):
        """Picks for a round. Whoever's turn it is can, and the host can for anybody."""
        def edit(mine, room):
            r = next((r for r in room['rounds'] if r['key'] == key and r['when'] != 'over'), None); pick = pick_of({**(raw if isinstance(raw, dict) else {}), 'at': int(time.time())}, room['types'])
            if not r or not room['mine'] and r['by'] != room['you']: raise ValueError('It isn’t your turn to pick.')
            if not pick: raise ValueError('Type a title first.')
            if room['mine']: mine.setdefault('rounds', {})[key] = {**mine['rounds'].get(key, {'by': r['by'], 'skipped': []}), 'pick': pick}
            else: mine['picks'] = {**{k: v for k, v in (mine.get('picks') or {}).items() if k >= room['now']}, key: pick}
        self.change(cid, edit)

    def skip(self, cid, key):
        """The host passes over somebody who isn't picking. They're first in line again for the round after."""
        def edit(mine, room):
            r = (mine.get('rounds') or {}).get(key)
            if not room['mine'] or not r or r['pick'] or room['pick'] == 'host': raise ValueError('That turn can’t be skipped.')
            r['skipped'] = [*r.get('skipped', []), r['by']]; r['by'] = ''
        self.change(cid, edit)

    def write(self, cid, key, d):
        """What I thought of a pick."""
        def edit(mine, room):
            if not any(r['key'] == key and r['pick'] for r in room['rounds']): raise ValueError('There’s no pick for that one.')
            mine.setdefault('wrote', {})[key] = {'done': d.get('done') is True, 'stars': stars(d.get('stars')), 'text': words(d.get('text'))}
        self.change(cid, edit)
