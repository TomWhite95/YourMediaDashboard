"""Which games are left alone, so that nobody's account is ever at risk.

Reading a save doesn't touch a running game. Still, a game with anti-cheat software is no place for a tool that watches its
files, so those are ruled out: by a public list (Are We Anti-Cheat Yet?, MIT licence, Starz0r and Curve), and by what is in the
game's own folder. Anti-cheat that only guards online matches, such as VAC, leaves single player alone. There, and only there, the
owner has to say that single player is what they play. Playing online in a game without anti-cheat is fine.
"""
import json, os, re, threading, time, urllib.request
from pathlib import Path

import steam, whereabouts

HERE = Path(__file__).resolve().parent
FILE = None  # set by core.py: data/anticheat.json
_TEST = os.environ.get('MEDIA_PLACES_TEST', '')
LIST = '' if _TEST else 'https://raw.githubusercontent.com/AreWeAntiCheatYet/AreWeAntiCheatYet/HEAD/games.json'
WEEK = 7 * 86400
LOCK, _kept, _seen = threading.Lock(), {'stamp': 0, 'names': {}, 'steam': {}, 'tried': 0}, {}
_said = {}
ONLINE_ONLY = re.compile(r'^(?:vac|valve anti-cheat|punk ?buster|fairfight|faceit|esea|esl wire|esportal|treyarch anti-cheat|cod4x|warden|arkos)$', re.I)


def shrink(rows):
    """[[title, Steam number, its anti-cheat]] of the list."""
    return [[str(g['name'])[:120], int(s) if str(s := (g.get('storeIds') or {}).get('steam') or '').isdigit() else 0, [str(a)[:60] for a in g['anticheats']][:4]] for g in rows if isinstance(g, dict) and g.get('name') and isinstance(g.get('anticheats'), list) and g['anticheats']]


def load(new=False):
    """What came with the dashboard, and anything newer. A game that was on either list stays on it."""
    with LOCK:
        now = time.time()
        try: age = now - FILE.stat().st_mtime
        except (OSError, AttributeError): age = None
        if new and FILE and LIST and (age is None or age > WEEK) and now - _kept['tried'] > 3600:
            _kept['tried'] = now
            try:
                with urllib.request.urlopen(urllib.request.Request(LIST, headers={'User-Agent': steam.AGENT}), timeout=8) as reply: rows = shrink(json.loads(reply.read(8 * 1024 * 1024)))
                if len(rows) > 500: part = FILE.with_name(FILE.name + '.part'); part.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8'); os.replace(part, FILE)
            except (OSError, ValueError, KeyError, TypeError): pass
        try: stamp = FILE.stat().st_mtime_ns
        except (OSError, AttributeError): stamp = 1
        if _kept['stamp'] == stamp: return
        names, numbers = {}, {}
        for file in (HERE / 'anticheat.json', FILE):
            try: rows = json.loads(file.read_text(encoding='utf-8'))
            except (OSError, ValueError, AttributeError): continue
            for row in rows if isinstance(rows, list) else rows['games']:
                title, number, what = row
                for k in {whereabouts.key(title), whereabouts.key(re.sub(r'\s*\([^)]*\)$', '', title))}: names[k] = list(dict.fromkeys([*names.get(k, []), *what]))  # some games are on it more than once
                if number: numbers[number] = list(dict.fromkeys([*numbers.get(number, []), *what]))
        _kept.update(stamp=stamp, names=names, steam=numbers)


# No separate anti-cheat, but their servers look at people's saves or characters.
OWN = {whereabouts.key(x) for x in ('Dark Souls Remastered', 'Dark Souls II', 'Dark Souls II: Scholar of the First Sin', 'Dark Souls III', 'Red Dead Redemption 2')}

