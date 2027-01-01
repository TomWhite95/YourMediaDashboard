#!/usr/bin/env python3
"""Steam, against a stand-in for Steam on this PC. Run: python tests/test_steam.py"""
import base64, json, os, re, sys, threading, time, unittest, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / 'dashboard')]
import test_dashboard as T

ME, KEY = '76561190000000001', 'AB' * 16
LIST = [('ACH_START', 'Out of Bed', 'Finish the first chapter', 0), ('ACH_LAMP', 'Lamplighter', 'Light every lamp', 0), ('ACH_END', 'Home Again', '', 1), ('ACH_DUEL', 'Friendly Fire', 'Win an online duel', 0)]


class FakeSteam(BaseHTTPRequestHandler):
    owned = [(620, 'The Long Lamp™', 2537), (621, 'Paper Comets', 45), (622, 'Iron Orchard: Definitive Edition', 6000), (623, 'Never Started', 0), (624, 'My Typed Hours', 600)]
    have, playing, asked, valid = {'ACH_START': 1780000000}, 0, [], True

    def log_message(self, *_): pass
    def send(self, raw, code=200, kind='application/json', **headers):
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(raw)))
        for k, v in headers.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(raw)

    def do_GET(self):
        url = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(url.query).items()}; me = type(self)
        me.asked.append((url.path, self.path, self.headers.get('x-webapi-key')))
        if url.path == '/openid/login':  # the person signs in here, then Steam sends them back
            who = f'https://steamcommunity.com/openid/id/{ME}'
            answer = {'openid.ns': q['openid.ns'], 'openid.mode': 'id_res', 'openid.op_endpoint': 'https://steamcommunity.com/openid/login', 'openid.claimed_id': who, 'openid.identity': who, 'openid.return_to': q['openid.return_to'],
                      'openid.response_nonce': 'x', 'openid.assoc_handle': '1', 'openid.signed': 'signed,op_endpoint,claimed_id,identity,return_to,response_nonce,assoc_handle', 'openid.sig': 'c2ln'}
            self.send(b'', 302, Location=q['openid.return_to'] + '&' + urlencode(answer)); return
        reply = None
        if 'GlobalAchievementPercentages' in url.path: reply = {'achievementpercentages': {'achievements': [{'name': a, 'percent': '12.34'} for a, *_ in LIST]}}
        elif 'IStoreBrowse' in url.path: reply = {'response': {'store_items': []}}
        elif self.headers.get('x-webapi-key') != KEY: self.send(b'<html>Forbidden</html>', 401); return
        elif 'GetOwnedGames' in url.path: reply = {'response': {'game_count': len(me.owned), 'games': [{'appid': a, 'name': n, 'playtime_forever': m, 'rtime_last_played': 1700000000 + (a - 620) * 86400 if m else 0} for a, n, m in me.owned]}}
        elif 'GetPlayerSummaries' in url.path: reply = {'response': {'players': [{'steamid': ME, 'personaname': 'Lamp Fan', **({'gameid': str(me.playing)} if me.playing else {})}]}}
        elif 'GetSchemaForGame' in url.path: reply = {'game': {'availableGameStats': {'achievements': [{'name': a, 'displayName': n, 'description': d, 'hidden': h} for a, n, d, h in LIST]}}} if q['appid'] == '620' else {'game': {}}
        elif 'GetPlayerAchievements' in url.path: reply = {'playerstats': {'achievements': [{'apiname': a, 'achieved': int(a in me.have), 'unlocktime': me.have.get(a, 0)} for a, *_ in LIST]}}
        self.send(json.dumps(reply).encode()) if reply else self.send(b'', 404)

    def do_POST(self):
        body = parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode()); type(self).asked.append((self.path, '', None))
        self.send(b'ns:http://specs.openid.net/auth/2.0\nis_valid:' + (b'true' if type(self).valid and body['openid.mode'] == ['check_authentication'] else b'false') + b'\n', kind='text/plain')


