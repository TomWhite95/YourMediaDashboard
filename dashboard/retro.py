"""RetroAchievements, for people who connect it: official achievement lists for older games, through its own web API.

The key is the person's own. It is kept the way the Steam key is, and goes to retroachievements.org only. That site takes it
as part of the address, so errors here never repeat an address. Lists are kept for a week, as the site asks.
"""
import json, os, re, secrets, threading, time
from datetime import datetime, timezone
from urllib.parse import urlencode

import steam

FILE = CACHE = None  # set by core.py: data/retro.json and data/retro-lists.json
_TEST = os.environ.get('MEDIA_RETRO_TEST', '')
SITE = _TEST if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}', _TEST) else 'https://retroachievements.org'
WEEK = 7 * 86400


def load(file):
    try: value = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, ValueError, AttributeError): return {}
    return value if isinstance(value, dict) else {}


def store(file, value):
    temporary = file.with_name(file.name + '.' + secrets.token_hex(4) + '.tmp'); handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, 'w', encoding='utf-8') as f: json.dump(value, f)
    os.replace(temporary, file)


def key(): return steam.unlock(load(FILE).get('key'))


def ask(page, with_key='', **params):
    try: return json.loads(steam.fetch(f'{SITE}/API/API_{page}.php?' + urlencode({'y': with_key or key(), **params})))
    except steam.SteamError as error:
        raise ValueError({401: 'RetroAchievements did not accept the key. Check it and enter it again.', 403: 'RetroAchievements did not accept the key. Check it and enter it again.', 404: 'RetroAchievements has nothing for that game.', 429: 'RetroAchievements is limiting requests. Wait a few minutes and try again.'}.get(error.code, 'RetroAchievements could not be reached. Try again later.')) from None
    except ValueError: raise ValueError('RetroAchievements sent an unreadable reply. Try again later.') from None


def account(): return str(load(FILE).get('user') or '')
def name(): return str(load(FILE).get('name') or '')
def following(): return bool(key() and account())


def save_key(text, user=None):
    text = str(text or '').strip() or (key() if user else ''); user = str(user or '').strip()
    if user and not re.fullmatch(r'[A-Za-z0-9_]{2,30}', user): raise ValueError('That does not look like a RetroAchievements username. It has letters and numbers only.')
    if not re.fullmatch(r'[A-Za-z0-9]{20,64}', text): raise ValueError('That does not look like a RetroAchievements key. Copy the web API key from your settings there.')
    if not isinstance(ask('GetConsoleIDs', text, a=1, g=1), list): raise ValueError('RetroAchievements did not accept the key. Check it and enter it again.')
    found = {}
    if user:
        try: found = ask('GetUserProfile', text, u=user)
        except ValueError as error:
            if 'nothing for that game' in str(error): raise ValueError('RetroAchievements has nobody with that username. Check it and try again.') from None
            raise
        if not isinstance(found, dict) or not found.get('User'): raise ValueError('RetroAchievements has nobody with that username. Check it and try again.')
    # The number stays the same when somebody changes their name there.
    store(FILE, {'key': steam.lock(text), **({'user': str(found.get('ULID') or found['User'])[:60], 'name': str(found['User'])[:60]} if found else {})}); WAKE.set()


def forget(): FILE.unlink(missing_ok=True); CACHE.unlink(missing_ok=True)


def kept(name, get):
    lists = load(CACHE); found = lists.get(name)
    if isinstance(found, dict) and time.time() - found.get('at', 0) < WEEK: return found['rows']
    rows = get(); store(CACHE, {**{k: v for k, v in lists.items() if isinstance(v, dict) and time.time() - v.get('at', 0) < WEEK}, name: {'at': time.time(), 'rows': rows}}); return rows


def consoles(): return kept('consoles', lambda: sorted(({'id': c['ID'], 'name': steam.tidy_name(c['Name'])} for c in ask('GetConsoleIDs', a=1, g=1) if isinstance(c, dict) and type(c.get('ID')) is int and c.get('Name')), key=lambda c: c['name'].lower()))


