#!/usr/bin/env python3
"""Builds YourMediaDashboardSetup.exe. Works on Windows, Linux and macOS.

  python tools/build.py                        everything
  python tools/build.py --no-overlay           a much smaller installer without the game overlay
  python tools/build.py --electron FOLDER      use an unzipped Electron for Windows you already have
  python tools/build.py --bundle-python        put Python inside, so installing needs no internet
  python tools/build.py --no-phone             leave out the phone link
  python tools/build.py --phone FILE           use a phone link you have already built

Needs Node 22.13+, npm, Go 1.27+ and Python 3.10+.
"""
import argparse, hashlib, json, os, shutil, struct, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / 'VERSION').read_text().strip()
# Pinned downloads. Change the version and the fingerprint together; both are on the python.org release page.
PYTHON = {'url': 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip',
          'sha256': '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'}
NODE = 'node-win-x64@22.24.0'          # the official node.exe, as published on npm
NODE_SHA256 = 'f691be7921d1e32d13307f3ed4ef16958d2ea36b69586c5a51043cbd220ca825'
ELECTRON = '45.8.2'
PHONE_LINK = 'Your Media Dashboard Phone Link.exe'   # the name Windows Firewall shows, if it asks
MAGIC = b'MSUITE01'
WINDOWS = os.name == 'nt'


def run(*args, cwd=ROOT, env=None, quiet=False):
    print('>', ' '.join(map(str, args)), flush=True)
    # npm and npx are .cmd files on Windows
    if WINDOWS and args[0] in ('npm', 'npx'): args = (args[0] + '.cmd', *args[1:])
    return subprocess.run([str(a) for a in args], cwd=cwd, env={**os.environ, **(env or {})}, check=True, stdout=subprocess.PIPE if quiet else None, text=True).stdout


def fetch(url, sha256):
    raw = urllib.request.urlopen(url, timeout=120).read()
    if hashlib.sha256(raw).hexdigest() != sha256: raise SystemExit('Fingerprint mismatch: ' + url)
    return raw


