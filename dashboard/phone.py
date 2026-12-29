"""Your dashboard on your phone, away from home, without installing anything on it. And an address for friends, the same way.

A small helper program (phone/ in the repository) gives this PC an https address through Tailscale. That address leads to a
door of its own here, never to the ordinary dashboard: only a phone that scanned a code on this PC gets past it. Anyone else
gets the same short page, without a name, a login form or any other sign of what is behind it.

A linked phone holds a long random key in a cookie. Only its fingerprint is kept here, it can be removed at any time, and
changing the password removes them all. Nothing of this is part of a backup.

Friends can use the same address. They get no further than the friend link (peers.py), which answers signed requests only. The
phones and the friends are switched on and off separately, and the helper runs for as long as one of them needs it.
"""
import base64, hashlib, hmac, json, os, re, secrets, subprocess, sys, threading, time, webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import qr

COOKIE = 'ymd_phone'
COOKIE_LIFE = 400 * 86400     # the longest a browser agrees to
CODE_LIFE = 10 * 60
MAX_PHONES = 12
SIGN_IN = 'https://login.tailscale.com/'
WAITING = {'login', 'approve', 'enable'}   # someone has to do something

digest = lambda text: hashlib.sha256(text.encode()).hexdigest()


def kind_of(agent):
    """A name for the list. Browsers don't say more than this."""
    for word, name in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android phone'), ('Windows', 'Windows PC'), ('Macintosh', 'Mac or iPad'), ('CrOS', 'Chromebook'), ('Linux', 'Linux PC')):
        if word in (agent or ''): return 'Android tablet' if word == 'Android' and 'Mobile' not in agent else name
    return 'Phone'