def search(console, text=None):
    rows = kept(f'games-{int(console)}', lambda: [{'id': g['ID'], 'title': steam.tidy_name(g['Title']), 'count': g.get('NumAchievements') or 0} for g in ask('GetGameList', i=int(console), f=1) if isinstance(g, dict) and type(g.get('ID')) is int and g.get('Title')])
    if text is None: return rows
    wanted = steam.plain(text); parts = wanted.split(); hits = [g for g in rows if all(p in steam.plain(g['title']) for p in parts)] if parts else []
    return sorted(hits, key=lambda g: (steam.plain(g['title']) != wanted, len(g['title'])))[:30]


def achievements(game):
    data = ask('GetGameExtended', i=int(game)); rows = data.get('Achievements') if isinstance(data, dict) else None
    out = [{'id': a['ID'], 'title': steam.tidy_name(a['Title']), 'about': steam.tidy_name(a.get('Description')), 'points': a['Points'] if type(a.get('Points')) is int and a['Points'] > 0 else None, 'order': a['DisplayOrder'] if type(a.get('DisplayOrder')) is int else 0, 'type': str(a.get('type') or a.get('Type') or '')}
           for a in (rows.values() if isinstance(rows, dict) else rows or []) if isinstance(a, dict) and type(a.get('ID')) is int and steam.tidy_name(a.get('Title'))]
    if not out: raise ValueError('RetroAchievements has no achievements for that game.')
    return {'title': steam.tidy_name(data.get('Title')), 'console': steam.tidy_name(data.get('ConsoleName')), 'rows': out}


# ---------------------------------------------------------------- what this person has unlocked

WAKE = threading.Event()
WATCH, _busy = {}, {'until': 0, 'open': set()}


