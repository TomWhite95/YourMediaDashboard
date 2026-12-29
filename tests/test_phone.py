"""The phone link: who gets in, who doesn't, and that a stranger learns nothing."""
import http.client, json, os, re, sys, time, unittest
from pathlib import Path
sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / 'dashboard')]; sys.dont_write_bytecode = True
import test_dashboard as T
import phone, qr

HELPER = str(Path(__file__).with_name('stand_in_phone.py'))
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 Version/19.0 Mobile/15E148 Safari/604.1'


class Visitor:
    """Someone on the internet, as the helper passes them on."""
    def __init__(self, dash): self.dash, self.cookie, self.csrf = dash, '', ''
    def ask(self, path, method='GET', data=None, **headers):
        port = int(self.dash.door.rsplit(':', 1)[1]); c = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
        head = {'Host': self.dash.host, 'X-Forwarded-For': '203.0.113.9', 'X-Forwarded-Proto': 'https', 'User-Agent': IPHONE, **headers}
        if self.cookie: head['Cookie'] = self.cookie
        if self.csrf: head['X-CSRF-Token'] = self.csrf
        c.request(method, path, json.dumps(data) if data is not None else ('' if method != 'GET' else None), head); r = c.getresponse(); body = r.read(); c.close()
        for v in r.headers.get_all('Set-Cookie') or []:
            if v.startswith(phone.COOKIE + '='): self.set = v; self.cookie = v.split(';')[0]
        return r.status, body.decode('utf-8', 'replace'), r.headers
    def link(self, link):
        path = link.split('ts.net', 1)[1]; got = self.ask(path, 'POST')
        if got[0] == 303: self.csrf = json.loads(self.ask('/api/status')[1])['csrf']
        return got


class PhoneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['MEDIA_PHONE_HELPER'] = HELPER; os.environ['BROWSER'] = 'true'
        try: cls.d = T.Dashboard('Jess', gamertag='Moss Fox')
        finally: del os.environ['MEDIA_PHONE_HELPER']
    @classmethod
    def tearDownClass(cls): cls.d.api('/phone', {'do': 'off'}); cls.d.close()

    def folder(self): return Path(self.d.data) / 'phone' / 'tailscale'
    def until(self, state):
        for _ in range(200):
            now = self.d.api('/phone')
            if now['state'] == state: return now
            time.sleep(.05)
        self.fail(f'{now} never became {state}')
    def ready(self):
        self.d.api('/phone', {'do': 'on'}); self.folder().mkdir(parents=True, exist_ok=True); (self.folder() / 'signed').touch(); (self.folder() / 'allowed').touch()
        now = self.until('ready'); self.d.door = (self.folder() / 'door').read_text(); self.d.host = now['address'][8:]; return now
    def linked(self):
        self.ready(); v = Visitor(self.d); code = self.d.api('/phone', {'do': 'code'}); self.assertEqual(v.link(code['link'])[0], 303); return v

    def test_1_from_the_button_to_the_code(self):
        d = self.d; now = d.api('/phone'); self.assertEqual((now['on'], now['can'], now['here'], now['phones']), (False, True, True, []))
        self.assertIn('isn’t ready', d.fails('/phone', {'do': 'code'})[1])
        d.api('/phone', {'do': 'on'}); self.assertEqual(self.until('login')['url'], 'https://login.tailscale.com/a/test'); (self.folder() / 'signed').touch()
        self.assertIn('funnel', self.until('enable')['url']); (self.folder() / 'allowed').touch(); now = self.until('ready')
        self.assertRegex(now['address'], r'^https://media-[a-z0-9]{6}\.tail-test\.ts\.net$'); self.assertEqual(now['expires'], 1900000000)
        code = d.api('/phone', {'do': 'code'}); self.assertTrue(code['link'].startswith(now['address'] + '/link/')); self.assertIn('<svg', code['svg']); self.assertNotIn('link/', code['svg'])
        # the name stays the same after off and on, and the way it's started keeps it
        d.api('/phone', {'do': 'off'}); self.assertEqual(d.api('/phone')['state'], 'off'); self.assertEqual(self.ready()['address'], now['address'])
        # it comes back by itself
        (self.folder() / 'crash').touch(); time.sleep(.3); self.until('ready')

    def test_2_strangers_get_nothing(self):
        d = self.d; self.ready(); v = Visitor(d); d.add('Lanterns of Vell'); page = v.ask('/')
        self.assertEqual(page[0], 403); self.assertIn('isn’t linked', page[1])
        for word in ('Jess', 'Moss', 'Media', 'assword', 'dashboard', 'Lanterns'): self.assertNotIn(word, page[1])
        self.assertEqual(page[2].get('Server'), 'web')
        for path in ('/static/app.js', '/static/styles.css', '/favicon.ico', '/static/apple-touch-icon.png', '/static/apple-touch-icon.png?k=x', '/app.webmanifest', '/walkthrough/1', '/api/status', '/api/items', '/api/phone', '/api/backup', '/peer/v1/hello', '//api/items', '/api/../api/items', '/link/', '/%6cink/x'):
            status, body, _ = v.ask(path); self.assertEqual(status, 403, path); self.assertLess(len(body), 1600, path); self.assertNotIn('Jess', body)
        for path, data in (('/api/login', {'password': T.PASSWORD}), ('/api/setup', {'password': 'x' * 14}), ('/api/overlay-login', {'key': (Path(d.data) / 'overlay.key').read_text()}), ('/api/reset-link', {'key': (Path(d.data) / 'overlay.key').read_text()}), ('/api/reset', {'code': 'a' * 64, 'password': 'x' * 14}), ('/api/phone', {'do': 'code'})):
            self.assertEqual(v.ask(path, 'POST', data)[0], 403, path)
        self.assertEqual(v.ask('/walkthrough-files/1/' + '1' * 10 + '-' + 'a' * 64 + '/index.html')[0], 404)
        # a sign-in for the ordinary dashboard isn't a key to this door
        v.cookie = d.cookie_header if hasattr(d, 'cookie_header') else f'media_session_{d.port}=' + 'a' * 64; self.assertEqual(v.ask('/api/items')[0], 403)
        for made_up in ('x', '0' * 12 + '.' + 'A' * 43, '.', '0' * 12 + '.'): v.cookie = f'{phone.COOKIE}={made_up}'; self.assertEqual(v.ask('/')[0], 403)

    def test_3_a_phone_that_scanned_it(self):
        d = self.d; self.ready(); code = d.api('/phone', {'do': 'code'}); path = code['link'].split('ts.net', 1)[1]; v = Visitor(d)
        for _ in range(3): self.assertEqual(v.ask(path)[0], 200)   # a preview in a chat app doesn't use it up
        self.assertEqual(v.cookie, ''); self.assertEqual(v.link(code['link'])[0], 303)
        for part in ('Secure', 'HttpOnly', 'SameSite=Lax'): self.assertIn(part, v.set)
        self.assertEqual(Visitor(d).link(code['link'])[0], 403)   # only once
        home = v.ask('/'); self.assertEqual(home[0], 200); self.assertIn('Jess', home[1]); self.assertIn('app.webmanifest', home[1]); self.assertIn(phone.COOKIE, home[2].get('Set-Cookie'))
        icon = re.search(r'/static/apple-touch-icon\.png\?k=[^"]+', home[1]).group(0).replace('&amp;', '&'); self.assertEqual(Visitor(d).ask(icon)[0], 200)
        self.assertEqual(json.loads(v.ask('/app.webmanifest')[1])['display'], 'standalone')
        got = json.loads(v.ask('/api/items', 'POST', {'type': 'books', 'title': 'Salt Road', 'attrs': {'status': 'Backlog'}})[1]); self.assertEqual(got['item']['title'], 'Salt Road')
        csrf, v.csrf = v.csrf, 'wrong'; self.assertEqual(v.ask('/api/items', 'POST', {'type': 'books', 'title': 'x', 'attrs': {}})[0], 403); v.csrf = csrf
        self.assertEqual(v.ask('/api/items', 'POST', {'type': 'books', 'title': 'x', 'attrs': {}}, Origin='https://evil.example')[0], 403)
        # guides, whose frames never send cookies
        game = d.add('Paper Comets'); d.guide(game, [('One', 5)]); frame = v.ask(f'/walkthrough/{game}')[1]; src = re.search(r'<iframe[^>]* src="([^"]+)"', frame).group(1)
        self.assertEqual(Visitor(d).ask(src)[0], 200); self.assertEqual(Visitor(d).ask(re.sub(r'-[a-f0-9]{64}/', '-' + '0' * 64 + '/', src))[0], 404)
        # what belongs to the PC stays there
        now = json.loads(v.ask('/api/phone')[1]); self.assertEqual((now['here'], 'url' in now), (False, False))
        for do in ('code', 'on', 'off', 'forget'): self.assertEqual(v.ask('/api/phone', 'POST', {'do': do})[0], 403)
        self.assertEqual(v.ask('/api/control', 'POST', {'open': 'uninstall'})[0], 403); self.assertEqual(v.ask('/api/login', 'POST', {'password': T.PASSWORD})[0], 404)
        listed = d.api('/phone')['phones'][-1]; self.assertEqual(listed['name'], 'iPhone'); self.assertEqual(set(listed), {'id', 'name', 'created', 'seen'})
        # and it is remembered after a restart, without the key itself being kept
        self.assertNotIn(v.cookie.split('.')[1], (Path(d.data) / 'phone' / 'phone.json').read_text())

    def test_4_out_again(self):
        d = self.d; a, b = self.linked(), self.linked(); first = d.api('/phone')['phones'][-2]['id']
        self.assertEqual(json.loads(b.ask('/api/phone', 'POST', {'do': 'unlink', 'id': first})[1])['here'], False)   # the lost one, from the other
        self.assertEqual((a.ask('/')[0], b.ask('/')[0]), (403, 200)); self.assertEqual(b.ask('/api/logout', 'POST')[0], 200); self.assertEqual(b.ask('/')[0], 403)
        c = self.linked(); code = d.api('/phone', {'do': 'code'}); new = 'another-long-password'
        d.api('/password', {'current': T.PASSWORD, 'new': new}); self.assertEqual(c.ask('/')[0], 403); self.assertEqual(Visitor(d).link(code['link'])[0], 403)
        d.api('/login', {'password': new}); d.csrf = d.api('/status')['csrf']; d.api('/password', {'current': new, 'new': T.PASSWORD}); d.api('/login', {'password': T.PASSWORD}); d.csrf = d.api('/status')['csrf']

    def test_5_nothing_strange_is_opened(self):
        self.ready(); (self.folder() / 'odd').touch(); seen = []
        for _ in range(8): seen.append(self.d.api('/phone')); time.sleep(.1)
        self.assertNotIn('passwd', json.dumps(seen)); self.assertNotIn('evil', json.dumps(seen)); self.until('ready')

    def test_6_forget_and_backup(self):
        d = self.d; v = self.linked(); old = d.api('/phone')['address']; import io, zipfile
        names = zipfile.ZipFile(io.BytesIO(d.raw('/api/backup')[0])).namelist(); self.assertFalse([n for n in names if 'phone' in n])
        d.api('/phone', {'do': 'forget'}); now = d.api('/phone'); self.assertEqual((now['on'], now['phones'], now['state']), (False, [], 'off')); self.assertEqual(v.ask('/')[0], 403)
        self.assertFalse(list(self.folder().glob('*')) if self.folder().exists() else []); self.assertNotEqual(self.ready()['address'], old)



