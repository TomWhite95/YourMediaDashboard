#!/usr/bin/env python3
"""Starting a guide again from nothing: by hand, from a save, from Steam and from RetroAchievements. Run: python tests/test_again.py"""
import base64, json, os, random, re, sys, tempfile, threading, time, unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import learn as N, playsync as P
import test_dashboard as T, test_episodes as E, test_learn as TL, test_play as TP, test_steam as S
from test_noai import FakeRetro as R


class Saves(unittest.TestCase):
    """What a save says after starting again. The old game's save is still there, so it must not tick anything."""
    def setUp(self):
        self.g = TP.Folder(); self.addCleanup(self.g.temp.cleanup); self.data = Path(self.g.temp.name) / 'data'; self.data.mkdir(); P.FILE = self.data / 'play-sync.json'; P._maps.clear(); P._last.clear(); self.told = []
        real = P.NEW_GAME; P.NEW_GAME = self.told.append; self.addCleanup(setattr, P, 'NEW_GAME', real); self.m = P.explain(TP.MAP); self.m['mark'] = 'x'; P.turn_on(1, self.m, str(self.g.exe))
        self.assertEqual(self.look()['items'], {'ev-1': 4, 'ev-3': 5, 'route-1': 1}); P.start_again(1, self.m); self.backdate(100)

    def backdate(self, seconds):
        """As if it started again so long ago, so that saves from after it can be made here."""
        v = P.saved(); v['again']['1']['at'] -= seconds; v['again']['1']['at'] = min(v['again']['1']['at'], time.time() - seconds); P.write(v); P._last.clear()
        f = self.g.root / 'play/saves/ann/Profile.sav'; os.utime(f, (time.time() - 500, time.time() - 500))

    def look(self): return P.look(1, self.m)

    def test_the_old_save_says_nothing(self):
        for _ in range(3): now = self.look(); self.assertEqual((now['items'], now['again'], now['problem'], now['paused'], now['read']), ({}, 'waiting', '', None, None)); P._last.clear()
        (self.g.root / 'play/saves/ann/Profile.sav').unlink(); P._last.clear(); now = self.look(); self.assertEqual((now['items'], now['again'], now['problem']), ({}, 'waiting', ''))  # the old one was thrown away: that's no problem

    def test_a_new_game(self):
        self.g.put(TP.save(events=((2001, 0), (2002, 0), (2003, 0)), routes=((1001, 1),)), ago=50); now = self.look()
        self.assertEqual((now['items'], now['again'], now['paused']), ({'route-1': 1}, '', None)); self.assertEqual(self.told, [1])      # done in both: it counts, because it's a new game
        self.g.put(TP.save(events=((2001, 1), (2002, 3), (2003, 0))), ago=20); now = self.look(); self.assertEqual((now['items'], now['again']), ({'ev-1': 1, 'ev-2': 3, 'route-1': 1}, '')); self.assertEqual(self.told, [1])

    def test_a_new_game_in_another_slot(self):
        self.g.put(TP.save(events=((2001, 0),), routes=()), who='second', ago=50); now = self.look(); self.assertEqual((now['items'], now['again']), ({}, '')); self.assertEqual(self.told, [1])

    def test_a_lower_medal_is_a_new_game(self):
        self.g.put(TP.save(events=((2001, 1), (2002, 0), (2003, 5))), ago=50); self.assertEqual(self.look()['items'], {'ev-1': 1, 'ev-3': 5, 'route-1': 1}); self.assertEqual(self.told, [1])

    def test_the_old_game_goes_on(self):
        self.g.put(TP.save(), ago=50); now = self.look(); self.assertEqual((now['items'], now['again'], now['held'], now['paused']), ({}, 'same', 3, None)); self.assertEqual(self.told, [])
        self.g.put(TP.save(events=((2001, 4), (2002, 2), (2003, 5))), ago=40); now = self.look(); self.assertEqual((now['items'], now['again'], now['held']), ({'ev-2': 2}, 'same', 3))                       # done since: that one is new
        self.g.put(TP.save(events=((2001, 5), (2002, 2), (2003, 5))), ago=30); now = self.look(); self.assertEqual((now['items'], now['held']), ({'ev-1': 5, 'ev-2': 2}, 2))                                    # a better medal is as well
        P._last.clear(); self.assertEqual(self.look()['held'], 2); self.g.put(TP.save(events=((2001, 0), (2002, 0), (2003, 0)), routes=()), ago=20); now = self.look()
        self.assertEqual((now['items'], now['again'], now['paused']), ({}, '', None)); self.assertEqual(self.told, [1])                                                                             # and then a new game after all
        self.g.put(TP.save(), ago=10); self.assertEqual(self.look()['items'], {'ev-1': 4, 'ev-3': 5, 'route-1': 1})

    def test_the_owner_says_so(self):
        self.g.put(TP.save(), ago=50); self.assertEqual(self.look()['again'], 'same'); P.count_them(1); now = self.look(); self.assertEqual((now['items'], now['again'], now['paused']), ({'ev-1': 4, 'ev-3': 5, 'route-1': 1}, '', None))

    def test_twice_and_off_and_on(self):
        P.start_again(1, self.m); self.assertEqual(P.again_of(1)['old'], {'ev-1': 4, 'ev-3': 5, 'route-1': 1}); self.assertEqual(self.look()['items'], {})
        P.turn_off(1); P.turn_on(1, self.m, str(self.g.exe)); self.assertEqual(self.look()['again'], 'waiting')
        self.assertFalse([r for r in P.check(self.m, str(self.g.root), P.again_of(1)['at']) if r['value']]); self.assertTrue([r for r in P.check(self.m, str(self.g.root)) if r['value']])      # turning it on shows nothing as done either
        P.put_again(1, None); self.assertEqual(len(self.look()['items']), 3)

    def test_not_on_yet(self):
        P.turn_off(1); P.put_again(1, None); P.start_again(1, self.m); self.assertIsNone(P.again_of(1)['old']); P.turn_on(1, self.m, str(self.g.exe)); self.assertEqual(self.look()['items'], {})
        self.backdate(100); self.g.put(TP.save(), ago=50); self.assertEqual(len(self.look()['items']), 3)                                                                                   # nothing to tell it apart by, so it's believed

    def test_many_files_and_names_of_files(self):
        docs = Path(self.g.temp.name) / 'docs/Paper'; docs.mkdir(parents=True); real = P.place; P.place = lambda n: docs.parent; self.addCleanup(setattr, P, 'place', real)
        def put(name, text, ago): f = docs / name; f.write_text(text); os.utime(f, (time.time() - ago,) * 2)
        for kind, extra, raw in (('files', {}, lambda n: 'x'), ('lines', {'all': True}, lambda n: f'lvl-{n}')):
            for f in docs.iterdir(): f.unlink()
            m = P.explain({'version': 2, 'game': 'Paper', 'sources': [{'in': 'documents', 'file': 'Paper/*.sav', 'format': kind, **extra, 'items': {f'l{n}': ['line', f'lvl-{n}'] for n in range(1, 7)}, 'read': {'line': {}}}]}); m['mark'] = kind
            for n in range(1, 6): put(f'lvl-{n}.sav', raw(n), 5000 - n)
            P.turn_on(2, m, 'none needed'); self.assertEqual(len(P.look(2, m)['items']), 5, kind); P.start_again(2, m); self.assertEqual(P.look(2, m)['items'], {}, kind)
            v = P.saved(); v['again']['2']['at'] = time.time() - 100; P.write(v); P._last.clear(); self.assertEqual(P.look(2, m)['again'], 'waiting', kind)
            put('lvl-1.sav', raw(1), 50); now = P.look(2, m); self.assertEqual((now['items'], now['again']), ({'l1': 1}, ''), kind); put('lvl-6.sav', raw(6), 20); self.assertEqual(P.look(2, m)['items'], {'l1': 1, 'l6': 1}, kind); P.turn_off(2); P.put_again(2, None)


