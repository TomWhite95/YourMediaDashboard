#!/usr/bin/env python3
"""Friend pop-ups for several friends at once. Run: python tests/test_overlay.py"""
import json, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from test_dashboard import Dashboard

class OverlayFriends(unittest.TestCase):
    def test_popups(self):
        me, one, two = Dashboard('Alex'), Dashboard('Robin'), Dashboard('Sam')
        try:
            me.api('/friends/address', {'url': f'http://127.0.0.1:{me.peer}'}); ids = []
            for friend in (one, two):
                item = friend.add('Paper Comets'); friend.guide(item, [('Old news - Earlier', 5)])
                ids.append((friend, item, friend.api('/friends/accept', {'code': me.api('/friends/invite', {'name': 'x'})['code']})['friend']['id']))
            cookie = '; '.join(f'{c.name}={c.value}' for c in me.jar)
            run = subprocess.Popen(['node', str(Path(__file__).with_name('overlay_friends.mjs')), f'http://127.0.0.1:{me.port}/', cookie], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            first = json.loads(run.stdout.readline()); self.assertEqual(first['news'], []); self.assertIn('Linked with Robin and Sam', first['status']['text'])
            for friend, item, fid in ids:
                friend.progress(item, [('Old news - Earlier', 5), ('Fresh catch - Just now', 25)]); friend.api(f'/friends/{fid}/sync', {})
            run.stdin.write('\n'); run.stdin.flush(); second = json.loads(run.stdout.readline())
            self.assertEqual(sorted(n['who'] for n in second['news']), ['Robin', 'Sam'])
            for n in second['news']: self.assertEqual((n['title'], n['desc'], n['points'], n['avatar'][:18]), ('Fresh catch', 'Just now', 25, 'data:image/svg+xml'))
            run.stdin.close(); run.wait(10)
        finally:
            for d in (me, one, two): d.close()

if __name__ == '__main__': unittest.main()
