#!/usr/bin/env python3
"""Wikipedia lookup and cover search, against recorded answers in the shape the real services send. Run: python tests/test_lookup.py"""
import io, json, sys, tempfile, unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard'))
import artwork, lookup


def item(value, rank='normal', **qualifiers): return {'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'entity-type': 'item', 'id': value}}}, 'rank': rank, 'qualifiers': {k: [{'datavalue': {'value': v}}] for k, v in qualifiers.items()}}
def when(value, precision=11): return {'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'time': f'+{value}T00:00:00Z', 'precision': precision}}}, 'rank': 'normal'}
def number(value, unit='1'): return {'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'amount': f'+{value}', 'unit': f'http://www.wikidata.org/entity/{unit}' if unit != '1' else '1'}}}, 'rank': 'normal'}


LABELS = {'Q1': 'Old Kiln', 'Q2': 'action role-playing game', 'Q3': 'Windows', 'Q4': 'PlayStation 5', 'Q5': 'J. Moor', 'Q6': 'drama film', 'Q7': 'Tide Trilogy', 'Q8': 'BBC One', 'Q9': 'Ana Voss', 'Q10': 'Harbour Press'}
ENTITIES = {
    'Q100': {'P178': [item('Q1')], 'P123': [item('Q10')], 'P136': [item('Q2')], 'P400': [item('Q4'), item('Q3')], 'P577': [when('2016-02-01'), when('2015-05-19')], 'P179': [item('Q7')]},
    'Q200': {'P57': [item('Q5')], 'P136': [item('Q6')], 'P577': [when('2019-00-00', 9)], 'P2047': [number(126, 'Q7727')]},
    'Q300': {'P50': [item('Q9'), item('Q5', 'deprecated')], 'P577': [when('1998-00-00', 9)], 'P1104': [number(312)], 'P179': [item('Q7', P1545='2')]},
    'Q400': {'P449': [item('Q8')], 'P580': [when('2011-09-04')], 'P577': [when('2020-01-01')]}, 'Q500': []}
PAGES = [{'title': 'The Witch (video game)', 'index': 1, 'pageprops': {'wikibase_item': 'Q9001'}, 'description': '2007 video game'}, {'title': 'The Witch', 'index': 5, 'pageprops': {'wikibase_item': 'Q9002'}, 'description': 'Fantasy franchise'},
         {'title': 'The Witch 3: Long Hunt', 'index': 4, 'pageprops': {'wikibase_item': 'Q100'}, 'description': '2015 video game'}, {'title': 'The Witch (video game series)', 'index': 2, 'pageprops': {'wikibase_item': 'Q9003'}, 'description': 'Video game series by Old Kiln'},
         {'title': 'Sherlock Holmes', 'index': 3, 'pageprops': {'wikibase_item': 'Q9004'}, 'description': 'Detective'}, {'title': 'No facts', 'index': 6, 'description': 'x'}]


BOX = '{{Infobox film\n| runtime        = 169 minutes<!--Theatrical: 168:49--><ref name="a" />\n| pages = 1,310 (first edition)\n| num_episodes = 6\n}}'


def wiki(address, params):
    if params.get('prop') == 'revisions': return {'query': {'pages': [{'revisions': [{'slots': {'main': {'content': BOX}}}]}]}}
    if params['action'] == 'query': return {'query': {'pages': PAGES}}
    if params['props'] == 'labels': return {'entities': {q: {'labels': {'en': {'value': LABELS[q]}}} for q in params['ids'].split('|') if q in LABELS}}
    return {'entities': {params['ids']: {'claims': ENTITIES[params['ids']], 'sitelinks': {'enwiki': {'title': 'The Witch 3: Long Hunt (video game)'}}}}}


class Lookup(unittest.TestCase):
    def setUp(self): self.real = lookup.get, lookup.tv_get; lookup.get = wiki; lookup.tv_get = lambda path: None
    def tearDown(self): lookup.get, lookup.tv_get = self.real

    def test_the_right_page_comes_first(self):
        found = lookup.search('games', 'witch 3'); self.assertEqual(found[0]['title'], 'The Witch 3: Long Hunt'); self.assertNotIn('Sherlock Holmes', [f['title'] for f in found]); self.assertNotIn('No facts', [f['title'] for f in found])
        self.assertEqual(lookup.search('games', 'the witch')[0]['title'], 'The Witch (video game)')
        with self.assertRaises(ValueError): lookup.search('games', '  ')

    def test_facts(self):
        game = lookup.details('games', 'Q100'); self.assertEqual(game['title'], 'The Witch 3: Long Hunt'); self.assertEqual(game['platforms'], ['PlayStation 5', 'Windows'])
        self.assertEqual(game['attrs'], {'creator': 'Old Kiln', 'genre': 'Action role-playing game', 'year': '2015', 'links': 'Wikipedia | https://en.wikipedia.org/wiki/The_Witch_3:_Long_Hunt_(video_game)'})
        film = lookup.details('movies', 'Q200')['attrs']; self.assertEqual((film['creator'], film['genre'], film['year'], film['length']), ('J. Moor', 'Drama', '2019', '2.1'))
        book = lookup.details('books', 'Q300')['attrs']; self.assertEqual((book['creator'], book['year'], book['length'], book['series'], book['series_number']), ('Ana Voss', '1998', '312', 'Tide Trilogy', '2'))
        show = lookup.details('shows', 'Q400')['attrs']; self.assertEqual((show['creator'], show['year'], show['length']), ('BBC One', '2011', '16.9'))  # six episodes from the fact box
        self.assertEqual(set(lookup.details('games', 'Q500')['attrs']), {'links'})
        with self.assertRaises(ValueError): lookup.details('games', 'Q1|Q2')


    def test_running_times(self):
        for text, minutes in (('169 minutes', 169), ('59–71 minutes', 65), ('{{Duration|h=2|m=49}}', 169), ('{{duration|m=95}}', 95), ('2 hours 5 minutes', 125), ('45 min', 45), ('', None), ('unknown', None)): self.assertEqual(lookup.minutes_in(text), minutes, text)
        self.assertEqual(lookup.fact_box('x')['runtime'], '169 minutes')
        ENTITIES['Q200']['P2047'], kept = [], ENTITIES['Q200']['P2047']; ENTITIES['Q300']['P1104'], pages = [], ENTITIES['Q300']['P1104']
        try: self.assertEqual((lookup.details('movies', 'Q200')['attrs']['length'], lookup.details('books', 'Q300')['attrs']['length']), ('2.82', '1310'))
        finally: ENTITIES['Q200']['P2047'], ENTITIES['Q300']['P1104'] = kept, pages

    def test_seasons(self):
        episode = lambda season, day, runtime: {'season': season, 'airdate': day, 'runtime': runtime}
        lookup.tv_get = lambda path: {'/singlesearch/shows?q=The+Witch+3%3A+Long+Hunt': {'id': 5, 'name': 'The Witch 3 Long Hunt'}, '/shows/5/episodes': [episode(1, '2011-09-04', 60), episode(1, '2011-09-11', 60), episode(2, '2013-01-01', 45), episode(2, '2013-01-08', None), episode(3, '2999-01-01', 60), episode(3, '', 60)]}.get(path)
        show = lookup.details('shows', 'Q400'); self.assertEqual(show['seasons'], [{'number': 1, 'year': '2011', 'episodes': 2, 'hours': '2', 'first': '2011-09-04', 'last': '2011-09-11'}, {'number': 2, 'year': '2013', 'episodes': 2, 'hours': '1.5', 'first': '2013-01-01', 'last': '2013-01-08'}]); self.assertEqual(show['released'], {'first': '2011-09-04', 'last': '2013-01-08'}); self.assertEqual(show['attrs']['length'], '3.5')
        lookup.tv_get = lambda path: {'id': 6, 'name': 'Another Show'} if 'search' in path else [episode(1, '2011-09-04', 60)]
        self.assertEqual(lookup.details('shows', 'Q400')['released'], {'first': '2011-09-04', 'last': ''}); self.assertEqual(lookup.details('games', 'Q100')['released']['first'], '2015-05-19'); self.assertEqual(lookup.details('movies', 'Q200')['released']['first'], '2019'); self.assertEqual(lookup.details('shows', 'Q400')['seasons'], [])  # a show with another name is never used


class Artwork(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); artwork.ART_CONFIG = Path(self.temp.name) / 'art-config.json'; self.asked = []; self.real = artwork.download
        def fake(url, limit, source, headers=None):
            u = urlsplit(url); self.asked.append((u.hostname, u.path, parse_qs(u.query), headers))
            answers = {'/3/configuration': {}, '/3/search/movie': {'results': [{'id': 7, 'title': 'Long Night', 'release_date': '2019-05-01'}]}, '/3/search/tv': {'results': [{'id': 8, 'name': 'Quiet Town', 'first_air_date': '2011-09-04'}]},
                       '/3/movie/7/images': {'posters': [{'file_path': '/plain.jpg', 'iso_639_1': None}, {'file_path': '/titled.jpg', 'iso_639_1': 'en'}, {'file_path': '/../x.jpg'}], 'backdrops': [{'file_path': '/wide.jpg', 'iso_639_1': None}]},
                       '/search/shows': [{'score': 1, 'show': {'id': 9, 'name': 'Quiet Town', 'premiered': '2011-09-04'}}], '/shows/9/seasons': [{'number': 1, 'image': {'medium': 'https://static.tvmaze.com/s1m.jpg', 'original': 'https://static.tvmaze.com/s1.jpg'}}, {'number': 2, 'image': {'medium': 'https://static.tvmaze.com/s2m.jpg', 'original': 'https://static.tvmaze.com/s2.jpg'}}, {'number': 3, 'image': None}],
                       '/shows/9/images': [{'type': 'background', 'main': False, 'resolutions': {'original': {'url': 'https://static.tvmaze.com/b.jpg'}}}, {'type': 'poster', 'main': False, 'resolutions': {'original': {'url': 'https://static.tvmaze.com/p.jpg'}}}, {'type': 'poster', 'main': True, 'resolutions': {'original': {'url': 'https://static.tvmaze.com/m.jpg'}, 'medium': {'url': 'https://static.tvmaze.com/mm.jpg'}}}],
                       '/search.json': {'docs': [{'key': '/works/OL893414W', 'title': 'Dune', 'author_name': ['Frank Herbert'], 'first_publish_year': 1965, 'cover_i': 11481354}, {'key': '/works/OL1W', 'title': 'No cover'}]},
                       '/works/OL893414W.json': {'covers': [11481354, -1]}, '/works/OL893414W/editions.json': {'size': 60, 'entries': [{'covers': [980253, 5]}, {'covers': [11481354]}, {}]},
                       '/api/v2/search/autocomplete/portal': {'success': True, 'data': []}}
            return json.dumps(answers[u.path]).encode()
        artwork.download = fake
    def tearDown(self): artwork.download = self.real; self.temp.cleanup()

    def test_films_and_shows(self):
        artwork.save_key('tmdb', 'a' * 32); self.assertEqual(self.asked[-1][2]['api_key'], ['a' * 32]); self.assertNotIn('Authorization', self.asked[-1][3])
        artwork.save_key('tmdb', 'eyJhbGciOi.' + 'b' * 200); self.assertTrue(self.asked[-1][3]['Authorization'].startswith('Bearer eyJ')); key = artwork.key_for('tmdb')
        artwork.save_key('steamgriddb', 'c' * 32); self.assertEqual(artwork.key_for('tmdb'), key)  # one key never replaces the other
        self.assertEqual(artwork.search('movies', 'long night', key, 'tmdb')['found'], [{'id': '7', 'name': 'Long Night', 'year': 2019}]); self.assertEqual(artwork.search('shows', 'quiet', key, 'tmdb')['found'][0]['year'], 2011)
        posters = artwork.images('movies', '7', 'cover', 0, key, 'tmdb'); self.assertEqual([i['url'] for i in posters['images']], ['https://image.tmdb.org/t/p/w600_and_h900_bestv2/titled.jpg', 'https://image.tmdb.org/t/p/w600_and_h900_bestv2/plain.jpg'])
        self.assertIn('/w1280/wide.jpg', artwork.images('movies', '7', 'hero', 0, key, 'tmdb')['images'][0]['url'])
        for bad in ('../7', ''):
            with self.assertRaises(ValueError): artwork.images('movies', bad, 'cover', 0, key, 'tmdb')

    def test_books(self):
        self.assertEqual(artwork.search('books', 'dune', '')['found'], [{'id': 'OL893414W', 'name': 'Dune, Frank Herbert', 'year': 1965}]); found = artwork.images('books', 'OL893414W', 'cover', 0, '')
        self.assertEqual([i['url'].split('/')[-1] for i in found['images']], ['11481354-L.jpg', '980253-L.jpg']); self.assertTrue(found['more'])

    def test_without_any_key(self):
        self.assertEqual([artwork.default(k) for k in ('games', 'movies', 'shows', 'books')], ['wikipedia', 'wikipedia', 'tvmaze', 'openlibrary']); self.assertEqual([artwork.default(k, 'hero') for k in ('games', 'movies', 'shows', 'books')], ['steamgriddb', 'tmdb', 'tvmaze', ''])
        self.assertEqual(artwork.search('shows', 'quiet', '', 'tvmaze')['found'], [{'id': '9', 'name': 'Quiet Town', 'year': 2011}])
        self.assertEqual([i['name'] for i in artwork.images('shows', '9', 'cover', 0, '', 'tvmaze')['images']], ['Whole show', 'Whole show', 'Season 1', 'Season 2'])
        season = artwork.images('shows', '9', 'cover', 0, '', 'tvmaze', '2')['images']; self.assertEqual((season[0]['name'], season[0]['url']), ('Season 2', 'https://static.tvmaze.com/s2.jpg')); self.assertEqual(len(artwork.images('shows', '9', 'hero', 0, '', 'tvmaze')['images']), 1)
        real = lookup.get; lookup.get = lambda a, p: {'query': {'pages': [{'title': 'Long Night (film)', 'index': 1, 'pageprops': {'wikibase_item': 'Q1'}, 'description': '2019 film', 'thumbnail': {'source': 'https://upload.wikimedia.org/a.jpg?utm_source=x', 'width': 220}, 'original': {'source': 'https://upload.wikimedia.org/a.jpg?utm_source=y', 'width': 220}}, {'title': 'Long Night (book)', 'index': 2, 'pageprops': {'wikibase_item': 'Q2'}}]}}
        try: self.assertEqual(artwork.search('movies', 'long night', '', 'wikipedia'), {'found': [], 'images': [{'url': 'https://upload.wikimedia.org/a.jpg', 'thumb': 'https://upload.wikimedia.org/a.jpg', 'author': '', 'name': 'Long Night (film)', 'small': True}]})
        finally: lookup.get = real
        artwork.save_key('tmdb', 'a' * 32); self.assertEqual(artwork.default('movies'), 'tmdb'); artwork.remove_key('tmdb'); self.assertEqual(artwork.default('movies'), 'wikipedia')

    def test_only_picture_sites(self):
        for good in ('https://cdn2.steamgriddb.com/a.png', 'https://image.tmdb.org/t/p/w1280/a.jpg', 'https://ia800505.us.archive.org/x.jpg'): self.assertTrue(artwork.allowed(good), good)
        for bad in ('http://image.tmdb.org/a.jpg', 'https://image.tmdb.org.example.com/a.jpg', 'https://127.0.0.1/a', 'https://user@image.tmdb.org/a', 'https://image.tmdb.org:8443/a', 'file:///etc/passwd'): self.assertFalse(artwork.allowed(bad), bad)


if __name__ == '__main__': unittest.main()
