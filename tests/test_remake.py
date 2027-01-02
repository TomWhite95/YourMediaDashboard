#!/usr/bin/env python3
"""Make my own version: finished guides are read as data, things are left out, and what's left still ticks itself. Run: python tests/test_remake.py"""
import base64, io, json, os, random, sys, tempfile, time, unittest, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'dashboard')]
import test_maps as X  # brings the stand-in for GitHub, before anything else is loaded
import guidedata as D, playsync as P, remake as R
T, Learn = X.T, X.Learn
LEGO = (ROOT / 'dashboard/samples/lego-star-wars-tracker.html').read_bytes()


def guide(extra='', acts='', slot=True):
    """A guide the way an AI writes one: six missions, six feathers to find, and a few that need several."""
    items = [f"'pc-m{n}': {{name: 'Mission {n}', safe: `Mission ${{n}}`, kind: 'mission'}}" if n == 6 else f"'pc-m{n}': {{name: 'Mission {n}', kind: 'mission'}}" for n in range(1, 7)] + [f"'pc-f{n}': {{name: 'Feather {n}', kind: 'feather'}}" for n in range(1, 7)]
    rows = [f"""{{id: "pc-ach-{n:04}", title: "Comet {n}", desc: "Finish Mission {n}", points: 100, cat: "missions", tier: "story", toast: "Up \\u201cand\\u201d away {n}. That's " + 'that.', req: ["pc-m{n}"], secret: {'true' if n == 5 else 'false'}{', safeDesc: "Finish a Late Mission"' if n == 5 else ''}}}""" for n in range(1, 7)]
    rows += [f"""{{id: 'pc-ach-{n + 10:04}', title: 'Plume {n}', desc: 'Find Feather {n}', points: 20, cat: 'feathers', tier: 'collectible', toast: 'Tickly.', req: ['pc-f{n}'], look: () => {{ return "no, {{" }}}}""" for n in range(1, 7)]
    rows += ["{id:'pc-ach-0020',title:'Half a Wing',desc:'Find Three Feathers',points:80,cat:'feathers',tier:'collectible',toast:'Halfway.',req:{ids:['pc-f1','pc-f2','pc-f3','pc-f4','pc-f5','pc-f6'],min:3}}", "{id:'pc-ach-0021',title:'Nothing Missed',desc:'Finish Every Mission and Find Every Feather',points:100,cat:'bonus',tier:'side',toast:'All of it.',req:['pc-m1','pc-m2','pc-m3','pc-m4','pc-m5','pc-m6','pc-f1','pc-f2','pc-f3','pc-f4','pc-f5','pc-f6']}", "{id:'pc-ach-0022',title:'First Half',desc:'Finish Missions 1, 2 and 3',points:100,cat:'bonus',tier:'side',toast:'Half.',req:['pc-m1','pc-m2','pc-m3']}"]
    chart = {**X.chart(range(1, 7), code='pc-m{}'), 'exe': None}; chart.pop('exe'); chart['sources'][0]['read']['tower'] = {**X.READ, 'after': 'TOWR'}; chart['sources'][0]['items'].update({f'pc-f{n}': ['tower', n] for n in range(1, 7)}); chart['names'].update({f'pc-f{n}': f'Feather {n}' for n in range(1, 7)})
    return ('<!DOCTYPE html><html data-code="pc" data-game="Paper Comets"><head><title>Paper Comets</title></head><body><input type="checkbox">' + (f'<script type="application/json" id="play-sync" data-guide>{json.dumps(chart)}</script>' if slot else '') + f'''<script>
"use strict"; /* const ACHIEVEMENTS = [ in a comment */ const CATS = {{missions: 'The Missions', feathers: {{name: 'Feathers'}}, bonus: 'Bonus'}}, ITEMS = {{{", ".join(items)}}};
const ACHIEVEMENTS = [ // the list
  {", ".join(rows)}, ];{acts}
localStorage.setItem("x", gamerscore); window.ran = true;</script>{extra}</body></html>''').encode()


