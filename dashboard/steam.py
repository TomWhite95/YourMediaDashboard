"""Steam, for people who choose to connect it. Everything else works without it.

  Signing in   happens on Steam's own website (OpenID). It tells this app the person's public Steam ID, nothing
               else: no password, no Steam Guard code and no way to act for them ever passes through here.
  Reading      the games list and achievements need a Steam Web API key the person makes for themselves.
               On Windows it is locked to their Windows account. It is sent to api.steampowered.com only, in a
               header rather than an address, so it can't end up in a log. It is never sent back to the browser,
               written into a guide, put in a backup or shown to friends.
  Faster       an unlock is also read from Steam's own files on this PC (steamfiles.py), as its website can be minutes behind.
  Writing      never happens. READS below is the whole list of what this app can ask Steam.
"""
import ctypes, json, os, re, secrets, threading, time, unicodedata, urllib.error, urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import artwork, importer, lookup, steamfiles

FILE = None          # set by core.py: data/steam.json
_TEST = os.environ.get('MEDIA_STEAM_TEST', '')  # the tests' stand-in for Steam, on this PC only
_TEST = _TEST if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', _TEST) else ''
API, COMMUNITY = _TEST or 'https://api.steampowered.com', _TEST or 'https://steamcommunity.com'
LOGIN = COMMUNITY + '/openid/login'
READS = {
    'games': '/IPlayerService/GetOwnedGames/v1/',
    'player': '/ISteamUser/GetPlayerSummaries/v2/',
    'unlocked': '/ISteamUserStats/GetPlayerAchievements/v1/',
    'achievements': '/ISteamUserStats/GetSchemaForGame/v2/',
    'rarity': '/ISteamUserStats/GetGlobalAchievementPercentagesForApp/v2/',
    'cover': '/IStoreBrowseService/GetItems/v1/',  # asked without the key
}
AGENT = 'YourMediaDashboard/1.6 (self-hosted personal library)'
LOCK = threading.RLock()


class SteamError(ValueError):
    def __init__(self, text, code=0): super().__init__(text); self.code = code


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_): return None


def fetch(url, key='', data=None):
    """Messages never contain the address, the key or anything Steam sent."""
    headers = {'User-Agent': AGENT, 'Accept': '*/*', **({'x-webapi-key': key} if key else {})}
    try:
        with urllib.request.build_opener(NoRedirects).open(urllib.request.Request(url, data=data, headers=headers), timeout=20) as reply: return reply.read(24 * 1024 * 1024)
    except urllib.error.HTTPError as error:
        raise SteamError({401: 'Steam did not accept the key. Check it and enter it again.', 403: 'Steam refused. Check your key, and that Game details in your Steam privacy settings isn’t Private.',
                          429: 'Steam is limiting requests. Wait a few minutes and try again.'}.get(error.code, f'Steam returned an error ({error.code}). Try again later.'), error.code) from None
    except OSError: raise SteamError('Could not reach Steam from this PC. Check its internet connection.') from None


def read(what, key='', **params):
    try: data = json.loads(fetch(API + READS[what] + '?' + urlencode({**params, 'format': 'json'}), key))
    except SteamError: raise
    except ValueError: raise SteamError('Steam sent an unreadable reply. Try again later.') from None
    if not isinstance(data, dict): raise SteamError('Steam sent an unreadable reply. Try again later.')
    return data


# ---------------------------------------------------------------- what is kept, and how

class Blob(ctypes.Structure): _fields_ = [('size', ctypes.c_uint32), ('data', ctypes.POINTER(ctypes.c_char))]


def windows_lock(raw, lock):
    """Windows encrypts it for this Windows account on this PC. A copy of the file is no use to anyone else."""
    crypt, kernel = ctypes.windll.crypt32, ctypes.windll.kernel32
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    held = ctypes.create_string_buffer(raw, len(raw)); given, out = Blob(len(raw), held), Blob()
    call = crypt.CryptProtectData if lock else crypt.CryptUnprotectData
    if not call(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(out)): raise OSError('Windows could not protect the key')
    try: return ctypes.string_at(out.data, out.size)
    finally: kernel.LocalFree(out.data)


