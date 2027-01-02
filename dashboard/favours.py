"""Asking a friend who has an AI to make a guide. The pack goes to them once they've said yes, they build it with their own AI, and the guide comes back.

What is asked and how far it is travels with what friends send each other anyway, so one that's switched off catches up later. The pack and the guide are
fetched or handed over on their own, by whichever of the two can reach the other. Nobody gets a pack they didn't agree to.
"""
import json, re, secrets, threading, time
from pathlib import Path

MOST_PACK, MOST_GUIDE, MOST_OPEN, KEEP = 12 << 20, 12 << 20, 12, 60 * 86400
STATES = ('asked', 'yes', 'no', 'ready', 'got', 'again', 'off')


def line(v, most): return ' '.join(''.join(c if c.isprintable() else ' ' for c in str(v or '')).split())[:most]
def words(v, most): return '\n'.join(line(x, 400) for x in str(v or '').replace('\r', '').split('\n')[:20])[:most]


class Favours:
    """load(key) and save(key, value) keep it, peers reaches friends, folder holds the files, ruled(title) says why a game can't have this, or ''."""
    def __init__(self, load, save, peers, folder, ruled, on=lambda: True):
        self.load_, self.save_, self.peers, self.folder, self.ruled, self.on, self.lock = load, save, peers, Path(folder), ruled, on, threading.RLock()

    def data(self): return {'mine': {}, 'theirs': {}, 'off': False, 'blocked': [], **self.load_('favours')}
    def file(self, kind, i): return self.folder / f'{i}.{kind}'

    def put(self, kind, i, raw):
        self.folder.mkdir(parents=True, exist_ok=True); part = self.folder / f'{i}.part'; part.write_bytes(raw); part.replace(self.file(kind, i))

    def change(self, side, i, **more):
        with self.lock:
            d = self.data()
            if i in d[side]: d[side][i] = {**d[side][i], **more, 'at': int(time.time())}; self.save_('favours', d)
        self.peers.wake.set()

    # ------------------------------------------------ for the one who asks
    def ask(self, fid, game, platform, note, message, pack, save):
        friend = self.peers.find(fid)
        if not friend: raise ValueError('Choose a friend first.')
        if not self.knows(fid): raise ValueError(f'{friend.get("gamertag") or friend["name"]} needs version 8 of the dashboard for this.')
        if len(pack) > MOST_PACK: raise ValueError('This pack is too big to send. Leave the save out, or download it and send it another way.')
        with self.lock:
            d = self.data()
            if sum(x['state'] in ('asked', 'yes', 'again') for x in d['mine'].values()) >= MOST_OPEN: raise ValueError('You have asked for enough guides for now. Wait for one to come back.')
            i = secrets.token_hex(8); self.put('pack', i, pack); d['mine'][i] = {'friend': fid, 'game': line(game, 150), 'platform': line(platform, 60), 'note': words(note, 1000), 'message': words(message, 3000), 'size': len(pack), 'save': bool(save), 'state': 'asked', 'made': int(time.time()), 'at': int(time.time())}; self.save_('favours', d)
        self.peers.wake.set(); return i

    def again(self, i, note):
        x = self.data()['mine'].get(i)
        if not x or x['state'] not in ('ready', 'got'): raise ValueError('There’s no guide to send back yet.')
        if not words(note, 1000): raise ValueError('Say what’s wrong with it first.')
        self.file('guide', i).unlink(missing_ok=True); self.change('mine', i, state='again', fix=words(note, 1000), turn=x.get('turn', 0) + 1, has=False)

    def drop(self, side, i):
        """Take it back, or throw it away. Its files go too."""
        with self.lock:
            d = self.data(); x = d[side].get(i)
            if not x: return
            for k in ('pack', 'guide'): self.file(k, i).unlink(missing_ok=True)
            if side == 'mine' and x['state'] not in ('no', 'got'): d['mine'][i] = {**x, 'state': 'off', 'at': int(time.time())}
            elif side == 'theirs' and x['state'] in ('asked', 'yes', 'again'): d['theirs'][i] = {**x, 'state': 'no', 'at': int(time.time())}
            else: d[side].pop(i)
            self.save_('favours', d)
        self.peers.wake.set()

    # ------------------------------------------------ for the one who makes it
    def answer(self, i, yes):
        x = self.data()['theirs'].get(i)
        if not x or x['state'] not in ('asked',): raise ValueError('That one has been answered already.')
        if yes and x['save'] and (why := self.ruled(x['game'])): raise ValueError(why)
        self.change('theirs', i, state='yes' if yes else 'no')

    def give(self, i, raw):
        x = self.data()['theirs'].get(i)
        if not x or x['state'] not in ('yes', 'again', 'ready'): raise ValueError('That guide isn’t asked for any more.')
        if not 500 < len(raw) <= MOST_GUIDE or b'<' not in raw[:2000] or not re.search(rb'<(?:!doctype html|html|body|script)', raw[:20000], re.I): raise ValueError('That isn’t a guide. It’s the HTML file your AI gave you.')
        self.put('guide', i, raw); self.change('theirs', i, state='ready', has=True, gave=x.get('turn', 0))

    # ------------------------------------------------ travelling
    def knows(self, fid): return isinstance((self.peers.snapshot_of(fid) or {}).get('favours'), dict)

    def for_friend(self, friend):
        """My half, for this friend only."""
        fid = friend['id']; d = self.data(); take = lambda x, keys: {k: x[k] for k in keys if k in x}
        return {'v': 1, 'asks': {i: take(x, ('game', 'platform', 'note', 'size', 'save', 'state', 'made', 'fix', 'turn', 'has')) for i, x in d['mine'].items() if x['friend'] == fid},
                'answers': {i: take(x, ('state', 'gave', 'has')) for i, x in d['theirs'].items() if x['friend'] == fid}}

    def heard(self, fid):
        """What a friend's half says, taken in. Anything that isn't as it should be is left out."""
        snap = (self.peers.snapshot_of(fid) or {}).get('favours')
        if not isinstance(snap, dict): return
        with self.lock:
            d = self.data(); was = json.dumps(d, sort_keys=True); asks = snap.get('asks') if isinstance(snap.get('asks'), dict) else {}; answers = snap.get('answers') if isinstance(snap.get('answers'), dict) else {}
            for i, x in list(asks.items())[:60]:
                if not re.fullmatch(r'[0-9a-f]{16}', str(i)) or not isinstance(x, dict) or x.get('state') not in STATES: continue
                mine = d['theirs'].get(i)
                if mine and mine['friend'] != fid: continue
                if not mine:
                    if x['state'] != 'asked' or not self.on() or d['off'] or fid in d['blocked'] or sum(t['friend'] == fid and t['state'] in ('asked', 'yes', 'again') for t in d['theirs'].values()) >= MOST_OPEN: continue
                    d['theirs'][i] = {'friend': fid, 'game': line(x.get('game'), 150) or 'A game', 'platform': line(x.get('platform'), 60), 'note': words(x.get('note'), 1000), 'size': x['size'] if type(x.get('size')) is int else 0, 'save': x.get('save') is True, 'state': 'asked', 'at': int(time.time()), 'turn': 0}
                elif x['state'] == 'off' and mine['state'] != 'no': d['theirs'].pop(i); [self.file(k, i).unlink(missing_ok=True) for k in ('pack', 'guide')]
                elif x['state'] == 'got' and mine['state'] == 'ready': mine['state'] = 'got'
                elif x['state'] == 'again' and type(x.get('turn')) is int and x['turn'] > mine.get('turn', 0): mine.update(state='again', turn=x['turn'], fix=words(x.get('fix'), 1000), has=False, at=int(time.time()))
            for i, x in d['mine'].items():
                a = answers.get(i) if x['friend'] == fid else None
                if not isinstance(a, dict): continue
                if a.get('state') == 'no' and x['state'] in ('asked', 'yes', 'again'): x.update(state='no', at=int(time.time())); self.file('pack', i).unlink(missing_ok=True)
                elif a.get('state') == 'yes' and x['state'] == 'asked': x.update(state='yes', at=int(time.time()))
                elif a.get('state') == 'ready' and x['state'] in ('asked', 'yes', 'again') and a.get('gave', 0) == x.get('turn', 0): x['theirs'] = True
            for side in ('mine', 'theirs'):
                for i in [i for i, x in d[side].items() if x['state'] in ('no', 'got', 'off') and time.time() - x['at'] > KEEP // 4 or time.time() - x['at'] > KEEP]: d[side].pop(i); [self.file(k, i).unlink(missing_ok=True) for k in ('pack', 'guide')]
            if json.dumps(d, sort_keys=True) != was: self.save_('favours', d)

    def carry(self, fid):
        """Fetch what I still need from this friend, and hand over what they still need, when I can reach them."""
        friend = self.peers.find(fid)
        if not friend or not friend.get('url') or not self.knows(fid): return
        for i, x in self.data()['theirs'].items():
            if x['friend'] != fid: continue
            if x['state'] in ('yes', 'again') and not self.file('pack', i).is_file(): self.took('pack', i, self.peers.call(friend, 'GET', f'/peer/v1/favour/{i}/pack', limit=MOST_PACK, timeout=90))
            if x['state'] == 'ready' and x.get('has') and x.get('sent') != x.get('gave') and self.file('guide', i).is_file(): self.peers.call(friend, 'POST', f'/peer/v1/favour/{i}/guide', self.file('guide', i).read_bytes(), limit=10000, timeout=90); self.change('theirs', i, sent=x.get('gave', 0))
        for i, x in self.data()['mine'].items():
            if x['friend'] != fid: continue
            if x['state'] == 'yes' and not x.get('given') and self.file('pack', i).is_file(): self.peers.call(friend, 'POST', f'/peer/v1/favour/{i}/pack', self.file('pack', i).read_bytes(), limit=10000, timeout=90); self.change('mine', i, given=True)
            if x.get('theirs') and x['state'] in ('yes', 'again', 'asked'): self.took('guide', i, self.peers.call(friend, 'GET', f'/peer/v1/favour/{i}/guide', limit=MOST_GUIDE, timeout=90))

    def took(self, kind, i, raw):
        if kind == 'guide': self.put('guide', i, raw); self.change('mine', i, state='ready', theirs=False, has=True)
        elif raw[:2] == b'PK': self.put('pack', i, raw); self.change('theirs', i, pack=True)

    def asked(self, friend, method, i, kind, body):
        """A friend's own request: (bytes to give back) or None when it isn't theirs to have."""
        d = self.data(); mine, theirs = d['mine'].get(i), d['theirs'].get(i); fid = friend['id']
        if method == 'GET':
            if kind == 'pack' and mine and mine['friend'] == fid and mine['state'] in ('asked', 'yes', 'again') and self.file('pack', i).is_file(): return self.file('pack', i).read_bytes()
            if kind == 'guide' and theirs and theirs['friend'] == fid and theirs['state'] in ('ready', 'got') and self.file('guide', i).is_file(): return self.file('guide', i).read_bytes()
            return None
        if kind == 'pack' and theirs and theirs['friend'] == fid and theirs['state'] in ('yes', 'again') and len(body) <= MOST_PACK: self.took('pack', i, body); return b'{"ok":true}'
        if kind == 'guide' and mine and mine['friend'] == fid and mine['state'] in ('asked', 'yes', 'again') and len(body) <= MOST_GUIDE: self.took('guide', i, body); return b'{"ok":true}'
        return None

    def page(self):
        d = self.data(); who = lambda f: next((x.get('gamertag') or x['name'] for x in self.peers.friends() if x['id'] == f), 'Somebody you’re no longer linked with')
        row = lambda i, x: {**{k: v for k, v in x.items() if k != 'friend'}, 'id': i, 'who': who(x['friend']), 'pack': self.file('pack', i).is_file(), 'guide': self.file('guide', i).is_file()}
        return {'mine': sorted((row(i, x) for i, x in d['mine'].items() if x['state'] != 'off'), key=lambda x: -x['at']), 'theirs': sorted((row(i, x) for i, x in d['theirs'].items() if x['state'] != 'no'), key=lambda x: -x['at']), 'off': d['off'],
                'friends': [{'id': f['id'], 'name': f.get('gamertag') or f['name'], 'can': self.knows(f['id']), 'blocked': f['id'] in d['blocked']} for f in self.peers.friends() if f.get('linked')]}
