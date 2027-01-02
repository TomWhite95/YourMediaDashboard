"""Scanning a barcode: the digits, where each kind is looked up, and what's remembered."""
import os, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
import stand_in_codes as C
SERVER, URL = C.start(); os.environ['MEDIA_BARCODE_TEST'] = URL
import barcode as B
from test_dashboard import Dashboard

HEAT = C.check('505188888888')


class Digits(unittest.TestCase):
    def test_reading(self):
        self.assertEqual(B.parts('5012345678900'), ('5012345678900', '')); self.assertEqual(B.parts('761941341927 00121'), ('0761941341927', '00121')); self.assertEqual(B.parts('76194134192700121'), ('0761941341927', '00121')); self.assertEqual(B.parts('0-306-40615-2'), ('9780306406157', '')); self.assertEqual(B.parts('978-0-306-40615-7'), ('9780306406157', ''))
        for bad in ('', '5012345678901', '123', 'hello', '5012345678900 1'):
            with self.assertRaises(ValueError): B.parts(bad)

    def test_names(self):
        self.assertEqual(B.tidy('Heat [Blu-ray] [1995] Region Free'), 'Heat')
        self.assertEqual(B.tidy('Crash Bandicoot - PlayStation 1'), 'Crash Bandicoot'); self.assertEqual(B.set_number('LEGO Space Base 10497 (1254 pcs)'), '10497'); self.assertEqual(B.set_number('LEGO big box 500 pieces'), '')
        self.assertEqual(B.printing('00121'), 'second cover, first printing'); self.assertEqual(B.printing('00111'), '')
        self.assertEqual(B.run_of([f'Owl #{n}' for n in (1, 2, 3, 5)] + ['Other #4'], 'Owl #5'), 'You have 4 of Owl, 1 to 5, missing 4.')


class Scanning(unittest.TestCase):
    def setUp(self): self.d = Dashboard('Ann')
    def tearDown(self): self.d.close()
    def look(self, kind, code):
        try: return self.d.api('/more/code/look', {'kind': kind, 'code': code})
        except Exception as e: e.says = e.read().decode(); print(e.says); raise
    def library(self, preset):
        import ownlibs; p = ownlibs.PRESETS[preset]; return self.d.api('/own/build', {'confirm': 'CONFIRM', 'library': {**p, 'preset': preset, 'extra': [{'label': a, 'kind': b} for a, b in p['extra']]}})['id']

    def test_a_book_and_again(self):
        r = self.look('books', '9780306406157'); self.assertEqual((r['hits'][0]['title'], r['have']), ('A Paper Book', [])); got = self.d.api('/more/code/add', {'kind': 'books', 'code': '9780306406157', 'hit': r['hits'][0], 'status': 'Completed'})
        self.assertEqual((got['item']['attrs']['creator'], got['item']['attrs']['length'], got['item']['attrs']['status']), ('A. Writer', '320', 'Completed')); n = len(C.ASKED)
        again = self.look('books', '0306406152'); self.assertEqual(again['have'][0]['title'], 'A Paper Book'); self.assertTrue(again['hits'][0]['known']); self.assertEqual(len(C.ASKED), n)   # known here, so nobody was asked

    def test_a_film_and_one_nobody_knows(self):
        r = self.look('movies', HEAT); self.assertEqual(r['called'], 'Heat [Blu-ray] [1995] Region Free'); self.assertEqual(r['hits'][0]['title'].split(' (')[0], 'Heat'); odd = C.check('501234500000'); self.assertEqual(self.look('movies', odd)['hits'], [])
        self.d.api('/more/code/add', {'kind': 'movies', 'code': odd, 'hit': {'title': 'Home Video'}, 'status': ''}); self.assertEqual(self.look('movies', odd)['hits'][0]['title'], 'Home Video')

    def test_the_film_on_the_box(self):
        found = [{'id': 1, 'title': 'The Heat (film)', 'about': '2013 film'}, {'id': 2, 'title': 'Heat (1986 film)', 'about': ''}, {'id': 3, 'title': 'Heat (1995 film)', 'about': ''}]
        order = lambda name, rows: [h['title'] for h in B.nearest(name, B.tidy(name), rows)]; self.assertEqual(order('Heat [Blu-ray] [1995] Region Free', found), ['Heat (1995 film)', 'Heat (1986 film)', 'The Heat (film)'])
        self.assertEqual(order('Heat [Blu-ray]', found[:1]), ['Heat', 'The Heat (film)']); self.assertEqual(order('Heat', []), [])

    def test_comics_need_both_halves(self):
        lib = self.library('comics'); self.assertIn(lib, self.d.api('/more/code')['comics']); self.assertEqual(self.look(lib, '761941341927')['note'], 'small')
        # with nobody connected: name the series once, and the small half does the rest
        r = self.look(lib, '761941341927 00121'); self.assertEqual((r['hits'], r['alone']), ([], True)); add = lambda code, hit: self.d.api('/more/code/add', {'kind': lib, 'code': code, 'hit': hit, 'status': ''})['item']
        i = add('761941341927 00121', {'title': 'Night Owl', 'attrs': {}}); self.assertEqual((i['title'], i['attrs']['series'], i['attrs']['series_number']), ('Night Owl #1', 'Night Owl', '1')); r = self.look(lib, '761941341927 01211'); self.assertEqual(r['hits'][0]['title'], 'Night Owl #12')
        with self.assertRaises(Exception): self.d.api('/more/code/metron', {'user': 'bob', 'secret': 'x'})
        self.assertIn('VerseDB didn’t accept', self.d.fails('/more/code/versedb', {'token': 'vdb_a_wrong_token'})[1]); self.assertEqual(self.d.api('/more/code')['with'], '')
        for who, sign in (('metron', {'user': 'ann', 'secret': 'secret'}), ('versedb', {'token': 'vdb_a_good_token'})):
            self.assertEqual(self.d.api('/more/code/' + who, sign)['with'], who); r = self.look(lib, '761941341927 00221'); self.assertEqual((r['hits'][0]['title'], r['alone']), ('Night Owl #2', False))
        for n in (2, 4): got = self.d.api('/more/code/add', {'kind': lib, 'code': f'761941341927 {n:03}21', 'hit': self.look(lib, f'761941341927 {n:03}21')['hits'][0], 'status': ''})
        self.assertEqual(got['run'], 'You have 3 of Night Owl, 1 to 4, missing 3.'); self.assertEqual(got['item']['attrs']['series_number'], '4')
        self.assertEqual([h['title'] for h in self.look(lib, C.check('07447031009') + ' 06')['hits']], ['Old Tales #99', 'Older Tales #99'])   # an old code that several share
        self.assertEqual(self.d.api('/more/code/comics-off', {})['with'], 'metron'); self.assertEqual(self.d.api('/more/code/comics-off', {})['with'], '')

    def test_records(self):
        lib = self.library('music'); r = self.look(lib, '5012345678900'); self.assertEqual((r['hits'][0]['title'], r['hits'][0]['attrs']['platform'], r['hits'][0]['attrs']['length']), ('Loud Songs', 'CD', '11'))


if __name__ == '__main__': unittest.main()