class Learning(TL.Playing):
    """What was learnt stays, and the jump back to the beginning teaches it nothing."""
    def round(self, seed, how):
        """Twelve things ticked in one game and ten more after it. how: the same game goes on, a new one was started, or the old one saved a few more times first. (wrong ones, known before, still known)"""
        for x in self.docs.rglob('*.dat'): x.unlink()
        N.forget(1); self.now = time.time() - 40 * 3600; order = list(range(TL.Game.MISSIONS)); random.Random(seed).shuffle(order); g = TL.Game(seed); self.begin(g.raw())
        def through(g, some):
            for m in some: g.play(); self.save(g.raw()); g.play(); g.done.add(m); self.save(g.raw()); self.tick(f'm-{m}', f'Mission {m}')
        through(g, order[:12]); before = {t['tick'] for t in N.notes(1)['ticks'] if t['clear']}
        if how != 'goes on':
            N.ticked(1, [('odd', 'Ticked just before starting again', self.now + 30)]); N.again(1, how == 'saved first')
            if how == 'saved first':
                for _ in range(2): g.play(); self.save(g.raw())
            new = TL.Game(seed + 50); new.rock, new.world = g.rock, g.world; g = new; g.play(); self.save(g.raw(), wait=900); N.arrived(1)
        through(g, order[20:30]); raw = self.file.read_bytes(); got = N.notes(1)['ticks']; odd = next((t for t in got if t['tick'] == 'odd'), None); self.assertFalse(odd and (odd['clear'] or odd['places']))
        clear = {t['tick']: t['places'][0]['at'] for t in got if t['clear']}; return sum(at != g.spot(raw, b'MISN', int(k[2:])) for k, at in clear.items()), len(before), len(before & set(clear))

    def test_a_second_playthrough(self):
        total = {}
        for how in ('goes on', 'new', 'saved first'):
            rows = [self.round(seed, how) for seed in (1, 2, 3, 5)]; total[how] = [sum(r[n] for r in rows) for n in range(3)]
        for how in ('new', 'saved first'): self.assertLessEqual(total[how][0], total['goes on'][0], total); self.assertGreater(total[how][2], .85 * total[how][1], total)
