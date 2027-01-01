"""Adding a guide, and the dares that go with it: what the dashboard is asked while somebody goes from a game to a finished guide, and while they play.

What the dares are and how they're dealt is in dares.py. This keeps the state of each guide, hears about ticks, and answers the page and
Your Overlay. app.py connects it to the database and the rest. Python standard library only.
"""
import base64, json, re, secrets, threading
from urllib.parse import quote

import bulk, dares, guides, noai, packs, retro, steam

A = None   # what app.py lends: db, setting, set_setting, guide_file, profile, lock
HAD = 'dares_had'


def connect(**tools):
    global A
    A = type('Lent', (), {k: staticmethod(v) if callable(v) else v for k, v in tools.items()})


def table(c):
    c.execute('CREATE TABLE IF NOT EXISTS dares (item_id INTEGER PRIMARY KEY, state TEXT NOT NULL)'); c.execute('DELETE FROM dares WHERE item_id NOT IN (SELECT id FROM items)')


# ---------------------------------------------------------------- the state of one guide

def load(c, item):
    row = c.execute('SELECT state FROM dares WHERE item_id=?', (item,)).fetchone()
    try: s = json.loads(row[0]) if row else None
    except ValueError: s = None
    return s if isinstance(s, dict) and isinstance(s.get('hand'), list) else None


def save(c, item, s): c.execute('INSERT INTO dares(item_id,state) VALUES(?,?) ON CONFLICT(item_id) DO UPDATE SET state=excluded.state', (item, json.dumps(s, ensure_ascii=False)))
def had(c=None): return json.loads(A.setting(HAD) or '[]')


def been(*ones):
    """Nobody gets the same dare twice before they've been through the rest."""
    for now in ones: note(now)


def note(now):
    old = had()
    if now and now['from'] == 'pack' and now['id'] not in old: A.set_setting(HAD, json.dumps((old + [now['id']])[-5000:]))


def counts(progress):
    """(objectives done, all of them), as far as the guide says."""
    p = progress if isinstance(progress, dict) else {}; core = p.get('core') if isinstance(p.get('core'), dict) else {}; got = p.get('achievements') if isinstance(p.get('achievements'), list) else []
    if core.get('total'): return int(core.get('done') or 0), int(core['total'])
    return len(got), 0


def objective_done(row, progress, one):
    """Whether the guide says an objective is done: among the achievements, or ticked in what the guide keeps."""
    if any(a.get('id') == one for a in (progress or {}).get('achievements') or [] if isinstance(a, dict)): return True
    def look(x, deep=0):
        if deep > 6: return False
        if isinstance(x, dict): return bool(x.get(one)) or any(look(v, deep + 1) for v in x.values())
        if isinstance(x, list): return one in x or any(look(v, deep + 1) for v in x[:5000] if isinstance(v, (dict, list)))
        return False
    try: kept = json.loads(row['guide_state'] or '{}')
    except (ValueError, TypeError): return False
    for k, v in kept.items() if isinstance(kept, dict) else []:
        if 'gamerscore' in str(k): continue
        try: v = json.loads(v) if isinstance(v, str) else v
        except ValueError: continue
        if look(v): return True
    return False


def after_ticks(c, item, progress, first=False):
    """A guide's ticks were saved. Says so to Your Overlay when a dare is due, or when it's time to ask about one."""
    s = load(c, item)
    if not s or not s.get('on'): return
    done, _ = counts(progress); was = json.dumps(s)
    if done == 0 or done < s['high'] - 5: s['high'] = done   # started again
    row = c.execute('SELECT * FROM items WHERE id=?', (item,)).fetchone()
    show = dares.ticked(s, done, lambda i: objective_done(row, progress, i), first)
    if json.dumps(s) != was: save(c, item, s)
    if show: told(row, s, show); return show


def told(row, s, show): steam.add_news({'item': row['id'], 'game': row['title'], 'dare': {**dares.public(s, show), 'show': show}})


def changed(c, item, same):
    """Another guide, or none: dares that were dealt for the old one aren't about this one."""
    if not same: c.execute('DELETE FROM dares WHERE item_id=?', (item,))


# ---------------------------------------------------------------- what the page asks

def kinds(title=''):
    kept = json.loads(A.setting('dare_kinds') or '{}'); return kept.get(packs.key(title)) if title else kept


def remember(title, kind): A.set_setting('dare_kinds', json.dumps({**dict(list(kinds().items())[-400:]), packs.key(title): kind}, ensure_ascii=False))


def read(item): return read_row(A.guide_file(item))
def read_row(file):
    try: return file.read_bytes() if file else b''
    except OSError: return b''


