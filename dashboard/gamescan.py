"""EXPERIMENTAL. Finds the games that are on this PC already: GOG and Epic by the small files they leave, ROMs by file and folder names, and a folder
with one folder for each game. It only reads names and those small files. Nothing is opened, moved, changed or sent anywhere, and it only looks where
it's told to.
"""
import json, os, re, shutil, sqlite3, sys, tempfile
from pathlib import Path

MOST, DEEP = 6000, 6
JUNK = re.compile(r'\b(?:soundtrack|ost|demo|dedicated server|sdk|redistributables?|redist|launcher|benchmark|mod tools?|editor|art ?book|wallpapers?|manuals?|goodies|artbook|playtest|beta|test server|proton|runtime|directx|vcredist|unreal engine|galaxy)\b', re.I)

# What a file's ending says about its console. Those used by several go by the folder's name.
ENDS = {'nes': 'NES', 'fds': 'NES', 'unf': 'NES', 'sfc': 'SNES', 'smc': 'SNES', 'n64': 'Nintendo 64', 'z64': 'Nintendo 64', 'v64': 'Nintendo 64', 'gb': 'Game Boy', 'gbc': 'Game Boy Color', 'gba': 'Game Boy Advance', 'nds': 'Nintendo DS',
        '3ds': 'Nintendo 3DS', 'cia': 'Nintendo 3DS', 'gcm': 'GameCube', 'gcz': 'GameCube', 'rvz': 'GameCube', 'wbfs': 'Wii', 'wad': 'Wii', 'wux': 'Wii U', 'wua': 'Wii U', 'nsp': 'Nintendo Switch', 'xci': 'Nintendo Switch', 'sms': 'Master System',
        'gg': 'Game Gear', 'md': 'Mega Drive', 'gen': 'Mega Drive', 'smd': 'Mega Drive', '32x': 'Mega Drive 32X', 'gdi': 'Dreamcast', 'cdi': 'Dreamcast', 'pce': 'PC Engine', 'ngp': 'Neo Geo Pocket', 'ngc': 'Neo Geo Pocket', 'ws': 'WonderSwan', 'wsc': 'WonderSwan',
        'a26': 'Atari 2600', 'a78': 'Atari 7800', 'lnx': 'Atari Lynx', 'j64': 'Atari Jaguar', 'd64': 'Commodore 64', 't64': 'Commodore 64', 'prg': 'Commodore 64', 'adf': 'Amiga', 'ipf': 'Amiga', 'lha': 'Amiga', 'tap': 'ZX Spectrum', 'tzx': 'ZX Spectrum', 'z80': 'ZX Spectrum', 'vpk': 'PS Vita', 'pbp': 'PSP', 'cso': 'PSP', 'vb': 'Virtual Boy', 'col': 'ColecoVision', 'int': 'Intellivision'}
SHARED = {'iso', 'bin', 'cue', 'img', 'chd', 'zip', '7z', 'rar', 'mdf', 'nrg', 'ccd', 'm3u', 'ecm', 'pkg'}
FOLDERS = ((r'\b(?:ps ?2|playstation ?2)\b', 'PlayStation 2'), (r'\b(?:ps ?3|playstation ?3)\b', 'PlayStation 3'), (r'\b(?:ps ?4|playstation ?4)\b', 'PlayStation 4'), (r'\bps ?vita\b|\bvita\b', 'PS Vita'), (r'\bpsp\b', 'PSP'), (r'\b(?:psx|ps ?1|playstation(?: ?1)?)\b', 'PlayStation'),
           (r'\bwii ?u\b', 'Wii U'), (r'\bwii\b', 'Wii'), (r'\b(?:game ?cube|gcn?|ngc)\b', 'GameCube'), (r'\b(?:nintendo ?64|n64)\b', 'Nintendo 64'), (r'\b(?:snes|super nintendo|super famicom|sfc)\b', 'SNES'), (r'\b(?:nes|famicom)\b', 'NES'), (r'\b(?:gba|game ?boy advance)\b', 'Game Boy Advance'), (r'\b(?:gbc|game ?boy colou?r)\b', 'Game Boy Color'),
           (r'\b(?:gb|game ?boy)\b', 'Game Boy'), (r'\b(?:3ds)\b', 'Nintendo 3DS'), (r'\b(?:nds|nintendo ds|ds)\b', 'Nintendo DS'), (r'\bswitch\b', 'Nintendo Switch'), (r'\b(?:dreamcast|dc)\b', 'Dreamcast'), (r'\bsaturn\b', 'Saturn'), (r'\b(?:mega ?cd|sega ?cd)\b', 'Mega-CD'), (r'\b32x\b', 'Mega Drive 32X'), (r'\b(?:mega ?drive|genesis)\b', 'Mega Drive'), (r'\bmaster ?system\b', 'Master System'), (r'\bgame ?gear\b', 'Game Gear'),
           (r'\b(?:xbox ?360|x360)\b', 'Xbox 360'), (r'\bxbox\b', 'Xbox'), (r'\b(?:mame|arcade|fba|fbneo|cps\d?)\b', 'Arcade'), (r'\bneo ?geo\b', 'Neo Geo'), (r'\b(?:3do)\b', '3DO'), (r'\bamiga\b', 'Amiga'), (r'\b(?:c64|commodore)\b', 'Commodore 64'), (r'\b(?:zx|spectrum)\b', 'ZX Spectrum'), (r'\bdos\b', 'PC (DOS)'), (r'\bscumm ?vm\b', 'PC (DOS)'))
