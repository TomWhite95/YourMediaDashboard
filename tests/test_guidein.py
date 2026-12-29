#!/usr/bin/env python3
"""Finished guides coming in, in every state people bring them. Run: python tests/test_guidein.py"""
import base64, io, json, os, sys, tempfile, time, unittest, zipfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import guidein, guides, noai, test_dashboard as T

PAGE = noai.page('Night Ferry', [noai.row(f'Thing {i}', 'Do it') for i in range(6)], 'completionist', 'neutral')['html']
read = lambda text, name='', before='': guidein.read(name, text.encode() if isinstance(text, str) else text, before)
inside = lambda r: base64.b64decode(r['data']).decode()


class Reading(unittest.TestCase):
    def good(self, r): self.assertTrue(r['whole'] and r['score']); self.assertEqual(r['game'], 'Night Ferry'); self.assertEqual(inside(r).strip(), PAGE.strip())
    def says(self, words, *a):
        with self.assertRaises(guidein.Problem) as e: read(*a)
        self.assertIn(words, str(e.exception))

    def test_every_way_it_arrives(self):
        self.good(read(PAGE, 'night-ferry-tracker.html')); self.good(read(PAGE, 'tracker.html.txt')); self.good(read(PAGE)); self.good(read(PAGE.replace('\n', '\r\n')))
        self.good(read(f'Here is your finished guide!\n\n```html\n{PAGE}```\n\nTell me if you want changes.')); self.good(read('\ufeff' + PAGE)); self.good(read(PAGE.encode('utf-16')))
        import html
        self.good(read(html.escape(PAGE)))
        z = io.BytesIO()
        with zipfile.ZipFile(z, 'w') as f: f.writestr('night-ferry-tracker.html', PAGE)
        r = read(z.getvalue(), 'x.zip'); self.good(r); self.assertTrue(r['filename'].endswith('.html'))

    def test_a_page_that_comes_in_pieces(self):
        cut = PAGE.index('GUIDE_DATA.achievements'); first = read('```html\n' + PAGE[:cut]); self.assertFalse(first['whole']); self.assertEqual(first['game'], 'Night Ferry')
        self.good(read(PAGE[cut:], '', first['text'])) if PAGE[:cut] == PAGE[:cut].rstrip() else None
        lines = PAGE.split('\n'); half = len(lines) // 2; first = read('\n'.join(lines[:half]))
        self.good(read('```html\n' + '\n'.join(lines[half:]) + '\n```\nThat is all of it.', '', first['text']))
        self.good(read('\n'.join(lines[half - 2:]), '', first['text']))  # the last two lines said again
        self.says('next part', 'hello', '', first['text']); third = read('\n'.join(lines[half:half + 40]), '', first['text']); self.assertFalse(third['whole']); self.good(read('\n'.join(lines[half + 40:]), '', third['text']))

    def test_plain_words_for_what_went_wrong(self):
        self.says('no guide in that', 'Hello, here is your guide!'); self.says('beginning is missing', PAGE[PAGE.index('<body>') + 6:]); self.says('PDF', b'%PDF-1.7 xxxx'); self.says('picture', b'\x89PNG\r\n\x1a\n' + b'0' * 50); self.says('rich text', '{\\rtf1 hello')
        self.says('quotation marks', PAGE.replace('lang="en"', 'lang=“en”')); self.says('example page', (guides.ROOT / 'shared' / 'hero-reference.html').read_bytes()); self.says('guide builder', guides.pack({'type': 'curated', 'voice': 'neutral'}))
        z = io.BytesIO()
        with zipfile.ZipFile(z, 'w') as f: f.writestr('word/document.xml', 'x')
        self.says('Word document', z.getvalue()); self.says('damaged', b'PK\x03\x04' + b'x' * 90)
        self.assertTrue(read(PAGE.replace('<main', '<!-- ... rest of the code stays the same --><main'))['gaps']); self.assertNotIn('gaps', read(PAGE))
        for f in (Path(guidein.__file__).parent / 'samples').glob('*.html'): r = read(f.read_bytes()); self.assertTrue(r['whole'] and r['score'] and r['game']); self.assertNotIn('gaps', r)

    def test_the_ai_is_told_how_to_hand_it_over(self):
        for ai in guides.AIS:
            files = guides.pack_files({'type': 'curated', 'voice': 'neutral'}, ai); self.assertIn('Never leave a part out', files['Project_Instructions.txt'].decode())
            hero = next(v for k, v in files.items() if k.startswith('hero-reference')).decode(); self.assertIn('SEEING CODE', hero[:400]); self.assertIn('data-add-dashboard', hero)
        self.assertIn('SEEING CODE', PAGE[:400]); self.assertIn('data-add-dashboard', PAGE)