def saved():
    try: value = json.loads(FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError, AttributeError): return {}
    return value if isinstance(value, dict) else {}


def patiently(act, tries=40):
    """Windows won't replace or delete a file in the very moment another part of the dashboard is reading it."""
    for left in range(tries, -1, -1):
        try: return act()
        except PermissionError:
            if not left: raise
            time.sleep(.05)


def write(value):
    if not value: patiently(lambda: FILE.unlink(missing_ok=True)); return
    temporary = FILE.with_name('steam.' + secrets.token_hex(6) + '.tmp')
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, 'w', encoding='utf-8') as f: json.dump(value, f)
    patiently(lambda: os.replace(temporary, FILE))


def steam_id():
    value = saved().get('steamid'); return value if isinstance(value, str) and re.fullmatch(r'\d{17}', value) else ''


def lock(text): return 'win:' + windows_lock(text.encode(), True).hex() if os.name == 'nt' else 'plain:' + text


def key(): return unlock(saved().get('key'))


def unlock(value):
    if not isinstance(value, str) or not value: return ''
    try: return windows_lock(bytes.fromhex(value[4:]), False).decode() if value.startswith('win:') else value[6:] if value.startswith('plain:') and os.name != 'nt' else ''
    except (OSError, ValueError): return ''  # another PC or Windows account: ask for it again


def save_key(text):
    text = ''.join(str(text or '').split()).upper()
    if not re.fullmatch(r'[0-9A-F]{32}', text): raise SteamError('A Steam key is 32 letters and numbers. Copy it again from Steam’s page.')
    if not steam_id(): raise SteamError('Sign in through Steam first.')
    name = player(text)['name']; games(text)  # both have to work before anything is saved
    with LOCK: write({**saved(), 'key': lock(text), 'name': name})


def forget():
    global _owned
    with LOCK: write({}); _owned = (0, []); NEWS.clear(); LISTS.clear()


def ready(): return bool(steam_id() and key())
def sync_on(): return saved().get('sync') is not False
def hours_on(): return saved().get('hours') is not False


def public():
    value = saved()
    return {'signed_in': bool(steam_id()), 'connected': ready(), 'name': str(value.get('name') or '')[:64], 'sync': sync_on(), 'hours': hours_on(), 'here': bool(steam_id() and steamfiles.folder()), 'checked': WATCH.get('at'), 'problem': WATCH.get('problem', '')}


# ---------------------------------------------------------------- signing in, on Steam's own page

WAITING = {}  # sign-ins that were started here: {secret: (time, where they come back to)}


def start_login(origin):
    now = time.time()
    with LOCK:
        for old in [k for k, v in WAITING.items() if now - v[0] > 900]: del WAITING[old]
        if len(WAITING) > 20: WAITING.clear()
        state = secrets.token_urlsafe(24); back = f'{origin}/steam/return?state={state}'; WAITING[state] = (now, back)
    who = 'http://specs.openid.net/auth/2.0/identifier_select'
    return LOGIN + '?' + urlencode({'openid.ns': 'http://specs.openid.net/auth/2.0', 'openid.mode': 'checkid_setup', 'openid.return_to': back, 'openid.realm': origin, 'openid.identity': who, 'openid.claimed_id': who})


def finish_login(query):
    """Believes nothing in the address: Steam is asked directly whether it really signed this."""
    values = {k: v[0] for k, v in query.items()}
    with LOCK: started = WAITING.pop(values.get('state', ''), None)
    if not started or time.time() - started[0] > 900: raise SteamError('That sign-in has expired. Start it again from your dashboard.')
    if values.get('openid.mode') != 'id_res': raise SteamError('You didn’t sign in, so nothing has changed.')
    who = re.fullmatch(r'https?://steamcommunity\.com/openid/id/(\d{17})', values.get('openid.claimed_id', ''))
    signed = values.get('openid.signed', '').split(',')
    if (not who or values.get('openid.identity') != values.get('openid.claimed_id') or values.get('openid.return_to') != started[1]
            or values.get('openid.op_endpoint') != 'https://steamcommunity.com/openid/login' or not {'claimed_id', 'identity', 'return_to', 'op_endpoint', 'response_nonce', 'assoc_handle'} <= set(signed)):
        raise SteamError('Steam’s answer didn’t add up, so nothing was saved. Try again.')
    reply = fetch(LOGIN, data=urlencode({**{k: v for k, v in values.items() if k.startswith('openid.')}, 'openid.mode': 'check_authentication'}).encode()).decode('utf-8', 'replace')
    if not re.search(r'^is_valid:true\s*$', reply, re.M): raise SteamError('Steam didn’t confirm that sign-in, so nothing was saved. Try again.')
    with LOCK:
        before = saved(); write({**(before if before.get('steamid') == who.group(1) else {}), 'steamid': who.group(1)})