del TL.Playing  # its own tests run in their own file
for _name in [n for n in dir(Learning) if n.startswith('test_') and n != 'test_a_second_playthrough']: setattr(Learning, _name, None)


def score(ids, total=10): return {'mode': 'game', 'core': {'done': len(ids), 'total': total}, 'optional': None, 'episodes': None, 'core_pct': 10 * len(ids), 'gamerscore': {'earned': 10 * len(ids), 'total': 10 * total}, 'achievements': [{'id': i, 'title': i, 'points': 10} for i in ids]}


class ByHand(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.d = T.Dashboard('Ann')
    @classmethod
    def tearDownClass(cls): cls.d.close()

    def item(self, i): return next(x for x in self.d.api('/items')['items'] if x['id'] == i)
    def page(self, i): return self.d.raw(f'/walkthrough/{i}')[0].decode()
    def ticks(self, i): return json.loads(base64.b64decode(re.search(r"atob\('([^']*)'\)", self.d.raw(re.search(r'src="(/walkthrough-files/[^"]+)"', self.page(i)).group(1))[0].decode()).group(1)))

    def test_and_back(self):
        d = self.d; i = d.add('Paper Comets', status='Completed', completed_date='2026-05-01', notes='Lovely', rating='4'); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(b'<!DOCTYPE html><html><head></head><body>x</body></html>').decode()})
        send = lambda ids, **k: d.api(f'/items/{i}/guide-progress', {'storage': {'mine': json.dumps(ids)}, 'progress': score(ids), **k}); send(['a']); send(['a', 'b', 'c'])
        self.assertIn('stringify({start:0,', self.page(i)); told = d.api(f'/items/{i}/again'); self.assertEqual((told['many'], told['score'], told['site'], told['save'], told['before']), (3, 30, '', '', None)); entry = self.item(i); had = d.api('/achievements')
        now = d.api(f'/items/{i}/again', {'do': 'start'}); self.assertEqual((now['many'], now['before']['many'], now['before']['score']), (0, 3, 30)); self.assertEqual(self.ticks(i), {})
        self.assertEqual((self.item(i)['guide_progress'], self.item(i)['attrs'], self.item(i)['walkthrough_file']), (None, entry['attrs'], True)); self.assertEqual(d.api('/achievements')['achievements'], [])
        # A page that was open all along still has the old ticks, and may not bring them back.
        code, why = d.fails(f'/items/{i}/guide-progress', {'storage': {'mine': '["a","b","c"]'}, 'progress': score(['a', 'b', 'c'])}); self.assertEqual(code, 409); self.assertIn('started again', why); self.assertEqual(self.ticks(i), {})
        self.assertIn('stringify({start:1,', self.page(i)); send(['b'], start=1); self.assertEqual([a['achievement'] for a in d.api('/achievements')['achievements']], ['b']); self.assertNotEqual(d.api('/achievements')['achievements'][0]['date'], next(a for a in had['achievements'] if a['achievement'] == 'b')['date'])
        # Back to what it was, dates and all, and then forward again.
        d.api(f'/items/{i}/again', {'do': 'back'}); self.assertEqual(d.api('/achievements')['achievements'], had['achievements']); self.assertEqual(self.ticks(i), {'mine': '["a", "b", "c"]'}); self.assertEqual(self.item(i)['guide_progress'], entry['guide_progress'])
        self.assertEqual(d.fails(f'/items/{i}/guide-progress', {'storage': {}, 'progress': None, 'start': 1})[0], 409); d.api(f'/items/{i}/again', {'do': 'back'}); self.assertEqual(self.ticks(i), {'mine': '["b"]'})
        # It's in the backup, and gone with the entry.
        d.api(f'/items/{i}', method='DELETE'); j = d.add('Other'); self.assertEqual(d.fails(f'/items/{j}/again')[0], 404); self.assertEqual(d.fails(f'/items/{i}/again', {'do': 'start'})[0], 404)

    def test_nothing_to_go_back_to(self):
        d = self.d; i = d.add('Iron Orchard'); d.guide(i, []); self.assertIn('nothing to go back to', d.fails(f'/items/{i}/again', {'do': 'back'})[1]); self.assertEqual(d.fails(f'/items/{i}/again', {'do': 'dance'})[0], 400); d.csrf, was = 'no', d.csrf; self.assertEqual(d.fails(f'/items/{i}/again', {'do': 'start'})[0], 403); d.csrf = was

    def test_a_new_file_from_zero_and_the_big_wipe(self):
        d = self.d; i = d.add('Salt Road'); d.guide(i, [('One', 5)]); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(b'<!DOCTYPE html><html><body>new</body></html>').decode(), 'reset': True})
        self.assertEqual((self.item(i)['guide_progress'], d.api(f'/items/{i}/again')['before']['many']), (None, 1)); self.assertIn('stringify({start:1,', self.page(i))
        d.api('/achievements/reset', {'confirmation': 'WIPE', 'password': T.PASSWORD}); self.assertIn('stringify({start:2,', self.page(i)); self.assertIsNone(d.api(f'/items/{i}/again')['before'])


