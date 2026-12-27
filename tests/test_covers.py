#!/usr/bin/env python3
"""The shape of covers, and searching for the matching ones. Run: python tests/test_covers.py"""
import sys, unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import test_dashboard as T, artwork, covers, steam


class CoversTest(unittest.TestCase):
    def test_what_is_kept(self):
        self.assertEqual(covers.clean(None), {}); self.assertEqual(covers.clean({'all': {'shape': 'poster', 'fit': 'stretch'}}), {})
        self.assertEqual(covers.clean({'games': {'shape': 'poster'}, 'all': {'shape': 'square', 'fit': 'blur', 'x': 1}, '../x': {'shape': 'wide'}}), {'games': {'shape': 'poster', 'fit': 'stretch'}, 'all': {'shape': 'square', 'fit': 'blur'}})
        for w, h in ((0, 5), (5000, 5000), (400, 50), ('600', 900), (True, 900)): self.assertEqual(covers.clean({'books': {'shape': 'custom', 'w': w, 'h': h}}), {})

    def test_the_closest_shape(self):
        near = lambda w, h: covers.nearest(covers.clean({'games': {'shape': 'custom', 'w': w, 'h': h}}), 'games')
        self.assertEqual([near(*x) for x in ((600, 900), (700, 700), (1920, 1080), (460, 215), (210, 297))], ['poster', 'square', 'wide', 'wide', 'tall']); self.assertEqual(covers.nearest({'all': {'shape': 'square', 'fit': 'crop'}}, 'games'), 'square'); self.assertEqual(covers.nearest({}, 'games'), 'poster')

    def test_steamgriddb_is_asked_for_that_size(self):
        asked, kept = [], (artwork.call, artwork.shape_of); have = {'600x900', '1024x1024,512x512'}
        def call(source, path, params=None, key=''): asked.append(params['dimensions']); rows = [{'url': 'https://cdn2.steamgriddb.com/a.png', 'thumb': 'https://cdn2.steamgriddb.com/b.png'}] if params['dimensions'] in have else []; return {'data': rows, 'total': len(rows), 'limit': 50}
        try:
            artwork.call = call; look = lambda shape: (setattr(artwork, 'shape_of', lambda kind: shape), artwork.images('games', '1', 'cover', 0, 'k', 'steamgriddb'))[1]
            self.assertNotIn('note', look('poster')); self.assertNotIn('note', look('square')); got = look('wide'); self.assertEqual(len(got['images']), 1); self.assertIn('none of this game in your size', got['note'])
            self.assertEqual(asked, ['600x900', '1024x1024,512x512', '920x430,460x215', '600x900'])
        finally: artwork.call, artwork.shape_of = kept

    def test_steam_in_the_wide_shape(self):
        kept = steam.store_assets
        try:
            steam.store_assets = lambda ids: {620: {'asset_url_format': 'steam/apps/620/${FILENAME}?t=1', 'header_2x': 'header_2x.jpg', 'library_capsule': 'library_600x900.jpg'}}
            self.assertIn('header_2x.jpg?t=1', steam.cover_places([620], wide=True)[620][0]); self.assertTrue(steam.cover_places([620], wide=True)[620][-1].endswith('/620/header.jpg')); self.assertIn('library_600x900', steam.cover_places([620])[620][0])
        finally: steam.store_assets = kept

    def test_saved_with_the_profile(self):
        d = T.Dashboard('Ann')
        try:
            self.assertEqual(d.api('/profile')['covers'], {}); self.assertEqual(d.api('/profile', {'covers': {'all': {'shape': 'wide', 'fit': 'crop'}}})['covers'], {'all': {'shape': 'wide', 'fit': 'crop'}})
            self.assertEqual(d.api('/profile', {'name': 'Bo'})['covers']['all']['shape'], 'wide'); self.assertEqual(d.api('/profile', {'covers': {}})['covers'], {})
        finally: d.close()


if __name__ == '__main__': unittest.main()
