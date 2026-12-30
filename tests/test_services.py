#!/usr/bin/env python3
"""EXPERIMENTAL: places to look that are described in a file, and the LEGO library that uses the first. Made-up replies, no internet.
Run: python tests/test_services.py"""
import base64, io, json, os, re, sys, tempfile, threading, time, unittest, urllib.error, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]; sys.dont_write_bytecode = True
import artwork, ownlibs, services
from test_dashboard import Dashboard, PNG

KEY = 'made0up0key0for0tests0' + '1' * 10
THEMES = {1: ('Technic', None), 158: ('Star Wars', None), 171: ('Ultimate Collector Series', 158), 186: ('Castle', None), 187: ('Classic Castle', 186), 52: ('City', None), 252: ('Harry Potter', None), 673: ('Modular Buildings', 672), 672: ('Creator Expert', None), 721: ('Icons', None)}
SETS = [  # ten, old and new, and some that only have the number somewhere in theirs
    ('75192-1', 'Millennium Falcon', 2017, 171, 7541), ('7965-1', 'Millennium Falcon', 2011, 158, 1254), ('375-1', 'Castle Extra Bricks', 1978, 187, 0), ('375-2', 'Castle', 1978, 187, 767), ('10179-1', 'Ultimate Millennium Falcon', 2007, 171, 5197), ('42083-1', 'Bugatti Chiron', 2018, 1, 3599),
    ('10182-1', 'Cafe Corner', 2007, 673, 2056), ('71043-1', 'Hogwarts Castle', 2018, 252, 6020), ('6080-1', "King's Castle", 1984, 187, 664), ('60337-1', 'Express Passenger Train', 2022, 52, 764), ('10497-1', 'Galaxy Explorer', 2022, 721, 1254), ('5375-1', 'Hockey Set', 2003, 52, 90)]
row = lambda s: {'set_num': s[0], 'name': s[1], 'year': s[2], 'theme_id': s[3], 'num_parts': s[4], 'set_img_url': f'https://cdn.rebrickable.com/media/sets/{s[0]}/1.jpg', 'set_url': f'https://rebrickable.com/sets/{s[0]}/', 'last_modified_dt': '2020-01-01T00:00:00Z'}


class Fake(BaseHTTPRequestHandler):
    """Answers like Rebrickable, as its documentation has it."""
    asked, short, down = [], False, 0
    def log_message(self, *_): pass
    def say(self, code, value): raw = json.dumps(value).encode(); self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        u = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; path = u.path.removeprefix('/rebrickable'); Fake.asked.append((path, q, self.headers.get('Authorization')))
        if Fake.down: return self.say(Fake.down, {'detail': 'Request was throttled. ' + KEY})
        if self.headers.get('Authorization') != 'key ' + KEY: return self.say(401, {'detail': 'Invalid token.'})
        if path == '/lego/themes/': return self.say(200, {'count': len(THEMES), 'next': None, 'results': [{'id': k, 'name': v[0], 'parent_id': v[1]} for k, v in THEMES.items()]})
        if path == '/lego/sets/':
            w = q['search'].lower(); found = [row(s) for s in SETS if w in s[0].lower() or w in s[1].lower()]
            if Fake.short: found = [r for r in found if r['set_num'].split('-')[0] != q['search'].split('-')[0]]   # so many others that it isn't among the first
            return self.say(200, {'count': len(found), 'next': None, 'results': found})
        one = next((row(s) for s in SETS if path == f'/lego/sets/{s[0]}/'), None); self.say(200, one) if one else self.say(404, {'detail': 'Not found.'})