# ---------------------------------------------------------------- reading

_owned = (0, [])


def tidy_name(text):
    text = ''.join(' ' if unicodedata.category(c)[0] == 'C' else c for c in str(text or ''))
    return ' '.join(re.sub('[™®©℠]', '', text).split())[:300]


def player(with_key=None):
    rows = (read('player', with_key or key(), steamids=steam_id()).get('response') or {}).get('players') or []
    row = rows[0] if rows and isinstance(rows[0], dict) else {}
    return {'name': tidy_name(row.get('personaname'))[:64] or 'Your account', 'playing': int(row['gameid']) if str(row.get('gameid', '')).isdigit() else 0}


def local_day(when):
    """The day on this PC's calendar, or ''. Steam writes a date in 1970 when it doesn't know."""
    try: return datetime.fromtimestamp(when).strftime('%Y-%m-%d') if type(when) is int and 1041379200 < when < time.time() + 86400 else ''
    except (OSError, OverflowError, ValueError): return ''


def games(with_key=None, fresh=False):
    """[{appid, name, minutes, played}], kept for ten minutes. Steam gives the last played day only to the key's owner, which is who asks here."""
    global _owned
    if not with_key and not fresh and _owned[1] and time.time() - _owned[0] < 600: return _owned[1]
    reply = read('games', with_key or key(), steamid=steam_id(), include_appinfo=1, include_played_free_games=1, skip_unvetted_apps=0).get('response')  # or Steam leaves some small games out
    rows = reply.get('games') if isinstance(reply, dict) else None
    if rows is None and not (isinstance(reply, dict) and 'game_count' in reply): raise SteamError('Steam sent no games list. Check that the key belongs to the account you signed in with, or set Game details to Public in your Steam privacy settings.')
    out = [{'appid': g['appid'], 'name': tidy_name(g['name']), 'minutes': max(0, g['playtime_forever']) if type(g.get('playtime_forever')) is int else 0, 'played': local_day(g.get('rtime_last_played')) if g.get('playtime_forever') else ''}
           for g in rows or [] if isinstance(g, dict) and type(g.get('appid')) is int and 0 < g['appid'] < 2 ** 32 and tidy_name(g.get('name'))]
    with LOCK: _owned = (time.time(), out)
    return out


METHODS = re.compile(r'(?:steam store(?: and retail key)?|retail(?: key)?|complimentary|gift/?(?: or )?(?:guest pass)?|guest pass|free on demand|free weekend|wallet|n/a|none|family group)', re.I)
DAY = re.compile(r'\s*((?:\d{1,2}\.? [^\W\d]{3,9}\.?,? \d{4})|(?:[^\W\d]{3,9} \d{1,2},? \d{4})|(?:\d{4}-\d\d-\d\d)|(?:\d{1,2}[/.]\d{1,2}[/.]\d{4}))(?=\s|$)(.*)', re.S)


def licences(text, owned):
    """{appid: day} from Steam's own licences page, copied and pasted. Steam gives these days to nobody but the account's owner, on that page.

    Names there are those of what was bought. Only the same name counts, with or without words such as "Deluxe Edition",
    so a game that came in a bundle gets no day rather than a wrong one. Nothing else in the pasted text is kept.
    """
    rows = []
    for token in re.split(r'[\t\r\n]+', str(text or '')[:4000000]):
        token = ' '.join(token.split())
        found = DAY.match(token); when = importer.parse_date(found.group(1), True)[0] if found else None
        if when: rows.append([when, '']); token = found.group(2).strip()
        token = re.sub(r'^Remove\b\s*', '', token)
        if rows and not rows[-1][1] and token and not METHODS.fullmatch(token): rows[-1][1] = re.sub(r'\s+(?:Steam Store|Complimentary|Retail|Gift/Guest Pass)$', '', token)
    exact, near = {}, {}
    for when, name in rows:
        for index, key in ((exact, plain(name)), (near, loose(name))):
            if key and (key not in index or when < index[key]): index[key] = when
    return len(rows), {g['appid']: when for g in owned if (when := exact.get(plain(g['name'])) or near.get(loose(g['name'])))}


