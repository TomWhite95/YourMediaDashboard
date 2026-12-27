#!/usr/bin/env python3
"""EXPERIMENTAL: libraries people make themselves. Real servers, made-up replies from the places it looks. Run: python tests/test_own.py"""
import json, sys, unittest, urllib.error
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import artwork, ownlibs
from test_dashboard import Dashboard, PNG
import base64
COVER = 'data:image/png;base64,' + base64.b64encode(PNG).decode()


def board(**more): return {'name': 'Board games', 'one': 'Board game', 'icon': '🎲', 'unit': 'plays', 'source': 'none', 'fields': {'creator': 'Designer', 'length': 'Times played'}, 'extra': [{'label': 'Players', 'kind': 'text'}], 'cover': {'shape': 'square', 'fit': 'crop'}, **more}


class Server(unittest.TestCase):
    def setUp(self): self.a = Dashboard('Ann')
    def tearDown(self): self.a.close()
    def build(self, **more): return self.a.api('/own/build', {'confirm': 'CONFIRM', 'library': board(**more)})['id']
    def refused(self, path, body, words):
        with self.assertRaises(urllib.error.HTTPError) as caught: self.a.api(path, body)
        self.assertEqual(caught.exception.code, 400); self.assertIn(words, caught.exception.read().decode())

    def test_only_with_the_word(self):
        for word in ('', 'confirm', 'yes', None, True): self.refused('/own/build', {'confirm': word, 'library': board()}, 'CONFIRM')
        self.assertEqual(self.a.api('/profile')['own'], [])
        self.refused('/own/build', {'confirm': 'CONFIRM', 'library': board(name=' ')}, 'name'); self.build(); self.refused('/own/build', {'confirm': 'CONFIRM', 'library': board()}, 'already'); self.refused('/own/build', {'confirm': 'CONFIRM', 'library': board(name='games')}, 'already')

    def test_from_building_to_deleting(self):
        a = self.a; game = a.add('Lamp'); lib = self.build(); p = a.api('/profile'); self.assertEqual(p['covers'][lib], {'shape': 'square', 'fit': 'crop'}); self.assertEqual(p['own'][0]['extra'][0]['key'], 'extra_1')
        one = a.api('/items', {'type': lib, 'title': 'Kite Race', 'attrs': {'status': 'Completed', 'creator': 'Ada Finch', 'extra_1': '2-4'}, 'image_data': COVER}); one = one.get('id') or one['item']['id']
        here = {i['id']: i for i in a.api('/items')['items']}; self.assertEqual(set(here), {game, one}); self.assertEqual(here[one]['attrs']['extra_1'], '2-4')
        # a field taken away keeps what was in it, and its number is never given to another
        l = p['own'][0]; a.api('/own/change', {'id': lib, 'library': {**l, 'extra': [{'label': 'Age', 'kind': 'number'}]}}); self.assertEqual(a.api('/profile')['own'][0]['extra'][0]['key'], 'extra_2')
        self.assertEqual(next(i for i in a.api('/items')['items'] if i['id'] == one)['attrs']['extra_1'], '2-4')
        a.api('/own/change', {'id': lib, 'library': {'off': True}}); self.assertEqual([i['id'] for i in a.api('/items')['items']], [game]); a.api('/own/change', {'id': lib, 'library': {'off': False}}); self.assertEqual(len(a.api('/items')['items']), 2)
        for word in ('', 'delete', 'CONFIRM'): self.refused('/own/delete', {'id': lib, 'confirm': word}, 'DELETE')
        a.api('/own/delete', {'id': lib, 'confirm': 'DELETE'}); self.assertEqual([i['id'] for i in a.api('/items')['items']], [game]); self.assertEqual((a.api('/profile')['own'], lib in a.api('/profile')['covers']), ([], False))
        self.refused('/items', {'type': lib, 'title': 'x', 'attrs': {'status': 'Completed'}}, ''); self.refused('/items', {'type': 'own-made0up', 'title': 'x', 'attrs': {'status': 'Completed'}}, '')

    def test_after_going_back_a_version(self):
        # an older version doesn't know the library, and leaves it out when it saves the profile
        a = self.a; lib = self.build(); a.api('/items', {'type': lib, 'title': 'Kite Race', 'attrs': {'status': 'Completed', 'creator': 'Ada Finch', 'extra_1': '2-4'}}); a.stop()
        f = a.data / 'profile.json'; p = json.loads(f.read_text(encoding='utf-8')); p.pop('own'); f.write_text(json.dumps(p), encoding='utf-8'); a.start()
        l = a.api('/profile')['own'][0]; self.assertEqual((l['id'], l['name'], l['extra'][0]['key']), (lib, 'Found again', 'extra_1')); self.assertEqual(a.api('/items')['items'][0]['attrs']['extra_1'], '2-4')

    def test_nothing_from_it_reaches_a_friend(self):
        a, b = self.a, Dashboard('Bea')
        try:
            a.api('/friends/address', {'url': f'http://127.0.0.1:{a.peer}'}); a.add('Lamp'); lib = self.build(name='Zephyr shelf')
            a.api('/items', {'type': lib, 'title': 'Quokka Harbour', 'attrs': {'status': 'Completed', 'completed_date': '2026-01-02', 'creator': 'Ada Finch'}, 'image_data': COVER})
            fid = b.api('/friends/accept', {'code': a.api('/friends/invite', {'name': 'Bea'})['code']})['friend']['id']; b.api(f'/friends/{fid}/sync', {})
            seen = json.dumps(b.api(f'/friends?friend={fid}')); self.assertIn('Lamp', seen)
            for word in ('Quokka', 'Zephyr', lib, 'Ada Finch'): self.assertNotIn(word, seen)
        finally: b.close()

    def test_shared_only_when_ticked(self):
        a, b = self.a, Dashboard('Bea')
        try:
            a.api('/friends/address', {'url': f'http://127.0.0.1:{a.peer}'}); a.add('Lamp')
            lib = self.build(name='Zephyr shelf', fields={'creator': 'Artist', 'length': 'Tracks', 'cost': 'Paid'}, extra=[{'label': 'Label'}, {'label': 'Diary', 'kind': 'textarea'}]); other = self.build(name='Secret shelf')
            new = lambda kind, title, **attrs: a.api('/items', {'type': kind, 'title': title, 'attrs': {'status': 'Completed', **attrs}, 'image_data': COVER})['item']['id']
            song = new(lib, 'Quokka Songs', creator='Ada Finch', length='9', cost='£11', notes='mynote', extra_1='Old Kiln', extra_2='mydiary'); hidden = new(lib, 'Hidden Songs', private='yes'); new(other, 'Under Wraps')
            fid = b.api('/friends/accept', {'code': a.api('/friends/invite', {'name': 'Bea'})['code']})['friend']['id']; see = lambda: (b.api(f'/friends/{fid}/sync', {}), b.api(f'/friends/library?friend={fid}'))[1]
            self.assertEqual(see()['own'], []); self.assertNotIn('Quokka', json.dumps(see()))
            with self.assertRaises(urllib.error.HTTPError): b.raw(f'/api/friends/{fid}/cover/{song}')
            mine = a.api(f'/friends/{fid}/shares', {'shares': None, 'own': [lib, 'own-madeup1']})['friend']; self.assertEqual(mine['own'], [lib])
            got = see(); one = got['own'][0]; self.assertEqual((len(got['own']), one['name'], one['fields'], one['look']['shape']), (1, 'Zephyr shelf', {'creator': 'Artist', 'length': 'Tracks'}, 'square'))
            item = next(i for i in got['items'] if i['type'] == lib); self.assertEqual((item['title'], item['creator'], item['length'], item['extra_1'], item['status']), ('Quokka Songs', 'Ada Finch', '9', 'Old Kiln', 'Completed'))
            for word in ('mynote', 'mydiary', '£11', 'Hidden Songs', 'Under Wraps', 'Secret shelf'): self.assertNotIn(word, json.dumps(got))
            self.assertEqual(b.raw(f'/api/friends/{fid}/cover/{song}')[0], PNG); self.assertIn('Lamp', json.dumps(got))
            with self.assertRaises(urllib.error.HTTPError): b.raw(f'/api/friends/{fid}/cover/{hidden}')
            self.assertEqual([i['title'] for i in b.api('/items')['items']], [])  # only to look at: none of it is Bea's
            a.api('/profile', {'share_notes': True}); self.assertIn('mydiary', json.dumps(see()))
            a.api(f'/friends/{fid}/shares', {'shares': ['games']}); self.assertEqual(len(see()['own']), 1)  # an older page that doesn't mention them changes nothing
            a.api(f'/friends/{fid}/shares', {'shares': None, 'own': []}); self.assertNotIn('Quokka', json.dumps(see()))
        finally: b.close()

    def test_export_keeps_them_apart(self):
        a = self.a; a.add('Lamp'); lib = self.build(); a.api('/items', {'type': lib, 'title': 'Kite Race', 'attrs': {'status': 'Completed'}})
        x = json.loads(a.raw('/api/export')[0]); self.assertEqual([i['title'] for i in x['items']], ['Lamp']); self.assertEqual([i['title'] for i in x['own_libraries'][0]['items']], ['Kite Race'])


