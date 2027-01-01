"""Where games keep their saves, as PCGamingWiki's readers wrote it down.

The Ludusavi project puts those pages into one list for every game (MIT licence; the facts are PCGamingWiki's, CC BY-NC-SA). The
whole list is fetched from GitHub, at most once a week and only when somebody makes a guide from a save, so nobody is told which
game it is about. What it says is only used to look in the usual places on this PC. Nothing in it is run, and the owner sees
every file before anything is done with it.
"""
import glob, gzip, json, os, re, threading, time, urllib.error, urllib.request
from pathlib import Path

import playsync as play, steam

FILE = None  # set by core.py: data/save-places.gz
_TEST = os.environ.get('MEDIA_PLACES_TEST', '')
LIST = [_TEST] if re.fullmatch(r'http://127\.0\.0\.1:\d{2,5}/\S*', _TEST) else ['https://raw.githubusercontent.com/mtkennerly/ludusavi-manifest/data/data/manifest.yaml', 'https://raw.githubusercontent.com/mtkennerly/ludusavi-manifest/master/data/manifest.yaml']
WEEK, MOST = 7 * 86400, 80 * 1024 * 1024
LOCK, _kept = threading.Lock(), {'at': 0, 'stamp': None, 'games': None, 'index': None, 'tried': 0}


# ---------------------------------------------------------------- the list

def unquote(text):
    text = text.strip()
    if text[:1] == '"':
        try: return json.loads(text)
        except ValueError: return re.sub(r'\\(.)', r'\1', text[1:-1])
    return text[1:-1].replace("''", "'") if text[:1] == "'" else text


LINE = re.compile(r'''^( *)(- )?("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^"'#\s][^\n]*?)(?::(?: +(.*))?)?$''')


def shrink(text):
    """{title: what matters of it on Windows}. A small reader for the plain way this list is written; what it doesn't know is passed over."""
    games, one, part, key, spot = {}, None, '', '', None
    def done():
        nonlocal spot
        if spot and one is not None and (not spot['when'] or any(o in ('', 'windows', 'dos') for o in spot['when'])) and (spot['tags'] or part == 'files'):
            one.setdefault('r' if part == 'registry' else 'f', []).append([spot['path'], ('s' if 'save' in spot['tags'] else '') + ('c' if 'config' in spot['tags'] else '')])
        spot = None
    inside = ''
    for line in text.split('\n'):
        deep = len(line) - len(line.lstrip(' '))
        if deep >= 6 and part not in ('files', 'registry'): continue
        m = LINE.match(line)
        if not m: continue
        if deep == 0: done(); one = games.setdefault(unquote(m.group(3)), {}); part = ''
        elif one is None: continue
        elif deep == 2:
            done(); part = m.group(3)
            if part == 'alias' and m.group(4): one['a'] = unquote(m.group(4))
        elif deep == 4:
            done(); name = unquote(m.group(3))
            if part in ('files', 'registry'): spot = {'path': name, 'tags': [], 'when': []}
            elif part == 'steam' and name == 'id' and (m.group(4) or '').isdigit(): one['s'] = int(m.group(4))
            elif part == 'installDir': one.setdefault('i', []).append(name)
            elif part == 'launch' and name.lower().endswith('.exe'): one.setdefault('x', []).append(name)
        elif spot:
            if deep == 6: inside = m.group(3)
            elif inside == 'tags': spot['tags'].append(m.group(3))
            elif inside == 'when':
                if m.group(2): spot['when'].append('')
                if m.group(3) == 'os' and spot['when']: spot['when'][-1] = m.group(4) or ''
    done(); return {k: v for k, v in games.items() if set(v) & {'f', 'r', 'a'} or 's' in v and 'i' in v}


def fetch():
    """The list as it is now, or None. Its address has nothing about anybody in it."""
    for address in LIST:
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={'User-Agent': steam.AGENT}), timeout=25) as reply: raw = reply.read(MOST + 1)
            if len(raw) > MOST: continue
            games = shrink(raw.decode('utf-8', 'replace'))
            if len(games) >= (1 if _TEST else 5000): return games
        except (OSError, ValueError): continue
    return None


def games(new=True):
    """The list, from this PC when it is recent. An old one is better than none."""
    with LOCK:
        try: age = time.time() - FILE.stat().st_mtime
        except (OSError, AttributeError): age = None
        if new and FILE and (age is None or age > WEEK) and time.time() - _kept['tried'] > 600:
            _kept['tried'] = time.time(); new = fetch()
            if new:
                part = FILE.with_name(FILE.name + '.part'); part.write_bytes(gzip.compress(json.dumps(new, ensure_ascii=False, separators=(',', ':')).encode(), 6)); os.replace(part, FILE)
        try: stamp = FILE.stat().st_mtime_ns
        except (OSError, AttributeError): return {}
        if _kept['stamp'] != stamp:
            try: all_ = json.loads(gzip.decompress(FILE.read_bytes()))
            except (OSError, ValueError, EOFError): FILE.unlink(missing_ok=True); return {}
            index = {}
            for title, one in all_.items():
                for name in (key(title), key(re.sub(r'\s*\([^)]*\)$', '', title))):
                    if name and (name not in index or 'f' in one and 'f' not in all_[index[name]]): index[name] = title
                if 's' in one: index.setdefault(one['s'], title)
            _kept.update(stamp=stamp, games=all_, index=index)
        _kept['at'] = time.time(); let_go(); return _kept['games']