def licences(modules):
    """The licence of everything that ends up inside the phone link, in one file."""
    found = {}
    decoder, text, at = json.JSONDecoder(), modules, 0
    while (at := len(text) - len(text[at:].lstrip())) < len(text):
        package, at = decoder.raw_decode(text, at); module = package.get('Module') or {}
        if module.get('Dir') and not module.get('Main'): found[module['Path']] = (module.get('Version', ''), Path(module['Dir']))
    parts = []
    for name, (version, folder) in sorted(found.items()):
        texts = [p for p in sorted(folder.iterdir()) if p.is_file() and p.name.upper().split('.')[0].split('-')[0] in ('LICENSE', 'LICENCE', 'COPYING', 'NOTICE', 'PATENTS', 'COPYRIGHT')]
        if not texts: raise SystemExit('No licence found for ' + name)
        parts.append(f'{"=" * 78}\n{name} {version}\n{"=" * 78}\n' + '\n'.join(p.read_text(encoding='utf-8', errors='replace').strip() for p in texts) + '\n')
    return 'The phone link is built from the software below. Each part keeps its own licence.\n\n' + '\n'.join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--no-overlay', action='store_true'); ap.add_argument('--electron', type=Path); ap.add_argument('--bundle-python', action='store_true')
    ap.add_argument('--no-phone', action='store_true'); ap.add_argument('--phone', type=Path)
    ap.add_argument('--out', type=Path, default=ROOT / 'build'); args = ap.parse_args()
    out = args.out.resolve(); out.mkdir(parents=True, exist_ok=True)

    run('npm', 'ci', '--no-audit', '--no-fund', cwd=ROOT / 'wishlist'); run('npm', 'run', '-s', 'build', cwd=ROOT / 'wishlist')

    with tempfile.TemporaryDirectory(prefix='your-media-dashboard-') as temp:
        temp = Path(temp); files = []  # (path in the installer, file on disk)
        def add(folder, name): files.extend((f'{name}/{p.relative_to(folder).as_posix()}', p) for p in sorted(folder.rglob('*')) if p.is_file() and '__pycache__' not in p.parts)
        files += [('dashboard/' + p.name, p) for p in sorted((ROOT / 'dashboard').glob('*.py'))]
        add(ROOT / 'dashboard' / 'static', 'dashboard/static'); add(ROOT / 'dashboard' / 'samples', 'dashboard/samples'); add(ROOT / 'dashboard' / 'services', 'dashboard/services'); add(ROOT / 'guide-builder', 'dashboard/guide-builder'); add(ROOT / 'wishlist' / 'dist', 'wishlist')

        inside = {name for name, _ in files}
        for needed in ('dashboard/app.py', 'dashboard/web_builder.py', 'dashboard/builder.py', 'dashboard/static/show/player.js', 'dashboard/static/zxing/reader.wasm', 'dashboard/core.py', 'dashboard/guide-builder/packs/dares-1.txt', 'dashboard/services/rebrickable.json', 'dashboard/samples/shadow-of-mordor-tracker.html', 'dashboard/guide-builder/shared/GAMERSCORE-CONTRACT.md', 'dashboard/guide-builder/no-ai/tracker.js', 'dashboard/guide-builder/no-ai/pad.js', 'dashboard/guide-builder/episodes/episodes.js', 'dashboard/static/index.html', 'wishlist/server.mjs'):
            if needed not in inside: raise SystemExit('Missing from the installer: ' + needed)

        packed = run('npm', 'pack', NODE, '--silent', '--pack-destination', temp, quiet=True).strip().splitlines()[-1]
        shutil.unpack_archive(temp / packed, temp / 'node')
        node = temp / 'node' / 'package' / 'bin' / 'node.exe'
        if hashlib.sha256(node.read_bytes()).hexdigest() != NODE_SHA256: raise SystemExit('Unexpected node.exe')
        files.append(('node/node.exe', node))

        if args.bundle_python:
            target = temp / 'python'; target.mkdir(); archive = temp / 'python.zip'; archive.write_bytes(fetch(**PYTHON))
            shutil.unpack_archive(archive, target); (target / 'your-media-dashboard.txt').write_text(PYTHON['sha256']); add(target, 'python')

        if not args.no_overlay:
            electron = args.electron
            if not electron:
                electron = temp / 'electron'
                run('npm', 'install', '--no-audit', '--no-fund', '--no-save', '--prefix', temp / 'get', f'electron@{ELECTRON}', env={'npm_config_platform': 'win32', 'npm_config_arch': 'x64', 'ELECTRON_INSTALL_PLATFORM': 'win32', 'ELECTRON_INSTALL_ARCH': 'x64'})
                electron = temp / 'get' / 'node_modules' / 'electron' / 'dist'
                # npm may skip install scripts, so fetch the runtime directly when it is not there yet
                if not (electron / 'electron.exe').is_file(): run('node', 'install.js', cwd=electron.parent, env={'npm_config_platform': 'win32', 'npm_config_arch': 'x64'})
                if not (electron / 'electron.exe').is_file(): raise SystemExit('Electron for Windows was not downloaded. Unzip it yourself and pass --electron FOLDER.')
            run('npm', 'ci', '--no-audit', '--no-fund', '--os=win32', '--cpu=x64', cwd=ROOT / 'overlay')
            run('node', 'package.mjs', electron.resolve(), temp / 'overlay', cwd=ROOT / 'overlay'); add(temp / 'overlay', 'overlay')

        if not args.no_phone:
            link = args.phone
            if not link:
                link = out / PHONE_LINK; env = {'GOOS': 'windows', 'GOARCH': 'amd64', 'CGO_ENABLED': '0', 'GOFLAGS': '-mod=readonly'}
                run('go', 'build', '-trimpath', '-ldflags', '-H windowsgui -s -w', '-o', link, '.', cwd=ROOT / 'phone', env=env)
                (temp / 'LICENSES.txt').write_text(licences(run('go', 'list', '-deps', '-json=Module', '.', cwd=ROOT / 'phone', env=env, quiet=True)), encoding='utf-8'); files.append(('phone/LICENSES.txt', temp / 'LICENSES.txt'))
            files.append(('phone/' + PHONE_LINK, link))

        print(f'Packing {len(files)} files', flush=True)
        archive = temp / 'payload.zip'
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.writestr('manifest.json', json.dumps({'version': VERSION, 'python': PYTHON}))
            for name, path in files:
                info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED; info.external_attr = 0o644 << 16
                with path.open('rb') as src, z.open(info, 'w') as dst: shutil.copyfileobj(src, dst, 1 << 20)

        stub = temp / 'stub.exe'
        run('go', 'build', '-trimpath', '-ldflags', f'-H windowsgui -s -w -X main.version={VERSION}', '-o', stub, '.', cwd=ROOT / 'installer', env={'GOOS': 'windows', 'GOARCH': 'amd64', 'CGO_ENABLED': '0'})
        result = out / 'YourMediaDashboardSetup.exe'
        with result.open('wb') as f:
            f.write(stub.read_bytes())
            with archive.open('rb') as z: shutil.copyfileobj(z, f, 1 << 20)
            f.write(struct.pack('<Q', archive.stat().st_size) + MAGIC)
    digest = hashlib.sha256()
    with result.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): digest.update(block)
    (out / 'YourMediaDashboardSetup.exe.sha256').write_text(f'{digest.hexdigest()}  YourMediaDashboardSetup.exe\n')
    print(f'\n{result}  {result.stat().st_size / 1e6:.1f} MB\nSHA-256 {digest.hexdigest()}')


if __name__ == '__main__': main()
