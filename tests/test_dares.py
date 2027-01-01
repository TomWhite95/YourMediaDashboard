#!/usr/bin/env python3
"""Adding a guide, and its dares: the pack, what kind of game it is, dealing, and answering them while you play. Run: python tests/test_dares.py"""
import base64, io, json, sys, unittest, urllib.error, urllib.parse, zipfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import addguide, banner, dares as D, test_dashboard as T

SHOOTER = ('First-person shooter', 'A 2003 first-person shooter game', 'It is a shooter.')
kind = lambda *a: D.read(*a, 'Wikipedia says so')
block = lambda *d: ('<html><script type="application/json" id="guide-dares" data-guide>' + json.dumps({'v': 1, 'dares': list(d)}) + '</script>').encode()


class DaresTest(unittest.TestCase):
    def test_the_pack(self):
        s = D.sections(); self.assertEqual(len(s), 60); self.assertGreater(sum(len(x['dares']) for x in s.values()), 3200)
        for key in s: self.assertEqual(len(D.deal({'keys': [key]}, 25, seed=2)), 25, key)
        for n, (name, keys, small) in enumerate(D.BOXES):
            for x in [None, *[a for a, _ in small]]: self.assertEqual(len(D.deal(D.told(n, x), 12, seed=3)), 12); self.assertEqual(D.box_of(D.told(n, x)), n, name)

    def test_what_kind_of_game(self):
        self.assertEqual(kind(*SHOOTER)['keys'][0], 'shooter'); self.assertEqual(D.says(kind(*SHOOTER)), 'It’s a shooter')
        self.assertIsNone(kind('', '', ''))
        flat = kind('Survival horror, Platform', 'Deadlight is a side-scrolling game', '')
        for seed in range(40): self.assertFalse(any(d['id'].startswith('world:') for d in D.deal(flat, 12, seed=seed)))
        street, full = kind('Association football', 'FIFA Street 2 is a street football', ''), kind('Association football', 'FIFA 22 is a football', '')
        for seed in range(40):
            self.assertFalse(any('fullpitch' in d['needs'] for d in D.deal(street, 12, seed=seed))); self.assertFalse(any('street' in d['needs'] for d in D.deal(full, 12, seed=seed)))

    def test_a_hand(self):
        k = kind(*SHOOTER)
        for seed in range(60):
            h = D.deal(k, 13, seed=seed); names = [t['title'].lower() for d in h for t in (d, d['spare'])]
            self.assertTrue(h[0]['sure']); self.assertEqual(len(set(names)), 26)
            for n in range(1, 14): self.assertLessEqual(sum(not d['sure'] for d in h[:n]), n * .4 + 1e-9)
        for total, want in ((31, [4, 2, 1]), (107, [13, 7, 4]), (618, [25, 12, 6])): self.assertEqual([D.how_many(o, total) for o in D.OFTEN], want)

    def test_while_you_play(self):
        k = kind(*SHOOTER); s = D.start('now', 107, 0, D.deal(k, 7, seed=5), k, False); told = []
        for done in range(1, 108):
            if e := D.ticked(s, done): told.append(e); D.press(s, 'yes')
        self.assertEqual(told, ['new', 'ask'] * 7); self.assertEqual(D.public(s)['done'], 7)
        s = D.start('now', 107, 0, D.deal(k, 7, seed=5), k, False)
        self.assertEqual((D.ticked(s, 50), D.ticked(s, 60, first=True), s['count']), ('', '', 0))   # a first sync deals nothing
        self.assertNotIn('title', json.dumps(D.public(s)))   # sealed

    def test_a_maybe_is_free_to_swap(self):
        k = {'keys': ['shooter'], 'clues': [], 'flat': False, 'street': False}
        for seed in range(300):
            s = D.start('now', 120, 0, D.deal(k, 12, seed=seed), k, False); m = next((d for d in s['hand'] if not d['sure'] and len(d['needs']) == 1), None)
            if m: break
        m['state'] = 'offered'; self.assertTrue(D.public(s)['now']['maybe']); self.assertEqual(D.press(s, 'swap'), 'new'); now = D.public(s)['now']
        self.assertTrue(D.current(s)['sure']); self.assertTrue(now['swap']); self.assertFalse(now['maybe'])   # and the normal one is still there
        self.assertEqual(D.press(s, 'swap'), 'new'); self.assertFalse(D.public(s)['now']['swap']); self.assertEqual(D.press(s, 'swap'), '')
        self.assertEqual(s['miss'], {m['needs'][0]: 1})

    def test_ignored_is_taken_on(self):
        k = {'keys': ['shooter'], 'clues': [], 'flat': False, 'street': False}; s = D.start('regular', 80, 0, D.deal(k, 10, seed=3), k, False); n = 0
        while D.ticked(s, n := n + 1) != 'new': pass
        now = D.public(s)['now']; self.assertFalse(now['taken']); self.assertTrue(0 < now['wait'] <= D.WAIT); yes = list(s['yes'])   # it comes about a minute later
        self.assertEqual(D.press(s, 'ignore'), ''); now = D.public(s)['now']; self.assertTrue(now['taken']); self.assertFalse(now['ask']); self.assertEqual(s['yes'], yes)   # says nothing about what's in the game
        was = now['title']; self.assertTrue(now['swap']); self.assertEqual(D.press(s, 'swap'), 'new'); now = D.public(s)['now']; self.assertNotEqual(now['title'], was); self.assertTrue(now['taken'])   # still theirs to do
        self.assertEqual(D.ticked(s, n := n + 1), 'ask'); now = D.public(s)['now']; self.assertTrue(now['ask'] and 0 < now['wait'] <= D.WAIT); turn = now['turn']
        self.assertEqual(D.press(s, 'ignore'), ''); self.assertEqual(D.ticked(s, n := n + 1), 'ask'); self.assertGreater(D.public(s)['now']['turn'], turn)   # no answer: asked again
        self.assertEqual(D.public(s)['past'], [])
        D.press(s, 'yes'); self.assertEqual(D.public(s)['done'], 1)
        self.assertEqual([(x['title'], x['done']) for x in D.public(s)['past']], [(now['title'], True)])   # a list of what's done, and nothing of what's sealed
        self.assertFalse(any(x['title'] in json.dumps(D.public(s)) for x in s['hand'] if x['state'] == 'sealed'))

    def test_dares_that_came_with_a_guide(self):
        p = D.sections()['shooter']['dares'][0]; own = lambda **more: {'title': 'Ok', 'text': 'Wave.', 'from': 'new', **more}
        good, wrong = D.in_guide(block({'title': p['title'], 'text': p['text'], 'from': 'pack', 'after': 'm03', 'spare': own(title='New one')}, own(title='Long', text='y' * 150), own(title='Bad', text='<b>no</b>'), {'title': 'Fake', 'text': 'Not in it', 'from': 'pack'}, {'title': p['title'], 'text': p['text'], 'from': 'pack'}, own()))
        self.assertEqual([d['title'] for d in good], [p['title'], 'Ok']); self.assertTrue(wrong)
        for raw in (b'<html></html>', b'<script id="guide-dares">{broken</script>', block()): self.assertEqual(D.in_guide(raw)[0], [])
        s = D.start('now', 20, 0, good, None, True); D.ticked(s, 5, ids=lambda i: False); self.assertEqual(D.current(s)['title'], 'Ok')   # the other one waits for its objective

    def test_the_finished_banner(self):
        raw = banner.page('The Ember & Ash', 'tea').decode(); self.assertIn('data-code="tea"', raw); self.assertIn('The Ember &amp; Ash', raw); self.assertNotIn('Game Name', raw)
        self.assertEqual(banner.code_for('The Ember and Ash', {banner.code_for('The Ember and Ash')}), banner.code_for('The Ember and Ash') + '2')


class InTheDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.d = T.Dashboard('Ann')
    @classmethod
    def tearDownClass(cls): cls.d.close()

    def add(self, title, **attrs): return self.d.api('/items', {'type': 'games', 'title': title, 'attrs': {'status': 'In-Progress', **attrs}})['item']['id']
    def guide(self, item, raw=None): return self.d.api(f'/items/{item}/walkthrough', {'filename': 'x-tracker.html', 'data': base64.b64encode(raw or (T.APP.parent / 'samples' / 'shadow-of-mordor-tracker.html').read_bytes()).decode()})
    def done(self, item, n): return self.d.api(f'/items/{item}/guide-progress', {'storage': {'x': '1'}, 'progress': {'mode': 'game', 'core': {'done': n, 'total': 107}, 'optional': None, 'episodes': None, 'core_pct': n, 'gamerscore': {'earned': n, 'total': 1000}, 'achievements': []}})

    def test_a_deal_play_and_answer(self):
        i = self.add('Lantern Road'); self.guide(i); self.done(i, 0); at = f'/items/{i}/dares'
        a = self.d.api(at + '?look=0'); self.assertEqual((a['dares'], [x['n'] for x in a['often']], len(a['boxes'])), (None, [13, 7, 4], 12))
        k = self.d.api(at, {'do': 'kind', 'box': 0, 'small': ''}); self.assertEqual(k['kind']['why'], 'Because you said so'); self.assertEqual(self.d.api(at + '?look=0')['box'], 0)   # remembered
        r = self.d.api(at, {'do': 'deal', 'often': 'regular'})['dares']; self.assertEqual((r['n'], r['now']), (13, None))
        last = self.d.api('/steam/news?after=-1')['last']; seen = []
        for n in range(1, 26):
            self.done(i, n); news = self.d.api(f'/steam/news?after={last}'); last = news['last']
            for e in news['news']: seen.append(e['dare']['show']); self.assertEqual(e['item'], i); self.d.api(at, {'do': 'press', 'what': 'yes', 'title': e['dare']['now']['title']})
        self.assertEqual(seen[:4], ['new', 'ask', 'new', 'ask']); self.assertGreaterEqual(self.d.api(at + '?look=0')['dares']['done'], 2)
        self.assertEqual(next(x for x in self.d.api('/items')['items'] if x['id'] == i)['guide_progress']['gamerscore'], {'earned': 25, 'total': 1000})   # never any points
        self.assertFalse(self.d.api(at, {'do': 'off'})['dares']['on']); self.assertTrue(self.d.api(at, {'do': 'on'})['dares']['on'])

    def test_b_another_guide_starts_without(self):
        i = self.add('Salt Harbour'); self.guide(i); self.d.api(f'/items/{i}/dares', {'do': 'kind', 'box': 11}); self.d.api(f'/items/{i}/dares', {'do': 'deal', 'often': 'rarely'})
        self.guide(i, (T.APP.parent / 'samples' / 'commandos-3-tracker.html').read_bytes()); self.assertIsNone(self.d.api(f'/items/{i}/dares?look=0')['dares'])

    def test_c_they_go_along_to_an_ai(self):
        for ai, where in (('claude', 'dares/any.txt'), ('copilot', '')):
            self.d.api('/status'); raw = self.d.open_.open(f'http://127.0.0.1:{self.d.port}/api/guide-builder?' + urllib.parse.urlencode({'game': 'Zzz Nobody Knows', 'ai': ai, 'achievements': 'custom', 'type': 'curated', 'voice': 'epic'})).read(); z = zipfile.ZipFile(io.BytesIO(raw)); names = z.namelist()
            text = next(z.read(n).decode() for n in names if n.endswith('06_My_Choices.md')); self.assertIn('guide-dares', text); self.assertIn('achievement-icons', text); self.assertIn('Stage 1 is done', text)
            self.assertTrue(any(n.endswith(where) for n in names) if where else '## The list of dares' in text)

    def test_d_a_game_that_came_with_a_guide_is_looked_up(self):
        import several
        several_find, several.find = several.find, lambda k, t, s=True: {'hits': [{'id': 'Q1', 'title': 'Deadlight'}, {'id': 'Q2', 'title': 'Deadlight: Director’s Cut'}]}
        try: self.assertEqual((several.surely('games', 'deadlight'), several.surely('games', 'Something else')), ('Q1', ''))
        finally: several.find = several_find

    def test_e_changed_before_it_is_on_a_game(self):
        # A guide from Steam that isn't on a game yet can be made your own first.
        row = lambda n: {'api': f'A{n}', 'title': f'Thing {n}', 'desc': f'Do thing {n}', 'hidden': False, 'percent': 50.0}
        import types; A = addguide.A; addguide.A = types.SimpleNamespace(profile=lambda: {'guide': {}})
        olds = addguide.steam.ready, addguide.steam.achievements, addguide.bulk.art, addguide.noai.from_steam
        rows = [{'id': '', 'title': f'Thing {n}', 'desc': f'Do thing {n}', 'kind': 'side', 'worth': 2, 'on': True, 'mine': False, 'why': '', 'parts': [], 'missable': False, 'hidden': False, 'win': False, 'api': f'A{n}', 'ref': '', 'official': None, 'points': 0} for n in range(12)]
        addguide.steam.ready, addguide.steam.achievements, addguide.bulk.art, addguide.noai.from_steam = lambda: True, lambda n: [row(x) for x in range(12)], lambda n: None, lambda got: [dict(r) for r in rows]
        try:
            whole = addguide.make({'from': 'steam', 'id': 77, 'title': 'Salt Harbour'}, lambda raw, art: raw); self.assertIn('data', whole)
            first = addguide.make({'from': 'steam', 'id': 77, 'title': 'Salt Harbour', 'keep': True}, lambda raw, art: raw); self.assertEqual(sorted(first), ['count', 'token']); raw = addguide.kept(first['token'])
            import remake
            g = remake.Guide(raw); self.assertEqual(len(g.rows), 12); out = [g.rows[0]['id']]; got = remake.count(g, out, [], [], True); self.assertEqual((got['count'], got['total'], got['auto']), (11, 1000, 11))
            for _ in range(4): addguide.make({'from': 'steam', 'id': 77, 'title': 'Salt Harbour', 'keep': True}, lambda raw, art: raw)   # only the last few are kept
            self.assertRaises(ValueError, addguide.kept, first['token'])
        finally: addguide.steam.ready, addguide.steam.achievements, addguide.bulk.art, addguide.noai.from_steam = olds; addguide.A = A
        with self.assertRaises(urllib.error.HTTPError): self.d.api('/remake?made=' + urllib.parse.quote('../../data'))

    def test_g_ignored_and_then_pressed(self):
        # Nobody answered, so it's theirs to do. A page that still shows it as new can't finish it by taking it on.
        i = self.add('Lantern Cove'); self.guide(i); self.done(i, 0); at = f'/items/{i}/dares'; self.d.api(at, {'do': 'kind', 'box': 0, 'small': ''}); self.d.api(at, {'do': 'deal', 'often': 'regular'}); n = 0
        while not (now := self.d.api(at + '?look=0')['dares']['now']): self.done(i, n := n + 1)
        press = lambda what, **more: self.d.api(at, {'do': 'press', 'what': what, 'title': now['title'], **more})['dares']
        self.assertTrue(press('ignore')['now']['taken']); r = press('yes', **{'as': 'new'}); self.assertEqual((r['done'], r['now']['taken']), (0, True)); self.assertEqual(press('yes', **{'as': 'taken'})['done'], 1)

    def test_f_the_bar_has_the_cover(self):
        i = self.d.api('/items', {'type': 'games', 'title': 'Salt Harbour', 'attrs': {'status': 'In-Progress'}, 'image_data': 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'0' * 40).decode()})['item']
        self.assertEqual(self.d.api(f"/items/{i['id']}/icon"), {'icon': '', 'colour': '', 'cover': i['cover']}); self.assertTrue(i['cover'].startswith('/'))


if __name__ == '__main__': unittest.main()