def let_go():
    """It is a big list, so it leaves the memory a quarter of an hour after somebody last needed it."""
    def work():
        while True:
            time.sleep(300)
            with LOCK:
                if time.time() - _kept['at'] > 900: _kept.update(stamp=None, games=None, index=None); return
    if not any(t.name == 'save-places-idle' for t in threading.enumerate()): threading.Thread(target=work, name='save-places-idle', daemon=True).start()


def warm(also=None):
    """Get it ready while somebody is still answering the first questions."""
    def work():
        try: games(); also and also()
        except Exception as error: print('The list of save places could not be read:', type(error).__name__)
    if not any(t.name == 'save-places' for t in threading.enumerate()): threading.Thread(target=work, name='save-places', daemon=True).start()


ROMAN = {'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9'}


def key(title):
    text = steam.plain(re.sub(r'[™®©]', '', str(title or ''))); return ' '.join(ROMAN.get(w, w) for w in text.split() if w not in ('the', 'a', 'an', 'and', 'of'))


def entry(names, appid=0, new=True):
    """(title, what the list says) for a game under any of these names."""
    all_ = games(new); index = _kept['index'] or {}
    if not all_: return None
    for name in [int(appid)] * bool(appid) + [key(n) for n in names]:
        title = index.get(name) if name else None
        for _ in range(3):
            if title and 'a' in all_.get(title, {}): title = all_[title]['a']
        if title in all_ and set(all_[title]) & {'f', 'r'}: return title, all_[title]
    return None


# ---------------------------------------------------------------- its places on this PC

SECRET = re.compile(r'^\.(?:ssh|gnupg|aws|azure|kube|docker|config|claude|npmrc|git.*)$', re.I)
START = {'<winDocuments>': 'documents', '<winAppData>': 'appdata', '<winLocalAppData>': 'localappdata', '<winLocalAppDataLow>': 'locallow', '<winProgramData>': 'programdata', '<winPublic>': 'public'}


def spots(path, own=(), appid=0):
    """[(folder that is certain, the rest as a pattern)] for one line of the list, or of what somebody pasted."""
    first, _, rest = path.replace('\\', '/').strip('/').partition('/')
    rest = re.sub(r'<storeUserId>|<storeGameId>', lambda m: str(appid) if m.group() == '<storeGameId>' and appid else '*', rest).replace('<osUserName>', re.sub(r'[\[\]*?]', '', Path.home().name))
    if '<game>' in rest or re.search(r'<\w+>', rest): return []
    tops = []
    if first in ('<base>', '<game>'): tops = [Path(x) for x in own]
    elif first in START:
        try: tops = [play.place(START[first])]
        except OSError: pass
    elif first == '<root>' and rest.lower().startswith('userdata/'):
        try: tops = [play.place('steam')]; rest = rest[9:]
        except OSError: pass
    elif first == '<home>':
        low = rest.lower()
        for begins, name in (('appdata/locallow', 'locallow'), ('appdata/local', 'localappdata'), ('appdata/roaming', 'appdata'), ('saved games', 'saved-games'), ('documents', 'documents')):
            if low == begins or low.startswith(begins + '/'):
                try: tops = [play.place(name)]; rest = rest[len(begins):].strip('/')
                except OSError: pass
                break
    parts = [p for p in rest.split('/') if p and p != '.']
    if '..' in parts or parts and SECRET.match(parts[0]) or not parts and first not in ('<base>', '<game>'): return []
    out = []
    for top in tops:
        n = 0
        while n < len(parts) and not re.search(r'[*?\[]', parts[n]): n += 1
        out.append((top.joinpath(*parts[:n]), '/'.join(parts[n:])))
    return out


def shown(path):
    """A line of the list the way a person would write it."""
    path = path.replace('\\', '/')
    for a, b in (('<winDocuments>', 'Documents'), ('<winAppData>', 'AppData/Roaming'), ('<winLocalAppData>', 'AppData/Local'), ('<winLocalAppDataLow>', 'AppData/LocalLow'), ('<winProgramData>', 'ProgramData'), ('<winPublic>', 'Users/Public'), ('<home>/', ''), ('<base>', 'the game’s folder'), ('<game>', 'the game’s folder'), ('<root>/userdata', 'Steam/userdata'), ('<storeUserId>', '(your number)'), ('<storeGameId>', '(the game’s number)'), ('<osUserName>', '(you)')): path = path.replace(a, b)
    return path.strip('/').replace('/', ' › ')


