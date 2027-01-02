#!/usr/bin/env python3
"""One save map for each game: facts, clues, two maps in one, and guides that share it. Run: python tests/test_maps.py"""
import base64, copy, json, os, random, re, struct, sys, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'dashboard')]


class FakeGitHub(BaseHTTPRequestHandler):
    asked, files = [], {}
    def log_message(self, *_): pass
    def do_GET(self):
        me = type(self); me.asked.append(self.path); raw = me.files.get(self.path.split('?')[0]); self.send_response(200 if raw is not None else 404); self.send_header('Content-Length', str(len(raw or b''))); self.end_headers(); self.wfile.write(raw or b'')


SERVER = ThreadingHTTPServer(('127.0.0.1', 0), FakeGitHub); threading.Thread(target=SERVER.serve_forever, daemon=True).start(); os.environ['MEDIA_READY_TEST'] = f'http://127.0.0.1:{SERVER.server_port}'
import gamemap as G, mapping as M, noai, playsync as P, savekit as K
import test_dashboard as T, test_learn as Learn, test_play as Play

HOME = '/TomWhite95/YourMediaDashboard/main/maps/'
READ = {'after': 'MISN', 'at': 8, 'step': 8, 'size': 1, 'values': [1, 1]}
SOURCE = {'in': 'documents', 'file': 'Paper Comets/save.dat', 'format': 'bytes'}


def chart(which, name='Mission {}', code='m-{}', read=READ, **more): return {'version': 2, 'game': 'Paper Comets', 'sources': [{**SOURCE, 'read': {'mission': read}, 'items': {code.format(m): ['mission', m] for m in which}}], 'names': {code.format(m): name.format(m) for m in which}, **more}
def game_map(which, name='The comet number {}', **more): return G.check({**G.blank('Paper Comets'), 'sources': [{**SOURCE, 'read': {'mission': READ}}], 'facts': {f'story/comet-{m}': {'name': name.format(m), 'kind': 'story', 'places': [[0, 'mission', m]], 'sure': 'you'} for m in which}, **more})
def said(raw_map, save):
    """{achievement: value} for one save."""
    m = P.explain(raw_map); got = {}
    for s in m['sources']:
        for i, v in P.read(save, s)[0].items(): got[i] = max(v, got.get(i, 0))
    return P.apply(m, got, {})[0]


