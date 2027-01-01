"""Finding a newer version, against a stand-in for GitHub on this PC.

Run: python tests/test_update.py
"""
import json, os, sys, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'dashboard')); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_dashboard as T, updates

VERSION = (Path(__file__).resolve().parent.parent / 'VERSION').read_text().strip()


class GitHub(BaseHTTPRequestHandler):
    asked, tag, assets, code = [], 'v0.0.1', [], 200
    def do_GET(self):
        GitHub.asked.append((self.path, {k.lower() for k in self.headers})); raw = json.dumps({'tag_name': GitHub.tag, 'assets': GitHub.assets}).encode()
        self.send_response(GitHub.code); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def log_message(self, *_): pass


class Updates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(('127.0.0.1', 0), GitHub); threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        os.environ['MEDIA_UPDATE_TEST'] = f'http://127.0.0.1:{cls.server.server_port}'; cls.d = T.Dashboard('Ann')
    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.server.shutdown()

    def test_versions(self):
        self.assertGreater(updates.numbers('v1.11.0'), updates.numbers('1.9.12')); self.assertEqual(updates.numbers('v1.2.3-beta'), (0, 0, 0)); self.assertEqual(updates.numbers(None), (0, 0, 0))
        self.assertEqual((T.APP.parent / 'core.py').read_text(encoding='utf-8').count(f"VERSION='{VERSION}'"), 1)

    def test_looking(self):
        look = lambda fresh='1': self.d.api('/update?fresh=' + fresh)
        self.assertEqual(GitHub.asked, []); got = look('0'); self.assertEqual((got['version'], got['latest'], got['newer'], got['can']), (VERSION, '0.0.1', False, False))
        look('0'); self.assertEqual(len(GitHub.asked), 1); self.assertEqual(GitHub.asked[0][0], '/repos/TomWhite95/YourMediaDashboard/releases/latest'); self.assertFalse({'cookie', 'referer', 'authorization'} & GitHub.asked[0][1])
        GitHub.tag = 'v99.0.0'; self.assertFalse(look('0')['newer']); got = look(); self.assertEqual((got['newer'], got['ready'], got['latest']), (True, False, '99.0.0'))  # its installer is still being built
        GitHub.assets = [{'name': 'YourMediaDashboardSetup.exe', 'state': 'uploaded'}]; self.assertTrue(look()['ready'])
        GitHub.code = 403; self.assertIn('can’t answer', self.d.fails('/update?fresh=1')[1]); GitHub.code = 200; GitHub.tag = 'nonsense'; self.assertFalse(look()['newer'])

    def test_only_at_this_pc(self):
        import urllib.error
        self.assertIn('nothing to open', self.d.fails('/control', {'open': 'update'})[1])
        with self.assertRaises(urllib.error.HTTPError) as caught: self.d.raw('/api/control', {'open': 'update'}, headers={'X-Forwarded-For': '203.0.113.9'})
        self.assertEqual(caught.exception.code, 403)


if __name__ == '__main__': unittest.main()
