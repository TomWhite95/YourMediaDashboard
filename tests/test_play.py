#!/usr/bin/env python3
"""A guide that ticks itself from a game's save, with a made-up save. Run: python tests/test_play.py"""
import base64, copy, io, json, os, struct, sys, tempfile, time, unittest, zipfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import playsync as P
import test_dashboard as T

MAP = {'version': 1, 'game': 'Paper Racers', 'source': 'save', 'exe': 'play/Racers.exe', 'file': 'play/saves/*/Profile.sav',
       'tables': {'start': 40, 'order': [['cars', 28], [None, 16], ['events', 28], [None, 2], ['routes', 80]], 'max_count': 1000},
       'read': {'events': {'at': 4, 'size': 4, 'kind': 'medal', 'values': [1, 5]}, 'routes': {'at': 16, 'size': 1, 'kind': 'done', 'values': [1, 1]}, 'cars': {'at': 24, 'size': 1, 'kind': 'done', 'values': [1, 1]}},
       'items': {'ev-1': ['events', 2001], 'ev-2': ['events', 2002], 'ev-3': ['events', 2003], 'route-1': ['routes', 1001], 'route-dlc': ['routes', 3001], 'car-1': ['cars', 7]}}


def save(events=((2001, 4), (2002, 0), (2003, 5)), routes=((1001, 1),), cars=((7, 0),), order=1):
    def table(size, rows, at, width):
        out = struct.pack('<I', len(rows))
        for key, value in list(rows)[::order]:
            row = bytearray(b'\xee' * size); row[:4] = struct.pack('<I', key); row[at:at + width] = value.to_bytes(width, 'little'); out += row
        return out
    return b'\7' * 40 + table(28, cars, 24, 1) + struct.pack('<I', 3) + b'\1' * 48 + table(28, events, 4, 4) + struct.pack('<I', 5) + b'\2' * 10 + table(80, routes, 16, 1) + b'tail'


def page(chart=MAP): return ('<!DOCTYPE html><html data-code="racers"><head><title>Paper Racers</title></head><body><h1>Paper Racers</h1><script type="application/json" id="play-sync" data-guide>' + (chart if isinstance(chart, str) else json.dumps(chart)) + '</script></body></html>').encode()


class Folder:
    """A game's folder, with one profile in it."""
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name).resolve() / 'Secret Place' / 'RACERS'; (self.root / 'play/saves/ann').mkdir(parents=True)
        self.exe = self.root / 'play/Racers.exe'; self.exe.write_bytes(b'MZ'); self.put(save())
    def put(self, raw, who='ann', ago=60):
        file = self.root / 'play/saves' / who / 'Profile.sav'; file.parent.mkdir(exist_ok=True); file.write_bytes(raw); when = time.time() - ago; os.utime(file, (when, when)); return file