class Maps(unittest.TestCase):
    def setUp(self): self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); G.FOLDER = Path(self.temp.name) / 'play-maps'; self.g = Learn.Game(); self.g.done = {1, 3}

    def test_two_different_guides_from_one_map(self):
        m = game_map(range(1, 7)); m['facts']['number/gold'] = {'name': 'Gold earned', 'kind': 'number', 'places': [[0, 'gold', 0]], 'sure': 'you'}; m['sources'][0]['read']['gold'] = {'after': 'STAT', 'at': 4, 'size': 4, 'values': [1, 10 ** 9]}; m = G.check(m); G.save(m)
        one = G.block(m, {'a-1': 'story/comet-1', 'a-2': {'all': ['story/comet-1', 'story/comet-2']}, 'a-3': {'fact': 'number/gold', 'least': 50}}, {'a-1': 'Cold Start'})
        two = G.block(m, {'zz-first': {'any': ['story/comet-2', 'story/comet-3']}, 'zz-two': {'some': ['story/comet-1', 'story/comet-3', 'story/comet-5'], 'least': 2}, 'zz-rich': {'fact': 'number/gold', 'least': 51}}, {})
        self.assertEqual(said(one, self.g.raw()), {'a-1': 1, 'a-3': 1}); self.assertEqual(said(two, self.g.raw()), {'zz-first': 1, 'zz-two': 1})
        self.g.done.add(2); self.g.gold = 51; self.assertEqual(said(one, self.g.raw()), {'a-1': 1, 'a-2': 1, 'a-3': 1}); self.assertEqual(said(two, self.g.raw()), {'zz-first': 1, 'zz-two': 1, 'zz-rich': 1})
        self.assertEqual(set(one['facts']), {'story/comet-1', 'story/comet-2', 'number/gold'})  # only its own copy of what it uses
        for wrong in ('story/nothing', {'fact': 'number/gold', 'least': 0}, {'some': ['story/comet-1'], 'least': 2}, {'all': []}, {'all': ['story/comet-1'], 'run': 'x'}, 7):
            with self.assertRaises(P.Bad): P.explain({**one, 'links': {'a': wrong}})

    def test_a_map_is_checked_as_strictly_as_ever(self):
        good = game_map((1, 2)); self.assertEqual(G.check(json.loads(json.dumps(good))), good)
        for change in (lambda m: m['sources'][0].update(file='../other/save.dat'), lambda m: m['sources'][0].update(run='calc.exe'), lambda m: m['facts'].update({'Story/X Y': {'name': 'x'}}), lambda m: m['facts']['story/comet-1'].update(places=[[4, 'mission', 1]]), lambda m: m['facts']['story/comet-1'].update(places=[[0, 'other', 1]]),
                       lambda m: m['sources'][0]['read']['mission'].update(size=99), lambda m: m.update(format='guide'), lambda m: m.update(v=2), lambda m: m['facts'].update({'side/x': {'name': '<b></b>'}}), lambda m: m['sources'][0].update({'in': 'windows'})):
            bad = copy.deepcopy(good); change(bad)
            try: out = G.check(bad)
            except ValueError: continue
            self.assertNotIn('calc.exe', json.dumps(out)); self.assertIn('run', bad['sources'][0])  # what isn't known never gets in
        sly = copy.deepcopy(good); sly['facts']['story/comet-9'] = {'name': 'Nine', 'kind': 'story', 'maybe': [{'places': [[0, 'mission', 'x']], 'why': [{'by': 'hand', 'of': 'x'}]}]}; self.assertNotIn('maybe', G.check(sly)['facts']['story/comet-9'])  # guesses are held to the same rules

    def test_any_of_several_places_will_do(self):
        raw = chart((1,)); raw['sources'].append({**SOURCE, 'read': {'other': {**READ, 'at': 16}}, 'items': {'m-1': ['other', 7]}}); m, links = G.from_guide(raw); self.assertEqual(len(m['sources']), 1); f = m['facts'][links['m-1']]; self.assertEqual(len(f['places']), 2); full = G.block(m, links, {})
        self.assertEqual(said(full, self.g.raw()), {'m-1': 1}); self.g.done = {8}; self.assertEqual(said(full, self.g.raw()), {'m-1': 1}); self.g.done = {2}; self.assertEqual(said(full, self.g.raw()), {})

    def test_out_of_a_guide(self):
        raw = chart((1, 2)); raw['sources'][0]['read'].update(few={'after': 'STAT', 'at': 4, 'size': 4, 'values': [5, 10 ** 6]}, many={'after': 'STAT', 'at': 4, 'size': 4, 'values': [60, 10 ** 6]}); raw['sources'][0]['items'].update({'m-ach-7': ['mission', 1], 'gold-5': ['few', 0], 'gold-60': ['many', 0]}); raw['names'].update({'m-ach-7': 'Up and Away', 'gold-5': 'Pocket Money - Earn 5 gold', 'gold-60': 'Rich - Earn 60 gold'})
        m, links = G.from_guide(raw); self.assertEqual(len(m['facts']), 3); self.assertEqual(links['m-1'], links['m-ach-7']); self.assertEqual(m['facts'][links['m-1']]['also'], ['Up and Away'])
        self.assertEqual((links['gold-5']['least'], links['gold-60']['least']), (5, 60)); self.assertEqual(links['gold-5']['fact'], links['gold-60']['fact']); full = G.block(m, links, raw['names'])
        self.assertEqual(set(said(raw, self.g.raw())), set(said(full, self.g.raw()))); self.assertEqual(set(said(full, self.g.raw())), {'m-1', 'm-ach-7', 'gold-5'})

    def test_every_guide_that_is_shared_reads_the_same_afterwards(self):
        for file in [*(ROOT / 'guides').glob('*.html'), ROOT / 'dashboard/samples/shadow-of-mordor-tracker.html']:
            text = P.slot(file.read_bytes())
            if not text: continue
            raw = json.loads(text); m, links = G.from_guide(raw); full = G.block(m, links, {}); self.assertEqual(set(P.covers(P.explain(full))), set(P.covers(P.explain(raw))), file.name)

    def test_joining(self):
        a, b = game_map((1, 2, 3)), game_map((2, 3, 4)); b['by'] = ['Ben']; a['by'] = ['Ann']; m, told = G.join(a, b); self.assertEqual((told['surer'], told['new'], told['argue'], len(m['facts']), m['by']), (2, 1, 0, 4, ['Ann', 'Ben']))
        a['facts']['side/tower'] = {'name': 'The lonely tower', 'kind': 'side', 'places': []}; c = G.check({**game_map(()), 'sources': [{**SOURCE, 'read': {'t': {**READ, 'after': 'TOWR'}}}], 'facts': {'side/lonely': {'name': 'Lonely tower restored', 'kind': 'side', 'places': [[0, 't', 4]]}}})
        m, told = G.join(a, c); self.assertEqual((told['placed'], len(m['facts'])), (1, 4)); self.assertTrue(m['facts']['side/tower']['places'])  # its name came from the other one, and the ID stays
        # The same thing in two places: both are kept, neither ticks, until the save says which.
        d = game_map((1, 2, 3)); d['facts']['story/comet-3']['places'] = [[0, 'mission', 9]]; m, told = G.join(a, G.check(d)); f = m['facts']['story/comet-3']; self.assertEqual((told['argue'], f['places'], len(f['argue'])), (1, [], 2)); raw = self.g.raw(); raws = {G.where_of(SOURCE): raw}
        self.assertEqual([M.says(m, x, raws) for x in f['argue']], [1, 0]); m = G.check(G.settle(m, 'story/comet-3', 0)); self.assertEqual(said(G.block(m, {'x': 'story/comet-3'}, {}), raw), {'x': 1})
        # One place that means two different things.
        e = game_map((1,), 'The {} golden lantern'); m, told = G.join(game_map((1,), 'Harbour {} rescued'), e); self.assertEqual(told['argue'], 1); self.assertEqual(G.mapped(m), 0)
        with self.assertRaises(ValueError): G.join(a, G.check({**b, 'game': 'Salt'}))

    def test_a_safe_name_and_a_real_one(self):
        m, told = G.join(game_map((1, 2), 'Story mission {}'), G.check({**game_map((1,)), 'facts': {'story/the-slaver': {'name': 'The Slaver', 'kind': 'story', 'places': [[0, 'mission', 1]]}}})); f = m['facts']['story/comet-1']; self.assertEqual((f['name'], f['safe'], told['named']), ('The Slaver', 'Story mission 1', 1))

    def test_the_same_place_said_in_two_ways(self):
        raw = self.g.raw(); at = raw.index(b'MISN') + 8 + 8 + 4; other = G.check({**game_map(()), 'sources': [{**SOURCE, 'read': {'x': {'after': 'MISN', 'at': 16, 'size': 1, 'values': [1, 255]}}}], 'facts': {'story/comet-1': {'name': 'The comet number 1', 'kind': 'story', 'places': [[0, 'x', 0]]}}})
        self.assertEqual(raw[at], 1); self.assertEqual(G.join(game_map((1,)), other, {G.where_of(SOURCE): raw})[1]['surer'], 1); self.assertEqual(G.join(game_map((1,)), other)[1]['argue'], 1)

    def test_ids_are_for_good(self):
        m = G.save(game_map((1, 2))); _, told = M.bring('Paper Comets', '```json\n' + json.dumps({'format': 'save-map', 'v': 1, 'game': 'Paper Comets', 'facts': {'story/comet-1': {'name': 'The First Comet', 'safe': 'Story 1', 'kind': 'story'}, 'side/new': {'name': 'A kite', 'kind': 'side'}}}) + '\n```')
        m = G.load('Paper Comets™ (2019)'); self.assertEqual((m['facts']['story/comet-1']['name'], m['facts']['story/comet-1']['safe'], told['renamed'], len(m['facts']), G.mapped(m)), ('The First Comet', 'Story 1', 1, 3, 2)); self.assertEqual(G.new_id(m, 'side', 'New'), 'side/new-2')
        for text in ('', 'no', '{"format":', json.dumps({'format': 'save-map', 'v': 1, 'game': 'Salt', 'facts': {}}), '{"a":' * 5000):
            with self.assertRaises(ValueError): M.bring('Paper Comets', text)

    def test_nothing_private_is_shared(self):
        m = game_map((1, 2)); m['facts']['story/comet-2'].update(places=[], maybe=[{'places': [[0, 'mission', 2]], 'why': [{'by': 'steam', 'at': 1700000000, 'of': 'Lamplighter'}]}]); G.save(m); out = M.share('Paper Comets', 'Ann', 'partly', 'GOG', 'v1.2'); got = json.loads(out['text'])
        self.assertNotIn('1700000000', out['text']); self.assertNotIn('maybe', out['text']); self.assertEqual((got['by'], got['store'], got['build'], got['tested'], out['mapped']), (['Ann'], 'GOG', 'v1.2', 'partly', 1)); self.assertIn('issues/new?template=share-a-map.yml', out['url'])
        m['facts']['story/comet-1']['name'] = 'Ask ann@example.org'; G.save(m)
        with self.assertRaises(ValueError): M.share('Paper Comets')


