"""The Wishlist tab and Your Wishlist as one list: what goes where, and the real Your Wishlist when it has been built."""
import json, os, shutil, subprocess, sys, tempfile, time, unittest, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / 'dashboard'))
import wishsync
from test_dashboard import Dashboard, free_port

W = lambda i, t, app=None, kind='game': {'id': i, 'title': t, 'app_id': app, 'kind': kind}
M = lambda i, t, waits=True, app=None: {'id': i, 'title': t, 'appid': app, 'waits': waits}


class Plan(unittest.TestCase):
    def test_the_first_time(self):
        p = wishsync.plan([W('a', 'Hades', 1145360), W('b', 'Ico'), W('c', 'Old One'), W('d', 'Big Pack', kind='package'), W('e', 'More Hades', kind='dlc')], [M(1, 'HADES'), M(2, 'Tunic'), M(3, 'Old One', waits=False)], {})
        self.assertEqual((p['pairs'], [g['title'] for g in p['add_here']], [m['title'] for m in p['add_there']], p['got'], p['ask'], p['apart_wish']), ({'a': 1}, ['Ico'], ['Tunic'], [], [], ['c']))

    def test_later(self):
        kept = {'pairs': {'a': 1, 'b': 2, 'c': 3, 'd': 4}}
        p = wishsync.plan([W('a', 'A'), W('b', 'B'), W('c', 'C')], [M(1, 'A'), M(2, 'B', waits=False), M(4, 'D')], kept)
        self.assertEqual((p['pairs'], p['got'], [(x['side'], x['title']) for x in p['ask']], p['add_here'], p['add_there']), ({'a': 1}, ['b'], [('wish', 'C'), ('mine', 'D')], [], []))
        p = wishsync.plan([W('c', 'C')], [M(4, 'D')], {'pairs': {}, 'apart_wish': ['c'], 'apart_mine': [4]}); self.assertEqual((p['add_here'], p['add_there'], p['ask']), ([], [], []))

    def test_the_same_number_wins(self): self.assertEqual(wishsync.plan([W('a', 'Doom', 379720)], [M(1, 'Doom', app=2280), M(2, 'DOOM (2016)', app=379720)], {})['pairs'], {'a': 2})


@unittest.skipUnless((ROOT / 'wishlist/dist/server.mjs').is_file() and shutil.which('node'), 'Your Wishlist isn’t built here')
class Real(unittest.TestCase):
    def setUp(self):
        self.d = Dashboard('Ann'); self.port = free_port(); self.home = Path(tempfile.mkdtemp())
        p = json.loads((self.d.data / 'profile.json').read_text()); p['ports'] = {'gamevault': self.port}; p.setdefault('features', {})['gamevault'] = True; (self.d.data / 'profile.json').write_text(json.dumps(p))
        self.run_ = subprocess.Popen(['node', '--no-warnings', str(ROOT / 'wishlist/dist/server.mjs')], env={**os.environ, 'GAMEVAULT_PORT': str(self.port), 'GAMEVAULT_DATA': str(self.home), 'GAMEVAULT_PROFILE': str(self.d.data / 'profile.json')}, stdout=subprocess.PIPE); self.run_.stdout.readline()
        self.cookie = ''; self.wish('/api/auth', {'action': 'setup', 'password': 'a long password here', 'confirm': 'a long password here', 'confirmPassword': 'a long password here'})
    def tearDown(self): self.run_.terminate(); self.run_.wait(10); self.run_.stdout.close(); self.d.close()
    def wish(self, path, body=None, **head):
        r = urllib.request.Request(f'http://127.0.0.1:{self.port}{path}', data=json.dumps(body).encode() if body else None, headers={'Content-Type': 'application/json', 'Cookie': self.cookie, 'Origin': f'http://127.0.0.1:{self.port}', 'Sec-Fetch-Site': 'same-origin', **head})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=30) as a:
            c = a.headers.get('Set-Cookie'); self.cookie = c.split(';')[0] if c else self.cookie; return json.loads(a.read())
    def there(self): return {g['title']: g for g in self.wish('/api/dashboard')['games']}
    def here(self): return {i['title']: i for i in self.d.api('/items')['items'] if i['attrs'].get('status') == 'Wishlist'}

    def test_one_list(self):
        d = self.d
        for head in ({}, {'X-Wishlist-Key': 'x' * 64}):
            with self.assertRaises(urllib.error.HTTPError) as e: self.wish('/api/link', **head)
            self.assertEqual(e.exception.code, 403); e.exception.close()
        self.wish('/api/entries', {'title': 'Ico', 'kind': 'game'}); d.add('Tunic', status='Wishlist'); p = d.api('/more/wish/plan'); self.assertEqual((p['here'], p['there']), (['Ico'], ['Tunic'])); self.assertEqual((set(self.there()), set(self.here())), ({'Ico'}, {'Tunic'}))
        self.assertEqual(d.api('/more/wish/on', {})['ask'], []); self.assertEqual((set(self.there()), set(self.here())), ({'Ico', 'Tunic'}, {'Ico', 'Tunic'})); d.api('/more/wish/look', {}); self.assertEqual(len(self.there()), 2)
        i = self.here()['Ico']['id']; d.api(f'/items/{i}', {'attrs': {'status': 'Backlog'}}, 'PATCH'); d.api('/more/wish/look', {}); self.assertEqual(set(self.there()), {'Tunic'})   # got it
        was = self.there()['Tunic']['added']; t = self.here()['Tunic']['id']; d.api(f'/items/{t}', method='DELETE'); ask = d.api('/more/wish/look', {})['ask']; self.assertEqual([(a['side'], a['title']) for a in ask], [('wish', 'Tunic')]); self.assertEqual(set(self.there()), {'Tunic'})
        d.api('/more/wish/answer', {'side': 'wish', 'wish': ask[0]['wish'], 'both': True}); self.assertEqual(self.there(), {}); d.add('Tunic', status='Wishlist'); d.api('/more/wish/look', {}); self.assertEqual(self.there()['Tunic']['added'], was)   # it came back with its history


if __name__ == '__main__': unittest.main()
