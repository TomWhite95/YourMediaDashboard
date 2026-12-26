"""RetroAchievements, for people who connect it: official achievement lists for older games, through its own web API.

The key is the person's own. It is kept the way the Steam key is, and goes to retroachievements.org only. That site takes it
as part of the address, so errors here never repeat an address. Lists are kept for a week, as the site asks.
"""
import json, os, re, secrets, time
from urllib.parse import urlencode

import steam

FILE = CACHE = None  # set by app.py: data/retro.json and data/retro-lists.json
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


def save_key(text):
    text = str(text or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9]{20,64}', text): raise ValueError('That does not look like a RetroAchievements key. Copy the web API key from your settings there.')
    if not isinstance(ask('GetConsoleIDs', text, a=1, g=1), list): raise ValueError('RetroAchievements did not accept the key. Check it and enter it again.')
    store(FILE, {'key': steam.lock(text)})


def forget(): FILE.unlink(missing_ok=True); CACHE.unlink(missing_ok=True)


def kept(name, get):
    lists = load(CACHE); found = lists.get(name)
    if isinstance(found, dict) and time.time() - found.get('at', 0) < WEEK: return found['rows']
    rows = get(); store(CACHE, {**{k: v for k, v in lists.items() if isinstance(v, dict) and time.time() - v.get('at', 0) < WEEK}, name: {'at': time.time(), 'rows': rows}}); return rows


def consoles(): return kept('consoles', lambda: sorted(({'id': c['ID'], 'name': steam.tidy_name(c['Name'])} for c in ask('GetConsoleIDs', a=1, g=1) if isinstance(c, dict) and type(c.get('ID')) is int and c.get('Name')), key=lambda c: c['name'].lower()))


def search(console, text):
    rows = kept(f'games-{int(console)}', lambda: [{'id': g['ID'], 'title': steam.tidy_name(g['Title']), 'count': g.get('NumAchievements') or 0} for g in ask('GetGameList', i=int(console), f=1) if isinstance(g, dict) and type(g.get('ID')) is int and g.get('Title')])
    wanted = steam.plain(text); parts = wanted.split(); hits = [g for g in rows if all(p in steam.plain(g['title']) for p in parts)] if parts else []
    return sorted(hits, key=lambda g: (steam.plain(g['title']) != wanted, len(g['title'])))[:30]


def achievements(game):
    data = ask('GetGameExtended', i=int(game)); rows = data.get('Achievements') if isinstance(data, dict) else None
    out = [{'id': a['ID'], 'title': steam.tidy_name(a['Title']), 'about': steam.tidy_name(a.get('Description')), 'points': a['Points'] if type(a.get('Points')) is int and a['Points'] > 0 else None, 'order': a['DisplayOrder'] if type(a.get('DisplayOrder')) is int else 0, 'type': str(a.get('type') or a.get('Type') or '')}
           for a in (rows.values() if isinstance(rows, dict) else rows or []) if isinstance(a, dict) and type(a.get('ID')) is int and steam.tidy_name(a.get('Title'))]
    if not out: raise ValueError('RetroAchievements has no achievements for that game.')
    return {'title': steam.tidy_name(data.get('Title')), 'console': steam.tidy_name(data.get('ConsoleName')), 'rows': out}