class Finding(unittest.TestCase):
    def test_downloads(self):
        with tempfile.TemporaryDirectory() as folder:
            os.environ['MEDIA_LOOK_IN'] = folder; at = Path(folder); d = T.Dashboard('Ann')
            try:
                found = lambda: [(f['game'], f['name']) for f in d.api('/guides/found')['found']]; self.assertEqual(found(), [])
                (at / 'night-ferry-tracker.html').write_text(PAGE, encoding='utf-8'); (at / 'shop.html').write_text('<!DOCTYPE html><html><title>My order</title>' + 'x' * 900 + '</html>'); (at / 'notes.txt').write_text('private ' * 200); (at / 'half.html').write_text(PAGE[:20000], encoding='utf-8'); (at / 'photo.png').write_bytes(PAGE.encode())
                old = at / 'old-tracker.html'; old.write_text(PAGE + ' ', encoding='utf-8'); os.utime(old, (time.time() - 9 * 86400,) * 2)
                self.assertEqual(found(), [('Night Ferry', 'night-ferry-tracker.html')]); (at / 'night-ferry-tracker (1).html').write_text(PAGE, encoding='utf-8'); self.assertEqual(len(found()), 1)  # downloaded twice
                one = d.api('/guides/found')['found'][0]['id']; got = d.api('/guides/found/' + one); self.assertEqual(base64.b64decode(got['data']).decode(), PAGE)
                item = d.add('Night Ferry', status='Backlog'); d.api(f'/items/{item}/walkthrough', {'filename': got['filename'], 'data': got['data']}); d.api('/guides/found/' + one, {}, 'DELETE'); self.assertEqual(found(), [])
                (at / 'night-ferry-tracker (2).html').write_text(PAGE.replace('Thing 1', 'Thing One'), encoding='utf-8'); self.assertEqual(len(found()), 1)  # a newer version is news
                other = PAGE.replace('Night Ferry', 'Day Ferry').replace('night-ferry', 'day-ferry').replace('</body>', '<script type="application/json" id="hero-art-data">{}</script></body>'); (at / 'day-ferry-tracker.html').write_text(other.replace('\n', '\r\n'), encoding='utf-8', newline=''); self.assertEqual(len(found()), 2)
                twin = d.add('Day Ferry', status='Backlog'); d.api(f'/items/{twin}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(other.replace('id="hero-art-data">{}', 'id="hero-art-data">{"savedAt": "x"}').encode()).decode()}); self.assertEqual(len(found()), 1)  # a game has it already, with other artwork
                self.assertEqual(d.fails('/guides/found/../../x')[0], 404); self.assertEqual(d.fails('/guides/found/' + 'a' * 24)[0], 400)
                away = d.api('/guides/found', headers={'X-Forwarded-For': '203.0.113.9'}); self.assertEqual(away, {'here': False, 'found': []}); self.assertEqual(d.api('/guides/found/' + one, headers={'CF-Connecting-IP': '203.0.113.9'}), {'here': False, 'found': []})
                self.assertIn(f'http://127.0.0.1:{d.port}', d.api('/build/make', {'game': 'X', 'rows': [{'title': 'A', 'on': True}]})['html'])
            finally: d.close(); os.environ.pop('MEDIA_LOOK_IN')


class OnlyThere(unittest.TestCase):
    def test_nowhere_else(self):
        """Issue 81: Downloads is only looked in while "Add one I already have" is open, and nothing about it turns up on another page."""
        static = Path(__file__).resolve().parents[1] / 'dashboard/static'; text = {f.name: f.read_text(encoding='utf-8') for f in static.glob('*.js')}
        self.assertEqual([n for n, t in text.items() if 'guides/found' in t], ['guidein.js']); self.assertFalse([n for n, t in text.items() if 'finished guide is waiting' in t or 'guideBanner' in t]); self.assertIn("if(state.page!=='add-guide')return;", text['guidein.js'])


if __name__ == '__main__': unittest.main()
