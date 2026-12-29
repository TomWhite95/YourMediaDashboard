"""Steam's own notes on this PC about what somebody has unlocked, so an achievement shows up the moment it's earned.

Steam's website can be minutes behind. Steam itself writes an unlock down straight away, in two files per game:

  appcache/stats/UserGameStatsSchema_<game>.bin      which achievement is which: a number, and a place (bit) in it
  appcache/stats/UserGameStats_<account>_<game>.bin  those numbers for one account, and when each achievement came

This only reads. Valve doesn't describe these files anywhere, so anything out of the ordinary (missing, half written,
another shape) gives None, and the dashboard goes by Steam's website as it always did.
"""
import os, re, struct
from pathlib import Path

ACCOUNT = 76561197960265728  # a public Steam ID is this much more than the account number in the file's name
LIMITS = {'schema': 24 * 1024 * 1024, 'stats': 2 * 1024 * 1024}
_schemas = {}


class Odd(ValueError): pass


def tree(raw):
    """Valve's binary KeyValues as {name: value or {…}}, names in small letters. Anything that doesn't add up, down to the last byte, is refused."""
    at, end = 0, len(raw)
    def text():
        nonlocal at
        stop = raw.find(b'\0', at)
        if stop < 0 or stop - at > 65536: raise Odd
        out = raw[at:stop].decode('utf-8', 'replace'); at = stop + 1; return out
    def number(kind, size):
        nonlocal at
        if at + size > end: raise Odd
        out = struct.unpack_from(kind, raw, at)[0]; at += size; return out
    top = {}; open_ = [top]
    while open_:
        if at >= end:
            if len(open_) == 1 and top: return top  # some leave out the very last closing mark
            raise Odd
        kind = raw[at]; at += 1
        if kind in (8, 11): open_.pop(); continue
        name = text().lower()
        if kind == 0:
            if len(open_) > 32: raise Odd
            inside = {}; open_[-1].setdefault(name, inside); open_.append(inside); continue
        if kind == 1: value = text()
        elif kind in (2, 4, 6): value = number('<i', 4)
        elif kind == 3: value = number('<f', 4)
        elif kind == 7: value = number('<Q', 8)
        elif kind == 10: value = number('<q', 8)
        else: raise Odd
        open_[-1].setdefault(name, value)
    if raw[at:].strip(b'\0\x08'): raise Odd
    return top


def inner(value): return value if isinstance(value, dict) else {}


def load(file, kind):
    try:
        if not 0 < file.stat().st_size <= LIMITS[kind]: return None
        found = tree(file.read_bytes())
    except (OSError, Odd, struct.error): return None
    return inner(next(iter(found.values()))) if len(found) == 1 else None


def schema(file):
    """{(number, bit): achievement}. Kept until Steam writes a new one, as some are megabytes."""
    try: info = file.stat(); stamp = (info.st_mtime_ns, info.st_size)
    except OSError: return None
    if _schemas.get(str(file), (0,))[0] == stamp: return _schemas[str(file)][1]
    root = load(file, 'schema'); out = None
    if root is not None:
        out = {}
        for number, stat in inner(root.get('stats')).items():
            for bit, one in inner(inner(stat).get('bits')).items():
                name = inner(one).get('name')
                if number.isdigit() and bit.isdigit() and int(bit) < 32 and isinstance(name, str) and 0 < len(name) <= 200: out[(number, int(bit))] = name
    if len(_schemas) > 50: _schemas.clear()
    _schemas[str(file)] = (stamp, out); return out


def folder():
    """Where Steam keeps them, or None. Steam says itself where it was installed."""
    test = os.environ.get('MEDIA_STEAM_FILES', '')
    if test: place = Path(test)
    elif os.name != 'nt': return None
    else:
        import winreg
        place = None
        for top, key, name in ((winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath'), (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath')):
            try:
                with winreg.OpenKey(top, key) as k: found = Path(str(winreg.QueryValueEx(k, name)[0]))
                if (found / 'appcache/stats').is_dir(): place = found; break
            except (OSError, ValueError, TypeError): pass
        if not place: return None
    return place / 'appcache/stats'


def files(steam_id, appid):
    """(what this account has, which is which), or None when there is no Steam here."""
    place = folder(); account = int(steam_id) - ACCOUNT if re.fullmatch(r'\d{17}', str(steam_id or '')) else 0
    return (place / f'UserGameStats_{account}_{int(appid)}.bin', place / f'UserGameStatsSchema_{int(appid)}.bin') if place and 0 < account < 2 ** 32 else None


def stamp(steam_id, appid):
    """Changes whenever Steam writes the file again. None when there isn't one."""
    pair = files(steam_id, appid)
    try: info = pair[0].stat() if pair else None
    except OSError: return None
    return (info.st_mtime_ns, info.st_size) if info else None


def unlocked(steam_id, appid):
    """{achievement: when} for this account, in the same shape as Steam's website gives it. None when the files can't say."""
    pair = files(steam_id, appid)
    if not pair: return None
    known, mine = schema(pair[1]), load(pair[0], 'stats')
    if not known or mine is None: return None
    out = {}
    for (number, bit), name in known.items():
        stat = inner(mine.get(number)); data = stat.get('data')
        if type(data) is not int or not data >> bit & 1: continue
        when = inner(stat.get('achievementtimes')).get(str(bit)); out[name] = when if type(when) is int and when > 0 else 0
    return out