def fake():
    server = ThreadingHTTPServer(('127.0.0.1', 0), FakeSteam); threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ['MEDIA_STEAM_TEST'] = f'http://127.0.0.1:{server.server_port}'; return server


ROWS = [('ACH_START', 'lamp-ach-0001', 'Out of Bed - Finish the First Chapter', 100), ('ACH_LAMP', 'lamp-ach-0002', 'Lamplighter - Light Every Lamp', 800), ('ACH_END', 'lamp-ach-0003', 'Home Again - Finish the Story', 100)]


def tracker(rows=ROWS, appid=620):
    """A small guide built the way 06_My_Choices.md asks, using its own script word for word."""
    import guides
    block = json.dumps({'appid': appid, 'achievements': [{'api': a, 'id': i, 'title': t, 'points': p, 'toast': 'Well lit, ' + t.split(' - ')[0] + '.'} for a, i, t, p in rows]}).replace('<', '\\u003c')
    return ('<!DOCTYPE html><html data-code="lamp"><head><meta charset="utf-8"><title>The Long Lamp</title><style>body{font:16px system-ui;padding:20px}#toast{position:fixed;right:20px;bottom:20px;background:#274a3a;color:#fff;padding:14px}</style></head><body><h1>The Long Lamp</h1><div id="list"></div><p id="score"></p><div id="toast" hidden></div>'
            f'<script type="application/json" id="steam-achievements" data-guide>{block}</script><script>\n'
            'const ALL=JSON.parse(document.getElementById("steam-achievements").textContent).achievements;let state={};try{state=JSON.parse(localStorage.getItem("lamp-v1")||"{}")}catch{}\n'
            'function publish(){const got=ALL.filter(a=>state[a.id]),p={earned:got.reduce((n,a)=>n+a.points,0),total:1000,objectives:{completed:got.length,total:ALL.length},achievements:got.map(a=>({id:a.id,title:a.title,points:a.points,earnedAt:state[a.id]}))};localStorage.setItem("lamp-v1",JSON.stringify(state));localStorage.setItem("gamerscore",JSON.stringify(p));'
            'document.getElementById("score").textContent=p.earned+" / 1000 G";document.getElementById("list").innerHTML=ALL.map(a=>`<label style="display:block"><input type="checkbox" value="${a.id}" ${state[a.id]?"checked":""} ${SteamSync.has.has(a.id)?"disabled":""}> ${a.title} ${SteamSync.has.has(a.id)?"<b>From Steam</b>":""}</label>`).join("")}\n'
            'document.getElementById("list").addEventListener("change",e=>{if(e.target.checked)state[e.target.value]=new Date().toISOString();else delete state[e.target.value];publish()});\n'
            + guides.STEAM_JS + '\npublish();SteamSync.start((id,at,fresh)=>{state[id]=at||state[id]||new Date().toISOString();publish();if(fresh){const t=document.getElementById("toast");t.textContent=ALL.find(a=>a.id===id).toast;t.hidden=false}});</script></body></html>')


def until(test, seconds=15):
    for _ in range(int(seconds * 5)):
        if value := test(): return value
        time.sleep(.2)
    raise AssertionError('timed out')


class SteamTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = fake(); cls.d = T.Dashboard('Ann'); d = cls.d
        cls.mine = d.add('Iron Orchard', status='Completed', rating='4.5', notes='Loved the pears', completed_date='2025-02-03')
        cls.typed = d.add('My Typed Hours', status='Completed', length='7', notes='Mine')

    @classmethod
    def tearDownClass(cls): cls.d.close(); cls.server.shutdown()

    def item(self, i): return next(x for x in self.d.api('/items')['items'] if x['id'] == i)
    def named(self, t): return next((x for x in self.d.api('/items')['items'] if x['title'] == t), None)

    def upload(self, item, text): self.d.api(f'/items/{item}/walkthrough', {'filename': 'g.html', 'data': base64.b64encode(text.encode()).decode()})

    def test_a_nothing_without_signing_in(self):
        time.sleep(1); self.assertEqual(FakeSteam.asked, [])  # Steam isn't contacted until someone chooses it
        self.assertEqual(self.d.api('/steam'), {'signed_in': False, 'connected': False, 'name': '', 'sync': True, 'hours': True, 'here': False, 'checked': None, 'problem': ''})
        self.assertEqual(self.d.fails('/steam/library')[0], 409); self.assertIn('Sign in', self.d.fails('/steam/key', {'key': KEY})[1])
        with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(f'http://127.0.0.1:{self.d.port}/api/steam')

    def test_b_signing_in(self):
        go = lambda url: self.d.open_.open(url, timeout=20).read().decode()
        url = self.d.api('/steam/login', {})['url']; q = parse_qs(urlsplit(url).query)
        self.assertTrue(q['openid.return_to'][0].startswith(f'http://127.0.0.1:{self.d.port}/steam/return?state='))
        # Forged, replayed and refused answers leave nothing behind.
        back = q['openid.return_to'][0]; forged = {'openid.mode': 'id_res', 'openid.claimed_id': 'https://steamcommunity.com/openid/id/' + ME, 'openid.identity': 'https://steamcommunity.com/openid/id/' + ME, 'openid.return_to': back, 'openid.op_endpoint': 'https://evil.example/login', 'openid.signed': 'claimed_id'}
        self.assertIn('didn’t add up', go(back + '&' + urlencode(forged))); self.assertIn('expired', go(back + '&' + urlencode(forged)))
        self.assertIn('expired', go(f'http://127.0.0.1:{self.d.port}/steam/return?state=guess&' + urlencode(forged)))
        FakeSteam.valid = False; self.assertIn('didn’t confirm', go(self.d.api('/steam/login', {})['url'])); FakeSteam.valid = True
        self.assertFalse(self.d.api('/steam')['signed_in'])
        self.assertIn('Signed in', go(self.d.api('/steam/login', {})['url'])); self.assertTrue(self.d.api('/steam')['signed_in'])
        self.assertIn('32', self.d.fails('/steam/key', {'key': 'nope'})[1]); self.assertIn('did not accept', self.d.fails('/steam/key', {'key': 'CD' * 16})[1])
        now = self.d.api('/steam/key', {'key': KEY.lower()}); self.assertTrue(now['connected']); self.assertEqual(now['name'], 'Lamp Fan')
        self.assertNotIn(KEY, json.dumps(now)); self.assertNotIn(ME, json.dumps(now))

    def test_c_the_list_and_import(self):
        rows = {g['appid']: g for g in self.d.api('/steam/library')['games']}; before = len(self.d.api('/items')['items'])
        self.assertEqual([rows[a]['state'] for a in (620, 621, 622, 623, 624)], ['new', 'new', 'maybe', 'new', 'match'])
        self.assertEqual((rows[620]['name'], rows[620]['hours'], rows[623]['hours']), ('The Long Lamp', '42.3', ''))
        self.assertEqual(before, len(self.d.api('/items')['items'])); self.assertIn('at least one', self.d.fails('/steam/import', {'games': []})[1])
        pick = lambda *g: self.d.api('/steam/import', {'games': [{'appid': a, 'do': w} for a, w in g]})
        r = pick((620, 'keep'), (622, 'keep'), (623, 'keep'), (624, 'keep')); self.assertEqual((r['added'], r['filled']), (2, 2))
        lamp = self.named('The Long Lamp'); self.assertEqual((lamp['attrs']['status'], lamp['attrs']['length'], lamp['attrs']['platform']), ('Backlog', '42.3', 'PC (Steam)'))
        known = self.d.api('/items')['steam']; self.assertIn(lamp['id'], known); self.assertIn(self.mine, known)  # these show their hours on their cards
        self.assertNotIn('steam', self.d.api('/items')['items'][0])
        mine = self.item(self.mine)['attrs']; self.assertEqual((mine['length'], mine['rating'], mine['notes'], mine['status'], mine['completed_date']), ('100', '4.5', 'Loved the pears', 'Completed', '2025-02-03'))
        self.assertEqual(self.item(self.typed)['attrs']['length'], '7'); self.assertIsNone(self.named('Paper Comets'))
        self.assertTrue(self.d.api('/steam')['hours']); self.assertFalse(self.d.api('/steam/sync', {'hours': False})['hours']); self.assertTrue(self.d.api('/steam')['sync'])
        FakeSteam.owned = [(a, n, m + 60 if a != 623 else m) for a, n, m in FakeSteam.owned]
        states = {g['appid']: g['state'] for g in self.d.api('/steam/library?fresh=1')['games']}; self.assertEqual([states[a] for a in (620, 622, 623, 624)], ['update', 'update', 'same', 'same'])
        # Switched on, hours Steam wrote follow by themselves, and nothing else does.
        self.assertEqual(self.named('The Long Lamp')['attrs']['length'], '42.3'); before = self.item(self.mine); self.d.api('/steam/sync', {'hours': True})
        until(lambda: self.named('The Long Lamp')['attrs']['length'] == '43.3'); now = self.item(self.mine); self.assertEqual(now['attrs'], {**before['attrs'], 'length': '101'}); self.assertEqual(now['updated_at'], before['updated_at'])
        self.assertEqual(self.item(self.typed)['attrs']['length'], '7'); self.assertEqual({g['appid']: g['state'] for g in self.d.api('/steam/library')['games']}[620], 'same')
        self.d.api(f'/items/{self.named("Never Started")["id"]}', {'attrs': {'rating': '3'}}, 'PATCH'); time.sleep(1.1)
        r = self.d.api('/steam/undo', {}); self.assertEqual(r['restored'], 2)
        self.assertEqual(self.item(self.mine)['attrs'].get('length', ''), ''); self.assertEqual(self.item(self.typed)['attrs']['length'], '7'); self.assertIsNone(self.named('The Long Lamp'))
        self.assertIn('no Steam import', self.d.fails('/steam/undo', {})[1])
        pick((620, 'keep'), (624, 'hours')); self.assertEqual(self.item(self.typed)['attrs']['length'], '11')
        pick((621, 'add')); self.d.api('/steam/undo', {}); self.assertIsNone(self.named('Paper Comets')); self.assertIsNotNone(self.named('The Long Lamp'))
        self.d.api('/steam/undo', {}); self.assertEqual(self.item(self.typed)['attrs']['length'], '7'); pick((620, 'keep'))

    def test_d_making_a_guide(self):
        import io, zipfile
        pack = lambda **q: zipfile.ZipFile(io.BytesIO(self.d.raw('/api/guide-builder?' + urlencode(q))[0]))
        self.assertFalse([n for n in pack().namelist() if '06_' in n])
        online = pack(online='1').read('Guide Builder/06_My_Choices.md').decode(); self.assertIn('include them', online); self.assertNotIn('Steam', online)
        self.assertEqual(self.d.api('/steam/game?title=The%20Long%20Lamp'), {'appid': 620, 'name': 'The Long Lamp', 'count': 4})
        self.assertEqual(self.d.api('/steam/game?title=x&appid=' + 'https%3A%2F%2Fstore.steampowered.com%2Fapp%2F620%2FLamp%2F')['appid'], 620)
        self.assertEqual(self.d.api('/steam/game?title=Unknown'), {'appid': None}); self.assertIn('no achievements', self.d.fails('/steam/game?title=Paper%20Comets')[1])
        self.assertIn('Choose the Steam game', self.d.fails('/guide-builder?achievements=steam')[1])
        text = pack(achievements='steam', appid='620').read('Guide Builder/06_My_Choices.md').decode()
        for word in ('ACH_START', 'ACH_DUEL', 'steam-achievements', 'leave them out'): self.assertIn(word, text)
        for secret in (KEY, KEY.lower(), ME, 'Lamp Fan'): self.assertNotIn(secret, text)
        ask = lambda **q: pack(achievements='steam', appid='620', **q).read('Guide Builder/06_My_Choices.md').decode()
        full = ask(type='completionist')
        for words in ('everything that can still be earned', 'statistics, levelling, skills, upgrades', 'those that need online play', 'I have none, so leave out every achievement that comes from DLC'): self.assertIn(words, full)
        self.assertNotIn('those that need online play', ask(type='completionist', online='1')); self.assertNotIn('no grinding', ask(type='completionist', online='1')); self.assertNotIn('one playthrough', full.split('What else changes')[0])
        for kind in ('main-story', 'curated'):
            text = ask(type=kind, dlc=' The "Low\n Tide" pack ')
            for words in ('leave out all of the rivals', 'In the Stage 2 handoff, say which', 'one playthrough can earn all of it', '''in my own words: "The 'Low Tide' pack"'''): self.assertIn(words, text)
            self.assertNotIn('levelling', text)
        self.assertNotIn('rivals', ask(type='creators-vision')); self.assertIn('I have none', ask(type='curated', dlc='None')); self.assertNotIn('DLC', pack(online='1', type='curated', dlc='x').read('Guide Builder/06_My_Choices.md').decode())
        self.assertIn('06_My_Choices.md', self.d.api('/guides/message', {'game': 'X', 'achievements': 'steam'})['message']); self.assertIn('06_', self.d.api('/guides/message', {'game': 'X'})['message'])   # the finished banner is for that game

    def test_e_guides_tick_themselves(self):
        lamp = self.named('The Long Lamp')['id']; self.upload(lamp, tracker())
        got = until(lambda: self.item(lamp)['guide_progress'])
        self.assertEqual((got['gamerscore'], got['core']), ({'earned': 100, 'total': 1000}, {'done': 1, 'total': 3})); self.assertEqual(self.d.api('/steam/news?after=0')['news'], [])  # already had it: not news
        self.assertEqual(self.d.api('/achievements')['achievements'][0]['date'], '2026-05-28T20:26:40Z')
        FakeSteam.playing = 620; time.sleep(6); FakeSteam.have['ACH_LAMP'] = int(time.time()); FakeSteam.have['ACH_DUEL'] = int(time.time())
        news = until(lambda: self.d.api('/steam/news?after=0')['news'], 20); self.assertEqual([(n['id'], n['points'], n['game'], n['toast']) for n in news], [('lamp-ach-0002', 800, 'The Long Lamp', 'Well lit, Lamplighter.')])
        self.assertEqual(self.item(lamp)['guide_progress']['gamerscore']['earned'], 900)
        self.assertEqual([r['id'] for r in self.d.api(f'/items/{lamp}/steam')['unlocked']], ['lamp-ach-0001', 'lamp-ach-0002'])
        # The guide saves without them (it was open somewhere else): what Steam has still counts, and a hand-made tick stays.
        page = self.d.raw(f'/walkthrough/{lamp}')[0].decode(); self.assertIn('"steam": {"site": "Steam", "live": true', page)
        src = re.search(r'src="(/walkthrough-files/[^"]+)"', page).group(1); self.assertIn('lamp-ach-0002', self.d.raw(src)[0].decode().split('const steam=')[1][:400])
        self.d.api(f'/items/{lamp}/guide-progress', {'storage': {}, 'progress': {'mode': 'game', 'core': {'done': 1, 'total': 3}, 'optional': None, 'episodes': None, 'core_pct': 33, 'gamerscore': {'earned': 100, 'total': 1000}, 'achievements': [{'id': 'lamp-ach-0003', 'title': 'Home Again', 'points': 100}]}})
        got = self.item(lamp)['guide_progress']; self.assertEqual((got['gamerscore']['earned'], got['core']['done'], len(got['achievements'])), (1000, 3, 3))

    def test_f_custom_guides_are_left_alone(self):
        own = self.d.add('Custom Lamp', status='In-Progress'); self.upload(own, T.GUIDE); self.d.api('/steam/check', {}); time.sleep(2)
        self.assertIsNone(self.item(own)['guide_progress']); self.assertEqual(self.d.api(f'/items/{own}/steam'), {'follows': False, 'unlocked': []})
        for bad in ('{"appid":"620","achievements":[]}', 'x', '{"appid":620,"achievements":[{"api":"ACH_START","id":"","title":"x","points":-5}]}', '[]'):
            self.upload(own, f'<!DOCTYPE html><html><head></head><body><script type="application/json" id="steam-achievements">{bad}</script></body></html>'); self.assertFalse(self.d.api(f'/items/{own}/steam')['follows'])

    def test_g_nothing_leaks(self):
        for path, address, _ in FakeSteam.asked: self.assertNotIn(KEY, address.upper())
        self.assertEqual({p for p, *_ in FakeSteam.asked if not p.startswith('/assets/')} - {'/openid/login'}, set(__import__('steam').READS.values()))
        log = (self.d.data.parent / 'log.txt').read_text(); backup = self.d.raw('/api/backup')[0]
        import io, zipfile
        z = zipfile.ZipFile(io.BytesIO(backup)); everything = log.encode() + b''.join(z.read(n) for n in z.namelist())
        for secret in (KEY, KEY.lower(), ME): self.assertNotIn(secret.encode(), everything)
        self.assertNotIn('steam.json', ''.join(z.namelist()))
        if os.name != 'nt': self.assertEqual((self.d.data / 'steam.json').stat().st_mode & 0o777, 0o600)

    def test_ga_the_key_goes_only_where_it_is_needed(self):
        self.assertEqual({k for p, _, k in FakeSteam.asked if 'IStoreBrowse' in p or 'GlobalAch' in p}, {None})

    def test_h_disconnecting(self):
        lamp = self.named('The Long Lamp')['id']; self.d.api('/steam/sync', {'on': False}); self.assertEqual(self.d.api(f'/items/{lamp}/steam')['unlocked'], [])
        self.d.api('/steam', {}, 'DELETE'); self.assertFalse((self.d.data / 'steam.json').exists()); time.sleep(1); asked = len(FakeSteam.asked); time.sleep(11); self.assertEqual(len(FakeSteam.asked), asked)
        self.assertIsNotNone(self.named('The Long Lamp')); self.assertEqual(self.item(lamp)['guide_progress']['gamerscore']['earned'], 1000)


