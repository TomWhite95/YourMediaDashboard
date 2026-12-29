"""Unlocks read from Steam's own files on this PC: the format, then a whole dashboard with a pretend Steam next to it."""
import json, os, struct, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE), str(HERE.parent / 'dashboard')]
import test_dashboard as T, test_steam as S
import steamfiles

S.ME = '76561197960300001'  # a real ID is never lower than steamfiles.ACCOUNT
ACCOUNT = int(S.ME) - steamfiles.ACCOUNT


def pack(value):
    out = b''
    for name, v in value.items():
        n = name.encode() + b'\0'
        out += b'\0' + n + pack(v) if isinstance(v, dict) else b'\x01' + n + v.encode() + b'\0' if isinstance(v, str) else b'\x03' + n + struct.pack('<f', v) if isinstance(v, float) else b'\x02' + n + struct.pack('<i', v)
    return out + b'\x08'


def schema(appid, apis, stat='1'):
    """As Steam writes it: achievements are bits of a number, among numbers that only count something."""
    bits = {str(n): {'name': a, 'bit': n, 'display': {'name': {'english': a.title()}, 'hidden': '0'}} for n, a in enumerate(apis)}
    return pack({str(appid): {'gamename': 'A game', 'version': '3', 'stats': {stat: {'type_int': 4, 'type': 'ACHIEVEMENTS', 'id': stat, 'bits': bits}, '9': {'type_int': 1, 'type': 'INT', 'id': '9', 'name': 'stat_lamps'}}}})


def stats(times, stat='1', count=7):
    """times: {bit: when}. The counter next to it has bits set as well, and none of them is an achievement."""
    data = sum(1 << b for b in times); data -= (1 << 32) if data >> 31 else 0
    return pack({'cache': {'crc': 12345, 'PendingChanges': 0, stat: {'data': data, 'AchievementTimes': {str(b): t for b, t in times.items()}}, '9': {'data': count}}})


class FormatTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.at = Path(self.dir.name) / 'appcache/stats'; self.at.mkdir(parents=True); os.environ['MEDIA_STEAM_FILES'] = self.dir.name

    def tearDown(self): os.environ.pop('MEDIA_STEAM_FILES'); self.dir.cleanup()
    def put(self, mine=None, known=None, who=ACCOUNT):
        if known is not None: (self.at / 'UserGameStatsSchema_5.bin').write_bytes(known)
        if mine is not None: (self.at / f'UserGameStats_{who}_5.bin').write_bytes(mine)
    def read(self): return steamfiles.unlocked(S.ME, 5)

    def test_reads_what_is_there(self):
        self.assertIsNone(self.read()); self.put(known=schema(5, ['A', 'B', 'C'])); self.assertIsNone(self.read())
        self.put(stats({})); self.assertEqual(self.read(), {}); self.put(stats({0: 1780000000, 2: 1780000100})); self.assertEqual(self.read(), {'A': 1780000000, 'C': 1780000100})
        many = [f'X{n}' for n in range(32)]; self.put(stats({31: 1780000000}), schema(5, many)); self.assertEqual(self.read(), {'X31': 1780000000})   # the last bit makes the number negative

    def test_somebody_elses_file_is_left_alone(self):
        self.put(stats({0: 1780000000}), schema(5, ['A']), who=ACCOUNT + 1); self.assertIsNone(self.read())
        for bad in ('', None, 'x', '1' * 17, '../../../../../'): self.assertIsNone(steamfiles.files(bad, 5))

    def test_counters_are_not_achievements(self):
        self.put(stats({}, count=0x7FFFFFFF), schema(5, ['A', 'B'])); self.assertEqual(self.read(), {})

    def test_half_written_or_strange(self):
        good, known = stats({0: 1780000000, 1: 1780000001}), schema(5, ['A', 'B']); self.put(good, known); self.assertEqual(len(self.read()), 2)
        for n in range(len(good) - 1): self.put(good[:n]); self.assertIsNone(self.read(), n)                       # cut off anywhere at all
        for bad in (b'', b'\0' * 50, b'\xff' * 50, good + b'more', b'{"json": 1}', b'\0cache\0' * 40, b'\x09cache\0' + b'\0' * 20): self.put(bad); self.assertIsNone(self.read())
        self.put(good, known[:200]); self.assertIsNone(self.read()); self.put(good, pack({'5': {'gamename': 'x'}})); self.assertIsNone(self.read())
        self.put(good, known); self.assertEqual(len(self.read()), 2)

    def test_only_reads(self):
        self.put(stats({0: 1780000000}), schema(5, ['A'])); before = {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in self.at.iterdir()}
        self.read(); self.assertEqual(before, {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in self.at.iterdir()})