class Phone:
    def __init__(self, data_dir, helper='', browse=webbrowser.open, title=lambda: 'My media', peers=None, friends_on=lambda: True, look=lambda: {'key': 'star', 'back': '#fdf7ed'}):
        self.peers, self.friends_on = peers, friends_on   # the friend link, and whether that part is switched on at all
        self.look = look   # the icon's name and the colours, for the home screen
        self.dir, self.helper, self.browse, self.title = Path(data_dir) / 'phone', str(helper or ''), browse, title
        self.file = self.dir / 'phone.json'
        self.lock = threading.RLock()
        self.codes = {}            # fingerprint of a code -> when it stops working
        self.now = {'state': 'off'}
        self.port = 0              # the door
        self.child = None
        self.running = None
        self.open_until = 0        # pages open by themselves only shortly after the button was pressed on this PC
        self.opened = set()
        self.state = {'on': False, 'name': '', 'icon': secrets.token_hex(12), 'phones': [],
                      'left': '', 'moved': 0,             # after signing out: the address friends still have, and since when there is another one
                      'friends': False, 'given': '', 'before': ''}   # for friends: the address they got, and the one there was before
        try: self.state.update(json.loads(self.file.read_text(encoding='utf-8')))
        except (OSError, ValueError): pass

    # ---------------------------------------------------------------- what is remembered
    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        temp = self.file.with_suffix('.tmp')
        handle = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(handle, 'w', encoding='utf-8') as out: json.dump(self.state, out, ensure_ascii=False, indent=1)
        os.replace(temp, self.file)

    def wanted(self): return bool(self.state['on'] or self.for_friends())
    def for_friends(self): return bool(self.state['friends'] and self.peers and self.friends_on())
    def ready_to_use(self): return bool(self.helper) and Path(self.helper).is_file()

    def status(self, here):
        with self.lock:
            now = dict(self.now)
            if not here: now.pop('url', None)
            return {**now, 'lost': self.out_of_touch(), 'on': self.state['on'], 'can': self.ready_to_use(), 'here': here, 'friends': self.for_friends(),
                    'phones': [{k: p[k] for k in ('id', 'name', 'created', 'seen')} for p in self.state['phones']]}

    def out_of_touch(self):
        """Friends who still have an address from before a sign-out: they pasted my code, and haven't been back since it changed."""
        if not self.peers or not (self.state['moved'] or self.state['left']): return []
        since = self.state['moved'] or time.time() + 1
        return [f['gamertag'] or f['name'] for f in self.peers.friends() if f.get('invited') and f.get('linked') and not f.get('url') and (f.get('last_ok') or 0) < since]

    # ---------------------------------------------------------------- the door
    def open_door(self, app):
        """app is the dashboard's own request handler. The door is the same dashboard, behind the check in guard()."""
        phone = self

        class Door(app):
            def session(self): return self.linked
            def at_this_pc(self): return False
            def version_string(self): return 'web'   # nobody needs to know what this is
            def route(self):
                self.linked = self.renew = None
                if guard(phone, self): super().route()
            def end_headers(self):
                if getattr(self, 'renew', None): self.send_header('Set-Cookie', self.renew); self.renew = None
                super().end_headers()
            def page_bytes(self, raw):
                # What makes it an app on the home screen. Phones fetch that picture without cookies, so its address is its key.
                icon = f"/static/apple-touch-icon.png?k={phone.state['icon']}&amp;v="
                super().page_bytes(raw.replace(b'/static/apple-touch-icon.png?v=', icon.encode()).replace(b'</head>', b'<link rel="manifest" href="/app.webmanifest" crossorigin="use-credentials">'
                                   b'<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes"></head>', 1))
            def log_message(self, *args): pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Door); self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.settle()

    def code(self):
        """A new code to scan. It works once, for one phone, for ten minutes."""
        with self.lock:
            address = self.now.get('address')
            if not address or not self.state['on']: raise ValueError('The address isn’t ready yet.')
            if len(self.state['phones']) >= MAX_PHONES: raise ValueError(f'You can link up to {MAX_PHONES} devices. Remove one first.')
            now = time.time(); self.codes = dict(list({k: v for k, v in self.codes.items() if v > now}.items())[-4:])
            token = secrets.token_urlsafe(18); self.codes[digest(token)] = now + CODE_LIFE
        link = f'{address}/link/{token}'
        return {'link': link, 'svg': qr.svg(link, 'Code to scan with your phone'), 'seconds': CODE_LIFE}

    def redeem(self, token, agent):
        """The cookie for a phone that came with a code that still works, or None."""
        with self.lock:
            if self.codes.pop(digest(token), 0) < time.time(): return None
            key, now = secrets.token_urlsafe(32), int(time.time())
            phone = {'id': secrets.token_hex(6), 'name': kind_of(agent), 'key': digest(key), 'csrf': secrets.token_hex(32), 'created': now, 'seen': now}
            self.state['phones'].append(phone); self.save()
        return self.cookie(f"{phone['id']}.{key}")

    @staticmethod
    def cookie(value, life=COOKIE_LIFE): return f'{COOKIE}={value}; Max-Age={life}; Path=/; Secure; HttpOnly; SameSite=Lax'

    def phone_with(self, value):
        found = re.fullmatch(r'([0-9a-f]{12})\.([A-Za-z0-9_-]{43})', value or '')
        with self.lock:
            phone = next((p for p in self.state['phones'] if p['id'] == found.group(1)), None) if found else None
            if not phone or not hmac.compare_digest(phone['key'], digest(found.group(2))): return None
            if time.time() - phone['seen'] > 3600: phone['seen'] = int(time.time()); self.save()
            return phone

    def unlink(self, ident=None):
        """One phone, or all of them."""
        with self.lock:
            left = [p for p in self.state['phones'] if ident and p['id'] != ident]
            if len(left) != len(self.state['phones']): self.state['phones'] = left; self.save()
            if not ident: self.codes.clear()

    # ---------------------------------------------------------------- on and off
    def switch(self, on, browse=False, what='on'):
        """what is 'on' for the phones, or 'friends' for an address friends can reach."""
        if on and not self.ready_to_use(): raise ValueError('This copy came without the phone link. Run the newest YourMediaDashboardSetup.exe to add it.')
        with self.lock:
            if on:
                self.open_until = time.time() + 15 * 60 if browse else 0; self.opened.clear()
                if not self.state['name']: self.state['name'] = 'media-' + ''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(6))
            self.state[what] = on
            if what == 'on' and not on: self.codes.clear()
            self.save()
        if what == 'friends': self.tell_friends(self.now.get('address') if on else '')
        self.settle(); self.show_page()

    def settle(self):
        """Runs the helper when something needs it, and stops it when nothing does."""
        if self.wanted(): self.start()
        else: self.stop()

    def tell_friends(self, address):
        """Makes the address the one that goes into invite codes, or puts back what was there."""
        if not self.peers or address is None: return
        with self.lock:
            now, given = self.peers.state['url'], self.state['given']
            if address:
                if now != address:
                    if now != given: self.state['before'] = now
                    self.peers.own(address)
                if given != address:
                    if self.state['left'] and self.state['left'] != address: self.state.update(moved=int(time.time()), left='')
                    self.state['given'] = address; self.save()
            elif given:
                if now == given: self.peers.own(self.state['before'])
                self.state.update(given='', before=''); self.save()

    def forget(self):
        """Sign this PC out of Tailscale, unlink every phone, and start from nothing next time."""
        self.unlink()
        with self.lock:
            if self.state['given']: self.state.update(left=self.state['given'], moved=0)
            self.state.update(on=False, friends=False); self.save()
        self.tell_friends('')
        self.stop('forget')
        folder = self.dir / 'tailscale'
        if folder.is_dir():
            for path in sorted(folder.rglob('*'), reverse=True):
                try: path.rmdir() if path.is_dir() and not path.is_symlink() else path.unlink()
                except OSError: pass
        with self.lock: self.state.update(name='', phones=[]); self.save()

    def start(self):
        with self.lock:
            if self.running and self.running.is_alive() or not self.ready_to_use(): return
            self.now = {'state': 'starting'}
            self.running = threading.Thread(target=self.keep, daemon=True); self.running.start()

    def stop(self, word='stop'):
        with self.lock:
            child, running = self.child, self.running
            if word == 'forget' and not (child and child.poll() is None) and self.state['name'] and self.ready_to_use(): child = self.launch()
        if child and child.poll() is None:
            try: child.stdin.write(word + '\n'); child.stdin.flush(); child.stdin.close()
            except (OSError, ValueError): pass
            try: child.wait(15)
            except subprocess.TimeoutExpired: child.kill(); child.wait(5)
        if running and running is not threading.current_thread(): running.join(5)
        with self.lock: self.now = {'state': 'off'}

    def launch(self):
        folder = self.dir / 'tailscale'; folder.mkdir(parents=True, exist_ok=True)
        keep = {k: v for k, v in os.environ.items() if not k.startswith(('TS_', 'TAILSCALE', 'MEDIA_'))}
        command = [sys.executable, '-u', self.helper] if self.helper.endswith('.py') else [self.helper]   # a stand-in, for the tests
        return subprocess.Popen([*command, '-dir', str(folder), '-name', self.state['name'], '-to', f'http://127.0.0.1:{self.port}'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, encoding='utf-8', errors='replace', bufsize=1, env=keep, cwd=Path(self.helper).parent, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

    def keep(self):
        """Runs the helper for as long as the link is on, and starts it again if it ends by itself."""
        misses = 0
        while self.wanted():
            began = time.monotonic()
            try:
                with self.lock:
                    if not self.wanted(): return
                    self.child = child = self.launch()
                for line in child.stdout: self.heard(line)
                child.wait(10)
            except (OSError, ValueError, subprocess.SubprocessError): pass
            if not self.wanted(): return
            misses = 0 if time.monotonic() - began > 120 else misses + 1
            with self.lock:
                if misses > 1 or self.now.get('state') != 'problem': self.now = {'state': 'problem', 'text': self.now.get('text') or 'The link stopped. Starting it again.'}
            for _ in range(min(60, 3 * misses + 1) * 4):
                if not self.wanted(): return
                time.sleep(.25)

    def heard(self, line):
        try: event = json.loads(line)
        except ValueError: return
        if not isinstance(event, dict) or not isinstance(event.get('state'), str): return
        now = {'state': event['state'][:20], 'text': str(event.get('text') or '')[:400]}
        # Pages and addresses are opened and shown, so only the ones that belong here are taken over.
        if str(event.get('url') or '').startswith(SIGN_IN): now['url'] = event['url'][:500]
        if re.fullmatch(r'https://[a-z0-9-]{1,63}(\.[a-z0-9-]{1,63}){1,6}', str(event.get('address') or '')): now['address'] = event['address']
        if type(event.get('expires')) is int and event['expires'] > 0: now['expires'] = event['expires']
        if now.get('address') and self.for_friends(): self.tell_friends(now['address'])   # before anyone is told that it's ready
        with self.lock: self.now = now
        self.show_page()

    def show_page(self):
        """Opens Tailscale's page once, for the person who has just pressed the button on this PC."""
        with self.lock:
            url = self.now.get('url')
            if self.now['state'] not in WAITING or not url or time.time() > self.open_until or url in self.opened: return
            self.opened.add(url)
        try: self.browse(url)
        except Exception: pass


# -------------------------------------------------------------------- the check at the door
PAGE = '''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>{title}</title><style>body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#f6f3ec;color:#26302a;font:17px/1.5 system-ui,sans-serif}}main{{max-width:22rem;padding:2rem;text-align:center}}
h1{{font-size:1.35rem;margin:0 0 .6rem}}p{{margin:0 0 1.2rem}}button{{font:inherit;font-weight:600;padding:.8rem 1.6rem;border:0;border-radius:.8rem;background:#3f5e4f;color:#fff}}</style></head><body><main>{body}</main>{script}</body></html>'''
STRANGER = PAGE.format(title='Not linked', body='<h1>This device isn’t linked</h1><p>Scan the code on the PC again.</p>', script='')
WELCOME = PAGE.format(title='Linking', body='<h1>One moment…</h1><form method="post"><button>Link this phone</button></form>', script='<script>document.forms[0].submit()</script>')
SCRIPT_HASH = 'sha256-' + base64.b64encode(hashlib.sha256(b'document.forms[0].submit()').digest()).decode()


def plain(handler, page, status=200, more=()):
    raw = page.encode(); handler.send_response(status)
    for k, v in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(raw))), ('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow, noarchive'), ('Referrer-Policy', 'no-referrer'),
                 ('X-Content-Type-Options', 'nosniff'), ('X-Frame-Options', 'DENY'), ('Content-Security-Policy', f"default-src 'none'; style-src 'unsafe-inline'; script-src '{SCRIPT_HASH}'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"), *more): handler.send_header(k, v)
    handler.end_headers(); handler.wfile.write(raw)


