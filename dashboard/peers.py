"""Friend links between dashboards, over the internet.

How it works
------------
One person creates an invite code and sends it to the other. The code holds the
address of the first dashboard and a random secret that only the two of them know.
From then on the dashboards swap a read-only snapshot about once a minute.

* Only ONE of the two needs an address the other can reach. The other side calls
  out, delivers its own snapshot and collects its friend's in the same visit.
* Every request and reply is signed with the shared secret (HMAC-SHA256), so a
  stranger who finds the address gets nothing, and the secret itself is never sent.
* Signing does not hide the contents. Use an https:// address (a tunnel or your own
  domain) or a private network such as Tailscale. Plain http works but is readable
  by anyone on the path.
* Only the routes in PeerHandler exist on the friend port. The dashboard, its login
  page and its database are not served there.

Uses only the Python standard library.
"""
import base64, hashlib, hmac, ipaddress, json, re, secrets, shutil, threading, time
import urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

PREFIX = '/peer/v1'
CODE_PREFIX = 'MS1-'
MAX_SNAPSHOT = 40 * 1024 * 1024
MAX_IMAGE = 6 * 1024 * 1024
MAX_GUIDE_FILE = 12 * 1024 * 1024
MAX_GUIDE = 14 * 1024 * 1024  # a whole walkthrough, zipped: what an upload may be
CLOCK_SKEW = 300
POLL_SECONDS = 60
MAX_FRIENDS = 50
ID_RE = re.compile(r'[0-9a-f]{12}')


class PeerError(Exception):
    """A problem worth showing to the person, in plain words."""


def image_type(raw):
    if raw.startswith(b'\xff\xd8\xff'): return 'image/jpeg'
    if raw.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png'
    if raw[:4] == b'RIFF' and raw[8:12] == b'WEBP': return 'image/webp'
    if raw[:6] in (b'GIF87a', b'GIF89a'): return 'image/gif'
    return None


def clean_url(value):
    """Return a normalised http(s) base address, '' if blank, or raise PeerError."""
    value = str(value or '').strip().rstrip('/')
    if not value: return ''
    if '://' not in value:
        # Bare names are domains (https); bare IP addresses and host:port are usually plain http.
        host = value.split('/')[0].split(':')[0]
        try: ipaddress.ip_address(host); value = 'http://' + value
        except ValueError: value = ('http://' if host == 'localhost' else 'https://') + value
    try:
        parts = urlsplit(value); port = parts.port
    except ValueError: raise PeerError('That address is not valid.')
    if parts.scheme not in ('http', 'https') or not parts.hostname or len(value) > 300 or parts.username or (port is not None and not port):
        raise PeerError('Enter an address such as https://media.example.com')
    return f'{parts.scheme}://{parts.netloc}'


def digest(data): return hashlib.sha256(data).hexdigest()


def snapshot_bytes(snapshot):
    return json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()


def sign(secret, *parts):
    return hmac.new(bytes.fromhex(secret), '\n'.join(map(str, parts)).encode(), hashlib.sha256).hexdigest()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PeerError(f'That address forwards to {urlsplit(newurl).netloc or "another page"}. If it sits behind a login page '
                        '(Cloudflare Access, for example), give the friend link its own hostname without one.')


