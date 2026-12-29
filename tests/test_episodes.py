"""Episode guides: the list from a stand-in for TVmaze, gaps from a stand-in for Wikipedia, ticks that last, and what comes next."""
import base64, json, os, re, sys, threading, time, unittest
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / 'dashboard')]; sys.dont_write_bytecode = True
import test_dashboard as T
import episodes, lookup, several
from test_several import png

today = date.today(); ahead = lambda n: (today + timedelta(days=n)).isoformat()


def ep(i, s, n, when, name='', about='', **more): return {'id': i, 'season': s, 'number': n, 'type': 'regular' if n else 'significant_special', 'name': name or f'Tide {i}', 'airdate': when, 'airtime': '', 'airstamp': f'{when}T12:00:00+00:00' if when else None, 'runtime': 45, 'summary': about, **more}


class FakeTV(BaseHTTPRequestHandler):
    """Harbour Lights: two seasons, the second under way. Old Quay: ended, with holes that Wikipedia can fill. Empty: nothing yet."""
    busy, asked = False, []
    harbour = [ep(101, 1, 1, '2020-01-05', 'Low <b>Water</b>', '<p>A boat comes in &amp; nobody is aboard.</p>'), ep(102, 1, 2, '2020-01-12', '</script><script>alert(1)</script>', '<img src=x onerror=alert(1)>Fog.'), ep(150, 1, None, '2020-12-25', 'Christmas Tide'),
               ep(201, 2, 1, ahead(-7), 'Return'), ep(202, 2, 2, ahead(-1), 'Undertow'), ep(203, 2, 3, ahead(6)), ep(204, 2, 4, '', '')]
    quay = [ep(301, 1, 1, '1984-02-01', 'The Lamp'), ep(302, 1, 2, '', 'The Rope'), ep(303, 1, 3, '1984-02-15', 'The Net', '<p>Already described.</p>'), ep(304, 2, 1, '1985-02-01', 'Something Else')]
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlsplit(self.path); q = parse_qs(u.query); FakeTV.asked.append(u.path); base = f'http://127.0.0.1:{self.server.server_address[1]}'
        if FakeTV.busy: self.send_error(429); return
        if u.path.startswith('/img/'): self.send_response(200); self.send_header('Content-Type', 'image/png'); self.end_headers(); self.wfile.write(png(9)); return
        shows = {7: {'id': 7, 'name': 'Harbour Lights', 'premiered': '2020-01-05', 'status': 'Running', 'genres': ['Drama'], 'network': {'name': 'Channel 9'}, 'image': {'medium': f'{base}/img/1', 'original': f'{base}/img/1'}},
                 8: {'id': 8, 'name': 'Old Quay', 'premiered': '1984-02-01', 'status': 'Ended', 'genres': [], 'network': None, 'image': None}, 9: {'id': 9, 'name': 'Empty', 'premiered': None, 'status': 'In Development', 'image': None}}
        if u.path == '/wiki': data = {'query': {'pages': [{'title': 'List of Old Quay episodes', 'revisions': [{'slots': {'main': {'content': WIKI}}}]}] if 'Old Quay' in q.get('titles', [''])[0] else []}}
        elif u.path == '/search/shows': data = [{'show': s} for s in shows.values() if set(q['q'][0].lower().split()) & set(s['name'].lower().split())]
        elif m := re.fullmatch(r'/shows/(\d+)', u.path):
            if int(m.group(1)) not in shows: self.send_error(404); return
            data = shows[int(m.group(1))]
        elif m := re.fullmatch(r'/shows/(\d+)/episodes', u.path): data = {7: FakeTV.harbour, 8: FakeTV.quay, 9: []}[int(m.group(1))]; data = data if q.get('specials') else [e for e in data if e['number']]
        else: data = []
        raw = json.dumps(data).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(raw)


