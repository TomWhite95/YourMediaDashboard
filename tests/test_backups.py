"""Backups that make themselves, and putting one back."""
import json, os, sys, tempfile, time, unittest, zipfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dashboard'))
import autobackup as B
from stand_in_dav import start
from test_dashboard import Dashboard


class Rules(unittest.TestCase):
    def test_which_ones_stay(self):
        day = datetime(2026, 12, 31, 3, 0); names = [f'Your Media Dashboard {day - timedelta(days=n):%Y-%m-%d} 0300.zip' for n in range(60)]; gone = B.too_old(names + ['holiday.zip', 'Your Media Dashboard mine.zip'], 7, 4)
        stay = [n for n in names if n not in gone]; self.assertEqual(stay[:7], names[:7]); self.assertEqual(len(stay), 9); self.assertNotIn('holiday.zip', gone); self.assertEqual(B.too_old(names[:3], 7, 4), [])

    def test_when(self):
        B.kept = lambda: {}; now = 10 ** 9; d = {'on': True, 'every': 'day', 'looked': 0, 'last': {'at': now - 90000}, 'failed': None}
        self.assertTrue(B.due(d, now)); self.assertFalse(B.due({**d, 'looked': now - 100}, now)); self.assertFalse(B.due({**d, 'on': False}, now)); self.assertFalse(B.due({**d, 'every': 'update'}, now)); self.assertFalse(B.due({**d, 'every': 'week'}, now)); self.assertFalse(B.due({**d, 'failed': {'at': now - 60}}, now))

    def test_addresses(self):
        for bad in ('http://cloud.example.com/dav', 'ftp://x', '', 'https://a:b@c.de/', 'file:///C:/x'):
            with self.assertRaises(ValueError): B.web_connect(bad, 'ann', 'x')
        self.assertTrue(B.home_address('192.168.1.20')); self.assertTrue(B.home_address('nas')); self.assertFalse(B.home_address('example.com'))


class WholeThing(unittest.TestCase):
    def setUp(self): self.d = Dashboard('Ann'); self.to = Path(tempfile.mkdtemp())
    def tearDown(self): self.d.close()
    def no(self, path, body, part=''):
        try: self.d.api(path, body)
        except Exception as e: text = e.read().decode() if hasattr(e, 'read') else str(e); self.assertIn(part, text); return text
        self.fail('It should have said no')

    def test_folder_restore_and_undo(self):
        d = self.d; d.add('Doom', status='Completed', rating='5'); self.no('/more/backup/set', {'on': True}, 'Choose where'); self.no('/more/backup/set', {'folder': str(d.data)}, 'own folder'); self.no('/more/backup/set', {'folder': str(self.to / 'gone')}, 'isn’t there')
        (self.to / 'holiday.zip').write_bytes(b'mine'); d.api('/more/backup/set', {'folder': str(self.to), 'on': True}); self.assertTrue(d.api('/more/backup/run', {})['made']); name = d.api('/more/backup')['last']['name']
        self.assertEqual(sorted(x.name for x in self.to.iterdir()), [name, 'holiday.zip']); inside = zipfile.ZipFile(self.to / name).namelist(); self.assertFalse([x for x in inside if 'connections' in x or 'friend' in x or 'steam' in x])
        d.add('Later Game', status='Backlog'); self.assertEqual(d.api('/more/backup/look', {'where': 'folder', 'name': name})['entries'], 1); d.api('/more/backup/restore', {'where': 'folder', 'name': name})
        self.assertEqual([i['title'] for i in d.api('/items')['items']], ['Doom'])   # still signed in, too
        s = d.api('/more/backup'); self.assertTrue(s['on'] and s['undo']); d.api('/more/backup/undo', {}); self.assertEqual({i['title'] for i in d.api('/items')['items']}, {'Doom', 'Later Game'}); self.assertFalse(d.api('/more/backup')['undo'])

    def test_bad_ones_change_nothing(self):
        d = self.d; d.add('Doom'); d.api('/more/backup/set', {'folder': str(self.to), 'on': True}); name = 'Your Media Dashboard 2026-01-01 0300.zip'; good = d.api('/more/backup/run', {})['last']['name']; body = (self.to / good).read_bytes()
        for what, raw in (('cut off', body[:len(body) // 2]), ('not one', b'PK nothing')): (self.to / name).write_bytes(raw); self.no('/more/backup/restore', {'where': 'folder', 'name': name}, 'damaged')
        for extra in ('data/../../evil.txt', 'data/steam.json', 'data/connections.json', 'evil.py', 'data/assets/../x', 'C:/x'):
            with zipfile.ZipFile(self.to / name, 'w') as z: z.writestr('data/media.sqlite3', zipfile.ZipFile(self.to / good).read('data/media.sqlite3')); z.writestr(extra, 'x')
            self.no('/more/backup/restore', {'where': 'folder', 'name': name}, 'doesn’t belong')
        for bad in ('../x.zip', 'holiday.zip', None): self.no('/more/backup/look', {'where': 'folder', 'name': bad}, 'isn’t one')
        self.assertEqual(len(d.api('/items')['items']), 1)

    def test_drive_gone_is_said(self):
        d = self.d; d.add('Doom'); there = self.to / 'usb'; there.mkdir(); d.api('/more/backup/set', {'folder': str(there), 'on': True}); there.rmdir(); self.no('/more/backup/run', {}, 'plugged in'); self.assertIn('plugged in', d.api('/more/backup')['failed']['why'])
        there.mkdir(); d.api('/more/backup/run', {}); self.assertIsNone(d.api('/more/backup')['failed'])

    def test_web_folder(self):
        for move in (True, False):
            server, url, files, asked = start(move); d = self.d; d.add('Doom' + str(move))
            try:
                self.no('/more/backup/web', {'url': url, 'user': 'ann', 'secret': 'wrong'}, 'didn’t accept'); d.api('/more/backup/web', {'url': url, 'user': 'ann', 'secret': 'app-pass'}); r = d.api('/more/backup/run', {}); self.assertEqual(list(files), [r['last']['name']])
                self.assertNotIn('app-pass', json.dumps(d.api('/more/backup'))); rows = d.api('/more/backup/list')['files']; self.assertEqual(rows[0]['where'], 'web'); d.add('Later'); d.api('/more/backup/restore', rows[0]); self.assertNotIn('Later', [i['title'] for i in d.api('/items')['items']])
                d.api('/more/backup/web-off', {}); self.assertFalse(d.api('/more/backup')['web'])
            finally: server.shutdown()


if __name__ == '__main__': unittest.main()