class FriendsTest(unittest.TestCase):
    """The same address, for friends: a code without a domain, and nothing more than the friend link behind it."""
    @classmethod
    def setUpClass(cls):
        os.environ['MEDIA_PHONE_HELPER'] = HELPER; os.environ['BROWSER'] = 'true'
        try: cls.d = T.Dashboard('Jess', gamertag='Moss Fox')
        finally: del os.environ['MEDIA_PHONE_HELPER']
        cls.ada = T.Dashboard('Ada')
    @classmethod
    def tearDownClass(cls): cls.d.api('/phone', {'do': 'forget'}); cls.d.close(); cls.ada.close()
    folder, until, ready, linked = PhoneTest.folder, PhoneTest.until, PhoneTest.ready, PhoneTest.linked
    def reachable(self):
        self.d.api('/phone', {'do': 'friends-on'}); self.folder().mkdir(parents=True, exist_ok=True); (self.folder() / 'signed').touch(); (self.folder() / 'allowed').touch()
        now = self.until('ready'); self.d.door = (self.folder() / 'door').read_text(); self.d.host = now['address'][8:]; return now
    def mine(self): return self.d.api('/friends/manage')['url']

    def test_1_from_the_button_to_a_linked_friend(self):
        d, ada = self.d, self.ada; d.add('Lanterns of Vell'); d.add('Night Ferry', private='yes')
        self.assertIn('address first', d.fails('/friends/invite', {'name': 'Ada'})[1])
        now = d.api('/phone', {'do': 'friends-on'}); self.assertEqual((now['on'], now['friends']), (False, True)); self.assertEqual(self.mine(), ''); self.until('login')
        now = self.reachable(); self.assertEqual(self.mine(), now['address']); self.assertEqual((now['on'], now['friends'], now['phones']), (False, True, []))
        code = d.api('/friends/invite', {'name': 'Ada'})['code']; sent = json.loads(phone.base64.urlsafe_b64decode(code[4:] + '=' * (-len(code[4:]) % 4))); self.assertEqual(sent['u'], now['address'])
        # Ada's PC can't reach ts.net in a test, so her code gets the door itself: the request is the same one the helper passes on
        sent['u'] = d.door; code = 'MS1-' + phone.base64.urlsafe_b64encode(json.dumps(sent).encode()).decode()
        friend = ada.api('/friends/accept', {'code': code})['friend']; self.assertEqual((friend['linked'], friend['error']), (True, ''))
        self.assertEqual({i['title'] for i in ada.api('/friends/library')['items']}, {'Lanterns of Vell'})
        self.assertTrue(d.api('/friends/manage')['friends'][0]['linked'])

    def test_2_nothing_else_is_behind_it(self):
        d = self.d; self.reachable(); v = Visitor(d); hello = v.ask('/peer/v1/hello'); self.assertEqual((hello[0], hello[1]), (200, '{"your_media_dashboard":true}'))
        for path in ('/peer/v1/exchange', '/peer/v1/art/1', '/peer/v1/guide/1/index.html', '/peer/v1/copy/1', '/peer/v1/x'): self.assertIn(v.ask(path)[0], (401, 404), path); self.assertEqual(v.ask(path, 'POST', {'v': 1})[0], 401, path)
        for path in ('/', '/link/' + 'a' * 24, '/peer/', '/peer', '/peer/v1', '/peer/v1/../../api/items', '/peer/v2/hello', '/api/items', '/api/status', '/static/app.js', '/walkthrough/1', '/api/friends/manage'):
            status, body, _ = v.ask(path); self.assertIn(status, (401, 403, 404), path); self.assertNotIn('Jess', body); self.assertNotIn('Lanterns', body)
        self.assertEqual(v.ask('/api/login', 'POST', {'password': T.PASSWORD})[0], 403); self.assertEqual(v.ask('/api/phone', 'POST', {'do': 'friends-off'})[0], 403)
        self.assertIn('isn’t ready', d.fails('/phone', {'do': 'code'})[1])   # no phone codes while that part is off

    def test_3_phones_and_friends_apart(self):
        d = self.d; self.reachable(); v = self.linked(); self.assertEqual(v.ask('/')[0], 200); self.assertEqual(Visitor(d).ask('/peer/v1/hello')[0], 200)
        for do in ('friends-on', 'friends-off'): self.assertEqual(v.ask('/api/phone', 'POST', {'do': do})[0], 403)
        now = d.api('/phone', {'do': 'off'}); self.assertEqual((now['on'], now['friends'], now['state']), (False, True, 'ready'))   # friends keep going
        self.assertEqual(v.ask('/')[0], 403); self.assertEqual(v.ask('/peer/v1/hello')[0], 200)
        d.api('/phone', {'do': 'on'}); self.assertEqual(v.ask('/')[0], 200)
        now = d.api('/phone', {'do': 'friends-off'}); self.assertEqual((now['on'], now['friends'], now['state']), (True, False, 'ready')); self.assertEqual(self.mine(), '')
        self.assertEqual(v.ask('/')[0], 200); self.assertEqual(Visitor(d).ask('/peer/v1/hello')[0], 403)
        self.assertEqual(d.api('/phone', {'do': 'off'})['state'], 'off')

    def test_4_an_address_of_your_own_comes_back(self):
        d = self.d; d.api('/phone', {'do': 'friends-off'}); d.api('/friends/address', {'url': 'https://friends.example.com', 'open_port': False})
        now = self.reachable(); self.assertEqual(self.mine(), now['address']); self.assertIn('Turn that off first', d.fails('/friends/address', {'url': 'https://x.example.com'})[1])
        d.api('/phone', {'do': 'friends-off'}); self.assertEqual(self.mine(), 'https://friends.example.com')
        d.api('/friends/address', {'url': '', 'open_port': False})

    def test_5_friends_switched_off(self):
        d = self.d; self.reachable(); d.api('/profile', {'features': {'friends': False}}); now = d.api('/phone'); self.assertEqual((now['friends'], now['state']), (False, 'off'))
        self.assertIn('switched off', d.fails('/phone', {'do': 'friends-on'})[1]); self.assertEqual(Visitor(d).ask('/peer/v1/hello')[0], 403)
        d.api('/profile', {'features': {'friends': True}}); self.assertTrue(self.until('ready')['friends'])   # and on again, by itself

    def test_6_after_a_restart_and_forget(self):
        d = self.d; now = self.reachable(); d.stop(); os.environ['MEDIA_PHONE_HELPER'] = HELPER
        try: d.start()
        finally: del os.environ['MEDIA_PHONE_HELPER']
        d.api('/login', {'password': T.PASSWORD}); d.csrf = d.api('/status')['csrf']; again = self.until('ready'); self.assertEqual((again['address'], again['friends'], self.mine()), (now['address'], True, now['address']))
        gone = d.api('/phone', {'do': 'forget'}); self.assertEqual((gone['friends'], gone['on'], gone['state'], self.mine()), (False, False, 'off', ''))