def about(row, appid=0, look=True):
    """Everything the page about dares needs for one guide."""
    with A.db() as c: s = load(c, row['id'])
    progress = json.loads(row['guide_progress'] or 'null'); done, total = counts(progress); raw = read(row); mine, wrong = dares.in_guide(raw)
    if wrong: print('Dares in a guide:', '; '.join(sorted(set(wrong)))[:200])
    total = total or guide_total(raw) or len((progress or {}).get('achievements') or []); kind = kinds(row['title'])
    if not mine and not kind and look: kind = dares.kind_of(row['title'], appid)
    return {'dares': dares.public(s), 'title': row['title'], 'objectives': total, 'done': done, 'picked': bool(mine), 'kind': {'name': dares.says(kind), 'why': kind['why'], 'box': dares.box_of(kind), 'small': kind.get('small', ''), 'told': bool(kind.get('told'))} if kind and not mine else None,
            'box': dares.box_of(kind) if kind else -1, 'boxes': [{'name': n, 'small': [a for a, _ in small]} for n, _, small in dares.BOXES], 'often': [{'id': k, 'name': v[0], 'n': dares.how_many(k, total)} for k, v in dares.OFTEN.items()]}


def guide_total(raw):
    m = re.search(rb'<script\b[^>]*\bid="guide-data"[^>]*>(.*?)</script>', raw, re.S)
    try: return len(json.loads(m[1])['achievements']) if m else 0
    except (ValueError, KeyError, TypeError): return 0


def post(row, d, appid=0):
    """One press. What the page shows next comes back."""
    do = d.get('do'); item = row['id']
    if do == 'kind':
        box = d.get('box')
        if type(box) is not int or not 0 <= box < len(dares.BOXES): raise ValueError('Tap the closest one first.')
        remember(row['title'], dares.told(box, d.get('small') if isinstance(d.get('small'), str) else None)); return about(row, appid)
    if do == 'deal' and not kinds(row['title']): dares.kind_of(row['title'], appid)   # asked before anything is held up by it; the answer is kept
    with A.lock: return change(row, d, appid)


def change(row, d, appid):
    do = d.get('do'); item = row['id']
    if do == 'deal':
        often = d.get('often') if d.get('often') in dares.OFTEN else 'now'; progress = json.loads(row['guide_progress'] or 'null'); done, total = counts(progress); raw = read(row); mine, _ = dares.in_guide(raw); total = total or guide_total(raw) or 15
        kind = kinds(row['title']) or (None if mine else dares.kind_of(row['title'], appid)); n = dares.how_many(often, total)
        if not mine and not kind: raise ValueError('What sort of game is it? Tap the closest one first.')
        with A.db() as c:
            old = load(c, item); off, yes = (old or {}).get('off', []), (old or {}).get('yes', [])
            if mine:
                hand = dares.spread(mine, n)
                if len(hand) < n: hand += dares.deal(kind or dares.kind_of(row['title'], appid) or {'keys': []}, n - len(hand), had(), off, yes, without=dares.titles({'hand': hand}))   # some were missing or failed the checks
            else: hand = dares.deal(kind, n, had(), off, yes)
            s = dares.start(often, total, done, hand, kind or {'keys': []}, bool(mine), old); save(c, item, s)
        return {'dares': dares.public(s)}
    with A.db() as c:
        s = load(c, item)
        if not s:
            if do == 'off': return {'dares': None}
            raise ValueError('There are no dares in this guide yet.')
        if do in ('off', 'on'): s['on'] = do == 'on'; save(c, item, s); return {'dares': dares.public(s)}
        if do == 'press' and d.get('what') in ('yes', 'no', 'swap', 'ignore'):
            now = dares.current(s)
            if now and isinstance(d.get('title'), str) and d['title'] != now['title']: return {'dares': dares.public(s), 'show': ''}   # pressed twice, or already answered somewhere else
            if now and now['state'] == 'taken' and d['what'] == 'yes' and d.get('as') == 'new': return {'dares': dares.public(s), 'show': ''}   # taken on already, by nobody answering: that isn't done yet
            show = dares.press(s, d['what'], had()); save(c, item, s); seen = (now, dares.current(s))
            out = {'dares': dares.public(s, show), 'show': show}
        else: raise ValueError('Unknown step.')
    been(*seen); return out


# ---------------------------------------------------------------- an automatic guide

CONSOLE = re.compile(r'\b(?:nes|snes|super nintendo|nintendo 64|n64|game ?boy|gba|gbc|nintendo ds|nds|gamecube|mega ?drive|genesis|master system|game gear|saturn|dreamcast|sega cd|32x|playstation|ps ?[12x]|psx|psp|atari|neo ?geo|pc engine|turbografx|wonderswan|amstrad|msx|arcade)\b(?! ?[3-5])', re.I)
PC = re.compile(r'\b(?:pc|windows|steam|linux|mac|deck)\b', re.I)


