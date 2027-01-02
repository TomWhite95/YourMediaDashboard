"""Films and episodes somebody watched elsewhere: on their own Jellyfin server, or in anything that tells Trakt. It only reads, and what it finds waits in
a list called "Was this you?" until they say so.

Each comes out as {'key', 'kind': 'movie' or 'episode', 'title', 'year', 'season', 'number', 'name', 'date': the day here, or ''}.
"""
import json, os, re, time, urllib.error, urllib.request
from datetime import datetime, timezone
from urllib.parse import urlencode, urlsplit

import vault

NAMES = {'jellyfin': 'Jellyfin', 'trakt': 'Trakt'}
TRAKT = os.environ.get('MEDIA_TRAKT_TEST', '') if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', os.environ.get('MEDIA_TRAKT_TEST', '')) else 'https://api.trakt.tv'
AGENT, MOST = 'YourMediaDashboard/8', 20000
waiting = {}  # a sign-in that's under way: {service: …}. Forgotten when the dashboard stops


class Away(ValueError): """It can't be reached now. Try again later, without a fuss."""


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a, b = urlsplit(req.full_url), urlsplit(newurl)
        if (a.scheme, a.hostname, a.port) != (b.scheme, b.hostname, b.port): raise ValueError('That address sends you somewhere else. Use the address your browser ends up at.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def web(name, url, headers, body=None, ok=()):
    """(the answer, its headers). ok: numbers that aren't a problem, given back as the answer."""
    try:
        r = urllib.request.build_opener(Stay).open(urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={'User-Agent': AGENT, 'Accept': 'application/json', 'Content-Type': 'application/json', **headers}, method='GET' if body is None else 'POST'), timeout=25)
        with r: raw = r.read(20_000_000); return (json.loads(raw) if raw.strip() else {}), r.headers
    except urllib.error.HTTPError as e:
        if e.code in ok: return e.code, e.headers
        if e.code in (401, 403): raise ValueError(f'{name} doesn’t let your dashboard in any more. Disconnect, and connect it again.') from None
        if e.code == 429 or e.code >= 500: raise Away(f'{name} is busy.') from None
        raise ValueError(f'{name} gave an unexpected answer ({e.code}).') from None
    except OSError: raise Away(f'{name} can’t be reached right now.') from None
    except ValueError as e:
        if isinstance(e, json.JSONDecodeError): raise ValueError(f'That address doesn’t answer like {name}.') from None
        raise


def here(text):
    """The day something was watched, on this PC's calendar. '' when it isn't said."""
    try: t = datetime.fromisoformat(re.sub(r'\.\d+', '', str(text)).replace('Z', '+00:00'))
    except ValueError: return ''
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone().strftime('%Y-%m-%d') if t.year > 1971 else ''


def whole(v): return v if type(v) is int and 0 <= v < 100000 else None
def line(v, most=300): return ' '.join(str(v or '').split())[:most]


# ------------------------------------------------ Jellyfin
def jelly_head(k, token=''): return {'Authorization': f'MediaBrowser Client="Your Media Dashboard", Device="Dashboard", DeviceId="{k["device"]}", Version="8"' + (f', Token="{token}"' if token else '')}


def jelly_start(address, home):
    """Ask the server for a code. home(host) says whether an address is in the house: outside it has to be a secure one."""
    address = str(address or '').strip().rstrip('/'); address = address if '://' in address else 'http://' + address; u = urlsplit(address)
    if u.scheme not in ('http', 'https') or not u.hostname or u.username or u.query or u.fragment: raise ValueError('That isn’t an address. It looks like http://192.168.1.20:8096')
    if u.scheme == 'http' and not home(u.hostname): raise ValueError('That address isn’t secure, so others could see what’s sent. Use one that starts with https, or the address at home.')
    k = {'url': u.geturl().removesuffix('/web'), 'device': os.urandom(12).hex()}
    about, _ = web('Jellyfin', k['url'] + '/System/Info/Public', {})
    if not isinstance(about, dict) or 'Version' not in about: raise ValueError('There’s no Jellyfin at that address.')
    got, _ = web('Jellyfin', k['url'] + '/QuickConnect/Initiate', jelly_head(k), {}, ok=(401, 403, 404, 405))
    if got == 405: got, _ = web('Jellyfin', k['url'] + '/QuickConnect/Initiate', jelly_head(k), ok=(401, 403, 404))
    if not isinstance(got, dict) or not got.get('Secret'): raise ValueError('Quick Connect is switched off on that server. Whoever runs it can switch it on, under Dashboard → General.')
    waiting['jellyfin'] = {**k, 'secret': got['Secret'], 'until': time.time() + 600, 'server': line(about.get('ServerName'), 60)}; return {'code': line(got.get('Code'), 20), 'server': waiting['jellyfin']['server']}