class FromASave(unittest.TestCase):
    def test_all(self):
        g = TP.Folder(); self.addCleanup(g.temp.cleanup); pick = Path(g.temp.name) / 'pick.txt'; pick.write_text(str(g.exe)); real = T.APP; run = Path(g.temp.name) / 'run.py'
        run.write_text(f'import runpy,sys\nsys.path.insert(0,{str(real.parent)!r})\nimport launcher\nlauncher.Launcher.ask_program=lambda self,caption,programs=True:open({str(pick)!r}).read() or None\nrunpy.run_path({str(real)!r},run_name="__main__")\n')
        T.APP = run; d = T.Dashboard('Ann'); T.APP = real; self.addCleanup(d.close); i = d.add('Paper Racers'); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(TP.page()).decode()}); at = f'/items/{i}/play'
        d.api(at, {'do': 'choose'}); d.api(f'/items/{i}/guide-progress', {'storage': {'x': '1'}, 'progress': score(['ev-1', 'ev-3', 'route-1']), 'play': True}); self.assertEqual(d.api(f'/items/{i}/again')['save'], 'on')
        d.api(at, {'do': 'did', 'before': {'x': '{}'}, 'after': {'x': '{"done":{"ev-1":1}}'}}); self.assertTrue(d.api(at)['undo'])
        d.api(f'/items/{i}/again', {'do': 'start'}); now = d.api(at); self.assertEqual((now['on'], now['again'], now['items'], now['problem'], now['paused'], now['undo'], now['first']), (True, 'waiting', {}, '', None, None, False))
        time.sleep(3); g.put(TP.save(events=((2001, 0), (2002, 1), (2003, 0)), routes=()), ago=1.5); now = d.api(at); self.assertEqual((now['items'], now['again']), ({'ev-2': 1}, ''))
        d.api(f'/items/{i}/guide-progress', {'storage': {}, 'progress': score(['ev-2']), 'play': True, 'start': 1}); self.assertTrue(d.api('/achievements')['achievements'][0]['date'])     # done just now, so there's a date
        d.api(f'/items/{i}/again', {'do': 'back'}); self.assertEqual(self.many(d, i), 3); self.assertEqual(d.api(at)['again'], '')
        self.assertNotIn('Secret Place', json.dumps(d.api(f'/items/{i}/again')))
    def many(self, d, i): return len(next(x for x in d.api('/items')['items'] if x['id'] == i)['guide_progress']['achievements'])