class WithFake(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.web = ThreadingHTTPServer(('127.0.0.1', 0), Fake); threading.Thread(target=cls.web.serve_forever, daemon=True).start(); cls.at = f'http://127.0.0.1:{cls.web.server_address[1]}'; os.environ['MEDIA_SERVICES_TEST'] = cls.at
    @classmethod
    def tearDownClass(cls): cls.web.shutdown(); os.environ.pop('MEDIA_SERVICES_TEST')
    def setUp(self): Fake.asked.clear(); Fake.short, Fake.down = False, 0


class Asking(WithFake):
    def setUp(self):
        super().setUp(); self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.was = services._TEST, services.KEEP; services._TEST, services.KEEP = self.at, Path(self.temp.name) / 'services'; services._lists.clear(); self.s = services.ALL['rebrickable']
    def tearDown(self): services._TEST, services.KEEP = self.was; services._lists.clear()
    def find(self, q): return ownlibs.find('rebrickable', q, KEY)

    def test_ten_sets_by_number(self):
        for n, name, year, theme, parts in SETS[:2] + SETS[3:11]:
            for typed in (n, n.split('-')[0], f'LEGO set {n}', f'#{n}'):
                if n == '375-2' and '-' not in typed: continue   # there's a 375-1 too: see below
                r = self.find(typed)[0]; self.assertEqual((r['id'], r['title'], r['attrs']['set_number'], r['attrs']['year'], r['attrs'].get('length')), (n, name, n, str(year), str(parts)), typed); self.assertTrue(r['attrs']['genre'].endswith(THEMES[theme][0])); self.assertTrue(artwork.allowed(r['cover']))
        r = self.find('75192'); self.assertEqual(len(r), 1); self.assertEqual((r[0]['attrs']['genre'], r[0]['about']), ('Star Wars, Ultimate Collector Series', '75192-1 · Star Wars, Ultimate Collector Series · 2017 · 7541 pieces'))
        self.assertEqual([x['id'] for x in self.find('375')], ['375-1', '375-2'])                       # both, and not 5375, which only has it somewhere in its number
        self.assertNotIn('pieces', self.find('375')[0]['about'])                                       # it doesn't know how many
        self.assertEqual(sum(p == '/lego/themes/' for p, *_ in Fake.asked), 1); self.assertTrue(all(k == 'key ' + KEY for *_, k in Fake.asked)); self.assertNotIn(KEY, ''.join(p + json.dumps(q) for p, q, _ in Fake.asked))   # the themes once, and the key never in an address

    def test_when_the_search_is_too_full(self): Fake.short = True; self.assertEqual([x['id'] for x in self.find('375')], ['375-1']); self.assertEqual(self.find('75192')[0]['title'], 'Millennium Falcon')
    def test_by_name(self): self.assertEqual([x['id'] for x in self.find('castle')], ['375-2', '71043-1', '6080-1', '375-1']); self.assertEqual({x['id'] for x in self.find('millennium falcon')[:2]}, {'75192-1', '7965-1'}); self.assertEqual(self.find('no such thing'), [])
    def test_unknown_number(self): self.assertEqual(self.find('99999'), [])

    def test_what_goes_wrong_is_said_plainly(self):
        for q, code, words in (('75192', 401, 'did not accept your key'), ('75192', 403, 'did not accept your key'), ('75192', 429, 'limiting requests'), ('75192', 500, 'busy'), ('75192', 400, 'error \\(400\\)')):
            Fake.down = code
            with self.assertRaisesRegex(ValueError, words) as e: self.find(q)
            self.assertNotIn(KEY, str(e.exception)); self.assertIsNone(e.exception.__cause__)
        Fake.down = 0; services._TEST = 'http://127.0.0.1:9'
        with self.assertRaisesRegex(ValueError, 'Could not reach Rebrickable'): self.find('75192')
        with self.assertRaisesRegex(ValueError, 'free key'): ownlibs.find('rebrickable', '75192')
        services._TEST = self.at; real = services.send
        for junk in (b'', b'<html>', b'[]', b'7', b'{}', b'{"results": 5}'):
            services.send = lambda request: io.BytesIO(junk)
            with self.assertRaisesRegex(ValueError, 'unreadable'): self.find('castle')
        services.send = lambda request: io.BytesIO(json.dumps({'results': [None, {}, {'set_num': 5}, {'set_num': '1-1', 'name': 'x', 'num_parts': {'a': 1}, 'theme_id': [1], 'set_img_url': 'http://192.168.1.1/x'}]}).encode())
        try: r = self.find('castle')
        finally: services.send = real
        self.assertEqual([x['id'] for x in r], ['1-1']); self.assertFalse(artwork.allowed(r[0]['cover']))

    def test_themes_are_kept(self):
        self.find('75192'); services._lists.clear(); Fake.asked.clear(); self.assertIn('Star Wars', self.find('75192')[0]['about']); self.assertNotIn('/lego/themes/', [a[0] for a in Fake.asked])   # from the file, after a restart
        real = services.ask; services._lists.clear(); (services.KEEP / 'rebrickable.json').unlink()
        def no_themes(s, path, *a, **k):
            if 'themes' in path: raise ValueError('busy')
            return real(s, path, *a, **k)
        services.ask = no_themes
        try: r = self.find('75192')[0]
        finally: services.ask = real
        self.assertEqual((r['title'], 'genre' in r['attrs']), ('Millennium Falcon', False))     # a set without its theme is still a set
        services._lists['rebrickable'] = {'themes': {'at': time.time() - 2 * 86400, 'names': {'1': ['Technic', '']}}}; self.assertIn('Star Wars', self.find('75192')[0]['about'])      # a theme from after the list was fetched

    def test_the_key_stays_with_its_service(self):
        import urllib.request
        ask = lambda to: services.Stay().redirect_request(urllib.request.Request('https://rebrickable.com/api/v3/x', headers={'Authorization': 'key ' + KEY}), None, 302, 'Found', {}, to)
        for to in ('https://evil.example/x', 'http://rebrickable.com/x', 'https://rebrickable.com.evil.example/', 'https://127.0.0.1/'):
            with self.assertRaises(ValueError): ask(to)
        self.assertEqual(ask('https://rebrickable.com/api/v3/y').full_url, 'https://rebrickable.com/api/v3/y')

    def test_never_too_fast(self):
        services._TEST, real, times = '', services.send, []; services.send = lambda request: times.append(time.time()) or io.BytesIO(b'{"results": []}')
        try: [services.ask(self.s, '/lego/sets/', None, KEY) for _ in range(3)]
        finally: services.send = real
        self.assertGreaterEqual(times[2] - times[0], 2.1)


class Files(unittest.TestCase):
    def test_what_a_file_may_say(self):
        good = services.ALL['rebrickable']; self.assertEqual(services.checked(json.loads(json.dumps(good))), good)
        def bad(**change): return {**json.loads(json.dumps(good)), **change}
        for one in (None, [], {}, bad(address='http://rebrickable.com/api'), bad(address='https://127.0.0.1/api'), bad(address='https://localhost/api'), bad(address='https://a@rebrickable.com/'), bad(address='https://rebrickable.com:8790/'), bad(pictures=['*']), bad(pictures=['192.168.1.1']), bad(pause=0), bad(id='../x'),
                    bad(search={**good['search'], 'path': '//evil.example/'}), bad(search={**good['search'], 'path': '/../x'}), bad(key={**good['key'], 'header': 'X\r\nY'}), bad(key={**good['key'], 'value': 'key'}), bad(row={**good['row'], 'into': {'<b>': 'x'}}), bad(row={**good['row'], 'title': {'list': 'nope', 'id': 'x'}}), bad(number={'digits': [2], 'path': '/{number}'}), bad(same='nope')):
            with self.assertRaises(ValueError, msg=str(one)[:80]): services.checked(one)

    def test_only_what_comes_with_the_dashboard(self): self.assertEqual(sorted(services.ALL), sorted(p.stem for p in (Path(services.__file__).parent / 'services').glob('*.json'))); self.assertEqual(services.HERE, Path(services.__file__).resolve().parent / 'services')

    def test_one_from_the_code_could_be_a_file_as_well(self):
        """Open Library, the way it's in ownlibs.py and described in a file: the same answers from the same reply."""
        at = 'https://covers.openlibrary.org/b/id/{cover_i}-'; file = services.checked({'id': 'openlibrary', 'name': 'Open Library', 'about': 'Books and comics.', 'site': 'https://openlibrary.org/', 'address': 'https://openlibrary.org', 'pause': 1.1, 'pictures': ['covers.openlibrary.org'],
            'search': {'path': '/search.json', 'ask': {'q': '{q}', 'limit': '14', 'fields': 'key,title,author_name,first_publish_year,cover_i,number_of_pages_median'}, 'rows': 'docs'},
            'row': {'id': 'key', 'title': 'title', 'about': [{'from': 'author_name', 'most': 2}, 'first_publish_year'], 'cover': at + 'L.jpg', 'thumb': at + 'M.jpg', 'into': {'creator': {'from': 'author_name', 'most': 2}, 'year': 'first_publish_year', 'length': 'number_of_pages_median'}}})
        reply = json.dumps({'docs': [{'key': '/works/1', 'title': 'Panels', 'author_name': ['A. Voss', 'B. Moor', 'C. Finch'], 'first_publish_year': 1988, 'cover_i': 12, 'number_of_pages_median': 90}, {'key': '/works/2', 'title': 'More Panels'}, 5]}).encode(); asked = []; real, send = ownlibs.ask, services.send
        ownlibs.ask = lambda url, *a, **k: asked.append(url) or reply; services.send = lambda request: asked.append(request.full_url) or io.BytesIO(reply); services._last.clear()
        try: a, b = ownlibs.openlibrary('panels', ''), services.find(file, 'panels')
        finally: ownlibs.ask, services.send = real, send
        self.assertEqual(a, b); self.assertEqual(asked[0], asked[1])


class Library(WithFake):
    def setUp(self): super().setUp(); self.a = Dashboard('Ann'); self.addCleanup(self.a.close); self.kit = self.a.api('/own')
    def build(self, **more): p = self.kit['presets']['lego']; return self.a.api('/own/build', {'confirm': 'CONFIRM', 'library': {**{k: p[k] for k in ('name', 'one', 'icon', 'unit', 'source', 'fields', 'statuses')}, 'extra': [{'label': l, 'kind': k} for l, k in p['extra']], 'cover': {'shape': p['shape'], 'fit': p['fit']}, **more}})['id']
    def key(self, key=KEY): return self.a.api('/art/key?type=games&source=rebrickable', {'key': key})

    def test_the_key(self):
        """Kept like the BoardGameGeek token: never in a backup, a log or the browser."""
        here = lambda: next(s for s in self.a.api('/own')['sources'] if s['id'] == 'rebrickable'); self.assertFalse(here()['ready']); self.assertIn('did not accept', self.a.fails('/art/key?type=games&source=rebrickable', {'key': 'wrong0key0that0is0long0enough'})[1]); self.assertFalse(here()['ready'])
        self.assertTrue(self.key()['configured']); self.assertTrue(here()['ready']); lib = self.build(); self.a.api(f'/own/find?lib={lib}&q=75192'); self.a.api('/items', {'type': lib, 'title': 'x', 'attrs': {'status': 'Built'}})
        for path in ('/own', '/profile', '/items', '/me', f'/art/status?type={lib}'):
            try: self.assertNotIn(KEY, json.dumps(self.a.api(path)), path)
            except urllib.error.HTTPError: pass
        self.assertNotIn(KEY, self.a.raw('/')[0].decode()); z = zipfile.ZipFile(io.BytesIO(self.a.raw('/api/backup')[0])); self.assertFalse(any(KEY.encode() in z.read(n) for n in z.namelist())); self.assertNotIn('art-config', ' '.join(z.namelist())); self.assertNotIn('services', ' '.join(z.namelist())); self.assertNotIn(KEY, self.a.raw('/api/export')[0].decode())
        self.assertNotIn(KEY, (self.a.data.parent / 'log.txt').read_text()); Fake.down = 500; self.assertIn('busy', self.a.fails(f'/own/find?lib={lib}&q=75192')[1]); self.assertNotIn(KEY, (self.a.data.parent / 'log.txt').read_text())
        self.a.api('/art/key?type=games&source=rebrickable', method='DELETE'); self.assertFalse(here()['ready']); self.assertIn('free key', self.a.fails(f'/own/find?lib={lib}&q=75192')[1])

    def test_a_set_from_its_number(self):
        self.key(); lib = self.build(); r = self.a.api(f'/own/find?lib={lib}&q=75192'); hit = r['found'][0]; self.assertEqual((hit['title'], hit['attrs'], r['same']), ('Millennium Falcon', {'genre': 'Star Wars, Ultimate Collector Series', 'year': '2017', 'length': '7541', 'extra_1': '75192-1'}, 'extra_1'))
        i = self.a.api('/items', {'type': lib, 'title': hit['title'], 'attrs': {'status': 'Sealed', **hit['attrs']}})['item']['id']; ids = [i, self.a.api('/items', {'type': lib, 'title': 'By hand', 'attrs': {'status': 'On display'}})['item']['id']]
        self.a.api('/items/bulk', {'ids': ids, 'status': 'Built', 'completed_date': {'how': 'day', 'day': '2024'}}); self.assertEqual({x['attrs']['status'] + x['attrs']['completed_date'] for x in self.a.api('/items')['items']}, {'Built2024'})      # its own words count as the usual ones, here as finished
        p = self.a.api('/profile'); self.assertEqual([s['like'] for s in p['own'][0]['statuses']], ['Backlog', 'In-Progress', 'Completed', 'Completed', 'On Hold']); self.assertEqual(p['statuses'], []); self.assertEqual(p['covers'][lib], {'shape': 'square', 'fit': 'blur'})
        self.a.api('/own/change', {'id': lib, 'library': {'name': 'Bricks'}}); self.assertEqual(len(self.a.api('/profile')['own'][0]['statuses']), 5)

    def test_a_friend_sees_it(self):
        b = Dashboard('Bea'); self.addCleanup(b.close); a = self.a; a.api('/friends/address', {'url': f'http://127.0.0.1:{a.peer}'}); self.key(); lib = self.build(); hit = a.api(f'/own/find?lib={lib}&q=75192')['found'][0]
        i = a.api('/items', {'type': lib, 'title': hit['title'], 'attrs': {'status': 'On display', **hit['attrs'], 'cost': '£650', 'extra_4': 'a hinge'}, 'image_data': 'data:image/png;base64,' + base64.b64encode(PNG).decode()})['item']['id']; fid = b.api('/friends/accept', {'code': a.api('/friends/invite', {'name': 'Bea'})['code']})['friend']['id']; a.api(f'/friends/{fid}/shares', {'shares': None, 'own': [lib]}); b.api(f'/friends/{fid}/sync', {}); got = b.api(f'/friends/library?friend={fid}')
        x = next(y for y in got['items'] if y['type'] == lib); self.assertEqual((x['length'], x['genre'], x['extra_1'], x['status'], x['status_like'], x['cover']), ('7541', 'Star Wars, Ultimate Collector Series', '75192-1', 'On display', 'Completed', True)); self.assertEqual(got['own'][0]['unit'], 'pieces'); self.assertEqual(b.raw(f'/api/friends/{fid}/cover/{i}')[0], PNG)
        for word in ('£650', 'a hinge', KEY): self.assertNotIn(word, json.dumps(got))


if __name__ == '__main__': unittest.main()