def hours(minutes):
    """The way Steam shows it: one decimal, and none when it has never been played."""
    return f'{max(minutes / 60, .1):.1f}'.removesuffix('.0') if minutes > 0 else ''


def unlocked(appid):
    """{achievement: when} for the ones this person has."""
    try: stats = read('unlocked', key(), steamid=steam_id(), appid=appid).get('playerstats') or {}
    except SteamError as error:
        if error.code == 400: return {}  # a game without achievements, or one that was never started
        raise
    return {a['apiname']: a['unlocktime'] if type(a.get('unlocktime')) is int else 0 for a in stats.get('achievements') or [] if isinstance(a, dict) and isinstance(a.get('apiname'), str) and a.get('achieved') == 1}


LISTS = {}
NOTHING = 204  # an answer, and it is empty


def achievements(appid):
    """Every official achievement of a game: [{api, name, description, hidden, percent}]."""
    if appid in LISTS and time.time() - LISTS[appid][0] < 3600: return LISTS[appid][1]
    if not ready(): raise SteamError('Connect Steam first.')
    try: rows = ((read('achievements', key(), appid=appid, l='english').get('game') or {}).get('availableGameStats') or {}).get('achievements') or []
    except SteamError as error:
        if error.code not in (400, 403): raise
        rows = []
    try: rarity = {r.get('name'): float(r.get('percent')) for r in (read('rarity', gameid=appid).get('achievementpercentages') or {}).get('achievements') or []}
    except (SteamError, TypeError, ValueError, AttributeError): rarity = {}
    out = [{'api': r['name'], 'name': tidy_name(r.get('displayName')) or r['name'], 'description': tidy_name(r.get('description')), 'hidden': r.get('hidden') == 1, 'percent': round(rarity[r['name']], 1) if r['name'] in rarity else None}
           for r in rows if isinstance(r, dict) and isinstance(r.get('name'), str) and 0 < len(r['name']) <= 200][:5000]
    if not out: raise SteamError('Steam has no achievements for this game. Choose Custom achievements instead.', NOTHING)
    LISTS[appid] = (time.time(), out); return out


# ---------------------------------------------------------------- matching with what is already there

NUMERALS = {'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9', 'xi': '11', 'xii': '12', 'xiii': '13', 'xiv': '14', 'xv': '15', 'xvi': '16'}
EDITIONS = r'\b(?:(?:the )?(?:game of the year|goty|definitive|complete|ultimate|deluxe|gold|enhanced|special|legendary|anniversary|premium|standard|steam)(?: edition)?|directors? cut|edition|remastered|remaster|redux|hd|vr)\b'


def plain(title):
    text = unicodedata.normalize('NFKD', tidy_name(title).lower().replace('&', ' and ').replace("'", '').replace('’', ''))
    text = re.sub(r'\s*\((?:19|20)\d\d\)\s*$', '', ''.join(c for c in text if not unicodedata.combining(c)))
    return ' '.join(NUMERALS.get(w, w) for w in re.findall(r'\w+', text))


def loose(title): return ' '.join(re.sub(EDITIONS, ' ', plain(title)).removeprefix('the ').split())
def main_part(title): return loose(re.split(r':| [-–—] ', tidy_name(title))[0])