class Reading(unittest.TestCase):
    def setUp(self):
        self.g = Folder(); self.addCleanup(self.g.temp.cleanup); self.data = Path(self.g.temp.name) / 'data'; self.data.mkdir()
        self.r = lambda raw: P.read(raw, self.m['sources'][0])[0]; P.FILE = self.data / 'play-sync.json'; P._maps.clear(); P._last.clear(); self.guide = self.data / 'guide.html'; self.guide.write_bytes(page()); self.m = P.guide_map(self.guide); self.assertTrue(self.m)

    def test_right_ids_and_values(self):
        want = {'ev-1': 4, 'ev-3': 5, 'route-1': 1}
        self.assertEqual(self.r(save()), want)
        self.assertEqual(self.r(save(order=-1)), want)                                              # rows in another order
        self.assertEqual(self.r(save(routes=((9, 1), (3001, 1), (1001, 1)), cars=((1, 1), (7, 1)))), {**want, 'route-dlc': 1, 'car-1': 1})  # more rows, as with DLC
        self.assertEqual(self.r(save(events=((2001, 6), (2002, 2 ** 31)))), {'route-1': 1})        # values that mean nothing here

    def test_bad_files_change_nothing(self):
        P.turn_on(1, self.m, str(self.g.exe)); good = P.look(1, self.m)['items']; self.assertEqual(len(good), 3)
        for i, raw in enumerate((b'', save()[:300], b'\xff' * 4000, os.urandom(900), b'\0' * (P.MOST + 1))):
            self.g.put(raw, ago=50 - i); now = P.look(1, self.m); self.assertEqual((now['items'], now['problem']), (good, 'unreadable'), i)
        self.g.put(save(events=((2002, 1),)), ago=0); now = P.look(1, self.m); self.assertEqual((now['items'], now['problem']), (good, ''))  # only just written: next time
        self.g.put(save(events=((2002, 1),)), ago=5); self.assertEqual(P.look(1, self.m)['items'], {'ev-2': 1, 'route-1': 1})
        (self.g.root / 'play/saves/ann/Profile.sav').unlink(); now = P.look(1, self.m); self.assertEqual((now['items'], now['problem']), ({'ev-2': 1, 'route-1': 1}, 'missing'))

    def test_reads_only_when_it_changed_and_never_writes(self):
        P.turn_on(1, self.m, str(self.g.exe)); before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.g.root.rglob('*') if p.is_file()}; P.look(1, self.m)
        opened, real = [], P.open_quietly; P.open_quietly = lambda f: opened.append(f) or real(f)
        try: P.look(1, self.m); P.look(1, self.m); self.assertEqual(opened, []); self.g.put(save(), 'ann', 20); P.look(1, self.m); self.assertEqual(len(opened), 1)
        finally: P.open_quietly = real
        self.assertEqual({p for p in self.g.root.rglob('*') if p.is_file()}, set(before))

    def test_profiles_and_links(self):
        self.g.put(save(events=((2001, 1),)), 'ben', 5); P.turn_on(1, self.m, str(self.g.exe)); now = P.look(1, self.m); self.assertEqual((now['items']['ev-1'], now['several']), (1, 2))  # the one played last
        if os.name == 'nt': return
        outside = Path(self.g.temp.name) / 'elsewhere'; outside.mkdir(); (outside / 'Profile.sav').write_bytes(save(cars=((7, 1),)))
        (self.g.root / 'play/saves/zed').symlink_to(outside); now = P.look(1, self.m); self.assertEqual((now['items'].get('car-1'), now['several']), (None, 2))  # a folder that leads outside
        (self.g.root / 'play/saves/yan').mkdir(); (self.g.root / 'play/saves/yan/Profile.sav').symlink_to(outside / 'Profile.sav'); self.assertEqual(P.look(1, self.m)['several'], 2)  # a file that does

    def test_maps_are_checked(self):
        def bad(change):
            raw = copy.deepcopy(MAP); change(raw); self.assertIsNone(P.understand(raw), change.__code__.co_consts)
        for path in ('play/../../x.exe', '../x.exe', '/x.exe', 'C:/x.exe', 'play\\x.exe', '//pc/share/x.exe', 'play/*/x.exe', 'play/x.dll', '', 5, None, 'a/' * 30 + 'x.exe', 'play /x.exe', 'play./x.exe', '.../x.exe'): bad(lambda r: r.update(exe=path))
        for path in ('../Profile.sav', 'a/../../b', '/etc/passwd', 'C:/x', 'a\\b', '*/*/a', 'a/x*/b', 'a/*', '', [], 'a//b', 'a/./b', 'a/b:stream', 'a\0b'): bad(lambda r: r.update(file=path))
        for order in ([], [['cars', 0]], [['cars', 3]], [['cars', -5]], [['cars', 28, 1]], [['cars', 28], ['cars', 28]], [[5, 28]], [['cars', True]], [['cars', 10 ** 9]], 'x', [['cars', 28]] * 300): bad(lambda r: r['tables'].update(order=order))
        for way in ({'at': 25}, {'at': -1}, {'size': 3}, {'size': 8}, {'at': '4'}, {'kind': 'code'}, {'values': [5, 1]}, {'values': [1]}, {'values': [1, 'x']}, {'values': [1.0, 5]}): bad(lambda r: r['read']['events'].update(way))
        for items in ({}, {'x' * 141: ['events', 1]}, {'a': ['none', 1]}, {'a': ['events', -1]}, {'a': ['events', '1']}, {'a': 'events'}, {'': ['events', 1]}, []): bad(lambda r: r.update(items=items))
        for k, v in (('version', 2), ('version', True), ('version', None), ('source', 'memory'), ('source', None)): bad(lambda r: r.update({k: v}))
        bad(lambda r: r['tables'].update(start=-1)); bad(lambda r: r['tables'].update(max_count=10 ** 9)); bad(lambda r: r['read'].update(other=r['read']['cars'])); bad(lambda r: r.pop('tables'))
        for text in ('nonsense', '[' * 100000, '[]', '""'): self.guide.write_bytes(page(text)); self.assertIsNone(P.guide_map(self.guide))
        self.guide.write_bytes(b'<html>no map</html>'); self.assertIsNone(P.guide_map(self.guide)); self.assertIsNone(P.guide_map(self.data / 'gone.html')); self.assertIsNone(P.guide_map(None))

    def test_choosing(self):
        other = self.g.root.parent / 'Launcher.exe'; other.write_bytes(b'MZ')
        self.assertEqual(P.folder_of(self.m, str(self.g.exe)), self.g.root); self.assertEqual(P.folder_of(self.m, str(other)), self.g.root)  # a launcher next to the game's folder
        inside = self.g.root / 'mods/backup/Racers.exe'; inside.parent.mkdir(parents=True); inside.write_bytes(b'MZ'); self.assertEqual(P.folder_of(self.m, str(inside)), self.g.root)  # another copy of the program
        far = Path(self.g.temp.name) / 'far/away/from/all/of/it/Notes.exe'; far.parent.mkdir(parents=True); far.write_bytes(b'MZ')
        with self.assertRaises(ValueError) as e: P.turn_on(1, self.m, str(far))
        self.assertIn('Racers.exe', str(e.exception)); self.assertNotIn('Secret', str(e.exception)); self.assertIsNone(P.look(1, self.m))
        P.turn_on(1, self.m, str(self.g.exe)); self.assertTrue(P.first(1)); self.assertTrue(P.settled(1)); self.assertFalse(P.first(1))
        moved = {**P.understand({**MAP, 'file': 'play/other/*/Profile.sav'}), 'mark': 'x'}; self.assertIsNone(P.look(1, moved))  # a newer guide that wants another file has to be allowed again
        P.turn_off(1); self.assertIsNone(P.look(1, self.m)); self.assertIsNone(P.look(2, self.m))

    def test_a_guide_nobody_checked(self):
        P.turn_on(1, self.m, str(self.g.exe)); P.came_from(page(), False); self.assertTrue(P.refused(self.m)); self.assertIsNone(P.look(1, self.m)); self.assertRaises(ValueError, P.turn_on, 1, self.m, str(self.g.exe))
        P.came_from(page(), True); self.assertFalse(P.refused(self.m)); box = io.BytesIO()
        with zipfile.ZipFile(box, 'w') as z: z.writestr('g/index.html', page())
        P.came_from(box.getvalue(), False); self.assertTrue(P.refused(self.m)); P.came_from(b'<html></html>', False)


