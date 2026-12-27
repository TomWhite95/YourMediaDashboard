"""Who sees what: libraries chosen per friend, and entries kept private. The friends try to get at the rest anyway."""
import json, sys, time, unittest, urllib.error
from pathlib import Path
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / 'dashboard')]; sys.dont_write_bytecode = True
import test_dashboard as T
from peers import PeerError, Peers


class SharingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.me, cls.ada, cls.bo = T.Dashboard('Jess', gamertag='Moss Fox', share_notes=True), T.Dashboard('Ada'), T.Dashboard('Bo')
        me = cls.me; me.api('/friends/address', {'url': f'http://127.0.0.1:{me.peer}/', 'open_port': False})
        cls.game = me.add('Lanterns of Vell', status='Completed', completed_date='2026-05-02'); me.guide(cls.game, [('First light', 20)])
        cls.secret = me.add('Night Ferry', status='Completed', completed_date='2026-06-01', notes='surprise'); me.guide(cls.secret, [('Hidden - Quietly', 30)])
        cls.book = me.add('Salt Road', type='books', status='Completed'); cls.film = me.add('Low Tide', type='movies', status='Backlog')
    @classmethod
    def tearDownClass(cls):
        for d in (cls.me, cls.ada, cls.bo): d.close()

    def link(self, friend, shares=None): friend.api('/friends/accept', {'code': self.me.api('/friends/invite', {'name': 'x', **({'shares': shares} if shares is not None else {})})['code']})
    def fid(self, friend): return friend.api('/friends')['friends'][0]['id']
    def sees(self, friend):
        fid = self.fid(friend); friend.api(f'/friends/{fid}/sync', {}); theirs = friend.api('/friends')['friend']
        return {i['title'] for i in friend.api('/friends/library')['items']}, theirs['earned'], {a['title'] for a in theirs['achievements']}, {g['title'] for g in theirs['games']} | {c['title'] for c in theirs['completions']}
    def refused(self, friend, item, what):
        """Straight to the friend link, signed the way a changed dashboard could."""
        saved = json.loads((friend.data / 'friends/friends.json').read_text(encoding='utf-8'))['friends'][0]
        caller = Peers.__new__(Peers)
        try: Peers.call(caller, saved, 'GET', f'/peer/v1/{what}/{item}' + ('/index.html' if what == 'guide' else ''))
        except PeerError: return True
        return False

    def test_1_everything_until_you_choose(self):
        self.link(self.ada); titles, earned, _, games = self.sees(self.ada)
        self.assertEqual(titles, {'Lanterns of Vell', 'Night Ferry', 'Salt Road', 'Low Tide'}); self.assertEqual((earned, games), (50, {'Lanterns of Vell', 'Night Ferry'}))
        self.assertIsNone(self.me.api('/friends/manage')['friends'][0]['shares']); self.assertFalse(self.refused(self.ada, self.game, 'art'))

    def test_2_chosen_before_the_first_visit(self):
        self.link(self.bo, ['books']); first = json.loads(next((self.bo.data / 'friends').glob('*/snapshot.json')).read_text(encoding='utf-8'))
        self.assertEqual([i['title'] for i in first['library']], ['Salt Road']); self.assertNotIn('Lanterns', json.dumps(first)); self.assertNotIn('Low Tide', json.dumps(first)); self.assertEqual(first['gaming']['earned'], 0)
        for what, item in (('art', self.game), ('guide', self.game), ('copy', self.game), ('art', self.film)): self.assertTrue(self.refused(self.bo, item, what), what)
        self.assertFalse(self.refused(self.bo, self.book, 'art')); self.assertEqual(self.sees(self.ada)[1], 50)   # nobody else notices

    def test_3_changing_it(self):
        bo = next(f['id'] for f in self.me.api('/friends/manage')['friends'] if f['shares'] == ['books'])
        self.me.api(f'/friends/{bo}/shares', {'shares': ['movies', 'games']}); self.assertEqual(self.sees(self.bo)[0], {'Lanterns of Vell', 'Night Ferry', 'Low Tide'})
        self.me.api(f'/friends/{bo}/shares', {'shares': []}); self.assertEqual(self.sees(self.bo), (set(), 0, set(), set()))
        self.me.api(f'/friends/{bo}/shares', {'shares': None}); self.assertEqual(len(self.sees(self.bo)[0]), 4)
        self.assertEqual(self.me.fails(f'/friends/{bo}/shares', {'shares': ['passwords']})[0], 400); self.assertEqual(self.me.fails(f'/friends/{bo}/shares', {'shares': 'games'})[0], 400)
        # a library that is switched off stays off, whatever a friend was promised
        self.me.api('/profile', {'libraries': ['games', 'books']}); self.assertNotIn('Low Tide', self.sees(self.bo)[0]); self.me.api('/profile', {'libraries': ['games', 'books', 'movies', 'shows']})

    def test_4_private_entries(self):
        me = self.me; item = me.api(f'/items/{self.secret}', {'attrs': {'private': 'yes'}}, method='PATCH')['item']; self.assertEqual((item['attrs']['private'], item['attrs']['notes']), ('yes', 'surprise'))
        for friend in (self.ada, self.bo):
            titles, earned, unlocked, games = self.sees(friend); self.assertNotIn('Night Ferry', titles | unlocked | games); self.assertEqual((earned, unlocked), (20, {'Lanterns of Vell'}))
            for what in ('art', 'guide', 'copy'): self.assertTrue(self.refused(friend, self.secret, what), what)
            raw = next((friend.data / 'friends').glob('*/snapshot.json')).read_text(encoding='utf-8'); self.assertNotIn('Night Ferry', raw); self.assertNotIn('Quietly', raw); self.assertNotIn('private', raw)
        self.assertEqual(me.api('/achievements')['earned'], 50)   # still mine
        me.api(f'/items/{self.secret}', {'type': 'games', 'title': 'Night Ferry', 'attrs': {'status': 'Backlog'}}, method='PATCH'); self.assertNotIn('Night Ferry', self.sees(self.ada)[0])   # another edit doesn't undo it
        me.api(f'/items/{self.secret}', {'attrs': {'private': ''}}, method='PATCH'); self.assertIn('Night Ferry', self.sees(self.ada)[0])

    def test_5_several_at_once(self):
        me = self.me; r = me.api('/items/bulk', {'ids': [self.book, self.film], 'private': 'yes'}); self.assertEqual(r['changed'], 2); self.assertEqual(self.sees(self.ada)[0], {'Lanterns of Vell', 'Night Ferry'})
        me.api('/items/bulk', {'ids': [self.book, self.film], 'undo': r['undo']}); self.assertEqual(len(self.sees(self.ada)[0]), 4)

    def test_6_an_import_keeps_them_private(self):
        """The dashboard's own export, read back in, must not show a friend what was hidden."""
        import urllib.request
        me = self.me; me.api(f'/items/{self.book}', {'attrs': {'private': 'yes'}}, method='PATCH'); raw = me.raw('/api/export')[0]; new = T.Dashboard('Again')
        try:
            request = urllib.request.Request(f'http://127.0.0.1:{new.port}/api/import/open', data=raw, method='POST', headers={'X-CSRF-Token': new.csrf, 'X-File-Name': 'media-dashboard-export.json'})
            with new.open_.open(request, timeout=30) as reply: found = json.loads(reply.read())
            new.api('/import/save', {'token': found['token'], 'sheets': [{'type': x['type'], 'columns': [c['field'] for c in x['columns']]} for x in found['sheets']]})
            self.assertEqual({i['title']: i['attrs'].get('private', '') for i in new.api('/items')['items']}, {'Lanterns of Vell': '', 'Night Ferry': '', 'Salt Road': 'yes', 'Low Tide': ''})
        finally: new.close(); me.api(f'/items/{self.book}', {'attrs': {'private': ''}}, method='PATCH')


    def test_7_export_one_library(self):
        titles = lambda q: sorted(i['title'] for i in json.loads(self.me.raw('/api/export' + q)[0])['items']); all_ = self.me.api('/items')['items']
        for kind in ('games', 'books', 'movies', 'shows'):
            self.assertEqual(titles('?type=' + kind), sorted(i['title'] for i in all_ if i['type'] == kind)); self.assertIn(f'media-dashboard-{kind}.json', self.me.raw('/api/export?type=' + kind)[1]['Content-Disposition'])
        self.assertEqual(titles(''), sorted(i['title'] for i in all_)); self.assertEqual(titles('?type=all'), titles(''))
        self.assertIn('one of your libraries', self.me.fails('/export?type=secrets')[1])


if __name__ == '__main__': unittest.main()
