"""Adding several at once: what a typed line means, seasons, first covers, duplicates and undo. Against a stand-in for TVmaze."""
import io, json, os, re, struct, sys, threading, time, unittest, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / 'dashboard')]; sys.dont_write_bytecode = True
import test_dashboard as T
import several


def png(shade):
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 2, 3, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress((b'\0' + bytes([shade]) * 2) * 3)) + chunk(b'IEND', b'')


class FakeTV(BaseHTTPRequestHandler):
    """Harbour Lights has forty seasons, of which number 2 has no poster of its own and 41 hasn't been shown yet. Room 104 ends in a number."""
    asked, busy = [], 0
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlsplit(self.path); q = parse_qs(u.query); FakeTV.asked.append(u.path); base = f'http://127.0.0.1:{self.server.server_address[1]}'
        if u.path.startswith('/img/'):
            raw = png(int(u.path.rsplit('/', 1)[1]) % 256); self.send_response(200); self.send_header('Content-Type', 'image/png'); self.end_headers(); self.wfile.write(raw); return
        if FakeTV.busy and u.path.startswith('/shows/'): FakeTV.busy -= 1; self.send_error(429); return
        image = lambda n: {'medium': f'{base}/img/{n}', 'original': f'{base}/img/{n}'}
        shows = {7: {'id': 7, 'name': 'Harbour Lights', 'premiered': '1984-02-01', 'genres': ['Drama', 'Crime'], 'network': {'name': 'Channel 9'}, 'image': image(200)},
                 8: {'id': 8, 'name': 'Harbour Lights: Origins', 'premiered': '2020-01-01', 'genres': [], 'webChannel': {'name': 'Tidebox'}, 'image': None}, 9: {'id': 9, 'name': 'Room 104', 'premiered': '2017-07-28', 'genres': ['Anthology'], 'network': None, 'image': image(201)}}
        if u.path == '/search/shows':
            term = q['q'][0].lower(); data = [{'score': 1, 'show': s} for s in (shows[8], shows[7], shows[9]) if set(term.split()) & set(s['name'].lower().replace(':', '').split())]
        elif m := re.fullmatch(r'/shows/(\d+)', u.path): data = shows[int(m.group(1))]
        elif m := re.fullmatch(r'/shows/(\d+)/episodes', u.path):
            count = {7: 41, 8: 1, 9: 4}[int(m.group(1))]
            data = [{'season': s, 'number': e, 'airdate': f'{1983 + s if s < 41 else 2099}-03-0{e}', 'runtime': 50} for s in range(1, count + 1) for e in (1, 2, 3)]
        elif u.path == '/shows/7/seasons': data = [{'number': s, 'image': None if s == 2 else image(s)} for s in range(1, 42)]
        else: data = []
        raw = json.dumps(data).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(raw)


class SeveralTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tv = ThreadingHTTPServer(('127.0.0.1', 0), FakeTV); threading.Thread(target=cls.tv.serve_forever, daemon=True).start()
        os.environ.update(MEDIA_TV_TEST=f'http://127.0.0.1:{cls.tv.server_address[1]}', MEDIA_STEAM_PAUSE='0.01'); cls.d = T.Dashboard('Jess')
        for k in ('MEDIA_TV_TEST', 'MEDIA_STEAM_PAUSE'): del os.environ[k]
    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.tv.shutdown()

    def find(self, line, kind='shows'): return self.d.api('/several/find', {'type': kind, 'line': line})
    def filled(self):
        for _ in range(400):
            now = self.d.api('/several/filling')
            if not now['left']: return now
            time.sleep(.03)
        self.fail(f'covers never finished: {now}')
    def items(self): return {(i['title'], i['attrs'].get('series_number', '')): i for i in self.d.api('/items')['items']}

    def test_1_what_a_line_means(self):
        for line, title, seasons in (('Harbour Lights', 'Harbour Lights', None), ('Harbour Lights 1-3', 'Harbour Lights', [1, 2, 3]), ('Harbour Lights season 3', 'Harbour Lights', [3]), ('Harbour Lights S1-2, 7', 'Harbour Lights', [1, 2, 7]), ('Harbour Lights all seasons', 'Harbour Lights', 'all'),
                                     ('- Harbour Lights 2, 4 & 6', 'Harbour Lights', [2, 4, 6]), ('3. Harbour Lights', 'Harbour Lights', None), ('Room 104', 'Room 104', None), ('Room 104 season 2', 'Room 104', [2]), ('24', '24', None), ('Space: 1999', 'Space: 1999', None), ('Now 1980-1990', 'Now 1980-1990', None)):
            self.assertEqual(several.split(line, 'shows'), (title, seasons), line)
        self.assertEqual(several.split('Night Ferry 1-3', 'games'), ('Night Ferry 1-3', None)); self.assertEqual(several.numbers('5-2, 9'), [2, 3, 4, 5, 9]); self.assertEqual(several.numbers('1-9999'), [])

    def test_2_a_long_show_season_by_season(self):
        d = self.d; f = self.find('harbour lights all seasons'); self.assertEqual((f['hits'][0]['title'], f['hits'][0]['year'], f['hits'][0]['about'], f['wanted']), ('Harbour Lights', '1984', 'Channel 9', 'all'))   # the one with that very name, though it came second
        self.assertEqual([s['number'] for s in f['seasons']], list(range(1, 41))); self.assertEqual((f['seasons'][4]['year'], f['seasons'][4]['hours'], f['seasons'][4]['episodes']), ('1988', '2.5', 3))
        before = len(FakeTV.asked); body = {'type': 'shows', 'status': 'Backlog', 'platform': 'DVD', 'categories': 'Rainy days', 'entries': [{'title': 'Harbour Lights', 'season': s['number'], 'year': s['year'], 'length': s['hours'], 'id': '7'} for s in f['seasons']]}
        got = d.api('/several', body); self.assertEqual((got['added'], got['skipped']), (40, 0)); now = self.filled(); self.assertEqual((now['total'], now['none']), (40, 0))
        items = self.items(); five, two = items[('Harbour Lights', '5')], items[('Harbour Lights', '2')]
        self.assertEqual({k: five['attrs'][k] for k in ('scope', 'year', 'length', 'creator', 'genre', 'platform', 'categories', 'status')}, {'scope': 'One season', 'year': '1988', 'length': '2.5', 'creator': 'Channel 9', 'genre': 'Drama, Crime', 'platform': 'DVD', 'categories': 'Rainy days', 'status': 'Backlog'})
        self.assertEqual(d.raw(five['cover'])[0], png(5)); self.assertEqual(d.raw(two['cover'])[0], png(200))   # its own poster, or the show's
        self.assertLess(len([p for p in FakeTV.asked[before:] if not p.startswith('/img/')]), 4)   # forty seasons, hardly any questions
        # nothing doubles
        again = self.find('Harbour Lights'); self.assertEqual((again['hits'][0]['have']['whole'], len(again['hits'][0]['have']['seasons'])), (False, 40)); self.assertIn('already', d.fails('/several', body)[1])
        self.assertEqual(d.api('/several', {**body, 'entries': body['entries'][:2] + [{'title': 'Harbour Lights', 'id': '7'}]})['added'], 1); self.filled(); whole = self.items()[('Harbour Lights', '')]; self.assertEqual((whole['attrs']['scope'], whole['attrs']['year']), ('Whole show', '1984'))

    def test_3_undo(self):
        d = self.d; before = len(d.api('/items')['items']); pictures = lambda: len(list((d.data / 'assets').glob('user-*'))); had = pictures()
        d.api('/several', {'type': 'shows', 'entries': [{'title': 'Room 104', 'season': n, 'id': '9'} for n in (1, 2, 3)]}); self.filled(); self.assertEqual(pictures(), had + 3)
        mine = self.items()[('Room 104', '2')]['id']; time.sleep(1.1); d.api(f'/items/{mine}', {'attrs': {'rating': '4'}}, method='PATCH')
        undone = d.api('/import/undo', {}); self.assertEqual((undone['removed'], undone['kept']), (2, 1)); self.assertEqual((len(d.api('/items')['items']), pictures()), (before + 1, had + 1))

    def test_3b_for_later_seen_or_not_for_me(self):
        """A list from an AI, with something said about each (#86)."""
        d = self.d; r = d.api('/several', {'type': 'movies', 'entries': [{'title': 'The Long Harbour', 'year': '2019', 'as': 'seen', 'rating': 4.5}, {'title': 'Night Buses', 'as': 'want'}, {'title': 'Odd Stars', 'as': 'seen', 'rating': 'x'}], 'no': [{'title': 'A Quiet Kiln', 'year': '2008'}, {'title': 'a quiet kiln!'}, 5]}); self.assertEqual((r['added'], r['no']), (3, 2))
        now = {i['title']: i['attrs'] for i in d.api('/items')['items'] if i['type'] == 'movies'}; self.assertEqual({k: now['The Long Harbour'].get(k) for k in ('status', 'rating', 'date_unknown', 'completed_date')}, {'status': 'Completed', 'rating': '4.5', 'date_unknown': 'yes', 'completed_date': None}); self.assertEqual((now['Night Buses']['status'], now['Odd Stars'].get('rating')), ('Watchlist', None))
        self.assertEqual(d.api('/several/no')['list'], {'movies': [{'title': 'A Quiet Kiln', 'year': '2008'}]}); last = d.api('/import/last')['last']; self.assertEqual(d.api('/several', {'type': 'movies', 'entries': [], 'no': [{'title': 'Loud Kiln'}]})['added'], 0); self.assertEqual(d.api('/import/last')['last'], last)  # nothing was added, so Undo still means the time before
        d.api('/several', {'type': 'movies', 'entries': [{'title': 'A Quiet Kiln', 'as': 'want'}]}); self.assertEqual([x['title'] for x in d.api('/several/no')['list']['movies']], ['Loud Kiln']); self.assertEqual(d.api('/several/no', {'type': 'movies', 'drop': ['loud kiln']})['list'].get('movies'), []); self.assertEqual(d.fails('/several/no', {'type': 'nope'})[0], 400); self.assertEqual(d.fails('/several', {'type': 'movies', 'entries': []})[0], 400)
        for i in d.api('/items')['items']:
            if i['type'] == 'movies': d.api(f'/items/{i["id"]}', method='DELETE', body={})

    def test_4_a_busy_website(self):
        d = self.d; several_before = self.find('Harbour Lights Origins'); FakeTV.busy = 1
        d.api('/several', {'type': 'shows', 'entries': [{'title': 'Harbour Lights: Origins', 'id': '8'}, {'title': 'Never Heard Of It'}]}); self.assertEqual(d.api('/several/filling')['left'], 1)   # nothing to look up for the second
        self.assertTrue(several_before['hits']); d.api('/items/' + str(self.items()[('Harbour Lights: Origins', '')]['id']), method='DELETE')   # deleted while it waits
        self.assertEqual(d.api('/several/filling')['left'], 0); self.assertIn(('Never Heard Of It', ''), self.items()); FakeTV.busy = 0

    def test_6_one_that_was_picked(self):
        """Adding one thing: a quick list, then its facts and its cover on their own."""
        d = self.d; FakeTV.asked.clear(); several._kept.clear(); quick = d.api('/several/find', {'type': 'shows', 'line': 'Room 104 season 2', 'quick': True}); self.assertEqual((quick['hits'][0]['id'], quick['wanted'], quick['seasons']), ('9', [2], []))
        r = d.api('/lookup/pick?type=shows&id=7&title=Harbour%20Lights'); self.assertEqual((r['attrs']['creator'], r['attrs']['year'], r['attrs']['length'], len(r['seasons']), r['released']), ('Channel 9', '1984', '100', 40, {'first': '1984-03-01', 'last': '2023-03-03'}))
        get = lambda **q: d.open_.open(f'http://127.0.0.1:{d.port}/api/lookup/cover?' + '&'.join(f'{k}={v}' for k, v in q.items()))
        for season, shade in (('3', 3), ('2', 200), ('', 200)):   # its own poster, or else the show's
            with get(type='shows', id='7', title='x', season=season) as reply: self.assertEqual((reply.headers['Content-Type'], reply.read()), ('image/png', png(shade)))
        for bad in ('/lookup/cover?type=shows&id=../x', '/lookup/cover?type=shows&id=8', '/lookup/cover?type=cars&id=Q5'): self.assertEqual(d.fails(bad)[0], 404, bad)
        self.assertEqual(d.fails('/lookup/pick?type=books&id=../x')[0], 400)

    def test_5_checked(self):
        d = self.d
        for bad in ({'type': 'shows', 'entries': []}, {'type': 'shows', 'entries': [{'title': 'x', 'season': '2'}]}, {'type': 'shows', 'entries': [{'title': 'x', 'season': -1}]}, {'type': 'cars', 'entries': [{'title': 'x'}]}, {'type': 'shows', 'status': 'Nonsense', 'entries': [{'title': 'x'}]}, {'type': 'shows', 'entries': [{'title': 'x'}] * 501}):
            self.assertEqual(d.fails('/several', bad)[0], 400, str(bad)[:80])
        self.assertEqual(d.fails('/several/seasons?id=../x')[0], 400); self.assertNotIn(('x', ''), self.items())
        self.assertEqual(several.usable('https://evil.example/a.png'), ''); self.assertEqual(several.usable('http://127.0.0.1:1/a.png'), '')