class NamesInTheSave(unittest.TestCase):
    def test_what_is_worth_asking_about(self):
        say = lambda *at: M.words({'say': json.dumps(at)}); self.assertEqual(say('text', 'H2Da S4'), ''); self.assertEqual(say('text', 'QuestHarbourDone'), 'Quest Harbour Done'); self.assertEqual(say('levels', {'id': 'oldMill'}, 'done'), 'levels › old Mill › done'); self.assertEqual(say('x', 3), '')

    def test_a_name_is_a_clue_and_a_finished_save_another(self):
        m = G.check({**G.blank('Salt'), 'facts': {'side/a': {'name': 'Finish Harbour Lights', 'kind': 'side'}, 'side/b': {'name': 'Finish The Old Mill', 'kind': 'side'}}}); files = [{'in': 'documents', 'file': 'Salt/save.json', 'format': 'json'}]
        spot = lambda *at: {'file': 0, 'say': json.dumps(at), 'was': 'False', 'now': 'True', 'times': 1, 'mapped': False}; got = {'ticks': [], 'unknown': [spot('levels', 'harbour_lights', 'done'), spot('options', 'seen_intro'), {**spot('levels', 'oldMill', 'time'), 'times': 3}]}
        self.assertEqual(G.clues(m, got, files), []); m = G.check(m); self.assertEqual([len(f.get('maybe', [])) for f in m['facts'].values()], [1, 0]); self.assertFalse(G.mapped(m)); w = copy.deepcopy(m); self.assertEqual(G.finished(m, {('side/a', 0): True}), (['side/a'], 0)); self.assertEqual(G.mapped(m), 1)
        self.assertEqual(G.finished(w, {('side/a', 0): False}), ([], 1)); self.assertEqual((G.mapped(w), 'maybe' in w['facts']['side/a']), (0, False)); self.assertEqual(G.clues(w, got, files), []); self.assertNotIn('maybe', w['facts']['side/a'])  # said to be wrong once, never suggested again


