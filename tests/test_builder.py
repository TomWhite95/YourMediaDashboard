"""Guide builder mode (Guide Mapping) over a made-up game: saves come in, you say what happened, and a guide that ticks itself comes out.
Run: python tests/test_builder.py"""
import json, os, random, shutil, sys, tempfile, time, unittest
from pathlib import Path
os.environ['MEDIA_LEARN_TEST'] = '1'   # looks at the saves every moment, not every few seconds
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.dont_write_bytecode = True
from test_dashboard import Dashboard

STORY = ['The Long Wharf', 'Night Train', 'Paper Moon', 'Cold Harbour', 'The Slaver', 'Broken Glass', 'Tin Soldier', 'Red Ledger', 'Quiet Water', 'Last Orders', 'Salt and Iron', 'The Final Job']
slug = lambda x: x.lower().replace(' ', '-')
told = lambda fact, name, many=1: {'kind': 'other', 'what': 'mission' if fact[0] == 's' else 'found', 'detail': name, 'fact': fact, 'many': many}
LIST = 'Here it is:\n```text\nTOTALS | story 12 | side 3 | number 1\n' + '\n'.join(f'story/{slug(x)} | {x} | Story mission {n} | story | Act {1 + n // 7}' for n, x in enumerate(STORY, 1)) \
    + '\nside/dog-show | Dog Show | | side | Side\nside/taxi-run | Taxi Run | | side | Side\nside/rooftop-race | Rooftop Race | | side | Side\nnumber/collect/tin-stars | Tin stars | | number 40 | Collectibles\nEND\n```'


class Builder(unittest.TestCase):
    def setUp(self):
        self.d = Dashboard('Alex'); self.addCleanup(self.d.close); self.game = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.game, True)
        self.saves = self.game / 'Paper Heist/saves'; self.saves.mkdir(parents=True); self.exe = self.game / 'Paper Heist/heist.exe'; self.exe.write_bytes(b'MZ'); self.r = random.Random(4)
        self.item = self.d.add('Paper Heist', status='In-Progress', platform='PC'); self.do('start', make={})
        self.log = self.d.data / 'guide-builder' / str(self.item) / 'log.json'; log = json.loads(self.log.read_text(encoding='utf-8'))
        log.update(watch=[{'folder': str(self.saves), 'ext': '.json', 'name': 'game.json'}], program=str(self.exe)); self.log.write_text(json.dumps(log), encoding='utf-8')
        self.world = {'missions': [{'id': 900 + n, 'available': n == 0, 'done': False} for n in range(12)], 'side': {'dog_show': 0, 'taxi_run': 0, 'rooftop_race': 0}, 'stars': [0] * 40, 'stats': {'shots': 0}, 'x': 1.5}

    def do(self, do, **more): return self.d.api(f'/builder/{self.item}', {'do': do, **more})
    def state(self): return self.d.api(f'/builder/{self.item}')

    def play(self, mission=None, stars=(), **side):
        if mission is not None:
            self.world['missions'][mission]['done'] = True
            if mission < 11: self.world['missions'][mission + 1]['available'] = True
        for k in stars: self.world['stars'][k] = 1
        self.world['side'].update(side); self.world['x'] = self.r.random() * 99; self.world['stats']['shots'] += self.r.randrange(1, 30)
        was = self.state().get('saves'); (self.saves / 'game.json').write_text(json.dumps(self.world)); end = time.time() + 20
        while self.state().get('saves') == was and time.time() < end: time.sleep(.2)
        self.assertNotEqual(self.state().get('saves'), was, 'the save was not noticed'); time.sleep(.4)

    def test_from_the_first_save_to_a_guide_that_ticks_itself(self):
        self.assertTrue(next(i for i in self.d.api('/items?type=games')['items'] if i['id'] == self.item)['guide_builder'])
        self.play(); self.do('list', text=LIST); self.assertEqual(self.state()['list']['n'], 16); self.do('run', how='new')
        said = [(0, (), {}), (1, (3, 17, 30), {}), (2, (5,), {'dog_show': 1}), (3, (8,), {}), (4, (), {})]
        for n, stars, side in said:
            self.play(n, stars, **side); things = [told('story/' + slug(STORY[n]), STORY[n])] + ([told('number/collect/tin-stars', 'Tin stars', len(stars))] if stars else []) + ([told('side/dog-show', 'Dog Show')] if side else [])
            self.do('happened', things=things, covers=True)
        s = self.state(); story = next(g for g in s['able']['groups'] if g['kind'] == 'story'); self.assertEqual(story['proven'], 5, story)   # five seen
        rows = [{'title': f'Deed {n + 1}', 'desc': f'Complete {x}', 'points': 70, 'section': 'Story', 'needs': 'story/' + slug(x), 'toast': 'Done.'} for n, x in enumerate(STORY)] + [{'title': 'Four Stars', 'desc': 'Find 4 tin stars', 'points': 160, 'section': 'Extra', 'needs': {'fact': 'number/collect/tin-stars', 'least': 4}, 'toast': 'Shiny.'}]
        self.do('design', text=json.dumps({'format': 'achievements', 'v': 1, 'achievements': rows})); made = self.do('make', type='curated', voice='epic')['made']; self.assertEqual((made['count'], made['auto']), (13, 6))   # the five it proved and the stars; the likely ones wait for a save that proves them
        page = next(x for x in (self.d.data / 'walkthroughs').rglob('*.html')).read_text(encoding='utf-8'); self.assertIn('Deed 7', page); play = self.d.api(f'/items/{self.item}/play'); self.assertTrue(play['follows']); self.assertFalse(play['on'])   # nothing ticks until you say so
        self.assertNotIn(str(self.game), page)   # where the game is stays here
        self.assertNotIn(b'guide-builder', self.d.raw('/api/backup')[0])   # nor is any of it in a backup

    def test_only_signed_in_and_forgetting(self):
        self.assertTrue(self.log.is_file()); self.do('forget'); self.assertFalse(self.log.exists())
        d = self.d; d.jar.clear(); self.assertEqual(d.fails(f'/builder/{self.item}')[0], 401)
        import urllib.error
        with self.assertRaises(urllib.error.HTTPError) as no: d.raw(f'/builder/{self.item}')
        self.assertEqual(no.exception.code, 401)


if __name__ == '__main__': unittest.main()
