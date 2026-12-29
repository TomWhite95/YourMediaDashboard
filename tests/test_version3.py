"""Version 3: waiting lists, the calendar, ticks from outside a guide, the feed, championships and the news after an update."""
import base64, json, os, re, sqlite3, sys, threading, time, unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / 'dashboard')]; sys.dont_write_bytecode = True
import test_dashboard as T
from test_episodes import FakeTV, ahead
import clubs, episodes, layout, lookup, releases, shelf

FACE = 'data:image/png;base64,' + base64.b64encode(T.PNG).decode()


def stand_in(cls):
    cls.tv = ThreadingHTTPServer(('127.0.0.1', 0), FakeTV); threading.Thread(target=cls.tv.serve_forever, daemon=True).start()
    os.environ.update(MEDIA_TV_TEST=f'http://127.0.0.1:{cls.tv.server_address[1]}', MEDIA_STEAM_PAUSE='0.01')


def done():
    for k in ('MEDIA_TV_TEST', 'MEDIA_STEAM_PAUSE'): os.environ.pop(k, None)


class PartsTest(unittest.TestCase):
    def test_one_waiting_list_with_three_names(self):
        self.assertEqual([shelf.fit(w, k) for w, k in (('Wishlist', 'books'), ('watch list', 'books'), ('Wishlist', 'movies'), ('Reading List', 'shows'), ('Watchlist', 'games'), ('Backlog', 'books'), (None, 'books'))], ['Reading List', 'watch list', 'Watchlist', 'Watchlist', 'Wishlist', 'Backlog', None])
        self.assertEqual({shelf.base(w) for w in ('Wishlist', 'watchlist', 'READING LIST')}, {'Wishlist'}); self.assertEqual(shelf.named('reading list'), 'Reading List')

    def test_rotation_keeps_only_what_makes_sense(self):
        rows = layout.rotation([{'key': 'movies', 'show': ['sub', 'x', 'button'], 'hidden': [3, 3, 'a', -1, True]}, {'key': 'cat:  Cosy   nights ', 'which': 'all'}, {'key': 'CAT:x'}, {'key': 'cat:cosy nights'}, {'key': 'cat: '}, {'key': 'vinyl'}, 5, {'key': 'movies'}])
        self.assertEqual([(r['key'], r['show'], r['which'], r['hidden']) for r in rows], [('movies', ['sub', 'button'], 'open', [3]), ('cat:Cosy nights', None, 'all', [])])
        self.assertEqual([r['key'] for r in layout.renamed(rows, 'COSY nights', 'Snug')], ['movies', 'cat:Snug']); self.assertEqual([r['key'] for r in layout.renamed(rows, 'cosy nights', '')], ['movies'])
        self.assertEqual(layout.rotation('x'), []); self.assertEqual(layout.calendar({'every': 'minute', 'country': 'XX'}), {'every': 'day', 'country': ''}); self.assertEqual(layout.feed({'libraries': ['movies', 'x'], 'who': '../'}), {'libraries': ['movies'], 'who': '', 'away': []})

    def test_release_day_per_country(self):
        def claim(day, *places, precision=11, rank='normal'): return {'rank': rank, 'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'time': f'+{day}T00:00:00Z', 'precision': precision}}}, 'qualifiers': {'P291': [{'datavalue': {'value': {'id': p}}} for p in places]} if places else {}}
        real, claims = lookup.get, [claim('2027-03-05', 'Q30'), claim('2027-03-12', 'Q145'), claim('2027-02-20', 'Q183'), claim('2027-00-00', precision=9)]
        lookup.get = lambda *_: {'entities': {'Q1': {'claims': {'P577': claims}}}}
        try:
            self.assertEqual([releases.wikidata('Q1', c)[0]['date'] for c in ('GB', 'US')], ['2027-03-12', '2027-03-05']); claims.pop(); self.assertEqual(releases.wikidata('Q1', '')[0]['date'], '2027-02-20')
            claims[:] = [claim('2027-00-00', precision=9)]; self.assertEqual(releases.wikidata('Q1', 'GB')[0]['date'], '2027'); claims.clear(); self.assertEqual(releases.wikidata('Q1', 'GB'), [])
        finally: lookup.get = real
        self.assertTrue(releases.settled([{'date': '2020-01-01'}])); self.assertFalse(releases.settled([{'date': ahead(4)}])); self.assertFalse(releases.settled([{'date': '2020'}])); self.assertFalse(releases.settled([]))

    def test_a_ticked_guide_keeps_the_rest(self):
        data = {'maze': 7, 'episodes': [{'id': 'tvm-1', 's': 1, 'n': 1, 'title': 'x', 'date': '2020-01-01'}, {'id': 'tvm-2', 's': 1, 'n': 2, 'title': 'y', 'date': ahead(3)}], 'status': 'Ended', 'seasons': 'all'}; key = 'tv-7-tracker-v1'
        was = {key: json.dumps({'done': {'tvm-9': 'old'}, 'veil': True}), 'other': 'kept'}; now = episodes.tick(data, was, ['tvm-1']); kept = json.loads(now[key])
        self.assertEqual((now['other'], kept['veil'], kept['done']['tvm-9']), ('kept', True, 'old')); self.assertTrue(kept['done']['tvm-1']); self.assertNotIn('tvm-1', json.loads(episodes.tick(data, now, ['tvm-1'], False)[key])['done'])
        self.assertIsNone(episodes.upcoming(data, now)); self.assertEqual(episodes.upcoming(data, {})['next']['id'], 'tvm-1'); self.assertFalse(episodes.progress(data, now)['finished']); self.assertTrue(episodes.progress(data, episodes.tick(data, now, ['tvm-2']))['finished'])

    def test_nothing_strange_from_another_dashboard(self):
        good = {'id': 'a' * 16, 'you': 'b' * 12, 'name': 'Cup\x00', 'kind': 'score', 'pic': FACE, 'players': [{'pid': 'b' * 12, 'name': '<b>x</b>', 'state': 'in', 'face': 'javascript:alert(1)', 'data': {'events': [['2026-01-01', 5, 0], ['x', 1, 0], ['2026-01-01', -4, 99999]], 'games': [['G', 1, 2], 7], 'total': 'NaN', 'latest': [{'title': 'a', 'type': 'zip'}, 3]}}, {'pid': '../x'}, 9]}
        club = clubs.clean(good); p = club['players'][0]; self.assertEqual((club['name'], club['pic'], p['face'], p['data']['events'], p['data']['total'], p['data']['latest'][0]['type'], len(club['players'])), ('Cup', FACE, '', [['2026-01-01', 5, 0], ['2026-01-01', 0, -1]], 0, 'games', 1))
        for bad in (None, 5, {}, {**good, 'id': 'x'}, {**good, 'kind': 'x'}, {**good, 'you': None}): self.assertIsNone(clubs.clean(bad))
        for bad in ('data:image/svg+xml;base64,PHN2Zz4=', 'data:image/png;base64,PHN2Zz4=', 'https://x/y.png', 'x' * 99999, None): self.assertEqual(clubs.picture(bad), '')


class ShowsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stand_in(cls)
        try: cls.d = T.Dashboard('Jess')
        finally: pass
    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.tv.shutdown(); done()
    def show(self, status='In-Progress', **more):
        i = self.d.api('/items', {'type': 'shows', 'title': 'Harbour Lights', 'attrs': {'status': status}})['item']['id']; self.d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': i, **more}); return i
    def item(self, i): return next(x for x in self.d.api('/items')['items'] if x['id'] == i)
    def sql(self, *q):
        c = sqlite3.connect(self.d.data / 'media.sqlite3')
        try: r = c.execute(*q).fetchall(); c.commit(); return r
        finally: c.close()

    def test_1_tick_from_the_home_page(self):
        d, i = self.d, self.show(); r = d.api('/episodes/tick', {'item': i}); self.assertEqual((r['episode']['id'], r['item']['guide_progress']['episodes']['done'], r['item']['guide_progress']['next'][0]['id']), ('tvm-101', 1, 'tvm-102'))
        rev = d.api(f'/episodes/rev/{i}')['rev']
        # A guide that was already open saves without knowing about the next tick; the tick stays.
        d.api('/episodes/tick', {'item': i, 'id': 'tvm-102'}); old = {'tv-7-tracker-v1': json.dumps({'done': {'tvm-101': '', 'tvm-201': ''}, 'veil': True})}
        d.api(f'/items/{i}/guide-progress', {'storage': old, 'progress': None, 'rev': rev}); self.assertEqual(self.item(i)['guide_progress']['episodes']['done'], 3)
        saved = json.loads(json.loads(self.sql('SELECT guide_state FROM items WHERE id=?', (i,))[0][0])['tv-7-tracker-v1']); self.assertEqual((set(saved['done']), saved['veil']), ({'tvm-101', 'tvm-102', 'tvm-201'}, True))
        now = d.api(f'/episodes/rev/{i}')['rev']; d.api(f'/items/{i}/guide-progress', {'storage': old, 'progress': None, 'rev': now}); self.assertEqual(self.item(i)['guide_progress']['episodes']['done'], 2)   # reloaded: it knows best
        self.assertEqual(d.api('/episodes/tick', {'item': i, 'id': 'tvm-101', 'on': False})['item']['guide_progress']['episodes']['done'], 1)
        self.assertIn('any more', d.fails('/episodes/tick', {'item': i, 'id': 'tvm-1'})[1]); self.assertEqual(d.fails('/episodes/tick', {'item': 'x'})[0], 400)
        self.assertEqual(d.api('/episodes/tick', {'item': i, 'all': True})['item']['guide_progress']['episodes']['done'], 4)
        page = d.raw(f'/walkthrough/{i}')[0].decode(); self.assertIn(f'/api/episodes/rev/{i}', page); self.assertIn(',rev})', page.replace('progress:event.data.progress', ''))

    def test_2_unwatched_is_one_per_show(self):
        d = self.d; self.sql('DELETE FROM items'); a, b, c = self.show(), self.show('Backlog'), self.show('Abandoned'); d.api('/episodes/tick', {'item': a}); rows = d.api('/episodes/unwatched', {})['shows']
        self.assertEqual([(r['item'], r['next']['id'], r['left'], r['done'], r['total'], r['status']) for r in rows], [(a, 'tvm-102', 3, 1, 6, 'In-Progress'), (b, 'tvm-101', 4, 0, 6, 'Backlog')])

    def test_3_finishing_marks_it(self):
        d = self.d; i = d.api('/items', {'type': 'shows', 'title': 'Old Quay', 'attrs': {'status': 'In-Progress'}})['item']['id']; d.api('/episodes/save', {'id': '8', 'seasons': 'all', 'item': i}); r = d.api('/episodes/tick', {'item': i, 'all': True})
        self.assertTrue(r['item']['guide_progress']['finished']); state = json.loads(self.sql('SELECT guide_state FROM items WHERE id=?', (i,))[0][0])
        self.assertEqual(d.api(f'/items/{i}/guide-progress', {'storage': state, 'progress': None})['finished'], 4); r = d.api('/episodes/complete', {'item': i})['item']['attrs']; self.assertEqual((r['status'], len(r['completed_date'])), ('Completed', 10)); self.assertNotIn('finished', d.api(f'/items/{i}/guide-progress', {'storage': state, 'progress': None}))

    def test_4_calendar(self):
        d = self.d; self.sql('DELETE FROM items'); a = self.show(); wait = lambda t, **x: d.api('/items', {'type': 'shows', 'title': t, 'attrs': {'status': 'Wishlist', **x}})['item']
        w = wait('Harbour Lights'); self.assertEqual(w['attrs']['status'], 'Watchlist'); m = d.api('/items', {'type': 'movies', 'title': 'Salt Road', 'attrs': {'status': 'Backlog', 'release_date': ahead(40)}})['item']['id']; d.api('/calendar', {})
        for _ in range(100):
            found = d.api('/calendar'); mine = [e for e in found['events'] if e['item'] == w['id']]
            if mine and not found['left']: break
            time.sleep(.05)
        self.assertIn((ahead(6), 'S2 E3'), [(e['date'], e['what']) for e in mine]); eps = [e for e in found['events'] if e['item'] == a]; self.assertIn((ahead(6), 2, 3, False), [(e['date'], e['s'], e['n'], e['out']) for e in eps]); self.assertFalse([e for e in eps if e['date'] < '2024'])
        self.assertEqual([(e['date'], e['own']) for e in found['events'] if e['item'] == m], [(ahead(40), True)]); self.assertTrue(found['checked'])
        d.api('/profile', {'calendar': {'every': 'off', 'country': 'GB'}}); self.assertEqual((d.api('/calendar')['every'], d.api('/calendar')['country'], d.api('/episodes/fresh', {})['items']), ('off', 'GB', []))
        d.api('/profile', {'calendar': {'every': 'day', 'country': ''}})

    def test_5_from_before(self):
        d = self.d; self.sql('DELETE FROM items'); ids = [d.api('/items', {'type': k, 'title': k, 'attrs': {}})['item']['id'] for k in ('games', 'books', 'movies', 'shows')]
        for i in ids: self.sql('UPDATE items SET attrs=? WHERE id=?', (json.dumps({'status': 'Wishlist', 'notes': 'é'}, ensure_ascii=False), i))
        self.sql("DELETE FROM settings WHERE key IN ('waiting_30','seen_version')"); d.stop(); d.start(); d.csrf = d.api('/login', {'password': T.PASSWORD}).get('csrf') or d.api('/status')['csrf']
        self.assertEqual([self.item(i)['attrs'] for i in ids], [{'status': s, 'notes': 'é'} for s in ('Wishlist', 'Reading List', 'Watchlist', 'Watchlist')])
        n = d.api('/changes'); self.assertEqual((n['version'], n['since'], n['changes'][0]['version']), (n['version'], '2.1.0', n['version'])); self.assertRegex(n['version'], r'^\d+\.\d+\.\d+$'); d.api('/changes', {}); self.assertEqual(d.api('/changes')['since'], n['version'])
        d.api('/items/bulk', {'ids': ids, 'status': 'Wishlist'}); self.assertEqual([self.item(i)['attrs']['status'] for i in ids], ['Wishlist', 'Reading List', 'Watchlist', 'Watchlist'])

    def test_6_rotation_follows_a_renamed_category(self):
        d = self.d; p = d.api('/profile', {'rotation': [{'key': 'cat:Cosy'}, {'key': 'books', 'hidden': [4]}]}); self.assertEqual([r['key'] for r in p['rotation']], ['cat:Cosy', 'books'])
        self.assertEqual([r['key'] for r in d.api('/statuses', {'action': 'category', 'name': 'Snug', 'old': 'Cosy'})['profile']['rotation']], ['cat:Snug', 'books']); self.assertEqual([r['key'] for r in d.api('/statuses', {'action': 'category', 'old': 'Snug'})['profile']['rotation']], ['books'])


class ChampionshipTest(unittest.TestCase):
    """Ada hosts. Bo and Cy are linked with her, but not with each other."""
    @classmethod
    def setUpClass(cls):
        cls.ada, cls.bo, cls.cy = T.Dashboard('Ada'), T.Dashboard('Bo'), T.Dashboard('Cy'); a = cls.ada; a.api('/friends/address', {'url': f'http://127.0.0.1:{a.peer}', 'open_port': False}); cls.ids = {}
        for name, d in (('bo', cls.bo), ('cy', cls.cy)): r = a.api('/friends/invite', {'name': name}); d.api('/friends/accept', {'code': r['code']}); cls.ids[name] = r['id']
        for n, d in enumerate((cls.ada, cls.bo, cls.cy), 1):
            g = d.add('Paper Comets'); d.guide(g, [(f'Step {k}', 10) for k in range(n)]); d.add('Secret Thing', private='yes', status='Completed', completed_date='2026-05-05'); d.add('A Book', type='books', status='Completed', completed_date='2026-04-0' + str(n), notes='between us')
    @classmethod
    def tearDownClass(cls):
        for d in (cls.ada, cls.bo, cls.cy): d.close()
    def sync(self, *who):
        for d in who or (self.bo, self.cy): d.api('/friends/%s/sync' % d.api('/friends/manage')['friends'][0]['id'], {})
    def club(self, d): return d.api('/championships')['clubs'][0]

    def test_1_ask_accept_and_compete(self):
        a, b, c = self.ada, self.bo, self.cy; self.sync(); self.assertEqual([f['clubs'] for f in a.api('/championships')['friends']], [True, True])
        for bad, why in (({'name': ''}, 'name'), ({'kind': 'x'}, 'counts'), ({'members': []}, 'friend'), ({'members': ['0' * 12]}, 'friend'), ({'start': '2026-02-02', 'end': '2026-01-01'}, 'end')):
            self.assertIn(why, a.fails('/championships', {'do': 'save', 'name': 'Cup', 'kind': 'score', 'members': list(self.ids.values()), **bad})[1])
        made = a.api('/championships', {'do': 'save', 'name': 'The Couch Cup', 'kind': 'score', 'members': list(self.ids.values()), 'titles': ['Lord of the Sofa', 'Silver Spoon', ''], 'last': 'Rotten Egg', 'pic': FACE, 'face': FACE}); cid = made['id']; self.sync()
        asked = self.club(b); self.assertEqual((asked['name'], asked['host'], asked['answer'], asked['titles'], [p['data'] for p in asked['players']], asked['pic']), ('The Couch Cup', 'Ada', '', ['Lord of the Sofa', 'Silver Spoon'], [None] * 3, FACE)); self.assertNotIn('Paper Comets', json.dumps(asked))
        b.api('/championships', {'do': 'answer', 'id': cid, 'yes': True, 'face': FACE}); self.sync(b); self.sync(b); got = self.club(b); self.assertEqual([(p['name'], p['state']) for p in got['players']], [('Ada', 'in'), ('Bo', 'in'), ('Cy', 'asked')]); self.assertIsNone(got['players'][2]['data'])   # Cy hasn't said yes, so nobody sees his scores
        c.api('/championships', {'do': 'answer', 'id': cid, 'yes': True}); self.sync(c); self.sync()
        for d in (a, b, c): self.assertEqual({p['name']: p['data']['total'] for p in self.club(d)['players']}, {'Ada': 10000, 'Bo': 20000, 'Cy': 30000}, d.port)
        seen = json.dumps(self.club(b)); self.assertNotIn('Secret Thing', seen); self.assertNotIn('A Book', seen); self.assertNotIn('between us', seen); self.assertEqual(self.club(b)['players'][2]['data']['games'], [['Paper Comets', 30000, 1000000]])

    def test_2_titles_for_each_other(self):
        a, b, c = self.ada, self.bo, self.cy; club = self.club(b); cy = next(p['pid'] for p in club['players'] if p['name'] == 'Cy'); me = club['you']
        self.assertIn('can’t', b.fails('/championships', {'do': 'title', 'id': club['id'], 'player': me, 'title': 'Best'})[1]); b.api('/championships', {'do': 'title', 'id': club['id'], 'player': cy, 'title': 'Night Owl'}); self.assertEqual(next(p for p in self.club(b)['players'] if p['pid'] == cy)['given'], {'title': 'Night Owl', 'by': 'Bo'}); self.sync()
        self.sync()
        for d in (a, c): self.assertEqual(next(p for p in self.club(d)['players'] if p['pid'] == cy)['given'], {'title': 'Night Owl', 'by': 'Bo'})

    def test_3_what_counts_can_change(self):
        a, b = self.ada, self.bo; cid = self.club(a)['id']; a.api('/championships', {'do': 'save', 'id': cid, 'name': 'Bookworms', 'kind': 'finished', 'start': '2026-04-01', 'end': '2026-04-30', 'members': list(self.ids.values())}); self.sync(); club = self.club(b)
        self.assertEqual((club['name'], club['answer'], {p['name']: p['data']['total'] for p in club['players']}, club['players'][0]['data']['latest'][0]['title']), ('Bookworms', 'yes', {'Ada': 1000, 'Bo': 1000, 'Cy': 1000}, 'A Book')); self.assertEqual(club['pic'], FACE); self.assertNotIn('Secret', json.dumps(club))

    def test_4_leave_and_delete(self):
        a, b, c = self.ada, self.bo, self.cy; cid = self.club(a)['id']; b.api('/championships', {'do': 'answer', 'id': cid, 'yes': False}); self.sync(b); self.sync(); self.assertEqual([(p['name'], p['state'], bool(p['data'])) for p in self.club(c)['players']], [('Ada', 'in', True), ('Bo', 'no', False), ('Cy', 'in', True)])
        self.assertIn('set it up', b.fails('/championships', {'do': 'delete', 'id': cid})[1]); a.api('/championships', {'do': 'delete', 'id': cid}); self.sync(); self.assertEqual([d.api('/championships')['clubs'] for d in (a, b, c)], [[], [], []])

    def test_5_feed_has_every_library(self):
        feed = self.bo.api('/friends')['feed']; self.assertEqual([(i['type'], i['title']) for i in feed['friend']['finished']], [('books', 'A Book')]); self.assertEqual({i['title'] for i in feed['self']['finished']}, {'A Book', 'Secret Thing'})
        self.ada.api('/friends/%s/shares' % self.ids['bo'], {'shares': ['games']}); self.sync(self.bo); self.assertEqual(self.bo.api('/friends')['feed']['friend']['finished'], [])

    def test_6_friends_from_an_older_version(self):
        import peers
        c = self.cy; f = c.api('/friends/manage')['friends'][0]['id']; snap = c.data / 'friends' / f / 'snapshot.json'; data = json.loads(snap.read_text(encoding='utf-8')); data.pop('championships'); snap.write_text(json.dumps(data), encoding='utf-8')
        now = c.api('/championships'); self.assertEqual((now['clubs'], now['friends'][0]['clubs']), ([], False)); self.assertIn('3.0', c.fails('/championships', {'do': 'save', 'name': 'x', 'kind': 'score', 'members': [f]})[1])


if __name__ == '__main__': unittest.main()
