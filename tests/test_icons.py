#!/usr/bin/env python3
"""Icons in someone's own colours, and the shortcuts on a real Windows desktop. Run: python tests/test_icons.py"""
import base64, json, os, struct, subprocess, sys, tempfile, time, unittest, zlib
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import icons, suite, test_dashboard as T

THEME = {'main': '#3b4d8f', 'back': '#fdf0f4'}
def png(size):
    part = lambda kind, raw: struct.pack('>I', len(raw)) + kind + raw + struct.pack('>I', zlib.crc32(kind + raw)); return b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 0, 0, 0, 0)) + part(b'IDAT', zlib.compress(b''.join(b'\0' + bytes(size) for _ in range(size)))) + part(b'IEND', b'')
def drawn(): return {str(s): 'data:image/png;base64,' + base64.b64encode(png(s)).decode() for s in (*icons.SIZES, icons.PHONE)}


class IconTest(unittest.TestCase):
    def test_1_they_follow(self):
        d = T.Dashboard('Tom')
        try:
            green, phone = d.raw('/favicon.ico')[0], d.raw('/static/apple-touch-icon.png')[0]; self.assertEqual({k: d.api('/profile')['icon'][k] for k in ('key', 'ready')}, {'key': '', 'ready': True})
            got = d.api('/profile', {'theme': THEME})['icon']; self.assertFalse(got['ready']); self.assertTrue(got['key'].startswith('T-')); self.assertEqual(d.raw('/favicon.ico')[0], green)  # until the browser has drawn them
            self.assertIn('could not be read', d.fails('/profile/icons', {'key': got['key'], 'pictures': {**drawn(), '32': drawn()['16']}})[1]); self.assertFalse(d.api('/profile/icons', {'key': 'T-0000000000', 'pictures': drawn()})['icon']['ready'])
            self.assertTrue(d.api('/profile/icons', {'key': got['key'], 'pictures': drawn()})['icon']['ready']); ico = d.raw('/favicon.ico')[0]; self.assertEqual(struct.unpack('<HHH', ico[:6]), (0, 1, 6))
            for n, size in enumerate(icons.SIZES): w, h, _, _, _, bits, length, at = struct.unpack('<BBBBHHII', ico[6 + 16 * n:22 + 16 * n]); self.assertEqual((w, h, bits, ico[at:at + length]), (size % 256, size % 256, 32, png(size)))
            self.assertEqual(d.raw('/static/apple-touch-icon.png')[0], png(180)); self.assertIn(got['key'], d.raw('/')[0].decode()); self.assertIn('sizes="32x32"', d.raw('/')[0].decode())
            other = d.api('/profile', {'name': 'Bo'})['icon']; self.assertTrue(other['key'].startswith('B-')); self.assertFalse(other['ready']); d.api('/profile/icons', {'key': other['key'], 'pictures': drawn()})
            for _ in range(60):
                left = sorted(p.name for p in (d.data / 'profile').glob('icon-*'))
                if len(left) == 2: break
                time.sleep(.05)
            if os.name != 'nt': self.assertEqual(left, [f'icon-{other["key"]}.ico', f'icon-{other["key"]}.png'])
            d.api('/profile', {'name': 'Tom', 'theme': None}); self.assertEqual((d.raw('/favicon.ico')[0], d.raw('/static/apple-touch-icon.png')[0]), (green, phone))
        finally: d.close()

    @unittest.skipUnless(os.name == 'nt', 'Windows only')
    def test_2_the_desktop(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp); data = home / 'data'; data.mkdir(); (data / 'profile.json').write_text(json.dumps({'name': 'Tom', 'theme': THEME}), encoding='utf-8'); profile = suite.Profile(data, T.APP.parent / 'static' / 'icons')
            mine, own, other = home / 'Tom’s Dashboard.lnk', home / 'Control panel.lnk', home / 'Notes.lnk'; app = str(T.APP.parent / 'static' / 'icons' / 'T.ico')
            run = lambda script, **env: subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + script], env={**os.environ, **env}, capture_output=True, text=True, encoding='utf-8', check=True).stdout.strip()
            for path, icon in ((mine, app), (own, 'C:\\Windows\\notepad.exe'), (other, app)): run('$l=(New-Object -ComObject WScript.Shell).CreateShortcut($env:P);$l.TargetPath="C:\\Windows\\notepad.exe";$l.Arguments="--open";$l.IconLocation=$env:I+",0";$l.Save()', P=str(path), I=icon)
            look = lambda path: run('$l=(New-Object -ComObject WScript.Shell).CreateShortcut($env:P);$l.IconLocation+"|"+$l.Arguments', P=str(path)); (home / 'shortcuts.json').write_text(json.dumps([str(mine), str(own), str(home / 'gone.lnk')]), encoding='utf-8')
            self.assertTrue(icons.keep(profile, icons.key(profile), drawn())); self.assertTrue(icons.desktop(profile, home)); new = icons.file(profile, 'ico'); self.assertIn('icon-T-', new.name)
            self.assertEqual(look(mine).lower(), f'{new},0|--open'.lower()); self.assertEqual(look(own), 'C:\\Windows\\notepad.exe,0|--open'); self.assertEqual(look(other).lower(), f'{app},0|--open'.lower())  # only the ones the installer made
            profile.save({'theme': None}); self.assertTrue(icons.desktop(profile, home)); self.assertEqual(look(mine).lower(), f'{app},0|--open'.lower())


if __name__ == '__main__': unittest.main(verbosity=2)
