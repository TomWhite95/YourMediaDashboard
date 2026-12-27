"""Championships between any number of friends.

Whoever sets one up hosts it. Everybody else is one of the host's linked friends, and joins only by pressing Accept on their own
dashboard. Players don't have to be linked with each other: the host already gets each player's scores through the friend link
(peers.py), and passes on what the standings need to those who accepted, inside the snapshot they already receive.

    host -> player   'hosting': one packet per championship that player was asked for. Until they accept it holds no scores.
    player -> host   'answers': yes or no, a small picture, and the titles this player gave to others.

What arrives from someone else's dashboard is never trusted: clean() rebuilds it from the parts it knows. Old versions ignore all of
this, so linking with them keeps working; they just can't be asked.
"""
import base64, re, secrets, time
from peers import image_type

KINDS = ('score', 'unlocks', 'finished')
MAX_HOSTED, MAX_PLAYERS, MAX_EVENTS, MAX_GAMES, MAX_TITLES = 20, 30, 20000, 4000, 30
ID, PID = re.compile('[0-9a-f]{16}'), re.compile('[0-9a-f]{12}')
DAY = re.compile(r'\d{4}-\d\d-\d\d')
TYPES = ('games', 'books', 'movies', 'shows')


def line(value, limit):
    text = ''.join(c for c in str(value if isinstance(value, (str, int)) else '') if c.isprintable()); return ' '.join(text.split())[:limit]


def picture(value, limit=60000):
    """A small picture as a data address, or ''. Only the four usual kinds, and only when it really is one."""
    m = re.fullmatch(r'data:image/(?:png|jpeg|webp|gif);base64,([A-Za-z0-9+/=]+)', value) if isinstance(value, str) and len(value) <= limit else None
    if not m: return ''
    try: raw = base64.b64decode(m.group(1), validate=True)
    except ValueError: return ''
    kind = image_type(raw); return f'data:{kind};base64,{m.group(1)}' if kind else ''


def day(value): return value if isinstance(value, str) and DAY.fullmatch(value) else ''
def whole(value, top): return value if type(value) is int and 0 <= value <= top else 0


def figures(kind, start, end, gaming, library):
    """What the standings need of one player, and no more.

    games: [[title, earned, possible]] in thousandths; events: [[day, thousandths, which game]]; total: everything since the start.
    """
    inside = lambda d: bool(d) and (not start or d >= start) and (not end or d <= end)
    if kind == 'finished':
        rows = [i for i in library if isinstance(i, dict) and i.get('status_like') == 'Completed' and i.get('type') in TYPES]
        dated = sorted((i for i in rows if inside(day(i.get('completed_date')))), key=lambda i: i['completed_date'], reverse=True)[:MAX_EVENTS]
        latest = [{'title': line(i.get('title'), 200), 'what': '', 'type': i['type'], 'points': 0, 'date': i['completed_date']} for i in dated[:40]]
        return {'games': [], 'events': [[i['completed_date'], 1000, -1] for i in dated], 'total': 1000 * (len(dated) if start or end else len(rows)), 'latest': latest, 'scored': len(rows)}
    games, places, events, latest = [], {}, [], []
    milli = lambda v: round(v * 1000) if type(v) in (int, float) and 0 <= v <= 1e7 else 0
    for g in gaming.get('games') or []:
        if len(games) >= MAX_GAMES or type(g.get('possible')) not in (int, float) or not g['possible']: continue
        places[g['id']] = len(games); games.append([line(g.get('title'), 200), milli(g.get('earned')), milli(g['possible'])])
    for a in gaming.get('achievements') or []:
        when = day(str(a.get('date') or '')[:10])
        if (start or end) and not inside(when): continue
        points = milli(a.get('points'))
        if when: events.append([when, points, places.get(a.get('id'), -1)])
        if len(latest) < 40 and when: latest.append({'title': line(a.get('title'), 200), 'what': line(a.get('achievement'), 200), 'type': 'games', 'points': points, 'date': str(a['date'])[:30]})
    events = events[:MAX_EVENTS]; named = len(gaming.get('achievements') or [])
    if start or end: total = sum(e[1] for e in events) if kind == 'score' else 1000 * len(events)
    else: total = milli(gaming.get('earned')) if kind == 'score' else 1000 * named
    return {'games': games, 'events': events, 'total': total, 'latest': latest, 'scored': len(games)}