class TogetherTest(unittest.TestCase):
    """The website keeps giving an old answer, as the real one does for minutes."""
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory(); cls.at = Path(cls.dir.name) / 'appcache/stats'; cls.at.mkdir(parents=True); os.environ['MEDIA_STEAM_FILES'] = cls.dir.name
        S.FakeSteam.have, S.FakeSteam.playing = {'ACH_START': 1780000000}, 0; cls.server = S.fake(); cls.d = T.Dashboard('Ann')
        go = lambda url: cls.d.open_.open(url, timeout=20).read(); go(cls.d.api('/steam/login', {})['url']); cls.d.api('/steam/key', {'key': S.KEY})

    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.server.shutdown(); os.environ.pop('MEDIA_STEAM_FILES'); cls.dir.cleanup()

    APIS = [a for a, *_ in S.LIST]
    def write(self, *names, appid=620, when=0, **times):
        have = {**{n: when or int(time.time()) for n in names}, **times}; bits = {self.APIS.index(n): t for n, t in have.items()}
        (self.at / f'UserGameStatsSchema_{appid}.bin').write_bytes(schema(appid, self.APIS)); f = self.at / f'UserGameStats_{ACCOUNT}_{appid}.bin'; g = f.with_suffix('.new'); g.write_bytes(stats(bits)); os.replace(g, f)
    def item(self, i): return next(x for x in self.d.api('/items')['items'] if x['id'] == i)
    def news(self, after=0): return self.d.api(f'/steam/news?after={after}')
    ids = lambda self, after=0: [n['id'] for n in self.news(after)['news']]

    def guide(self, title, text):
        import base64
        i = self.d.add(title, status='In-Progress'); self.d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(text.encode()).decode()}); return i

    def test_a_it_pops_at_once_and_once(self):
        self.write(ACH_START=1780000000); self.assertTrue(self.d.api('/steam')['here']); cls = type(self); cls.lamp = self.guide('The Long Lamp', S.tracker())
        S.until(lambda: self.item(self.lamp)['guide_progress']); S.FakeSteam.playing = 620; time.sleep(6); self.assertEqual(self.ids(), [])          # had it already: not news
        now = int(time.time()); self.write(ACH_START=1780000000, ACH_LAMP=now); began = time.time(); S.until(self.ids, 5); took = time.time() - began
        self.assertEqual(self.ids(), ['lamp-ach-0002']); self.assertLess(took, 2.5); self.assertNotIn('ACH_LAMP', S.FakeSteam.have)
        got = self.item(self.lamp)['guide_progress']; self.assertEqual((got['gamerscore']['earned'], got['core']['done']), (900, 2)); self.assertEqual([r['id'] for r in self.d.api(f'/items/{self.lamp}/steam')['unlocked']], ['lamp-ach-0001', 'lamp-ach-0002'])
        time.sleep(7); self.assertEqual(self.item(self.lamp)['guide_progress']['gamerscore']['earned'], 900)                                        # the website's old answer took nothing away
        S.FakeSteam.have['ACH_LAMP'] = now; time.sleep(7); self.write(ACH_START=1780000000, ACH_LAMP=now); time.sleep(2); self.assertEqual(self.ids(), ['lamp-ach-0002'])   # and when it catches up, it isn't news again

    def test_b_the_overlay_is_told_while_it_waits(self):
        import threading
        last = self.news()['last']; began = time.time(); quiet = self.d.api(f'/steam/news?after={last}&wait=1'); self.assertEqual(quiet['news'], []); self.assertTrue(5 < time.time() - began < 9)
        threading.Timer(1, lambda: self.write(ACH_START=1780000000, ACH_LAMP=int(time.time()) - 20, ACH_END=int(time.time()))).start(); began = time.time()
        self.assertEqual([n['id'] for n in self.d.api(f'/steam/news?after={last}&wait=1')['news']], ['lamp-ach-0003']); self.assertLess(time.time() - began, 3.5)
        began = time.time(); self.news(last + 1); self.assertLess(time.time() - began, 1)                                                           # an overlay from before asks without waiting

    def test_c_a_broken_file_changes_nothing(self):
        f = self.at / f'UserGameStats_{ACCOUNT}_620.bin'; good, was, last = f.read_bytes(), self.item(self.lamp)['guide_progress'], self.news()['last']
        for bad in (good[:40], b'', b'\xff' * 90): f.write_bytes(bad); time.sleep(1); self.assertEqual(self.item(self.lamp)['guide_progress'], was)
        f.unlink(); time.sleep(1); self.assertEqual(self.item(self.lamp)['guide_progress'], was); f.write_bytes(good); time.sleep(1); self.assertEqual(self.news()['last'], last)

    def test_d_steams_website_refusing_does_not_matter(self):
        S.FakeSteam.have = {}; real = S.FakeSteam.do_GET; other = self.guide('Another Lamp', S.tracker([(a.lower(), i.replace('lamp', 'moon'), t, p) for a, i, t, p in S.ROWS], appid=621)); self.write(appid=621); time.sleep(3); last = self.news()['last']
        try:
            S.FakeSteam.do_GET = lambda me: me.send(b'', 429); S.FakeSteam.playing = 621; self.write('ACH_START', appid=621)                          # capitals differ between the guide and Steam's file too
            self.assertEqual(S.until(lambda: self.ids(last), 5), ['moon-ach-0001']); time.sleep(3); self.assertEqual(self.ids(last), ['moon-ach-0001'])
            self.assertEqual(self.item(other)['guide_progress']['core']['done'], 1)
        finally: S.FakeSteam.do_GET = real

    def test_e_every_kind_of_guide(self):
        # As they are: none of these is built any differently because of the files.
        d = self.d; official = d.api('/build/official', {'source': 'steam', 'game': 'The Long Lamp', 'type': 'completionist'})['rows']
        own = {'title': 'My Own Idea', 'how': 'Sit by the sea', 'points': 30}
        for app, rows, linked in ((630, official, 3), (631, official + [own], 3)):                                                                  # Steam's list, then blended with one of the person's own
            made = d.api('/build/make', {'game': 'The Long Lamp', 'rows': rows, 'type': 'completionist', 'voice': 'epic', 'appid': app}); self.assertEqual(made['linked'], linked, made)
            self.write(appid=app); i = self.guide(f'No AI {app}', made['html']); time.sleep(6); last = self.news()['last']; self.assertIn('as you earn them on this PC', d.raw(f'/walkthrough/{i}')[0].decode())
            self.write('ACH_LAMP', appid=app); S.until(lambda: self.ids(last), 15); time.sleep(1.5); self.assertEqual([n['item'] for n in self.news(last)['news']], [i])
            got = self.item(i)['guide_progress']['core']; self.assertEqual(got['done'], 1); self.assertGreaterEqual(got['total'], linked)
        # Every shared guide that follows Steam, straight from the guides folder.
        shared = [f for f in sorted((HERE.parent / 'guides').glob('*.html')) if b'id="steam-achievements"' in f.read_bytes()]; self.assertTrue(shared)
        import steam
        for f in shared:
            follows = steam.guide_map(f); names = [a['api'] for a in follows['achievements']]; app = follows['appid']; me = self.at / f'UserGameStats_{ACCOUNT}_{app}.bin'
            pairs = [names[n:n + 32] for n in range(0, len(names), 32)]                                                                             # as many as Steam puts in one number
            blocks = {str(n + 1): {'type': 'ACHIEVEMENTS', 'bits': {str(b): {'name': a} for b, a in enumerate(part)}} for n, part in enumerate(pairs)}
            (self.at / f'UserGameStatsSchema_{app}.bin').write_bytes(pack({str(app): {'stats': blocks}})); me.write_bytes(stats({})); i = self.guide(f.stem, f.read_text(encoding='utf-8')); time.sleep(6); last = self.news()['last']
            n = len(pairs); bit = len(pairs[-1]) - 1; me.write_bytes(stats({bit: int(time.time())}, stat=str(n))); S.until(lambda: self.ids(last), 15); self.assertEqual(self.ids(last), [follows['achievements'][-1]['id']], f.name)
            self.assertEqual([a['id'] for a in self.item(i)['guide_progress']['achievements']], [follows['achievements'][-1]['id']])

    def test_f_switched_off_or_disconnected(self):
        self.d.api('/steam/sync', {'on': False}); time.sleep(1.5); i = self.guide('Quiet Lamp', S.tracker([(a, x.replace('lamp', 'dusk'), t, p) for a, x, t, p in S.ROWS], appid=622)); last = self.news()['last']
        self.write('ACH_START', appid=622); time.sleep(3); self.assertIsNone(self.item(i)['guide_progress']); self.d.api('/steam/sync', {'on': True}); S.until(lambda: self.item(i)['guide_progress'], 8); self.assertEqual(self.ids(last), [])
        self.d.api('/steam', {}, 'DELETE'); self.assertFalse(self.d.api('/steam')['here']); time.sleep(1.5); self.write('ACH_START', 'ACH_LAMP', appid=622); time.sleep(3); self.assertEqual(self.item(i)['guide_progress']['core']['done'], 1); self.assertEqual(self.ids(last), [])


