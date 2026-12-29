#!/usr/bin/env python3
"""Statuses, categories, editing several at once, dates from Steam, and JSON and ZIP lists. Run: python tests/test_shelf.py"""
import io, json, sys, unittest, zipfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import test_dashboard as T, test_steam as S
import importer, shelf, steam

J = lambda value: json.dumps(value).encode()


def bring(name, raw, own=()):
    left = []; sheets = importer.read(name, raw, left)
    choices = {i: {'include': s['on'] and bool(s['type'] or 'type' in s['map'].values()), 'map': s['map'], 'type': s['type']} for i, s in enumerate(sheets)}
    result = importer.prepare(sheets, choices, {}, True, importer.TYPES, name, own)
    return {e['title']: {**e['attrs'], 'type': e['type']} for e in result['entries']}, left, result


def bundle(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, text in files.items(): z.writestr(name, text)
    return out.getvalue()


class Rules(unittest.TestCase):
    def test_colours_are_readable(self):
        def light(h): return sum(w * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for w, c in zip((.2126, .7152, .0722), (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))))
        def contrast(a, b): a, b = sorted((light(a), light(b))); return (b + .05) / (a + .05)
        for name, (back, text, strong) in shelf.TONES.items(): self.assertGreater(min(contrast(back, text), contrast(strong, '#ffffff')), 4.5, name)
        for one in shelf.SETS.values(): self.assertEqual(len(set(one['tones'].values())), 7); self.assertIn(one['tones']['Completed'], ('green', 'teal'))

    def test_statuses(self):
        own = shelf.clean([{'name': 'Replaying', 'like': 'In-Progress'}, {'name': ' completed ', 'like': 'Backlog'}, {'name': 'replaying', 'like': 'Backlog'}, {'name': 'x', 'like': 'nonsense'}, 'junk'])
        self.assertEqual(own, [{'name': 'Replaying', 'like': 'In-Progress'}])
        for word, base in (('Finished', 'Completed'), ('in progress', 'In-Progress'), ('REPLAYING', 'In-Progress'), ('Owned', 'Backlog'), ('DNF', 'Abandoned'), ('up-next', 'Up Next'), ('On Hold', 'On Hold'), ('Whatever', '')): self.assertEqual(shelf.base(word, own), base, word)

    def test_changing_one_of_many(self):
        attrs = {'status': 'Backlog', 'categories': 'Cosy, Old', 'start_date': '2024-01-01', 'notes': 'mine'}; known = {'here': '2025-05-05', 'got': '2020-02-02', 'played': '2023-03-03'}
        out = shelf.change(attrs, {'status': 'Completed', 'add': ['Co-op', 'cosy'], 'remove': ['old'], 'start_date': {'how': 'got'}, 'completed_date': {'how': 'played'}}, (), known)
        self.assertEqual(out, {'status': 'Completed', 'categories': 'Cosy, Co-op', 'start_date': '2024-01-01', 'completed_date': '2023-03-03', 'notes': 'mine'})
        self.assertEqual(shelf.change(attrs, {'keep': False, 'start_date': {'how': 'got'}}, (), known)['start_date'], '2020-02-02')
        self.assertNotIn('completed_date', shelf.change(attrs, {'completed_date': {'how': 'played'}}, (), known))  # not finished, so no finish date
        self.assertEqual(shelf.change(attrs, {'start_date': {'how': 'day', 'day': 'soon'}, 'status': 'Nope'}, (), known), attrs)

    def test_licences_page(self):
        games = [{'appid': i, 'name': n} for i, n in enumerate(('The Long Lamp™', 'Paper Comets', 'Iron Orchard: Definitive Edition', 'Never Started', 'Pack Only'), 1)]
        count, got = steam.licences('Ann\nWallet £4.20\nDate\tItem\tAcquisition Method\n20 Dec, 2024\tThe Long Lamp\tSteam Store\n3 Jan, 2020\t\nRemove\nPaper Comets\tComplimentary\nDec 20, 2019\tIron Orchard Deluxe Edition\tRetail\n'
                                    '1 Feb, 2018\tThe Long Lamp - Season Pass\tSteam Store\n5 Mar, 2017 Never Started Steam Store\n6 Mar, 2017\tThe Pack Only Bundle\tSteam Store\n', games)
        self.assertEqual((count, got), (6, {1: '2024-12-20', 2: '2020-01-03', 3: '2019-12-20', 4: '2017-03-05'}))  # neither the season pass nor the bundle is taken for the game
        self.assertEqual(steam.licences('nothing here', games)[0], 0); self.assertEqual(steam.local_day(86400), '')