def jelly_ready():
    w = waiting.get('jellyfin')
    if not w or time.time() > w['until']: waiting.pop('jellyfin', None); raise ValueError('That code has run out. Start again.')
    got, _ = web('Jellyfin', w['url'] + '/QuickConnect/Connect?' + urlencode({'secret': w['secret']}), jelly_head(w))
    if not isinstance(got, dict) or not got.get('Authenticated'): return False
    got, _ = web('Jellyfin', w['url'] + '/Users/AuthenticateWithQuickConnect', jelly_head(w), {'Secret': w['secret']}); user = got.get('User') or {}
    if not got.get('AccessToken') or not user.get('Id'): raise ValueError('Jellyfin didn’t finish signing in. Start again.')
    vault.put('jellyfin', {'url': w['url'], 'device': w['device'], 'token': got['AccessToken'], 'user': user['Id'], 'name': line(user.get('Name'), 60), 'server': w['server']}); waiting.pop('jellyfin', None); return True


def jelly_seen(since=''):
    k, out, at = vault.get('jellyfin'), [], 0
    while at < MOST:
        d, _ = web('Jellyfin', k['url'] + '/Items?' + urlencode({'userId': k['user'], 'recursive': 'true', 'includeItemTypes': 'Movie,Episode', 'filters': 'IsPlayed', 'fields': 'ProviderIds,ProductionYear', 'sortBy': 'DatePlayed', 'sortOrder': 'Descending', 'enableUserData': 'true', 'startIndex': at, 'limit': 200}), jelly_head(k, k['token'])); rows = [r for r in d.get('Items') or [] if isinstance(r, dict)]
        for r in rows:
            date = here((r.get('UserData') or {}).get('LastPlayedDate')); ids = r.get('ProviderIds') or {}
            if since and date and date < since: return out
            if since and not date or not (r.get('UserData') or {}).get('Played'): continue
            if r.get('Type') == 'Movie' and ids: out.append({'key': f'jellyfin:{r["Id"]}', 'kind': 'movie', 'title': line(r.get('Name')), 'year': whole(r.get('ProductionYear')), 'season': None, 'number': None, 'name': '', 'date': date})   # a home video has no number of its own
            elif r.get('Type') == 'Episode' and r.get('SeriesName') and whole(r.get('IndexNumber')) is not None: out.append({'key': f'jellyfin:{r["Id"]}', 'kind': 'episode', 'title': line(r['SeriesName']), 'year': None, 'season': whole(r.get('ParentIndexNumber')), 'number': r['IndexNumber'], 'name': line(r.get('Name')), 'date': date})
        at += 200
        if len(rows) < 200: break
    return out


