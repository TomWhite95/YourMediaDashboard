#!/usr/bin/env python3
"""Issue 80: learning where a game keeps several places for one thing, and the strip above a guide. Run: python tests/test_tidy.py"""
import base64, json, math, os, random, struct, subprocess, sys, time, unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import gamemap as G, playsync as P, savekit as K, saverows as R, undo as U
import test_dashboard as T, test_learn as Learn, test_maps as X, test_play as Play, test_remake as Own


class Quests:
    """A list the way Shadow of Mordor has one: rows of 23 bytes. Finishing a quest flips some places in its row, and may open up others."""
    def __init__(self, seed, done=(0, 10, 14), opens=(4, 8, 16), noise=40, words=False):
        self.r = random.Random(seed); self.done, self.opens, self.noise = done, opens, noise; self.clock, self.bag = 100, []
        self.rows = [bytearray((b'\0\x0c' * 9)[:18] + b'\0' + self.r.randbytes(4)) for _ in range(200)]; self.world, self.rock = bytearray(self.r.randbytes(9000)), self.r.randbytes(5000)
        self.words = b'\0\1'.join(f'Mission {a} {b} completed'.encode() for a in ('Forest', 'Harbour', 'Mountain', 'Castle', 'River', 'Desert') for b in ('North', 'South', 'East', 'West', 'Tower', 'Gate')) if words else b''  # a file full of numbers can have words in it as well
        if words: self.world, self.rock = bytearray(x % 9 for x in self.world), bytes(x % 5 for x in self.rock)

    def play(self):
        self.clock += 300 + self.r.randrange(60)
        for _ in range(self.noise): self.world[self.r.randrange(9000)] = self.r.randrange(9 if self.words else 256)
        for _ in range(self.r.randrange(3)): self.bag.insert(self.r.randrange(len(self.bag) + 1), self.r.randrange(1000, 9999))

    def flip(self, n, places):
        for c in places: self.rows[n][c] = 1

    def raw(self):
        part = lambda tag, b: tag + struct.pack('<I', len(b)) + b
        return b'MADEUPSV\1\0\0\0' + part(b'CLCK', struct.pack('<Qff', self.clock, self.r.uniform(-9, 9), self.r.uniform(-9, 9))) + part(b'BAGS', b''.join(struct.pack('<HHI', x, 1, 0) for x in self.bag)) + part(b'NAME', self.words) + part(b'ROCK', self.rock) + part(b'QSTD', b''.join(map(bytes, self.rows))) + part(b'WRLD', bytes(self.world)) + b'ENDS'