def clean_figures(raw):
    raw = raw if isinstance(raw, dict) else {}; rows = lambda k, n: [r for r in (raw.get(k) if isinstance(raw.get(k), list) else [])[:n]]
    return {'games': [[line(g[0], 200), whole(g[1], 10 ** 10), whole(g[2], 10 ** 10)] for g in rows('games', MAX_GAMES) if isinstance(g, list) and len(g) == 3],
            'events': [[e[0], whole(e[1], 10 ** 10), e[2] if type(e[2]) is int and -1 <= e[2] < MAX_GAMES else -1] for e in rows('events', MAX_EVENTS) if isinstance(e, list) and len(e) == 3 and day(e[0])],
            'latest': [{'title': line(x.get('title'), 200), 'what': line(x.get('what'), 200), 'type': x.get('type') if x.get('type') in TYPES else 'games', 'points': whole(x.get('points'), 10 ** 10), 'date': line(x.get('date'), 30)} for x in rows('latest', 40) if isinstance(x, dict)],
            'total': whole(raw.get('total'), 10 ** 12), 'scored': whole(raw.get('scored'), 10 ** 6)}


def clean(raw):
    """One championship as another dashboard describes it, or None."""
    if not isinstance(raw, dict) or not isinstance(raw.get('id'), str) or not ID.fullmatch(raw['id']) or not isinstance(raw.get('you'), str) or not PID.fullmatch(raw['you']) or raw.get('kind') not in KINDS: return None
    players, seen = [], set()
    for p in (raw.get('players') if isinstance(raw.get('players'), list) else [])[:MAX_PLAYERS]:
        if not isinstance(p, dict) or not isinstance(p.get('pid'), str) or not PID.fullmatch(p['pid']) or p['pid'] in seen: continue
        seen.add(p['pid']); state = p.get('state') if p.get('state') in ('in', 'asked', 'no') else 'asked'
        given = p.get('given') if isinstance(p.get('given'), dict) else {}
        players.append({'pid': p['pid'], 'name': line(p.get('name'), 64) or 'Player', 'state': state, 'face': picture(p.get('face')), 'given': {'title': line(given.get('title'), 40), 'by': line(given.get('by'), 64)} if line(given.get('title'), 40) else None,
                        'data': clean_figures(p['data']) if state == 'in' and isinstance(p.get('data'), dict) else None})
    return {'id': raw['id'], 'you': raw['you'], 'name': line(raw.get('name'), 60) or 'Championship', 'pic': picture(raw.get('pic')), 'kind': raw['kind'], 'start': day(raw.get('start')), 'end': day(raw.get('end')),
            'titles': [line(t, 40) for t in (raw.get('titles') if isinstance(raw.get('titles'), list) else [])[:MAX_TITLES]], 'last': line(raw.get('last'), 40), 'players': players}