# ------------------------------------------------ Trakt
def trakt_start(client, secret):
    k = {'id': ''.join(str(client or '').split()), 'secret': ''.join(str(secret or '').split())}
    if not all(re.fullmatch(r'[A-Za-z0-9_-]{20,120}', v) for v in k.values()): raise ValueError('Copy both again: the Client ID and the Client Secret are each a long row of letters and numbers.')
    got, _ = web('Trakt', TRAKT + '/oauth/device/code', {}, {'client_id': k['id']}, ok=(400, 401, 403))
    if not isinstance(got, dict) or not got.get('device_code'): raise ValueError('Trakt didn’t know that Client ID. Copy it again.')
    page = str(got.get('verification_url') or ''); page = page if re.fullmatch(r'https://(?:[a-z0-9-]+\.)*trakt\.tv(?:/[\w/-]*)?', page) else 'https://trakt.tv/activate'
    waiting['trakt'] = {**k, 'device': got['device_code'], 'until': time.time() + min(1800, int(got.get('expires_in') or 600))}; return {'code': line(got.get('user_code'), 20), 'page': page, 'every': max(5, int(got.get('interval') or 5))}


def trakt_keep(k, got): vault.put('trakt', {'id': k['id'], 'secret': k['secret'], 'token': got['access_token'], 'again': got.get('refresh_token', ''), 'until': time.time() + int(got.get('expires_in') or 86400) - 3600})


def trakt_ready():
    w = waiting.get('trakt')
    if not w or time.time() > w['until']: waiting.pop('trakt', None); raise ValueError('That code has run out. Start again.')
    got, _ = web('Trakt', TRAKT + '/oauth/device/token', {}, {'code': w['device'], 'client_id': w['id'], 'client_secret': w['secret']}, ok=(400, 404, 409, 410, 418, 429))
    if got in (400, 429, 409): return False
    if not isinstance(got, dict) or not got.get('access_token'): waiting.pop('trakt', None); raise ValueError('That was refused on Trakt.' if got == 418 else 'That code has run out. Start again.')
    trakt_keep(w, got); waiting.pop('trakt', None); return True


def trakt_head():
    k = vault.get('trakt')
    if time.time() > k.get('until', 0):
        got, _ = web('Trakt', TRAKT + '/oauth/token', {}, {'refresh_token': k['again'], 'client_id': k['id'], 'client_secret': k['secret'], 'redirect_uri': 'urn:ietf:wg:oauth:2.0:oob', 'grant_type': 'refresh_token'}); trakt_keep(k, got); k = vault.get('trakt')
    return {'trakt-api-version': '2', 'trakt-api-key': k['id'], 'Authorization': 'Bearer ' + k['token']}


def trakt_seen(since=''):
    out, page, head = [], 1, trakt_head(); start = datetime.fromisoformat(since).astimezone().astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if since else ''
    while page <= MOST // 100:
        rows, h = web('Trakt', TRAKT + '/sync/history?' + urlencode({'page': page, 'limit': 100, **({'start_at': start} if start else {})}), head)
        for r in rows if isinstance(rows, list) else []:
            what = r.get('movie') if r.get('type') == 'movie' else r.get('show') if r.get('type') == 'episode' else None
            if not isinstance(what, dict) or not what.get('title'): continue
            e = r.get('episode') or {}; out.append({'key': f'trakt:{r.get("id")}', 'kind': r['type'], 'title': line(what['title']), 'year': whole(what.get('year')), 'season': whole(e.get('season')), 'number': whole(e.get('number')), 'name': line(e.get('title')), 'date': here(r.get('watched_at'))})
        if not isinstance(rows, list) or len(rows) < 100 or page >= int(h.get('X-Pagination-Page-Count') or page): break
        page += 1; time.sleep(.4)
    return [x for x in out if x['kind'] == 'movie' or x['number'] is not None]


SEEN = {'jellyfin': jelly_seen, 'trakt': trakt_seen}
START = {'jellyfin': jelly_start, 'trakt': trakt_start}; READY = {'jellyfin': jelly_ready, 'trakt': trakt_ready}
def connected(name): return bool(vault.get(name).get('token'))


def same_thing(x): return json.dumps([x['kind'], re.sub(r'\W+', '', x['title'].lower()), x['season'], x['number']] if x['kind'] == 'episode' else ['movie', re.sub(r'\W+', '', x['title'].lower()), x['year']])
def show_key(x): return x['kind'] + ':' + re.sub(r'\W+', '', x['title'].lower()) + ('' if x['kind'] == 'episode' else str(x['year'] or ''))