class Learning(unittest.TestCase):
    def playthrough(self, seed, quests=30, others=10, unticked=0, go=1, **shape):
        """(right, wrong) after a playthrough. others: things ticked that the save knows nothing about. go: so many quests between two saves."""
        c = Learn.Playing('test_a_whole_playthrough'); c.setUp(); self.addCleanup(c.doCleanups); g, r, N = Quests(seed, **shape), random.Random(seed), Learn.N; c.begin(g.raw()); m = G.blank('Made Up')
        pick = r.sample(range(200), quests + unticked); todo = [('quest', q) for q in pick[:quests]] + [('other', i) for i in range(others)] + [('quiet', q) for q in pick[quests:]] + [('', 0)] * quests; r.shuffle(todo); left = [q for k, q in todo if k in ('quest', 'quiet')]; wait = []
        for n, (k, q) in enumerate(todo):
            g.play()
            if k in ('quest', 'quiet'):
                left.remove(q); g.flip(q, g.done)
                for x in r.sample(left, min(len(left), r.randrange(3))) if g.opens else (): g.flip(x, g.opens)
            if k == 'quest': wait.append((f'q-{q}', f'Quest number {q}'))
            if k == 'other': wait.append((f'x-{q}', f'{r.choice(["Kill 20 of them", "Win the long race", "A quest of another sort"])} {q}'))
            if go > 1 and 0 < sum(w[0][0] == 'q' for w in wait) < go and n < len(todo) - 1: continue
            c.save(g.raw())
            for w in wait: c.tick(*w, by='steam' if r.random() < .3 else 'hand')
            wait = []
            if n % 12 == 11 or n == len(todo) - 1:
                files = [K.source(f) for f in K.get(N.to_token(1))['files']]; raw = c.file.read_bytes(); G.clues(m, N.notes(1), files, raws={G.where_of(files[0]): raw}); m = G.check(m)
        if shape.get('words'): self.assertEqual(files[0]['format'], 'lines')  # and its places still have to be read as numbers
        right = wrong = 0; start = raw.index(b'QSTD') + 8
        for i, f in m['facts'].items():
            if not f['places']: continue
            at = {a for s in P.explain(G.as_reader(m, {i: f['places']}))['sources'] for _, _, a, _ in P.spots(P.unpack(raw, s['unpack']), s)}; q = int(f['name'].split()[-1])
            if f['name'].startswith('Quest number') and at and at <= {(start + q * 23 + c) * k for c in g.done for k in (1, 8)}: right += 1
            else: wrong += 1
        return right, wrong

    def test_several_places_for_one_quest(self):
        for seed in (3, 8):
            right, wrong = self.playthrough(seed); self.assertEqual(wrong, 0, seed); self.assertGreaterEqual(right, 20, seed)
        right, wrong = self.playthrough(5, done=(0, 4, 10, 14), opens=(), words=True); self.assertEqual(wrong, 0); self.assertGreaterEqual(right, 20)

    def test_never_a_guess(self):
        self.assertEqual(self.playthrough(4, unticked=6)[1], 0)  # some quests are never ticked
        self.assertEqual(self.playthrough(6, go=3), (0, 0))      # three quests between two saves: which is which can't be said

    def test_which_comes_last(self):
        """In a row that has "can be done" as well as "is done", being done is what comes last."""
        when = {n * 20 + 3: n for n in range(1, 9)} | {n * 20 + 9: n + r for n, r in zip(range(1, 9), (3, 1, 5, 2, 4, 6, 2, 3))}; self.assertEqual((R.earlier(23, 29, 20, when), R.earlier(29, 23, 20, when)), (1, -1)); self.assertEqual(R.earlier(23, 29, 20, {23: 1, 29: 2}), 0)

    def test_taking_back_one(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            U.FOLDER = Path(t); names = ['a-1', 'a-2', 'b-1']; now = {'k': json.dumps({'done': {'mine': 1, 'a-1': 5, 'a-2': 6}, 'list': ['x', 'a-1', 'a-2']})}
            U.note(1, 'T', {'k': json.dumps({'done': {'mine': 1}, 'list': ['x']})}, now, names); after = {'k': json.dumps({**json.loads(now['k']), 'more': {'b-1': True}})}; U.note(1, 'T', now, after, names)
            self.assertEqual([x['id'] for x in U.recent(1, 'T', {})], ['b-1', 'a-2', 'a-1']); self.assertEqual([x['id'] for x in U.recent(1, 'T', {}, ['b-1'])], ['a-2', 'a-1'])
            got, found = U.untick(1, 'T', after, 'a-1'); self.assertTrue(found); self.assertEqual(json.loads(got['k']), {'done': {'mine': 1, 'a-2': 6}, 'list': ['x', 'a-2'], 'more': {'b-1': True}})
            got, found = U.untick(1, 'T', got, 'b-1'); self.assertTrue(found); self.assertNotIn('b-1', got['k']); self.assertEqual(U.untick(1, 'T', got, 'mine'), (got, False)); got, many = U.take_back(1, 'T', got); self.assertEqual((json.loads(got['k'])['done'], many), ({'mine': 1}, 1))
            U.note(2, 'T', {}, {'k': json.dumps({'done': {'a-1': 1, 'a-2': 1}, 'v': 1})}, names); got, found = U.untick(2, 'T', {'k': json.dumps({'done': {'a-1': 1, 'a-2': 1}, 'v': 1})}, 'a-2'); self.assertEqual((json.loads(got['k'])['done'], found), ({'a-1': 1}, True))  # everything came in one go



class Percentages(unittest.TestCase):
    def test_a_guide_and_the_dashboard_say_the_same(self):
        """All of them round down, as a guide does. So 100% only ever means finished."""
        home = Path(__file__).resolve().parent.parent / 'dashboard'; app, page = (home / 'friends.py').read_text(encoding='utf-8'), (home / 'static/app.js').read_text(encoding='utf-8'); space = {'math': math}
        exec(app[app.index('def v71_guide_overall_pct'):app.index('# What a linked friend may see of this library.')], space); count = lambda n, of: space['v71_guide_overall_pct']({'core': {'done': n, 'total': of}})
        pairs = [(n, of) for of in range(1, 130) for n in range(of + 1)]; want = [100 * n // of for n, of in pairs]; self.assertEqual([count(*x) for x in pairs], want)
        lines = [next(x for x in text.splitlines() if x.startswith(start)) for text, start in ((page, 'const wholePercent='), ((home / 'guidepage.py').read_text(encoding='utf-8'), 'const clamp='))]
        got = json.loads(subprocess.run(['node', '-'], input='\n'.join(lines) + f'\nconst p={json.dumps(pairs)};console.log(JSON.stringify([p.map(x=>wholePercent(...x)),p.map(([n,of])=>clamp(100*n/of))]))', capture_output=True, text=True, encoding='utf-8', check=True).stdout); self.assertEqual(got, [want, want])

class InTheDashboard(X.InTheDashboard):
    test_a_without_ai = test_b_with_ai = test_c_a_better_map_is_offered_once = test_d_mapping_asks_and_playing_does_not = test_e_out_of_an_old_guide = test_f_somebody_knows_more = None

    def put(self, i, page): self.d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(page).decode()})

    def test_the_strip(self):
        d = self.d; full = G.check({**self.shared, 'facts': {**self.shared['facts'], 'side/kite': {'name': 'A kite', 'kind': 'side', 'places': [[0, 'mission', 4]]}, 'side/owl': {'name': 'Find the owl', 'kind': 'side', 'places': [[0, 'mission', 21]]}}}); d.api('/maps', {'do': 'paste', 'game': 'Paper Comets', 'text': json.dumps(self.shared)})
        rows = d.api('/build/map?game=Paper%20Comets')['rows'] + d.api('/build/read', {'game': 'Paper Comets', 'what': 'list', 'text': 'Kite - A kite\nOwl - Find the owl'})['rows']; made = d.api('/build/make', {'game': 'Paper Comets', 'type': 'completionist', 'voice': 'epic', 'rows': rows}); i = d.add('Paper Comets'); self.put(i, made['html'].encode()); play = lambda **b: d.api(f'/items/{i}/play', b or None)
        page = d.raw(f'/walkthrough/{i}')[0].decode(); self.assertIn('id="strip-options"', page); self.assertIn('/static/guidebar.css?look=', page); self.assertEqual(page.count('role="status"'), 2)  # one line, and the short messages
        css = lambda q: d.raw('/static/guidebar.css?' + q)[0].decode(); light, dark, plum = css('look=creator&mode=light'), css('look=creator&mode=dark'), css('look=7a3b69-f3eef8&mode=light'); self.assertIn('background:#2e463a', dark); self.assertNotIn('.win,.opts{border:1px solid #e8e9df;background:#fffcf6', dark); self.assertNotIn('#2e463a', plum); self.assertIn('#2e463a', light)
        away = {'X-Forwarded-For': '100.64.0.9'}; got = json.loads(d.raw(f'/api/items/{i}/play', {'do': 'check'}, headers=away)[0]); self.assertEqual((sum(x['value'] for x in got['matches']), got['place']), (2, ''))  # from a phone too, and it isn't told where the game is
        ids = {x['name']: x['id'] for x in got['matches']}; play(do='on', skip=[ids['The 1 comet']]); self.assertEqual(set(play()['items']), {ids['The 2 comet']}); play(do='off'); self.assertEqual(play(do='check')['skip'], [ids['The 1 comet']]); play(do='on', skip=[ids['The 1 comet']])
        # one that ticked wrong: it unticks, and stays that way
        key = made['code'] + '-tracker-v1'; two = ids['The 2 comet']; before, after = ({key: json.dumps({'done': x})} for x in ({'mine': 1}, {'mine': 1, two: 2})); d.api(f'/items/{i}/guide-progress', {'storage': after, 'progress': {'mode': 'game', 'core': None, 'optional': None, 'episodes': None, 'core_pct': 1, 'gamerscore': {'earned': 1, 'total': 10}, 'achievements': [{'id': two, 'title': 'x', 'points': 1}]}, 'play': True})
        play(do='did', before=before, after=after); last = play(do='last')['ticks']; self.assertEqual([(x['id'], x['name']) for x in last], [(two, 'The 2 comet')]); self.assertEqual(play(do='wrong', id=two), {'unticked': True}); now = play(); self.assertEqual((now['on'], now['items']), (True, {})); self.assertEqual(play(do='last')['ticks'], [])
        self.assertEqual(d.fails(f'/items/{i}/play', {'do': 'wrong', 'id': 'nothing'})[0], 400); self.assertEqual(d.fails(f'/items/{i}/play', {'do': 'unlearn'}, headers=away)[0], 403); self.assertEqual(d.fails(f'/items/{i}/play', {'do': 'map', 'text': '{}'}, headers=away)[0], 403)
        # more is ready: only the new ones, and it goes on ticking whatever the answer is
        self.assertEqual(d.fails(f'/items/{i}/play', {'do': 'more'})[0], 400); d.api('/maps', {'do': 'paste', 'game': 'Paper Comets', 'text': json.dumps(full)}); self.assertEqual(play()['better'], 2); new = play(do='more')['matches']; self.assertEqual(sorted(x['name'].split(' - ')[0] for x in new), ['Kite', 'Owl']); self.assertTrue(play()['on'])
        self.g.done = {1, 2, 4, 21}; self.write(); owl = next(x['id'] for x in new if x['name'].startswith('Owl')); play(do='add', skip=[owl]); now = play(); self.assertEqual((now['on'], now['better']), (True, 0)); self.assertTrue(Learn.T_until(lambda: any(x['name'].startswith('Kite') and play()['items'].get(x['id']) for x in new))); now = play(); self.assertNotIn(owl, now['items']); self.assertNotIn(two, now['items'])
        self.assertEqual(d.fails(f'/items/{i}/play', {'do': 'add', 'skip': []})[0], 400)

    def test_ticked_by_hand(self):
        """Enough is known about the game, but its guide can't read a save. It's said, and there's a way to one that can, without AI."""
        d = self.d; i = d.add('Hand Comets'); page = Own.guide(); start = page.index(b'<script type="application/json" id="play-sync"'); page = page[:start] + page[page.index(b'</script>', start) + 9:]; self.put(i, page.replace(b'SaveSync', b'Other')); play = lambda **b: d.api(f'/items/{i}/play', b or None)
        now = play(); self.assertEqual((now['follows'], now['ready'], now['ask']), (False, 0, False)); m = X.game_map(range(1, 7), 'Comet {}'); d.api('/maps', {'do': 'paste', 'game': 'Hand Comets', 'text': json.dumps({**m, 'game': 'Hand Comets'})}); ways = d.data / 'play-maps/ways/ways.json'; ways.parent.mkdir(parents=True, exist_ok=True); had = json.loads(ways.read_text()) if ways.is_file() else {}
        ways.write_text(json.dumps({**had, G.key_of('Hand Comets'): {'links': {'pc': {f'pc-ach-{n:04}': f'story/comet-{n}' for n in range(1, 7)}}}}))  # as it is written down when what was ticked is worked out
        self.assertEqual(play()['ready'], 6)
        got = d.api('/remake', {'item': i, 'do': 'count', 'out': [], 'anyway': [], 'add': []}); self.assertGreaterEqual(got['auto'], 5); d.api('/remake', {'item': i, 'do': 'build', 'out': [], 'anyway': [], 'add': [], 'voice': 'own'}); self.assertGreaterEqual(len(play(do='check')['matches']), 5)
        self.put(i, page.replace(b'SaveSync', b'Other')); d.api('/maps', {'do': 'no', 'item': i}); self.assertEqual(play()['ready'], 0)

    def test_how_each_game_is_doing_and_what_an_ai_gives_back(self):
        d = self.d; d.api('/maps', {'do': 'paste', 'game': 'Paper Comets', 'text': json.dumps(self.shared)}); i = d.add('Paper Comets'); away = {'X-Forwarded-For': '100.64.0.9'}; play = lambda **b: d.api(f'/items/{i}/play', b or None); got = lambda n=i: (d.api(f'/maps/games?item={n}')['games'] or [None])[0]
        self.assertIsNone(got())  # no guide yet
        rows = d.api('/build/map?game=Paper%20Comets')['rows'] + d.api('/build/read', {'game': 'Paper Comets', 'what': 'list', 'text': 'Kite - A kite\nOwl - Find the owl\nBell - Ring it'})['rows']; made = d.api('/build/make', {'game': 'Paper Comets', 'type': 'completionist', 'voice': 'epic', 'rows': rows}); self.put(i, made['html'].encode())
        ids = [a['id'] for a in Own.D.block(made['html'].encode(), 'guide-data')['achievements']]; old = json.loads(P.SLOT.search(made['html'].encode()).group(1)); auto = set(P.covers(P.understand(old))); new = [x for x in ids if x not in auto]; can = len(auto)
        now = got(); self.assertEqual((now['state'], now['auto'], now['total'], now['on'], now['can']), ('off', can, len(ids), False, True)); hand = d.add('By Hand'); page = Own.guide(); start = page.index(b'<script type="application/json" id="play-sync"'); page = page[:start] + page[page.index(b'</script>', start) + 9:]; self.put(hand, page.replace(b'SaveSync', b'Other')); self.assertEqual((got(hand)['state'], got(hand)['auto']), ('hand', 0))
        self.assertLessEqual({'Paper Comets', 'By Hand'}, {x['title'] for x in d.api('/maps/games')['games']}); self.assertFalse(json.loads(d.raw('/api/maps/games', headers=away)[0])['here'])
        play(do='check'); play(do='on', skip=[], learn=True); now = got(); self.assertEqual((now['state'], now['auto']), ('learning', can))
        # what an AI gives back has to have everything that was in the old one, and only what's new is looked at
        full = G.check({**self.shared, 'facts': {**self.shared['facts'], 'side/kite': {'name': 'A kite', 'kind': 'side', 'places': [[0, 'mission', 4]]}, 'side/owl': {'name': 'Find the owl', 'kind': 'side', 'places': [[0, 'mission', 21]]}}}); block = lambda links: json.dumps(G.block(full, links, {k: k for k in links})); more = {**old['links'], new[0]: 'side/kite', new[1]: 'side/owl'}
        ask = lambda text, **k: d.fails(f'/items/{i}/play', {'do': 'got', 'text': text}, **k); self.assertEqual([ask(block(more), headers=away)[0], ask('no map here')[0], ask('{"version": 3}')[0]], [400] * 3); self.assertIn('leaves out 1 that ticks itself', str(ask(block(dict(list(more.items())[1:])))))
        self.assertEqual(d.fails(f'/items/{i}/play', {'do': 'add', 'skip': []})[0], 400)  # nothing was looked at so far
        self.assertEqual({x['id'] for x in play(do='got', text='Here you go:\n```json\n' + block(more) + '\n```')['matches']}, set(new[:2])); self.assertEqual(got()['auto'], can); play(do='add', skip=[new[1]]); now = got(); self.assertEqual((now['auto'], now['on'], now['state']), (can + 1, True, 'learning'))
        play(do='off'); self.assertEqual(play(do='got', text=block(more)), {'off': True}); self.assertEqual((got()['state'], play()['on']), ('off', False))  # not on: it goes in, and turning it on asks the usual question
        d.api('/maps', {'do': 'drop', 'game': 'Paper Comets'})


