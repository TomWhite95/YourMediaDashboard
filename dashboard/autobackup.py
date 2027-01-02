"""Backups that make themselves: to a folder, to a WebDAV address, or both. And putting one back, which can be undone.

A backup is written next to where it goes under another name, looked at, and only then given its own name, so half a file never takes the place of a good
one. Only files this made itself are ever deleted. Sign-ins, keys and links with friends are never in one.
"""
import base64, hashlib, http.client, json, os, re, shutil, sqlite3, ssl, tempfile, threading, time, zipfile
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit

import vault

NAME = re.compile(r'Your Media Dashboard (\d{4}-\d\d-\d\d) (\d{4})\.zip')
EVERY = {'day': 86400, 'week': 7 * 86400, 'update': 0}
MOST, MOST_FILES = 20 << 30, 200000
BUSY = threading.Lock()
now_ = {'doing': ''}; after = []  # what has to be read again once a backup is back
ART = 'data/assets/'  # where pictures are inside a backup
LOOSE = ['profile.json']  # files straight in the data folder that may be in one
NEEDS = ('DATA', 'MEDIA', 'WALKS', 'LOCK', 'db', 'setting', 'set_setting', 'write_backup', 'initialize', 'PROFILE')
SKIP_ROWS = {'sessions'}; OWN = ('password', 'auto_backup', 'seen_version')  # what stays as it is here, whatever is put back


def bind(names):
    for n in NEEDS: globals()[n] = names[n]


def kept():
    try: d = json.loads(setting('auto_backup') or '{}')
    except ValueError: d = {}
    return {'on': False, 'every': 'day', 'folder': '', 'web': False, 'days': 7, 'weeks': 4, 'made': [], 'made_web': [], 'last': None, 'failed': None, 'looked': 0, **d}


def keep(**more): d = {**kept(), **more}; set_setting('auto_backup', json.dumps(d)); return d