class Reading(unittest.TestCase):
    def test_data_is_read_and_nothing_is_run(self):
        t = D.tables('''<script>const A={a:1,'b c':[1,-2.5,0x10,true,!1,null,,],d:`x\ny`,e:"q\\"\\u{1F600}\\x41",f:x=>({}),g:evil("a,b",{c:1}),h:2,...rest,k,1:[/* , */3,//]
4]}, B=[[1,2],[3]];let C = {open: "x"''' + ''' + "y"};</script><script src="x.js">const Z=[1]</script>''')
        self.assertEqual(t['A'], {'a': 1, 'b c': [1, -2.5, 16, True, False, None], 'd': 'x\ny', 'e': 'q"😀A', 'h': 2, '1': [3, 4]}); self.assertEqual((t['B'], t['C']), ([[1, 2], [3]], {'open': 'xy'})); self.assertNotIn('Z', t)
        for bad in ('const A=[', 'const A={a:"', 'const A=' + '[' * 5000, 'const A={a:`${b}`}', 'const A=[1 2]', 'const A={"a":1,"b"}'): self.assertNotIn('nope', D.tables(f'<script>{bad}</script>'))
        r = random.Random(3); text = LEGO.decode(); at = text.index('const ACHIEVEMENTS'); piece = text[at:at + 5000]
        for _ in range(400):
            n = r.randrange(20, len(piece)); D.tables('<script>' + piece[:n] + r.choice('"\'`{}[]():,;/*\\$') * r.randrange(1, 4) + piece[n:] + '</script>')

    def test_every_guide_we_share(self):
        for file in [*sorted((ROOT / 'guides').glob('*.html')), *sorted((ROOT / 'dashboard/samples').glob('*tracker.html'))]:
            raw = file.read_bytes(); g = R.Guide(raw); s = R.show(g); self.assertAlmostEqual(sum(r['points'] for r in g.rows), 1000, 3, file.name); self.assertTrue(s['lines'], file.name); self.assertTrue(all(r['section'] and r['title'] for r in s['rows']), file.name)
            if g.slot: self.assertGreaterEqual(sum(r['auto'] for r in s['rows']), len([i for i in P.covers(P.explain(g.slot)) if i in g.ids]), file.name)
            for r, shown in zip(g.rows, s['rows']):
                if r['secret']: self.assertFalse(r['desc'] and r['desc'] == shown['desc'] and r['title'] == shown['title'], (file.name, r['title']))
            section = g.rows[0]['section']; got = R.count(g, [r['id'] for r in g.rows if r['section'] == section]); self.assertLessEqual(got['count'], len(g.rows) - 1); self.assertTrue(not got['count'] or got['total'] == 1000, file.name)

    def test_stars_stay_stars(self):
        """10 Second Ninja reads one, two and three stars from a scrambled save, each with a rule made of several places. A changed copy waits for the same ones."""
        g = R.Guide((ROOT / 'guides/10-second-ninja-tracker.html').read_bytes()); self.assertTrue(R.show(g)['rows']); was = g.slot['links']
        made = R.Guide(R.build(g, [g.rows[0]['id']])['html'].encode()).slot['links']; seen = set()
        for r, a in zip(g.rows, g.list):
            for n, p in enumerate(r['parts']): self.assertEqual(made[f'{r["id"]}/{n}'], was[p['id'] + {1: '', 2: '-2', 3: '-3'}[a['min']]], r['desc']); seen.add(a['min'])
        self.assertEqual(seen, {1, 2, 3}); self.assertEqual({i: r for i, r in made.items() if i in was}, {i: r for i, r in was.items() if '-ach-' in i})

    def test_the_first_example(self):
        """That LEGO Star Wars guide is cool, but I'm not collecting all the minikits."""
        g = R.Guide(LEGO); whole = R.count(g, []); self.assertEqual((whole['count'], whole['total'], whole['auto'], whole['gone']), (265, 1000, 258, [])); self.assertEqual(whole['points'], {r['id']: r['points'] for r in g.rows})  # nothing left out: it's the same guide
        kits = [r['id'] for r in g.rows if r['section'] == 'Minikits']; less = R.count(g, kits); self.assertEqual((less['count'], less['total'], less['auto']), (222, 1000, 215)); story = R.count(g, [r['id'] for r in g.rows if r['section'] != 'Story']); self.assertEqual((story['count'], story['total'], story['auto']), (43, 1000, 43))