# What anti-cheat software leaves in a game's folder.
SIGNS = ((re.compile(r'^(?:easyanticheat(?:_eos)?|easyanticheat.*\.(?:exe|dll|sys)|start_protected_game\.exe)$', re.I), 'Easy Anti-Cheat'), (re.compile(r'^(?:battleye|be(?:service|client|launcher)\w*\.(?:exe|dll))$', re.I), 'BattlEye'), (re.compile(r'^(?:eaanticheat.*|preloader_[ls]\.dll)$', re.I), 'EA anticheat'),
         (re.compile(r'^(?:gameguard|gameguard\.des|npggnt\.des)$', re.I), 'nProtect GameGuard'), (re.compile(r'^(?:xigncode|x3\.xem|xhunter1\.sys)$', re.I), 'XIGNCODE3'), (re.compile(r'^(?:hshield|hackshield)$', re.I), 'HackShield'), (re.compile(r'^(?:anticheatexpert|ace-\w+.*|sguard\w*\.exe)$', re.I), 'Anti-Cheat Expert'),
         (re.compile(r'^(?:equ8\w*.*)$', re.I), 'EQU8'), (re.compile(r'^(?:denuvo[ _-]?anti-?cheat.*)$', re.I), 'Denuvo Anti-Cheat'), (re.compile(r'^(?:vgk\.sys|vgc\.exe|vanguard)$', re.I), 'Vanguard'), (re.compile(r'^(?:punkbuster|pbcl\.dll|pbsv\.dll|pbsvc.*\.exe)$', re.I), 'PunkBuster'), (re.compile(r'^(?:anti-?cheat.*\.(?:exe|dll|sys))$', re.I), 'anti-cheat software'))


def signs(folder):
    """The anti-cheat software found in a game's folder, three levels down at most."""
    folder = Path(folder); at = str(folder).lower(); old = _seen.get(at)
    if old and time.time() - old[0] < 1800: return old[1]
    out, level, until = [], [folder], time.time() + 3
    for _ in range(4):
        after = []
        for one in level:
            if time.time() > until: break
            try: inside = list(os.scandir(one))[:4000]
            except OSError: continue
            for x in inside:
                for sign, name in SIGNS:
                    if sign.match(x.name): out.append(name)
                try:
                    if x.is_dir(follow_symlinks=False): after.append(x.path)
                except OSError: pass
        level = after[:600]
    out = list(dict.fromkeys(out)); _seen[at] = (time.time(), out); return out


def names(title):
    """The title, and without the name of its edition. Never without its second half: that is often another game."""
    title = ' '.join(str(title or '').split())
    return list(dict.fromkeys(whereabouts.key(x) for x in (title, re.sub(r'\s*\([^)]*\)\s*$|\s*[-–:]?\s*\b(?:(?:game of the year|goty|definitive|complete|ultimate|deluxe|gold|standard|premium|digital)(?: edition)?|edition)\s*$', '', title, flags=re.I)) if x.strip()))


def look(title, appid=0, folders=()):
    """('no' | 'ask' | '', which anti-cheat) for a game."""
    load(); at = (title, int(appid or 0), tuple(map(str, folders)), _kept['stamp']); old = _said.get(at)
    if old and time.time() - old[0] < 1800: return old[1]
    if len(_said) > 500: _said.clear()
    out = work_out(title, appid, folders); _said[at] = (time.time(), out); return out


def work_out(title, appid, folders):
    found = []; wiki = whereabouts.entry([title], new=False); numbers = {int(appid or 0), int(wiki[1].get('s', 0)) if wiki else 0} - {0}
    for k in names(title) + (names(wiki[0]) if wiki else []): found += _kept['names'].get(k, [])
    for n in numbers: found += _kept['steam'].get(n, [])
    for f in folders: found += signs(f)
    found = list(dict.fromkeys(found))
    if not found and set(names(title)) & OWN: return 'ask', ['its own checks on saves online']
    if not found: return '', []
    hard = [x for x in found if not ONLINE_ONLY.match(x)]
    if hard: return 'no', hard
    # Only guarded online. A game nobody has ever written down a save for is an online game.
    keeps = wiki and any('s' in t for _, t in wiki[1].get('f', []))
    return ('ask' if keeps or not whereabouts.games(False) else 'no'), found


def why(title, what):
    return f'{title} uses {" and ".join(what[:2])}. The dashboard leaves games with anti-cheat alone, to keep your account out of trouble. Your guide works fine ticked by hand.'


def warning(title, what):
    return f'{title} has {" and ".join(what[:2])}. That guards its online matches, so only turn this on if you play it in single player.'


def check(title, appid=0, folders=()):
    """Stops with the reason when a game is ruled out."""
    kind, what = look(title, appid, folders)
    if kind == 'no': raise ValueError(why(title, what))
