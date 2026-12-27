#!/usr/bin/env python3
"""Dark mode, a guide's own colours, and the artwork editor. Needs Node for the half that runs inside guides. Run: python tests/test_look.py"""
import base64, json, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'dashboard')]
import guides, shelf, theme, test_dashboard as T

STATIC = ROOT / 'dashboard' / 'static'
LOOK = (STATIC / 'look.js').read_text(encoding='utf-8')
HERO = (ROOT / 'guide-builder' / 'shared' / 'hero-reference.html').read_text(encoding='utf-8')
PAGE = '<!DOCTYPE html><html lang="en" data-code="gun" data-game="Lanterns of Vell"><head><title>t</title><style>:root{--accent:#a3304f;--page:#fbf5ef}body{background:var(--page)}</style></head><body><main>MINE</main>%s</body></html>'


def rgb(value): return tuple(bytes.fromhex(value.lstrip('#')[:6]))
def contrast(a, b): low, high = sorted((theme.luminance(rgb(a)), theme.luminance(rgb(b)))); return (high + .05) / (low + .05)


class Colours(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_two_halves_agree(self):
        """The dashboard darkens its pages in Python, a guide darkens itself in JavaScript. Same rules, same result, to the letter."""
        sheets = [(STATIC / n).read_text(encoding='utf-8') for n in ('styles.css', 'suite.css')] + [HERO] + [f.read_text(encoding='utf-8') for f in sorted((ROOT / 'guides').glob('*.html'))[:6]]
        sheets.append('.a{color:rgb(10 20 30 / 50%);background:url("a;b{c}.png") #fff}/* x{color:#fff} */.star{color:#ddccbb;fill:#eee}@media print{.b{border:1px solid black}}')
        script = LOOK + ';const s=JSON.parse(require("fs").readFileSync(0,"utf8"));process.stdout.write(JSON.stringify(s.map(x=>window.GuideLook.css(x,{dark:true}))))'
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / 'run.cjs'; file.write_text('globalThis.window={};\n' + script, encoding='utf-8')
            out = subprocess.run(['node', str(file)], input=json.dumps(sheets).encode(), capture_output=True); self.assertEqual(out.returncode, 0, out.stderr.decode()[-800:])
        for mine, theirs in zip(sheets, json.loads(out.stdout)): self.assertEqual(theme.dark(mine), theirs)

    def test_readable_after_dark(self):
        """In the creator's colours and in odd ones, words stay well apart from what is behind them."""
        source = (STATIC / 'styles.css').read_text(encoding='utf-8')
        for look in (None, {'main': '#3b5bdb', 'back': '#eef3ff'}, {'main': '#c2185b', 'back': '#fff0f6'}, {'main': '#111111', 'back': '#ffffff'}, {'main': '#e0b000', 'back': '#fffbe6'}):
            sheet = theme.wear(source, look, 'dark'); value = lambda n: re.search(rf'--{n}:(#[0-9a-fA-F]{{6}}|#[0-9a-fA-F]{{3}})\b', sheet).group(1)
            full = lambda n: (lambda v: v if len(v) == 7 else '#' + ''.join(c * 2 for c in v[1:]))(value(n))
            for behind in ('cream', 'paper', 'white', 'light', 'sage-soft'):
                self.assertLess(theme.luminance(rgb(full(behind))), .06, (look, behind))
                for words in ('ink-tx', 'muted-tx', 'green-tx', 'green-dark-tx'): self.assertGreater(contrast(full(behind), full(words)), 4.5, (look, behind, words))
        for name, (soft, words) in shelf.NIGHT.items(): self.assertIn(name, shelf.TONES); self.assertGreater(contrast(soft, words), 5, name)
        self.assertEqual(set(shelf.NIGHT), set(shelf.TONES))

    def test_light_stays_as_it_was(self):
        source = (STATIC / 'styles.css').read_text(encoding='utf-8'); self.assertEqual(theme.wear(source, None, 'light'), source)
        both = theme.wear(source, None, 'auto'); self.assertTrue(both.startswith(source)); self.assertIn('@media (prefers-color-scheme:dark){', both)
        self.assertEqual([theme.mode(x) for x in ('dark', 'auto', 'DARK', None, 3)], ['dark', 'auto', 'light', 'light', 'light'])


class Guides(unittest.TestCase):
    def test_one_look_everywhere(self):
        """The guide builder and every guide here carry the same finished code."""
        self.assertIn(LOOK, HERO); fresh = [HERO[a:b] for a, b in guides._sections(HERO)]; empty = lambda t: guides.ART_DATA.sub(r'\1{}\3', t)
        for file in [*(ROOT / 'guides').glob('*.html'), *(ROOT / 'dashboard' / 'samples').glob('*.html')]:
            page = file.read_text(encoding='utf-8'); self.assertEqual([empty(page[a:b]) for a, b in guides._sections(page)], [empty(t) for t in fresh], file.name); self.assertIn('data-look-open>Dark mode', page, file.name)

    def test_an_older_guide_is_renewed(self):
        styles, dialog, script = [HERO[a:b] for a, b in guides._sections(HERO)]; art = '{"savedAt":"2026-01-01T10:00:00.000Z","wall":"data:image/jpeg;base64,/9j/AAAA"}'
        old = PAGE % ('<style>' + styles.replace('.art-stage', '.old') + '</style>' + dialog.replace(' data-art-version="2"', '').replace('data-guide>{}<', 'data-guide>' + art + '<') + '<script>' + script.replace('GuideLook', 'Older') + 'rest()</script>')
        new = guides.renew(old); self.assertIn(art, new); self.assertIn('data-art-version="2"', new); self.assertIn('GuideLook', new); self.assertIn('MINE', new); self.assertIn('rest()', new)
        self.assertEqual(guides.renew(new), new); later = new.replace('data-art-version="2"', 'data-art-version="9"'); self.assertEqual(guides.renew(later), later)
        for other in (PAGE % '', old.replace('/* ===== ART IMPORT END (script)', '/* gone'), old + old, old.replace('const HeroArt = ', 'const Mine = ')): self.assertEqual(guides.renew(other), other)

    def test_in_the_dashboard(self):
        d = T.Dashboard('Ada')
        try:
            css = lambda q='': d.raw('/static/styles.css' + q)[0].decode(); plain = css(); self.assertNotIn('color-scheme:dark', plain)
            self.assertEqual(d.api('/profile')['mode'], 'light'); self.assertEqual(d.api('/profile', {'mode': 'sepia'})['mode'], 'light')
            self.assertEqual(d.api('/profile', {'mode': 'dark'})['mode'], 'dark'); self.assertEqual(d.api('/status')['look'], 'dark')
            home = d.raw('/')[0].decode(); self.assertIn('data-mode="dark" style="color-scheme:dark"', home); link = re.search(r'/static/styles\.css(\?[^"]*)', home).group(1); self.assertIn('color-scheme:dark', css(link.replace('&amp;', '&')))
            item = d.add('Lanterns of Vell'); send = lambda page: d.api(f'/items/{item}/walkthrough', {'filename': 'gun-tracker.html', 'data': base64.b64encode(page.encode()).decode()})
            def served():
                frame = re.search(r'src="(/walkthrough-files/[^"]+)"', d.raw(f'/walkthrough/{item}')[0].decode()).group(1); return d.raw(frame)[0].decode()
            send(PAGE % ''); page = served(); self.assertLess(page.index('GuideLookHost'), page.index('</head>')); self.assertIn('"mode": "dark"', page); self.assertIn('"guides": false', page); self.assertIn('id="guide-look"', d.raw(f'/walkthrough/{item}')[0].decode())
            d.api('/profile', {'guide_colours': True, 'theme': {'main': '#3b5bdb', 'back': '#eef3ff'}}); page = served(); self.assertIn('"guides": true', page); self.assertIn('"main": "#3b5bdb"', page)
            # how the artwork is placed is kept with it, and nothing but short words and numbers
            send(PAGE % '<script type="application/json" id="hero-art-data" data-guide>{}</script>'); art = {'savedAt': '2026-12-26T10:00:00.000Z', 'wall': 'data:image/jpeg;base64,/9j/AAAA'}; kept = lambda: json.loads(guides.ART_DATA.search(served()).group(2))
            good = {'sx': 24, 'look': 'black', 'tint': '#aabbcc', 'at': {'x': .1, 'y': -.5, 'w': 1.2, 'flip': True}}
            d.api(f'/items/{item}/guide-art', {'art': {**art, 'logo': 'data:image/png;base64,iVBOR', 'set': {**good, 'bad': '</script>', 'Bad': 1, 'big': 1e9, 'list': [1]}}}); self.assertEqual(kept()['set'], good)
            d.raw(f'/api/items/{item}/guide-art', {'art': {**art, 'wall': 'data:image/jpeg;base64,/9j/BBBB'}}, headers={'X-Found-Art': 'wall'}); now = kept()   # found with the search window: a new picture starts in its own place
            self.assertEqual((now['wall'][-4:], now['logo'][-5:], now['set']), ('BBBB', 'iVBOR', {k: v for k, v in good.items() if k != 'at'}))
            d.api(f'/items/{item}/guide-art', {'art': {'savedAt': art['savedAt']}}); self.assertNotIn('wall', kept()); self.assertNotIn('set', kept())
        finally: d.close()


if __name__ == '__main__': unittest.main()