NOT_GAMES = re.compile(r'^\[bios\]|\bbios\b|^scph|\bfirmware\b|\b(?:update|dlc|patch)\b(?=[^()]*[)\]])|\(\s*(?:program|test program)\s*\)', re.I)
CONSOLES = sorted({*ENDS.values(), *(n for _, n in FOLDERS)})


def plain(title): return re.sub(r'[^a-z0-9]+', '', str(title).lower())


def rom_title(name):
    """'Rush 2 - Extreme Racing USA (Europe) (En,Fr).z64' -> 'Rush 2: Extreme Racing USA'"""
    t = re.sub(r'\s*[(\[{][^)\]}]*[)\]}]', ' ', name.replace('_', ' ')); t = re.sub(r'^\s*\d{3,4}\s*[-.]\s+', '', t); t = re.sub(r'\b(?:v|rev)\s?\d[\d.]*\b', ' ', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip(' .-'); m = re.match(r'^(.*?),\s*(The|A|An|Les?|La|Der|Die|Das)\b(.*)$', t)
    if m: t = f'{m[2]} {m[1]}{m[3]}'
    if '.' in t and ' ' not in t: t = t.replace('.', ' ')
    return re.sub(r'\s+-\s+', ': ', t, count=1).strip()


def part_of_several(name): return re.sub(r'\s*[(\[](?:dis[ck]|cd|side|track|part|tape)\s*[\w ]*?(?:of\s*\d+)?[)\]]', '', name, flags=re.I)


def console_for(path, root):
    """(console, sure). path: a file under root."""
    end = path.suffix.lower().lstrip('.')
    for folder in [*reversed(path.relative_to(root).parts[:-1]), root.name]:
        words = re.sub(r'[_\-.]+', ' ', folder).lower()
        for pattern, name in FOLDERS:
            if re.search(pattern, words): return name, True
        if folder == root.name: break
    return (ENDS[end], True) if end in ENDS else ('', False)


def walk(root, deep=DEEP):
    """Files under a folder, never following a link out of it, and never the whole PC."""
    todo, seen = [(root, 0)], 0
    while todo:
        folder, n = todo.pop()
        try: rows = sorted(os.scandir(folder), key=lambda e: e.name.lower())
        except OSError: continue
        for e in rows:
            seen += 1
            if seen > MOST * 20: return
            try:
                if e.is_symlink() or e.name.startswith(('.', '$')): continue
                if e.is_dir(follow_symlinks=False):
                    if n < deep: todo.append((Path(e.path), n + 1))
                elif e.is_file(follow_symlinks=False): yield Path(e.path)
            except OSError: continue


def checked(folder):
    """The folder somebody chose, as long as it's one to look through."""
    p = Path(os.path.expandvars(str(folder or '').strip().strip('"')))
    if not p.is_absolute(): raise ValueError('Choose the folder your games are in.')
    try: p = p.resolve(strict=True)
    except OSError: raise ValueError('That folder isn’t there. Is the drive plugged in?') from None
    if not p.is_dir(): raise ValueError('That is a file. Choose the folder it’s in.')
    low = str(p).lower().replace('\\', '/').rstrip('/')
    if p.parent == p or re.fullmatch(r'[a-z]:/(?:windows|users|program files(?: \(x86\))?)|/|/home|/usr|/etc', low) or low.startswith(('c:/windows/', '/etc/', '/usr/')): raise ValueError('That’s too much to look through. Choose the folder with your games in it.')
    return p


def roms(folder):
    root = checked(folder); found = {}; unsure = {}
    for f in walk(root):
        end = f.suffix.lower().lstrip('.')
        if end not in ENDS and end not in SHARED or NOT_GAMES.search(f.stem): continue
        if end in ('md', 'int', 'col', 'prg', 'bin', 'pkg', 'wad', 'img', 'tap') and f.stem.lower() in ('readme', 'license', 'changelog', 'config'): continue
        if end == 'md' and f.stat().st_size < 65536: continue  # a text file more often than a game
        console, sure = console_for(f, root); stem = part_of_several(f.stem)
        if end == 'bin' and any((f.parent / (s + '.cue')).exists() for s in (f.stem, stem, re.sub(r'\s*\(track.*', '', f.stem, flags=re.I))): continue  # its .cue stands for it
        title = rom_title(stem)
        if len(title) < 2: continue
        key = (plain(title), console)
        if key in found: continue
        found[key] = {'title': title, 'platform': console, 'where': str(f.parent.relative_to(root)).replace('.', '', 1) if f.parent == root else str(f.parent.relative_to(root)), 'from': 'rom', 'sure': sure, 'junk': bool(JUNK.search(title))}
        if not sure: unsure.setdefault(str(f.parent), 0); unsure[str(f.parent)] += 1
        if len(found) >= MOST: break
    return list(found.values())


def other(folder):
    """One folder for each game: the folder's name is the game's."""
    root = checked(folder); out = []
    for e in sorted((e for e in os.scandir(root) if e.is_dir(follow_symlinks=False) and not e.name.startswith(('.', '$', '_'))), key=lambda e: e.name.lower())[:MOST]:
        title = rom_title(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', e.name) if ' ' not in e.name else e.name)
        if len(title) > 1: out.append({'title': title, 'platform': 'PC', 'where': e.name, 'from': 'folder', 'sure': False, 'junk': bool(JUNK.search(title))})
    return out


def gog_info(folder):
    """What a GOG game says about itself, in the small file next to it."""
    for f in sorted(Path(folder).glob('goggame-*.info'))[:12]:
        try: d = json.loads(f.read_bytes()[:400000].decode('utf-8-sig'))
        except (OSError, ValueError): continue
        if isinstance(d, dict) and str(d.get('name') or '').strip() and str(d.get('gameId')) == str(d.get('rootGameId', d.get('gameId'))): yield str(d['name']).strip(), str(d.get('gameId'))


def registry(path):
    """Every key under one, as {name: {value: data}}. Nothing when it isn't Windows."""
    try: import winreg
    except ImportError: return {}
    out = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as top:
            for n in range(winreg.QueryInfoKey(top)[0]):
                name = winreg.EnumKey(top, n); row = {}
                with winreg.OpenKey(top, name) as k:
                    for i in range(winreg.QueryInfoKey(k)[1]): a, b, _ = winreg.EnumValue(k, i); row[a.lower()] = b
                out[name] = row
    except OSError: pass
    return out


def gog(listed=None):
    """Installed GOG games: Windows lists them, and each has a file with its proper name in its folder."""
    out = {}
    for key, r in (registry(r'SOFTWARE\GOG.com\Games') if listed is None else listed).items():
        if str(r.get('dependson') or '').strip(): continue  # an expansion
        folder = str(r.get('path') or ''); own = next(gog_info(folder), None) if folder and os.path.isdir(folder) else None
        if not own and not (folder and os.path.isdir(folder)): continue  # uninstalled, and never tidied up
        title = (own[0] if own else str(r.get('gamename') or '')).strip()
        if title: out[plain(title)] = {'title': title, 'platform': 'PC (GOG)', 'where': folder, 'from': 'gog', 'sure': True, 'junk': bool(JUNK.search(title))}
    return list(out.values())


def epic(folder=None):
    """Installed Epic games: its launcher keeps a small file for each."""
    folder = Path(folder or os.path.join(os.environ.get('PROGRAMDATA', r'C:\ProgramData'), 'Epic', 'EpicGamesLauncher', 'Data', 'Manifests')); out = {}
    for f in sorted(folder.glob('*.item'))[:2000] if folder.is_dir() else ():
        try: d = json.loads(f.read_bytes()[:2000000].decode('utf-8-sig'))
        except (OSError, ValueError): continue
        if not isinstance(d, dict): continue
        title, main = str(d.get('DisplayName') or '').strip(), d.get('MainGameAppName') or d.get('AppName')
        if not title or main != d.get('AppName') or d.get('bIsIncompleteInstall') is True: continue  # an add-on, or half a download
        cats = d.get('AppCategories') if isinstance(d.get('AppCategories'), list) else []
        out[plain(title)] = {'title': title, 'platform': 'PC (Epic)', 'where': str(d.get('InstallLocation') or ''), 'from': 'epic', 'sure': True, 'junk': bool(JUNK.search(title)) or bool(cats) and 'games' not in cats}
    return list(out.values())


PLACES = {'gog': 'PC (GOG)', 'epic': 'PC (Epic)', 'xboxone': 'PC (Xbox)', 'origin': 'PC (EA)', 'uplay': 'PC (Ubisoft)', 'battlenet': 'PC (Battle.net)', 'amazon': 'PC (Amazon)', 'humble': 'PC (Humble)', 'itch': 'PC (itch.io)'}


def galaxy(file=None):
    """Everything in GOG Galaxy, also what isn't installed and what it brought from other shops. Read from a copy, because Galaxy may be using it."""
    file = Path(file or os.path.join(os.environ.get('PROGRAMDATA', r'C:\ProgramData'), 'GOG.com', 'Galaxy', 'storage', 'galaxy-2.0.db')); out = {}
    if not file.is_file(): return []
    with tempfile.TemporaryDirectory(prefix='ymd-scan-') as temp:
        for end in ('', '-wal', '-shm'):
            if Path(str(file) + end).is_file(): shutil.copy2(str(file) + end, os.path.join(temp, 'g.db' + end))
        c = sqlite3.connect(os.path.join(temp, 'g.db'))
        try: rows = c.execute("SELECT l.releaseKey, t.type, p.value FROM LibraryReleases l JOIN GamePieces p ON p.releaseKey=l.releaseKey JOIN GamePieceTypes t ON t.id=p.gamePieceTypeId WHERE t.type IN ('title','originalTitle','meta','originalMeta')").fetchall()
        except sqlite3.Error: rows = []  # a newer Galaxy may keep it in another way
        finally: c.close()
    seen = {}
    for key, kind, value in rows:
        try: d = json.loads(value)
        except (ValueError, TypeError): continue
        if isinstance(d, dict): seen.setdefault(key, {})[kind] = d
    for key, d in seen.items():
        shop = str(key).split('_')[0]; title = str((d.get('title') or {}).get('title') or (d.get('originalTitle') or {}).get('title') or '').strip()
        if shop == 'steam' or not title: continue  # Steam has a page of its own, with the hours
        out.setdefault((plain(title), shop), {'title': title, 'platform': PLACES.get(shop, 'PC'), 'where': 'GOG Galaxy', 'from': 'galaxy', 'sure': True, 'junk': bool(JUNK.search(title))})
    return list(out.values())


def there():
    """What can be looked through on this PC, without looking through it."""
    data = os.environ.get('PROGRAMDATA', r'C:\ProgramData')
    return {'gog': bool(registry(r'SOFTWARE\GOG.com\Games')), 'epic': os.path.isdir(os.path.join(data, 'Epic', 'EpicGamesLauncher', 'Data', 'Manifests')), 'galaxy': os.path.isfile(os.path.join(data, 'GOG.com', 'Galaxy', 'storage', 'galaxy-2.0.db'))}


def scan(what, folder=''):
    rows = {'gog': gog, 'epic': epic, 'galaxy': galaxy}[what]() if what in ('gog', 'epic', 'galaxy') else {'roms': roms, 'folder': other}[what](folder)
    return sorted(rows, key=lambda r: (r['platform'], r['title'].lower()))


def compare(rows, items, no=()):
    """Which ones are in the library already, by name. items: [{id, title, platform}]. no: the ones turned down before."""
    have = {}
    for i in items: have.setdefault(plain(i['title']), i)
    for r in rows:
        k = plain(r['title']); i = have.get(k) or have.get(re.sub(r'(?:gameoftheyear|goty|definitive|enhanced|complete|deluxe|ultimate|gold|remastered|directorscut|anniversary)(?:edition)?$', '', k)) if len(k) > 3 else have.get(k)
        r['have'] = i['id'] if i else None; r['no'] = f'{k}|{r["platform"]}' in no
    return rows


def folders(at=''):
    """The folders in a folder, by name only, for choosing one. Without one: the drives."""
    if not at:
        if sys.platform == 'win32': return {'at': '', 'up': None, 'folders': [{'name': f'{d}:', 'path': f'{d}:\\'} for d in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' if os.path.exists(f'{d}:\\')]}
        at = str(Path.home())
    p = Path(at)
    if not p.is_absolute() or not p.is_dir(): raise ValueError('That folder isn’t there any more.')
    rows = []
    try:
        for e in os.scandir(p):
            try:
                if e.is_dir() and not e.name.startswith(('.', '$')) and e.name not in ('System Volume Information', 'Recovery'): rows.append({'name': e.name, 'path': e.path})
            except OSError: continue
    except OSError: raise ValueError('Windows doesn’t let your dashboard look in there.') from None
    return {'at': str(p), 'up': str(p.parent) if p.parent != p else '' if sys.platform == 'win32' else None, 'folders': sorted(rows, key=lambda r: r['name'].lower())[:1000]}