class Lately(unittest.TestCase):
    """Latest unlocks: everybody in one list, and only what a friend shares."""
    @classmethod
    def setUpClass(cls): cls.me, cls.ada, cls.bo = (T.Dashboard(n) for n in ('Jess', 'Ada', 'Bo')); cls.me.api('/friends/address', {'url': f'http://127.0.0.1:{cls.me.peer}/', 'open_port': False})
    @classmethod
    def tearDownClass(cls):
        for d in (cls.me, cls.ada, cls.bo): d.close()

    def test_everybody_in_one_list(self):
        me, ada, bo = self.me, self.ada, self.bo; mine = me.add('Salt Harbour'); me.guide(mine, [('One', 10), ('Two', 20.5)]); me.add('A Book', type='books', status='Completed', completed_date='2026-05')
        for d, g in ((ada, 'Night Shift'), (bo, 'Low Tide')): d.guide(d.add(g), [(f'{g} 1', 15)])
        secret = ada.add('Hush', private='yes', status='Completed', completed_date='2026-06-01'); ada.guide(secret, [('Nobody knows', 5)]); bo.add('A Film', type='movies', status='Completed', completed_date='2026-07-01')
        for d in (ada, bo): d.api('/friends/accept', {'code': me.api('/friends/invite', {'name': 'x'})['code']}); d.api(f"/friends/{d.api('/friends')['friends'][0]['id']}/sync", {})
        people = me.api('/unlocks')['people']; self.assertEqual([p['name'] for p in people], ['Jess', 'Ada', 'Bo']); self.assertEqual(people[0]['id'], 'self'); self.assertEqual({(u['title'], u['achievement'], u['points']) for u in people[0]['unlocks']}, {('Salt Harbour', 'One', 10), ('Salt Harbour', 'Two', 20.5)})
        self.assertEqual([(f['title'], f['type'], f['date']) for f in people[0]['finished']], [('A Book', 'books', '2026-05')]); self.assertEqual({u['achievement'] for u in people[1]['unlocks']}, {'Night Shift 1'}); self.assertNotIn('Hush', json.dumps(people)); self.assertEqual([f['title'] for f in people[2]['finished']], ['A Film'])
        self.assertTrue(all(u['date'] for p in people for u in p['unlocks'])); self.assertEqual(len(me.api('/unlocks?most=1')['people'][0]['unlocks']), 1)
        self.assertEqual(me.api(f'/unlocks?about={mine}'), {'about': {}}); own = me.add('Own'); page = Own.guide(); me.api(f'/items/{own}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(page).decode()}); about = me.api(f'/unlocks?about={own}')['about']; self.assertTrue(about and all(isinstance(v, str) and v for v in about.values())); self.assertEqual(me.api('/unlocks?about=99999'), {'about': {}})
        me.api('/profile', {'features': {'achievements': False, 'friends': True}}); people = me.api('/unlocks')['people']; self.assertEqual([len(p['unlocks']) for p in people], [0, 0, 0]); self.assertEqual(len(people[2]['finished']), 1); me.api('/profile', {'features': {'achievements': True, 'friends': False}}); self.assertEqual(len(me.api('/unlocks')['people']), 1)


class YourScore(unittest.TestCase):
    def test_it_remembers_whether_it_shows(self):
        d = T.Dashboard('Jess'); self.addCleanup(d.close); self.assertIs(d.api('/profile')['score_hidden'], False); self.assertIs(d.api('/profile', {'score_hidden': True})['score_hidden'], True); self.assertIs(d.api('/profile', {'name': 'Jess'})['score_hidden'], True); self.assertIs(d.api('/profile', {'score_hidden': False})['score_hidden'], False)


class HomePage(unittest.TestCase):
    def test_blocks_and_championships(self):
        d = T.Dashboard('Jess'); self.addCleanup(d.close); self.assertEqual((d.api('/profile')['home'], d.api('/profile')['feed']['away']), ([], []))
        got = d.api('/profile', {'home': [{'key': 'friends', 'off': True}, {'key': 'totals'}, {'key': 'friends'}, {'key': '<script>'}, 'x', {'key': 'recent', 'off': 'yes'}]})['home']; self.assertEqual(got, [{'key': 'friends', 'off': True}, {'key': 'totals', 'off': False}, {'key': 'recent', 'off': False}])
        self.assertEqual(d.api('/profile')['home_hide'], []); self.assertEqual(d.api('/profile', {'home_hide': ['Kids', 'kids ', 5, 'Work\nHome', '']})['home_hide'], ['Kids', 'Work', 'Home']); d.api('/statuses', {'action': 'category', 'old': 'work', 'name': 'Office'}); self.assertEqual(d.api('/profile')['home_hide'], ['Kids', 'Office', 'Home']); d.api('/statuses', {'action': 'category', 'old': 'Kids', 'name': ''}); self.assertEqual(d.api('/profile')['home_hide'], ['Office', 'Home'])  # hidden by category (#71)
        self.assertEqual(d.api('/profile', {'name': 'Jess'})['home'], got); self.assertEqual(d.api('/profile', {'home': None})['home'], [])
        self.assertEqual(d.api('/profile', {'feed': {'away': ['0123456789abcdef', 'x', 7, '0123456789abcdef']}})['feed'], {'libraries': None, 'who': '', 'away': ['0123456789abcdef']})

    def test_the_page_and_the_server_know_the_same_blocks(self):
        import re, layout
        page = (Path(__file__).resolve().parent.parent / 'dashboard/static/home.js').read_text(encoding='utf-8'); part = page[page.index('const BLOCKS={'):page.index('function homeBlocks')]; self.assertEqual(tuple(re.findall(r"(?:^|[ ,])(\w+):\['", part, re.M)), layout.BLOCKS)


class Icons(unittest.TestCase):
    """One list of emoji and signs for everything the dashboard picks itself."""
    HOME = Path(__file__).resolve().parent.parent / 'dashboard/static'

    def test_every_icon_is_there(self):
        import re
        marks = (self.HOME / 'marks.js').read_text(encoding='utf-8'); have = dict(re.findall(r"(\w+):'([^'<]+)'", marks.split('const DRAWN=')[0])); drawn = marks.split('const DRAWN=')[1].split('const markIn=')[0]
        self.assertEqual(set(have), set(re.findall(r"(\w+):'", drawn))); self.assertEqual(set(re.findall(r"\w+:'(\w+)'", drawn)) - set(re.findall(r"(\w+):'<", drawn)), set())
        self.assertGreater(len(have), 50); page = (self.HOME / 'index.html').read_text(encoding='utf-8'); used = set(re.findall(r'data-mark="(\w+)"', page))
        for f in self.HOME.glob('*.js'):
            if f.name != 'marks.js': used |= set(re.findall(r"\bmark\('(\w+)'\)", f.read_text(encoding='utf-8')))
        moods = (self.HOME / 'moods.js').read_text(encoding='utf-8'); used |= set(re.findall(r"\{icon:'([^']*)'", moods)) | {'games', 'books', 'movies', 'shows'}; self.assertEqual(used - set(have), set()); self.assertEqual(set(have) - used, set())
        # Every row in the menu has one, and no two are the same.
        menu = re.findall(r'class="nav-link[^>]*><span data-mark="(\w+)"', page); self.assertEqual(len(menu), page.count('class="nav-link')); self.assertEqual(len({have[k] for k in menu}), len(menu))

    def test_all_of_them_come_from_the_list(self):
        """Otherwise choosing the drawn ones would leave some emoji behind."""
        import re
        for f in [*self.HOME.glob('*.js'), self.HOME / 'index.html']:
            for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
                if f.name != 'marks.js' and 'const ICONS=' not in line: self.assertIsNone(re.search('[\U0001f300-\U0001faff]', line), f'{f.name}:{n}')

    def test_you_choose_the_style(self):
        d = T.Dashboard('Jess'); self.addCleanup(d.close); self.assertEqual(d.api('/profile')['icon_style'], 'emoji')
        self.assertEqual(d.api('/profile', {'icon_style': 'drawn'})['icon_style'], 'drawn'); self.assertEqual(d.api('/profile', {'name': 'Jess'})['icon_style'], 'drawn'); self.assertIn('data-icons="drawn"', d.get('/').decode() if hasattr(d, 'get') else __import__('urllib.request').request.urlopen(f'http://127.0.0.1:{d.port}/').read().decode())
        self.assertEqual(d.api('/profile', {'icon_style': '<b>'})['icon_style'], 'emoji')

    def test_a_late_list_never_undoes_a_change(self):
        """The list was asked for, then something was deleted, then the list from before arrived: it's asked for again (#84)."""
        app = (Path(__file__).parents[1] / 'dashboard/static/app.js').read_text(encoding='utf-8'); code = app[app.index('let changes=0;'):app.index('async function askServer(')]
        run = code + '''
let there=['a','b'],asked=0;const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function askServer(path,opts){if(opts.method==='DELETE'){await wait(5);if(opts.fail)throw Error('no');there=['b'];return {}}asked++;const list=[...there];await wait(asked===1?40:1);return {items:list}}
(async()=>{const late=api('/items');await wait(2);await api('/items/1',{method:'DELETE'});const first=(await late).items,twice=asked;asked=0;const calm=(await api('/items')).items;const other=await api('/other').then(()=>asked);
asked=0;const failing=api('/items');await api('/items/1',{method:'DELETE',fail:true}).catch(()=>{});await failing;console.log(JSON.stringify([first,twice,calm,other]))})();'''
        got = json.loads(subprocess.run(['node', '-'], input=run, capture_output=True, text=True, encoding='utf-8', check=True).stdout); self.assertEqual(got, [['b'], 2, ['b'], 2])

    def test_round_ticks_and_the_icon_of_a_guide(self):
        """Circles to tick an episode off with are a choice. A guide's tab has the dashboard's icon, with the look in its address (#69)."""
        d = T.Dashboard('Jess'); self.addCleanup(d.close); page = lambda p: d.open_.open(f'http://127.0.0.1:{d.port}{p}').read().decode()
        self.assertEqual(d.api('/profile')['tick_style'], 'square'); self.assertIn('data-ticks="square"', page('/')); self.assertEqual(d.api('/profile', {'tick_style': 'round'})['tick_style'], 'round'); self.assertIn('data-ticks="round"', page('/')); self.assertEqual(d.api('/profile', {'tick_style': 'x'})['tick_style'], 'square')
        i = d.add('Paper Comets'); d.guide(i, [('One', 10)]); icon = lambda: __import__('re').search(r'<link rel="icon"[^>]*favicon\.svg\?v=([^"]+)"', page(f'/walkthrough/{i}')).group(1); before = icon()
        self.assertIn(before, page('/')); d.api('/profile', {'theme': {'main': '#883355', 'back': '#fdf7ed'}}); self.assertNotEqual(icon(), before); self.assertIn(icon(), page('/'))


if __name__ == '__main__': unittest.main(verbosity=2)
