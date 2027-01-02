"""A Jellyfin server and Trakt, made up for the tests."""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

STATE = {'yes': False, 'quick': True, 'down': False, 'jelly': [], 'trakt': [], 'asked': [], 'refreshed': 0}


def film(i, title, year, date, ids=True): return {'Id': i, 'Type': 'Movie', 'Name': title, 'ProductionYear': year, 'ProviderIds': {'Imdb': 'tt1'} if ids else {}, 'UserData': {'Played': True, **({'LastPlayedDate': date} if date else {})}}
def part(i, show, s, n, date): return {'Id': i, 'Type': 'Episode', 'Name': f'Part {n}', 'SeriesName': show, 'ParentIndexNumber': s, 'IndexNumber': n, 'ProviderIds': {}, 'UserData': {'Played': True, 'LastPlayedDate': date}}


def start():
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def say(self, code, d=None, **h):
            o = json.dumps(d if d is not None else {}).encode(); self.send_response(code); self.send_header('Content-Length', str(len(o)))
            for k, v in h.items(): self.send_header(k.replace('_', '-'), v)
            self.end_headers(); self.wfile.write(o)
        def go(self):
            n = int(self.headers.get('Content-Length') or 0); body = json.loads(self.rfile.read(n) or b'{}') if n else {}; u = urlsplit(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path; auth = self.headers.get('Authorization', ''); STATE['asked'].append((self.command, p, auth))
            if STATE['down']: return self.say(503)
            if p == '/System/Info/Public': return self.say(200, {'ServerName': 'Attic', 'Version': '10.10.3'})
            if p == '/QuickConnect/Initiate': return self.say(200, {'Secret': 's3cret', 'Code': '482913'}) if STATE['quick'] else self.say(401)
            if p == '/QuickConnect/Connect': return self.say(200, {'Authenticated': STATE['yes'] and q['secret'] == 's3cret'})
            if p == '/Users/AuthenticateWithQuickConnect': return self.say(200, {'AccessToken': 'jtoken', 'User': {'Id': 'u1', 'Name': 'ann'}})
            if p == '/Items': return self.say(200, {'Items': STATE['jelly'][int(q['startIndex']):int(q['startIndex']) + int(q['limit'])]}) if 'Token="jtoken"' in auth and q['userId'] == 'u1' else self.say(401)
            if p == '/oauth/device/code': return self.say(200, {'device_code': 'dev', 'user_code': 'AB12CD34', 'verification_url': 'https://trakt.tv/activate', 'expires_in': 600, 'interval': 5}) if body['client_id'] == 'c' * 40 else self.say(403)
            if p == '/oauth/device/token': return self.say(200, {'access_token': 'ttoken', 'refresh_token': 'again', 'expires_in': 100}) if STATE['yes'] else self.say(400)
            if p == '/oauth/token': STATE['refreshed'] += 1; return self.say(200, {'access_token': 'ttoken2', 'refresh_token': 'again2', 'expires_in': 86400})
            if p == '/sync/history': return self.say(200, STATE['trakt'] if q.get('page') == '1' else [], X_Pagination_Page_Count='1') if auth.startswith('Bearer ttoken') and self.headers.get('trakt-api-key') == 'c' * 40 else self.say(401)
            self.say(404)
        do_GET = do_POST = go
    h = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=h.serve_forever, daemon=True).start(); return h, f'http://127.0.0.1:{h.server_port}'