class Shapes(unittest.TestCase):
    def test_odd_libraries(self):
        self.assertEqual(ownlibs.clean('x'), []); self.assertEqual(ownlibs.clean([None, {}, {'name': ''}, 3]), [])
        l = ownlibs.clean([{'id': 'games', 'name': '<b>Zines</b>' + 'x' * 90, 'icon': '👩‍🚀', 'fields': {'creator': '', 'nope': 'x', 'year': 'When"'}, 'extra': [{'label': 'A', 'key': 'extra_4'}, {'label': 'B', 'key': 'extra_4'}, {'label': '', 'key': 'extra_9'}, {'label': 'C', 'key': '_x', 'kind': 'script'}], 'source': 'nope'}])[0]
        self.assertRegex(l['id'], r'^own-'); self.assertNotRegex(l['name'], '[<>]'); self.assertLessEqual(len(l['name']), 30); self.assertEqual((l['icon'], l['source'], l['fields']), ('👩‍🚀', 'none', {'creator': 'Made by', 'year': 'When'}))
        self.assertEqual(([e['key'] for e in l['extra']], l['extra'][2]['kind']), (['extra_4', 'extra_5', 'extra_6'], 'text')); self.assertEqual(ownlibs.clean([l])[0], l)
        self.assertLessEqual(len(ownlibs.clean([{'name': f'L{n}'} for n in range(40)])), ownlibs.MOST * 2)


    def test_a_lost_library_is_found_again(self):
        one = ownlibs.clean([{'id': 'own-aaaa', 'name': 'Zines'}]); again = ownlibs.found_again(one, [('own-aaaa', ['creator']), ('own-bbbb', ['creator', 'status', 'extra_12']), ('own-bbbb', ['year', 'extra_3']), ('games', ['genre'])])
        self.assertEqual([l['id'] for l in again], ['own-aaaa', 'own-bbbb']); self.assertEqual((list(again[1]['fields']), [e['key'] for e in again[1]['extra']], again[1]['next']), (['creator', 'year'], ['extra_3', 'extra_12'], 13)); self.assertEqual(ownlibs.found_again(again, [('own-bbbb', [])]), again); self.assertEqual(ownlibs.clean(again), again)


