#!/usr/bin/env python3
"""Voices that people add, against a stand-in for GitHub on this PC. Run: python tests/test_voices.py"""
import io, json, os, re, sys, threading, unittest, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'dashboard'), str(ROOT / 'tools')]
GOOD = 'name: Tired Teacher\nshort: Kind, patient, out of coffee.\nby: Ann\ntitles: Like marks in a margin.\npopups: A teacher marking late at night.\n\n== story\nFull marks for turning up.\nSee me after {level}.\nBetter. Much better.\n\n== side\nExtra credit.\n'
OTHER = {'name': 'Sleepy Bear', 'short': 'Yawns a lot.', 'by': 'Bo', 'version': 1, 'titles': 'Short.', 'popups': 'A bear, half asleep.', 'lines': {'story': ['Yawn one.', 'Yawn two.', 'Yawn three.'], 'win': ['Good night.']}}


class FakeGitHub(BaseHTTPRequestHandler):
    voices, code, asked = [OTHER, {'name': 'Bad', 'short': 'x', 'popups': 'see https://evil.example', 'lines': {'story': ['a', 'b', 'c']}}, 'junk'], 200, 0
    def log_message(self, *_): pass
    def do_GET(self):
        me = type(self); me.asked += 1; raw = json.dumps({'v': 1, 'voices': me.voices}).encode() if self.path == '/TomWhite95/YourMediaDashboard/main/voices/list.json' else b''
        self.send_response(me.code if raw else 404); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)


server = ThreadingHTTPServer(('127.0.0.1', 0), FakeGitHub); threading.Thread(target=server.serve_forever, daemon=True).start(); os.environ['MEDIA_READY_TEST'] = f'http://127.0.0.1:{server.server_port}'
import guides, noai, packs, test_dashboard as T, voices, importlib.util
spec = importlib.util.spec_from_file_location('voice_tool', ROOT / 'tools' / 'voices.py'); tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)