class Lists(unittest.TestCase):
    def test_json_shapes(self):
        got, _, _ = bring('mine.json', J([{'title': 'Salt Road', 'type': 'game', 'status': 'Replaying', 'hours': 12.5, 'finished': '2024-03-02', 'categories': ['Cosy', 'Co-op']}, {'title': 'Fern', 'type': 'book', 'author': 'Ann Lee', 'pages': 210}]), [{'name': 'Replaying', 'like': 'In-Progress'}])
        self.assertEqual(got, {'Salt Road': {'type': 'games', 'status': 'Replaying', 'length': '12.5', 'completed_date': '2024-03-02', 'categories': 'Cosy, Co-op'}, 'Fern': {'type': 'books', 'creator': 'Ann Lee', 'length': '210', 'status': 'Backlog'}})
        got, _, _ = bring('steam.json', J({'response': {'games': [{'appid': 1, 'name': 'Salt Road', 'playtime_forever': 750}, {'appid': 2, 'name': 'Fern', 'playtime_forever': 0}]}}))
        self.assertEqual((got['Salt Road']['length'], got['Fern'].get('length'), got['Fern']['type']), ('12.5', None, 'games'))
        got, _, _ = bring('history.json', J([{'watched_at': '2024-05-01T20:11:00.000Z', 'type': 'movie', 'movie': {'title': 'Metropolis', 'year': 1927, 'ids': {'imdb': 'tt1'}}}, {'watched_at': '2024-05-02T20:11:00.000Z', 'type': 'episode', 'episode': {'title': 'Two'}, 'show': {'title': 'Lights', 'year': 2001}}]))
        self.assertEqual((got['Metropolis']['type'], got['Metropolis']['completed_date'], got['Lights']['type'], got['Lights']['status']), ('movies', '2024-05-01', 'shows', 'Completed'))
        got, _, _ = bring('playnite.json', J([{'Name': 'Salt Road', 'Playtime': 45000, 'CompletionStatus': {'Name': 'Beaten'}, 'Platforms': [{'Name': 'PC (Windows)'}], 'Genres': [{'Name': 'RPG'}]}]))
        self.assertEqual((got['Salt Road']['length'], got['Salt Road']['status']), ('12.5', 'Completed'))
        got, _, _ = bring('lists.json', J({'games': ['Salt Road'], 'books': [{'title': 'Tides', 'author': 'Bo'}]})); self.assertEqual({k: v['type'] for k, v in got.items()}, {'Salt Road': 'games', 'Tides': 'books'})
        got, _, _ = bring('ids.json', J({'a1': {'title': 'Salt Road', 'platform': 'PS5'}, 'b2': {'title': 'Fern', 'platform': 'Switch'}})); self.assertEqual(set(got), {'Salt Road', 'Fern'})

    def test_zip_lists_are_joined(self):
        film = 'Date,Name,Year,Letterboxd URI'
        got, left, result = bring('films.zip', bundle({'watched.csv': film + '\n2024-01-05,Metropolis,1927,https://x.y/a\n2024-01-06,Nosferatu,1922,https://x.y/b\n', 'ratings.csv': film + ',Rating\n2024-01-05,Metropolis,1927,https://x.y/a,4.5\n',
            'diary.csv': film + ',Watched Date\n2024-01-05,Metropolis,1927,https://x.y/c,2024-01-04\n', 'watchlist.csv': film + '\n2024-02-05,Faust,1926,https://x.y/d\n', 'likes/films.csv': film + '\n2024-01-05,Sunrise,1927,https://x.y/e\n', 'pic.png': 'x', '__MACOSX/._watched.csv': 'x'}))
        self.assertEqual({k: v['status'] for k, v in got.items()}, {'Metropolis': 'Completed', 'Nosferatu': 'Completed', 'Faust': 'Wishlist'})
        self.assertEqual((got['Metropolis']['rating'], got['Metropolis']['completed_date'], left, result['skipped']['joined']), ('4.5', '2024-01-04', ['pic.png'], 2))

    def test_what_cannot_be_read_says_so(self):
        for name, raw, words in (('a.json', b'{"a":1', 'damaged'), ('a.json', J({'a': 1}), 'No list'), ('a.zip', b'PK\x03\x04junk', 'damaged'), ('a.png', b'\x89PNG', 'Choose a'), ('a.zip', bundle({'data/media.sqlite3': 'x'}), 'full backup'),
                                 ('a.zip', bundle({'guide.html': '<html>'}), 'Add one I already have'), ('a.json', b'[' * 100000, 'damaged')):
            with self.assertRaisesRegex(ValueError, words): importer.read(name, raw)


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.server = S.fake(); cls.d = T.Dashboard('Ann')
    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.server.shutdown()
    def entry(self, title): return next((i for i in self.d.api('/items')['items'] if i['title'] == title), None)

    def test_a_own_status(self):
        d = self.d; d.add('Lark'); mine = lambda **k: d.api('/statuses', k)
        self.assertEqual(mine(action='add', name='All done!', like='Completed', tone='teal')['profile']['statuses'], [{'name': 'All done!', 'like': 'Completed'}])
        for bad in ({'action': 'add', 'name': 'all done!', 'like': 'Backlog'}, {'action': 'add', 'name': 'Finished', 'like': 'Completed'}, {'action': 'add', 'name': '', 'like': 'Completed'}, {'action': 'add', 'name': 'Odd', 'like': 'x'}, {'action': 'remove', 'old': 'Nope'}): self.assertEqual(d.fails('/statuses', bad)[0], 400)
        lark = self.entry('Lark')['id']; d.api('/items/bulk', {'ids': [lark], 'status': 'All done!', 'completed_date': {'how': 'day', 'day': '2025-01-02'}})
        self.assertEqual(self.entry('Lark')['attrs']['status'], 'All done!')
        r = mine(action='change', old='All done!', name='Every last thing', like='Completed'); self.assertEqual((r['moved'], r['profile']['status_look']['tones']['Every last thing']), (1, 'teal'))
        self.assertEqual(self.entry('Lark')['attrs']['status'], 'Every last thing')
        self.assertEqual(mine(action='remove', old='Every last thing')['moved'], 1); self.assertEqual(self.entry('Lark')['attrs']['status'], 'Completed')

    def test_ab_hidden_statuses(self):
        d = self.d; do = lambda **k: d.api('/statuses', k)['profile']['status_look']
        self.assertEqual(d.api('/profile')['status_look']['hidden'], []); self.assertEqual(do(action='hide', name='abandoned', on=True)['hidden'], ['Abandoned'])
        do(action='add', name='Shelved', like='On Hold'); self.assertEqual(do(action='hide', name='Shelved', on=True)['hidden'], ['Abandoned', 'Shelved'])
        # a new colour scheme leaves them hidden, a new name goes along, and a removed one is forgotten
        self.assertEqual(do(action='look', look={'style': 'bold', 'tones': {}})['hidden'], ['Abandoned', 'Shelved']); self.assertEqual(do(action='change', old='Shelved', name='Parked', like='On Hold')['hidden'], ['Abandoned', 'Parked'])
        self.assertEqual(do(action='remove', old='Parked')['hidden'], ['Abandoned']); self.assertEqual(do(action='hide', name='Abandoned', on=False)['hidden'], []); self.assertIn('gone', d.fails('/statuses', {'action': 'hide', 'name': 'Nope', 'on': True})[1])

    def test_ac_what_cards_show(self):
        self.assertEqual(self.d.api('/profile')['cards'], {'start': False, 'abandoned': False, 'on_hold': False, 'hours': False, 'steam_hours': True})
        self.assertEqual(self.d.api('/profile', {'cards': {'start': True, 'hours': 'yes', 'other': True}})['cards'], {'start': True, 'abandoned': False, 'on_hold': False, 'hours': False, 'steam_hours': True}); self.assertFalse(self.d.api('/profile', {'cards': {'steam_hours': False}})['cards']['steam_hours']); self.d.api('/profile', {'cards': {}})

    def test_aa_category_colours(self):
        d = self.d; tone = lambda **k: d.api('/statuses', {'action': 'category', **k})['profile']['category_tones']
        self.assertEqual(d.api('/profile')['category_tones'], {}); self.assertEqual(tone(name='Cosy', tone='pink'), {'cosy': 'pink'}); self.assertEqual(tone(name=' Lent  Out ', tone='blue'), {'cosy': 'pink', 'lent out': 'blue'})
        self.assertEqual(tone(name='Snug', old='Cosy'), {'lent out': 'blue', 'snug': 'pink'}); self.assertEqual(tone(name='Plain', old='Never coloured'), {'lent out': 'blue', 'snug': 'pink'})
        self.assertEqual(tone(name='snug', tone='grey'), {'lent out': 'blue'}); self.assertEqual(tone(old='Lent out'), {}); self.assertIn('colours', d.fails('/statuses', {'action': 'category', 'name': 'Cosy', 'tone': 'url(x)'})[1])

    def test_ab_category_emoji(self):
        d = self.d; icon = lambda **k: d.api('/statuses', {'action': 'category', **k})['profile']['category_icons']
        self.assertEqual(d.api('/profile')['category_icons'], {}); self.assertEqual(icon(name='Cosy', icon='🛋️'), {'cosy': '🛋️'})
        for typed, kept in (('👨‍👩‍👧', '👨‍👩‍👧'), ('🇬🇧🇫🇷', '🇬🇧'), (' 👍🏽 yes', '👍🏽'), ('1️⃣', '1️⃣'), ('❤️‍🔥', '❤️‍🔥')): self.assertEqual(icon(name='Test', icon=typed)['test'], kept)
        for wrong in ('Cosy', '<b>', '12', '#'): self.assertIn('emoji', d.fails('/statuses', {'action': 'category', 'name': 'Cosy', 'icon': wrong})[1])
        self.assertEqual(icon(name='Test', icon=''), {'cosy': '🛋️'}); self.assertEqual(icon(name='Cosy', tone='pink'), {'cosy': '🛋️'}); self.assertEqual(icon(name='Snug', old='Cosy'), {'snug': '🛋️'})
        self.assertEqual(d.api('/statuses', {'action': 'category', 'name': 'snug', 'icon': '🔥'})['profile']['category_tones'], {'snug': 'pink'}); self.assertEqual(icon(old='Snug'), {})

    def test_b_many_at_once(self):
        d = self.d
        for n in ('One', 'Two', 'Three'): d.add(n, status='Backlog', notes='mine')
        ids = [self.entry(n)['id'] for n in ('One', 'Two')]
        r = d.api('/items/bulk', {'ids': ids + [999999], 'status': 'Completed', 'add': ['Cosy'], 'start_date': {'how': 'here'}}); self.assertEqual(r['changed'], 2)
        one = self.entry('One')['attrs']; self.assertEqual((one['status'], one['categories'], one['notes'], len(one['start_date'])), ('Completed', 'Cosy', 'mine', 10)); self.assertEqual(self.entry('Three')['attrs']['status'], 'Backlog')
        self.assertEqual(d.api('/items/bulk', {'undo': r['undo']})['changed'], 2); one = self.entry('One')['attrs']; self.assertEqual((one['status'], one.get('categories'), one.get('start_date'), one['notes']), ('Backlog', None, None, 'mine'))
        # Films and shows: when they aired, looked up by the page first. "I don't know" is remembered, so nobody asks again (#68).
        have = {str(ids[0]): {'first': '2020-01-05', 'last': '2020-03-08', 'here': '1999-01-01'}, str(ids[1]): {'first': 'soon'}, 'x': {}}
        r = d.api('/items/bulk', {'ids': ids, 'status': 'Completed', 'start_date': {'how': 'first'}, 'completed_date': {'how': 'last'}, 'aired': have, 'keep': False}); one, two = self.entry('One')['attrs'], self.entry('Two')['attrs']; self.assertEqual((one['start_date'], one['completed_date'], two.get('completed_date') or ''), ('2020-01-05', '2020-03-08', ''))
        d.api('/items/bulk', {'ids': ids, 'completed_date': {'how': 'clear'}, 'start_date': {'how': 'clear'}}); one = self.entry('One')['attrs']; self.assertEqual((one['start_date'], one['completed_date'], one['date_unknown']), ('', '', 'yes'))
        d.api('/items/bulk', {'ids': ids[:1], 'completed_date': {'how': 'day', 'day': '2021-02'}, 'start_date': {'how': 'same'}}); one = self.entry('One')['attrs']; self.assertEqual((one['start_date'], one['completed_date'], one.get('date_unknown')), ('2021-02', '2021-02', None)); d.api('/items/bulk', {'ids': ids, 'aired': 'x', 'completed_date': {'how': 'last'}}); d.api('/items/bulk', {'undo': r['undo']})
        for wrong in ('', 'delete', None): self.assertEqual(d.fails('/items/bulk', {'ids': ids, 'action': 'delete', 'confirm': wrong})[0], 400)
        self.assertIsNotNone(self.entry('One')); self.assertEqual(d.fails('/items/bulk', {'ids': []})[0], 400); self.assertEqual(d.fails('/items/bulk', {'ids': ['1']})[0], 400)
        d.api(f'/items/{ids[0]}/walkthrough', {'filename': 'g.html', 'data': __import__('base64').b64encode(T.GUIDE.encode()).decode()})
        art, walks = [lambda: list((d.data / 'assets').iterdir()), lambda: [w for w in (d.data / 'walkthroughs').iterdir()]]
        had = len(art()); self.assertEqual(len(walks()), 1); self.assertEqual(sorted(d.api('/items/bulk', {'ids': ids, 'action': 'delete', 'confirm': 'DELETE'})['deleted']), sorted(ids))
        self.assertIsNone(self.entry('One')); self.assertIsNotNone(self.entry('Three')); self.assertEqual((len(art()), walks()), (had - 2, []))

    def test_c_steam_days_and_progress(self):
        d = self.d; connect(d)
        d.api('/steam/import', {'games': [{'appid': 620, 'do': 'add'}, {'appid': 621, 'do': 'add'}, {'appid': 623, 'do': 'add'}], 'status': 'Completed', 'played': True})
        lamp = self.entry('The Long Lamp'); self.assertEqual(lamp['attrs']['completed_date'], '2023-11-14'); self.assertNotIn('completed_date', self.entry('Never Started')['attrs'])
        self.assertEqual(d.api('/steam/filling')['total'], 3); self.assertLessEqual(d.api('/steam/filling')['left'], 3)
        days = d.api(f"/items/{lamp['id']}/dates"); self.assertEqual((days['steam'], days['played'], days['got'], bool(days['here']), len(days['first'])), (True, '2023-11-14', '', True, 10))
        self.assertEqual(d.fails('/steam/licences', {'text': 'hello'})[0], 400); self.assertEqual(d.api('/steam/licences', {'text': '20 Dec, 2020\tThe Long Lamp\tSteam Store'})['found'], 1)
        self.assertEqual(d.api(f"/items/{lamp['id']}/dates")['got'], '2020-12-20'); self.assertEqual(d.api('/items')['known'][str(lamp['id'])], {'got': '2020-12-20', 'played': '2023-11-14'})
        d.api('/items/bulk', {'ids': [lamp['id']], 'start_date': {'how': 'got'}}); self.assertEqual(self.entry('The Long Lamp')['attrs']['start_date'], '2020-12-20')
        d.add('By Hand'); self.assertEqual(set(d.api(f"/items/{self.entry('By Hand')['id']}/dates")), {'here', 'steam'})
        d.api('/steam', {}, 'DELETE'); self.assertEqual(d.api('/items')['known'], {})


def connect(d):
    """The same steps as in test_steam: sign in at the stand-in, then save the key."""
    url = d.api('/steam/login', {})['url']
    with d.open_.open(url, timeout=20) as r: r.read()
    d.api('/steam/key', {'key': S.KEY})


if __name__ == '__main__': unittest.main(verbosity=1)