class TheOnesWeShare(unittest.TestCase):
    def test_they_are_sound_and_the_list_is_up_to_date(self):
        sys.path.insert(0, str(ROOT / 'tools')); import maps as tool
        for path, (m, ok) in tool.everything().items():
            self.assertTrue(ok, path.name); self.assertTrue(m['by']); self.assertTrue(G.mapped(m)); self.assertFalse([f['name'] for f in m['facts'].values() if f.get('rough')], path.name)
            for i, f in m['facts'].items(): P.explain(G.block(m, {'x': i}, {})) if f['places'] else None
        for name, now in (('list.json', tool.text()), ('README.md', tool.page())): self.assertEqual((ROOT / 'maps' / name).read_text(encoding='utf-8'), now, 'Run python tools/maps.py')


class Clues(Learn.Playing):
    """Just playing: names without a single question."""
    def test_a_whole_playthrough(self):
        G.FOLDER = self.base / 'data/play-maps'; g = Learn.Game(5); self.begin(g.raw()); order = list(range(80)); random.Random(5).shuffle(order); told, m = [], G.blank('Paper Comets')
        for n in range(80):
            g.play()
            if n % 4 == 1: q = order[len(told)]; told.append(q); g.done.add(q); self.save(g.raw()); self.tick(f'm-{q}', f'Star chart {q}', by='steam' if n % 3 else 'hand')
            else: self.save(g.raw())
            if n % 10 == 7: self.tick(f'x-{n}', f'Funny business {n}', by='steam')  # something the save doesn't know at all
            if n in (30, 79):
                token = Learn.N.to_token(1); files = [K.source(f) for f in K.get(token)['files']]; raw = self.file.read_bytes(); G.clues(m, Learn.N.notes(1), files, raws={G.where_of(files[0]): raw}); m = G.check(m)
        placed = G.ticks(m); right = 0
        for i, f in placed.items():
            self.assertTrue(f['name'].startswith('Star chart'), f['name']); src = P.explain(G.as_reader(m, {'x': f['places']}))['sources'][0]; self.assertEqual([at for _, _, at, _ in P.spots(raw, src)], [8 * g.spot(raw, b'MISN', int(f['name'].split()[-1]))]); right += 1
        self.assertGreaterEqual(right, 14)
        # What happened without a tick: in a list with names, it's asked about, and only in the mapping way.
        got = Learn.N.notes(1); g.play(); new = next(x for x in range(80) if x not in g.done); g.done.add(new); self.save(g.raw()); got = Learn.N.notes(1); rows = M.questions(m, got, files, {'asked': self.now - 100}, {}); self.assertTrue(rows); spot = g.spot(self.file.read_bytes(), b'MISN', new); mine = [q for q in rows if q['place'].get('at') == spot]; self.assertTrue(mine)
        i = G.name_it(m, mine[0]['place'], files, '', f'Star chart {new}', 'side'); self.assertEqual(M.says(m, m['facts'][i]['places'], {G.where_of(files[0]): self.file.read_bytes()}), 1); g.done.discard(new); self.assertEqual(M.says(m, m['facts'][i]['places'], {G.where_of(files[0]): g.raw()}), 0)
    test_what_the_ai_gets = test_saves_with_names = test_room_is_limited_and_notes_stay = test_unticking_and_late_news = test_another_game_and_a_new_shape = test_a_save_that_is_locked_anew_each_time = test_only_reads_rests_and_forgets = test_what_an_earlier_version_noted = None

    def test_one_clue_is_only_a_suggestion(self):
        m = game_map(()); m['sources'] = [{**SOURCE, 'read': {'mission': READ}}]; m['facts']['side/a'] = {'name': 'A', 'kind': 'side', 'places': []}; put = lambda n, *why: G.suggest(m, 'side/a', [[0, 'mission', n]], [{'by': b, 'at': 1, 'of': o} for b, o in why])
        self.assertFalse(put(3, ('hand', 'A'))); self.assertFalse(put(3, ('hand', 'A'))); self.assertFalse(m['facts']['side/a']['places']); self.assertFalse(put(4, ('row', '')))  # a second place: now it's open which
        self.assertFalse(put(3, ('row', ''))); G.answer(m, 'side/a', False, 1); self.assertFalse(put(4, ('hand', 'B'), ('row', '')))  # the owner said no to that one, for good
        self.assertTrue(put(3, ('steam', 'A2'))); self.assertEqual(m['facts']['side/a']['sure'], 'twice')