def match(owned, items, links):
    """How each Steam game relates to the entries already there.

    items: [{id, title, length}] of the games library; links: {appid: {item, hours}}.
    Each entry is claimed once, by the closest title, so nothing is filled in twice.
    """
    by_id = {i['id']: i for i in items}; taken = {l['item'] for l in links.values() if l['item'] in by_id}; out = {}
    for g in owned:
        link = links.get(g['appid'])
        if link and link['item'] in by_id: out[g['appid']] = ('linked', by_id[link['item']])
    def pass_over(kind, ours, theirs):
        index = {}
        for i in items:
            for k in ours(i['title']): index.setdefault(k, []).append(i)
        for g in owned:
            if g['appid'] in out: continue
            for k in theirs(g['name']):
                found = next((i for i in index.get(k, []) if i['id'] not in taken), None) if k else None
                if found: taken.add(found['id']); out[g['appid']] = (kind, found); break
    pass_over('match', lambda t: [plain(t)], lambda t: [plain(t)])
    pass_over('maybe', lambda t: [loose(t)], lambda t: [loose(t)])
    # "The Witcher 3" and "The Witcher 3: Wild Hunt". One-word names are too short to go by.
    longer = lambda t: [m] if len((m := main_part(t)).split()) > 1 else []
    pass_over('maybe', lambda t: [loose(t)], longer); pass_over('maybe', longer, lambda t: [loose(t)])
    rows = []
    for g in owned:
        kind, item = out.get(g['appid'], ('new', None)); now = hours(g['minutes'])
        row = {**g, 'hours': now, 'state': kind}
        if item:
            theirs = str(item['length'] or '').strip(); ours = kind == 'linked' and theirs == links[g['appid']]['hours']
            row |= {'item': item['id'], 'title': item['title'], 'yours': theirs}
            if kind == 'linked': row['state'] = 'same' if theirs == now or not now or theirs and not ours else 'update'
        rows.append(row)
    return rows


# ---------------------------------------------------------------- guides that follow Steam's own achievements

SLOT = re.compile(rb'<script\b[^>]*\bid=["\'](steam|retro)-achievements["\'][^>]*>(.*?)</script>', re.S | re.I)
_guides = {}


def guide_map(file):
    """Which Steam achievement each one in a guide stands for, or None. Guides come from an AI or from other people, so everything is checked."""
    try: stamp = (file.stat().st_mtime_ns, file.stat().st_size)
    except (OSError, AttributeError): return None
    if _guides.get(str(file), (None,))[0] == stamp: return _guides[str(file)][1]
    value = None
    try:
        found = SLOT.search(file.read_bytes()); raw = json.loads(found.group(2)) if found else None; retro = bool(found) and found.group(1).lower() == b'retro'
        if retro and isinstance(raw, dict): raw['appid'] = raw.get('game')
        if isinstance(raw, dict) and type(raw.get('appid')) is int and 0 < raw['appid'] < 2 ** 32 and isinstance(raw.get('achievements'), list):
            rows, ids, apis = [], set(), set()
            for a in raw['achievements'][:5000]:
                good = (isinstance(a, dict) and all(isinstance(a.get(k), str) and 0 < len(a[k].strip()) <= n for k, n in (('api', 200), ('id', 140), ('title', 300)))
                        and type(a.get('points')) in (int, float) and 0 <= a['points'] <= 100000 and abs(a['points'] * 1000 - round(a['points'] * 1000)) < 1e-6)
                if retro and good and not a['api'].isdigit(): continue
                if good and a['id'] not in ids and a['api'] not in apis:
                    ids.add(a['id']); apis.add(a['api']); rows.append({'api': a['api'], 'id': a['id'], 'title': a['title'].strip(), 'points': a['points'], 'toast': str(a.get('toast') or '')[:400]})
            whole = round(sum(r['points'] for r in rows), 3); total, count = raw.get('total'), raw.get('count')
            # Some guides have achievements of their own next to Steam's, and say how much there is in all.
            if rows: value = {'appid': -raw['appid'] if retro else raw['appid'], 'site': 'RetroAchievements' if retro else 'Steam', 'achievements': rows, 'total': total if type(total) in (int, float) and whole <= total <= 1000000 else whole, 'count': count if type(count) is int and len(rows) <= count <= 10000 else len(rows)}
    except (OSError, ValueError): pass
    if len(_guides) > 4000: _guides.clear()
    _guides[str(file)] = (stamp, value); return value