class BusyFileTest(unittest.TestCase):
    def test_a_file_being_read_is_waited_for(self):
        """On Windows, disconnecting could fail when the file was being read at that moment."""
        import steam
        seen = []
        def busy(): seen.append(1); return 'done' if len(seen) > 2 else (_ for _ in ()).throw(PermissionError(13, 'in use'))
        self.assertEqual((steam.patiently(busy), len(seen)), ('done', 3))
        with self.assertRaises(PermissionError): steam.patiently(lambda: (_ for _ in ()).throw(PermissionError(13, 'in use')), tries=1)


class ManyAtOnceTest(unittest.TestCase):
    """Covers several at a time, and facts about many games in one request."""
    def setUp(self):
        import artwork, lookup, steam
        self.a, self.l, self.s = artwork, lookup, steam; self.kept = [(lookup, 'get', lookup.get), (artwork, 'download', artwork.download), (steam, 'read', steam.read)]; self.asked = []
        value = lambda v: {'rank': 'normal', 'mainsnak': {'snaktype': 'value', 'datavalue': {'value': v}}}
        claims = lambda number, genre: {'P1733': [value(str(number))], 'P136': [value({'id': genre})], 'P178': [value({'id': 'Q90'})]}
        self.entities = {'Q1': {'claims': claims(101, 'Q80'), 'sitelinks': {'enwiki': {'title': 'Tidewrack'}}}, 'Q2': {'claims': claims(102, 'Q81')}, 'Q3': {'claims': claims(103, 'Q80')}, 'Q4': {'claims': claims(103, 'Q81')}}
        def get(address, q):
            self.asked.append(q)
            if q.get('list') == 'search': return {'query': {'search': [{'title': k} for k, e in self.entities.items() if f"P1733={e['claims']['P1733'][0]['mainsnak']['datavalue']['value']}" in q['srsearch'].removeprefix('haswbstatement:').split('|')]}}
            if q.get('props') == 'labels': return {'entities': {k: {'labels': {'en': {'value': {'Q80': 'adventure video game', 'Q81': 'racing', 'Q90': 'Lamp Works'}[k]}}} for k in q['ids'].split('|')}}
            if q.get('action') == 'wbgetentities': return {'entities': {k: self.entities[k] for k in q['ids'].split('|')}}
            return {'query': {'pages': []}}
        lookup.get = get
    def tearDown(self):
        for module, name, was in self.kept: setattr(module, name, was)

    def test_facts(self):
        many = list(range(101, 141)); ready = self.l.steam_batch(many, 0); self.assertEqual(len(self.asked), 5)  # three searches, the entries, the names
        self.assertTrue(all(len(q['srsearch']) <= 300 for q in self.asked if 'srsearch' in q)); self.assertEqual([ready['items'][n] for n in (101, 102, 103, 104)], ['Q1', 'Q2', None, None])
        self.asked.clear(); got = self.s.details('Tidewrack', 101, 'facts', True, ready); self.assertEqual((self.asked, got['asked']), ([], False))
        self.assertEqual({k: got['attrs'][k] for k in ('genre', 'creator')}, {'genre': 'Adventure', 'creator': 'Lamp Works'}); self.assertIn('Tidewrack', got['attrs']['links'])
        self.assertEqual(self.s.details('Tidewrack', 101, 'facts', True)['attrs'], got['attrs']); self.assertTrue(self.asked)  # the same answer as asking for one
        self.assertTrue(self.s.details('Unknown', 104, 'facts', True, ready)['asked']); self.assertEqual(len(self.l.steam_batch([4294967295 - n for n in range(4)], 0)['items']), 4)
    def test_wikipedia_is_busy(self):
        good, turns = self.l.get, []
        def busy(address, q):
            turns.append(1)
            if len(turns) in (1, 2, 4): raise self.l.Busy('busy')
            return good(address, q)
        self.l.get = busy; self.assertEqual(self.l.steam_batch([101, 102], 0)['items'], {101: 'Q1', 102: 'Q2'})
        def always(*_): raise self.l.Busy('busy')
        self.l.get = always
        with self.assertRaises(self.l.Busy): self.l.steam_batch([101], 0)
    def test_an_empty_answer_for_many_is_not_trusted(self): self.assertIsNone(self.l.steam_batch(range(900, 910), 0))

    def test_covers(self):
        self.s.read = lambda what, key='', **q: self.asked.append(q) or {'response': {'store_items': []}}
        def download(url, *_):
            number = int(re.search(r'/apps/(\d+)/', url).group(1)); time.sleep(.1)
            if number % 10 == 1: raise ValueError('Steam has nothing for that.')
            if number % 10 == 2: raise ValueError('Could not reach Steam from this PC. Check its internet connection.')
            return T.PNG
        self.a.download = download; start = time.time(); got = {a: (raw, again) for a, raw, again in self.s.covers(list(range(100, 130)))}
        self.assertEqual(len(self.asked), 1); self.assertLess(time.time() - start, 1.8); self.assertEqual((got[100], got[101], got[102]), ((T.PNG, False), (None, False), (None, True))); self.assertEqual(len(got), 30)
        self.asked.clear(); list(self.s.covers([100], False)); self.assertEqual(self.asked, [])


