#!/usr/bin/env python3
"""End-to-end checks: three real dashboards on this PC, linked over HTTP. Run: python tests/test_dashboard.py"""
import base64, http.cookiejar, json, os, re, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / 'dashboard' / 'app.py'
PASSWORD = 'correct horse battery'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
GUIDE = '<!DOCTYPE html><html><head><title>t</title></head><body><input type="checkbox"><script src="js/a.js"></script></body></html>'


def free_port():
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]


class Dashboard:
    def __init__(self, name, samples=False, **profile):
        self.samples = samples
        self.temp = tempfile.TemporaryDirectory(); self.data = Path(self.temp.name) / 'data'; self.data.mkdir()
        self.port, self.peer = free_port(), free_port()
        (self.data / 'profile.json').write_text(json.dumps({'name': name, 'features': {'achievements': True, 'friends': True}, **profile}), encoding='utf-8')
        self.jar = http.cookiejar.CookieJar(); self.open_ = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf = ''; self.start()
        self.csrf = self.api('/setup', {'password': PASSWORD})['csrf']

    def start(self):
        env = {'MEDIA_WATCH': '1' if os.environ.get('MEDIA_TV_TEST') else '0', **os.environ, 'MEDIA_DATA': str(self.data), 'MEDIA_PORT': str(self.port), 'MEDIA_PEER_PORT': str(self.peer), 'PYTHONDONTWRITEBYTECODE': '1', 'MEDIA_SAMPLES': '1' if getattr(self, 'samples', False) else '0'}
        self.log = open(self.data.parent / 'log.txt', 'a')
        self.process = subprocess.Popen([sys.executable, str(APP)], env=env, stdout=self.log, stderr=self.log)
        for _ in range(100):
            try: self.raw('/api/status'); return
            except OSError: time.sleep(.05)
        raise RuntimeError((self.data.parent / 'log.txt').read_text())

    def stop(self): self.process.terminate(); self.process.wait(); self.log.close()
    def close(self): self.stop(); self.temp.cleanup()

    def raw(self, path, body=None, method=None, headers=None):
        request = urllib.request.Request(f'http://127.0.0.1:{self.port}{path}', data=None if body is None else json.dumps(body).encode(),
                                         method=method or ('POST' if body is not None else 'GET'), headers={'Content-Type': 'application/json', 'X-CSRF-Token': self.csrf, **(headers or {})})
        with self.open_.open(request, timeout=30) as reply: return reply.read(), reply.headers

    def api(self, path, body=None, method=None, headers=None):
        return json.loads(self.raw('/api' + path, body, method, headers)[0])

    def fails(self, path, body=None, method=None, headers=None):
        try: self.api(path, body, method, headers)
        except urllib.error.HTTPError as error: return error.code, json.loads(error.read())['error']
        raise AssertionError(path + ' should have failed')

    def add(self, title, **attrs):
        return self.api('/items', {'type': attrs.pop('type', 'games'), 'title': title, 'attrs': attrs, 'image_data': 'data:image/png;base64,' + base64.b64encode(PNG).decode()})['item']['id']

    def guide(self, item, earned):
        import io, zipfile
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as z: z.writestr('sub/index.html', GUIDE); z.writestr('sub/js/a.js', "localStorage.setItem('x','1')")
        self.api(f'/items/{item}/walkthrough', {'filename': 'g.zip', 'data': base64.b64encode(buffer.getvalue()).decode()})
        self.progress(item, []); self.progress(item, earned)

    def progress(self, item, earned):
        a = [{'id': f'a{i}', 'title': t, 'points': p} for i, (t, p) in enumerate(earned)]
        self.api(f'/items/{item}/guide-progress', {'storage': {}, 'progress': {'mode': 'game', 'core': None, 'optional': None, 'episodes': None, 'core_pct': 40,
                 'gamerscore': {'earned': sum(p for _, p in earned), 'total': 1000}, 'achievements': a}})


class SuiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host, cls.guest, cls.third = Dashboard('Élodie', gamertag='Moss Fox'), Dashboard('James'), Dashboard('山田')
        cls.g1 = cls.host.add('Lanterns of Vell', status='Completed', completed_date='2026-05-02', notes='secret thought')
        cls.host.guide(cls.g1, [('First light - Light a lantern', 20), ('Night watch - Survive', 30.5)])
        cls.host.add('A Quiet Book', type='books', status='Completed')
        cls.g2 = cls.guest.add('Lanterns of Vell', status='In-Progress'); cls.guest.guide(cls.g2, [('Hello', 10)])

    @classmethod
    def tearDownClass(cls):
        for d in (cls.host, cls.guest, cls.third): d.close()

    def test_1_names_and_icons(self):
        page = self.host.raw('/')[0].decode()
        self.assertIn('Élodie’s Media Dashboard', page); self.assertNotIn('{{', page)
        self.assertIn(b'Your Media Dashboard: E<', self.host.raw('/static/favicon.svg')[0])
        self.assertIn('James’ Media', self.guest.raw('/')[0].decode())
        self.assertIn(b'<title>Your Media Dashboard</title>', self.third.raw('/static/favicon.svg')[0])
        for d in (self.host, self.third): self.assertTrue(d.raw('/favicon.ico')[0].startswith(b'\0\0\1\0'))

    def test_2_friends(self):
        host, guest, third = self.host, self.guest, self.third
        self.assertIn('address first', host.fails('/friends/invite', {'name': 'J'})[1])
        host.api('/friends/address', {'url': f'http://127.0.0.1:{host.peer}/', 'open_port': False})
        code = host.api('/friends/invite', {'name': 'J'})['code']
        self.assertIn('your own invite', host.fails('/friends/accept', {'code': code})[1])
        self.assertIn('incomplete', guest.fails('/friends/accept', {'code': code[:60]})[1])
        joined = guest.api('/friends/accept', {'code': code[:40] + '\n ' + code[40:]})['friend']
        self.assertEqual((joined['error'], joined['name'], joined['linked']), ('', 'Moss Fox', True))
        fid = joined['id']
        third.api('/friends/accept', {'code': host.api('/friends/invite', {'name': 'Y'})['code']})
        # both directions, although only the host has an address
        seen = guest.api('/friends'); self.assertEqual((seen['friend']['earned'], seen['self']['earned']), (50.5, 10))
        self.assertEqual({a['achievement'] for a in seen['friend']['achievements']}, {'First light - Light a lantern', 'Night watch - Survive'})
        back = host.api('/friends?friend=' + fid); self.assertEqual((back['friend']['name'], back['friend']['earned'], len(back['friends'])), ('James', 10, 2))
        library = guest.api('/friends/library')['items']; self.assertEqual({i['title'] for i in library}, {'Lanterns of Vell', 'A Quiet Book'})
        self.assertTrue(all('status_like' in i and 'categories' not in i for i in library)); self.assertNotIn('secret thought', json.dumps(library)); self.assertNotIn('secret', json.dumps(guest.api('/friends/manage')))
        # covers travel both ways: fetched by the guest, handed over to the host
        self.assertEqual(guest.raw(f'/api/friends/{fid}/cover/{self.g1}')[0], PNG)
        self.assertEqual(host.raw(f'/api/friends/{fid}/cover/{self.g2}')[0], PNG)
        self.assertEqual(guest.fails(f'/friends/{fid}/cover/9999')[0], 404)
        # read-only walkthrough, including a script in a subfolder
        page = guest.raw(f'/friends-walkthrough/{fid}/{self.g1}')[0].decode(); src = re.search(r'src="(/friends-walkthrough-files/[^"]+)"', page).group(1)
        body, headers = guest.raw(src); self.assertIn(b'stopImmediatePropagation', body); self.assertIn('sandbox', headers['Content-Security-Policy'])
        self.assertIn(b'guideStore.setItem', guest.raw(src.rsplit('/', 1)[0] + '/js/a.js')[0])
        # changes arrive, and a restart keeps the link
        host.progress(self.g1, [('First light - Light a lantern', 20)]); guest.api(f'/friends/{fid}/sync', {}); self.assertEqual(guest.api('/friends')['friend']['earned'], 20)
        host.stop(); offline = guest.fails(f'/friends/{fid}/sync', {}); self.assertIn('Can’t reach', offline[1]); self.assertEqual(guest.api('/friends')['friend']['earned'], 20)
        host.start(); guest.api(f'/friends/{fid}/sync', {})
        # a stranger, a wrong secret and the login page are all refused on the friend port
        for path in ('/', '/api/status', '/peer/v1/exchange', '/peer/v1/art/avatar', f'/peer/v1/guide/{self.g1}/sub/index.html'):
            with self.assertRaises(urllib.error.HTTPError) as caught: urllib.request.urlopen(f'http://127.0.0.1:{host.peer}{path}')
            self.assertIn(caught.exception.code, (401, 404))
        # removing the friend cuts them off
        host.api('/friends/' + fid, method='DELETE'); self.assertIn('no longer valid', guest.fails(f'/friends/{fid}/sync', {})[1])

    def test_2b_add_to_mine(self):
        host, guest = Dashboard('Ada', gamertag='Moss Fox'), Dashboard('James')
        try:
            game = host.add('Lanterns of Vell', status='Completed', completed_date='2026-05-02', length='31', rating='5', genre='Puzzle', creator='Vell Works', year='2024', platform='PC', notes='secret thought')
            host.guide(game, [('First light - Light a lantern', 20)])
            one = host.add('Harbour', type='shows', scope='One season', series_number='1', status='Completed'); two = host.add('Harbour', type='shows', scope='One season', series_number='2'); book = host.add('Salt Road', type='books', length='310', creator='I. Marsh')
            host.api('/friends/address', {'url': f'http://127.0.0.1:{host.peer}/', 'open_port': False}); fid = guest.api('/friends/accept', {'code': host.api('/friends/invite', {'name': 'J'})['code']})['friend']['id']
            library = guest.api('/friends/library'); self.assertTrue(library['friend']['copies']); self.assertEqual({i['mine'] for i in library['items']}, {None})
            everything = {k: True for k in ('details', 'platform', 'cover', 'notes', 'guide')}
            got = guest.api(f'/friends/{fid}/add', {'id': game, 'status': 'Up Next', **everything}); item = got['item']; self.assertEqual((got['already'], got['guide'], got['problem']), (False, True, ''))
            # theirs to keep: hours, dates, rating, score, and notes they never shared
            self.assertEqual(item['attrs'], {'status': 'Up Next', 'genre': 'Puzzle', 'creator': 'Vell Works', 'year': '2024', 'platform': 'PC'}); self.assertIsNone(item['guide_progress'])
            self.assertEqual(guest.raw(item['cover'])[0], PNG); self.assertEqual(guest.api('/achievements')['earned'], 0)
            page = guest.raw(f"/walkthrough/{item['id']}")[0].decode(); src = re.search(r'<iframe[^>]* src="([^"]+)"', page).group(1); body = guest.raw(src)[0]
            self.assertNotIn(b'stopImmediatePropagation', body); self.assertEqual(b"localStorage.setItem('x','1')", guest.raw(src.rsplit('/', 1)[0] + '/js/a.js')[0])
            guest.progress(item['id'], [('First light - Light a lantern', 20)]); self.assertEqual(guest.api('/achievements')['earned'], 20)
            # again: nothing doubles, and nothing of mine is replaced
            again = guest.api(f'/friends/{fid}/add', {'id': game, **everything}); self.assertEqual((again['already'], again['guide'], again['item']['id'], again['item']['attrs']['status'], again['item']['cover']), (True, False, item['id'], 'Up Next', item['cover']))
            self.assertEqual(guest.api('/achievements')['earned'], 20)
            bare = guest.api('/items', {'type': 'books', 'title': 'salt road', 'attrs': {'status': 'Completed', 'creator': 'Me'}})['item']['id']
            filled = guest.api(f'/friends/{fid}/add', {'id': book, 'details': True, 'cover': True})['item']; self.assertEqual((filled['id'], filled['attrs']['creator'], filled['attrs']['length'], filled['attrs']['status'], bool(filled['cover'])), (bare, 'Me', '310', 'Completed', True))
            # done together: hours, dates and status too, where mine are empty. The rating is never offered
            both = guest.api(f'/friends/{fid}/add', {'id': game, 'status': 'Completed', 'hours': True, 'dates': True, 'rating': True})['item']['attrs']; theirs = next(i for i in library['items'] if i['id'] == game)
            self.assertEqual((both['status'], both['length'], both['completed_date'], both.get('rating')), ('Completed', theirs['length'], theirs['completed_date'], None)); self.assertTrue(both['length'] and both['completed_date'])
            pages = guest.api(f'/friends/{fid}/add', {'id': book, 'hours': True})['item']['attrs']['length']; self.assertEqual(pages, filled['attrs']['length'])
            # two seasons are two entries, and only what was asked for comes along
            a, b = (guest.api(f'/friends/{fid}/add', {'id': i})['item'] for i in (one, two)); self.assertNotEqual(a['id'], b['id']); self.assertEqual((b['attrs'], b['cover']), ({'scope': 'One season', 'series_number': '2', 'status': 'Backlog'}, None))
            self.assertEqual({i['id']: i['mine'] for i in guest.api('/friends/library')['items']}, {game: item['id'], one: a['id'], two: b['id'], book: bare})
            self.assertIn('no longer', guest.fails(f'/friends/{fid}/add', {'id': 9999})[1]); self.assertIn('status', guest.fails(f'/friends/{fid}/add', {'id': game, 'status': 'Nonsense'})[1])
            # copies are the owner's to give
            host.api('/profile', {'share_guides': False}); guest.api('/items/' + str(item['id']), method='DELETE')
            refused = guest.api(f'/friends/{fid}/add', {'id': game, **everything}); self.assertFalse(refused['guide']); self.assertIn('doesn’t share', refused['problem']); self.assertFalse(refused['item']['walkthrough_file'])
            guest.api(f'/friends/{fid}/sync', {}); self.assertFalse(guest.api('/friends/library')['friend']['copies'])
            # the one without an address can be read, but not fetched from
            mine = guest.add('Paper Comets'); guest.guide(mine, [('One', 5)]); guest.api(f'/friends/{fid}/sync', {})
            back = host.api(f'/friends/{fid}/add', {'id': mine, **everything}); self.assertIn('no address', back['problem']); self.assertEqual(back['item']['title'], 'Paper Comets')
            with self.assertRaises(urllib.error.HTTPError) as caught: urllib.request.urlopen(f'http://127.0.0.1:{host.peer}/peer/v1/copy/{game}')
            self.assertEqual(caught.exception.code, 401)
        finally: host.close(); guest.close()

    def test_3_switches(self):
        third = self.third; item = third.add('Paper Comets', status='Completed'); third.guide(item, [('One', 5)])
        self.assertEqual(third.api('/achievements')['earned'], 5)
        third.api('/profile', {'features': {'achievements': False}}); self.assertEqual((third.api('/achievements')['earned'], third.api('/friends')['self']['tracks_achievements']), (0, False))
        third.progress(item, [('One', 5), ('Two', 5)]); self.assertNotIn('gamerscore', third.api('/items')['items'][0]['guide_progress'])
        third.api('/profile', {'features': {'achievements': True, 'friends': False}}); self.assertTrue(third.api('/friends')['off']); self.assertEqual(third.fails('/friends/manage')[0], 409)
        with self.assertRaises(urllib.error.HTTPError): third.raw('/peer/v1/hello')

    def test_4_profile_and_backup(self):
        guest = self.guest
        guest.api('/profile', {'name': 'Zoë', 'avatar_data': 'data:image/png;base64,' + base64.b64encode(PNG).decode()})
        self.assertIn(b'Your Media Dashboard: Z<', guest.raw('/static/favicon.svg')[0]); self.assertEqual(guest.raw('/api/profile/avatar')[0], PNG)
        self.assertEqual(guest.fails('/profile', {'name': '  '})[0], 400); self.assertEqual(guest.fails('/profile', {'avatar_data': 'data:image/png;base64,AAAA'})[0], 400)
        import io, zipfile
        names = zipfile.ZipFile(io.BytesIO(guest.raw('/api/backup')[0])).namelist()
        self.assertTrue({'data/media.sqlite3', 'data/profile.json'} <= set(names)); self.assertFalse([n for n in names if 'friends' in n])

    def test_5_signed_out(self):
        for path in ('/api/items', '/api/friends', '/api/profile', '/api/friends/manage', '/api/backup', '/static/assets/games-hero.webp'):
            with self.assertRaises(urllib.error.HTTPError) as caught: urllib.request.urlopen(f'http://127.0.0.1:{self.guest.port}{path}')
            self.assertEqual(caught.exception.code, 401, path)
        # the sign-in page gets every file it loads: one that is missing leaves the dashboard broken until it is loaded again
        page = urllib.request.urlopen(f'http://127.0.0.1:{self.guest.port}/').read().decode(); files = re.findall(r'(?:src|href)="(/static/[^"]+\.(?:js|css)[^"]*)"', page); self.assertGreater(len(files), 18)
        for path in files: self.assertEqual(urllib.request.urlopen(f'http://127.0.0.1:{self.guest.port}{path}').status, 200, path)
        for name in ('look.js', 'guidelinks.js'):
            if (APP.parent / 'static' / name).is_file() and not any(name in f for f in files):
                with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(f'http://127.0.0.1:{self.guest.port}/static/{name}')
        # first-run setup is refused through a tunnel
        fresh = Dashboard.__new__(Dashboard); fresh.temp = tempfile.TemporaryDirectory(); fresh.data = Path(fresh.temp.name) / 'data'; fresh.port, fresh.peer = free_port(), free_port()
        fresh.jar = http.cookiejar.CookieJar(); fresh.open_ = urllib.request.build_opener(); fresh.csrf = ''; fresh.start()
        try:
            with self.assertRaises(urllib.error.HTTPError) as caught: fresh.raw('/api/setup', {'password': PASSWORD}, headers={'X-Forwarded-For': '1.2.3.4'})
            self.assertEqual(caught.exception.code, 403)
        finally: fresh.close()

    def test_6_guides(self):
        import io, zipfile
        d = self.third; info = d.api('/guides'); self.assertEqual((len(info['types']), len(info['voices'])), (5, 4)); self.assertEqual(info['choice'], {'type': 'creators-vision', 'voice': 'creators-vision'})
        d.api('/profile', {'guide': {'type': 'curated', 'voice': 'epic'}}); self.assertEqual(d.api('/profile')['guide'], {'type': 'curated', 'voice': 'epic'})
        d.api('/profile', {'guide': {'type': '../..', 'voice': 'nope'}}); self.assertEqual(d.api('/profile')['guide'], {'type': 'creators-vision', 'voice': 'creators-vision'})
        d.api('/profile', {'guide': {'type': 'curated', 'voice': 'epic'}}); seen = set()
        for kind in info['types']:
            for voice in info['voices']:
                raw, headers = d.raw(f'/api/guide-builder?type={kind["id"]}&voice={voice["id"]}'); z = zipfile.ZipFile(io.BytesIO(raw)); names = {n.split('/')[-1] for n in z.namelist()}
                self.assertTrue({'Project_Instructions.txt', '01_Design_the_Hero.md', '02_Research_the_Game.md', '03_Design_the_Achievements.md', '04_Build_the_Tracker.md', '05_Controller_Build.md', 'GAMERSCORE-CONTRACT.md', 'hero-reference.html', 'controller-reference.js'} <= names, names)
                seen.add(z.read('Guide Builder/Project_Instructions.txt'))
        self.assertEqual(len(seen), 20)
        self.assertIn('Curated - Epic', d.raw('/api/guide-builder')[1]['Content-Disposition'])
        message = d.api('/guides/message', {'game': 'Salt\n Road', 'platform': 'PC', 'controller': True})['message']; self.assertTrue(message.endswith('Build all stages for Salt Road, PC, controller build.'), message)
        self.assertEqual(d.fails('/guides/message', {'game': ' '})[0], 400)
        # setup offers the same styles, in the same words
        root = APP.parent.parent; wizard = (root / 'installer/ui/wizard.js').read_text(encoding='utf-8'); setup = (root / 'installer/install.go').read_text(encoding='utf-8')
        for group in ('types', 'voices'):
            for o in info[group]: self.assertIn(f"['{o['name']}','{o['text']}']", wizard); self.assertIn(f'"{o["id"]}"', setup)
        # opening programs is for the Windows PC itself only
        for path, body in (('/guides/apps', None), ('/guides/program', {}), ('/guides/start', {'game': 'Salt Road'}), ('/guides/app', {'id': 'exe'})): self.assertEqual(d.fails(path, body, headers={'X-Forwarded-For': '192.0.2.1'})[0], 403, path)  # opens windows on this PC, so never for another device

    def send_file(self, d, name, text):
        request = urllib.request.Request(f'http://127.0.0.1:{d.port}/api/import/open', data=text.encode(), method='POST', headers={'X-CSRF-Token': d.csrf, 'X-File-Name': name})
        with d.open_.open(request) as reply: return json.loads(reply.read())

    def test_7_import(self):
        d = self.guest; before = len(d.api('/items')['items']); old = d.add('Old Sea', status='Up Next', platform='PC')
        opened = self.send_file(d, 'my%20games.csv', 'Game,Console,Finished,Rating\nSalt Road,PC,12/03/2024,8/10\nPaper Kites,Switch,,\nold sea,PS5,14/05/2024,9/10\n')
        self.assertEqual((opened['file'], opened['sheets'][0]['type'], [c['field'] for c in opened['sheets'][0]['columns']]), ('my games.csv', 'games', ['title', 'platform', 'completed_date', 'rating']))
        body = {'token': opened['token'], 'fill': True, 'day_first': True, 'sheets': [{'include': True, 'type': 'games', 'columns': [c['field'] for c in opened['sheets'][0]['columns']]}]}
        preview = d.api('/import/preview', body); self.assertEqual((preview['new'], preview['fill'], preview['skipped']['existing'], preview['sheets'][0]['scale']), (2, 1, 1, 10)); self.assertEqual(len(d.api('/items')['items']), before + 1)
        self.assertEqual(d.fails('/import/preview', {**body, 'sheets': [{'type': 'games', 'columns': ['', '', '', '']}]})[0], 400)
        self.assertEqual(d.api('/import/save', body), {'added': 2, 'filled': 1}); items = {i['title']: i for i in d.api('/items')['items']}
        self.assertEqual((items['Salt Road']['attrs']['rating'], items['Salt Road']['attrs']['completed_date'], items['Salt Road']['source_row']), ('4', '2024-03-12', 2))
        self.assertEqual({k: items['Old Sea']['attrs'].get(k) for k in ('platform', 'status', 'rating', 'completed_date')}, {'platform': 'PC', 'status': 'Up Next', 'rating': '4.5', 'completed_date': '2024-05-14'})
        self.assertEqual(d.fails('/import/save', body)[0], 410)
        time.sleep(1.1); d.api(f"/items/{items['Paper Kites']['id']}", {'attrs': {'notes': 'mine'}}, 'PATCH')
        self.assertEqual(d.api('/import/last')['last']['added'], 2); self.assertEqual(d.api('/import/undo', {}), {'removed': 1, 'kept': 1, 'restored': 1})
        self.assertEqual({k: v for k, v in next(i for i in d.api('/items')['items'] if i['id'] == old)['attrs'].items()}, {'status': 'Up Next', 'platform': 'PC'}); self.assertIsNone(d.api('/import/last')['last'])

    def test_8_artwork_key(self):
        d = self.guest; ready = lambda q: {s['id']: s['configured'] for s in d.api('/art/status?' + q)['sources']}
        self.assertEqual((ready('type=games'), d.api('/art/status?type=games')['source']), ({'steamgriddb': False, 'wikipedia': True}, 'wikipedia')); self.assertEqual(ready('type=games&shape=hero'), {'steamgriddb': False}); self.assertEqual(ready('type=books'), {'openlibrary': True, 'wikipedia': True}); self.assertIn('API key', d.fails('/art/search?q=x&source=steamgriddb')[1])
        self.assertEqual(d.fails('/art/search?type=books&q=x&source=tmdb')[0], 400); self.assertFalse(d.api('/profile')['steamgriddb'])
        (d.data / 'art-config.json').write_text(json.dumps({'steamgriddb_key': 'k' * 32})); self.assertEqual(d.api('/art/status')['source'], 'steamgriddb'); self.assertFalse(ready('type=movies')['tmdb']); self.assertTrue(d.api('/profile')['steamgriddb'])
        self.assertEqual(d.fails('/art/file?url=http://127.0.0.1/')[0], 400); self.assertEqual(d.fails('/art/file?url=https://steamgriddb.com.example.com/a.png')[0], 400)
        import io, zipfile
        self.assertFalse([n for n in zipfile.ZipFile(io.BytesIO(d.raw('/api/backup')[0])).namelist() if 'art-config' in n or 'ai.json' in n])
        d.api('/art/key?type=games&source=steamgriddb', {}, 'DELETE'); self.assertFalse(d.api('/profile')['steamgriddb'])

    def upload(self, d, item, page, **more):
        return d.api(f'/items/{item}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(page.encode()).decode(), **more})['item']

    def test_9_replacing_a_guide_keeps_progress(self):
        d = Dashboard('Alex'); self.addCleanup(d.close)
        page = lambda code='gun', art='{}', note='': f'<!DOCTYPE html><html data-code="{code}"><head><title>t</title></head><body>{note}<script type="application/json" id="hero-art-data" data-guide>{art}</script></body></html>'
        item = d.add('Gunslinger'); self.upload(d, item, page()); d.progress(item, []); d.progress(item, [('One', 60), ('Two', 39)])
        stored = lambda: next(i for i in d.api('/items')['items'] if i['id'] == item); score = lambda: ((stored().get('guide_progress') or {}).get('gamerscore') or {}).get('earned')
        def served():
            view = d.raw(f'/walkthrough/{item}')[0].decode(); return d.raw(re.search(r'src="(/walkthrough-files/[^"]+)"', view).group(1))[0].decode()
        self.assertEqual((score(), d.api('/achievements')['earned']), (99, 99))
        self.upload(d, item, page(note='newer')); self.assertIn('newer', served()); self.assertEqual((score(), d.api('/achievements')['earned']), (99, 99))
        # artwork imported inside the guide is kept, and moves into the next version
        art = {'savedAt': '2026-12-26T10:00:00.000Z', 'wall': 'data:image/jpeg;base64,/9j/AAAA', 'logo': 'data:image/png;base64,iVBOR'}
        d.api(f'/items/{item}/guide-art', {'art': art}); self.assertIn('/9j/AAAA', served()); self.upload(d, item, page(note='third')); self.assertIn('/9j/AAAA', served()); self.assertIn('third', served())
        self.upload(d, item, page(art=json.dumps({'savedAt': '2026-12-27T10:00:00.000Z', 'wall': 'data:image/jpeg;base64,BBBB'}))); self.assertIn('BBBB', served()); self.assertNotIn('/9j/AAAA', served())
        for bad in ({'savedAt': 'x'}, {**art, 'wall': 'https://example.com/a.jpg'}, {**art, 'logo': 'data:image/svg+xml;base64,AAAA'}, None): self.assertEqual(d.fails(f'/items/{item}/guide-art', {'art': bad})[0], 400)
        d.api(f'/items/{item}/guide-art', {'art': {'savedAt': '2026-12-28T10:00:00.000Z'}}); self.assertNotIn('BBBB', served())
        # taking it away and putting it back
        d.api(f'/items/{item}/walkthrough', {}, 'DELETE'); self.assertIsNone(score()); self.upload(d, item, page()); self.assertIn('gun', served())
        # a different guide starts fresh; starting over has to be asked for
        d.progress(item, [('One', 60)]); self.upload(d, item, page('other')); self.assertIsNone(score())
        d.progress(item, [('One', 60)]); self.upload(d, item, page('other'), reset=True); self.assertIsNone(score()); self.assertEqual(d.api('/achievements')['earned'], 0)

    def test_a_version_12_tidy_up(self):
        import sqlite3
        d = Dashboard('Alex'); self.addCleanup(d.close); item = d.add('Old Sea', notes='Loved it', comments='Second go', walkthrough_url='https://example.com/g', links='https://example.com/x', dlc_completed='Yes', rating='4'); book = d.add('Tide', type='books', rating='3.5 / 5', comments='kept')
        d.stop(); c = sqlite3.connect(d.data / 'media.sqlite3'); c.execute("DELETE FROM settings WHERE key='tidied_12'"); c.commit(); c.close(); d.start()
        items = {i['id']: i['attrs'] for i in d.api('/items')['items']}
        self.assertEqual(items[item], {'notes': 'Loved it\n\nSecond go', 'links': 'Walkthrough | https://example.com/g\nhttps://example.com/x', 'dlc_completed': 'Yes', 'rating': '4'}); self.assertEqual(items[book], {'rating': '3.5', 'comments': 'kept'})

    def test_b_a_pack_for_each_ai(self):
        import io, zipfile
        d = self.third; names = lambda q: [n.split('/')[-1] for n in zipfile.ZipFile(io.BytesIO(d.raw('/api/guide-builder?type=curated&voice=epic&' + q)[0])).namelist()]
        self.assertEqual(len(names('ai=claude')), 12); small = names('ai=gemini'); self.assertLessEqual(len(small), 10); self.assertNotIn('controller-reference.js', small)
        pad = names('ai=gemini&controller=1'); self.assertLessEqual(len(pad), 10); self.assertIn('controller-reference.js', pad); self.assertIn('05_Controller_Build.md', pad)
        plain = names('ai=copilot'); self.assertIn('hero-reference.html.txt', plain); self.assertFalse([n for n in plain if n.endswith(('.html', '.js'))])
        self.assertIn('saved as text', d.api('/guides/message', {'game': 'X', 'ai': 'copilot'})['message']); self.assertTrue(d.api('/guides/message', {'game': 'X', 'ai': 'claude'})['message'].startswith('Unzip'))
        d.api('/profile', {'guide_ai': 'gemini', 'guide_where': 'app'}); info = d.api('/guides'); self.assertEqual((info['kind'], info['where'], len(info['ais'])), ('gemini', 'app', 5)); d.api('/profile', {'guide_ai': 'nonsense'}); self.assertEqual(d.api('/guides')['kind'], 'claude')

    def test_d_control_and_overlay_switch(self):
        d = Dashboard('Alex', features={'overlay': True}); self.addCleanup(d.close)
        self.assertEqual(d.api('/control'), {'here': True, 'ready': False}); self.assertIn('installer', d.fails('/control', {'open': 'uninstall'})[1]); self.assertEqual(d.fails('/control', {'open': 'format c:'})[0], 400)
        self.assertEqual(d.fails('/control', {'open': 'uninstall'}, headers={'X-Forwarded-For': '203.0.113.9'})[0], 403)  # through a tunnel
        self.assertFalse(d.api('/profile')['overlay_off']); d.api('/profile', {'overlay_off': True}); saved = json.loads((d.data / 'profile.json').read_text()); self.assertEqual((saved['overlay_off'], saved['features']['overlay']), (True, True))

    def test_e_art_for_new_guides(self):
        d = self.guest; page = lambda slot: '<!DOCTYPE html><html data-code="x"><body>' + slot + '</body></html>'; slot = '<script type="application/json" id="hero-art-data" data-guide>%s</script>'
        send = lambda item, html: d.api(f'/items/{item}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(html.encode()).decode()})['art_wanted']
        item = d.add('Slate'); self.assertTrue(send(item, page(slot % '{}'))); self.assertFalse(send(item, page(slot % '{"savedAt":"2026-12-26T10:00:00.000Z"}'))); self.assertFalse(send(item, page('')))
        self.assertNotIn('id="find-art">', d.raw(f'/walkthrough/{item}')[0].decode()); send(item, page(slot % '{}')); self.assertIn('id="find-art">', d.raw(f'/walkthrough/{item}')[0].decode()); self.assertIn('findArt', d.raw(re.search(r'src="(/walkthrough-files/[^"]+)"', d.raw(f'/walkthrough/{item}')[0].decode()).group(1))[0].decode())

    def test_ea_where_achievements_come_from(self):
        d = Dashboard('Kay')
        try:
            put = lambda item, html: d.api(f'/items/{item}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(html.encode()).decode()})['item']['achievement_kind']
            steam_list = '<script type="application/json" id="steam-achievements">' + json.dumps({'appid': 620, 'achievements': [{'api': 'A', 'id': 'x-ach-0001', 'title': 'Start', 'points': 1000}]}) + '</script>'
            page = lambda body: f'<!DOCTYPE html><html><head></head><body>{body}</body></html>'
            bare, plain, own, steam, show = d.add('Bare'), d.add('Plain'), d.add('Own'), d.add('Steamy'), d.add('A show', type='shows')
            self.assertEqual([put(plain, page('A checklist')), put(own, page('<li id="lamp-ach-0001">')), put(steam, page(steam_list))], ['', 'custom', 'steam'])
            kinds = lambda: {i['id']: i['achievement_kind'] for i in d.api('/items')['items']}
            self.assertEqual(kinds(), {bare: '', plain: '', own: 'custom', steam: 'steam', show: ''})
            d.guide(plain, [('First - Go', 5)]); self.assertEqual(kinds()[plain], 'custom')  # an older guide, by its score
            self.assertEqual(put(steam, page('<li id="lamp-ach-0001">')), 'custom'); d.api(f'/items/{own}/walkthrough', {}, method='DELETE'); self.assertEqual(kinds()[own], '')
        finally: d.close()

    def test_eb_percentage_choices_are_kept(self):
        p = self.guest.api('/profile'); self.assertEqual((p['completion'], p['completion_off']), ('score', False))
        p = self.guest.api('/profile', {'completion': 'guide', 'completion_off': True}); self.assertEqual((p['completion'], p['completion_off']), ('guide', True))
        p = self.guest.api('/profile', {'completion': 'x', 'completion_off': 'x'}); self.assertEqual((p['completion'], p['completion_off']), ('score', False))

    def test_f_sandbox_mode(self):
        sys.path.insert(0, str(APP.parent)); import guides
        for voice in guides.VOICES:
            pack = {n: b.decode('utf-8', 'replace') for n, b in guides.pack_files({'type': 'sandbox', 'voice': voice}).items() if n.endswith(('.md', '.txt'))}
            self.assertIn('Cheats always count', pack['Project_Instructions.txt']); self.assertIn('Rule one: cheats count', pack['03_Design_the_Achievements.md']); self.assertIn('**Path** and **List**', pack['04_Build_the_Tracker.md'])
            self.assertFalse([n for n, t in pack.items() if 'Curated guide' in t or '-path-tracker-v1' in t])
            self.assertEqual('Voice brief' in pack['02_Research_the_Game.md'], voice == 'game-by-game')

    def test_g_guides_stay_offline(self):
        import app
        d = Dashboard('Alex'); self.addCleanup(d.close); item = d.add('Shut In')
        def served(raw):
            d.api(f'/items/{item}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(raw).decode()}); view, outer = d.raw(f'/walkthrough/{item}'); return *d.raw(re.search(r'src="(/walkthrough-files/[^"]+)"', view.decode()).group(1)), view.decode(), outer
        page, inner, view, outer = served(b'<!DOCTYPE html><html data-code="x"><head><title>t</title></head><body><a href="https://example.com/">s</a></body></html>')
        policy = {p.split()[0]: p.split()[1:] for p in inner['Content-Security-Policy'].split('; ')}; own = f'127.0.0.1:{d.port}'
        for rule in ('default-src', 'connect-src', 'frame-src', 'base-uri'): self.assertFalse(set(policy[rule]) - {"'self'", f'http://{own}', f'https://{own}', 'data:', 'blob:', "'unsafe-inline'"}, rule)
        self.assertEqual((policy['form-action'], policy['object-src'], outer['Content-Security-Policy']), (["'none'"], ["'none'"], "frame-src 'self'")); self.assertNotIn('allow-popups', policy['sandbox']); self.assertNotIn('allow-popups', view); self.assertNotIn('allow-same-origin', policy['sandbox'])
        self.assertTrue(page.startswith(b'<!DOCTYPE html><script>')); self.assertIn(b'data-code="x"', page)
        # nothing in the guide can move the helper out of the way, or hide from it
        for raw in (b'<!--<head>--><!DOCTYPE html><html><body>', b'<!--><!DOCTYPE html>--><p>', '\ufeff<!DOCTYPE html><p>'.encode('utf-16-le'), b'\xef\xbb\xbf<!doctype html><head>', b'<p>no head</p>'):
            got = app.with_links(raw); before = got[:got.index(app.GUIDE_LINKS_JS)].lower(); self.assertIn(before.strip(), (b'', b'<!doctype html>'), raw)
        self.assertNotIn(b'shadowroot', app.with_links(b'<template ShadowRootMode=closed>').replace(app.GUIDE_LINKS_JS, b'').lower()); self.assertNotIn(b'refresh', app.with_links(b'<meta http-equiv="refresh" content="0;url=https://example.com/">').replace(app.GUIDE_LINKS_JS, b''))
        for host in ('evil.com; script-src *', 'a b', '[::1]:80', '', None): self.assertTrue(app.guide_policy(host).split('; ')[1].startswith("default-src 'self' data:"), host)
        self.assertNotIn('allow-scripts', app.guide_policy('x', scripts=False))

    def test_a_forgotten_password(self):
        """Reset my password: only on this PC, only for this Windows account, once, and nothing in the library changes."""
        d = Dashboard('Alex'); self.addCleanup(d.close); d.add('Lanterns of Vell'); d.add('Paper Comets'); before = d.api('/items')['items']; key = (d.data / 'overlay.key').read_text(); new = 'a different long one'
        def visitor(): d.csrf = ''; d.jar = http.cookiejar.CookieJar(); d.open_ = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(d.jar))
        old, old_csrf = d.open_, d.csrf; visitor()
        for bad in ('', 'x', key[:-1], None, 5, [key]): self.assertEqual(d.fails('/reset-link', {'key': bad})[0], 401)
        for away in ({'CF-Connecting-IP': '203.0.113.9'}, {'X-Forwarded-For': '203.0.113.9'}, {'Host': 'media.example.com'}):  # a tunnel, a proxy, another address
            self.assertEqual(d.fails('/reset-link', {'key': key}, headers=away)[0], 403)
        first = d.api('/reset-link', {'key': key})['code']; code = d.api('/reset-link', {'key': key})['code']; self.assertNotEqual(first, code)
        for bad in (first, '', None, 5, code[:-1], key): self.assertEqual(d.fails('/reset', {'code': bad, 'password': new})[0], 403)  # a newer one took the place of the first
        self.assertEqual(d.fails('/reset', {'code': code, 'password': new}, headers={'CF-Connecting-IP': '203.0.113.9'})[0], 403)
        for short in ('', 'short', None, ['x'] * 20): self.assertEqual(d.fails('/reset', {'code': code, 'password': short})[0], 400)
        for _ in range(8): self.assertEqual(d.fails('/login', {'password': 'not the right one'})[0], 401)
        self.assertEqual(d.fails('/login', {'password': PASSWORD})[0], 429)  # somebody who forgot it has tried a few times first
        d.csrf = d.api('/reset', {'code': code, 'password': new})['csrf']; self.assertEqual(d.api('/items')['items'], before)
        self.assertEqual(d.fails('/reset', {'code': code, 'password': 'once more, with feeling'})[0], 403)
        mine, d.open_, d.csrf = d.open_, old, old_csrf; self.assertEqual(d.fails('/items')[0], 401)  # signed out everywhere else
        visitor(); self.assertEqual(d.fails('/login', {'password': PASSWORD})[0], 401); d.csrf = d.api('/login', {'password': new})['csrf']; self.assertEqual(d.api('/items')['items'], before)
        code = d.api('/reset-link', {'key': key})['code']; d.stop(); d.start(); self.assertEqual(d.fails('/reset', {'code': code, 'password': 'after a restart, no'})[0], 403)

    def test_h_overlay_signs_itself_in(self):
        d = Dashboard('Alex'); self.addCleanup(d.close); key = (d.data / 'overlay.key').read_text(); jar = d.jar; d.jar = http.cookiejar.CookieJar(); d.open_ = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(d.jar)); d.csrf = ''
        self.assertEqual(d.fails('/items')[0], 401)
        for bad in ('', 'x', key[:-1], None): self.assertEqual(d.fails('/overlay-login', {'key': bad})[0], 401)
        self.assertEqual(d.fails('/overlay-login', {'key': key}, headers={'CF-Connecting-IP': '203.0.113.9'})[0], 403)  # never through a tunnel
        d.csrf = d.api('/overlay-login', {'key': key})['csrf']; self.assertEqual(d.api('/items')['items'], [])
        import io, zipfile
        names = zipfile.ZipFile(io.BytesIO(d.raw('/api/backup')[0])).namelist(); self.assertIn('data/media.sqlite3', names); self.assertFalse([n for n in names if 'overlay' in n])
        d.stop(); d.start(); self.assertNotEqual((d.data / 'overlay.key').read_text(), key); self.assertEqual(d.fails('/overlay-login', {'key': key})[0], 401)

    def test_ia_colour_scheme(self):
        d = Dashboard('Kit')
        try:
            css = d.raw('/static/styles.css')[0]; page = d.raw('/')[0].decode(); self.assertIn('look=creator', page); self.assertIn(b'--green:#436050', css)
            theme = d.api('/profile', {'theme': {'main': '#3B5BDB', 'back': '#eef3ff'}})['theme']; self.assertEqual(theme, {'main': '#3b5bdb', 'back': '#eef3ff'})
            self.assertIn('look=3b5bdb-eef3ff', d.raw('/')[0].decode()); now = d.raw('/static/styles.css?look=3b5bdb-eef3ff')[0]
            self.assertNotIn(b'--green:#436050', now); self.assertIn(b'--sand:#f7deb6', now); self.assertEqual(now.count(b'{'), css.count(b'{')); self.assertNotIn('#355645', d.raw('/static/favicon.svg')[0].decode())
            self.assertEqual(d.raw('/static/styles.css?look=creator')[0], css)  # shown before it is saved, and never anything but two colours
            for odd in ('../../x', '3b5bdb', '"><script>', 'zzzzzz-zzzzzz'): self.assertEqual(d.raw('/static/styles.css?' + __import__('urllib.parse').parse.urlencode({'look': odd}))[0], css)
            self.assertIsNone(d.api('/profile', {'theme': {'main': 'red;}', 'back': '#fff'}})['theme'])
            d.api('/profile', {'theme': {'main': '#3b5bdb', 'back': '#eef3ff'}}); d.api('/profile', {'name': 'Kit B'}); self.assertEqual(d.api('/profile')['theme']['main'], '#3b5bdb')
            self.assertIsNone(d.api('/profile', {'theme': None})['theme']); self.assertEqual(d.raw('/static/styles.css')[0], css)
        finally: d.close()

    def test_ib_small_text_is_dark_enough(self):
        sys.path.insert(0, str(APP.parent)); import theme
        rgb = lambda h: tuple(bytes.fromhex(''.join(c * 2 for c in h) if len(h) == 3 else h))
        def contrast(a, b): low, high = sorted((theme.luminance(rgb(a)), theme.luminance(rgb(b)))); return (high + .05) / (low + .05)
        css = {f: (APP.parent / 'static' / f).read_text(encoding='utf-8') for f in ('styles.css', 'suite.css')}
        for look in (None, {'main': '#3b5bdb', 'back': '#eef3ff'}, {'main': '#ffcc00', 'back': '#ff88aa'}, {'main': '#000000', 'back': '#ffffff'}):
            sheet = theme.paint(css['styles.css'], look); value = lambda name: re.search(rf'--{name}:#([0-9a-fA-F]{{6}})', sheet).group(1)
            for ground in ('cream', 'paper', 'light', 'sage-soft'): self.assertGreaterEqual(contrast(value('muted'), value(ground)), 4.5, (look, ground))
        # Every other text colour: either dark enough for a light page, or clearly meant for a dark one.
        for name, sheet in css.items():
            for rule, body in re.findall(r'([^{}]+)\{([^{}]*)\}', sheet):
                for colour in re.findall(r'(?:^|[;{\s])color:\s*#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', body):
                    if not re.search(r'h1 em|h2 span|hero-art$|quote-mark$', rule): self.assertFalse(1.75 < contrast(colour, 'fdf7ed') < 4.5, (name, rule.strip()[-80:], colour))
        guide = (APP.parent.parent / 'guide-builder' / 'shared' / 'hero-reference.html').read_text(encoding='utf-8'); muted = re.search(r'--muted:#(\w{6})', guide).group(1)
        for ground in ('fbf5ef', 'fffdf9', 'f3eae0'): self.assertGreaterEqual(contrast(muted, ground), 4.5, ground)

    def test_i_backup_from_the_command_line(self):
        import zipfile
        d = Dashboard('Alex'); self.addCleanup(d.close); d.add('Kept'); out, wish = d.data.parent / 'my backup.zip', d.data.parent / 'w.json'; wish.write_text('{"format":"x"}')
        subprocess.run([sys.executable, str(APP), '--backup', str(out), str(wish)], env={**os.environ, 'MEDIA_DATA': str(d.data), 'PYTHONDONTWRITEBYTECODE': '1'}, check=True)
        z = zipfile.ZipFile(out); self.assertLessEqual({'data/media.sqlite3', 'data/profile.json', 'wishlist-data.json', 'HOW-TO-RESTORE.txt'}, set(z.namelist())); z.extract('data/media.sqlite3', d.data.parent / 'out')
        import sqlite3
        c = sqlite3.connect(d.data.parent / 'out/data/media.sqlite3'); self.assertEqual((c.execute('SELECT title FROM items').fetchall(), c.execute('SELECT COUNT(*) FROM sessions').fetchone()[0]), ([('Kept',)], 0)); c.close(); self.assertEqual(len(d.api('/items')['items']), 1)

    def test_c_sample_data(self):
        from datetime import date, timedelta
        d = Dashboard('Alex', samples=True); self.addCleanup(d.close); got = d.api('/items'); items = {i['title']: i for i in got['items']}
        self.assertEqual({t: sum(i['type'] == t for i in got['items']) for t in ('games', 'movies', 'shows', 'books')}, {'games': 3, 'movies': 2, 'shows': 2, 'books': 2}); self.assertEqual(set(got['samples']), {i['id'] for i in got['items']})
        self.assertEqual({i['attrs']['status'] for i in got['items']}, {'Completed', 'In-Progress', 'Up Next', 'On Hold', 'Abandoned', 'Wishlist'})
        for i in got['items']: self.assertTrue(d.raw(i['cover'])[0].startswith(b'RIFF')); self.assertEqual(bool(i['walkthrough_file']), i['type'] == 'games')
        hq = d.api('/achievements'); self.assertEqual(hq['earned'], 1110); days = sorted(a['date'][:10] for a in hq['achievements']); self.assertEqual(days[-1], (date.today() - timedelta(days=1)).isoformat())
        self.assertLess(items['Commandos 3: Destination Berlin']['attrs']['completed_date'], date.today().isoformat())
        view = d.raw(f"/walkthrough/{items['Middle-earth: Shadow of Mordor']['id']}")[0].decode(); self.assertIn(b'Shadow of Mordor', d.raw(re.search(r'src="(/walkthrough-files/[^"]+)"', view).group(1))[0])
        # friends don't see them
        f = Dashboard('Robin'); self.addCleanup(f.close); mine = d.add('My own game', status='Completed', completed_date='2026-01-01'); d.api('/friends/address', {'url': f'http://127.0.0.1:{d.peer}'}); f.api('/friends/accept', {'code': d.api('/friends/invite', {'name': 'R'})['code']})
        self.assertEqual([i['title'] for i in f.api('/friends/library')['items']], ['My own game']); self.assertEqual(f.api('/friends')['friend']['earned'], 0); self.assertEqual([g['title'] for g in f.api('/friends')['friend']['games']], ['My own game'])
        # a restart adds nothing; removing leaves only what the person added
        d.stop(); d.start(); self.assertEqual(len(d.api('/items')['items']), 10); assets, guides = d.data / 'assets', d.data / 'walkthroughs'; self.assertEqual(len(list(guides.iterdir())), 3)
        d.api('/samples', {'action': 'remove'}); left = d.api('/items'); self.assertEqual(([i['id'] for i in left['items']], left['samples']), ([mine], [])); self.assertEqual(d.api('/achievements')['earned'], 0); self.assertEqual(d.api('/achievements')['achievements'], [])
        self.assertEqual((len(list(guides.iterdir())), len(list(assets.glob('user-*')))), (0, 1)); d.stop(); d.start(); self.assertEqual(len(d.api('/items')['items']), 1)
        d.api('/samples', {'action': 'add'}); d.api('/samples', {'action': 'add'}); self.assertEqual(len(d.api('/items')['items']), 10); d.api('/samples', {'action': 'keep'}); self.assertEqual(d.api('/items')['samples'], []); d.api('/samples', {'action': 'remove'}); self.assertEqual(len(d.api('/items')['items']), 10)
        # someone who already uses the dashboard is left alone
        old = Dashboard('Sam'); self.addCleanup(old.close); old.stop(); old.samples = True; old.start(); self.assertEqual(old.api('/items')['items'], [])


if __name__ == '__main__': unittest.main(verbosity=2)