def iso(when): return datetime.fromtimestamp(when, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if 0 < when < 2 ** 40 else None


def earned(guide, have):
    """The guide's achievements that Steam says are unlocked, oldest first."""
    rows = [{**a, 'at': iso(have[a['api']])} for a in guide['achievements'] if a['api'] in have]
    return sorted(rows, key=lambda r: r['at'] or '')


def merge(progress, guide, rows):
    """Steam's word counts, even before the guide has been opened. Never takes away anything the person ticked."""
    if progress is not None and not isinstance(progress.get('achievements'), list) and progress.get('gamerscore'): return progress  # a guide that only reports a total
    progress = json.loads(json.dumps(progress)) if progress else {'mode': 'game', 'core': {'done': 0, 'total': guide['count']}, 'core_pct': 0, 'optional': None, 'optional_pct': None, 'episodes': None, 'episodes_pct': None}
    got = progress.setdefault('achievements', []); had = {a['id'] for a in got}
    missing = [r for r in rows if r['id'] not in had]
    score = progress.get('gamerscore') or {'earned': 0, 'total': guide['total'] or 1000}
    got += [{'id': r['id'], 'title': r['title'], 'points': r['points'], **({'earnedAt': r['at']} if r['at'] else {})} for r in missing]
    progress['gamerscore'] = {'earned': min(score['total'], round(score['earned'] + sum(r['points'] for r in missing), 3)), 'total': score['total']}
    core = progress.get('core')
    if missing and core:
        core['done'] = min(core['total'], core['done'] + len(missing)); progress['core_pct'] = 100 * core['done'] // core['total']
    return progress


# ---------------------------------------------------------------- watching while you play

WATCH = {}            # when Steam was last asked, and what went wrong
NEWS = deque(maxlen=60)  # unlocks for Your Overlay to show
_count = 0
WAKE = threading.Event()


TOLD = threading.Condition(LOCK)


def add_news(row):
    global _count
    with TOLD: _count += 1; NEWS.append({'n': _count, **row}); TOLD.notify_all()


def news(after, wait=0):
    """wait: how long to hold on for something new, so Your Overlay hears of it at once without asking all the time."""
    with TOLD:
        if wait and after == _count: TOLD.wait(wait)
        return {'last': _count, 'news': [n for n in NEWS if n['n'] > after] if after >= 0 else [], 'waits': True}


def playing_here():
    """The game Steam is running on this PC, or None when only Steam's website can say."""
    if os.name != 'nt': return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: return int(winreg.QueryValueEx(k, 'RunningAppID')[0])
    except (OSError, ValueError): return None


def watch(linked, update):
    """linked() -> {appid: …} for guides that follow Steam; update(appid, {api: when}) records what is new.

    The game being played is checked every 20 seconds, and for two minutes after it closes. All of them are
    checked at the start, when something changes, and every half an hour, for games played somewhere else. With hundreds
    of them that is less often, as Steam allows each key only so many questions a day.
    """
    last_all, last_asked, playing, closed = 0, 0, 0, {}
    while True:
        woken = WAKE.wait(5 if _TEST else 20); WAKE.clear()
        try:
            if not (ready() and sync_on()): last_all = 0; continue
            apps = set(linked()); now = time.time()
            if not apps: continue
            here = playing_here()
            if here is None:
                if now - last_asked > (0 if _TEST else 60): here = player()['playing']; last_asked = now
                else: here = playing
            if here != playing:
                if playing: closed[playing] = now
                playing = WATCH['playing'] = here
            closed = {a: t for a, t in closed.items() if now - t < 120}
            due = apps if woken or now - last_all > max(1800, 9 * len(apps)) else apps & ({playing} | set(closed))
            if due == apps: last_all = now
            for appid in sorted(due, key=lambda a: a != playing):
                update(appid, unlocked(appid))
                if len(due) > 3: time.sleep(.4)
            if due: WATCH.update(at=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), problem='')
        except SteamError as error:
            WATCH['problem'] = str(error)
            if error.code == 429: time.sleep(5 if _TEST else 300)
        except Exception as error: print('Steam check failed:', type(error).__name__)