class Received(unittest.TestCase):
    def test_nonsense_from_a_friend(self):
        for raw in (None, 'x', [1, {}], [{'id': 'games', 'name': 'x'}], {'a': 1}): self.assertEqual(ownlibs.received(raw), ([], []))
        libs, items = ownlibs.received([{'id': 'own-aaaa', 'name': '<img src=x>', 'fields': {'creator': '<b>', 'cost': 'x'}, 'extra': 'x', 'look': 7, 'items': [{'id': 1, 'title': 'A', 'creator': 'B', '__proto__': 'x', 'evil': 'y', 'mine': 4, 'cover': 'yes'}, {'id': 'x', 'title': 'B'}, 5]}, {'id': 'own-aaaa', 'name': 'again'}])
        self.assertEqual((len(libs), libs[0]['name'], libs[0]['fields'], libs[0]['look']), (1, 'img src=x', {'creator': 'b'}, None)); self.assertEqual(items, [{'id': 1, 'type': 'own-aaaa', 'title': 'A', 'creator': 'B', 'cover': False}])


class Places(unittest.TestCase):
    def setUp(self): self.real = ownlibs.ask
    def tearDown(self): ownlibs.ask = self.real
    def says(self, reply): ownlibs.ask = lambda url, source, data=None, key='': reply if isinstance(reply, bytes) else json.dumps(reply).encode()

    def test_albums(self):
        self.says({'release-groups': [{'id': 'a' * 8 + '-1111-2222-3333-' + 'b' * 12, 'title': 'Low Tide', 'primary-type': 'Album', 'first-release-date': '1997-05-21', 'artist-credit': [{'name': 'Moor', 'joinphrase': ' & '}, {'name': 'Finch'}], 'tags': [{'name': 'folk', 'count': 1}, {'name': 'rock', 'count': 9}]}, {'id': '../x', 'title': 'bad'}]})
        r = ownlibs.find('musicbrainz', 'low tide'); self.assertEqual(len(r), 1); self.assertEqual(r[0]['attrs'], {'creator': 'Moor & Finch', 'year': '1997', 'genre': 'Rock, Folk'}); self.assertTrue(artwork.allowed(r[0]['cover']))

    def test_anime(self):
        self.says({'data': {'Page': {'media': [{'id': 1, 'title': {'english': None, 'romaji': 'Minato'}, 'format': 'TV', 'startDate': {'year': 2004}, 'genres': ['Drama'], 'episodes': 26, 'coverImage': {'extraLarge': 'https://s4.anilist.co/x.jpg', 'medium': 'https://s4.anilist.co/s.jpg'}, 'studios': {'nodes': [{'name': 'Old Kiln'}]}}]}}})
        r = ownlibs.find('anime', 'minato')[0]; self.assertEqual((r['title'], r['attrs']), ('Minato', {'creator': 'Old Kiln', 'year': '2004', 'genre': 'Drama', 'length': '26'})); self.assertTrue(artwork.allowed(r['cover']))

    def test_board_games(self):
        found = b'<items><item type="boardgame" id="7"><name type="primary" value="Kite Race: The Cards"/></item><item type="boardgame" id="5"><name type="primary" value="Kite Race"/></item></items>'
        thing = b'<items><item type="boardgame" id="7"><name type="primary" value="Kite Race: The Cards"/></item><item type="boardgame" id="5"><image>https://cf.geekdo-images.com/a/pic5.jpg</image><name type="alternate" value="Drachen"/><name type="primary" value="Kite Race"/><yearpublished value="2012"/><minplayers value="2"/><maxplayers value="4"/><playingtime value="45"/><link type="boardgamecategory" value="Racing"/><link type="boardgamedesigner" value="Ada Finch"/></item></items>'
        asked = []; ownlibs.ask = lambda url, source, data=None, key='': asked.append((url, key)) or (found if '/search' in url else thing)
        r = ownlibs.find('bgg', 'kite race', key='tok')[0]; self.assertEqual(r['title'], 'Kite Race'); self.assertEqual([k for _, k in asked], ['tok', 'tok']); self.assertNotIn('tok', ''.join(u for u, _ in asked))
        lib = ownlibs.clean_one(board(extra=[{'label': 'Players'}, {'label': 'Playing time (minutes)'}])); self.assertEqual(ownlibs.fitted(lib, r['attrs']), {'creator': 'Ada Finch', 'extra_1': '2-4', 'extra_2': '45'})
        with self.assertRaisesRegex(ValueError, 'key'): ownlibs.find('bgg', 'kite')
        self.says(b'<!DOCTYPE x [<!ENTITY a "b">]><items/>')
        with self.assertRaisesRegex(ValueError, 'unreadable'): ownlibs.find('bgg', 'kite', key='tok')

    def test_the_rest_and_nonsense(self):
        self.says({'docs': [{'key': '/works/1', 'title': 'Panels', 'author_name': ['A. Voss'], 'first_publish_year': 1988, 'cover_i': 12, 'number_of_pages_median': 90}]}); self.assertEqual(ownlibs.find('openlibrary', 'panels')[0]['attrs'], {'creator': 'A. Voss', 'year': '1988', 'length': '90'})
        self.says([{'show': {'id': 1, 'name': 'Harbour', 'premiered': '2011-09-04', 'genres': ['Drama'], 'network': {'name': 'BBC One'}, 'image': None}}]); self.assertEqual(ownlibs.find('tvmaze', 'harbour')[0]['cover'], '')
        for source in ('musicbrainz', 'openlibrary', 'anime', 'tvmaze'):
            for junk in (b'', b'<html>', b'[]' if source != 'tvmaze' else b'{}', b'7'):
                self.says(junk)
                with self.assertRaisesRegex(ValueError, 'unreadable'): ownlibs.find(source, 'x')
        for source in ('none', 'steamgriddb', '../x'):
            with self.assertRaises(ValueError): ownlibs.find(source, 'x', key='k')

    def test_one_at_a_time(self):
        import time, urllib.request
        real, times = urllib.request.urlopen, []
        class Reply:
            def __enter__(self): times.append(time.time()); return self
            def __exit__(self, *_): pass
            def read(self, n): return b'{}'
        urllib.request.urlopen = lambda *a, **k: Reply()
        try: [self.real('https://x/', 'musicbrainz') for _ in range(3)]
        finally: urllib.request.urlopen = real
        self.assertGreaterEqual(times[2] - times[0], 2.1)


if __name__ == '__main__': unittest.main()
