"""How long a game takes to finish: the story, with extras, and everything. From IGDB, with the person's own free keys, and never mixed up with the
hours it took them. Asked about one game at a time, kept for a month, and only what is surely the same game counts.
"""
import json, os, re, threading, time, urllib.error, urllib.request
from urllib.parse import urlencode

import vault

KEEP, LOCK = 30 * 86400, threading.Lock()
_pass, _last = {}, [0.0]
TEST = os.environ.get('MEDIA_IGDB_TEST', '')
SIGN_IN, API = (TEST + '/token', TEST + '/v4') if TEST else ('https://id.twitch.tv/oauth2/token', 'https://api.igdb.com/v4')
AGENT = 'YourMediaDashboard/8 (self-hosted personal library)'


class Problem(ValueError): pass


def ready(): return bool(vault.get('igdb').get('id'))


def send(url, data, headers):
    """One request, never more than three a second."""
    with LOCK:
        wait = .34 - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data.encode(), headers={'User-Agent': AGENT, 'Accept': 'application/json', **headers}, method='POST'), timeout=20) as r: return json.loads(r.read(2_000_000))
    except urllib.error.HTTPError as e:
        raise Problem({400: 'IGDB didn’t understand the question. It may have changed.', 401: 'IGDB didn’t accept your keys. Check both of them.', 403: 'IGDB didn’t accept your keys. Check both of them.', 429: 'IGDB is limiting requests. Wait a minute and try again.'}.get(e.code, f'IGDB returned an error ({e.code}). Try again later.')) from None
    except OSError: raise Problem('Could not reach IGDB from this PC. Check its internet connection.') from None
    except ValueError: raise Problem('IGDB sent an unreadable reply. Try again later.') from None


def sign_in(keys):
    r = send(SIGN_IN, urlencode({'client_id': keys['id'], 'client_secret': keys['secret'], 'grant_type': 'client_credentials'}), {'Content-Type': 'application/x-www-form-urlencoded'})
    if not isinstance(r, dict) or not isinstance(r.get('access_token'), str): raise Problem('IGDB didn’t accept your keys. Check both of them.')
    _pass.update(id=keys['id'], token=r['access_token'], until=time.time() + max(60, int(r.get('expires_in') or 3600)) - 60)


def ask(what, question, again=True):
    keys = vault.get('igdb')
    if not keys.get('id'): raise Problem('Connect IGDB in Settings → Connections first.')
    if _pass.get('id') != keys['id'] or time.time() > _pass.get('until', 0): sign_in(keys)
    try: r = send(f'{API}/{what}', question, {'Client-ID': keys['id'], 'Authorization': 'Bearer ' + _pass['token'], 'Content-Type': 'text/plain'})
    except Problem as e:
        if again and 'didn’t accept' in str(e): _pass.clear(); return ask(what, question, False)  # the pass ran out early
        raise
    return [x for x in r if isinstance(x, dict)] if isinstance(r, list) else []


def connect(client, secret):
    keys = {'id': ''.join(str(client or '').split()), 'secret': ''.join(str(secret or '').split())}
    if not all(re.fullmatch(r'[A-Za-z0-9]{20,60}', v) for v in keys.values()): raise Problem('Copy both again: the Client ID and the Client Secret are each about 30 letters and numbers.')
    _pass.clear(); sign_in(keys); vault.put('igdb', keys)


def disconnect(): _pass.clear(); vault.put('igdb', None)
def plain(t): return re.sub(r'[^a-z0-9]+', '', str(t).lower().replace('&', 'and'))


def by_steam(appid):
    for field in ('external_game_source', 'category'):  # its new name, and the one it had
        try: rows = ask('external_games', f'fields game,uid; where uid = "{int(appid)}" & {field} = 1; limit 5;')
        except Problem as e:
            if 'understand' in str(e): continue
            raise
        return next((r['game'] for r in rows if type(r.get('game')) is int), None)
    return None


def find(title, year='', appid=None):
    """(the number of the one it surely is or None, others it could be)"""
    if appid and (n := by_steam(appid)): return n, []
    q = re.sub(r'["\\;]', ' ', str(title))[:150].strip(); rows = ask('games', f'search "{q}"; fields name,first_release_date,alternative_names.name; limit 15;') if q else []; want = plain(title)
    came = lambda r: time.gmtime(r['first_release_date']).tm_year if type(r.get('first_release_date')) is int else 0
    same = [r for r in rows if want in {plain(r.get('name')), *(plain(a.get('name')) for a in r.get('alternative_names') or [] if isinstance(a, dict))}]
    if str(year).isdigit() and len(same) > 1: same = [r for r in same if abs(came(r) - int(year)) <= 1] or same
    if len(same) == 1: return same[0]['id'], []
    return None, [{'id': r['id'], 'name': str(r.get('name'))[:200], 'year': came(r) or ''} for r in (same or rows)[:6] if type(r.get('id')) is int]


def times(game):
    """{'story', 'extras', 'all': hours, 'people'}; empty when nobody sent in a time."""
    row = next(iter(ask('game_time_to_beats', f'fields game_id,hastily,normally,completely,count; where game_id = {int(game)}; limit 1;')), {})
    hours = lambda k: round(row[k] / 3600, 1) if type(row.get(k)) in (int, float) and 0 < row[k] < 3600 * 20000 else None
    out = {k: v for k, v in (('story', hours('hastily')), ('extras', hours('normally')), ('all', hours('completely'))) if v}
    return {**out, 'people': row.get('count') if type(row.get('count')) is int else 0} if out else {}