class Files(unittest.TestCase):
    def tearDown(self): voices.wear({})

    def test_there_and_back(self):
        v = voices.check(voices.parse(GOOD)); self.assertEqual((v['name'], v['version'], v['lines']['side']), ('Tired Teacher', 1, ['Extra credit.'])); self.assertEqual(voices.check(voices.parse(voices.write(v))), v)

    def test_what_is_refused(self):
        for old, new, why in (('Extra credit.', 'See www.example.org', 'link'), ('Extra credit.', '<b>hi</b>', 'code'), ('Extra credit.', 'Go {player}', 'curly'), ('Extra credit.', 'x' * 201, 'too long'), ('name: Tired Teacher', 'name: 山', 'needs a name'), ('== side', '== banana', 'isn’t a kind'), ('Better. Much better.', '', 'at least three'),
                              ('popups: A teacher', 'popups: visit evil.com, a teacher', 'link'), ('short: Kind', 'short: {boss} Kind', 'Curly brackets only'), ('name: Tired', 'hello Tired', 'isn’t a voice file')):
            self.assertIn(old, GOOD)
            with self.assertRaisesRegex(ValueError, why, msg=new): voices.check(voices.parse(GOOD.replace(old, new)))
        with self.assertRaisesRegex(ValueError, 'comes with'): voices.add({}, voices.check(voices.parse(GOOD.replace('Tired Teacher', 'Epic'))), 'file')

    def test_it_talks(self):
        kept, vid = voices.add({}, voices.parse(GOOD), 'file'); voices.wear(kept); self.assertEqual(vid, 'v-tired-teacher'); self.assertIn(vid, noai.VOICES); row = lambda kind, **m: {**packs.plain_row('T', '', kind), 'finish': False, **m}
        said = packs.toasts([row('story'), row('side'), row('challenge'), row('story', about={'boss': 'Marrow', 'level': 'The Pier'})], vid, 'Lantern Road', 'own-x', noai.TOASTS[vid]); mine = {l for ls in kept[vid]['lines'].values() for l in ls} | {'See me after The Pier.'}
        self.assertIn(said[0], mine); self.assertEqual(said[1], 'Extra credit.'); self.assertIn(said[2], packs.lines()['neutral']['challenge']); self.assertIn(said[3], mine)
        page = noai.page('Lantern Road', noai.clean([{'title': 'One', 'kind': 'story', 'on': True}]), 'curated', vid); self.assertIn('"voice": "v-tired-teacher"', page['html']); voices.wear({}); self.assertNotIn(vid, guides.VOICES); self.assertNotIn(vid, noai.VOICES); self.assertEqual(noai.reopen(page['html'].encode())['voice'], 'neutral')

    def test_every_ai_guide_gets_it(self):
        kept, vid = voices.add({}, voices.parse(GOOD), 'file'); voices.wear(kept)
        for kind in guides.TYPES:
            files = {n.split('/')[-1]: z.read(n).decode('utf-8', 'replace') for z in [zipfile.ZipFile(io.BytesIO(guides.pack({'type': kind, 'voice': vid})))] for n in z.namelist() if n.endswith(('.md', '.txt'))}; steps, start = files['03_Design_the_Achievements.md'], files['Project_Instructions.txt']
            for text in ('A teacher marking late at night.', 'Like marks in a margin.', '> Full marks for turning up.', 'it changes no other rule'): self.assertIn(text, steps, kind)
            for old in ('calm, friendly, even voice', 'Skip puns', 'First Vessel', 'Casting Off', '{level}'): self.assertNotIn(old, steps, kind)
            self.assertIn('voice called “Tired Teacher”', start, kind); self.assertNotIn('Neutral voice', start, kind); plain = guides.pack_files({'type': kind, 'voice': 'neutral'}); self.assertEqual(len(steps.split('\n## ')), len(plain['03_Design_the_Achievements.md'].decode().split('\n## ')))
        self.assertNotRegex(guides.file_name({'type': 'curated', 'voice': vid}), r'[^\w .-]')

    def test_the_ones_in_the_repository(self):
        self.assertEqual((ROOT / 'voices' / 'list.json').read_text(encoding='utf-8'), tool.text(), 'run: python tools/voices.py'); every = tool.everything(); self.assertGreater(len(every), 5)
        for path, (v, ok) in every.items(): self.assertEqual(set(v['lines']), set(voices.MOODS), path.name); self.assertGreaterEqual(min(len(x) for x in v['lines'].values()), 2, path.name)

    def test_from_the_form(self):
        form = (ROOT / '.github' / 'ISSUE_TEMPLATE' / 'share-a-voice.yml').read_text(encoding='utf-8'); labels = [l.strip(' "').lower() for l in re.findall(r'^      label: (.+)$', form, re.M)]
        for h in tool.HEADINGS: self.assertIn(h, labels)
        body = '### ⚠ Not verified yet\n\n- [X] x\n\n### Name of the voice\n\nOld Clock\n\n### In one line\n\nTicks.\n\n### Made by\n\nAnn\n\n### How it writes titles\n\nShort.\n\n### How it writes pop-ups\n\nTick\ntock.\n\n### Lines for the story\n\n- Tick.\n- Tock.\nTick again.\n\n### Lines for beating a boss\n\n_No response_\n\n### Line for finishing the game\n\nIt strikes twelve.\n'
        v = tool.from_issue(body); self.assertEqual((v['name'], v['popups'], v['lines']), ('Old Clock', 'Tick tock.', {'story': ['Tick.', 'Tock.', 'Tick again.'], 'win': ['It strikes twelve.']}))


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.d = T.Dashboard('Ada')
    @classmethod
    def tearDownClass(cls): cls.d.close()

    def test_add_use_and_remove(self):
        d = self.d; before = FakeGitHub.asked; self.assertEqual(d.api('/voices')['mine'], []); self.assertEqual(FakeGitHub.asked, before)  # nothing is fetched until it's asked for
        self.assertEqual([(v['id'], v['have']) for v in d.api('/voices/list')['voices']], [('v-sleepy-bear', 0)]); r = d.api('/voices', {'do': 'add', 'id': 'v-sleepy-bear'}); self.assertEqual((r['id'], r['mine'][0]['name']), ('v-sleepy-bear', 'Sleepy Bear')); self.assertIn('boss', r['mine'][0]['gaps'])
        for where in ('/guides', '/build', '/build/steam'): self.assertIn('v-sleepy-bear', [v['id'] for v in d.api(where)['voices']], where)
        self.assertEqual(d.api('/profile', {'guide': {'type': 'curated', 'voice': 'v-sleepy-bear'}})['guide']['voice'], 'v-sleepy-bear'); d.stop(); d.start(); d.csrf = d.api('/login', {'password': T.PASSWORD}).get('csrf') or d.api('/status')['csrf']; self.assertEqual(d.api('/profile')['guide']['voice'], 'v-sleepy-bear')
        # a newer version is offered, and only taken when asked
        FakeGitHub.voices = [{**OTHER, 'version': 2, 'short': 'Yawns less.'}]; self.assertEqual([(v['version'], v['have']) for v in d.api('/voices/list')['voices']], [(2, 1)]); self.assertEqual(d.api('/voices')['mine'][0]['short'], 'Yawns a lot.'); self.assertEqual(d.api('/voices', {'do': 'add', 'id': 'v-sleepy-bear'})['mine'][0]['short'], 'Yawns less.')
        text = d.raw('/api/voices/file?id=v-sleepy-bear')[0].decode(); self.assertIn('== story\nYawn one.', text); self.assertIn('already have', d.fails('/voices', {'do': 'file', 'text': text})[1])
        r = d.api('/voices', {'do': 'remove', 'id': 'v-sleepy-bear'}); self.assertEqual((r['mine'], r['guide']['voice']), ([], 'neutral')); d.api('/voices', {'do': 'file', 'text': GOOD}); self.assertEqual(d.api('/voices')['mine'][0]['from'], 'file')
        self.assertIn('link', d.fails('/voices', {'do': 'file', 'text': GOOD.replace('Extra credit.', 'http://x.y')})[1]); self.assertIn('isn’t in the list', d.fails('/voices', {'do': 'add', 'id': 'v-bad'})[1]); self.assertEqual(d.fails('/voices/file?id=../../x')[0], 404)


if __name__ == '__main__': unittest.main(verbosity=2)
