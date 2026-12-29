#!/usr/bin/env python3
"""Learning how a game saves, over a whole playthrough of a made-up game. Run: python tests/test_learn.py"""
import base64, json, os, random, struct, sys, tempfile, time, unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import learn as N, lineup as L, playsync as P, savekit as K
import test_dashboard as T, test_play as Play


class Game:
    """Saves the way many games do: parts with a name, numbers instead of names, lists that grow, and a lot that changes for no reason."""
    MISSIONS = 80

    def __init__(self, seed=1):
        self.r = random.Random(seed); self.clock, self.bag, self.done, self.towers, self.gold, self.kills = 100, [], set(), set(), 50, 0
        self.world = bytearray(self.r.randbytes(9000)); self.rock = self.r.randbytes(6000)

    def play(self, minutes=5):
        """Some time goes by: the clock, where you stand, what lies around, and now and then something new in the bag."""
        self.clock += minutes * 60 + self.r.randrange(50); self.kills += self.r.randrange(3)
        for _ in range(300): self.world[self.r.randrange(len(self.world))] = self.r.randrange(256)
        for _ in range(self.r.randrange(3)): self.bag.insert(self.r.randrange(len(self.bag) + 1), self.r.randrange(1000, 9999))

    def table(self, tag, done, rows, base): return tag + struct.pack('<I', rows) + b''.join(struct.pack('<IBBH', base + n, 1 if n in done else 0, 7, 0) for n in range(rows))

    def raw(self):
        spot = struct.pack('<fff', *(self.r.uniform(-900, 900) for _ in range(3))); part = lambda tag, b: tag + struct.pack('<I', len(b)) + b
        return b'PAPERSAVE\1\0\0' + part(b'CLCK', struct.pack('<Q', self.clock) + spot) + part(b'ROCK', self.rock) + part(b'BAGS', struct.pack('<I', len(self.bag)) + b''.join(struct.pack('<HHI', x, 1, 0) for x in self.bag)) + self.table(b'MISN', self.done, self.MISSIONS, 5000) \
            + part(b'WRLD', bytes(self.world)) + self.table(b'TOWR', self.towers, 20, 9000) + part(b'STAT', struct.pack('<III', self.gold, self.kills, len(self.done))) + b'ENDS'

    @staticmethod
    def spot(raw, tag, n): return raw.index(tag) + 8 + n * 8 + 4