class OthersTest(unittest.TestCase):
    """Games, books and films: the first cover of the first place that has the right title."""
    def test_first_cover(self):
        import artwork, lookup
        kept = lookup.pages, lookup.details, artwork.search, artwork.images, artwork.download, artwork.key_for; got = []
        picture = png(9)
        try:
            lookup.pages = lambda kind, title, pictures=False: [{'title': 'Salt Road (novel)', 'description': '1998 novel', 'pageprops': {'wikibase_item': 'Q5'}, 'thumbnail': {'source': 'https://upload.wikimedia.org/salt.png'}}]
            lookup.details = lambda kind, item, title: {'attrs': {'creator': 'I. Marsh', 'year': '1998'}}; artwork.key_for = lambda s: ''
            artwork.search = lambda kind, term, key, source: {'found': [{'id': 'OL1W', 'name': 'Another Thing', 'year': 1}, {'id': 'OL2W', 'name': 'Salt Road, I. Marsh', 'year': 1998}]}
            artwork.images = lambda kind, item, *a, **k: {'images': [{'url': f'https://covers.openlibrary.org/{item}.jpg', 'thumb': f'https://covers.openlibrary.org/{item}-s.jpg'}]}
            artwork.download = lambda url, limit, source, headers=None: got.append(url) or picture
            several._kept.clear(); found = several.find('books', 'Salt Road'); self.assertEqual({k: found['hits'][0][k] for k in ('id', 'title', 'year')}, {'id': 'Q5', 'title': 'Salt Road', 'year': '1998'})
            r = several.fill('books', 'Salt Road', 'Q5'); self.assertEqual((r['cover'], r['attrs']['creator'], got), (picture, 'I. Marsh', ['https://covers.openlibrary.org/OL2W.jpg']))
            several._kept.clear(); got.clear(); r = several.fill('movies', 'Salt Road', 'Q5'); self.assertEqual(got, ['https://upload.wikimedia.org/salt.png'])
            got.clear(); self.assertIsNone(several.fill('books', 'Salt Road', 'Q5', has_cover=True)['cover']); self.assertEqual(got, [])
            def closed(*a, **k): raise ValueError('Wikipedia is busy. Wait a minute and try again.')
            lookup.details = closed; self.assertFalse(several.fill('books', 'Salt Road', 'Q5')['again'])   # remembered
            several._kept.clear(); self.assertTrue(several.fill('books', 'Salt Road', 'Q5')['again'])
        finally: several._kept.clear(); lookup.pages, lookup.details, artwork.search, artwork.images, artwork.download, artwork.key_for = kept


if __name__ == '__main__': unittest.main()