def options(title, platform, steam_game):
    """Which of its own achievements could tick a guide for this game: {'steam', 'retro', ...}. steam_game finds it in the person's own Steam library."""
    title, platform = guides.one_line(title, 150), guides.one_line(platform, 60); out = {'steam': None, 'retro': None, 'steam_on': steam.ready(), 'retro_on': bool(retro.key()), 'console': bool(CONSOLE.search(platform))}
    if not title: raise ValueError('Type the name of the game first.')
    if not platform or PC.search(platform):
        try:
            if steam.ready():
                got = steam_game(title)
                if got.get('appid') and got.get('count'): out['steam'] = {'id': got['appid'], 'count': got['count']}
            else:
                appid = dares.steam_app(title); data = (json.loads(steam.fetch(f'https://store.steampowered.com/api/appdetails?appids={appid}&filters=achievements')) if appid else {}).get(str(appid)) or {}
                many = ((data.get('data') or {}).get('achievements') or {}).get('total') if isinstance(data.get('data'), dict) else 0
                if many: out['steam'] = {'id': appid, 'count': many}
        except (ValueError, KeyError, TypeError, AttributeError): pass
    if retro.key() and not out['steam'] and not PC.search(platform):
        try:
            sure = retro.match(title, platform)['sure']
            if sure and sure.get('count'): out['retro'] = {'id': sure['id'], 'count': sure['count'], 'console': sure['console']}
        except (ValueError, KeyError, TypeError): pass
    return out


KEPT = {}   # made, and not on a game yet: somebody is changing it first


def kept(token):
    if token not in KEPT: raise ValueError('That took a while. Go back, and press Change it again.')
    return KEPT[token]


def make(d, put_art):
    """A guide with every achievement that Steam or RetroAchievements has for a game, as a file, like one that was downloaded."""
    number = d.get('id'); title = guides.one_line(d.get('title'), 150); choice = A.profile()['guide']; voice = choice.get('voice') if choice.get('voice') in noai.VOICES else 'neutral'; kind = 'completionist'; art = None
    if type(number) is not int or not 0 < number < 2 ** 32 or not title: raise ValueError('Choose a game first.')
    if d.get('from') == 'retro': got = retro.achievements(number); rows = noai.from_retro(got['rows']); where, appid = got['console'], -number
    else:
        if not steam.ready(): raise ValueError('Connect Steam first.')
        rows = noai.from_steam(steam.achievements(number)); where, appid = 'PC (Steam)', number
        try: art = bulk.art(number)
        except (ValueError, OSError): art = None
    for r in rows: r['on'] = True; r['why'] = ''
    made = noai.page(title, rows, kind, voice, appid=appid, platform=where); raw = made['html'].encode()
    if d.get('keep') is True:
        raw = put_art(raw, art) if art else raw; token = secrets.token_hex(12)
        while len(KEPT) > 3: KEPT.pop(next(iter(KEPT)))
        KEPT[token] = raw; return {'token': token, 'count': made['count']}
    return {'filename': made['file'], 'data': base64.b64encode(put_art(raw, art) if art else raw).decode(), 'count': made['count']}


# ---------------------------------------------------------------- in the packs for an AI

def kind_soon(title, seconds=12):
    """What kind of game it is, without holding a download up for long."""
    kept = kinds(title)
    if kept: return kept
    got = []; t = threading.Thread(target=lambda: got.append(dares.kind_of(title)), daemon=True); t.start(); t.join(seconds); return got[0] if got else None


def into_pack(get, extra, files, ai):
    """The dares go along with a pack: a part of the list, and what to do with it."""
    title = guides.one_line(get('game'), 150)
    if not title or not extra: return extra, files
    kind = kind_soon(title); limits = guides.AIS.get(ai, guides.AIS['other']); text = dares.tell(kind, get('platform'))
    if limits['zip'] and not limits.get('most'): return extra + text, {**files, **{k: v.encode() for k, v in dares.for_ai(kind).items()}}
    # This AI takes only a few files, so the list goes in with the instructions.
    listed = dares.for_ai(kind)['Dares.txt'] if kind and kind['keys'] else dares.for_ai({'keys': ['any']})['Dares.txt']
    text = text.replace(' in `Dares.txt`', ' at the end of this file').replace(' in the folder `dares`. Read `START-HERE.txt` first', ' at the end of this file'); return f'{extra}{text}\n\n## The list of dares\n\n{listed}', files