class InTheDashboard(unittest.TestCase):
    """Somebody who has never heard of a save map gets a guide in a style of their own that ticks itself."""
    @classmethod
    def setUpClass(cls):
        os.environ['MEDIA_LEARN_TEST'] = '1'; cls.temp = tempfile.TemporaryDirectory(); base = Path(cls.temp.name).resolve(); cls.docs = base / 'Docs'; (cls.docs / 'Paper Comets').mkdir(parents=True); cls.file = cls.docs / 'Paper Comets/save.dat'; cls.g = Learn.Game(); cls.g.done = {1, 2}; cls.write()
        real = T.APP; run = base / 'run.py'; run.write_text(f'import runpy,sys\nsys.path.insert(0,{str(real.parent)!r})\nimport pathlib,playsync\nold=playsync.place\nplaysync.place=lambda n:pathlib.Path({str(cls.docs)!r}) if n=="documents" else old(n)\nrunpy.run_path({str(real)!r},run_name="__main__")\n', encoding='utf-8')
        T.APP = run; cls.d = T.Dashboard('Ann'); cls.real = real; shared = game_map(range(1, 9), 'The {} comet'); shared.update(by=['Cleo'], store='Steam'); G.check(shared); cls.shared = shared
        FakeGitHub.files.update({HOME + 'list.json': json.dumps({'v': 1, 'maps': [{'id': 'paper-comets', 'game': 'Paper Comets', 'store': 'Steam', 'by': ['Cleo'], 'mapped': 8, 'facts': 8, 'rev': G.rev(shared)}, {'id': '../x', 'game': 'x', 'mapped': 1, 'facts': 1}]}).encode(), HOME + 'paper-comets.json': json.dumps(shared).encode()})

    @classmethod
    def tearDownClass(cls): cls.d.close(); T.APP = cls.real; cls.temp.cleanup(); os.environ.pop('MEDIA_LEARN_TEST')
    @classmethod
    def write(cls): cls.file.write_bytes(cls.g.raw()); t = time.time() - 3; os.utime(cls.file, (t, t))

    def test_a_without_ai(self):
        d = self.d; self.assertEqual(FakeGitHub.asked, []); self.assertIsNone(d.api('/maps/offer?game=Salt')['offer']); offer = d.api('/maps/offer?game=Paper%20Comets&platform=PC%20(GOG)')['offer']; self.assertEqual((offer['mapped'], offer['mine'], offer['by']), (8, False, ['Cleo'])); self.assertIn('Steam version', offer['note'])
        self.assertFalse([a for a in FakeGitHub.asked if 'paper-comets' in a])  # looking doesn't tell anybody which game it is
        rows = d.api('/build/map?game=Paper%20Comets')['rows']; self.assertEqual((len(rows), rows[0]['fact']), (8, 'story/comet-1'))
        for r in rows: r['title'] = 'My own ' + r['title']
        rows += d.api('/build/read', {'game': 'Paper Comets', 'what': 'list', 'text': 'Whistle - Whistle at the moon\nThe 3 comet - See it'})['rows']; made = d.api('/build/make', {'game': 'Paper Comets', 'type': 'completionist', 'voice': 'epic', 'rows': rows}); self.assertEqual((made['saved'], made['count']), (9, 10))
        i = d.add('Paper Comets'); d.api(f'/items/{i}/walkthrough', {'filename': made['file'], 'data': base64.b64encode(made['html'].encode()).decode()}); play = lambda **b: d.api(f'/items/{i}/play', b or None); type(self).i = i
        got = play(do='check')['matches']; self.assertEqual((len(got), sum(x['value'] for x in got)), (9, 2)); play(do='on', skip=[]); now = play(); self.assertEqual(len(now['items']), 2); self.assertTrue(all(x in made['html'] for x in now['items'])); self.assertEqual(now['better'], 0)
        self.g.done.add(5); self.write(); self.assertTrue(Learn.T_until(lambda: len(play()['items']) == 3)); again = d.api(f'/build/open/{i}'); self.assertEqual(sum(bool(r.get('fact')) for r in again['rows']), 9)

    def test_b_with_ai(self):
        d = self.d; q = 'type=curated&voice=neutral&ai=other&achievements=custom&map=1&game=Paper%20Comets'; import io, zipfile
        with zipfile.ZipFile(io.BytesIO(d.raw('/api/guide-builder?' + q)[0])) as z: text = z.read(next(n for n in z.namelist() if 'hoices' in n)).decode()
        self.assertIn('story/comet-4 | The 4 comet |', text); self.assertIn('already knows where this game’s save keeps 8 of the 8', text); self.assertNotIn('MISN', text); self.assertNotIn('Learn', text.split('### The script')[0])
        # What an AI writes has only the links. The places come in when the guide is added.
        page = (Play.page({'version': 3, 'game': 'Paper Comets', 'links': {'pc-ach-1': 'story/comet-1', 'pc-ach-2': {'all': ['story/comet-1', 'story/comet-7']}, 'pc-ach-3': 'story/made-up'}, 'names': {'pc-ach-1': 'Liftoff'}})); i = d.add('Paper Comets'); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(page).decode()})
        got = d.api(f'/items/{i}/play', {'do': 'check'})['matches']; self.assertEqual({x['id']: x['value'] for x in got}, {'pc-ach-1': 1, 'pc-ach-2': 0})

    def test_c_a_better_map_is_offered_once(self):
        d = self.d; i = self.i; play = lambda **b: d.api(f'/items/{i}/play', b or None); full = G.check({**self.shared, 'facts': {**self.shared['facts'], 'side/whistle': {'name': 'Whistle at the moon', 'kind': 'side', 'places': [[0, 'mission', 20]]}}})
        told = d.api('/maps', {'do': 'paste', 'game': 'Paper Comets', 'text': json.dumps(full)}); self.assertEqual((told['told']['new'], told['mapped'], told['total']), (1, 9, 9)); self.assertEqual(play()['better'], 1); d.api('/maps', {'do': 'no', 'item': i}); self.assertEqual(play()['better'], 0)
        more = copy.deepcopy(full); more['facts']['side/kite'] = {'name': 'A kite', 'kind': 'side', 'places': [[0, 'mission', 21]]}; d.api('/maps', {'do': 'paste', 'game': 'Paper Comets', 'text': json.dumps(more)}); self.assertEqual(play()['better'], 1)
        d.api('/maps', {'do': 'better', 'item': i}); now = play(); self.assertEqual((now['better'], now['on']), (0, False)); self.assertEqual(len(play(do='check')['matches']), 10)  # and everybody still checks the matches

    def test_d_mapping_asks_and_playing_does_not(self):
        d = self.d; i = self.i; play = lambda **b: d.api(f'/items/{i}/play', b or None); play(do='check'); play(do='on', skip=[]); state = lambda: d.api('/maps?game=Paper%20Comets'); Learn.T_until(lambda: (play()['learning'] or {}).get('saves', 0) >= 1); self.assertEqual(state()['mode'], 'playing')
        def go(m):
            n = play()['learning']['saves']; self.g.play(); self.g.done.add(m); time.sleep(1.2); self.write(); Learn.T_until(lambda: play()['learning']['saves'] > n)
        go(11); time.sleep(5); self.assertEqual(d.api('/maps/waiting')['games'], []); d.api('/maps', {'do': 'mode', 'game': 'Paper Comets', 'mode': 'mapping'}); time.sleep(4); go(12); self.assertTrue(Learn.T_until(lambda: d.api('/maps/waiting')['games']))
        news = state()['news']; self.assertTrue(1 <= len(news) <= 5); before = state()['mapped']; d.api('/maps', {'do': 'reply', 'game': 'Paper Comets', 'n': 0, 'name': 'The mission with the owl'}); now = state(); self.assertEqual((now['mapped'], len(now['news'])), (before + 1, len(news) - 1))
        while state()['news']: d.api('/maps', {'do': 'reply', 'game': 'Paper Comets', 'n': 0})
        self.assertEqual(d.api('/maps/waiting')['games'], []); d.api('/maps', {'do': 'mode', 'game': 'Paper Comets', 'mode': 'playing'}); import io, zipfile
        with zipfile.ZipFile(io.BytesIO(d.raw('/api/backup')[0])) as z: self.assertFalse([n for n in z.namelist() if 'play-maps' in n])

    def test_f_somebody_knows_more(self):
        d = self.d; i = d.add('Paper Comets'); mine = {**chart((1, 2)), 'game': 'Paper Comets'}; d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(Play.page(mine)).decode()}); d.api('/maps', {'do': 'drop', 'game': 'Paper Comets'}); d.api('/maps', {'do': 'take', 'item': i}); now = lambda: d.api(f'/items/{i}/play')
        self.assertEqual(now()['newer'], 6); d.api('/maps', {'do': 'no', 'item': i, 'shared': True}); self.assertEqual(now()['newer'], 0); got = d.api('/maps', {'do': 'get', 'game': 'Paper Comets'}); self.assertEqual((got['mapped'], got['told']['new']), (8, 6)); self.assertEqual(now()['newer'], 0)

    def test_e_out_of_an_old_guide(self):
        d = self.d; i = d.add('Salt Harbour'); raw = {**chart((1, 2, 3)), 'game': 'Salt Harbour'}; d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(Play.page(raw)).decode()}); got = d.api('/maps', {'do': 'take', 'item': i}); self.assertEqual((got['mapped'], got['game']), (3, 'Salt Harbour'))
        self.assertEqual(d.api('/maps/offer?game=Salt%20Harbour')['offer']['mapped'], 3); self.assertIn('Salt Harbour', [m['game'] for m in d.api('/maps/mine')['maps']]); d.api('/maps', {'do': 'wrong', 'game': 'Salt Harbour', 'fact': got['facts'][0]['id']}); self.assertEqual(d.api('/maps?game=Salt%20Harbour')['mapped'], 2)
        self.assertEqual(d.fails('/maps', {'do': 'take', 'item': 99999})[0], 400); d.api('/maps', {'do': 'drop', 'game': 'Salt Harbour'}); again = d.api('/maps?game=Salt%20Harbour'); self.assertEqual((again['known'], again['mapped']), (True, 3))  # what a guide already knows is used without being asked for
        d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(b'<html><body>plain</body></html>').decode()}); d.api('/maps', {'do': 'drop', 'game': 'Salt Harbour'}); self.assertFalse(d.api('/maps?game=Salt%20Harbour')['known'])