class FromSteam(unittest.TestCase):
    def test_all(self):
        server = S.fake(); self.addCleanup(server.shutdown); day = int(time.time()) - 40 * 86400; S.FakeSteam.have = {'ACH_START': day, 'ACH_LAMP': day + 50}; S.FakeSteam.playing = 0; d = T.Dashboard('Ann'); self.addCleanup(d.close); jar = d.open_
        (d.data / 'steam.json').write_text('{}'); s = S.SteamTest; s.server, s.d = server, d; s('test_b_signing_in').test_b_signing_in()
        # Two of Steam's, and one of its own.
        rows = S.ROWS[:2]; text = S.tracker(rows).replace('"achievements": [', '"count": 3, "total": 1000, "achievements": [', 1); i = d.add('The Long Lamp'); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(text.encode()).decode()})
        item = lambda: next(x for x in d.api('/items')['items'] if x['id'] == i); have = lambda: sorted(a['id'] for a in (item()['guide_progress'] or {}).get('achievements') or []); two = ['lamp-ach-0001', 'lamp-ach-0002']; S.until(lambda: have() == two)
        d.api(f'/items/{i}/guide-progress', {'storage': {}, 'progress': score([*two, 'own'])}); told = d.api(f'/items/{i}/again'); self.assertEqual((told['many'], told['theirs'], told['held'], told['site'], told['live'], told['only']), (3, 2, 2, 'Steam', True, False))
        # Keeping Steam's: only its own one goes, and Steam's keep their dates.
        d.api(f'/items/{i}/again', {'do': 'start', 'site': 'keep'}); self.assertEqual(have(), two); self.assertEqual({a['date'][:10] for a in d.api('/achievements')['achievements']}, {time.strftime('%Y-%m-%d', time.gmtime(day))}); self.assertEqual(len(d.api(f'/items/{i}/steam')['unlocked']), 2)
        # Starting those again too: they stay away, however often Steam is asked and whatever a page says.
        d.api(f'/items/{i}/again', {'do': 'start', 'site': 'wipe'}); self.assertEqual(have(), []); d.api('/steam/check', {}); time.sleep(7); self.assertEqual(have(), []); self.assertEqual(d.api(f'/items/{i}/steam')['unlocked'], [])
        d.api(f'/items/{i}/guide-progress', {'storage': {}, 'progress': score([]), 'start': 2}); self.assertEqual(have(), []); self.assertEqual(d.api('/steam/news?after=0')['news'], [])
        # Reset over there, and earned again: it ticks with its new date, and it's news.
        S.FakeSteam.have = {}; d.api('/steam/check', {}); time.sleep(6); S.FakeSteam.have = {'ACH_LAMP': int(time.time()) + 1}; d.api('/steam/check', {}); S.until(lambda: have() == ['lamp-ach-0002'], 20); self.assertEqual([n['id'] for n in d.api('/steam/news?after=0')['news']], ['lamp-ach-0002'])
        d.api(f'/items/{i}/again', {'do': 'back'}); self.assertEqual(have(), two)