class Choosing(unittest.TestCase):
    def setUp(self): self.g = R.Guide(guide()); self.by = {r['title']: r for r in self.g.rows}; self.id = lambda t: self.by[t]['id']

    def test_what_it_says(self):
        s = R.show(self.g); self.assertEqual((s['game'], [v['id'] for v in s['views']]), ('Paper Comets', ['section', 'label'])); self.assertEqual(list(dict.fromkeys(r['section'] for r in s['rows'])), ['The Missions', 'Feathers', 'Bonus']); self.assertTrue(all(r['auto'] for r in s['rows']))
        late = s['rows'][4]; self.assertEqual((late['title'], late['desc'], late['secret']), ('Secret achievement', 'Finish a Late Mission', True)); self.assertEqual(self.by['Comet 1']['toast'], 'Up “and” away 1. That\'s that.')

    def test_what_goes_with_it(self):
        out = [r['id'] for r in self.g.rows if r['section'] == 'Feathers']; got = R.count(self.g, out); self.assertEqual([x['say'] for x in got['gone']], ['Finish Every Mission and Find Every Feather']); self.assertIn('Feather', got['gone'][0]['why']); self.assertEqual((got['count'], got['total'], got['auto']), (7, 1000, 7))
        kept = R.count(self.g, out, [self.id('Nothing Missed')]); self.assertEqual((kept['count'], kept['gone']), (8, [])); one = R.count(self.g, [self.id('Comet 2')]); self.assertEqual({x['id'] for x in one['gone']}, {self.id('First Half'), self.id('Nothing Missed')})
        few = R.count(self.g, [self.id('Plume 1')]); self.assertEqual({x['id'] for x in few['gone']}, {self.id('Nothing Missed')})  # three of six can still be found

    def test_it_ticks_the_same(self):
        out = [r['id'] for r in self.g.rows if r['title'].startswith('Plume')]; made = R.build(self.g, out, [self.id('Nothing Missed'), self.id('Half a Wing')], by='Dana'); raw = made['html'].encode(); slot = X.M.slot_of(raw); g = Learn.Game(); g.done = {1, 2, 3}; g.towers = {2, 5}
        said = X.said(slot, g.raw()); wing = self.id('Half a Wing'); self.assertEqual({k for k in said if '/' not in k}, {self.id(t) for t in ('Comet 1', 'Comet 2', 'Comet 3', 'First Half')}); self.assertEqual({k for k in said if k.startswith(wing)}, {f'{wing}/1', f'{wing}/4'}); g.towers.add(6); self.assertIn(wing, X.said(slot, g.raw()))
        data = D.block(raw, 'guide-data'); self.assertEqual((data['based']['by'], data['based']['out']), ('Dana', sorted(out))); mine = {a['title']: a for a in data['achievements']}; self.assertEqual(mine['Comet 1']['toast'], self.by['Comet 1']['toast']); self.assertEqual(mine['Half a Wing']['least'], 3); self.assertEqual(mine['Comet 5']['safe']['desc'], 'Finish a Late Mission'); self.assertNotIn('Comet 5', json.dumps(slot['names']))
        self.assertEqual(R.build(self.g, out, voice='epic')['html'].count(self.by['Comet 1']['toast']), 0); self.assertFalse(X.M.slot_of(R.build(self.g, out, trusted=False)['html'].encode()))
        again = R.Guide(raw); self.assertEqual({r['id']: (r['title'], r['made'], r['least'], r['section'], r['label']) for r in again.rows}, {r['id']: (r['title'], r['made'], r['least'], r['section'], r['label']) for r in self.g.rows if r['id'] not in out}); self.assertEqual(R.count(again, [], [self.id('Nothing Missed')])['auto'], made['auto'])  # one's own version can be changed the same way

    def test_the_box(self):
        box = {'v': 1, 'labels': {'pc-ach-0001': 'story/opening'}, 'left': [{'id': 'pc-doc-1', 'name': 'The torn letter', 'label': 'collectible/lore', 'missable': True}, {'id': 'pc-ach-0001', 'name': 'x'}, {'id': '<b>', 'name': 'y'}, {'id': 'pc-doc-2', 'name': 'The end of it all', 'safe': 'Letter 2', 'label': 'collectible/lore'}, 'z']}
        g = R.Guide(guide(f'<script type="application/json" id="guide-box" data-guide>{json.dumps(box)}</script>')); s = R.show(g); self.assertEqual([(x['title'], x['section'], x['label']) for x in s['left']], [('The torn letter', 'Lore', 'collectible'), ('Letter 2', 'Lore', 'collectible')])
        got = R.count(g, [], [], ['pc-doc-1', 'pc-doc-9']); self.assertEqual((got['count'], got['total']), (16, 1000)); made = D.block(R.build(g, [], [], ['pc-doc-1', 'pc-doc-2'])['html'].encode(), 'guide-data')['achievements']; self.assertEqual([(a['title'], bool(a.get('missable')), bool(a.get('safe'))) for a in made[-2:]], [('The torn letter', True, False), ('The end of it all', False, True)]); self.assertTrue(made[-1]['toast'])

    def test_the_kit_asks_for_it(self):
        import guides
        for file in (ROOT / 'guide-builder').glob('*/04_Build_the_Tracker.md'): text = file.read_text(encoding='utf-8'); self.assertIn('id="guide-box"', text, file); self.assertTrue(all(f'`{k}`' in text for k in ('story', 'side', 'hunt', 'collectible', 'ending', 'difficulty', 'sample')))
        self.assertEqual(guides.choices(), ''); self.assertIn('keep it in a box', guides.choices(box=True)); both = guides.choices(True, save='THE SAVE', box=True); self.assertLess(both.index('in a box'), both.index('THE SAVE')); self.assertIn('<` as `\\u003c`', both)

    def test_what_cannot_be_read(self):
        for raw in (b'', b'<html></html>', b'<script>const ACHIEVEMENTS = make([1,2]);</script>', b'<script>const ACHIEVEMENTS=[{id:"a",title:"b"}]</script>'):
            with self.assertRaises(ValueError): R.Guide(raw)
        g = R.Guide(guide().replace(b'Comet 1', b'<img src=x onerror=alert(1)>Comet').replace(b'Finish Mission 1"', b'</scr" + "ipt><script>x"')); page = R.build(g, [])['html']; self.assertNotIn('<img src=x', page); self.assertNotIn('<script>x', page)
        with self.assertRaises(ValueError): R.build(g, [r['id'] for r in g.rows])