def when(text):
    """RetroAchievements writes its own clock, which is UTC."""
    try: return int(datetime.strptime(str(text)[:19], '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).timestamp())
    except ValueError: return 0


def progress(game):
    """{achievement: when it was unlocked} for one game, in either mode."""
    data = ask('GetGameInfoAndUserProgress', u=account(), g=int(game)); rows = data.get('Achievements') if isinstance(data, dict) else None; out = {}
    if not isinstance(data, dict) or 'Achievements' not in data: raise ValueError('RetroAchievements sent an unreadable reply. Try again later.')
    for a in (rows.values() if isinstance(rows, dict) else rows or []):
        days = [t for t in (when(a.get(k)) for k in ('DateEarned', 'DateEarnedHardcore')) if t] if isinstance(a, dict) and type(a.get('ID')) is int else []
        if days: out[str(a['ID'])] = min(days)
    return out


def recent(minutes):
    """The games with something new in the last while."""
    rows = ask('GetUserRecentAchievements', u=account(), m=int(minutes))
    if not isinstance(rows, list): raise ValueError('RetroAchievements sent an unreadable reply. Try again later.')
    return {a['GameID'] for a in rows if isinstance(a, dict) and type(a.get('GameID')) is int}


def nudge(game):
    """A guide that follows this game is open, so somebody may be playing it."""
    if game not in _busy['open'] or time.time() > _busy['until']: WAKE.set()
    _busy['open'] = {game} if time.time() > _busy['until'] else _busy['open'] | {game}; _busy['until'] = time.time() + 180


def watch(linked, update):
    """linked() -> the games of guides that follow RetroAchievements; update(game, {achievement: when}) records what is new.

    Every game once at the start and twice a day. In between one small question, for what was unlocked lately: every 45
    seconds while such a guide is open, and every five minutes otherwise. The site is run by volunteers, so no more than that.
    """
    seen, last_all, last_asked = set(), 0, 0
    while True:
        WAKE.wait(1 if _TEST else 15); woken = WAKE.is_set(); WAKE.clear()
        try:
            if not following(): seen, last_all = set(), 0; continue
            games = set(linked()); now = time.time()
            if not games: continue
            if now - last_all > 43200: seen, last_all, last_asked = set(), now, now
            due = games - seen
            if not due and now - last_asked >= (1 if _TEST else 45 if now < _busy['until'] else 300):
                due = games & recent(min(1440, (now - last_asked) // 60 + 5)); last_asked = now
            for game in sorted(due):
                update(game, progress(game)); seen.add(game)
                if len(due) > 1: time.sleep(0 if _TEST else 1.5)
            if due: WATCH.update(problem='')
        except ValueError as error:
            WATCH['problem'] = str(error); last_asked = time.time()
            if 'limiting' in str(error) or woken: time.sleep(3 if _TEST else 300 if 'limiting' in str(error) else 30)
        except Exception as error: print('RetroAchievements check failed:', type(error).__name__); time.sleep(1 if _TEST else 60)


# ---------------------------------------------------------------- finding a game by its title alone

ALIASES = {'mega drive': 'genesis megadrive smd sega', 'nes': 'nintendo entertainment system famicom', 'snes': 'super nintendo super famicom super nes', 'nintendo 64': 'n64', 'game boy': 'gb gameboy', 'game boy color': 'gbc gameboy color', 'game boy advance': 'gba gameboy advance',
    'playstation': 'ps1 psx ps one playstation 1', 'playstation 2': 'ps2', 'playstation portable': 'psp', 'nintendo ds': 'ds nds', 'gamecube': 'gc ngc nintendo gamecube', 'dreamcast': 'dc sega dreamcast', 'saturn': 'sega saturn', 'master system': 'sms sega master system', 'game gear': 'gg sega game gear', 'arcade': 'mame neo geo', 'wii': 'nintendo wii'}
POPULAR = ('playstation', 'snes', 'mega drive', 'playstation 2', 'nintendo 64', 'game boy advance', 'nes', 'gamecube', 'nintendo ds', 'playstation portable', 'game boy color', 'game boy', 'dreamcast')


def sides(name): return [steam.plain(x) for x in str(name).split('/')]


def console_of(platform):
    """The console somebody means by PS1, Genesis, GBA and so on, or None."""
    want = steam.plain(platform); want = re.sub(r'^(?:sega|sony|nintendo) (?=\D)', '', want)
    if not want: return None
    rows = consoles(); same = next((c for c in rows if want in sides(c['name']) or want == steam.plain(c['name'])), None)
    if same: return same
    for name, other in ALIASES.items():
        if want == name or re.search(rf'(?:^| ){re.escape(want)}(?: |$)', other) and len(want) > 1:
            got = next((c for c in rows if name in sides(c['name'])), None) or next((c for c in rows if any(x in sides(c['name']) for x in other.split())), None)
            if got: return got
    return None


def names_of(title):
    """The titles in one entry, as sets of words: they write "Rockman | Mega Man", and "Legend of Zelda, The: Ocarina of Time"."""
    return [w for w in (frozenset(steam.plain(x).split()) - {'the', 'a', 'an', 'and'} for x in re.split(r'\||\s/\s', title)) if w]


def match(title, platform=''):
    """{'sure': game or None, 'games': [...]}. The console is worked out from the platform. Without one, the best-known consoles are tried."""
    want = next(iter(names_of(title)), None); one = console_of(platform); rows, hits = consoles(), []
    if not want: raise ValueError('Type the name of the game first.')
    places = [one] if one else [c for name in POPULAR if (c := next((c for c in rows if name in sides(c['name'])), None))]
    for n, c in enumerate(places):
        fresh = f'games-{c["id"]}' not in load(CACHE)
        for g in search(c['id']):
            plus = '~' in g['title'] or '[subset' in g['title'].lower()
            if plus and '~' not in title: continue
            for have in names_of(g['title']):
                if have == want: hits.append((0, g, c)); break
                if want <= have or len(have) > 1 and have <= want: hits.append((1 + len(have ^ want), g, c)); break
        if fresh and n + 1 < len(places) and not _TEST: time.sleep(.4)  # run by volunteers: one at a time
    hits.sort(key=lambda h: h[0]); same = [h for h in hits if h[0] == 0]; out = [{**g, 'console': c['name'], 'console_id': c['id']} for _, g, c in (same or hits)[:12]]
    return {'sure': out[0] if len(same) == 1 else None, 'games': out, 'console': one['id'] if one else None}