class FromRetro(unittest.TestCase):
    """The site can take unlocks back itself. Until it does, the old ones stay away; afterwards each ticks again when it's earned."""
    def test_all(self):
        got = {'11': '2025-03-01 10:00:00', '12': '2025-03-02 10:00:00'}; real = R.do_GET
        def answer(h):
            if 'UserProfile' in h.path: raw = b'{"User": "annie", "ULID": "01ANNIE"}'; h.send_response(200); h.send_header('Content-Length', str(len(raw))); h.end_headers(); h.wfile.write(raw)
            elif 'UserProgress' in h.path or 'RecentAchievements' in h.path:
                rows = [{'GameID': 5}] if 'Recent' in h.path else {'Title': 'Lantern Quest II', 'Achievements': {i: {'ID': int(i), 'Title': 'x', **({'DateEarned': got[i]} if i in got else {})} for i in ('11', '12', '13')}}
                raw = json.dumps(rows).encode(); h.send_response(200); h.send_header('Content-Length', str(len(raw))); h.end_headers(); h.wfile.write(raw)
            else: real(h)
        kind = type('Retro', (R,), {'do_GET': answer}); server = ThreadingHTTPServer(('127.0.0.1', 0), kind); threading.Thread(target=server.serve_forever, daemon=True).start(); self.addCleanup(server.shutdown)
        os.environ['MEDIA_RETRO_TEST'] = f'http://127.0.0.1:{server.server_port}'; self.addCleanup(os.environ.pop, 'MEDIA_RETRO_TEST'); d = T.Dashboard('Ann'); self.addCleanup(d.close); d.api('/build/retro/key', {'key': 'goodRetroKey1234567890', 'user': 'annie'})
        block = json.dumps({'game': 5, 'achievements': [{'api': a, 'id': f'q-{a}', 'title': f'Thing {a}', 'points': 100} for a in ('11', '12', '13')]}); i = d.add('Lantern Quest II'); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(f'<!DOCTYPE html><html><head></head><body><script type="application/json" id="retro-achievements" data-guide>{block}</script></body></html>'.encode()).decode()})
        have = lambda: sorted(a['id'] for a in (next(x for x in d.api('/items')['items'] if x['id'] == i)['guide_progress'] or {}).get('achievements') or []); S.until(lambda: have() == ['q-11', 'q-12'], 20); told = d.api(f'/items/{i}/again'); self.assertEqual((told['site'], told['theirs'], told['only'], told['live']), ('RetroAchievements', 2, True, True))
        d.api(f'/items/{i}/again', {'do': 'start', 'site': 'wipe'}); self.assertEqual(have(), []); time.sleep(5); self.assertEqual(have(), [])
        got.clear(); got['12'] = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(time.time() + 2)); d.raw(f'/walkthrough/{i}'); S.until(lambda: have() == ['q-12'], 20)


class Shows(unittest.TestCase):
    def test_a_second_time(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), E.FakeTV); threading.Thread(target=server.serve_forever, daemon=True).start(); self.addCleanup(server.shutdown)
        os.environ.update(MEDIA_TV_TEST=f'http://127.0.0.1:{server.server_address[1]}', MEDIA_STEAM_PAUSE='0.01'); d = T.Dashboard('Jess'); self.addCleanup(d.close)
        for k in ('MEDIA_TV_TEST', 'MEDIA_STEAM_PAUSE'): del os.environ[k]
        i = d.add('Harbour Lights', type='shows', status='Completed'); d.api('/episodes/save', {'id': '7', 'seasons': 'all', 'item': i}); d.api('/episodes/tick', {'item': i, 'all': True}); item = lambda: next(x for x in d.api('/items')['items'] if x['id'] == i); done = item()['guide_progress']['episodes']['done']; self.assertGreater(done, 0); self.assertEqual(d.api(f'/items/{i}/again')['many'], done)
        d.api(f'/items/{i}/again', {'do': 'start'}); self.assertEqual((item()['guide_progress']['episodes']['done'], item()['attrs']['status']), (0, 'Completed')); d.api(f'/items/{i}/again', {'do': 'back'}); self.assertEqual(item()['guide_progress']['episodes']['done'], done)


if __name__ == '__main__': unittest.main(verbosity=2)