class Expansions(unittest.TestCase):
    def test_folders_laid_out_the_same_stay_apart(self):
        """A game and its two expansions, each with a save of its own in the same kind of folder. Joining the game's map with the full one keeps all three."""
        make = lambda *rows: {'format': 1, 'game': 'Three Folders', 'sources': [{'in': 'game', 'file': f'{d}/save/player.sav', 'format': 'bytes', 'read': {'done': {'at': 0, 'every': 1, 'size': 1, 'values': [1, 1]}}} for d in rows]}
        one = G.blank('Three Folders'); one['exe'] = 'three.exe'; one['sources'] = make('main')['sources']; one['facts'] = {'story/first': {'name': 'First level', 'kind': 'story', 'places': [[0, 'done', 3]], 'sure': 'taken'}}
        full = G.blank('Three Folders'); full['exe'] = 'three.exe'; full['sources'] = make('main', 'mainta', 'maintt')['sources']
        full['facts'] = {f'story/{w}': {'name': n, 'kind': 'story', 'places': [[k, 'done', 3]], 'sure': 'taken'} for k, (w, n) in enumerate((('first', 'First level'), ('spear', 'Jump over Normandy'), ('break', 'Kasserine Pass')))}
        both, told = G.join(one, full); files = {i: [both['sources'][p[0]]['file'] for p in f['places']] for i, f in both['facts'].items()}
        self.assertEqual(files, {'story/first': ['main/save/player.sav'], 'story/spear': ['mainta/save/player.sav'], 'story/break': ['maintt/save/player.sav']})
        steam = {'in': 'steam', 'file': 'userdata/12345678/570/remote/a.sav'}; self.assertEqual(G.where_of(steam), G.where_of({'in': 'game', 'file': '../../../userdata/*/570/remote/a.sav'}))


if __name__ == '__main__': unittest.main()
