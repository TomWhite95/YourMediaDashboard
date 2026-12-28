#!/usr/bin/env python3
"""Finding a game's save, leaving anti-cheat games alone, undoing, and pausing. Made-up games and saves. Run: python tests/test_saves.py"""
import json, os, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard'))
os.environ.setdefault('MEDIA_PLACES_TEST', 'http://127.0.0.1:9/nothing.yaml')  # no lists from the internet while testing
import fairplay, playsync, savekit, undo


class Home(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.root = Path(t.name).resolve(); self.home = self.root / 'home'; self.home.mkdir()
        env = {'USERPROFILE': str(self.home), 'HOME': str(self.home), 'APPDATA': str(self.home / 'AppData/Roaming'), 'LOCALAPPDATA': str(self.home / 'AppData/Local')}
        p = mock.patch.dict(os.environ, env); p.start(); self.addCleanup(p.stop)
    def put(self, path, value, ago=100):
        file = self.root / path; file.parent.mkdir(parents=True, exist_ok=True); file.write_bytes(value if isinstance(value, bytes) else json.dumps(value).encode()); when = time.time() - ago; os.utime(file, (when, when)); return file


class Finding(Home):
    def test_own_saves_before_what_came_with_the_game(self):
        game = self.root / 'Games/Lamp Tale'; mine = self.put('home/AppData/Roaming/Lamp Tale/slot1.json', {'done': {'harbour': True}})
        for name in ('browscap.ini', 'unins000.dat', 'readme.txt'): self.put('Games/Lamp Tale/' + name, b'[x]\ny=1\n' * 40)
        found = savekit.scan([mine.parent, game], 'Lamp Tale')['files']; names = [Path(f[0]).name for f in found]
        self.assertEqual(names[0], 'slot1.json'); self.assertFalse({'browscap.ini', 'unins000.dat'} & set(names))

    def test_locked_saves_are_told_apart(self):
        self.assertTrue(savekit.scrambled(os.urandom(8000))); self.assertFalse(savekit.scrambled(json.dumps({f'level_{i}': i for i in range(600)}).encode()))

    def test_the_owner_stays_out_of_what_an_ai_gets(self):
        with mock.patch.object(savekit, 'me', return_value=['annabel']): self.assertNotIn('annabel', str(savekit.private('C:/Users/annabel/Saved Games/x annabel')).lower())


class Fair(Home):
    def test_games_with_anti_cheat_are_ruled_out(self):
        for title in ('Apex Legends', 'Fortnite', 'Tom Clancy’s Rainbow Six Siege'): self.assertEqual(fairplay.look(title)[0], 'no', title)  # the first and last are on the list more than once
        with self.assertRaises(ValueError): fairplay.check('Apex Legends')
        self.assertEqual(fairplay.look('Lamp Tale')[0], '')

    def test_and_by_what_is_in_the_folder(self):
        self.put('Games/Unknown/EasyAntiCheat/x.dll', b'x'); self.put('Games/Unknown/game.exe', b'MZ')
        self.assertEqual(fairplay.look('Unknown Quiet Game', 0, [self.root / 'Games/Unknown'])[0], 'no')


class Undoing(Home):
    def test_only_what_the_save_did(self):
        undo.FOLDER = self.root / 'undo'; first = {'g': json.dumps({'done': {'mine': 1}, 'order': ['mine']})}; second = {'g': json.dumps({'done': {'mine': 1, 'a': 1, 'b': 1}, 'order': ['mine', 'a', 'b']})}; third = {'g': json.dumps({'done': {'mine': 1, 'a': 1, 'b': 1, 'c': 1}, 'order': ['mine', 'a', 'b', 'c']})}
        undo.note(7, 'Lamp Tale', first, second, {'a': 'A', 'b': 'B', 'c': 'C'}); undo.note(7, 'Lamp Tale', second, third, {'a': 'A', 'b': 'B', 'c': 'C'}); now = {'g': json.dumps({'done': {'mine': 1, 'a': 1, 'b': 1, 'c': 1, 'later': 1}, 'order': ['mine', 'a', 'b', 'c', 'later']})}
        last, n = undo.take_back(7, 'Lamp Tale', dict(now), last=True); self.assertEqual(json.loads(last['g'])['order'], ['mine', 'a', 'b', 'later'])
        every, n = undo.take_back(7, 'Lamp Tale', dict(last)); self.assertEqual(json.loads(every['g']), {'done': {'mine': 1, 'later': 1}, 'order': ['mine', 'later']})


class Pausing(unittest.TestCase):
    def test_when_a_save_suddenly_looks_different(self):
        m = {'exe': [], 'sources': [{'format': 'json', 'items': {f'i{n}': [] for n in range(40)}}]}; one = lambda *done: {'folder': '', 'seen': {'done': [f'i{n}' for n in done]}}; now = lambda *done: {f'i{n}': 1 for n in done}
        self.assertEqual(playsync.judge(one(1, 2, 3), m, now(1, 2, 3, 4))[0], ''); self.assertEqual(playsync.judge(one(1, 2, 3, 4), m, now(9))[0], 'lost'); self.assertEqual(playsync.judge(one(1), m, now(*range(30)))[0], 'jump')
        self.assertEqual(playsync.judge({'folder': '', 'first': True, 'seen': {'done': []}}, m, now(*range(30)))[0], '')  # the first time, everything is new


if __name__ == '__main__': unittest.main(verbosity=2)