def guide(names, appid=0, own=(), lines=None):
    """What to look for: {'title', 'folders': its folder names, 'save': [(folder, pattern)], 'config': [...], 'prefs', 'where': as text}. `lines` stands in for the list when somebody pasted a place."""
    found = None if lines else entry(names, appid)
    if not found and not lines: return None
    title, one = found or ('', {'f': [[x, 's'] for x in lines]}); appid = appid or one.get('s', 0); out = {'title': title, 'folders': [x for x in one.get('i', []) if len(x) > 5 or key(x) in key(title)], 'save': [], 'config': [], 'prefs': [], 'where': []}
    rows = one.get('f', []); marked = any('s' in t for _, t in rows)
    for path, tags in rows:
        if re.match(r'<(?:xdg|winDir)', path): continue
        kind = 'save' if 's' in tags or not marked and not tags else 'config'; got = spots(path, own, appid); out[kind] += got
        if kind == 'save' and (got or path.startswith(('<base>', '<game>'))): out['where'].append(shown(path))
    for path, tags in one.get('r', []):
        m = re.fullmatch(r'HKEY_CURRENT_USER/Software/([^/*]+)/([^/*]+)', path, re.I)
        if m and 's' in tags: out['prefs'].append(play.Prefs([m.group(1), m.group(2)])); out['where'].append('Windows registry › ' + ' › '.join(m.groups()))
    out['where'] = list(dict.fromkeys(out['where']))[:6]; return out


def fits(rows, path):
    """How exactly one of these (folder, pattern) names this file: 0 for not at all."""
    path, best = Path(path), 0
    for folder, rest in rows:
        try: inner = path.relative_to(folder).as_posix() if path != folder else ''
        except ValueError: continue
        if inner == '': best = max(best, 1000)
        elif not rest: best = max(best, len(folder.parts) * 10)
        else:
            shape = ''.join('.*' if x == '**' else '[^/]*' if x == '*' else '[^/]' if x == '?' else re.escape(x) for x in re.split(r'(\*\*|\*|\?)', rest))
            if re.fullmatch(shape, inner, re.I): best = max(best, len(folder.parts) * 10 + 5 + len(rest.replace('*', '')))
            elif re.match(shape + '/', inner + '/', re.I): best = max(best, len(folder.parts) * 10 + 3)
    return best


# ---------------------------------------------------------------- what somebody pastes

PASTED = (('%userprofile%/appdata/locallow', '<home>/AppData/LocalLow'), ('%localappdata%low', '<home>/AppData/LocalLow'), ('%localappdata%', '<winLocalAppData>'), ('%appdata%', '<winAppData>'), ('%userprofile%/documents', '<winDocuments>'), ('%userprofile%/my documents', '<winDocuments>'), ('%userprofile%', '<home>'),
          ('%programdata%', '<winProgramData>'), ('%public%', '<winPublic>'), ('<path-to-game>', '<base>'), ('<steam-folder>/userdata', '<root>/userdata'), ('<steam-folder>', '<root>'), ('documents', '<winDocuments>'), ('my documents', '<winDocuments>'), ('saved games', '<home>/Saved Games'), ('appdata/roaming', '<winAppData>'), ('appdata/locallow', '<home>/AppData/LocalLow'), ('appdata/local', '<winLocalAppData>'))


def pasted(text):
    """(title of a PCGamingWiki page or '', [lines like the list's], [places on this PC])."""
    text = str(text or '')[:3000]; page = re.search(r'pcgamingwiki\.com/wiki/([^\s?#]+)', text, re.I)
    if page:
        from urllib.parse import unquote as plain
        return plain(page.group(1)).replace('_', ' '), [], []
    lines, here = [], []
    for line in text.splitlines()[:20]:
        line = re.sub(r'\[(?:Note|\d+)[^\]]*\]', '', line).strip().strip('"\'').replace('\\', '/'); line = re.sub(r'^(?:windows|steam|gog\.com|epic games(?: launcher| store)?|save game data location|location)\b[\s:]*(?=[%<a-z]:?)', '', line, flags=re.I).replace('\t', ' ').strip()
        line = re.sub(r'<(?:user-?id|steam-?id|user-?name)>', '<storeUserId>', line, flags=re.I); low = line.lower()
        if re.match(r'[a-z]:/', low): here.append(line); continue
        for a, b in PASTED:
            if low == a or low.startswith(a + '/') or a[:1] in '%<' and low.startswith(a): lines.append(b + line[len(a):]); break
    return '', lines, here
