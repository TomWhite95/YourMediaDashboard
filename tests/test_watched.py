"""What was watched on Jellyfin or Trakt: connecting, the list, and what never changes by itself."""
import json, os, sys, threading, time, unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
import stand_in_watching as W
import test_episodes as E
SERVER, URL = W.start(); S = W.STATE
from test_dashboard import Dashboard


class Watched(unittest.TestCase):
    def setUp(self):
        S.update(yes=False, quick=True, down=False, jelly=[], trakt=[], asked=[], refreshed=0); self.tv = ThreadingHTTPServer(('127.0.0.1', 0), E.FakeTV); threading.Thread(target=self.tv.serve_forever, daemon=True).start()
        os.environ.update(MEDIA_TRAKT_TEST=URL, MEDIA_TV_TEST=f'http://127.0.0.1:{self.tv.server_address[1]}')
        try: self.d = Dashboard('Ann')
        finally: del os.environ['MEDIA_TRAKT_TEST'], os.environ['MEDIA_TV_TEST']
    def tearDown(self): self.d.close(); self.tv.shutdown(); self.tv.server_close()
    def post(self, part, **body): return self.d.api('/more/watched/' + part, body)
    def no(self, part, says, **body):
        with self.assertRaises(Exception) as e: self.post(part, **body)
        self.assertIn(says, e.exception.read().decode())
    def items(self, kind): return {i['title']: i for i in self.d.api('/items')['items'] if i['type'] == kind}
    def jelly(self, all=True):
        r = self.post('start', service='jellyfin', url=URL); self.assertEqual((r['code'], r['server']), ('482913', 'Attic')); self.assertFalse(self.post('ready', service='jellyfin', all=all)['on']); S['yes'] = True; self.post('ready', service='jellyfin', all=all); time.sleep(.6); return self.post('look')

    def test_films(self):
        d = self.d; d.api('/items', {'type': 'movies', 'title': 'Old Film', 'attrs': {'status': 'Backlog', 'year': '1990', 'rating': '4'}}); d.api('/items', {'type': 'movies', 'title': 'Seen Film', 'attrs': {'status': 'Completed', 'year': '2001', 'completed_date': '2020-05-05'}})
        S['jelly'] = [W.film('a', 'Old Film', 1990, '2026-12-30T21:00:00.0000000Z'), W.film('b', 'Seen Film', 2001, '2026-12-29T21:00:00Z'), W.film('c', 'New Film', 2024, None), W.film('d', 'Birthday', 2020, '2026-01-01T10:00:00Z', ids=False), W.film('e', 'Old Film', 2015, '2026-12-01T12:00:00Z')]
        l = self.jelly(); self.assertEqual(sorted((g['title'], g['year'], g['have']) for g in l['groups']), [('New Film', 2024, False), ('Old Film', 1990, True), ('Old Film', 2015, False), ('Seen Film', 2001, True)]); self.assertEqual(set(self.items('movies')), {'Old Film', 'Seen Film'})
        ids = {(g['title'], g['year']): g['id'] for g in l['groups']}; self.post('answer', answer='yes', ids=[ids['Old Film', 1990], ids['Seen Film', 2001], ids['New Film', 2024]]); m = self.items('movies')
        a = m['Old Film']['attrs']; self.assertEqual((a['status'], a['completed_date'], a['rating']), ('Completed', '2026-12-30', '4')); self.assertEqual(m['Seen Film']['attrs']['completed_date'], '2020-05-05'); self.assertEqual((m['New Film']['attrs']['status'], m['New Film']['attrs'].get('completed_date')), ('Completed', None))
        l = self.post('answer', answer='no', ids=[ids['Old Film', 2015]]); self.assertEqual(l['groups'], []); self.assertEqual(self.post('look')['new'], 0); self.assertEqual(len(self.items('movies')), 3)

    def test_episodes(self):
        d = self.d; i = d.api('/items', {'type': 'shows', 'title': 'Harbour Lights', 'attrs': {'status': 'In-Progress', 'scope': 'Entire show'}})['item']['id']; d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': i})
        S['jelly'] = [W.part('1', 'Harbour Lights', 1, 1, '2026-12-30T20:00:00Z'), W.part('2', 'Harbour Lights', 1, 2, '2026-12-30T21:00:00Z'), W.part('3', 'No Guide', 2, 5, '2026-12-28T21:00:00Z')]; l = self.jelly(); g = {x['title']: x for x in l['groups']}; self.assertEqual(len(g['Harbour Lights']['rows']), 2)
        self.post('answer', answer='always', ids=[g['Harbour Lights']['id']]); self.assertEqual(self.items('shows')['Harbour Lights']['guide_progress']['episodes']['done'], 2)
        S['jelly'].insert(0, W.part('4', 'Harbour Lights', 2, 1, '2027-01-01T20:00:00Z')); self.post('look'); self.assertEqual(self.items('shows')['Harbour Lights']['guide_progress']['episodes']['done'], 3)   # by itself now
        l = self.post('answer', answer='yes', ids=[g['No Guide']['id']]); self.assertEqual(l['waits'], [{'title': 'No Guide', 'n': 1}]); self.assertEqual(self.items('shows')['No Guide']['attrs']['status'], 'In-Progress')
        S['jelly'].insert(0, W.part('5', 'Somebody Else', 1, 1, '2027-01-01T20:00:00Z')); l = self.post('look'); self.post('answer', answer='never', ids=[l['groups'][0]['id']]); S['jelly'].insert(0, W.part('6', 'Somebody Else', 1, 2, '2027-01-02T20:00:00Z')); self.assertEqual(self.post('look')['groups'], [])

    def test_trakt_and_both_together(self):
        self.no('start', 'didn’t know', service='trakt', id='x' * 40, secret='s' * 40); r = self.post('start', service='trakt', id='c' * 40, secret='s' * 40); self.assertEqual(r['page'], 'https://trakt.tv/activate'); self.assertFalse(self.post('ready', service='trakt')['on']); S['yes'] = True
        S['trakt'] = [{'id': 1, 'type': 'movie', 'watched_at': '2026-12-31T22:00:00.000Z', 'movie': {'title': 'Both', 'year': 2020}}, {'id': 2, 'type': 'episode', 'watched_at': '2026-12-31T20:00:00.000Z', 'episode': {'season': 1, 'number': 3, 'title': 'C'}, 'show': {'title': 'A Show', 'year': 2019}}]; S['jelly'] = [W.film('z', 'Both', 2020, '2026-12-31T22:00:00Z')]
        self.post('ready', service='trakt', all=True); time.sleep(.6); S['yes'] = False; l = self.jelly(); self.assertEqual(sorted(g['title'] for g in l['groups']), ['A Show', 'Both']); self.assertGreater(S['refreshed'], 0)   # the same film twice is one question
        self.assertNotIn('ttoken', json.dumps(l)); self.assertNotIn('ttoken', (self.d.data / 'media.sqlite3').read_bytes().decode('latin1')); self.post('off', service='trakt'); self.assertFalse(self.d.api('/more/watched')['services']['trakt']['on'])

    def test_when_things_go_wrong(self):
        self.no('start', 'isn’t secure', service='jellyfin', url='http://media.example.com'); self.no('start', 'isn’t an address', service='jellyfin', url='ftp://x'); S['quick'] = False; self.no('start', 'switched off', service='jellyfin', url=URL); S['quick'] = True; self.no('ready', 'run out', service='jellyfin')
        self.jelly(); S['down'] = True; t = self.post('look')['services']['jellyfin']['told']; self.assertFalse(t['why']); self.assertTrue(t['away']); S['down'] = False; self.post('look'); self.assertNotIn('away', self.d.api('/more/watched')['services']['jellyfin']['told'])

    def test_from_today(self):
        now = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()); S['jelly'] = [W.film('n', 'Tonight', 2026, now), W.film('o', 'Long Ago', 2000, '2019-01-01T10:00:00Z'), W.film('p', 'Some Time', 2001, None)]; self.assertEqual([g['title'] for g in self.jelly(all=False)['groups']], ['Tonight'])


if __name__ == '__main__': unittest.main()