def one(kind, read, items, **more): return P.source_of({'file': 'a/b', 'format': kind, 'read': read, 'items': items, **more})


class Kinds(unittest.TestCase):
    """The common ways a game or an injector writes down what is done."""
    def got(self, raw, *a, **k): return P.read(raw.encode() if isinstance(raw, str) else raw, one(*a, **k))

    def test_a_list_of_unlocks(self):
        toml = '\ufeff# achievements unlocked, and when\r\n[unlocked]\r\nach-1 = "2026-12-27 22:42"\r\n"ach-2" = "2026-12-20T18:53:00Z"  # late\r\nach-3 = ""\r\n[other]\r\nach-4 = 1\r\n'
        items, dates = self.got(toml, 'text', {'u': {'at': ['unlocked'], 'date': []}}, 'same'); self.assertEqual(items, {'ach-1': 1, 'ach-2': 1}); self.assertEqual(dates['ach-2'], '2026-12-20T18:53:00Z'); self.assertRegex(dates['ach-1'], r'^2026-12-2[78]T\d\d:\d\d:00Z$')
        self.assertEqual(self.got(toml, 'text', {'u': {'at': ['unlocked']}}, 'same', cut='ach-', add='game-a-')[0], {'game-a-1': 1, 'game-a-2': 1})
        self.assertEqual(self.got(toml, 'text', {'u': {'at': ['unlocked']}}, {'x': ['u', 'ach-1'], 'y': ['u', 'ach-3'], 'z': ['u', 'gone']})[0], {'x': 1})
        items, dates = self.got('{"A1":{"earned":true,"earned_time":1798411354},"A2":{"earned":false,"earned_time":0}}', 'json', {'u': {'at': [], 'field': ['earned'], 'values': [1, 1], 'date': ['earned_time']}}, 'same'); self.assertEqual((items, dates), ({'A1': 1}, {'A1': '2026-12-27T22:42:34Z'}))
        self.assertEqual(self.got('{"unlocked":["a","b",7]}', 'json', {'u': {'at': ['unlocked'], 'by': 'has'}}, 'same')[0], {'a': 1, 'b': 1, '7': 1})
        self.assertEqual(self.got('[{"id":"a","done":true},{"id":"b","done":false},"odd"]', 'json', {'u': {'by': 'id', 'id': 'id', 'field': ['done'], 'values': [1, 1]}}, 'same')[0], {'a': 1})
        self.assertEqual(self.got('# list\na-1\n\n a-2 \n', 'lines', {'l': {'match': 'line'}}, 'same')[0], {'a-1': 1, 'a-2': 1})
        self.assertEqual(self.got('[1] Achievement unlocked: First Blood\n', 'lines', {'l': {}}, {'x': ['l', 'unlocked: First Blood'], 'y': ['l', 'unlocked: Second']})[0], {'x': 1})

    def test_json_xml_and_text(self):
        save_ = {'player': {'levels': {'forest': {'stars': 2}, 'cave': {'stars': 0}}, 'flags': [0, 0b100000, 3.0], 'medal': 'Gold', 'state': 'COMPLETE', 'deaths': '12'}}
        ways = {'level': {'at': ['player', 'levels'], 'field': ['stars'], 'values': [1, 3]}, 'flag': {'at': ['player', 'flags']}, 'medal': {'at': ['player'], 'levels': {'bronze': 1, 'gold': 3}}, 'state': {'at': ['player'], 'is': ['complete']}, 'num': {'at': ['player'], 'values': [10, 99]}}
        items = {'f': ['level', 'forest'], 'c': ['level', 'cave'], 'bit': ['flag', 1, 5], 'no': ['flag', 1, 4], 'far': ['flag', 9, 1], 'm': ['medal', 'medal'], 's': ['state', 'state'], 'd': ['num', 'deaths'], 'path': ['num', ['levels', 'forest', 'stars']]}
        want = {'f': 2, 'bit': 1, 'm': 3, 's': 1, 'd': 12}; raw = json.dumps(save_)
        self.assertEqual(self.got(raw, 'json', ways, items)[0], want); self.assertEqual(self.got(raw.encode('utf-16'), 'json', ways, items)[0], want); self.assertEqual(self.got(raw + '\0\0', 'json', ways, items)[0], want)
        xml = '<?xml version="1.0" encoding="utf-8"?><save xmlns="urn:x"><stage name="one" best="Gold"><done>true</done></stage><stage name="two" best=""><done>false</done></stage><chapter>4</chapter></save>'
        self.assertEqual(self.got(xml, 'xml', {'s': {'at': ['stage'], 'by': 'id', 'id': '@name', 'field': ['done'], 'values': [1, 1]}, 'm': {'at': ['stage'], 'by': 'id', 'id': '@name', 'field': ['@best'], 'levels': {'gold': 3}}, 'c': {'values': [3, 9]}}, {'a': ['s', 'one'], 'b': ['s', 'two'], 'c': ['m', 'one'], 'd': ['m', 'two'], 'e': ['c', 'chapter']})[0], {'a': 1, 'c': 3, 'e': 4})
        self.assertEqual(self.got("top=1\n; note\n[Level.1]\nDone = yes\nTime: 0x10\n[[car]]\nid='a'\nown=true\n[[car]]\nid='b'\nown=false\n", 'text', {'l': {'values': [1, 99]}, 'car': {'at': ['car'], 'by': 'id', 'id': 'id', 'field': ['own'], 'values': [1, 1]}}, {'t': ['l', 'top'], 'x': ['l', ['Level.1', 'Done']], 'y': ['l', ['Level.1', 'Time']], 'a': ['car', 'a'], 'b': ['car', 'b']})[0], {'t': 1, 'x': 1, 'y': 16, 'a': 1})

    def test_bytes(self):
        raw = bytes([0x80, 0b00000101, 0, 0, 0, 7, 2, 0]) + b'bDoorOpen\0\1bChest\0\0' + bytes([0xff])
        ways = {'byte': {'at': 5, 'size': 1, 'values': [1, 9]}, 'big': {'at': 2, 'size': 4, 'big': True, 'values': [7, 7]}, 'little': {'at': 5, 'size': 2, 'values': [519, 519]}, 'low': {'at': 1, 'bits': 1}, 'high': {'at': 0, 'bits': 1, 'big': True}, 'wide': {'at': 0, 'bits': 10, 'step': 1, 'big': True, 'values': [512, 512]}, 'name': {'named': True, 'at': 1, 'size': 1, 'values': [1, 1]}, 'mark': {'after': 'bDoorOpen', 'at': 1, 'size': 1, 'values': [1, 1]}}
        items = {'a': ['byte', 0], 'b': ['byte', 1], 'big': ['big', 0], 'lit': ['little', 0], 'l0': ['low', 0], 'l1': ['low', 1], 'l2': ['low', 2], 'h0': ['high', 0], 'h1': ['high', 1], 'w': ['wide', 0], 'door': ['name', 'bDoorOpen'], 'chest': ['name', 'bChest'], 'none': ['name', 'bNone'], 'mark': ['mark', 0], 'off': ['byte', 5000]}
        self.assertEqual(self.got(raw, 'bytes', ways, items)[0], {'a': 7, 'b': 2, 'big': 7, 'lit': 519, 'l0': 1, 'l2': 1, 'h0': 1, 'w': 512, 'door': 1, 'mark': 1})
        self.assertRaises(ValueError, self.got, b'nothing here', 'bytes', {'m': {'after': 'HEADER', 'size': 1, 'values': [1, 1]}}, {'a': ['m', 0]})

    def test_packed(self):
        import gzip, zlib
        raw, ask = b'{"a":1}', ('json', {'v': {}}, {'x': ['v', 'a']}); box = io.BytesIO()
        with zipfile.ZipFile(box, 'w') as z: z.writestr('data.json', raw)
        for packed, steps in ((gzip.compress(raw), ['gzip']), (b'HEAD' + zlib.compress(raw), [{'skip': 4}, 'zlib']), (zlib.compress(raw)[2:-4], ['deflate']), (base64.b64encode(gzip.compress(raw)) + b'\n', ['base64', 'gzip']), (box.getvalue(), [{'zip': 'data.json'}])): self.assertEqual(self.got(packed, *ask, unpack=steps)[0], {'x': 1}, steps)
        huge = zlib.compress(b' ' * (P.OPEN + 9)); self.assertRaises(ValueError, self.got, huge, *ask, unpack=['zlib'])
        for bad in (gzip.compress(raw)[:-9], b'', b'junk'): self.assertRaises(ValueError, self.got, bad, *ask, unpack=['gzip'])
        self.assertRaises(ValueError, self.got, box.getvalue(), *ask, unpack=[{'zip': 'gone.json'}])

    def test_names_and_numbers_between_other_bytes(self):
        """The ways older games write: pieces of text with a number, and a long row of names that each have one behind them."""
        def piece(*x): t = ('\\' + '\\'.join(x)).encode(); return struct.pack('<I', len(t)) + t
        raw = os.urandom(0) + bytes(range(1, 20)) * 9 + piece('str', 'DOCK_OBJ1', 'state', '4', 'x', '120') + b'\0\1\2' * 7 + piece('str', 'DOCK_OBJ2', 'state', '1') + b'\xff' * 30
        self.assertEqual(self.got(raw, 'records', {'o': {'field': ['state'], 'values': [4, 4]}}, {'a': ['o', 'DOCK_OBJ1'], 'b': ['o', 'DOCK_OBJ2'], 'c': ['o', 'DOCK_OBJ3']})[0], {'a': 4})
        def row(**k): return b''.join(struct.pack('<H', len(n)) + n.encode() + struct.pack('<i', v) for n, v in k.items())
        stages = {f'stage_{n}_won': int(n < 3) for n in range(12)}; raw = b'\x07\x91\x33' * 40 + row(**stages, best_time=812) + b'\x55' * 60
        self.assertEqual(self.got(raw, 'pairs', {'w': {}, 't': {'values': [1, 900]}, 'off': {'values': [0, 0]}}, {'a': ['w', 'stage_1_won'], 'b': ['w', 'stage_7_won'], 'c': ['w', 'stage_99_won'], 't': ['t', 'best_time'], 'z': ['off', 'stage_7_won'], 'n': ['off', 'gone']})[0], {'a': 1, 't': 812, 'z': 1})
        for kind in ('records', 'pairs'):
            for junk in (b'', b'\0' * 900, os.urandom(4000), b'x' * 5000): self.assertRaises(ValueError, self.got, junk, kind, {'v': {}}, {'x': ['v', 'a']})
        self.assertEqual(P.guess(raw)[1], 'pairs')

    def test_packed_somewhere_inside(self):
        import gzip, zlib
        body = json.dumps({'done': {'a': 1}, 'pad': list(range(400))}).encode(); ask = ('json', {'v': {'at': ['done']}}, {'x': ['v', 'a']})
        for head in (b'', b'SAVE' * 5, b'x\x9c' + b'\1' * 90): self.assertEqual(self.got(head + zlib.compress(body) + b'end', *ask, unpack=[{'find': 'zlib'}])[0], {'x': 1}); self.assertEqual(self.got(head + gzip.compress(body), *ask, unpack=[{'find': 'gzip'}])[0], {'x': 1})
        for bad in (b'', b'x' * 900, zlib.compress(body)[:-40]): self.assertRaises(ValueError, self.got, bad, *ask, unpack=[{'find': 'zlib'}])
        self.assertRaises(ValueError, self.got, b'HEAD' + zlib.compress(b' ' * (P.OPEN + 9)), *ask, unpack=[{'find': 'zlib'}])

    def test_numbers_that_move_and_totals(self):
        way = lambda **k: ('bytes', {'n': {'size': 4, 'values': [1, 4000000000], **k}}, {'x': ['n', 0]}); mark = bytes.fromhex('3f49d9df'); block = mark + struct.pack('<5I', 9, 572, 16, 1, 58)
        for front in (b'', b'\0' * 7, b'\2' * 333): self.assertEqual(self.got(front + block + b'\0' * 9, *way(bytes='3f49d9df', at=4, sum=4))[0], {'x': 647}); self.assertEqual(self.got(front + block, *way(end=True, at=-16))[0], {'x': 572})
        self.assertRaises(ValueError, self.got, block + block, *way(bytes='3f49d9df', at=4)); self.assertRaises(ValueError, self.got, b'\0' * 99, *way(bytes='3f49d9df', at=4))           # twice, or not there: never a guess
        self.assertEqual(self.got(b'\0' * 4 + struct.pack('<f', 61.9), *way(at=4, float=True))[0], {'x': 61}); self.assertEqual(self.got(struct.pack('<f', float('nan')), *way(float=True))[0], {}); self.assertEqual(self.got(struct.pack('<d', 12.5), *way(float=True, size=8))[0], {'x': 12})
        good = {'version': 2, 'game': 'x', 'exe': 'x.exe', 'sources': [{'file': 'a/b.sav', 'format': 'bytes', 'read': {'v': {'size': 4, 'values': [1, 9]}}, 'items': {'x': ['v', 0]}}]}; self.assertTrue(P.understand(good))
        for k in ({'float': 1}, {'float': True, 'size': 2}, {'sum': 0}, {'sum': 65}, {'bytes': '3f49'}, {'bytes': '3F49D9DF'}, {'bytes': 'zz49d9df'}, {'bytes': '3f49d9df', 'after': 'x'}, {'bytes': '3f49d9df', 'end': True}, {'end': True, 'named': True}, {'at': -4}): raw = copy.deepcopy(good); raw['sources'][0]['read']['v'].update(k); self.assertIsNone(P.understand(raw), k)
        for u in ([{'find': 'rar'}], [{'find': 1}], [{'find': 'zlib', 'skip': 1}]): raw = copy.deepcopy(good); raw['sources'][0]['unpack'] = u; self.assertIsNone(P.understand(raw), u)

    def test_nonsense_is_refused(self):
        for kind in ('json', 'xml'):
            for raw in (b'', b'\0' * 50, b'[' * 200000, b'{"a":', b'<a><b></a>', b'<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>', b'<!DOCTYPE x>'.decode().encode('utf-16') + '<x/>'.encode('utf-16-le'), b'1' * 9000, os.urandom(500)): self.assertRaises(ValueError, self.got, raw, kind, {'v': {}}, {'x': ['v', 'a']})
        self.assertRaises(ValueError, self.got, b'', 'text', {'v': {}}, {'x': ['v', 'a']})
        good = {'version': 2, 'game': 'x', 'exe': 'x.exe', 'sources': [{'file': 'a/b.json', 'format': 'json', 'read': {'v': {}}, 'items': {'x': ['v', 'a']}}]}; self.assertTrue(P.understand(good))
        def bad(**k): raw = copy.deepcopy(good); raw['sources'][0].update(k); self.assertIsNone(P.understand(raw), k)
        for f in ('../x', '/x', 'C:/x', 'a\\b', 'a/*/b*', '*', 'x*y/z', 'a/**.json', ''): bad(file=f)
        for v in ('sqlite', None, 3, []): bad(format=v)
        for v in ('desktop', 'C:', None, 5, []): bad(**{'in': v})
        for v in ('gzip', ['rar'], [{'skip': -1}], [{'zip': 5}], [{'skip': 1, 'zip': 'a'}], ['gzip'] * 6, [None], [['gzip']]): bad(unpack=v)
        for v in ({}, {'v': []}, {'v': {'by': 'eval'}}, {'v': {'by': 'id'}}, {'v': {'at': [1.5]}}, {'v': {'at': [[]]}}, {'v': {'at': [-1]}}, {'v': {'values': [1, 1], 'is': ['a']}}, {'v': {'is': 'a'}}, {'v': {'levels': {'a': 'b'}}}, {'v': {'date': 1.5}}, {'v': {'kind': 'run'}}): bad(read=v)
        for v in ('all', {}, {'x': 'v'}, {'x': ['w', 'a']}, {'x': ['v', None]}, {'x': ['v', 'a', 64]}, {'x': ['v', 'a', '1']}, {'x' * 141: ['v', 'a']}): bad(items=v)
        for v in ({'v': {}}, {'v': {'size': 1}}, {'v': {'size': 1, 'bits': 1, 'values': [1, 1]}}, {'v': {'bits': 64, 'values': [1, 1]}}, {'v': {'at': -1, 'bits': 1}}, {'v': {'at': 0, 'size': 16, 'values': [1, 1]}}): bad(format='bytes', read=v, items={'x': ['v', 0]})
        for place in ('documents', 'appdata'): bad(**{'in': place, 'file': 'b.json'}); bad(**{'in': place, 'file': '*/b.json'})
        for k in ('sources', 'exe'): raw = copy.deepcopy(good); raw.pop(k); self.assertIsNone(P.understand(raw))
        self.assertIsNone(P.understand({**good, 'sources': good['sources'] * 13})); self.assertIsNone(P.understand({**good, 'version': 3}))

    def test_other_folders_and_several_files(self):
        g = Folder(); self.addCleanup(g.temp.cleanup); base = Path(g.temp.name).resolve(); docs = base / 'Docs'; (docs / 'My Games/Paper').mkdir(parents=True); P.FILE = base / 'p.json'; P._last.clear(); real = P.place; P.place = lambda name: docs; self.addCleanup(setattr, P, 'place', real)
        m = P.understand({'version': 2, 'game': 'x', 'exe': 'play/Racers.exe', 'sources': [{'file': 'play/unlocks.txt', 'format': 'text', 'read': {'u': {'at': ['unlocked'], 'date': []}}, 'items': 'same'}, {'in': 'documents', 'file': 'My Games/Paper/slot*.json', 'format': 'json', 'read': {'v': {'values': [1, 5]}}, 'items': {'a': ['v', 'a'], 'b': ['v', 'b']}}]}); m['mark'] = 'm'
        self.assertEqual([P.shown(s) for s in m['sources']], ['unlocks.txt', 'Documents\\My Games\\Paper\\slot*.json']); P.turn_on(3, m, str(g.exe)); self.assertEqual(P.look(3, m)['problem'], 'missing')
        def put(file, text, ago): file.write_text(text); t = time.time() - ago; os.utime(file, (t, t))
        put(docs / 'My Games/Paper/slot1.json', '{"a":4,"b":1}', 90); put(docs / 'My Games/Paper/slot2.json', '{"a":2,"b":0}', 30); put(docs / 'My Games/Paper/other.json', '{"a":5}', 5)
        now = P.look(3, m); self.assertEqual((now['items'], now['problem'], now['several']), ({'a': 2}, '', 2))                                    # the slot saved last; no unlocks yet, which is fine
        put(g.root / 'play/unlocks.txt', '[unlocked]\na = "2026-12-01 10:00"\nc = "2026-12-02 10:00"\n', 9); now = P.look(3, m); self.assertEqual(now['items'], {'a': 2, 'c': 1}); self.assertEqual(set(now['dates']), {'a', 'c'})
        put(docs / 'My Games/Paper/slot2.json', '{"a":', 8); now = P.look(3, m); self.assertEqual((now['items'], now['problem']), ({'a': 2, 'c': 1}, 'unreadable'))
        if os.name != 'nt':
            (docs / 'My Games/Paper/slot2.json').unlink(); (docs / 'My Games/Paper/slot1.json').unlink(); (base / 'x.json').write_text('{"b":1}'); (docs / 'My Games/Paper/slot3.json').symlink_to(base / 'x.json'); self.assertEqual(P.look(3, m)['items'], {'a': 2, 'c': 1})
        alone = P.understand({'version': 2, 'game': 'x', 'sources': [{'in': 'documents', 'file': 'My Games/Paper/other.json', 'format': 'json', 'read': {'v': {'values': [1, 5]}}, 'items': {'a': ['v', 'a']}}]}); alone['mark'] = 'n'; P.turn_on(4, alone, ''); self.assertEqual(P.look(4, alone)['items'], {'a': 5}); self.assertIsNone(P.look(3, alone))

    def test_the_tool(self):
        t = Path(tempfile.mkdtemp()); a, b = t / 'a', t / 'b'
        a.write_text('{"p":{"f":[0,4]},"n":1}'); b.write_text('{"p":{"f":[0,6]},"n":1,"new":true}'); out = P.main(['compare', str(a), str(b)]); self.assertIn('["p", "f", 1]: 4 -> 6   (bit 1)', out); self.assertIn('["new"]', out); self.assertNotIn('"n"', out)
        a.write_bytes(bytes(range(200))); b.write_bytes(bytes(range(50)) + b'\xff' + bytes(range(51, 200))); self.assertIn('byte 50: 50 -> 255   (bit 0, 2, 3, 6, 7 from the bottom)', P.main(['compare', str(a), str(b)])); self.assertIn('Format: bytes', P.main(['look', str(a)]))
        self.assertIn('Nothing changed', P.main(['compare', str(a), str(a)])); (t / 'g.html').write_bytes(page()); (t / 's').write_bytes(save()); self.assertIn('3 of 6 are done', P.main([str(t / 'g.html'), str(t / 's')])); self.assertIn('isn’t written', P.main(['try', str(t / 'g.html'), str(a)]))
        f = t / 'all'; f.mkdir(); (f / 'one.sav').write_bytes(save(events=((2001, 4),))); (f / 'two.sav.bin').write_bytes(save(events=((2003, 5),))); (f / 'notes.txt').write_text('x'); out = P.main(['try', str(t / 'g.html'), str(f)]); self.assertIn('one.sav: ', out); self.assertIn('All together', out); self.assertIn('  5  ev-3', out)   # every save in a folder
        (t / 'm.json').write_text(json.dumps({**MAP, 'file': '../x'})); self.assertIn('no .. and', P.main(['try', str(t / 'm.json'), str(a)])); self.assertIn('Nothing is ever changed', P.main([]))


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Folder(); cls.pick = Path(cls.g.temp.name) / 'pick.txt'; cls.pick.write_text(''); real = T.APP
        # The Windows window for choosing a program, answered from a file.
        run = Path(cls.g.temp.name) / 'run.py'; run.write_text(f'import runpy,sys\nsys.path.insert(0,{str(real.parent)!r})\nimport launcher\nlauncher.Launcher.ask_program=lambda self,caption,programs=True:open({str(cls.pick)!r}).read() or None\nrunpy.run_path({str(real)!r},run_name="__main__")\n')
        T.APP = run; cls.d = T.Dashboard('Ann'); T.APP = real; d = cls.d; cls.id = d.add('Paper Racers'); cls.put(page())

    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.g.temp.cleanup()

    @classmethod
    def put(cls, raw): cls.d.api(f'/items/{cls.id}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(raw).decode()})

    def test_all(self):
        d, at = self.d, f'/items/{self.id}/play'; seen = []
        def get(**k): out = d.raw('/api' + at, **k)[0].decode(); seen.append(out); return json.loads(out)
        now = get(); self.assertEqual((now['follows'], now['on'], now['here'], now['items']), (True, False, True, {}))
        csrf, d.csrf = d.csrf, 'wrong'; self.assertEqual(d.fails(at, {'do': 'choose'})[0], 403); d.csrf = csrf                              # not without the page's own token
        away = {'X-Forwarded-For': '100.64.0.9'}; self.assertEqual(d.fails(at, {'do': 'choose'}, headers=away)[0], 403)                       # nor from anywhere else
        self.assertFalse(d.api(at, {'do': 'choose'})['on'])                                                                                    # the window was closed
        self.pick.write_text(str(self.g.root.parent.parent / 'x.exe')); why = d.fails(at, {'do': 'choose'})[1]; self.assertIn('Racers.exe', why); seen.append(why)
        self.pick.write_text(str(self.g.exe)); now = d.api(at, {'do': 'choose'}); self.assertEqual((now['on'], now['first'], now['items']), (True, True, {'ev-1': 4, 'ev-3': 5, 'route-1': 1})); seen.append(json.dumps(now))
        self.assertEqual(get(headers=away)['items'], now['items']); self.assertFalse(get(headers=away)['here'])                                  # a phone may read what is done
        # the first sync has no dates, even in a game that was already being followed; later ones do
        def report(ids, **more): d.api(f'/items/{self.id}/guide-progress', {'storage': {}, 'progress': {'mode': 'game', 'core': None, 'optional': None, 'episodes': None, 'core_pct': 1, 'gamerscore': {'earned': len(ids), 'total': 10}, 'achievements': [{'id': i, 'title': i, 'points': 1} for i in ids]}, **more})
        dates = lambda: {a['achievement']: a['date'] for a in d.api('/achievements')['achievements']}
        report([]); report(['one', 'two'], play=True); self.assertEqual(dates(), {'one': None, 'two': None}); self.assertFalse(get()['first'])
        report(['one', 'two', 'three'], play=True); self.assertIsNone(dates()['one']); self.assertTrue(dates()['three'])
        self.g.put(save(events=((2001, 5),)), ago=5); self.assertEqual(get()['items'], {'ev-1': 5, 'route-1': 1})
        html = d.raw(f'/walkthrough/{self.id}')[0].decode(); self.assertIn('id="strip-say"', html); self.assertIn('Racers.exe', html); seen.append(html)
        # the folder is told to nobody, and is in no copy
        place = self.g.root.parent.name; self.assertIn(place, (d.data / 'play-sync.json').read_text())
        backup, _ = d.raw('/api/backup')
        with zipfile.ZipFile(io.BytesIO(backup)) as z:
            self.assertFalse([n for n in z.namelist() if 'play-sync' in n]); seen += [z.read(n).decode('latin-1') for n in z.namelist()]
        seen += [d.raw(p)[0].decode('latin-1') for p in ('/api/export', '/api/friends', '/api/items')]
        for text in seen: self.assertNotIn(place, text)
        log = (d.data.parent / 'log.txt').read_text(); self.assertNotIn(place, log)
        # a guide without a map, and another one that isn't checked yet
        self.assertFalse(d.api(at, {'do': 'off'})['on']); self.put(b'<!DOCTYPE html><html><body>plain</body></html>'); now = get(); self.assertEqual((now['follows'], now['on']), (False, False))
        html = d.raw(f'/walkthrough/{self.id}')[0].decode(); self.assertIn('id="strip-options"', html); self.assertNotIn('Racers.exe', html)           # it only offers to read a save
        with self.assertRaises(Exception): d.api(at, {'do': 'choose'})

    def test_newer_kinds_in_a_guide(self):
        """A row of names with numbers, and a total in a block that slides: turned on from the guide, and it ticks what is new after the next save."""
        d = self.d; me = d.add('Paper Rally'); at = f'/items/{me}/play'; box = self.g.root.parent / 'Rally'; (box / 'save').mkdir(parents=True); (box / 'rally.exe').write_bytes(b'MZ'); file = box / 'save/player.sav'
        def put(won, runs, ago): file.write_bytes(b'\7\x91\x33' * 40 + b''.join(struct.pack('<H', len(n)) + n.encode() + struct.pack('<i', v) for n, v in ((f'stage_{n}_won', int(n in won)) for n in range(12))) + b'\1' * runs + bytes.fromhex('3f49d9df') + struct.pack('<4I', runs, 3, 2, 1) + b'\x55' * 60); t = time.time() - ago; os.utime(file, (t, t))
        chart = {'version': 2, 'game': 'Paper Rally', 'exe': 'rally.exe', 'sources': [{'file': 'save/player.sav', 'format': 'pairs', 'read': {'w': {}}, 'items': {f's{n}': ['w', f'stage_{n}_won'] for n in range(12)}}, {'file': 'save/player.sav', 'format': 'bytes', 'read': {'t': {'bytes': '3f49d9df', 'size': 4, 'sum': 4, 'values': [20, 4000000000]}}, 'items': {'twenty': ['t', 0]}}]}
        put({0, 1}, 4, 90); d.api(f'/items/{me}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(page(chart)).decode()}); self.pick.write_text(str(box / 'rally.exe')); now = d.api(at, {'do': 'choose'}); self.assertEqual((now['on'], now['items']), (True, {'s0': 1, 's1': 1}))
        put({0, 1, 5}, 14, 40); self.assertEqual(json.loads(d.raw('/api' + at)[0])['items'], {'s0': 1, 's1': 1, 's5': 1, 'twenty': 20})

    def test_game_box_opens_its_own_list(self):
        """The browser's own suggestion list hides everything once a game is filled in, so its arrow did nothing: combo.js draws the list instead."""
        static = Path(__file__).resolve().parents[1] / 'dashboard' / 'static'
        for page in ('makeguide.js', 'build.js'):
            text = (static / page).read_text(encoding='utf-8'); self.assertNotIn('<datalist', text); self.assertIn("combo('", text)
        self.assertIn('/static/combo.js', (static / 'index.html').read_text(encoding='utf-8'))


if __name__ == '__main__': unittest.main(verbosity=2)