def print_of():
    """Changes when something worth backing up does."""
    h = hashlib.sha256()
    with closing(db()) as c:
        for t in sorted(r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")):
            if t in SKIP_ROWS or t == 'settings': continue
            h.update(t.encode())
            for r in c.execute(f'SELECT * FROM "{t}"'): h.update(repr(tuple(r)).encode())
    for top in (MEDIA, WALKS):
        for x in sorted(top.rglob('*')) if top.is_dir() else ():
            if x.is_file(): s = x.stat(); h.update(f'{x.relative_to(top)}{s.st_size}{int(s.st_mtime)}'.encode())
    return h.hexdigest()


def too_old(names, days, weeks):
    """Which to let go of: everything but the newest few, and the newest of each of the last few weeks."""
    when = sorted(((m[1] + m[2], n) for n in names if (m := NAME.fullmatch(n))), reverse=True); stay = {n for _, n in when[:days]}; seen = []
    for t, n in when:
        week = datetime.strptime(t[:10], '%Y-%m-%d').isocalendar()[:2]
        if week not in seen: seen.append(week); stay |= {n} if len(seen) <= weeks else set()
    return [n for _, n in when if n not in stay]


# ------------------------------------------------ a folder
def good_folder(path):
    p = Path(str(path or ''))
    if not str(path or '').strip() or not p.is_absolute(): raise ValueError('Choose a folder first.')
    if not p.is_dir(): raise ValueError(f'{p} isn’t there. Is the drive plugged in?')
    try: inside = p.resolve().is_relative_to(DATA.resolve())
    except OSError: inside = False
    if inside: raise ValueError('That’s the dashboard’s own folder. Choose one somewhere else, best on another drive.')
    test = p / '.your-media-dashboard-test'
    try: test.write_bytes(b'ok'); test.unlink()
    except OSError: raise ValueError(f'Nothing can be saved in {p}. Choose another folder.') from None
    return p


def whole(path):
    """Look at a finished file before it counts."""
    with zipfile.ZipFile(path) as z:
        if z.testzip() or 'data/media.sqlite3' not in z.namelist(): raise ValueError('The backup didn’t come out right, so the old ones stay. It tries again later.')


# ------------------------------------------------ WebDAV
def web_ask(method, rest='', body=None, size=0, headers=None, keys=None):
    k = keys or vault.get('webdav'); u = urlsplit(k.get('url', ''))
    if not u.hostname: raise ValueError('Connect your web folder first.')
    path = (u.path.rstrip('/') or '') + '/' + quote(rest); kind = http.client.HTTPSConnection if u.scheme == 'https' else http.client.HTTPConnection
    c = kind(u.hostname, u.port, timeout=60, **({'context': ssl.create_default_context()} if u.scheme == 'https' else {}))
    try:
        c.request(method, path, body=body, headers={'Authorization': 'Basic ' + base64.b64encode(f"{k['user']}:{k['secret']}".encode()).decode(), 'User-Agent': 'YourMediaDashboard/8', **({'Content-Length': str(size)} if body is not None else {}), **(headers or {})})
        r = c.getresponse(); out = r.read(4 << 20) if method != 'GET' else b''
        if method == 'GET' and r.status == 200: return r.status, r, c
        if r.status in (401, 403): raise ValueError('Your web folder didn’t accept the name or password. Some services want an app password instead of your own.')
        if r.status == 507: raise ValueError('Your web folder is full.')
        return r.status, out, None
    except ssl.SSLCertVerificationError: raise ValueError('That address has no certificate this PC trusts, so nothing is sent there.') from None
    except (OSError, http.client.HTTPException): raise ValueError('Your web folder can’t be reached right now.') from None
    finally:
        if method != 'GET': c.close()


def home_address(host):
    import ipaddress
    try: a = ipaddress.ip_address(host); return a.is_private or a.is_loopback
    except ValueError: return host.endswith(('.local', '.lan', '.home.arpa')) or '.' not in host


def web_connect(url, user, secret):
    url = str(url or '').strip().rstrip('/'); u = urlsplit(url if '://' in url else 'https://' + url); user, secret = str(user or '').strip(), str(secret or '')
    if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.query or u.fragment: raise ValueError('That isn’t a web address. It looks like https://cloud.example.com/remote.php/dav/files/you/Backups')
    if u.scheme == 'http' and not home_address(u.hostname): raise ValueError('That address isn’t secure, so your password could be read on the way. Use one that starts with https.')
    if not user or not secret or re.search(r'[\r\n:]', user) or re.search(r'[\r\n]', secret): raise ValueError('Fill in your name and password.')
    keys = {'url': u.geturl(), 'user': user, 'secret': secret}; status = web_ask('PROPFIND', body=b'', headers={'Depth': '0'}, keys=keys)[0]
    if status == 404 and web_ask('MKCOL', keys=keys)[0] not in (200, 201): raise ValueError('That folder isn’t there, and it couldn’t be made. Make it first, then try again.')
    elif status not in (200, 207, 404): raise ValueError('There’s no WebDAV folder at that address. Look in your service’s settings for “WebDAV”.')
    vault.put('webdav', keys)


def web_names():
    status, body, _ = web_ask('PROPFIND', body=b'', headers={'Depth': '1'})
    if status not in (200, 207): raise ValueError('Your web folder can’t be read right now.')
    return sorted({n for x in re.findall(rb'<[^>]*href[^>]*>([^<]+)<', body, re.I) if NAME.fullmatch(n := unquote(x.decode('utf-8', 'replace')).rstrip('/').rsplit('/', 1)[-1])}, reverse=True)


def web_put(file, name):
    part = name + '.part'
    with open(file, 'rb') as f: status = web_ask('PUT', part, body=f, size=file.stat().st_size)[0]
    if status not in (200, 201, 204): raise ValueError(f'Your web folder didn’t take the backup ({status}).')
    k = vault.get('webdav'); there = k['url'].rstrip('/') + '/' + quote(name); status = web_ask('MOVE', part, headers={'Destination': there, 'Overwrite': 'T'})[0]
    if status not in (200, 201, 204):  # a few can't rename: then straight under its own name
        with open(file, 'rb') as f: again = web_ask('PUT', name, body=f, size=file.stat().st_size)[0]
        web_ask('DELETE', part)
        if again not in (200, 201, 204): raise ValueError(f'Your web folder didn’t take the backup ({again}).')


# ------------------------------------------------ making one
def run(force=False):
    """One backup to everywhere that's switched on. {'made': bool, 'why': ''}; a ValueError says what went wrong."""
    if not BUSY.acquire(blocking=False): raise ValueError('A backup is being made already.')
    d = kept(); now_['doing'] = 'Making a backup…'
    try:
        if not d['folder'] and not d['web']: raise ValueError('Choose where backups go first.')
        mark = print_of()
        if not force and d['last'] and d['last'].get('print') == mark: keep(looked=int(time.time()), failed=None); return {'made': False}
        t = datetime.now(); name = f'Your Media Dashboard {t:%Y-%m-%d} {t:%H%M}.zip'; wrong = []
        with tempfile.TemporaryDirectory(prefix='media-dashboard-backup-') as temp:
            file = Path(temp) / name; write_backup(file); whole(file); size = file.stat().st_size
            if d['folder']:
                try:
                    folder = good_folder(d['folder'])
                    if shutil.disk_usage(folder).free < size + (50 << 20): raise ValueError(f'There isn’t enough room in {folder}.')
                    part = folder / (name + '.part'); shutil.copyfile(file, part); whole(part); os.replace(part, folder / name); made = [*dict.fromkeys([*d['made'], name])]
                    for old in too_old(made, d['days'], d['weeks']):
                        try: (folder / old).unlink(missing_ok=True); made.remove(old)
                        except OSError: pass
                    d = keep(made=made)
                except (ValueError, OSError) as e: wrong.append(str(e) if isinstance(e, ValueError) else f'The backup couldn’t be saved in {d["folder"]}.')
            if d['web']:
                now_['doing'] = 'Sending it to your web folder…'
                try:
                    web_put(file, name); made = [*dict.fromkeys([*d['made_web'], name])]
                    for old in too_old(made, d['days'], d['weeks']):
                        if web_ask('DELETE', old)[0] in (200, 204, 404): made.remove(old)
                    d = keep(made_web=made)
                except ValueError as e: wrong.append(str(e))
        if wrong: raise ValueError(' '.join(wrong))
        keep(last={'at': int(time.time()), 'name': name, 'size': size, 'print': mark}, looked=int(time.time()), failed=None); return {'made': True}
    except ValueError as e: keep(failed={'at': int(time.time()), 'why': str(e)}); raise
    finally: now_['doing'] = ''; BUSY.release()


def due(d=None, at=None):
    d = d or kept(); at = at or time.time()
    if not d['on'] or d['every'] == 'update': return False
    return at - max(d['looked'], (d['last'] or {}).get('at', 0)) >= EVERY[d['every']] - 600 and at - (d['failed'] or {}).get('at', 0) >= 3600


def watch():
    time.sleep(150)
    while True:
        try:
            if due(): run()
        except ValueError: pass
        except Exception as e: print('The backup went wrong:', repr(e))
        time.sleep(600)


# ------------------------------------------------ what there is, and putting one back
def listed():
    d, out = kept(), []
    if d['folder']:
        try: out += [{'where': 'folder', 'name': x.name, 'size': x.stat().st_size} for x in Path(d['folder']).iterdir() if NAME.fullmatch(x.name)]
        except OSError: pass
    if d['web']:
        try: out += [{'where': 'web', 'name': n, 'size': 0} for n in web_names()]
        except ValueError: pass
    return sorted(out, key=lambda x: x['name'], reverse=True)[:60]


def fetch(where, name, temp):
    """A backup as a file on this PC."""
    if where == 'file' and now_.get('chosen'): return Path(now_['chosen'])
    if not NAME.fullmatch(str(name or '')): raise ValueError('That isn’t one of the backups.')
    if where == 'folder': p = Path(kept()['folder']) / name
    elif where == 'web':
        status, r, c = web_ask('GET', name); p = Path(temp) / name
        if c is None: raise ValueError('That backup isn’t in your web folder any more.')
        with closing(c), open(p, 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
    else: raise ValueError('That isn’t one of the backups.')
    if not p.is_file(): raise ValueError('That backup isn’t there any more.')
    return p


PLACES = re.compile(r'data/(?:media\.sqlite3|profile/avatar-[\w.-]{1,80}|my-services/[a-z0-9]{3,31}\.json|walkthroughs/[^\\:*?"<>|]{1,400})')


def opened(path, temp):
    """Unpack and look at it. Gives the folder with its data and what is in it. Nothing here has changed yet."""
    temp = Path(temp) / 'open'; temp.mkdir()
    try:
        with zipfile.ZipFile(path) as z:
            rows = [i for i in z.infolist() if not i.is_dir()]
            if len(rows) > MOST_FILES or sum(i.file_size for i in rows) > MOST: raise ValueError('That backup is bigger than it should be.')
            if 'data/media.sqlite3' not in {i.filename for i in rows}: raise ValueError('That isn’t a full backup of this dashboard. A list goes in with “Import a list”.')
            for i in rows:
                if i.filename in ('HOW-TO-RESTORE.txt', 'wishlist-data.json'): continue
                parts = PurePosixPath(i.filename).parts; art = i.filename.startswith(ART) and re.fullmatch(r'[^/\\:*?"<>|]{1,200}', i.filename[len(ART):]); loose = i.filename.startswith('data/') and i.filename[5:] in LOOSE
                if not (art or loose or PLACES.fullmatch(i.filename)) or '..' in parts or any(p.endswith((' ', '.')) for p in parts) or (i.external_attr >> 28) == 10: raise ValueError('There’s something in that backup that doesn’t belong in one, so it isn’t put back.')
                to = temp / 'assets' / parts[-1] if art else temp.joinpath(*parts[1:]); to.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as a, open(to, 'wb') as b: shutil.copyfileobj(a, b, 1 << 20)
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, NotImplementedError): raise ValueError('That backup is damaged and can’t be opened. Try an older one.') from None
    try:
        with closing(sqlite3.connect(temp / 'media.sqlite3')) as c:
            if c.execute('PRAGMA quick_check').fetchone()[0] != 'ok': raise sqlite3.DatabaseError
            count = {k: n for k, n in c.execute('SELECT type,COUNT(*) FROM items GROUP BY type')}; version = (c.execute("SELECT value FROM settings WHERE key='seen_version'").fetchone() or [''])[0]
    except sqlite3.Error: raise ValueError('That backup is damaged and can’t be opened. Try an older one.') from None
    return temp, {'entries': sum(count.values()), 'guides': sum(1 for _ in (temp / 'walkthroughs').glob('*')) if (temp / 'walkthroughs').is_dir() else 0, 'version': version}


def newer(a, b): n = lambda v: [int(x) for x in re.findall(r'\d+', str(v))[:3]]; return n(a) > n(b)


def look(where, name):
    with tempfile.TemporaryDirectory(prefix='media-dashboard-backup-') as temp: return opened(fetch(where, name, temp), temp)[1]


def put_back(where, name, mine, undo=True):
    """Put a backup back. What is here now is kept first, and the password and who is signed in stay as they are."""
    if not BUSY.acquire(blocking=False): raise ValueError('A backup is being made. Try again in a minute.')
    now_['doing'] = 'Putting it back…'
    try:
        with tempfile.TemporaryDirectory(prefix='media-dashboard-backup-') as temp:
            folder, about = opened(fetch(where, name, temp) if where != 'before' else before(), temp)
            if newer(about['version'], mine): raise ValueError(f'That backup was made with version {about["version"]}, and this is {mine}. Update first, then put it back.')
            if undo: spare = Path(temp) / 'before.zip'; write_backup(spare); whole(spare)
            with LOCK, closing(db()) as c:
                stay = c.execute(f"SELECT key,value FROM settings WHERE key IN ({','.join('?' * len(OWN))})", OWN).fetchall(); sessions = c.execute('SELECT * FROM sessions').fetchall()
                with closing(sqlite3.connect(folder / 'media.sqlite3')) as old:
                    old.execute(f"DELETE FROM settings WHERE key IN ({','.join('?' * len(OWN))})", OWN); old.executemany('INSERT INTO settings(key,value) VALUES(?,?)', [tuple(r) for r in stay]); old.execute('DELETE FROM sessions'); old.executemany('INSERT INTO sessions VALUES(?,?,?)', [tuple(r) for r in sessions]); old.commit(); old.backup(c)
                for x in folder.rglob('*'):
                    if x.is_file() and x.name != 'media.sqlite3': rest = x.relative_to(folder); to = MEDIA / x.name if rest.parts[0] == 'assets' else DATA / rest; to.parent.mkdir(parents=True, exist_ok=True); part = to.with_name(to.name + '.part'); shutil.copyfile(x, part); os.replace(part, to)
            if undo: shutil.copyfile(spare, DATA / 'before-restore.part'); os.replace(DATA / 'before-restore.part', DATA / 'before-restore.zip')
            else: (DATA / 'before-restore.zip').unlink(missing_ok=True)
        initialize(); PROFILE.value = None; [do() for do in after]; return about
    finally: now_['doing'] = ''; BUSY.release()


def before():
    p = DATA / 'before-restore.zip'
    if not p.is_file(): raise ValueError('There’s nothing to undo any more.')
    return p


def state(here):
    d = kept(); k = vault.get('webdav')
    return {**{x: d[x] for x in ('on', 'every', 'web', 'days', 'weeks', 'failed')}, 'folder': d['folder'] if here else Path(d['folder']).name, 'last': {x: d['last'][x] for x in ('at', 'name', 'size')} if d['last'] else None, 'looked': d['looked'], 'web_at': urlsplit(k.get('url', '')).hostname or '', 'here': here, 'doing': now_['doing'],
            'undo': int((DATA / 'before-restore.zip').stat().st_mtime) if (DATA / 'before-restore.zip').is_file() else 0}


def before_update():
    """Called when somebody presses Update. Says what went wrong, once, and then lets them go on."""
    d = kept()
    if not d['on']: return
    if d['failed'] and time.time() - d['failed']['at'] < 900: return
    try: run()
    except ValueError as e: raise ValueError(f'The backup before the update didn’t work. {e} Press Update again to go on without it.') from None