def guard(phone, handler):
    """True when a linked phone asks. Everything else is answered here."""
    path, method = urlsplit(handler.path).path, handler.command
    if handler.path.startswith('/peer/v1/') and phone.for_friends():   # a friend's dashboard. Everything there is signed, and nothing else is there
        phone.peers.answer(handler); handler.close_connection = True
        return False
    if not phone.state['on']:   # the address is only there for friends
        handler.close_connection = True; plain(handler, STRANGER, 403)
        return False
    sent = re.search(rf'(?:^|;\s*){COOKIE}=([^;\s]*)', '; '.join(handler.headers.get_all('Cookie', [])))
    known = phone.phone_with(sent.group(1)) if sent else None
    if path.startswith('/link/'):
        token = path[6:]
        if known: plain(handler, '', 303, [('Location', '/')])
        elif method == 'GET' and re.fullmatch(r'[A-Za-z0-9_-]{24}', token): plain(handler, WELCOME)   # a preview of the link must not use it up
        elif method == 'POST' and re.fullmatch(r'[A-Za-z0-9_-]{24}', token) and (cookie := phone.redeem(token, handler.headers.get('User-Agent'))):
            plain(handler, '', 303, [('Location', '/'), ('Set-Cookie', cookie)])
        else: plain(handler, STRANGER, 403)
        handler.close_connection = True
        return False
    if known:
        handler.linked = {'sid': known['key'], 'csrf': known['csrf']}
        if path == '/': handler.renew = phone.cookie(sent.group(1))
        if path == '/api/logout' and method == 'POST':
            if handler.requires_login(True):
                phone.unlink(known['id']); handler.result({'ok': True}, headers={'Set-Cookie': phone.cookie('', 0)})
            return False
        # These make a sign-in for the ordinary dashboard, which has no place here. Friends have an address of their own.
        if path in ('/api/login', '/api/setup', '/api/overlay-login', '/api/reset-link', '/api/reset') or path.startswith('/peer/'):
            handler.error('Not found', 404); return False
        if path == '/app.webmanifest':
            look = phone.look(); handler.result({'name': phone.title(), 'short_name': 'My media', 'start_url': '/', 'scope': '/', 'display': 'standalone', 'background_color': look['back'], 'theme_color': look['back'],
                            'icons': [{'src': f"/static/apple-touch-icon.png?k={phone.state['icon']}&v={look['key']}", 'sizes': '180x180', 'type': 'image/png'}, {'src': f"/static/favicon.svg?v={look['key']}", 'sizes': 'any', 'type': 'image/svg+xml'}]})
            return False
        return True
    # A guide's own files are asked for from inside a closed-off frame, which never sends cookies. Their addresses carry a signature.
    key = parse_qs(urlsplit(handler.path).query).get('k', [''])[0]
    if method == 'GET' and (re.match(r'/(?:friends-)?walkthrough-files/', path) or path == '/static/apple-touch-icon.png' and hmac.compare_digest(key.encode(), phone.state['icon'].encode())): return True
    handler.close_connection = True   # whatever was sent along is not read
    if path.startswith('/api/') or method != 'GET': handler.error('This device isn’t linked', 403)
    else: plain(handler, STRANGER, 403)
    return False
