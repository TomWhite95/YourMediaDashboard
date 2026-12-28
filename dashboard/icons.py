"""The icons in someone's own colours: browser tab, phone and desktop.

The drawing is an SVG, which theme.py recolours. The browser turns that into pictures (static/icons.js) and hands them over, and they
are kept next to the profile picture. Until then, or with the original colours, the ready-made ones are used.
"""
import base64, hashlib, json, os, re, struct, subprocess, threading
from pathlib import Path

SIZES, PHONE = (16, 24, 32, 48, 64, 256), 180
NAME = re.compile(r'icon-([A-Z0-9]|star)-[0-9a-f]{10}\.(ico|png)')
LOCK = threading.Lock()


def key(profile):
    """Which drawing this is, by its letter and colours. '' with the original colours."""
    look = profile.get()['theme']; letter = profile.icon('svg').stem
    return f'{letter}-' + hashlib.sha256(json.dumps([letter, look, 1], sort_keys=True).encode()).hexdigest()[:10] if look else ''


def file(profile, kind):
    """The picture to use for 'ico' or 'png'."""
    name = key(profile); own = profile.images / f'icon-{name}.{kind}'
    return own if name and own.is_file() else profile.icon(kind)


def ready(profile): name = key(profile); return not name or all((profile.images / f'icon-{name}.{k}').is_file() for k in ('ico', 'png'))


def picture(value, size):
    raw = base64.b64decode(re.sub(r'^data:image/png;base64,', '', value if isinstance(value, str) and len(value) < 400000 else ''), validate=True)
    if raw[:8] != b'\x89PNG\r\n\x1a\n' or raw[12:16] != b'IHDR' or struct.unpack('>II', raw[16:24]) != (size, size): raise ValueError('That icon isn’t the right size.')
    return raw


def bundle(pictures):
    """PNG pictures as one .ico file. Windows takes them as they are."""
    out, at = struct.pack('<HHH', 0, 1, len(pictures)), 6 + 16 * len(pictures)
    for size, raw in pictures: out += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(raw), at); at += len(raw)
    return out + b''.join(raw for _, raw in pictures)


def keep(profile, name, sent):
    """Saves what the browser drew, if it's for the colours that are chosen now."""
    if not name or name != key(profile): return False
    sent = sent if isinstance(sent, dict) else {}
    try: small = [(s, picture(sent.get(str(s)), s)) for s in SIZES]; phone = picture(sent.get(str(PHONE)), PHONE)
    except ValueError: raise ValueError('Those icons could not be read.')
    with LOCK:
        profile.images.mkdir(parents=True, exist_ok=True)
        for kind, raw in (('ico', bundle(small)), ('png', phone)):
            path = profile.images / f'icon-{name}.{kind}'; temp = path.with_suffix('.tmp'); temp.write_bytes(raw); temp.replace(path)
    return True


def tidy(profile):
    """Icons in colours that aren't used any more. Kept while a shortcut may still point at them: called after those have been changed."""
    now = key(profile)
    for path in profile.images.glob('icon-*') if profile.images.is_dir() else []:
        if NAME.fullmatch(path.name) and f'icon-{now}.' not in path.name:
            try: path.unlink()
            except OSError: pass


# Only the shortcuts that the installer wrote down, and only where they have the dashboard's own icon. The new address is another file
# name each time, because Windows remembers pictures by their address.
SCRIPT = r'''$ErrorActionPreference='Stop';$shell=New-Object -ComObject WScript.Shell
foreach($path in (ConvertFrom-Json $env:YMD_LINKS)){try{if(Test-Path -LiteralPath $path){$link=$shell.CreateShortcut($path)
if($link.IconLocation -match '\\static\\icons\\[A-Za-z0-9]+\.ico(,0)?$' -or $link.IconLocation -match '\\profile\\icon-[A-Za-z0-9-]+\.ico(,0)?$'){if($link.IconLocation -ne ($env:YMD_ICON+',0')){$link.IconLocation=$env:YMD_ICON+',0';$link.Save()}}}}catch{}}'''


def desktop(profile, home):
    """Points the desktop and Start menu shortcuts at today's icon. Windows only. True when nothing went wrong."""
    try: links = json.loads((Path(home) / 'shortcuts.json').read_text(encoding='utf-8-sig'))
    except (OSError, ValueError): links = []
    links = [p for p in links if isinstance(p, str) and p.lower().endswith('.lnk')] if isinstance(links, list) else []
    if os.name != 'nt' or not links: return False
    try: return subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', SCRIPT], env={**os.environ, 'YMD_LINKS': json.dumps(links), 'YMD_ICON': str(file(profile, 'ico'))}, capture_output=True, timeout=40, creationflags=0x08000000).returncode == 0
    except (OSError, subprocess.SubprocessError): return False


def settle(profile, home):
    """After the colours or the name changed: shortcuts first, then the old pictures."""
    def work():
        with LOCK:
            if not ready(profile): return
            if desktop(profile, home) or os.name != 'nt': tidy(profile)
    threading.Thread(target=work, daemon=True).start()
