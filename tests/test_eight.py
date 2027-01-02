#!/usr/bin/env python3
"""What came with version 8: hidden categories, fields that fill themselves in, finding games on this PC, new Steam games. Run: python tests/test_eight.py"""
import json, os, sys, tempfile, time, unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import artwork, gamescan, gametime, guidecovers, ownlibs, several, sharing, shelf, sources, steam
import test_steam as S
from test_dashboard import Dashboard


def files(root, *names):
    for n in names: (root / n).parent.mkdir(parents=True, exist_ok=True); (root / n).write_bytes(b'x')
    return root


class Small(unittest.TestCase):
    def test_categories_out_of_sight(self):
        look = shelf.category_look({'games': {'hide': ['Co-op', 'co-op', 'Lent'], 'show': ['—']}, 'books': {'hide': 'x'}, '../x': {'hide': ['a']}, 'own-ab12': {'show': ['A'], 'hide': ['a', 'B']}})
        self.assertEqual(look, {'games': {'show': ['—'], 'hide': ['Co-op', 'Lent']}, 'own-ab12': {'show': ['A'], 'hide': ['B']}})
        self.assertEqual(shelf.category_renamed(look, 'CO-OP', 'Together')['games']['hide'], ['Together', 'Lent']); self.assertEqual(shelf.category_renamed(look, 'lent', '')['games']['hide'], ['Co-op'])

    def test_fields_by_what_they_are_called(self):
        lib = ownlibs.clean_one({'name': 'Bricks', 'source': 'rebrickable', 'fields': {}, 'extra': [{'label': 'Number of pieces', 'kind': 'number'}, {'label': 'Theme'}, {'label': 'Year released', 'kind': 'number'}, {'label': 'Set number'}, {'label': 'Shelf'}]})
        found = {'length': '7541', 'genre': 'Star Wars', 'year': '2017', 'set_number': '75192-1'}; name = {e['key']: e['label'] for e in lib['extra']}
        self.assertEqual({name[k]: v for k, v in ownlibs.fitted(lib, found).items()}, {'Number of pieces': '7541', 'Theme': 'Star Wars', 'Year released': '2017', 'Set number': '75192-1'})
        self.assertEqual(lib['preset'], 'lego')
        # what was chosen goes first, nothing goes in twice, and words don't go in a box for numbers
        lib = ownlibs.clean_one({'name': 'Games', 'source': 'bgg', 'fields': {'year': 'Year'}, 'extra': [{'label': 'Players'}, {'label': 'Who can join', 'from': 'players'}, {'label': 'Designer', 'kind': 'number'}, {'label': 'Came out'}, {'label': 'Genre', 'from': 'none'}]})
        self.assertEqual(ownlibs.fitted(lib, {'players': '2-4', 'creator': 'Ada Finch', 'year': '1999', 'genre': 'Cards'}), {'year': '1999', 'extra_2': '2-4'})

    def test_rom_names(self):
        for raw, want in {'Rush 2 - Extreme Racing USA (Europe) (En,Fr,De)': 'Rush 2: Extreme Racing USA', 'Legend of Zelda, The - A Link to the Past (USA) (Rev 1)': 'The Legend of Zelda: A Link to the Past', '0123 - Tetris DS (E)': 'Tetris DS', 'Metroid.Fusion.v1.1': 'Metroid Fusion', 'Half-Life 2': 'Half-Life 2', '1942 (Japan, USA)': '1942'}.items(): self.assertEqual(gamescan.rom_title(raw), want)