class ManyTest(unittest.TestCase):
    """"Make them for all my Steam games": guides made that way, long before any file was read."""
    def test_made_in_one_go(self):
        import test_bulk as B
        with tempfile.TemporaryDirectory() as dir:
            at = Path(dir) / 'appcache/stats'; at.mkdir(parents=True); os.environ['MEDIA_STEAM_FILES'] = dir
            try:
                B.BulkTest.setUpClass(); me = B.BulkTest(); d = B.BulkTest.d; me.start(['Salt Harbour', 'Paper Kites'], type='completionist', voice='epic'); me.done(); time.sleep(2); self.assertEqual(d.api('/steam/news?after=0')['news'], [])
                apis = [a for a, *_ in B.FULL]; was = me.item('Salt Harbour')['guide_progress']['core']['done']; (at / 'UserGameStatsSchema_700.bin').write_bytes(schema(700, apis))
                (at / f'UserGameStats_{ACCOUNT}_700.bin').write_bytes(stats({apis.index('S1'): 1700000000, apis.index('S3'): int(time.time())}))
                self.assertEqual([n['title'].split(' - ')[0] for n in S.until(lambda: d.api('/steam/news?after=0')['news'], 6)], ['Chapter 3']); time.sleep(1); self.assertEqual(me.item('Salt Harbour')['guide_progress']['core']['done'], was + 1)
            finally: B.BulkTest.tearDownClass(); os.environ.pop('MEDIA_STEAM_FILES')


if __name__ == '__main__': unittest.main(verbosity=2)