@unittest.skipUnless(os.environ.get('PHONE_LINK'), 'needs the real helper')
class RealTest(unittest.TestCase):
    def test_tailscale_answers(self):
        """The program as it is installed, up to the page where a person signs in."""
        os.environ.update(MEDIA_PHONE_HELPER=os.environ['PHONE_LINK'], BROWSER='true')
        try: d = T.Dashboard('Jess')
        finally: del os.environ['MEDIA_PHONE_HELPER']
        try:
            d.api('/phone', {'do': 'on'}); now = {}
            for _ in range(120):
                now = d.api('/phone')
                if now.get('url'): break
                time.sleep(.5)
            self.assertRegex(now.get('url', str(now)), r'^https://login\.tailscale\.com/a/')
            began = time.time(); d.api('/phone', {'do': 'off'}); self.assertLess(time.time() - began, 12); self.assertEqual(d.api('/phone')['state'], 'off')
        finally: d.close()


class PartsTest(unittest.TestCase):
    def test_codes_run_out(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            p = phone.Phone(t); p.state['on'] = True; p.now = {'state': 'ready', 'address': 'https://a.b.ts.net'}; link = p.code()['link']; token = link.rsplit('/', 1)[1]
            p.codes = {k: time.time() - 1 for k in p.codes}; self.assertIsNone(p.redeem(token, '')); self.assertEqual(p.state['phones'], [])
            for _ in range(phone.MAX_PHONES): self.assertTrue(p.redeem(p.code()['link'].rsplit('/', 1)[1], 'Android Mobile'))
            with self.assertRaises(ValueError): p.code()
            with self.assertRaises(ValueError): p.switch(True)
    def test_only_the_person_at_the_pc_sees_pages_open(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            opened = []; p = phone.Phone(t, browse=opened.append); line = json.dumps({'state': 'login', 'url': 'https://login.tailscale.com/a/1'})
            p.heard(line); self.assertEqual(opened, []); p.open_until = time.time() + 60; p.heard(line); p.heard(line); self.assertEqual(opened, ['https://login.tailscale.com/a/1'])
            p.heard(json.dumps({'state': 'login', 'url': 'https://login.tailscale.com.evil.example/'})); p.heard('[]'); p.heard('{"state":5}'); self.assertEqual(len(opened), 1)
    def test_qr(self):
        for n in (1, 14, 15, 42, 62, 84, 106, 122, 152, 180, 213): self.assertIn(len(qr.matrix('x' * n)), range(21, 58, 4))
        with self.assertRaises(ValueError): qr.matrix('x' * 214)


if __name__ == '__main__': unittest.main(defaultTest=['PhoneTest', 'FriendsTest', 'PartsTest', 'RealTest'])