class LiningUp(unittest.TestCase):
    def same(self, a, b, moved):
        """What belongs together does, and nothing is counted twice. moved: {place in a: place in b}."""
        blocks = L.line_up(a, b); to = L.Moves(blocks).to
        for (i, j, n), (i2, j2, _) in zip(blocks, blocks[1:]): self.assertTrue(i + n <= i2 and j + n <= j2)
        self.assertEqual({i: to(i) for i in moved}, moved); return blocks

    def test_things_move(self):
        r = random.Random(4); a = r.randbytes(20000); self.assertEqual(L.line_up(a, a), [(0, 0, 20000)])
        self.same(a, a[:5000] + r.randbytes(37) + a[5000:], {0: 0, 4999: 4999, 5000: 5037, 19999: 20036})
        self.same(a, a[:5000] + a[5200:], {4990: 4990, 5210: 5010, 19999: 19799}); self.assertIsNone(L.Moves(L.line_up(a, a[:5000] + a[5200:])).to(5100))
        b = bytearray(a[:3000] + r.randbytes(8) + a[3000:9000] + a[9100:]); b[100] ^= 1; b[7000] ^= 4; blocks = self.same(a, bytes(b), {100: 100, 6992: 7000, 9100: 9008})
        self.assertEqual([(j, n, i) for j, n, i in L.runs(a, bytes(b), blocks)], [(100, 1, 100), (7000, 1, 6992)])
        self.assertEqual(L.line_up(b'', b'abc'), []); self.assertEqual(L.line_up(b'abc', b''), []); self.assertEqual(L.fresh(b'abcd', [(0, 1, 2)]), [(0, 1), (3, 1)])

    def test_lists_of_things_that_look_alike(self):
        g = Game(); g.bag = list(range(1000, 1060)); g.done = {3, 9}; a = g.raw(); g.bag.insert(30, 7777); g.done.add(41); g.clock += 60; b = g.raw(); to = L.Moves(L.line_up(a, b)).to
        for n in range(80): self.assertEqual(to(g.spot(a, b'MISN', n)), g.spot(b, b'MISN', n), n)
        self.assertIn((g.spot(b, b'MISN', 41), 1, g.spot(a, b'MISN', 41)), L.runs(a, b, L.line_up(a, b)))

    def test_nothing_alike(self):
        r = random.Random(1); a, b = r.randbytes(9000), r.randbytes(9000); self.assertLess(L.alike(a, b, L.line_up(a, b)), .2); self.assertLess(L.alike(a, b[:7000], L.line_up(a, b[:7000])), .2)

    def test_small_and_plain_files(self):
        self.assertEqual(L.line_up(b'\0' * 40, b'\0' * 9 + b'\1' + b'\0' * 30), [(0, 0, 40)]); a = bytes(range(60)); self.same(a, a[:20] + b'\xff\xff' + a[20:], {19: 19, 20: 22, 59: 61})

    def test_saying_where(self):
        """Whatever way it gives, the reader of maps must end up at the same place, in every copy."""
        g = Game(); raws = []
        for _ in range(4): g.play(); g.done.add(len(g.done) * 7); raws.append(g.raw() + b'SLOT2' + g.raw())
        b = raws[-1]; names = L.Names(b, [(x, L.Moves(L.line_up(b, x))) for x in raws[:-1]])
        for at in [*range(40, len(b), 97)]:
            way, key, sure = names.reach(at); m = {'format': 'bytes', 'read': {'x': P.way('bytes', 'x', {**way, 'size': 1, 'values': [0, 255]})}, 'items': {'i': ('x', key or 0, None)}}
            (_, _, first, _), = P.spots(b, m); self.assertEqual(first // 8, at); self.assertEqual(L.follow(b, way, key), at)
        second = lambda x: x.index(b'MISN', x.index(b'SLOT2')) + 8 + 33 * 8 + 4; way, key, sure = names.reach(second(b)); self.assertTrue(sure); self.assertEqual([L.follow(x, way, key) for x in raws], [second(x) for x in raws])


class Playing(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.base = Path(self.temp.name).resolve(); N.FOLDER = self.base / 'data/play-learn'; P.FILE = self.base / 'data/p.json'; (self.base / 'data').mkdir()
        self.docs = self.base / 'Docs'; (self.docs / 'Paper Comets').mkdir(parents=True); real = P.place; self.addCleanup(setattr, P, 'place', real); self.addCleanup(setattr, N, 'ROOM', N.ROOM)
        def place(name):
            if name == 'documents': return self.docs
            raise OSError
        P.place = place; self.file = self.docs / 'Paper Comets/save.dat'; self.now = time.time() - 40 * 3600; self.again()

    def again(self):
        """The dashboard is started anew: nothing is left in memory."""
        for x in (N._open, N._told, N._watched): x.clear()

    def save(self, raw, wait=300, file=None):
        self.now += wait; file = file or self.file; file.write_bytes(raw); os.utime(file, (self.now, self.now)); N.look(1); return self.now

    def begin(self, raw, file=None):
        self.now += 60; (file or self.file).write_bytes(raw); os.utime(file or self.file, (self.now, self.now)); N.start(1, K.take([str(file or self.file)], 'Paper Comets'))

    def tick(self, i, name, after=20, by='hand'): N.ticked(1, [(i, name, self.now + after)], by=by); N.look(1)

    def test_a_whole_playthrough(self):
        g = Game(); self.begin(g.raw()); before = {}; order = list(range(Game.MISSIONS)); random.Random(3).shuffle(order); story = []
        for n in range(120):
            if n % 17 == 5: self.again()                                                                     # restarted now and then
            g.play()
            if n % 4 == 1:
                m = order[len(story)]; story.append(m); g.done.add(m)
                if n % 8 == 1: self.save(g.raw()); self.tick(f'm-{m}', f'Mission {m}', by='steam' if n % 3 else 'hand')   # it saved first, then the tick
                else: self.tick(f'm-{m}', f'Mission {m}', after=250); self.save(g.raw())                       # the other way round
                continue
            if n == 60: g.towers.add(4)                                                                        # something nobody says a word about
            self.save(g.raw())
        s = N.state(1); self.assertEqual((s['saves'], s['ticks'], s['off'], s['blind']), (121, 30, False, False)); self.assertLess(s['room'], 6 * 1024 * 1024)
        got = N.notes(1); raw = self.file.read_bytes(); self.assertEqual(len(got['ticks']), 30); self.assertGreater(got['noise'], 12)
        for t in got['ticks']:
            n = int(t['tick'][2:]); self.assertEqual(t['places'][0]['at'], g.spot(raw, b'MISN', n), (t['name'], [p['say'] for p in t['places'][:4]])); top = t['places'][0]
            self.assertEqual((top['was'], top['now'], top['times'], top['sure']), ('0', '1', 1, True)); self.assertEqual(L.follow(raw, top['read'], top['key']), top['at'])
            self.assertFalse([p for p in t['places'] if raw.index(b'CLCK') <= p['at'] < raw.index(b'ROCK')])                 # the clock and where you stand are known as noise
        self.assertIn(g.spot(raw, b'TOWR', 4), [u['at'] for u in got['unknown'][:12]]); tower = next(u for u in got['unknown'] if u['at'] == g.spot(raw, b'TOWR', 4)); self.assertTrue(tower['when'])

        # A map made from the notes alone reads the save right, and what it covers is told apart from what has no name yet.
        read, items = {}, {}
        for t in got['ticks']: p = t['places'][0]; read[t['tick']] = {**p['read'], 'size': 1, 'values': [1, 1]}; items[t['tick']] = [t['tick'], p['key'] or 0]
        chart = P.understand({'version': 2, 'game': 'Paper Comets', 'sources': [{'in': 'documents', 'file': 'Paper Comets/save.dat', 'format': 'bytes', 'read': read, 'items': items}]}); self.assertTrue(chart)
        self.assertEqual(set(P.read(raw, chart['sources'][0])[0]), {f'm-{m}' for m in story}); g.bag += [1] * 50; g.done.discard(story[0]); self.assertEqual(set(P.read(g.raw(), chart['sources'][0])[0]), {f'm-{m}' for m in story[1:]})
        self.assertTrue(all(t['places'][0]['mapped'] for t in N.notes(1, chart)['ticks']))

        # And it goes on from there. Nothing that was noted is lost.
        old = [t['tick'] for t in got['ticks']]; g.done.add(story[0]); N.follow_map(1, 'Paper Comets', chart, '', None); self.assertEqual(N.state(1)['ticks'], 30); m = order[len(story)]; g.play(); g.done.add(m); self.save(g.raw()); self.tick(f'm-{m}', 'One more')
        now = N.notes(1, chart); self.assertEqual([t['tick'] for t in now['ticks']], [*old, f'm-{m}']); self.assertEqual(now['ticks'][-1]['places'][0]['at'], g.spot(self.file.read_bytes(), b'MISN', m)); self.assertFalse(now['ticks'][-1]['places'][0]['mapped'])

    def test_what_the_ai_gets(self):
        g = Game(); self.begin(g.raw())
        for m in (4, 5, 6): g.play(); g.done.add(m); self.save(g.raw()); self.tick(f'm-{m}', f'Mission {m}'); g.play(); self.save(g.raw())
        token = N.to_token(1); text = K.brief(token, attached=K.attachments(token)); self.assertIn('I ticked “Mission 5”', text); at = Game.spot(b'MISN    ', b'MISN', 5) - 4; self.assertRegex(text, rf'after "MISN", \+{at}: 0 -> 1'); self.assertIn('"named": true', text); self.assertLess(len(text), 120000)
        notes = json.loads(K.attachments(token)[K.NOTES]); self.assertEqual([t['what'] for t in notes['ticks']], ['Mission 4', 'Mission 5', 'Mission 6']); self.assertEqual(notes['ticks'][1]['changed'][0]['read'], {'after': 'MISN', 'at': at, 'size': 1}); self.assertNotIn(str(self.base), text + json.dumps(notes))
        self.assertEqual(K.state(token)['played'], 3)

    def test_saves_with_names(self):
        def raw(t, levels, extra=0): return json.dumps({'time': t, 'pos': [t * .5, 1], 'owner_email': 'ann@example.org', 'playerName': f'Zorblax{t}', 'levels': [*({'name': f'extra{i}', 'done': False} for i in range(extra)), *({'name': n, 'done': n in levels} for n in ('harbour', 'cave', 'tower'))], 'coins': t // 3}).encode()
        file = self.docs / 'Paper Comets/save.json'; t = 100; self.begin(raw(t, ()), file)
        for n in range(8): t += 9; self.save(raw(t, ()), file=file)
        t += 9; self.save(raw(t, ('cave',), 2), file=file); self.tick('c', 'The Cave'); t += 9; self.save(raw(t, ('cave',), 2), file=file); got = N.notes(1); top = got['ticks'][0]['places'][0]
        self.assertEqual((json.loads(top['say']), top['was'], top['now']), (['levels', {'name': 'cave'}, 'done'], False, True))                          # by its name, although the list grew in front of it
        said = [p['say'] for p in got['ticks'][0]['places']]; self.assertFalse([x for x in said if 'time' in x or 'pos' in x or 'coins' in x]); kept = json.dumps(got) + json.dumps([f['names'] for f in N.load(1)['files']]); self.assertNotIn('ann@', kept); self.assertNotIn('Zorblax', kept)
        self.assertIn('"by": "id"', K.brief(N.to_token(1)))

    def test_room_is_limited_and_notes_stay(self):
        g = Game(); self.begin(g.raw()); N.ROOM = 90000
        for m in range(20): g.play(); g.done.add(m); self.save(g.raw()); self.tick(f'm-{m}', f'Mission {m}'); g.play(); self.save(g.raw())
        copies = sum(x.stat().st_size for x in (N.home(1) / 'copies').iterdir()); self.assertLess(copies, 90000 + 5 * 20000); got = N.notes(1); raw = self.file.read_bytes()
        self.assertEqual([t['copies'] for t in got['ticks']][:3], [False] * 3); self.assertEqual([t['places'][0]['at'] for t in got['ticks']], [g.spot(raw, b'MISN', m) for m in range(20)])

    def test_unticking_and_late_news(self):
        g = Game(); self.begin(g.raw()); times = []
        for m in range(6): g.play(); g.done.add(m); times.append(self.save(g.raw()))
        N.ticked(1, [('late', 'Mission 3', times[3] - 5)], by='steam'); N.look(1); got = N.notes(1)['ticks'][0]; self.assertEqual(got['places'][0]['at'], g.spot(self.file.read_bytes(), b'MISN', 3))     # Steam's website told it a while later, with the right time
        self.tick('oops', 'Not this'); self.tick('late', 'Twice'); self.assertEqual([t['name'] for t in N.notes(1)['ticks']], ['Mission 3', 'Not this']); N.ticked(1, (), ['oops', 'late']); N.look(1); self.assertEqual([t['tick'] for t in N.notes(1)['ticks']], ['late'])

    def test_another_game_and_a_new_shape(self):
        g = Game(); self.begin(g.raw()); g.play(); g.done.add(7); self.save(g.raw()); self.tick('m-7', 'Seven'); g.play(); self.save(g.raw())
        other = Game(9); other.bag = [5] * 300; self.save(other.raw()); g.play(); self.save(g.raw()); self.assertEqual(N.notes(1)['ticks'][0]['tick'], 'm-7')            # a second game in the same file, and back
        self.save(b'junk'); self.save(b''); self.save(g.raw()); g.play(); g.done.add(8); self.save(g.raw()); self.tick('m-8', 'Eight'); self.assertEqual(N.notes(1)['ticks'][-1]['places'][0]['at'], g.spot(g.raw(), b'MISN', 8))

    def test_a_save_that_is_locked_anew_each_time(self):
        self.begin(os.urandom(9000))
        for _ in range(8): self.save(os.urandom(9000 + random.randrange(40)))
        self.assertTrue(N.state(1)['blind']); self.assertLess(N.state(1)['room'], 60000); N.notes(1)

    def test_only_reads_rests_and_forgets(self):
        g = Game(); self.begin(g.raw()); g.play(); at = self.save(g.raw()); was = self.file.read_bytes(); self.assertEqual((self.file.stat().st_mtime, [x.name for x in self.docs.rglob('*') if x.is_file()]), (at, ['save.dat'])); self.assertEqual(self.file.read_bytes(), was)
        N.rest(1); g.play(); self.save(g.raw()); self.tick('x', 'X'); self.again(); self.assertEqual((N.state(1)['off'], N.state(1)['saves'], N.state(1)['ticks']), (True, 2, 0)); N.rest(1, False); N.look(1); self.assertEqual(N.state(1)['saves'], 3)
        N.forget(1); self.assertIsNone(N.state(1)); self.assertFalse(N.home(1).exists()); self.assertRaises(ValueError, N.notes, 1); N.ticked(1, [('a', 'A')]); self.assertFalse(N.home(1).exists())

    def test_what_an_earlier_version_noted(self):
        g = Game(); self.file.write_bytes(g.raw()); os.utime(self.file, (self.now, self.now)); N.home(1).mkdir(parents=True); (N.home(1) / '0.last').write_bytes(g.raw())
        (N.home(1) / 'log.json').write_text(json.dumps({'title': 'Paper Comets', 'alone': False, 'plain': False, 'names': ['save.dat'], 'program': None, 'since': self.now - 9000, 'files': [{'path': str(self.file), 'newest': False, 'send': True, 'stamp': None}], 'events': [{'at': self.now - 800, 'found': {'0|byte 12': ['0', '1']}}, {'at': self.now - 700, 'tick': 'm-1', 'name': 'One'}]}), encoding='utf-8')
        self.assertEqual((N.state(1)['saves'], N.state(1)['ticks']), (1, 1)); N.look(1); g.play(); g.done.add(2); self.save(g.raw()); self.tick('m-2', 'Two'); self.again(); got = N.notes(1); self.assertEqual([t['name'] for t in got['ticks']], ['One', 'Two']); self.assertEqual(got['ticks'][1]['places'][0]['at'], g.spot(g.raw(), b'MISN', 2))
        self.assertIn('byte 12: 0 -> 1', K.brief(N.to_token(1)))


class InTheDashboard(unittest.TestCase):
    """The whole route: a guide with a map is turned on, and goes on learning, whatever happens to it afterwards."""
    @classmethod
    def setUpClass(cls):
        os.environ['MEDIA_LEARN_TEST'] = '1'; cls.temp = tempfile.TemporaryDirectory(); base = Path(cls.temp.name).resolve(); cls.root = base / 'Secret Place/COMETS'; cls.root.mkdir(parents=True); cls.exe = cls.root / 'Comets.exe'; cls.exe.write_bytes(b'MZ'); cls.file = cls.root / 'save.dat'
        real = T.APP; run = base / 'run.py'; run.write_text(f'import runpy,sys\nsys.path.insert(0,{str(real.parent)!r})\nimport launcher\nlauncher.Launcher.ask_program=lambda self,caption,programs=True:{str(cls.exe)!r}\nrunpy.run_path({str(real)!r},run_name="__main__")\n', encoding='utf-8')
        cls.g = Game(); cls.g.done = {1}; cls.write(cls); T.APP = run; cls.d = T.Dashboard('Ann'); cls.id = cls.d.add('Paper Comets'); cls.d.api(f'/items/{cls.id}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(Play.page(cls.chart((1, 2, 3)))).decode()}); cls.real = real

    @classmethod
    def tearDownClass(cls): cls.d.close(); T.APP = cls.real; cls.temp.cleanup(); os.environ.pop('MEDIA_LEARN_TEST')

    @staticmethod
    def chart(which): return {'version': 2, 'game': 'Paper Comets', 'exe': 'COMETS/Comets.exe', 'sources': [{'file': 'COMETS/save.dat', 'format': 'bytes', 'read': {'mission': {'after': 'MISN', 'at': 8, 'step': 8, 'size': 1, 'values': [1, 1]}}, 'items': {f'm-{m}': ['mission', m] for m in which}}], 'names': {f'm-{m}': f'Mission {m}' for m in which}}

    def write(self): self.file.write_bytes(self.g.raw()); t = time.time() - 3; os.utime(self.file, (t, t))
    def play(self, **body): return self.d.api(f'/items/{self.id}/play', body or None)
    def saves(self, n): return T_until(lambda: (self.play()['learning'] or {}).get('saves', 0) >= n)
    def report(self, *ids, **more): self.d.api(f'/items/{self.id}/guide-progress', {'storage': {}, 'progress': {'mode': 'game', 'core': None, 'optional': None, 'episodes': None, 'core_pct': 1, 'gamerscore': {'earned': 1, 'total': 10}, 'achievements': [{'id': i, 'title': i.replace('m-', 'Mission '), 'points': 1} for i in ids]}, **more})

    def test_all(self):
        self.assertIsNone(self.play()['learning']); self.assertEqual(len(self.play(do='check')['matches']), 3); self.play(do='on', skip=[]); now = self.play(); self.assertTrue(now['on']); self.assertEqual(now['items'], {'m-1': 1}); self.assertFalse(now['learning']['off']); self.saves(1)
        self.report(); self.report('m-1', play=True)
        for m in (2, 40): self.g.play(); self.g.done.add(m); time.sleep(1.2); self.write(); self.saves({2: 2, 40: 3}[m])
        self.assertEqual(self.play()['items'], {'m-1': 1, 'm-2': 1}); self.report('m-1', 'm-2', play=True); self.report('m-1', 'm-2', 'm-40'); self.assertEqual(T_until(lambda: self.play()['learning']['ticks']), 1)      # what the save ticked isn't something new to learn from
        self.d.stop(); self.d.start(); self.assertEqual((self.play()['learning']['saves'], self.play()['learning']['ticks'], self.play()['on']), (3, 1, True))
        # A better map comes in. It has to be checked first, as always, and nothing that was noted goes.
        self.play(do='map', text=json.dumps(self.chart((1, 2, 3, 40)))); self.assertEqual(self.play()['learning']['ticks'], 1); self.play(do='check'); self.play(do='on', skip=[], offline=True); self.assertIn('m-40', self.play()['items']); self.g.play(); self.write(); self.saves(4); self.assertEqual(self.play()['learning']['ticks'], 1)
        pack = self.d.api('/guides/save', {'do': 'learnt', 'item': self.id, 'title': 'Paper Comets'}); self.assertEqual((pack['played'], pack['files'][0]['name']), (1, 'save.dat'))
        # Resting, going on, and saying no to it from the start.
        self.assertTrue(self.play(do='rest')['learning']['off']); self.g.play(); self.write(); time.sleep(3); self.assertEqual(self.play()['learning']['saves'], 4); self.assertFalse(self.play(do='learn')['learning']['off']); self.saves(5)
        self.play(do='off'); self.assertTrue(self.play()['learning']['off']); self.play(do='check'); self.play(do='on', skip=[], offline=True, learn=False); self.assertTrue(self.play()['on']); self.assertTrue(self.play()['learning']['off'])
        # Nobody else gets to see or do any of it, and it's in no backup.
        away = {'X-Forwarded-For': '100.64.0.9'}; self.assertEqual(json.loads(self.d.raw(f'/api/items/{self.id}/play', headers=away)[0])['learning']['names'], []); self.assertEqual(self.d.fails(f'/items/{self.id}/play', {'do': 'unlearn'}, headers=away)[0], 403)
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(self.d.raw('/api/backup')[0])) as z: self.assertFalse([n for n in z.namelist() if 'learn' in n])
        self.assertTrue((self.d.data / f'play-learn/{self.id}/learnt.z').is_file()); self.assertNotIn('Secret Place', (self.d.data.parent / 'log.txt').read_text())
        # Only forgetting deletes it, or taking the game itself out.
        self.play(do='unlearn'); self.assertIsNone(self.play()['learning']); self.assertFalse((self.d.data / f'play-learn/{self.id}').exists()); self.assertTrue(self.play()['on']); self.play(do='learn'); self.saves(1)
        self.d.api(f'/items/{self.id}', method='DELETE', body={}); T_until(lambda: not (self.d.data / f'play-learn/{self.id}').exists())

    def test_switched_off_for_everything(self):
        i = self.d.add('Quiet Comets'); self.d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(Play.page(self.chart((1, 2)))).decode()}); play = lambda **b: self.d.api(f'/items/{i}/play', b or None); folder = self.d.data / f'play-learn/{i}'
        self.assertTrue(self.d.api('/profile', {'learn_saves': False})['learn_saves'] is False); play(do='check'); play(do='on', skip=[], learn=True); now = play(); self.assertEqual((now['on'], now['learns'], now['learning']), (True, False, None)); self.assertIn('switched off', self.d.fails(f'/items/{i}/play', {'do': 'learn'})[1]); self.assertFalse(folder.exists())
        self.d.api('/profile', {'learn_saves': True}); play(do='learn'); T_until(lambda: play()['learning']['saves'] == 1); self.d.api('/profile', {'learn_saves': False}); self.g.play(); self.write(); time.sleep(3); self.assertEqual(play()['learning']['saves'], 1); self.assertGreaterEqual(self.d.api('/guides/learning')['games'], 1)
        self.assertEqual(self.d.api('/guides/learning', {'forget': True})['games'], 0); self.assertFalse(folder.exists()); self.assertTrue(play()['on']); self.d.api('/profile', {'learn_saves': True})
        with self.assertRaises(Exception): self.d.raw('/api/guides/learning', headers={'X-Forwarded-For': '100.64.0.9'})

    def test_only_anti_cheat_asks_about_single_player(self):
        def turn_on(title, **more):
            i = self.d.add(title); self.d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(Play.page(self.chart((1, 2)))).decode()}); check = lambda: self.d.api(f'/items/{i}/play', {'do': 'check'}); on = lambda **k: self.d.fails(f'/items/{i}/play', {'do': 'on', 'skip': [], **k})[1]
            return i, check, on
        i, check, on = turn_on('Dark Souls III'); self.assertIn('single player', check()['warning']); self.assertIn('single player', on()); self.assertTrue(self.d.api(f'/items/{i}/play', {'do': 'on', 'skip': [], 'offline': True})['on'])
        i, check, on = turn_on('Gamble With Your Friends'); self.assertEqual(check()['warning'], ''); self.assertTrue(self.d.api(f'/items/{i}/play', {'do': 'on', 'skip': []})['on'])
        i, check, on = turn_on('Apex Legends'); self.assertIn('anti-cheat alone', self.d.fails(f'/items/{i}/play', {'do': 'check'})[1])


def T_until(test, seconds=20):
    for _ in range(seconds * 5):
        if value := test(): return value
        time.sleep(.2)
    raise AssertionError('timed out')


if __name__ == '__main__': unittest.main(verbosity=2)