class Clubs:
    def __init__(self, load, store, peers, name, own):
        """load(key) / store(key, value) keep JSON. own() -> (gaming, library): my own figures, without private entries."""
        self.load, self.store, self.peers, self.name, self.own = load, store, peers, name, own

    # ---------------------------------------------------------------- what is kept
    def hosted(self): return {k: v for k, v in (self.load('championships') or {}).items() if ID.fullmatch(k)}
    def answers(self): return {k: v for k, v in (self.load('championship_answers') or {}).items() if ID.fullmatch(k)}
    def told(self, fid):
        """What a friend's last snapshot says about championships, or None when their version doesn't know them."""
        value = (self.peers.snapshot_of(fid) or {}).get('championships'); return value if isinstance(value, dict) else None

    def replies(self, cid, club):
        """{fid: that player's answer, picture and given titles}, from what they last sent."""
        out = {}
        for fid in club['members']:
            said = (self.told(fid) or {}).get('answers'); one = said.get(cid) if isinstance(said, dict) else None; one = one if isinstance(one, dict) else {}
            gives = one.get('gives') if isinstance(one.get('gives'), dict) else {}
            out[fid] = {'answer': one.get('answer') if one.get('answer') in ('yes', 'no') else '', 'face': picture(one.get('face')),
                        'gives': {p: {'title': line(g.get('title'), 40), 'at': whole(g.get('at'), 10 ** 11)} for p, g in list(gives.items())[:MAX_PLAYERS] if isinstance(p, str) and PID.fullmatch(p) and isinstance(g, dict)}}
        return out

    # ---------------------------------------------------------------- the host's side
    def packet(self, cid, club, viewer, full):
        """The championship as one of its players may see it. viewer: a friend's id, or None for me."""
        names = {f['id']: f['gamertag'] or f['name'] for f in self.peers.friends()}; said = self.replies(cid, club)
        players = [{'pid': club['pid'], 'name': self.name(), 'state': 'in', 'face': club.get('face', ''), 'from': None}]
        for fid, pid in club['members'].items():
            if fid in names: players.append({'pid': pid, 'name': names[fid], 'state': {'yes': 'in', 'no': 'no'}.get(said[fid]['answer'], 'asked'), 'face': said[fid]['face'], 'from': fid})
        by, given = {p['pid']: p['name'] for p in players}, {}
        for giver, gives in [(club['pid'], club.get('gives') or {})] + [(club['members'][f], r['gives']) for f, r in said.items() if f in names and r['answer'] == 'yes']:
            for pid, g in gives.items():
                if pid in by and pid != giver and g.get('at', 0) >= given.get(pid, {}).get('at', 0): given[pid] = {'title': g['title'], 'by': by[giver], 'at': g.get('at', 0)}
        for p in players:
            fid = p.pop('from'); g = given.get(p['pid']); p['given'] = {'title': g['title'], 'by': g['by']} if g and g['title'] else None; p['data'] = None
            if not full: p['face'] = ''; p['given'] = None
            elif p['state'] == 'in':
                snap = self.peers.snapshot_of(fid) or {} if fid else None
                gaming, library = self.own() if fid is None else (snap.get('gaming') or {}, snap.get('library') or [])
                p['data'] = figures(club['kind'], club['start'], club['end'], gaming, library)
        return {'id': cid, 'you': club['pid'] if viewer is None else club['members'][viewer], **{k: club[k] for k in ('name', 'pic', 'kind', 'start', 'end', 'titles', 'last')}, 'players': players}

    def for_friend(self, friend):
        """What goes along in the snapshot for this friend."""
        fid = friend['id']; hosting = []
        for cid, club in self.hosted().items():
            if fid not in club['members']: continue
            hosting.append(self.packet(cid, club, fid, self.replies(cid, club)[fid]['answer'] == 'yes'))
        theirs = {p.get('id') for p in (self.told(fid) or {}).get('hosting') or [] if isinstance(p, dict)}
        return {'v': 1, 'hosting': hosting, 'answers': {k: {x: v[x] for x in ('answer', 'face', 'gives') if x in v} for k, v in self.answers().items() if k in theirs}}

    # ---------------------------------------------------------------- for the page
    def all(self):
        out = [{**clean(self.packet(cid, club, None, True)), 'mine': True, 'host': self.name(), 'friend': None, 'answer': 'yes', 'members': list(club['members'])} for cid, club in self.hosted().items()]
        seen, said = {c['id'] for c in out}, self.answers()
        for friend in self.peers.friends():
            told = (self.told(friend['id']) or {}).get('hosting')
            for raw in (told if isinstance(told, list) else [])[:MAX_HOSTED]:
                club = clean(raw)
                if not club or club['id'] in seen: continue
                seen.add(club['id']); answer = said.get(club['id'], {}).get('answer', '')
                gives = said.get(club['id'], {}).get('gives') or {}
                for p in club['players']:   # a title I just gave shows straight away, before the host has passed it on
                    if p['pid'] in gives and gives[p['pid']].get('fresh', 0) > time.time() - 180: p['given'] = {'title': gives[p['pid']]['title'], 'by': self.name()} if gives[p['pid']]['title'] else None
                out.append({**club, 'mine': False, 'host': friend['gamertag'] or friend['name'], 'friend': friend['id'], 'answer': answer})
        return out

    def save(self, d):
        """Set one up, or change it. Players who are already in stay in."""
        hosted = self.hosted(); cid = d.get('id'); old = hosted.get(cid) if isinstance(cid, str) else None
        if cid and not old: raise ValueError('That championship is gone. Reload the page.')
        if not old and len(hosted) >= MAX_HOSTED: raise ValueError(f'You can host up to {MAX_HOSTED} championships.')
        name = line(d.get('name'), 60)
        if not name: raise ValueError('Give it a name first.')
        if d.get('kind') not in KINDS: raise ValueError('Choose what counts.')
        start, end = day(d.get('start')), day(d.get('end'))
        if start and end and end < start: raise ValueError('It can’t end before it starts.')
        known = {f['id'] for f in self.peers.friends() if f.get('linked')}; wanted = d.get('members') if isinstance(d.get('members'), list) else []
        wanted = [f for f in dict.fromkeys(f for f in wanted if isinstance(f, str)) if f in known][:MAX_PLAYERS - 1]
        if not wanted: raise ValueError('Choose at least one friend to compete with.')
        if any(self.told(f) is None and f not in (old or {}).get('members', {}) for f in wanted): raise ValueError('One of those friends needs to update their dashboard to 3.0 first.')
        members = {f: (old or {}).get('members', {}).get(f) or secrets.token_hex(6) for f in wanted}
        club = {'name': name, 'pic': picture(d.get('pic')) if 'pic' in d else (old or {}).get('pic', ''), 'kind': d['kind'], 'start': start, 'end': end, 'titles': [line(t, 40) for t in (d.get('titles') if isinstance(d.get('titles'), list) else [])[:MAX_TITLES]],
                'last': line(d.get('last'), 40), 'members': members, 'pid': (old or {}).get('pid') or secrets.token_hex(6), 'face': picture(d.get('face')) or (old or {}).get('face', ''), 'gives': (old or {}).get('gives') or {}, 'made': (old or {}).get('made') or int(time.time())}
        while club['titles'] and not club['titles'][-1]: club['titles'].pop()
        cid = cid or secrets.token_hex(8); hosted[cid] = club; self.store('championships', hosted); self.peers.wake.set(); return cid

    def delete(self, cid):
        hosted = self.hosted()
        if not hosted.pop(cid if isinstance(cid, str) else '', None): raise ValueError('Only whoever set it up can delete it.')
        self.store('championships', hosted); self.peers.wake.set()

    def answer(self, cid, yes, face=''):
        if not isinstance(cid, str) or not any(c['id'] == cid and not c['mine'] for c in self.all()): raise ValueError('That championship is gone. Reload the page.')
        said = self.answers(); said[cid] = {**said.get(cid, {'gives': {}}), 'answer': 'yes' if yes else 'no', 'face': picture(face) if yes else ''}
        if not yes: said[cid]['gives'] = {}
        self.store('championship_answers', dict(list(said.items())[-200:])); self.peers.wake.set()

    def give(self, cid, pid, title):
        """A title for another player. Everyone who is in can give one; the newest counts."""
        club = next((c for c in self.all() if c['id'] == cid), None)
        if not club or club['answer'] != 'yes' or not any(p['pid'] == pid and pid != club['you'] for p in club['players']): raise ValueError('You can’t give that player a title.')
        now = {'title': line(title, 40), 'at': int(time.time())}
        if club['mine']: hosted = self.hosted(); hosted[cid]['gives'] = {**hosted[cid].get('gives', {}), pid: now}; self.store('championships', hosted)
        else: said = self.answers(); said[cid]['gives'] = {**said[cid].get('gives', {}), pid: {**now, 'fresh': int(time.time())}}; self.store('championship_answers', said)
        self.peers.wake.set()