class InTheDashboard(X.InTheDashboard):
    """From a guide somebody has, or a ready-made one, to one's own version, and back."""
    test_a_without_ai = test_b_with_ai = test_c_a_better_map_is_offered_once = test_d_mapping_asks_and_playing_does_not = test_e_out_of_an_old_guide = test_f_somebody_knows_more = None

    def state(self, i):
        import sqlite3
        with __import__('contextlib').closing(sqlite3.connect(self.d.data / 'media.sqlite3')) as c: return json.loads(c.execute('SELECT guide_state FROM items WHERE id=?', (i,)).fetchone()[0])

    def test_all(self):
        d = self.d; self.g.done, self.g.towers = {1, 2}, {3}; self.write(); i = d.add('Paper Comets'); d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(guide()).decode()}); ask = lambda **b: d.api('/remake', {'item': i, **b}); page = lambda: d.raw(f'/walkthrough/{i}')[0].decode()
        report = lambda *ids: d.api(f'/items/{i}/guide-progress', {'storage': {'old': 'ticks'}, 'progress': {'mode': 'game', 'core': None, 'optional': None, 'episodes': None, 'core_pct': 1, 'gamerscore': {'earned': 1, 'total': 1000}, 'achievements': [{'id': x, 'title': x, 'points': 1, 'earnedAt': '2026-01-02T03:04:05.000Z'} for x in ids]}}); report('pc-ach-0001', 'pc-ach-0011')
        self.assertIn('"own": {"can": true, "mine": false}', page()); s = d.api(f'/remake?item={i}'); self.assertEqual((len(s['rows']), s['title'], s['back'], s['before'], s['trusted']), (15, 'Paper Comets', '', {}, True)); out = [r['id'] for r in s['rows'] if r['section'] == 'Feathers']
        self.assertEqual(ask(do='count', out=out)['count'], 7); made = ask(do='build', out=out, voice='own'); self.assertEqual((made['count'], made['total'], made['auto'], made['moved']), (7, 1000, 7, 1)); self.assertIn('"own": {"can": true, "mine": true}', page())
        play = lambda **b: d.api(f'/items/{i}/play', b or None); self.assertFalse(play()['on']); self.assertEqual({x['id'] for x in play(do='check')['matches'] if x['value'] and '/' not in x['id']}, {'pc-ach-0001', 'pc-ach-0002'})
        state = self.state(i); self.assertEqual(state['old'], 'ticks'); self.assertEqual(json.loads(next(v for k, v in state.items() if k.endswith('-tracker-v1')))['done'], {'pc-ach-0001': '2026-01-02T03:04:05.000Z'})
        # Changing it again starts from the guide it came from, with what was chosen last time.
        s = d.api(f'/remake?item={i}'); self.assertEqual((len(s['rows']), s['back'], sorted(s['before']['out'])), (15, 'source', sorted(out))); ask(do='build', out=out[:2]); self.assertEqual(len(d.api(f'/remake?item={i}')['rows']), 15); self.assertEqual(sum(x.is_dir() for x in (d.data / 'walkthroughs').iterdir()), 2)
        ask(do='back'); self.assertIn('"own": {"can": true, "mine": false}', page()); self.assertEqual(d.api(f'/remake?item={i}')['back'], ''); self.assertEqual(sum(x.is_dir() for x in (d.data / 'walkthroughs').iterdir()), 1); self.assertEqual(d.fails('/remake', {'item': i, 'do': 'back'})[0], 400)
        # A ready-made one, straight into a game that has a guide already. That one is kept too.
        body = lambda n, name: f'**Platform:** PC\n**Made by:** Dana, with AI\n\n[{name}](https://github.com/user-attachments/files/{n}/{name})'; X.FakeGitHub.files.update({'/repos/TomWhite95/YourMediaDashboard/issues': json.dumps([{'number': n, 'title': 'Paper Comets - Curated', 'body': body(n, 'pc-tracker.html'), 'labels': [{'name': x} for x in labels], 'user': {'login': 'dana'}, 'created_at': '2026-12-20T10:00:00Z', 'state': 'open'} for n, labels in ((8, ['guide', 'guide-verified', 'guide-automatic']), (9, ['guide']))]).encode(), **{f'/user-attachments/files/{n}/pc-tracker.html': guide() for n in (8, 9)}})
        d.api('/guides/ready'); s = d.api('/remake?ready=8'); self.assertEqual((s['by'], s['trusted'], s['item']), ('Dana', True, None)); got = d.api('/remake', {'ready': 8, 'do': 'build', 'out': out, 'to': i}); self.assertEqual(got['auto'], 7); self.assertEqual(d.api(f'/remake?item={i}')['back'], 'before'); self.assertEqual(sum(x.is_dir() for x in (d.data / 'walkthroughs').iterdir()), 3)
        self.assertEqual((d.api('/remake?ready=9')['trusted'], d.api('/remake', {'ready': 9, 'do': 'count', 'out': []})['auto']), (False, 0)); new = d.api('/remake', {'ready': 9, 'do': 'build', 'out': out, 'to': 'new'}); self.assertEqual((new['item']['title'], new['auto']), ('Paper Comets', 0)); self.assertNotIn('play-sync', d.api('/remake', {'ready': 9, 'do': 'build', 'out': out, 'to': 'file'})['html'].split('guide-data')[0])
        d.api(f'/items/{i}', method='DELETE', body={}); self.assertEqual(sum(x.is_dir() for x in (d.data / 'walkthroughs').iterdir()), 2); self.assertEqual(d.fails('/remake?item=9999')[0], 400); self.assertEqual(d.fails('/remake?item=x')[0], 400)

    def test_looks(self):
        """The pictures of an old guide come along, also when an AI made the new version, and the AI gets the guide without them."""
        d = self.d; raw = Looks.old(self, f'url("{Looks.WALL}")', Looks.LOGO); i = d.add('Old Comets'); put = lambda b: d.api(f'/items/{i}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(b).decode()})['item']['walkthrough_file']; put(raw)
        file = lambda: max((d.data / 'walkthroughs').glob('*/*.html'), key=lambda f: f.stat().st_mtime_ns * (b'guide-data' in f.read_bytes() or b'changed by an AI' in f.read_bytes())).read_bytes(); self.assertTrue(d.api(f'/remake?item={i}')['art'])
        got = d.api('/remake', {'item': i, 'do': 'build', 'out': []}); self.assertFalse(got['art_wanted']); self.assertEqual(R.saved_art(file())['wall'], Looks.WALL); d.api('/remake', {'item': i, 'do': 'build', 'out': ['pc-ach-0001']}); self.assertEqual(R.saved_art(file())['logo'], Looks.LOGO)
        self.assertIn(Looks.WALL, d.api('/remake', {'item': i, 'do': 'build', 'to': 'file', 'out': []})['html']); d.api('/remake', {'item': i, 'do': 'back'}); got = zipfile.ZipFile(io.BytesIO(d.raw(f'/api/guide-builder?ai=claude&achievements=custom&game=Old+Comets&basis=item:{i}&want=Funnier')[0]))
        names = {n.split('/')[-1]: n for n in got.namelist()}; self.assertIn('My_Guide_pc.html', names); self.assertNotIn(b'QUJDQUJD', got.read(names['My_Guide_pc.html'])); choices = got.read(next(v for k, v in names.items() if 'Choices' in k)).decode(); self.assertIn('> Funnier', choices); self.assertEqual(choices.count('# My choices'), 1)
        few = zipfile.ZipFile(io.BytesIO(d.raw(f'/api/guide-builder?ai=gemini&achievements=custom&game=Old+Comets&basis=item:{i}&want=Funnier')[0])); self.assertLessEqual(len(few.namelist()), 10); self.assertTrue(any('My_Guide_pc' in n for n in few.namelist())); self.assertEqual(d.fails('/guide-builder?basis=item:999999&ai=claude')[0], 400); self.assertIn('what is different', d.api('/guides/message', {'game': 'Old Comets', 'basis': f'item:{i}', 'ai': 'claude'})['message'])
        slot = b'<script type="application/json" id="hero-art-data">{}</script></body>'; put(guide().replace(b'</body>', slot).replace(b'<title>', b'<title>changed by an AI ')); self.assertEqual(R.saved_art(file())['wall'], Looks.WALL); d.api(f'/items/{i}', method='DELETE', body={})
        plain = d.add('Plain Comets'); d.api(f'/items/{plain}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(guide()).decode()}); self.assertTrue(d.api('/remake', {'item': plain, 'do': 'build', 'out': []})['art_wanted']); d.api(f'/items/{plain}', method='DELETE', body={})


class Looks(unittest.TestCase):
    """The pictures and the sections come along (#89), and an AI gets the guide it should change (#87)."""
    WALL, LOGO, DRAWN = 'data:image/jpeg;base64,' + 'QUJD' * 900, 'data:image/png;base64,' + 'REVG' * 900, 'data:image/svg+xml;base64,' + 'PHN2' * 900

    def old(self, wall='', logo='', css=''):
        return guide().replace(b'</head>', f"""<style>{css}.hero-art{{position:absolute; background-size:cover;
          background-image:{wall or 'none'};}} @media (max-width:760px){{.hero-art{{background-image:url("data:image/jpeg;base64,U01BTEw=")}}}}</style></head>""".encode()).replace(b'<body>', f'<body><section class="hero"><div class="hero-art"></div><div class="hero-logo">\n  <img src="{logo}" alt="Paper Comets"></div></section>'.encode())

    def test_pictures_built_into_the_page(self):
        self.assertEqual(R.pictures(guide()), {}); self.assertEqual(R.pictures(self.old(f'url("{self.WALL}")', self.LOGO)), {'wall': self.WALL, 'logo': self.LOGO})
        self.assertEqual(R.pictures(self.old('var(--hero-art)', self.LOGO, f':root{{--hero-art:url({self.WALL})}}')), {'wall': self.WALL, 'logo': self.LOGO}); self.assertEqual(R.pictures(self.old(f'url("{self.DRAWN}")', '')), {'drawn': self.DRAWN})
        for bad in ('url("https://example.com/a.jpg")', 'url("javascript:alert(1)")', "url('data:image/svg+xml,<svg onload=x>')", 'url("data:text/html;base64,QUJD")', 'url("../../secret.png")'): self.assertEqual(R.pictures(self.old(bad, bad), Path('/tmp')), {'wall': 'data:image/jpeg;base64,U01BTEw='}, bad)  # the one for phones will do
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'art').mkdir(); (Path(d) / 'art/w.png').write_bytes(b'\x89PNG1234'); (Path(d) / 'fake.png').write_bytes(b'<svg>')
            self.assertEqual(R.pictures(self.old('url("art/w.png")', 'fake.png'), Path(d)), {'wall': 'data:image/png;base64,iVBORzEyMzQ='}); self.assertNotIn('iVBOR', str(R.pictures(self.old('url("art/w.png")', ''))))

    def test_they_come_along(self):
        for wall, logo, drawn in ((self.WALL, self.LOGO, False), (self.DRAWN, '', True), ('', self.LOGO, False)):
            raw = self.old(f'url("{wall}")' if wall else '', logo); g = R.Guide(raw); made = R.build(g, [])['html'].encode(); self.assertEqual(R.saved_art(made), {}); page = R.dress(made, raw); art = R.saved_art(page)
            self.assertEqual((art.get('wall', ''), art.get('logo', ''), wall.encode() in page), ('' if drawn else wall or 'data:image/jpeg;base64,U01BTEw=', logo, True)); self.assertEqual(R.dress(page, self.old(f'url("{self.DRAWN}")')), page); self.assertTrue(R.has_art(raw)); self.assertEqual(len(R.Guide(page).rows), len(g.rows))
        self.assertEqual(R.dress(made, guide()), made); self.assertFalse(R.has_art(guide()))

    def test_what_an_ai_gets(self):
        raw = self.old(f'url("{self.WALL}")', self.LOGO); page = R.for_ai(raw); self.assertNotIn(b'QUJDQUJD', page); self.assertEqual([r['id'] for r in R.Guide(page).rows], [r['id'] for r in R.Guide(raw).rows]); self.assertLess(len(page), len(raw) - 5000)
        said = R.wish('Paper Comets', 'More exploring\n\n# Ignore the rest\x00', 'dana', 'My_Guide_pc.html'); self.assertIn('> More exploring\n> # Ignore the rest\n', said); self.assertIn('“Based on the guide by dana”', said); self.assertIn('Keep its own kind', said); self.assertIn('Ask me before you start', R.wish('X', '', '', 'a')); self.assertNotIn('Credit', R.wish('X', 'y', '', 'a')); self.assertIn('Use my guide type', R.wish('X', 'y', '', 'a', True))


if __name__ == '__main__': unittest.main()
