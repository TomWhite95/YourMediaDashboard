"""The browser demo's building blocks. The demo itself is built, and clicked through, with tools/demo.py. Run: python tests/test_demo.py"""
import datetime, re, sys, unittest, xml.dom.minidom
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tools/demo'), str(ROOT / 'tests')]; sys.dont_write_bytecode = True
import covers, demo, library


class Demo(unittest.TestCase):
    def test_works_in_any_folder(self):
        left = []
        for f in (ROOT / 'dashboard/static').rglob('*'):
            if f.suffix not in ('.js', '.css') or 'zxing' in f.parts or f.name == 'sw.js': continue
            text = demo.local(f.read_text(encoding='utf-8'), f.suffix == '.css')
            left += [(f.name, m) for m in re.findall(r'''["'`(]/(?:static|walkthrough|walkthrough-files|friends-walkthrough)/[^"'` ]{0,30}|src="/api/[^" ]{0,40}|location\.href='/[^']*''', text) if 'more/cover' not in m and 'startsWith' not in text[max(0, text.index(m) - 12):text.index(m)]]
        self.assertEqual(left, [])
        self.assertEqual(demo.local("import('/static/show/player.js')"), "import(new URL('static/show/player.js',document.baseURI).href)")

    def test_the_made_up_library(self):
        today = datetime.date(2027, 1, 2); rows = [r for t in (library.ROWS, library.LAST_YEAR, library.SAM, library.MAYA) for r in library.rows(t, today)]; self.assertGreater(len(rows), 55)
        self.assertEqual({t for t, _, _ in rows}, {'games', 'books', 'movies', 'shows'}); self.assertTrue(all(a['completed_date'] <= today.isoformat() for _, _, a in rows if a['status'] == 'Completed'))
        for t, title, _ in rows: xml.dom.minidom.parseString(covers.cover(t, title))
        self.assertEqual(covers.cover('games', 'Paper Comets'), covers.cover('games', 'Paper Comets'))   # the same every time


if __name__ == '__main__': unittest.main()