class Peers:
    def __init__(self, data_dir, *, me, snapshot, cover, guide, avatar, copy=None):
        """me() -> {'name','gamertag'}. snapshot, cover, guide and copy get the friend first: not everyone sees the same."""
        self.dir = Path(data_dir) / 'friends'
        self.file = self.dir / 'friends.json'
        self.me, self.build_snapshot = me, snapshot
        self.own_cover, self.own_guide, self.own_avatar, self.own_copy = cover, guide, avatar, copy
        self.lock = threading.RLock()
        self.nonces, self.busy, self.cache = {}, {}, {}
        self.wake = threading.Event()
        self.Error = PeerError; self.after = self.favour = None  # favours.py: called with a friend's id when they've just been reached, and with what they ask for
        self.arrived = None  # called with a friend's id when something new came from them
        self.listener = None
        self.listen_error = ''
        self.port = 0
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state = {'url': '', 'open_port': False, 'friends': []}
        try:
            saved = json.loads(self.file.read_text(encoding='utf-8'))
            if isinstance(saved, dict): self.state.update({k: saved[k] for k in self.state if k in saved})
        except FileNotFoundError: pass
        except (OSError, ValueError):
            # Keep the unreadable file for inspection instead of silently overwriting it.
            try: shutil.copy2(self.file, self.file.with_suffix('.damaged.json'))
            except OSError: pass

    # ---------------------------------------------------------------- storage
    def save(self):
        with self.lock:
            temp = self.file.with_suffix('.tmp')
            temp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding='utf-8')
            temp.replace(self.file)

    def find(self, fid):
        with self.lock: return next((f for f in self.state['friends'] if f['id'] == fid), None)

    def friends(self):
        with self.lock: return [dict(f) for f in self.state['friends']]

    def folder(self, fid):
        if not ID_RE.fullmatch(fid or ''): raise PeerError('Unknown friend')
        path = self.dir / fid
        path.mkdir(parents=True, exist_ok=True)
        return path

    def update(self, fid, **changes):
        with self.lock:
            friend = self.find(fid)
            if friend is None: return
            friend.update(changes); self.save()

    def snapshot_of(self, fid):
        """The friend's last delivered snapshot, also available while they are offline."""
        path = self.folder(fid) / 'snapshot.json'
        try: stamp = path.stat().st_mtime_ns
        except OSError: return None
        cached = self.cache.get(fid)
        if cached and cached[0] == stamp: return cached[1]
        try: data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError): return None
        self.cache[fid] = (stamp, data)
        return data

    def store_snapshot(self, fid, data):
        if not isinstance(data, dict) or not isinstance(data.get('library'), list) or not isinstance(data.get('gaming'), dict):
            raise PeerError('Your friend’s dashboard sent something this version does not understand.')
        path = self.folder(fid) / 'snapshot.json'
        # Both can call each other at the same moment, so each writes a file of its own. Windows refuses while somebody is reading the old one.
        temp = path.with_name(f'snapshot-{secrets.token_hex(4)}.tmp'); temp.write_bytes(snapshot_bytes(data))
        for wait in (.05, .1, .2, .4, 0):
            try: temp.replace(path); break
            except PermissionError:
                if not wait: temp.unlink(missing_ok=True); raise
                time.sleep(wait)
        if self.arrived:
            try: self.arrived(fid)
            except Exception as error: print('Something from a friend could not be used:', repr(error), flush=True)  # the link itself goes on

    def snapshot_hash(self, fid):
        try: return digest((self.folder(fid) / 'snapshot.json').read_bytes())
        except OSError: return ''

    # ---------------------------------------------------------------- pairing
    def invite(self, label='', shares=None):
        with self.lock:
            if len(self.state['friends']) >= MAX_FRIENDS: raise PeerError(f'You can link up to {MAX_FRIENDS} friends.')
            if not self.state['url']:
                raise PeerError('Add your own address first, or ask your friend to create the code instead. Only one of you needs an address.')
            friend = {'id': secrets.token_hex(6), 'secret': secrets.token_hex(32), 'name': str(label or '').strip()[:64] or 'New friend',
                      'gamertag': '', 'url': '', 'created': int(time.time()), 'linked': False, 'last_ok': None, 'error': '', 'invited': True, 'shares': shares}
            self.state['friends'].append(friend); self.save()
        return friend['id'], self.code(friend['id'])

    def code(self, fid):
        friend = self.find(fid)
        if not friend or not friend.get('invited') or friend.get('linked'): raise PeerError('That invite has already been used.')
        body = {'u': self.state['url'], 'i': fid, 's': friend['secret'], 'n': self.me()['name'][:64]}
        return CODE_PREFIX + base64.urlsafe_b64encode(json.dumps(body, ensure_ascii=False, separators=(',', ':')).encode()).decode().rstrip('=')

    def accept(self, code, shares=None):
        code = re.sub(r'\s+', '', str(code or ''))
        if not code.startswith(CODE_PREFIX) or len(code) > 2000: raise PeerError('That does not look like an invite code. It should start with MS1-')
        try:
            raw = code[len(CODE_PREFIX):]
            body = json.loads(base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4)))
            fid, secret, url, name = body['i'], body['s'], clean_url(body['u']), str(body.get('n') or 'Friend')[:64]
        except PeerError: raise
        except Exception: raise PeerError('That invite code is incomplete. Copy the whole code and try again.')
        if not isinstance(fid, str) or not ID_RE.fullmatch(fid) or not isinstance(secret, str) or not re.fullmatch('[0-9a-f]{64}', secret) or not url:
            raise PeerError('That invite code is incomplete. Copy the whole code and try again.')
        with self.lock:
            if self.find(fid):
                raise PeerError('That is your own invite code. Send it to your friend.' if self.find(fid).get('invited') else 'You have already added this friend.')
            if len(self.state['friends']) >= MAX_FRIENDS: raise PeerError(f'You can link up to {MAX_FRIENDS} friends.')
            self.state['friends'].append({'id': fid, 'secret': secret, 'name': name, 'gamertag': '', 'url': url, 'created': int(time.time()),
                                          'linked': False, 'last_ok': None, 'error': '', 'invited': False, 'shares': shares})
            self.save()
        try: self.sync(fid)
        except PeerError as error: self.update(fid, error=str(error))
        return fid

    def remove(self, fid):
        with self.lock:
            if not self.find(fid): raise PeerError('Unknown friend')
            self.state['friends'] = [f for f in self.state['friends'] if f['id'] != fid]
            self.save(); self.cache.pop(fid, None)
        shutil.rmtree(self.dir / fid, ignore_errors=True)

    def set_address(self, fid, url):
        """For when a friend moves to a new address. Only affects friends whose code I accepted."""
        friend, url = self.find(fid), clean_url(url)
        if not friend: raise PeerError('Unknown friend')
        if friend.get('invited'): raise PeerError('This friend tells you their own address.')
        if not url: raise PeerError('Enter their new address')
        self.update(fid, url=url, error=''); self.sync(fid)

    def share(self, fid, shares):
        """Which libraries this friend gets: a list, or None for everything. Sent at once where I'm the one who calls."""
        if not self.find(fid): raise PeerError('Unknown friend')
        self.update(fid, shares=shares); self.wake.set()

    def configure(self, url, open_port):
        url = clean_url(url)
        with self.lock:
            self.state['url'] = url; self.state['open_port'] = bool(open_port); self.save()
        if self.port: self.listen(self.port)
        self.wake.set()

    def own(self, url):
        """A new address of my own, from now on in every code I make. Those I call hear about it straight away."""
        with self.lock: self.state['url'] = url; self.save()
        self.wake.set()

    # ---------------------------------------------------------------- calling out
    def call(self, friend, method, path, body=b'', limit=MAX_SNAPSHOT, timeout=20):
        if not friend.get('url'): raise PeerError('This friend has no address of their own, so covers and guides arrive only when they call you.')
        stamp, nonce = str(int(time.time())), secrets.token_hex(12)
        headers = {'User-Agent': 'YourMediaDashboard/1.0', 'X-Suite-Friend': friend['id'], 'X-Suite-Time': stamp, 'X-Suite-Nonce': nonce,
                   'X-Suite-Sign': sign(friend['secret'], method, path, stamp, nonce, digest(body)), 'Accept': '*/*'}
        if body: headers['Content-Type'] = 'application/json'
        request = urllib.request.Request(friend['url'] + path, data=body if method == 'POST' else None, headers=headers, method=method)
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=timeout) as reply:
                raw = reply.read(limit + 1); given = reply.headers.get('X-Suite-Sign', '')
        except urllib.error.HTTPError as error:
            if error.headers.get('X-Suite') != '1':
                raise PeerError(f'Something answered at that address, but it is not a friend link (code {error.code}). Check the tunnel or port forwarding.')
            try: message = json.loads(error.read(4000)).get('error', '')
            except ValueError: message = ''
            raise PeerError(message or f'Your friend’s dashboard answered {error.code}.')
        except PeerError: raise
        except (OSError, ValueError): raise PeerError('Can’t reach your friend’s dashboard right now. It may be switched off.')
        if len(raw) > limit: raise PeerError('Your friend’s dashboard sent too much data.')
        if not hmac.compare_digest(given, sign(friend['secret'], 'REPLY', nonce, digest(raw))):
            raise PeerError('The page at that address is not your friend’s dashboard. A login page in front of it (Cloudflare Access, for example) causes this too.')
        return raw

    def sync(self, fid):
        """Deliver my snapshot, collect theirs."""
        with self.lock: gate = self.busy.setdefault(fid, threading.Lock())
        if not gate.acquire(timeout=30): return
        try:
            friend = self.find(fid)
            if not friend: raise PeerError('Unknown friend')
            if not friend['url']: raise PeerError('Waiting for your friend to connect.')
            mine = self.build_snapshot(friend); my_hash = digest(snapshot_bytes(mine))
            payload = {'v': 1, **self.me(), 'url': self.state['url'], 'hash': my_hash, 'have': self.snapshot_hash(fid)}
            if friend.get('delivered') != my_hash: payload['snapshot'] = mine
            for _ in range(2):
                reply = json.loads(self.call(friend, 'POST', PREFIX + '/exchange', json.dumps(payload, ensure_ascii=False).encode()))
                if not reply.get('need'): break
                payload['snapshot'] = mine
            if reply.get('snapshot') is not None: self.store_snapshot(fid, reply['snapshot'])
            self.update(fid, linked=True, last_ok=int(time.time()), error='', delivered=my_hash,
                        name=str(reply.get('name') or friend['name'])[:64], gamertag=str(reply.get('gamertag') or '')[:64])
            # They cannot call me, so hand over the artwork they are missing.
            for wanted in [w for w in reply.get('want', []) if w == 'avatar' or type(w) is int][:6]:
                raw = self.own_avatar() if wanted == 'avatar' else self.own_cover(friend, wanted)
                if raw: self.call(friend, 'POST', f'{PREFIX}/art/{wanted}', raw, limit=10000)
        except PeerError as error:
            self.update(fid, error=str(error)); raise
        except (ValueError, KeyError, TypeError, AttributeError):
            self.update(fid, error='Your friend’s dashboard sent an answer this version does not understand.'); raise PeerError('Your friend’s dashboard sent an answer this version does not understand.')
        finally: gate.release()

    def poll_forever(self):
        while True:
            for friend in self.friends():
                if friend.get('url'):
                    try:
                        self.sync(friend['id'])
                        if self.after: self.after(friend['id'])
                    except PeerError: pass
                    except Exception as error: print('Friend sync problem:', repr(error), flush=True)
            self.wake.wait(POLL_SECONDS); self.wake.clear()

    # ---------------------------------------------------------------- artwork and guides
    def art_path(self, fid, name): return self.folder(fid) / 'art' / f'{name}.img'

    def art_names(self, fid):
        """Artwork this friend's current snapshot refers to: covers plus the avatar. Nothing else is fetched or stored."""
        snap = self.snapshot_of(fid) or {}
        own = [i for l in (snap.get('own') if isinstance(snap.get('own'), list) else [])[:24] if isinstance(l, dict) and isinstance(l.get('items'), list) for i in l['items'][:10000]]
        names = {i['id']: str(i.get('cover_v') or '') for i in [*snap.get('library', []), *own] if isinstance(i, dict) and type(i.get('id')) is int and i.get('cover')}
        if snap.get('avatar_v'): names['avatar'] = str(snap['avatar_v'])
        return names

    def cached_art(self, fid, name, version):
        path = self.art_path(fid, name)
        try:
            if path.with_suffix('.v').read_text() == version: return path.read_bytes()
        except OSError: pass
        return None

    def store_art(self, fid, name, raw):
        version = self.art_names(fid).get(name)
        if version is None: raise PeerError('Unexpected artwork')
        if len(raw) > MAX_IMAGE or not image_type(raw): raise PeerError('That is not an image')
        path = self.art_path(fid, name); path.parent.mkdir(exist_ok=True)
        path.write_bytes(raw); path.with_suffix('.v').write_text(version)

    def art(self, fid, name):
        """Return (bytes, mime type) for a friend's cover or avatar, or None."""
        friend = self.find(fid)
        version = self.art_names(fid).get(name) if friend else None
        if version is None: return None
        raw = self.cached_art(fid, name, version)
        if raw is None and friend.get('url') and not friend.get('error'):
            try:
                raw = self.call(friend, 'GET', f'{PREFIX}/art/{name}', limit=MAX_IMAGE, timeout=12); self.store_art(fid, name, raw)
            except PeerError: return None
        return (raw, image_type(raw)) if raw else None

    def missing_art(self, fid, limit=6):
        out = []
        for name, version in sorted(self.art_names(fid).items(), key=lambda kv: (kv[0] != 'avatar', -kv[0] if isinstance(kv[0], int) else 0)):
            if self.cached_art(fid, name, version) is None: out.append(name)
            if len(out) >= limit: break
        return out

    def guide(self, fid, item_id, relative):
        friend = self.find(fid)
        if not friend: raise PeerError('Unknown friend')
        if not friend.get('url'): raise PeerError(f'{friend["name"]} has no address of their own yet, so their walkthroughs can’t be opened from here. Scores and covers still arrive.')
        return self.call(friend, 'GET', f'{PREFIX}/guide/{int(item_id)}/{quote(relative, safe="/")}', limit=MAX_GUIDE_FILE)

    def copy(self, fid, item_id):
        """A friend's whole walkthrough as a ZIP, without their ticks. Only when they allow it."""
        friend = self.find(fid)
        if not friend: raise PeerError('Unknown friend')
        if not friend.get('url'): raise PeerError(f'{friend["gamertag"] or friend["name"]} has no address of their own, so the walkthrough can’t be fetched from here.')
        try: return self.call(friend, 'GET', f'{PREFIX}/copy/{int(item_id)}', limit=MAX_GUIDE, timeout=90)
        except PeerError as error:
            if str(error) == 'Not found': raise PeerError('Your friend needs to update their dashboard to 1.11 before walkthroughs can be copied.')
            raise

    # ---------------------------------------------------------------- answering
    def answer(self, handler):
        """Handle one /peer/v1 request on any BaseHTTPRequestHandler."""
        method, path = handler.command, handler.path
        nonce = handler.headers.get('X-Suite-Nonce', '')
        friend = None
        def reply(status, raw, ctype='application/json'):
            handler.send_response(status)
            handler.send_header('X-Suite', '1')
            if friend: handler.send_header('X-Suite-Sign', sign(friend['secret'], 'REPLY', nonce, digest(raw)))
            for k, v in (('Content-Type', ctype), ('Content-Length', str(len(raw))), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
                         ('Content-Security-Policy', "default-src 'none'; sandbox"), ('X-Robots-Tag', 'noindex, nofollow')): handler.send_header(k, v)
            handler.end_headers(); handler.wfile.write(raw)
        def fail(status, message): reply(status, json.dumps({'error': message}, ensure_ascii=False).encode())
        try:
            if method == 'GET' and path == PREFIX + '/hello': return reply(200, b'{"your_media_dashboard":true}')
            friend = self.find(handler.headers.get('X-Suite-Friend', ''))
            stamp, given = handler.headers.get('X-Suite-Time', ''), handler.headers.get('X-Suite-Sign', '')
            # Same answer whether the id or the signature is wrong, and nothing is read before the headers look right.
            if not friend or not re.fullmatch(r'\d{9,12}', stamp) or not re.fullmatch('[0-9a-f]{24}', nonce) or not re.fullmatch('[0-9a-f]{64}', given):
                friend = None; return fail(401, 'This friend link is no longer valid. Create a new invite code.')
            try: length = int(handler.headers.get('Content-Length') or 0)
            except ValueError: length = -1
            favour = re.fullmatch(re.escape(PREFIX) + r'/favour/([0-9a-f]{16})/(pack|guide)', path)
            limit = MAX_SNAPSHOT if path == PREFIX + '/exchange' else MAX_GUIDE if favour else MAX_IMAGE
            if not 0 <= length <= limit: return fail(413, 'Too much data')
            body = handler.rfile.read(length) if length else b''
            if not hmac.compare_digest(given, sign(friend['secret'], method, path, stamp, nonce, digest(body))):
                friend = None; return fail(401, 'This friend link is no longer valid. Create a new invite code.')
            now = time.time()
            if abs(now - int(stamp)) > CLOCK_SKEW: return fail(401, 'The clocks on your two PCs disagree by more than five minutes. Turn on “Set time automatically” in Windows on both.')
            with self.lock:
                self.nonces = {k: v for k, v in self.nonces.items() if now - v < CLOCK_SKEW * 2}
                if nonce in self.nonces: return fail(401, 'Repeated request')
                self.nonces[nonce] = now
            fid = friend['id']
            if method == 'POST' and path == PREFIX + '/exchange': return reply(200, json.dumps(self.exchange(friend, json.loads(body)), ensure_ascii=False).encode())
            art = re.fullmatch(re.escape(PREFIX) + r'/art/(avatar|\d{1,12})', path)
            if art:
                name = art.group(1) if art.group(1) == 'avatar' else int(art.group(1))
                if method == 'POST': self.store_art(fid, name, body); return reply(200, b'{"ok":true}')
                raw = self.own_avatar() if name == 'avatar' else self.own_cover(friend, name)
                return reply(200, raw, image_type(raw) or 'application/octet-stream') if raw else fail(404, 'No artwork')
            guide = re.fullmatch(re.escape(PREFIX) + r'/guide/(\d{1,12})/(.+)', path)
            if guide and method == 'GET':
                raw = self.own_guide(friend, int(guide.group(1)), unquote(guide.group(2)))
                return reply(200, raw, 'application/octet-stream') if raw is not None else fail(404, 'That walkthrough is not available')
            whole = re.fullmatch(re.escape(PREFIX) + r'/copy/(\d{1,12})', path)
            if whole and method == 'GET':
                raw = self.own_copy(friend, int(whole.group(1))) if self.own_copy else None
                return reply(200, raw, 'application/zip') if raw else fail(404, 'Your friend doesn’t share a copy of that walkthrough.')
            if favour:
                raw = self.favour(friend, method, *favour.groups(), body) if self.favour else None
                return reply(200, raw, 'application/octet-stream') if raw else fail(404, 'That isn’t there any more.')
            fail(404, 'Not found')
        except PeerError as error: fail(400, str(error))
        except (ValueError, TypeError, KeyError, AttributeError): fail(400, 'Invalid request')
        except (BrokenPipeError, ConnectionResetError, TimeoutError): pass

    def exchange(self, friend, data):
        if not isinstance(data, dict) or data.get('v') != 1: raise PeerError('Your two dashboards are on different versions. Update both.')
        fid = friend['id']
        if data.get('snapshot') is not None: self.store_snapshot(fid, data['snapshot'])
        need = self.snapshot_hash(fid) != data.get('hash')
        try: url = clean_url(data.get('url'))
        except PeerError: url = ''
        changes = {'linked': True, 'last_ok': int(time.time()), 'name': str(data.get('name') or friend['name'])[:64], 'gamertag': str(data.get('gamertag') or '')[:64]}
        # The person who accepted my code tells me their address (or that they have none). I never
        # let them rewrite the address that I got from THEIR code.
        if friend.get('invited'): changes['url'] = url
        if not (friend.get('invited') and url): changes['error'] = ''
        self.update(fid, **changes)
        mine = self.build_snapshot(friend); my_hash = digest(snapshot_bytes(mine))
        return {'v': 1, **self.me(), 'hash': my_hash, 'snapshot': None if data.get('have') == my_hash else mine, 'need': need,
                'want': [] if need or (url and not friend.get('error')) else self.missing_art(fid)}

    # ---------------------------------------------------------------- friend port
    def listen(self, port):
        """(Re)start the friend-only listener. Loopback unless the person opened the port."""
        self.port = port
        with self.lock:
            if self.listener:
                self.listener.shutdown(); self.listener.server_close(); self.listener = None
            peers = self

            class PeerHandler(BaseHTTPRequestHandler):
                server_version = 'YourMediaDashboard'; sys_version = ''; timeout = 30
                def log_message(self, *args): pass
                def do_GET(self):
                    if self.path.startswith(PREFIX + '/'): return peers.answer(self)
                    self.send_response(404); self.send_header('X-Suite', '1'); self.send_header('Content-Length', '0'); self.end_headers()
                do_POST = do_GET

            host = '0.0.0.0' if self.state['open_port'] else '127.0.0.1'
            try:
                self.listener = ThreadingHTTPServer((host, port), PeerHandler)
                self.listener.daemon_threads = True
                threading.Thread(target=self.listener.serve_forever, daemon=True).start()
                self.listen_error = ''
            except OSError as error:
                self.listen_error = f'Port {port} is in use by another program ({error.strerror or error}).'
                print('Friend link:', self.listen_error, flush=True)

    def start(self, port):
        self.listen(port)
        threading.Thread(target=self.poll_forever, daemon=True).start()