class Scanning(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.at = Path(self.t.name)
    def tearDown(self): self.t.cleanup()

    def test_roms(self):
        root = files(self.at / 'ROMs', 'PSX/Seven (Disc 1).cue', 'PSX/Seven (Disc 1).bin', 'PSX/Seven (Disc 2).cue', 'PSX/Seven (Disc 2).bin', 'PSX/scph1001.bin', 'N64/Rush (USA).z64', 'N64/Rush (Europe).z64', 'odd/Thing.zip', 'GBA/a/b/Fusion.gba', 'GBA/Fusion.sav', 'README.md', 'n64/[BIOS] Boot.z64')
        self.assertEqual({(r['title'], r['platform'], r['sure']) for r in gamescan.roms(root)}, {('Seven', 'PlayStation', True), ('Rush', 'Nintendo 64', True), ('Thing', '', False), ('Fusion', 'Game Boy Advance', True)})
        for bad in ('', 'nowhere', '/', '/etc'):
            with self.assertRaises(ValueError): gamescan.roms(bad)

    def test_shops(self):
        game = self.at / 'Kite'; game.mkdir(); (game / 'goggame-1.info').write_text(json.dumps({'gameId': '1', 'rootGameId': '1', 'name': 'Kite Race'})); (game / 'goggame-2.info').write_text(json.dumps({'gameId': '2', 'rootGameId': '1', 'name': 'Kite Race: More Kites'}))
        listed = {'1': {'path': str(game), 'gamename': 'KITE'}, '2': {'path': str(game), 'gamename': 'More Kites', 'dependson': '1'}, '3': {'path': str(self.at / 'gone'), 'gamename': 'Gone'}}
        self.assertEqual([r['title'] for r in gamescan.gog(listed)], ['Kite Race'])
        for n, d in enumerate(({'DisplayName': 'Lamp', 'AppName': 'a', 'MainGameAppName': 'a'}, {'DisplayName': 'Lamp: Extra', 'AppName': 'b', 'MainGameAppName': 'a'}, {'DisplayName': 'Half', 'AppName': 'c', 'bIsIncompleteInstall': True}, ['x'])): (self.at / f'{n}.item').write_text(json.dumps(d))
        (self.at / '9.item').write_text('{broken'); self.assertEqual([r['title'] for r in gamescan.epic(self.at)], ['Lamp'])

    def test_all_of_galaxy(self):
        import sqlite3
        c = sqlite3.connect(self.at / 'g.db'); c.executescript('CREATE TABLE LibraryReleases(releaseKey TEXT);CREATE TABLE GamePieceTypes(id INTEGER,type TEXT);CREATE TABLE GamePieces(releaseKey TEXT,gamePieceTypeId INTEGER,value TEXT)'); c.execute("INSERT INTO GamePieceTypes VALUES(1,'title')")
        for k, n in (('gog_1', 'Kite Race'), ('epic_2', 'Lamp'), ('steam_3', 'Not me')): c.execute('INSERT INTO LibraryReleases VALUES(?)', (k,)); c.execute('INSERT INTO GamePieces VALUES(?,1,?)', (k, json.dumps({'title': n})))
        c.commit(); c.close(); self.assertEqual({(r['title'], r['platform']) for r in gamescan.galaxy(self.at / 'g.db')}, {('Kite Race', 'PC (GOG)'), ('Lamp', 'PC (Epic)')})
        (self.at / 'odd.db').write_bytes(b'not a database'); self.assertEqual(gamescan.galaxy(self.at / 'odd.db'), [])

    def test_adding_and_undo(self):
        root = files(self.at / 'ROMs', 'N64/Rush.z64', 'N64/Kite.z64', 'N64/No Thanks.z64'); d = Dashboard('Ann')
        try:
            d.add('Kite', status='Completed'); rows = d.api('/more/scan/look', {'what': 'roms', 'folder': str(root)})['rows']; self.assertEqual({r['title']: bool(r['have']) for r in rows}, {'Rush': False, 'Kite': True, 'No Thanks': False})
            r = d.api('/more/scan/add', {'status': 'Backlog', 'rows': [{'title': 'Rush', 'platform': 'Nintendo 64'}, {'title': 'Kite', 'platform': 'Nintendo 64'}], 'no': ['nothanks|Nintendo 64']}); self.assertEqual(r['added'], 1)
            self.assertTrue(next(r for r in d.api('/more/scan/look', {'what': 'roms', 'folder': str(root)})['rows'] if r['title'] == 'No Thanks')['no'])
            d.api('/more/scan/undo', {}); self.assertEqual([i['title'] for i in d.api('/items')['items']], ['Kite'])
            self.assertEqual(d.fails('/more/scan/look', {'what': 'roms', 'folder': str(root)}, headers={'X-Forwarded-For': '1.2.3.4'})[0], 400)
        finally: d.close()


class Covers(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.kept = (steam.read, artwork.download); self.asked = []
    def tearDown(self): steam.read, artwork.download = self.kept; self.t.cleanup()

    def test_where_a_page_says_its_cover_is(self):
        issue = lambda text: sharing.understand({'number': 9, 'title': "Kite Race - Completionist", 'labels': [{'name': 'guide'}], 'body': f'A guide.\n\n- **Platform:** PC\n- **Cover:** {text}\n- **Voice:** Epic\n'})['cover']
        for said, want in (('Steam 620', ('steam', 620)), ('https://store.steampowered.com/app/620/Kite/', ('steam', 620)), ('https://upload.wikimedia.org/a/b.jpg', ('at', 'https://upload.wikimedia.org/a/b.jpg')), ('https://evil.example/a.jpg', None), ('http://upload.wikimedia.org/a.jpg', None), ('none', None)): self.assertEqual(guidecovers.place(issue(said)), want, said)

    def test_asked_once_and_only_for_the_right_game(self):
        names = {620: 'Kite Race™', 621: 'Something Else'}; png = b'\x89PNG\r\n\x1a\n' + b'0' * 40
        def read(what, **q): a = json.loads(q['input_json'])['ids'][0]['appid']; self.asked.append(a); return {'response': {'store_items': [{'appid': a, 'name': names[a], 'assets': {}}]}}
        steam.read = read; artwork.download = lambda url, *_: self.asked.append(url) or png
        for _ in range(3): self.assertEqual(guidecovers.get(self.t.name, {'n': 1, 'game': 'Kite Race', 'cover': 'Steam 620'}, steam), (png, 'image/png'))
        self.assertEqual(len(self.asked), 2); self.asked.clear()
        for _ in range(3): self.assertIsNone(guidecovers.get(self.t.name, {'n': 2, 'game': 'Kite Race', 'cover': 'Steam 621'}, steam))
        self.assertEqual(self.asked, [621])


class SteamNew(unittest.TestCase):
    def test_told_once_and_added(self):
        server = S.fake(); d = Dashboard('Ann'); F = S.FakeSteam; before = list(F.owned)
        fresh = lambda: d.api('/steam/library?fresh=1') and d.api('/more/steam')
        try:
            d.open_.open(d.api('/steam/login', {})['url'], timeout=20).read(); d.api('/steam/key', {'key': S.KEY}); wish = d.add('Paper Lanterns', status='Wishlist')
            self.assertEqual(fresh()['games'], [])  # everything that's there the first time is known
            F.owned = [*before, (700, 'Paper Lanterns', 0), (701, 'Brand New', 5)]; self.assertEqual({g['name'] for g in fresh()['games']}, {'Paper Lanterns', 'Brand New'})
            r = d.api('/more/steam/add', {'games': [700, 701], 'status': 'Backlog'}); self.assertEqual((r['added'], r['linked']), (1, 1)); items = {i['title']: i for i in d.api('/items')['items']}
            self.assertEqual((items['Paper Lanterns']['id'], items['Paper Lanterns']['attrs']['status']), (wish, 'Backlog')); self.assertEqual(fresh()['games'], [])
            F.owned = [*F.owned, (702, 'Not For Me', 0)]; self.assertEqual(len(fresh()['games']), 1); d.api('/more/steam/done', {'games': [702]}); self.assertEqual(fresh()['games'], [])
            d.api(f'/items/{items["Brand New"]["id"]}', method='DELETE'); self.assertEqual(fresh()['games'], [])  # deleted: not offered again
            F.owned = [*F.owned, (703, 'Quiet One', 0)]; fresh(); d.api('/more/steam/set', {'off': True}); self.assertEqual(d.api('/more/steam')['games'], [])
        finally: F.owned = before; d.close(); server.shutdown()


class Takes(unittest.TestCase):
    """How long a game takes, with a stand-in for IGDB."""
    def test_only_a_sure_match(self):
        games = [{'id': 2, 'name': 'Doom', 'first_release_date': 755049600}, {'id': 3, 'name': 'Doom', 'first_release_date': 1463097600}, {'id': 4, 'name': 'Doom Eternal', 'first_release_date': 1584662400}]; asked = []
        def ask(what, question, again=True):
            asked.append(question)
            if what == 'external_games': return [{'game': 9}] if '"620"' in question else []
            if what == 'game_time_to_beats': return [{'game_id': 9, 'hastily': 30600, 'completely': 79200, 'count': 812}] if 'game_id = 9' in question else []
            return games
        real, gametime.ask = gametime.ask, ask
        try:
            self.assertEqual(gametime.find('Portal 2', '', 620), (9, [])); self.assertEqual(gametime.times(9), {'story': 8.5, 'all': 22.0, 'people': 812}); self.assertEqual(gametime.times(3), {})
            self.assertEqual(gametime.find('DOOM', '2016'), (3, [])); n, maybe = gametime.find('Doom'); self.assertIsNone(n); self.assertEqual([m['year'] for m in maybe], [1993, 2016])
            self.assertIsNone(gametime.find('Doom 64')[0]); gametime.find('A "quoted"; title', ''); self.assertNotIn('"quoted"', asked[-1])
        finally: gametime.ask = real


class Sources(unittest.TestCase):
    """Where details and covers come from. Left alone, nothing changes."""
    def setUp(self): self.was = (artwork.call, artwork.key_for, gametime.ask, gametime.ready, sources.google); sources.chosen.clear(); several._kept.clear()
    def tearDown(self): artwork.call, artwork.key_for, gametime.ask, gametime.ready, sources.google = self.was; sources.chosen.clear(); several._kept.clear()

    def test_left_alone(self):
        found = {'title': 'Heat', 'attrs': {'genre': 'Crime', 'year': '1995'}, 'released': {'first': '1995-12-15', 'last': '1995-12-15'}}; artwork.call = lambda *a, **k: self.fail('nobody asked for that')
        self.assertIs(sources.add_to('movies', 'Heat', found), found); self.assertEqual(sources.places('movies'), artwork.SOURCES['movies']); self.assertEqual(sources.places('games'), ('steamgriddb', 'wikipedia'))

    def test_tmdb_first_and_last(self):
        asked = []; artwork.key_for = lambda s: 'k' * 32
        def call(source, path, params=None, key=''):
            asked.append(path)
            if path == '/search/movie': return {'results': [{'id': 1, 'title': 'Heat', 'release_date': '1986-11-01'}, {'id': 2, 'title': 'Heat', 'release_date': '1995-12-15'}, {'id': 3, 'title': 'The Heat', 'release_date': '2013-01-01'}]}
            return {'genres': [{'name': 'Action'}, {'name': 'Drama'}], 'runtime': 170, 'credits': {'crew': [{'job': 'Director', 'name': 'M. Mann'}, {'job': 'Writer', 'name': 'X'}]}, 'release_date': '1995-12-14', 'belongs_to_collection': None}
        artwork.call = call; found = {'title': 'Heat', 'attrs': {'genre': 'Crime', 'year': '1995', 'links': 'Wikipedia | x'}, 'released': {'first': '1995-12-15', 'last': '1995-12-15'}}
        sources.set_order('movies', 'details', ['tmdb', 'wikipedia']); got = sources.add_to('movies', 'Heat', found)
        self.assertEqual((got['attrs']['genre'], got['attrs']['creator'], got['attrs']['length'], got['attrs']['links'], got['released']['first']), ('Action, Drama', 'M. Mann', '2.83', 'Wikipedia | x', '1995-12-14')); self.assertIn('/movie/2', asked)
        sources.set_order('movies', 'details', ['wikipedia', 'tmdb']); got = sources.add_to('movies', 'Heat', found); self.assertEqual((got['attrs']['genre'], got['attrs']['creator'], got['released']['first']), ('Crime', 'M. Mann', '1995-12-15'))
        self.assertEqual(sources.add_to('movies', 'Heat', {'attrs': {}})['attrs'], {})   # two of that name and no year: it isn't sure, so nothing
        def down(*a, **k): raise ValueError('TMDB can’t be reached')
        artwork.call = down; self.assertEqual(sources.add_to('movies', 'Heat', found)['attrs'], found['attrs'])
        sources.set_order('movies', 'details', ['wikipedia']); self.assertEqual(sources.chosen, {})
        for bad in ((['tmdb', 'tmdb'],), ([],), (['igdb'],), ('tmdb',)):
            with self.assertRaises(ValueError): sources.set_order('movies', 'details', *bad)

    def test_games_and_books(self):
        gametime.ready = lambda: True; gametime.ask = lambda what, q, again=True: [{'name': 'Tunic', 'first_release_date': 1647388800, 'genres': [{'name': 'Adventure'}], 'cover': {'image_id': 'co4abc'}, 'involved_companies': [{'developer': True, 'company': {'name': 'A Studio'}}, {'developer': False, 'company': {'name': 'A Publisher'}}]}]
        sources.set_order('games', 'details', ['igdb', 'wikipedia']); self.assertEqual(sources.add_to('games', 'TUNIC', {'attrs': {'year': '2022'}})['attrs'], {'genre': 'Adventure', 'creator': 'A Studio', 'year': '2022'})
        sources.set_order('games', 'covers', ['igdb', 'steamgriddb']); self.assertEqual(artwork.default('games'), 'igdb'); self.assertTrue(artwork.search('games', 'Tunic', '', 'igdb')['images'][0]['url'].startswith('https://images.igdb.com/'))
        gametime.ready = lambda: False; self.assertEqual(sources.places('games'), ('steamgriddb',))
        sources.google = lambda term, n=10: [{'title': 'Dune', 'authors': ['F. Herbert'], 'pageCount': 612, 'publishedDate': '2005', 'imageLinks': {'thumbnail': 'http://books.google.com/books/content?id=1&edge=curl'}}]
        sources.set_order('books', 'details', ['wikipedia', 'googlebooks']); self.assertEqual(sources.add_to('books', 'Dune', {'attrs': {'year': '1965'}})['attrs'], {'year': '1965', 'creator': 'F. Herbert', 'length': '612'}); self.assertEqual(sources.images('googlebooks', 'books', 'Dune')[0]['url'], 'https://books.google.com/books/content?id=1')


class OwnService(unittest.TestCase):
    """A service somebody describes in a file of their own."""
    def test_added_used_and_taken_away(self):
        import services; card = json.loads((services.HERE / 'rebrickable.json').read_text()); card.update(id='stamps', name='Stamp Finder', address='https://stamps.example.com/api', pictures=['img.example.com']); text = json.dumps(card); d = Dashboard('Ann')
        try:
            def no(path, body, part):
                with self.assertRaises(Exception) as e: d.api(path, body)
                self.assertIn(part, e.exception.read().decode())
            self.assertEqual(d.api('/more/sources/read', {'file': text})['address'], 'stamps.example.com'); no('/more/sources/read', {'file': 'hello'}, 'doesn’t describe')
            for change, part in (({'id': 'rebrickable'}, 'already'), ({'name': 'TMDB', 'id': 'tmdb'}, 'already'), ({'address': 'http://stamps.example.com'}, 'address'), ({'address': 'https://192.168.1.1/api'}, 'address'), ({'address': 'https://localhost/'}, 'address'), ({'pictures': ['a.b.com'] * 6}, 'five')): no('/more/sources/read', {'file': json.dumps({**card, **change})}, part)
            (d.data / 'my-services').mkdir(); (d.data / 'my-services/stamps.json').write_text(text); (d.data / 'my-services/broken.json').write_text('{'); d.api('/more/sources/normal', {}); self.assertEqual([s['id'] for s in d.api('/more/sources')['mine']], ['stamps'])
            self.assertIn('stamps', [s['id'] for s in d.api('/own')['sources']]); self.assertEqual(d.api('/more/sources/drop', {'id': 'stamps'})['mine'], []); self.assertNotIn('stamps', [s['id'] for s in d.api('/own')['sources']]); no('/more/sources/drop', {'id': 'rebrickable'}, 'can’t be taken')
        finally: d.close()
        for host in ('127.0.0.1', 'localhost', '192.168.0.10'):
            with self.assertRaises(ValueError): services.outside(host)


if __name__ == '__main__': unittest.main()
