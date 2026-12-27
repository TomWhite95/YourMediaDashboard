#!/usr/bin/env python3
"""Guides for many Steam games at once, against the stand-in for Steam. Run: python tests/test_bulk.py"""
import base64, json, os, re, struct, sys, time, unittest, zlib
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import test_dashboard as T, test_steam as S

until, ME, KEY = S.until, S.ME, S.KEY
STORY = [(f'S{n}', f'Chapter {n}', f'Complete chapter {n}') for n in range(1, 7)] + [('END', 'Journey’s End', 'Complete the game')]
FULL = STORY + [('ALL', 'Hoarder', 'Collect all 40 relics'), ('HARD', 'Iron Will', 'Finish the game on Hard difficulty'), ('NET', 'Good Company', 'Win 10 online matches'), ('LVL', 'Seasoned', 'Reach level 30')]
ODD = [('A', 'Fishmonger', 'Catch 50 fish'), ('B', 'Packrat', 'Collect every hat'), ('C', 'Moneybags', 'Earn 10,000 coins'), ('D', 'Tall Order', 'Reach level 20')]


def picture(w, h, rgba):
    row = b'\0' + bytes(rgba) * w; chunk = lambda k, d: struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(row * h)) + chunk(b'IEND', b'')


class Many(S.FakeSteam):
    owned = [(700, 'Salt Harbour', 600), (701, 'Paper Kites', 90), (702, 'Odd Jobs', 0), (703, 'Quiet Room', 30), (704, 'Broken Pump', 10), (705, 'My Own Way', 100)]
    lists = {700: FULL, 701: FULL, 702: ODD, 704: FULL, 705: FULL}; got = {700: {'S1': 1700000000, 'S2': 1700100000, 'ALL': 1700200000}}
    busy, bad, asked, slow, have, playing, valid = 0, {704}, [], 0, {}, 0, True

    def do_GET(self):
        url = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(url.query).items()}; me = type(self); app = int(q.get('appid', '0') or 0)
        if '/assets/steam/apps/' in url.path:
            app = int(url.path.split('/')[4]); name = url.path.split('/')[5]; me.asked.append((url.path, self.path, self.headers.get('x-webapi-key')))
            return self.send(picture(192, 62, (40, 70, 110, 255)), kind='image/png') if name == 'library_hero.jpg' and app != 702 else self.send(picture(64, 24, (255, 240, 200, 255)), kind='image/png') if name == 'logo.png' and app == 700 else self.send(b'', 404)
        if 'GetSchemaForGame' in url.path or 'GetPlayerAchievements' in url.path:
            me.asked.append((url.path, self.path, self.headers.get('x-webapi-key'))); time.sleep(me.slow)
            if me.busy: me.busy -= 1; return self.send(b'', 429)
            if app in me.bad: return self.send(b'', 500)
            rows = me.lists.get(app, [])
            return self.send(json.dumps({'game': {'availableGameStats': {'achievements': [{'name': a, 'displayName': n, 'description': d, 'hidden': 0} for a, n, d in rows]}} if rows else {}} if 'Schema' in url.path else
                                        {'playerstats': {'achievements': [{'apiname': a, 'achieved': int(a in me.got.get(app, {})), 'unlocktime': me.got.get(app, {}).get(a, 0)} for a, *_ in rows]}}).encode())
        super().do_GET()


class BulkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        S.FakeSteam, kept = Many, S.FakeSteam; cls.server = S.fake(); S.FakeSteam = kept
        cls.d = T.Dashboard('Ann'); d = cls.d; url = d.api('/steam/login', {})['url']; d.open_.open(url, timeout=20).read()
        d.api('/steam/key', {'key': KEY}); d.api('/steam/import', {'games': [{'appid': a, 'do': 'keep'} for a, *_ in Many.owned]}); cls.ids = {i['title']: i['id'] for i in d.api('/items')['items']}
        cls.own = '<!DOCTYPE html><html data-code="mine"><head><title>x</title></head><body>My own guide</body></html>'
        d.api(f'/items/{cls.ids["My Own Way"]}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(cls.own.encode()).decode()})

    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.server.shutdown()

    def item(self, t): return next(x for x in self.d.api('/items')['items'] if x['title'] == t)
    def job(self): return self.d.api('/build/steam/job')
    def done(self): return until(lambda: (lambda j: not j['left'] and j)(self.job()), 60)
    def page(self, t): src = re.search(r'src="(/walkthrough-files/[^"]+)"', self.d.raw(f'/walkthrough/{self.ids[t]}')[0].decode()).group(1); return self.d.raw(src)[0].decode()
    def data(self, t): return json.loads(re.search(r'id="guide-data"[^>]*>(.*?)</script>', self.page(t), re.S).group(1))
    def start(self, titles, **how): return self.d.api('/build/steam/start', {'items': [self.ids[t] for t in titles], **how})

    def test_a_all_of_them(self):
        page = self.d.api('/build/steam'); self.assertTrue(page['ready']); self.assertEqual({g['id']: g['guide'] for g in page['games']}, {i: 'own' if t == 'My Own Way' else '' for t, i in self.ids.items()})
        self.assertIn('at least one', self.d.fails('/build/steam/start', {'items': []})[1]); self.assertIn('a guide already', self.d.fails('/build/steam/start', {'items': [self.ids['My Own Way']]})[1])
        j = self.start(self.ids, type='main-story', voice='epic'); self.assertEqual(j['total'], 5); self.assertIn('still busy', self.d.fails('/build/steam/start', {'items': [self.ids['Paper Kites']]})[1])
        j = self.done(); self.assertEqual((j['made'], j['undo'], [g['title'] for g in j['none']], [g['title'] for g in j['failed']], [g['title'] for g in j['wider']]), (3, 3, ['Quiet Room'], ['Broken Pump'], ['Odd Jobs']))
        salt = self.data('Salt Harbour'); self.assertEqual((salt['type'], salt['voice'], salt['appid'], sum(a['points'] for a in salt['achievements'])), ('main-story', 'epic', 700, 1000))
        self.assertEqual({a['title'] for a in salt['achievements']}, {t for _, t, _ in STORY}); self.assertEqual(len(self.data('Odd Jobs')['achievements']), 4)
        # What Steam says is unlocked is ticked at once, dated when it happened, and isn't announced as new.
        got = self.item('Salt Harbour')['guide_progress']; self.assertEqual({a['title'].split(' - ')[0] for a in got['achievements']}, {'Chapter 1', 'Chapter 2'}); self.assertGreater(got['gamerscore']['earned'], 0); self.assertEqual(self.d.api('/steam/news?after=0')['news'], [])
        self.assertTrue(all(a['date'].startswith('2023-11') for a in self.d.api('/achievements')['achievements']))
        self.assertIn('My own guide', self.page('My Own Way'))
        # Steam's wallpaper and logo, and none where there is none.
        art = lambda t: json.loads(re.search(r'id="hero-art-data"[^>]*>(.*?)</script>', self.page(t), re.S).group(1)); self.assertEqual([sorted(set(art(t)) - {'savedAt'}) for t in ('Salt Harbour', 'Paper Kites', 'Odd Jobs')], [['logo', 'wall'], ['wall'], []])
        self.assertEqual({k for p, _, k in Many.asked if '/assets/' in p}, {None})

    def test_b_trying_again(self):
        Many.bad = set(); self.d.api('/build/steam/retry', {}); j = self.done(); self.assertEqual((j['made'], j['failed']), (4, [])); self.assertIn('bulk', self.data('Broken Pump'))

    def test_c_in_another_style(self):
        d, i = self.d, self.ids['Salt Harbour']; before = self.data('Salt Harbour'); ticks = {'own-salt-harbour-v1': '{"kept":1}'}; score = self.item('Salt Harbour')['guide_progress']
        d.api(f'/items/{i}/guide-progress', {'storage': ticks, 'progress': score})
        self.assertEqual({g['guide'] for g in d.api('/build/steam')['games']}, {'bulk', 'own', ''})
        self.start(['Salt Harbour', 'Quiet Room'], type='completionist', online=True, art=False); j = self.done(); self.assertEqual((j['made'], j['undo'], len(j['none'])), (1, 0, 1))
        now = self.data('Salt Harbour'); self.assertEqual(len(now['achievements']), len(FULL)); self.assertEqual({a['api']: a['id'] for a in before['achievements']}, {a['api']: a['id'] for a in now['achievements'] if a['api'] in {b['api'] for b in before['achievements']}})
        self.assertIn('kept', self.stored(i)); self.assertEqual(len(self.item('Salt Harbour')['guide_progress']['achievements']), 3)
        self.assertIn('data:image/png', re.search(r'id="hero-art-data"[^>]*>(.*?)</script>', self.page('Salt Harbour'), re.S).group(1))  # its artwork stayed

    def stored(self, i):
        import sqlite3
        c = sqlite3.connect(self.d.data / 'media.sqlite3'); row = c.execute('SELECT guide_state FROM items WHERE id=?', (i,)).fetchone(); c.close(); return row[0]

    def test_d_a_changed_one_is_theirs(self):
        d, i = self.d, self.ids['Paper Kites']; own = d.api(f'/build/open/{i}'); made = d.api('/build/make', {k: own[k] for k in ('game', 'rows', 'type', 'voice', 'appid', 'platform', 'code')})
        d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(made['html'].encode()).decode()}); self.assertEqual(next(g['guide'] for g in d.api('/build/steam')['games'] if g['id'] == i), 'own')
        self.assertIn('a guide already', d.fails('/build/steam/start', {'items': [i]})[1])

    def test_e_undo(self):
        d = self.d; titles = ['Odd Jobs', 'Broken Pump']; d.api('/build/steam/undo', {})
        for t in titles + ['Salt Harbour']:
            if self.item(t)['walkthrough_file']: d.api(f'/items/{self.ids[t]}/walkthrough', {}, 'DELETE')
        self.start(titles); self.assertEqual(self.done()['undo'], 2)
        d.api(f'/items/{self.ids["Odd Jobs"]}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(self.own.encode()).decode()})
        r = d.api('/build/steam/undo', {}); self.assertEqual((r['removed'], r['closed']), (1, True)); self.assertFalse(self.item('Broken Pump')['walkthrough_file']); self.assertIn('My own guide', self.page('Odd Jobs'))
        folders = {p.name for p in (d.data / 'walkthroughs').iterdir()} if (d.data / 'walkthroughs').exists() else set(); self.assertEqual(len(folders), sum(i['walkthrough_file'] for i in d.api('/items')['items']))

    def test_f_busy_stopping_and_a_guide_meanwhile(self):
        d = self.d; Many.busy = 1; self.start(['Salt Harbour', 'Broken Pump']); until(lambda: 'limiting' in self.job()['stuck'] or not self.job()['left']); j = self.done(); self.assertEqual((j['made'], j['failed'], j['stuck']), (2, [], '')); d.api('/build/steam/undo', {})
        __import__('steam').LISTS.clear(); Many.slow = 1.5; i = self.ids['Broken Pump']; Many.lists[704] = FULL[:8]
        self.start(['Salt Harbour', 'Broken Pump']); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(self.own.encode()).decode()}); j = d.api('/build/steam/stop', {}); self.assertEqual(j['left'], 0); Many.slow = 0
        time.sleep(3); self.assertIn('My own guide', self.page('Broken Pump')); self.assertEqual(self.job()['left'], 0)

    def test_g_not_without_steam(self):
        self.d.api('/steam', {}, 'DELETE'); self.assertFalse(self.d.api('/build/steam')['ready']); self.assertIn('Connect Steam', self.d.fails('/build/steam/start', {'items': [self.ids['Salt Harbour']]})[1])


if __name__ == '__main__': unittest.main()