def watch_files(linked, update):
    """The same as watch(), from what Steam writes down on this PC: at once, and also while its website is slow or refuses.

    The game being played is looked at every second, the others now and then. A file is only read when Steam has written
    it again. What it says goes the same way as the website's answer, so an unlock that both report counts once.
    """
    seen, odd, apps, looked = {}, {}, set(), 0
    while True:
        time.sleep(.3 if _TEST else 1)
        try:
            now = time.time(); whole = now - looked > (1 if _TEST else 10)
            if whole: apps = set(linked()) if steamfiles.folder() and ready() and sync_on() else set(); looked = now
            if not apps: seen.clear(); continue
            here = playing_here(); here = WATCH.get('playing') if here is None else here; me = steam_id(); left = 20
            for appid in sorted(apps, key=lambda a: a != here) if whole else apps & {here}:
                mark = (me, steamfiles.stamp(me, appid))
                if not mark[1] or seen.get(appid) == mark: continue
                have = steamfiles.unlocked(me, appid)
                if have is None and odd.get(appid, (None, 0))[0] != mark: odd[appid] = (mark, now)
                if have is None and now - odd[appid][1] < 5: continue  # Steam may be in the middle of writing it
                seen[appid] = mark; odd.pop(appid, None)
                if have is not None and ready() and sync_on(): update(appid, have); left -= 1
                if not left: looked = 0; break  # hundreds of guides, the first time: the game being played gets its turn in between
        except Exception as error: print('Reading Steam\'s files failed:', type(error).__name__)


# ---------------------------------------------------------------- details for imported games

def is_picture(raw): return bool(raw) and (raw[:3] == b'\xff\xd8\xff' or raw[:8] == b'\x89PNG\r\n\x1a\n' or raw[:4] == b'RIFF')


ASSETS = f'{_TEST}/assets/' if _TEST else 'https://shared.steamstatic.com/store_item_assets/'


def store_assets(appids):
    """{appid: Steam's own list of picture names}. Empty when it can't be had."""
    try:
        items = (read('cover', input_json=json.dumps({'ids': [{'appid': a} for a in appids], 'context': {'language': 'english', 'country_code': 'GB'}, 'data_request': {'include_assets': True}})).get('response') or {}).get('store_items') or []
        return {i['appid']: i['assets'] for i in items if isinstance(i, dict) and type(i.get('appid')) is int and isinstance(i.get('assets'), dict)}
    except (SteamError, AttributeError, TypeError): return {}


def sure_cover(appid, title):
    """(picture or None, try again later), once the store says this number is that game. Somebody may have typed the wrong one."""
    try: items = (read('cover', input_json=json.dumps({'ids': [{'appid': appid}], 'context': {'language': 'english', 'country_code': 'GB'}, 'data_request': {'include_assets': True}})).get('response') or {}).get('store_items') or []
    except (SteamError, AttributeError, TypeError): return None, True
    one = next((i for i in items if isinstance(i, dict) and i.get('appid') == appid), None)
    if not one: return None, False
    words = lambda t: set(loose(t).split()) - {'the', 'of', 'a', 'and'}; a, b = words(title), words(one.get('name') or '')
    if not a or not b or len(a & b) < .6 * min(len(a), len(b)) or len(a & b) < .4 * max(len(a), len(b)): return None, False
    return own_cover(picture_places(appid, one.get('assets') if isinstance(one.get('assets'), dict) else {}, ('library_capsule_2x', 'library_capsule'), ('library_600x900_2x.jpg', 'library_600x900.jpg')))


def picture_places(appid, assets, sizes, usual):
    """Newer games keep their pictures under addresses only the store knows, older ones at fixed ones."""
    own, place = [], str(assets.get('asset_url_format') or '')
    if re.fullmatch(rf'steam/apps/{appid}/\$\{{FILENAME\}}(\?t=\d{{1,12}})?', place):
        for size in sizes:
            name = str(assets.get(size) or '')
            if re.fullmatch(r'(?:[0-9a-f]{40}/)?[\w.-]{1,120}\.(?:jpg|png|webp)', name): own.append(ASSETS + place.replace('${FILENAME}', name))
    return list(dict.fromkeys(own + [f'{ASSETS}steam/apps/{appid}/{name}' for name in usual]))