class DetailsTest(unittest.TestCase):
    def setUp(self):
        import artwork, lookup, steam
        self.s, self.kept = steam, [(lookup, k, getattr(lookup, k)) for k in ('pages', 'details', 'steam_item')] + [(artwork, 'download', artwork.download), (steam, 'read', steam.read)]
        page = lambda t, q: {'title': t, 'pageprops': {'wikibase_item': q}, 'thumbnail': {'source': f'https://upload.wikimedia.org/{q}.png'}}
        self.facts = {'Q1': {'attrs': {'genre': 'Shooter'}, 'steam': [3970]}, 'Q2': {'attrs': {'genre': 'Puzzle', 'creator': 'Valve', 'length': '9'}, 'steam': [480490]}, 'Q3': {'attrs': {'genre': 'Racing'}, 'steam': []}}
        self.found, self.item, self.missing, self.asked, self.assets = [page('Prey (2006 video game)', 'Q1'), page('Prey (2017 video game)', 'Q2')], None, (), [], {}
        lookup.pages = lambda *a, **k: self.found; lookup.details = lambda kind, q, title='': self.facts[q]; lookup.steam_item = lambda appid: self.item
        def get(url, *_):
            self.asked.append(url)
            if any(m in url for m in self.missing): raise ValueError('nothing there')
            return T.PNG
        artwork.download = get; steam.read = lambda what, key='', **q: {'response': {'store_items': [{'appid': json.loads(q['input_json'])['ids'][0]['appid'], 'assets': self.assets}]}}
    def tearDown(self):
        for module, name, value in self.kept: setattr(module, name, value)

    def test_the_cover_is_steams_own(self):
        got = self.s.details('Prey', 480490); self.assertEqual(got['cover'], T.PNG); self.assertEqual(self.asked, ['https://shared.steamstatic.com/store_item_assets/steam/apps/480490/library_600x900_2x.jpg'])
        hashed = 'a' * 40 + '/library_600x900_2x.jpg'; self.assets = {'asset_url_format': 'steam/apps/480490/${FILENAME}?t=17', 'library_capsule_2x': hashed}  # where newer games keep it
        self.asked.clear(); self.s.details('Prey', 480490); self.assertEqual(self.asked, [f'https://shared.steamstatic.com/store_item_assets/steam/apps/480490/{hashed}?t=17'])
        for bad in ({'asset_url_format': 'steam/apps/1/${FILENAME}', 'library_capsule': 'x.jpg'}, {'asset_url_format': 'steam/apps/480490/${FILENAME}', 'library_capsule': '../../x.jpg'}, {'asset_url_format': None}):
            self.assets = bad; self.assertEqual(len(self.s.cover_addresses(480490)), 2)
        self.asked.clear(); self.missing = ('steamstatic',); self.s.details('Prey', 480490); self.assertIn('wikimedia.org/Q2', self.asked[-1])  # and the right article's picture without one

    def test_the_facts_belong_to_the_same_game(self):
        self.assertEqual(self.s.details('Prey', 480490)['attrs'], {'genre': 'Puzzle', 'creator': 'Valve'})  # not the 2006 game, which comes first
        self.assertEqual(self.s.details('Prey', 3970)['attrs'], {'genre': 'Shooter'}); self.assertEqual(self.s.details('Prey', 999)['attrs'], {})
        self.item = 'Q3'; self.assertEqual(self.s.details('Anything', 5)['attrs'], {'genre': 'Racing'})  # Wikidata knows the number
        self.item = None; self.assertEqual(self.s.details('Quite Another Title', 5)['attrs'], {})

    def test_wikipedia_first_and_wikipedia_down(self):
        self.s.details('Prey', 480490, 'wikipedia'); self.assertIn('wikimedia.org/Q2', self.asked[-1])
        import lookup
        def down(*a): raise ValueError('Could not reach Wikipedia')
        lookup.steam_item = down; got = self.s.details('Prey', 480490); self.assertEqual((got['cover'], got['again'], got['attrs']), (T.PNG, 'Could not reach Wikipedia', {}))
        self.asked.clear(); self.s.details('Prey', 480490, 'steam', True); self.assertEqual(self.asked, [])


if __name__ == '__main__': unittest.main()