WIKI = """== Episodes ==
=== Series 1 (1984) ===
{{Episode table|episodes=
{{Episode list
 |EpisodeNumber=1 |EpisodeNumber2=1
 |Title=The Lamp
 |ShortSummary='''Ada''' lights [[Lighthouse|the lamp]]{{efn|A note with | a bar}}.<ref name="x">Source</ref> It goes out.
}}
{{Episode list
 |EpisodeNumber=2 |EpisodeNumber2=2
 |Title=[[Rope|The Rope]]
 |ShortSummary=<script>alert(1)</script>Bo ties a knot.
}}
{{Episode list|EpisodeNumber2=3|Title=The Net|ShortSummary=Not needed.}}
}}
=== Series 2 (1985) ===
{{Episode list|EpisodeNumber=4|EpisodeNumber2=1|Title=A Different Show|ShortSummary=Must not be used.}}
"""


class PartsTest(unittest.TestCase):
    def test_dates_and_what_is_out(self):
        out = lambda **e: episodes.is_out({'date': '', **e}); soon = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(timespec='seconds'); ago = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec='seconds')
        self.assertEqual([out(date=ahead(-1)), out(date=ahead(0)), out(date=ahead(1)), out(), out(out=True), out(date=ahead(0), **{'from': soon}), out(date=ahead(0), **{'from': ago}), out(date=ahead(-1), **{'from': 'rubbish'})], [True, True, False, False, True, False, True, True])

    def test_next(self):
        rows = [{'id': f'tvm-{i}', 's': 1, 'n': i, 'title': 'x', 'date': d} for i, d in enumerate(('2020-01-01', '2020-01-08', '2020-01-15', ahead(5)), 1)]; data = {'maze': 7, 'status': 'Running', 'episodes': rows}
        nexts = lambda *seen: [e['n'] for e in episodes.progress(data, {'tv-7-tracker-v1': json.dumps({'done': {f'tvm-{i}': '' for i in seen}})})['next']]
        self.assertEqual([nexts(), nexts(1), nexts(1, 3), nexts(3), nexts(1, 2, 3), nexts(1, 2, 3, 4)], [[1], [2], [4, 2], [4, 1], [4], []])
        for bad in (None, {}, {'tv-7-tracker-v1': 'x'}, {'tv-7-tracker-v1': '[]'}, {'tv-7-tracker-v1': '{"done":[1]}'}, {'tv-7-tracker-v1': '7'}): self.assertEqual(episodes.progress(data, bad)['episodes'], {'done': 0, 'total': 4})

    def test_wikipedia_fills_only_what_fits(self):
        rows = [{'id': f'tvm-{e["id"]}', 's': e['season'], 'n': e['number'], 'title': e['name'], 'date': e['airdate'] or '1984-02-08', 'about': episodes.plain(e['summary'])} for e in FakeTV.quay]; real = lookup.get; asked = []
        lookup.get = lambda address, params: asked.append(params['titles']) or {'query': {'pages': [{'title': 'List of Old Quay episodes', 'revisions': [{'slots': {'main': {'content': WIKI}}}]}, {'title': 'Old Quay season 9', 'missing': True}]}}
        try: self.assertEqual(episodes.fill_gaps('Old Quay', rows), 2)
        finally: lookup.get = real
        self.assertEqual([r['about'] for r in rows], ['Ada lights the lamp. It goes out.', 'alert(1) Bo ties a knot.', 'Already described.', '']); self.assertIn('List of Old Quay episodes', asked[0])
        def down(*_): raise ValueError('Wikipedia is busy.')
        lookup.get = down
        try: self.assertEqual(episodes.fill_gaps('Old Quay', [{**rows[0], 'about': ''}]), 0)
        finally: lookup.get = real

    def test_long_descriptions_end_at_a_sentence(self):
        long = 'One two three. ' * 60; cut = episodes.plain(long); self.assertTrue(cut.endswith('three.') and len(cut) <= 420); self.assertTrue(episodes.plain('word ' * 200).endswith('word…'))


class EpisodesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tv = ThreadingHTTPServer(('127.0.0.1', 0), FakeTV); threading.Thread(target=cls.tv.serve_forever, daemon=True).start()
        cls.env = dict(MEDIA_TV_TEST=f'http://127.0.0.1:{cls.tv.server_address[1]}', MEDIA_STEAM_PAUSE='0.01'); os.environ.update(cls.env); cls.d = T.Dashboard('Jess')
        for k in cls.env: del os.environ[k]
    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.tv.shutdown()
    def restart(self):   # answers are kept for an hour, so a later look needs a fresh start
        d = self.d; d.stop(); os.environ.update(self.env)
        try: d.start()
        finally:
            for k in self.env: del os.environ[k]
        d.csrf = d.api('/login', {'password': T.PASSWORD}).get('csrf') or d.api('/status')['csrf']
    def item(self, i): return next(x for x in self.d.api('/items')['items'] if x['id'] == i)
    def add(self, title, **attrs): return self.d.api('/items', {'type': 'shows', 'title': title, 'attrs': {'status': 'In-Progress', **attrs}})['item']['id']
    def file(self, i): return next(p for p in (self.d.data / 'walkthroughs').glob('*/index.html') if p.parent.name == self.folder(i))
    def folder(self, i):
        import sqlite3; c = sqlite3.connect(self.d.data / 'media.sqlite3')
        try: return c.execute('SELECT walkthrough_dir FROM items WHERE id=?', (i,)).fetchone()[0]
        finally: c.close()
    def tick(self, i, *ids): self.d.api(f'/items/{i}/guide-progress', {'storage': {'tv-7-tracker-v1': json.dumps({'done': {f'tvm-{n}': '2026-01-01T10:00:00.000Z' for n in ids}})}, 'progress': {'mode': 'episodes', 'episodes': {'done': 99, 'total': 99}}})
    def guide(self, i): return episodes.read(self.file(i).read_bytes())

    def test_1_look(self):
        show = self.d.api('/episodes/look', {'id': '7'}); self.assertEqual((show['title'], show['status'], show['specials']), ('Harbour Lights', 'Running', 1)); self.assertEqual([(s['number'], s['episodes'], s['out']) for s in show['seasons']], [(1, 2, 2), (2, 4, 2)])
        for bad in ('', 'x', '7/../8', None, 99): self.assertIn(self.d.fails('/episodes/look', {'id': bad})[0], (400, 422), bad)
        self.assertIn('no episodes', self.d.fails('/episodes/save', {'id': '9', 'seasons': 'all', 'item': None})[1]); self.assertIn('season', self.d.fails('/episodes/save', {'id': '7', 'seasons': [], 'item': None})[1])

    def test_2_make_tick_and_next(self):
        d = self.d; i = self.add('Harbour Lights'); r = d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': i}); self.assertEqual((r['count'], r['art_wanted'], r['added'], r['item']['walkthrough_file']), (6, True, False, True))
        p = r['item']['guide_progress']; self.assertEqual((p['episodes'], p['episodes_pct'], p['next']), ({'done': 0, 'total': 6}, 0, [{'id': 'tvm-101', 's': 1, 'n': 1, 'title': 'Low Water', 'date': '2020-01-05'}]))
        page = self.file(i).read_text(encoding='utf-8'); self.assertNotIn('<script>alert(1)', page); self.assertNotIn('onerror=alert', page); self.assertIn('may contain inaccuracies', page); self.assertNotIn('Game Name', page); self.assertNotIn('SteamGridDB', page); facts = self.guide(i); self.assertEqual((facts['episodes'][0]['title'], facts['episodes'][0]['about'], facts['episodes'][1]['about']), ('Low Water', 'A boat comes in & nobody is aboard.', 'Fog.'))
        self.tick(i, 101, 102, 201); p = self.item(i)['guide_progress']; self.assertEqual((p['episodes'], p['episodes_pct'], p['next'][0]['n'], p['next'][0]['s']), ({'done': 3, 'total': 6}, 50, 2, 2))   # counted from the ticks, not from what the page claims
        self.tick(i, 101, 102, 201, 202); p = self.item(i)['guide_progress']; self.assertEqual((p['next'][0]['date'], p['ended']), (ahead(6), False)); self.assertNotIn('from', p['next'][0])   # no real time, so no moment
        view = d.raw(f'/walkthrough/{i}')[0].decode(); self.assertIn('id="find-art"', view); self.assertIn('"maze": "7"', view); self.assertIn('"reads": false', view); self.assertIn('"own": {"can": false', view)

    def test_3_newer_list_keeps_ticks_and_art(self):
        d = self.d; i = self.add('Harbour Lights', series_number='2', scope='One season'); d.api('/episodes/save', {'id': '7', 'seasons': [2], 'item': i}); self.assertEqual(self.guide(i)['one'], 'Season 2'); self.tick(i, 201, 203)
        art = {'savedAt': '2026-01-01T10:00:00.000Z', 'wall': 'data:image/jpeg;base64,/9j/AAAA'}; d.api(f'/items/{i}/guide-art', {'art': art}); folder = self.folder(i); keep = FakeTV.harbour
        try:
            FakeTV.harbour = [e for e in keep if e['id'] not in (203, 204)] + [ep(999, 2, 3, ahead(8), 'Renamed'), ep(204, 2, 4, ahead(13), 'Named now'), ep(205, 2, 5, ahead(20))]; self.restart()
            r = d.api('/episodes/fresh', {'item': i}); self.assertEqual(r['new'], 1); p = r['item']['guide_progress']; self.assertEqual((p['episodes'], self.folder(i)), ({'done': 2, 'total': 5}, folder))   # number 203 is 999 now, and still ticked
            facts = {e['n']: e for e in self.guide(i)['episodes']}; self.assertEqual((facts[3]['id'], facts[3]['title'], facts[3]['date'], facts[4]['title']), ('tvm-203', 'Renamed', ahead(8), 'Named now')); self.assertIn(art['wall'].encode(), self.file(i).read_bytes())
            again = d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': i}); self.assertEqual((again['item']['guide_progress']['episodes']['done'], again['art_wanted']), (1, False)); self.assertIn(art['wall'].encode(), self.file(i).read_bytes())   # made again from nothing: 999 is its own episode
            FakeTV.harbour = keep[:1]; self.restart(); before = self.file(i).read_bytes(); self.assertIn('far fewer', d.fails('/episodes/fresh', {'item': i})[1]); self.assertEqual(self.file(i).read_bytes(), before)
        finally: FakeTV.harbour = keep; self.restart()

    def test_3b_out_on_its_day_when_nobody_knows_the_time(self):
        """TVmaze gives a streaming episode without a time a stand-in one: noon where the show is from, 17:00 here for an American one."""
        d = self.d; keep = FakeTV.harbour; late = (datetime.now(timezone.utc) + timedelta(hours=5)).replace(microsecond=0); early = late - timedelta(hours=10); air = lambda x: x.date().isoformat()
        try:
            FakeTV.harbour = keep[:2] + [ep(201, 2, 1, ahead(0), airstamp=late.isoformat()), ep(202, 2, 2, air(late), airtime='21:00', airstamp=late.isoformat()), ep(203, 2, 3, air(early), airtime='09:00', airstamp=early.isoformat())]; self.restart()
            i = self.add('Harbour Lights'); d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': i}); g = {e['id']: e for e in self.guide(i)['episodes']}; now = datetime.now().astimezone()
            self.assertEqual([('from' in g[k], episodes.is_out(g[k], now)) for k in ('tvm-201', 'tvm-202', 'tvm-203')], [(False, True), (True, False), (True, True)])
            self.tick(i, 101, 102); self.assertEqual(self.item(i)['guide_progress']['next'][0]['id'], 'tvm-201')
            f = self.file(i); f.write_text(f.read_text(encoding='utf-8').replace('"from": ', '"at": '), encoding='utf-8'); self.assertTrue(episodes.stale(self.guide(i)))   # one made before 5.0.1, checked today already
            self.assertEqual([x['id'] for x in d.api('/episodes/fresh', {})['items'] if x['id'] == i], [i]); self.assertFalse(episodes.stale(self.guide(i))); self.assertEqual(self.item(i)['guide_progress']['episodes']['done'], 2)
        finally: FakeTV.harbour = keep; self.restart()

    def test_4_once_a_day_by_itself(self):
        d = self.d; i, off, done = self.add('Harbour Lights A'), self.add('Harbour Lights B'), self.add('Harbour Lights C', status='Completed')
        for n, fresh in ((i, True), (off, False), (done, True)): d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': n, 'fresh': fresh}); f = self.file(n); f.write_text(re.sub(r'"checked": "[\d-]+"', '"checked": "2020-01-01"', f.read_text(encoding='utf-8')), encoding='utf-8')
        try:
            FakeTV.busy = True; self.restart(); self.assertEqual(d.api('/episodes/fresh', {})['items'], []); self.assertEqual(self.guide(i)['checked'], '2020-01-01')
        finally: FakeTV.busy = False
        self.assertEqual([x['id'] for x in d.api('/episodes/fresh', {})['items'] if x['id'] in (i, off, done)], [i]); self.assertEqual(d.api('/episodes/fresh', {})['items'], []); self.assertEqual(self.guide(off)['checked'], '2020-01-01')

    def test_5_new_show_seen_already(self):
        d = self.d; r = d.api('/episodes/save', {'id': '8', 'seasons': 'all', 'item': None, 'watched': True}); p = r['item']['guide_progress']; self.assertTrue(r['added']); self.assertEqual((r['item']['title'], r['item']['attrs']['status'], r['item']['attrs']['year']), ('Old Quay', 'Backlog', '1984'))
        self.assertEqual((p['episodes'], p['episodes_pct'], p['next'], p['ended']), ({'done': 4, 'total': 4}, 100, [], True))   # the undated second episode is out, since the third is
        self.assertEqual([e['about'][:20] for e in self.guide(r['item']['id'])['episodes']], ['Ada lights the lamp.', 'alert(1) Bo ties a k', 'Already described.', ''])
        one = d.api('/episodes/save', {'id': '7', 'seasons': [2], 'item': None, 'watched': True})['item']; self.assertEqual((one['attrs']['scope'], one['attrs']['series_number'], one['guide_progress']['episodes']), ('One season', '2', {'done': 2, 'total': 4}))
        keep, episodes.MOST = episodes.MOST, 5; real = several.tv
        try:
            several.tv = lambda path, params=None: {'id': 7, 'name': 'Harbour Lights', 'status': 'Running'} if path == '/shows/7' else {'rows': FakeTV.harbour}
            self.assertRaisesRegex(ValueError, '6 episodes, too many', episodes.make, episodes.tidy({'id': '7', 'seasons': 'all'})); self.assertEqual(len(episodes.make(episodes.tidy({'id': '7', 'seasons': [2]}))['data']['episodes']), 4)
        finally: episodes.MOST = keep; several.tv = real
        for bad in ({'item': 'x'}, {'item': 99999}, {'seasons': ['1']}, {'seasons': [True]}, {'seasons': 'some'}): self.assertIn(d.fails('/episodes/save', {'id': '7', 'seasons': 'all', 'item': None, **bad})[0], (400, 404, 422), bad)
        game = d.api('/items', {'type': 'games', 'title': 'Harbour', 'attrs': {}})['item']['id']; d.fails('/episodes/save', {'id': '7', 'seasons': 'all', 'item': game}); self.assertFalse(self.item(game)['walkthrough_file'])

    def test_6_a_file_that_comes_back(self):
        d = self.d; page = d.api('/episodes/page', {'id': '7', 'seasons': 'all', 'specials': True}); self.assertEqual((page['count'], page['file']), (7, 'harbour-lights-episodes.html')); data = base64.b64encode(page['html'].encode()).decode()
        got = d.api('/guides/read', {'filename': page['file'], 'data': data}); self.assertEqual((got['game'], got['show'], got['whole']), ('Harbour Lights', True, True))
        i = self.add('Harbour Lights D'); r = d.api(f'/items/{i}/walkthrough', {'filename': got['filename'], 'data': got['data']})['item']; self.assertEqual(r['guide_progress']['episodes'], {'done': 0, 'total': 7}); self.assertEqual(self.guide(i)['episodes'][2]['title'], 'Christmas Tide')
        self.assertIsNone(episodes.read(b'<html></html>'))
        for wrong in ('"id": "tvm-101"', '"date": "2020-01-05"'): self.assertIsNone(episodes.read(page['html'].replace(wrong, wrong.split(':')[0] + ': "x"').encode()), wrong)

    def test_7_library_off(self):
        d = self.d; d.api('/profile', {'libraries': ['games']}); self.assertIn('Switch TV', d.fails('/episodes/look', {'id': '7'})[1]); d.api('/profile', {'libraries': ['games', 'books', 'movies', 'shows']})


if __name__ == '__main__': unittest.main()