def banner(appid):
    """{'wall', 'logo'}: the wide picture and the logo Steam shows above a game in its library, or None for what it hasn't got."""
    assets = store_assets([appid]).get(appid) or {}
    return {'wall': own_cover(picture_places(appid, assets, ('library_hero',), ('library_hero.jpg',)))[0],
            'logo': own_cover(picture_places(appid, assets, ('library_logo', 'logo'), ('logo.png',)))[0]}


def cover_places(appids, ask=True, wide=False):
    """{appid: [addresses]} of each game's own portrait cover, asked for all at once. Newer games keep theirs under an address only the store knows, older ones at a fixed one."""
    found = store_assets(appids) if ask else {}
    if wide: return {a: picture_places(a, found.get(a) or {}, ('header_2x', 'header'), ('header.jpg',)) for a in appids}  # the ones its store shows
    return {a: picture_places(a, found.get(a) or {}, ('library_capsule_2x', 'library_capsule'), ('library_600x900_2x.jpg', 'library_600x900.jpg')) for a in appids}


def cover_addresses(appid): return cover_places([appid])[appid]


def own_cover(addresses):
    """(picture or None, try again later): a game without a cover is not the same as Steam being out of reach."""
    for url in addresses:
        try:
            if is_picture(raw := artwork.download(url, artwork.MAX_IMAGE, 'steam')): return raw, False
        except ValueError as error:
            if re.search(r'Could not reach|limiting requests|\(5\d\d\)', str(error)): return None, True
    return None, False


def covers(appids, ask=True, wide=False):
    """Yields (appid, picture or None, try again later), a few at a time. Steam's pictures come from a network made for that, so there is no need to go one by one."""
    with ThreadPoolExecutor(6) as pool:
        jobs = {pool.submit(own_cover, places): a for a, places in cover_places(appids, ask, wide).items()}
        for job in as_completed(jobs):
            try: yield (jobs[job], *job.result())
            except Exception as error: print('Loading a cover failed:', type(error).__name__); yield jobs[job], None, False


def details(title, appid, prefer='steam', has_cover=False, ready=None):
    """{'attrs', 'cover': bytes or None, 'again': Wikipedia couldn't be reached, 'asked': whether it had to be asked anything}.

    Steam's own cover is certain to be the right game. So are the facts, where Wikidata lists the game's Steam number.
    prefer 'facts': Steam was asked for its cover already. ready: what lookup.steam_batch found for this game and others.
    Only without one is the first article that fits the title used, and never one that belongs to another Steam game.
    """
    appid, attrs, page, again, asked_it = int(appid), {}, None, '', not ready
    def from_steam():
        return own_cover(cover_addresses(appid))[0]
    def from_wikipedia():
        url = artwork.picture(((page or {}).get('thumbnail') or {}).get('source'))
        try: raw = artwork.download(url, artwork.MAX_IMAGE, 'wikipedia') if url and artwork.allowed(url) else None
        except ValueError: raw = None
        return raw if is_picture(raw) else None
    cover = from_steam() if prefer == 'steam' and not has_cover else None
    try:
        item = ready['items'].get(appid) if ready else lookup.steam_item(appid); found = (lookup.details('games', item, title, ready) if ready else lookup.details('games', item, title)) if item else None
        if not found or not cover and not has_cover:
            asked_it = True; asked = set(loose(title).split()) - {'the', 'a', 'of', 'and'}
            fits = lambda p: len(asked & set(loose(lookup.bare(str(p.get('title', '')))).split())) >= max(1, round(.6 * len(asked)))
            pages = lookup.pages('games', title, pictures=True)
            if item: page = next((p for p in pages if p['pageprops']['wikibase_item'] == item), None)
            else:
                for p in [p for p in pages if fits(p)][:3]:
                    facts = lookup.details('games', p['pageprops']['wikibase_item'], title)
                    if not facts.get('steam') or appid in facts['steam']: page, found = p, facts; break
        attrs = {k: v for k, v in (found or {}).get('attrs', {}).items() if k in ('creator', 'genre', 'year', 'links')}
    except ValueError as error: again = str(error)
    if not cover and not has_cover: cover = from_wikipedia() or (from_steam() if prefer not in ('steam', 'facts') and not again else None)
    return {'attrs': attrs, 'cover': cover, 'again': again, 'asked': asked_it}
