"""Reads a game's own save on this PC, so that a guide can tick itself.

A guide can bring a small map: which files hold the progress, how they are written, and where in them each thing is. The map
is plain data and nothing in it is ever run. It may come from anybody, so every part of it is checked before it is used.

Off until the owner turns it on, one game at a time, by choosing that game's program in a Windows dialog on this PC. The save
is only ever read: never changed, moved or held on to. Only the ids of what is done, and how well, leave this file. Which
folder it is stays in data/play-sync.json, which is never part of a backup and never shown to a guide, a friend or a phone.

The format is explained in guide-builder/save-map.md.
"""
import base64, bz2, fnmatch, hashlib, io, json, lzma, math, os, re, stat, struct, threading, time, zipfile, zlib
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try: import cards
except ImportError: cards = None  # this file goes along to an AI on its own, and there a save is out of its card already

FILE = None          # set by core.py: data/play-sync.json
SLOT = re.compile(rb'<script\b[^>]*\bid=["\']play-sync["\'][^>]*>(.*?)</script>', re.S | re.I)
MOST = 32 * 1024 * 1024  # a bigger save is left alone
OPEN = 64 * 1024 * 1024  # the same, once it is unpacked
LOCK = threading.RLock()
NEW_GAME = lambda item: None  # set by app.py: told when a save turns out to be from a new game, after starting again
_maps, _last = {}, {}   # what was understood of each guide's map, and the last good reading of each game
WHY_NOT = 'That guide came from the list of ready-made guides and hasn’t been verified yet, so its save map isn’t used. You can still tick things by hand.'


# ---------------------------------------------------------------- the map

PLACES = {'game': '', 'documents': 'Documents', 'saved-games': 'Saved Games', 'appdata': 'AppData\\Roaming', 'localappdata': 'AppData\\Local', 'locallow': 'AppData\\LocalLow', 'steam': 'Steam\\userdata', 'programdata': 'ProgramData', 'public': 'Users\\Public', 'registry': 'Windows registry, Software'}
SIMPLE = ('gzip', 'zlib', 'deflate', 'base64', 'hex', 'bz2', 'lzma', 'lz-string', 'unreal-blocks')
FORMATS = ('tables', 'bytes', 'json', 'xml', 'text', 'lines', 'unreal', 'dotnet', 'database', 'files', 'records', 'pairs')
TREES = ('json', 'xml', 'text', 'unreal', 'dotnet', 'database', 'records', 'pairs')  # names inside names


class Bad(ValueError):
    """Why a map can't be used, in plain words for whoever is writing it."""


def need(good, why):
    if not good: raise Bad(why)


def whole(value, low, high): return type(value) is int and low <= value <= high
def word(value, most=300): return isinstance(value, str) and 0 < len(value) <= most


def parts(path, star, loose=False):
    """'play/hdd/*/Profile.Sav' as its folders and file, or None when it could lead out of the folder it starts in."""
    if not isinstance(path, str) or not 0 < len(path) <= 400 or re.search(r'[\\:<>"|?\x00-\x1f]', path): return None
    out = path.split('/')
    if len(out) > 20 or any(not p or p != p.strip() or p.strip('.') == '' or p.endswith('.') for p in out): return None  # '', '.', '..' and names Windows would read differently
    stars = [p for p in out if '*' in p]
    if stars and (not star or len(stars) > 1): return None
    if stars and stars != ['*'] and not (loose and stars[0] == out[-1] and stars[0].count('*') == 1): return None  # one whole folder name, or part of the file's
    if stars == ['*'] and out[-1] == '*': return None
    return out


def path_of(value):
    """Steps through a JSON, XML or text file: 'one', 3 or ['one', 3, 'two']."""
    steps = value if isinstance(value, list) else [value]
    need(len(steps) <= 30 and all(isinstance(s, str) and len(s) <= 300 or whole(s, 0, 10 ** 7) for s in steps), 'a path is made of names and whole numbers, 30 at most')
    return steps


def limits(r):
    v = r.get('values'); need(isinstance(v, list) and len(v) == 2 and all(whole(x, 0, 2 ** 63) for x in v) and v[0] <= v[1], '"values" is the lowest and the highest number that count as done, like [1, 1]')
    return v[0], v[1]


def way(kind, name, r, size=None):
    """One entry of "read", checked."""
    need(word(name, 60) and isinstance(r, dict), 'every entry in "read" has a name and its own settings'); need(r.get('kind', 'done') in ('done', 'medal'), '"kind" is "done" or "medal"'); out = {}
    if kind == 'tables':
        need(name in size, f'"{name}" isn’t one of the named tables'); need(type(r.get('size')) is int and r['size'] in (1, 2, 4), '"size" is 1, 2 or 4'); need(whole(r.get('at'), 0, size[name] - r['size']), f'"at" of "{name}" is outside its row')
        out.update(at=r['at'], size=r['size'], values=limits(r))
    elif kind == 'bytes':
        need(('size' in r) != ('bits' in r), 'give "size" (in bytes) or "bits", one of the two'); need('size' not in r or type(r['size']) is int and r['size'] in (1, 2, 4, 8), '"size" is 1, 2, 4 or 8'); need('bits' not in r or whole(r['bits'], 1, 63), '"bits" is 1 to 63')
        need(all(type(r.get(k, False)) is bool for k in ('big', 'named')), '"big" and "named" are true or false'); need('after' not in r or word(r['after'], 200), '"after" is a piece of text in the save'); need(all(type(r.get(k, False)) is bool for k in ('float', 'end')), '"float" and "end" are true or false'); need(not r.get('float') or r.get('size') in (4, 8), '"float" goes with "size" 4 or 8'); need(whole(r.get('sum', 1), 1, 64) and ('sum' not in r or 'size' in r), '"sum" is how many numbers in a row are added up, 64 at most, and goes with "size"'); need('bytes' not in r or isinstance(r['bytes'], str) and re.fullmatch(r'(?:[0-9a-f]{2}){4,64}', r['bytes']) and not (r.get('end') or r.get('named') or 'after' in r), '"bytes" is a row of bytes in the save, 4 to 64 of them, like "3f49d9df", without "after", "named" and "end"'); need(not r.get('end') or not (r.get('named') or 'after' in r), '"end" doesn’t go with "after" or "named"')
        near = 'after' in r or r.get('named', False); need(whole(r.get('at', 0), -MOST if r.get('end') else -4096 if near or 'bytes' in r else 0, MOST), '"at" is a number of bytes'); need(whole(r.get('step', 0), 0, 65536), '"step" is how far apart they are')
        out.update(at=r.get('at', 0), size=r.get('size'), bits=r.get('bits'), step=r.get('step', 0) or r.get('size') or r.get('bits'), big=r.get('big', False), named=r.get('named', False), float=r.get('float', False), end=r.get('end', False), sum=r.get('sum', 1), bytes=bytes.fromhex(r['bytes']) if 'bytes' in r else None, after=r.get('after'), values=limits(r) if 'values' in r else (1, 1) if r.get('bits') == 1 else limits(r))
    elif kind in ('lines', 'files'):
        need(r.get('match', 'part') in ('part', 'line'), '"match" is "part" or "line"'); out.update(whole=r.get('match') == 'line')
    else:
        by = r.get('by', 'path'); need(by in ('path', 'id', 'has'), '"by" is "path", "id" or "has"'); need(by != 'id' or 'id' in r, '"by": "id" needs "id", the name that holds it')
        need(sum(k in r for k in ('values', 'is', 'levels')) <= 1, 'use one of "values", "is" and "levels"')
        out.update(at=path_of(r.get('at', [])), by=by, id=path_of(r['id']) if 'id' in r else None, field=path_of(r.get('field', [])), date=path_of(r['date']) if 'date' in r else None, values=limits(r) if 'values' in r else None)
        need('is' not in r or isinstance(r['is'], list) and 0 < len(r['is']) <= 50 and all(word(x) for x in r['is']), '"is" is a list of words that count as done'); out['is'] = {x.casefold() for x in r['is']} if 'is' in r else None
        need('levels' not in r or isinstance(r['levels'], dict) and 0 < len(r['levels']) <= 50 and all(word(k) and whole(v, 1, 1000) for k, v in r['levels'].items()), '"levels" says which number each word stands for'); out['levels'] = {k.casefold(): v for k, v in r['levels'].items()} if 'levels' in r else None
    return out


def source_of(raw, order=0):
    """One file, checked."""
    need(isinstance(raw, dict), 'every source is an object'); kind, place = raw.get('format'), raw.get('in', 'game')
    need(kind in FORMATS, '"format" is one of: ' + ', '.join(FORMATS)); need(isinstance(place, str) and place in PLACES, '"in" is one of: ' + ', '.join(PLACES))
    file = parts(raw.get('file'), True, True); need(file, '"file" is a place inside that folder, with / between names, no .. and one * at most')
    need(place != 'registry' or len(file) > 1 and '*' not in ''.join(file) and kind == 'json', 'in the registry, "file" is the maker and the game, and "format" is "json"')
    need(place == 'game' or place != 'steam' and len(file) > 1 and '*' not in file[0] or place == 'steam' and len(file) > 2 and file[0] == '*' and file[1].isdigit(), 'outside the game’s folder, "file" has to start with the game’s own folder there')
    need(type(raw.get('all', False)) is bool, '"all" is true or false'); need(kind != 'files' or '*' in file[-1], 'for "files", the file has a * in its name')
    out = {'in': place, 'file': file, 'format': kind, 'unpack': [], 'all': raw.get('all', False) and '*' in ''.join(file)}; steps = raw.get('unpack', [])
    need(isinstance(steps, list) and len(steps) <= 5, '"unpack" is a list of 5 steps at most')
    for step in steps:
        if isinstance(step, str) and step in SIMPLE: out['unpack'].append((step, None))
        else:
            need(isinstance(step, dict) and len(step) == 1 and ('skip' in step and whole(step['skip'], 0, MOST) or 'xor' in step and whole(step['xor'], 1, 255) or 'zip' in step and word(step['zip']) or 'card' in step and isinstance(step['card'], str) and re.fullmatch(r'[\w .\-~+&!#$%()@=]{1,40}(?:/[\w .\-~+&!#$%()@=]{1,40})?', step['card'], re.A) or step.get('find') in ('zlib', 'gzip')), '"unpack" knows ' + ', '.join(SIMPLE) + ', {"find": "zlib"}, {"skip": bytes}, {"xor": 1 to 255}, {"zip": "name"} and {"card": "the save on a memory card"}'); out['unpack'].append(next(iter(step.items())))
    size = None
    if kind == 'tables':
        t = raw.get('tables'); need(isinstance(t, dict), '"tables" is missing'); rows, most = t.get('order'), t.get('max_count'); size, seen = {}, []
        need(whole(t.get('start'), 0, MOST) and whole(most, 1, 100000) and isinstance(rows, list) and 0 < len(rows) <= 200, '"tables" needs "start", "order" and "max_count"')
        for one in rows:
            need(isinstance(one, list) and len(one) == 2 and whole(one[1], 1, 65536), 'every table is [name, size of a row]'); name = one[0]
            if name is not None: need(word(name, 60) and name not in size and one[1] >= 4, 'a named table needs a name of its own and rows of 4 bytes or more'); size[name] = one[1]
            seen.append((name, one[1]))
        out['tables'] = {'start': t['start'], 'most': most, 'order': seen}
    ways, items = raw.get('read', {'line': {}} if kind in ('lines', 'files') else {}), raw.get('items'); need(isinstance(ways, dict) and 0 < len(ways) <= 200, '"read" is missing')
    out['read'] = {name: way(kind, name, r, size) for name, r in ways.items()}
    if items == 'same':
        need((kind in TREES or kind == 'lines') and len(ways) == 1, '"items": "same" is for a list of IDs, with one entry in "read"'); need(all(isinstance(raw.get(k, ''), str) and len(raw.get(k, '')) <= 100 for k in ('add', 'cut')), '"add" and "cut" are the beginning of an ID')
        out['items'], out['add'], out['cut'] = None, raw.get('add', ''), raw.get('cut', ''); return out
    need(isinstance(items, dict) and 0 < len(items) <= 10000, '"items" is missing, or has more than 10,000'); out['items'] = {}
    for item, spot in items.items():
        need(0 < len(item) <= 140, 'an ID has 140 characters at most'); need(isinstance(spot, list) and len(spot) in (2, 3) and isinstance(spot[0], str) and spot[0] in out['read'], f'"{item[:60]}" needs [entry from "read", which one]'); w, key = out['read'][spot[0]], spot[1]
        need(len(spot) == 2 or kind in TREES and whole(spot[2], 0, 63), f'"{item[:60]}": only files with names take a third part, the bit (0 to 63)')
        if kind == 'tables': good = whole(key, 0, 2 ** 32 - 1)
        elif kind == 'bytes': good = word(key, 200) if w['named'] else whole(key, 0, MOST * 8)
        elif kind in ('lines', 'files'): key = key if isinstance(key, list) else [key]; good = 0 < len(key) <= 60 and all(word(k) for k in key)  # any of these will do
        elif w['by'] == 'path': key = path_of(key); good = True
        else: good = word(key) or whole(key, 0, 2 ** 53)
        need(good, f'"{item[:60]}" points at something that can’t be there'); out['items'][item] = (spot[0], key, spot[2] if len(spot) == 3 else None)
    return out


def explain(raw):
    """The map in a form that can be used. Bad, with the reason, when it can't."""
    need(isinstance(raw, dict), 'the map is an object'); version = raw.get('version'); need(type(version) is int and version in (1, 2, 3), '"version" is 1, 2 or 3')
    if version == 1:  # one file, made of tables
        need(raw.get('source') == 'save', '"source" is "save"'); sources = [source_of({'format': 'tables', **{k: raw.get(k) for k in ('file', 'tables', 'read', 'items')}})]; need(sources[0]['items'] is not None, '"items" is missing')
        need('*' not in sources[0]['file'][-1], 'in version 1, * stands for a whole folder name')
    else:
        many = raw.get('sources'); need(isinstance(many, list) and 0 < len(many) <= 12, '"sources" is a list of 1 to 12 files'); sources = [source_of(one) for one in many]
    exe = raw.get('exe')
    if exe is None: need(version > 1 and all(s['in'] != 'game' for s in sources), '"exe" is missing: the game’s program, which says where its folder is')
    else: exe = parts(exe, False); need(exe and exe[-1].lower().endswith('.exe'), '"exe" is the game’s program, from the game’s folder')
    game = raw.get('game'); game = ' '.join(game.split())[:150] if isinstance(game, str) else ''
    names = raw.get('names') if isinstance(raw.get('names'), dict) else {}  # only to show the owner what an ID stands for
    out = {'game': game, 'exe': exe, 'sources': sources, 'names': {k: ' '.join(v.split())[:200] for k, v in list(names.items())[:10000] if isinstance(v, str)}, 'links': None}
    if version == 3: out.update(linked(raw, sources))
    return out


# ---- version 3: the places belong to facts about the game, and the guide says which of its achievements means which fact

FACT = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*){0,3}')


def rule(r, known):
    """What an achievement waits for, checked: ('one', fact), ('least', fact, number), or ('some', [facts], how many, the medal or level each needs)."""
    fact = lambda f: need(isinstance(f, str) and f in known, f'"{str(f)[:80]}" isn’t one of the facts of this map') or f
    if isinstance(r, str): return 'one', fact(r)
    if isinstance(r, list): r = {'all': r}
    need(isinstance(r, dict), 'an achievement points at a fact, a list of facts, or {"fact": …, "least": …}')
    if set(r) == {'fact', 'least'}: need(whole(r['least'], 1, 2 ** 53), '"least" is a whole number from 1'); return 'least', fact(r['fact']), r['least']
    kind = next((k for k in ('all', 'any', 'some') if k in r), ''); many = r.get(kind) if kind else None
    need(isinstance(many, list) and 0 < len(many) <= 1000 and set(r) <= {kind, 'least', 'level'} and whole(r.get('level', 1), 1, 2 ** 53) and (kind == 'some') == ('least' in r), 'use {"all": […]}, {"any": […]} or {"some": […], "least": 3}'); many = list(dict.fromkeys(fact(f) for f in many))
    need(kind != 'some' or whole(r['least'], 1, len(many)), '"least" is at most how many facts there are'); return 'some', many, len(many) if kind == 'all' else 1 if kind == 'any' else r['least'], r.get('level', 1)


def linked(raw, sources):
    facts, links, about = raw.get('facts'), raw.get('links'), raw.get('map') if isinstance(raw.get('map'), dict) else {}
    need(isinstance(facts, dict) and 0 < len(facts) <= 10000 and all(len(f) <= 120 and FACT.fullmatch(f) for f in facts), '"facts" names every fact, with IDs such as "story/the-harbour"')
    need(isinstance(links, dict) and 0 < len(links) <= 10000 and all(0 < len(i) <= 140 for i in links), '"links" says which fact each achievement stands for')
    need(all(s['items'] is not None and all(f in facts for s in sources for f in s['items']) for s in sources), 'every place belongs to one of the facts')
    return {'links': {i: rule(r, facts) for i, r in links.items()}, 'placed': {f for s in sources for f in s['items']}, 'map': {'id': str(about.get('id') or '')[:80], 'rev': str(about.get('rev') or '')[:20]}}


def facts_in(r): return r[1] if r[0] == 'some' else [r[1]]


def could(r, placed):
    """Whether this can ever tick itself, with the facts that have a place."""
    return sum(f in placed for f in facts_in(r)) >= (r[2] if r[0] == 'some' else 1)


def covers(m):
    """The IDs in the guide that can tick themselves."""
    return [i for i, r in m['links'].items() if could(r, m['placed'])] if m.get('links') is not None else list(dict.fromkeys(i for s in m['sources'] for i in (s['items'] or ())))


def apply(m, items, dates):
    """What the facts mean for this guide."""
    if m.get('links') is None: return items, dates
    out, when = {}, {}
    for i, r in m['links'].items():
        have = [f for f in facts_in(r) if items.get(f, 0) >= (r[3] if r[0] == 'some' else 1)]
        if r[0] == 'one' and have: out[i] = items[r[1]]
        elif r[0] == 'least' and items.get(r[1], 0) >= r[2]: out[i] = 1
        elif r[0] == 'some' and len(have) >= r[2]: out[i] = 1
        else: continue
        days = sorted(dates[f] for f in have if f in dates)
        if len(days) == len(have): when[i] = days[r[2] - 1] if r[0] == 'some' else days[0]
    return out, when


def understand(raw):
    """The map, or None. Anything unexpected and the whole map is ignored."""
    try: return explain(raw)
    except (Bad, RecursionError): return None


def shown(s):
    """Where a file is, for the person who decides about it."""
    return '\\'.join(([PLACES[s['in']]] if s['in'] != 'game' else []) + s['file']) if s['in'] != 'game' else s['file'][-1]


def slot(raw):
    found = SLOT.search(raw); return found.group(1).strip() if found else None


def guide_map(file):
    """The map a guide on this PC brings, or None."""
    try: stamp = (file.stat().st_mtime_ns, file.stat().st_size)
    except (OSError, AttributeError): return None
    with LOCK:
        if _maps.get(str(file), (None,))[0] == stamp: return _maps[str(file)][1]
    value = None
    try:
        text = slot(file.read_bytes())
        if text and len(text) <= 2 * 1024 * 1024:
            value = understand(json.loads(text))
            if value: value['mark'] = hashlib.sha256(text).hexdigest()
    except (OSError, ValueError, RecursionError): value = None
    with LOCK:
        if len(_maps) > 400: _maps.clear()
        _maps[str(file)] = (stamp, value)
    return value


def mistake(file):
    """What is wrong with a guide's map, in words its maker can use, or '' when it's fine or there is none."""
    if guide_map(file): return ''
    try: text = slot(file.read_bytes())
    except (OSError, AttributeError): return ''
    if not text: return ''
    if len(text) > 2 * 1024 * 1024: return 'the map is bigger than 2 MB'
    try: explain(json.loads(text))
    except Bad as why: return str(why)
    except (ValueError, RecursionError) as error: return f'it isn’t valid JSON ({error})'[:200]
    return ''


# ---------------------------------------------------------------- reading what a save says

def unpack(raw, steps):
    for step, more in steps:
        if step == 'skip': raw = raw[more:]
        elif step == 'card': raw = cards.take(raw, more) if cards else raw
        elif step == 'find': raw = packed_inside(raw, more)
        elif step == 'hex': raw = bytes.fromhex(raw.decode('ascii'))
        elif step == 'lz-string': raw = lz_string(raw)
        elif step == 'unreal-blocks': raw = unreal_blocks(raw)
        elif step in ('bz2', 'lzma'):
            tool = bz2.BZ2Decompressor() if step == 'bz2' else lzma.LZMADecompressor(memlimit=256 * 1024 * 1024); raw = tool.decompress(raw, OPEN + 1)
            if not tool.eof: raise ValueError('not all there')
        elif step == 'xor': raw = raw.translate(bytes(i ^ more for i in range(256)))
        elif step == 'base64': raw = base64.b64decode(re.sub(rb'\s', b'', raw), validate=True)
        elif step == 'zip':
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if z.getinfo(more).file_size > OPEN: raise ValueError('too big')
                with z.open(more) as f: raw = f.read(OPEN + 1)
        else:
            tool = zlib.decompressobj({'gzip': 31, 'zlib': 15, 'deflate': -15}[step]); raw = tool.decompress(raw, OPEN + 1)
            if not tool.eof: raise ValueError('not all there')
        if len(raw) > OPEN: raise ValueError('too big')
    return raw


# ---------------------------------------------------------------- saves written by a program's own tools, not as text

class DotNet:
    """What .NET's BinaryFormatter writes, which many Unity games use as it is: every value with its name. Nothing in it is ever run or made into an object."""
    PLAIN = {1: '<?', 2: '<B', 6: '<d', 7: '<h', 8: '<i', 9: '<q', 10: '<b', 11: '<f', 12: '<q', 13: '<q', 14: '<H', 15: '<I', 16: '<Q'}
    MARK = b'\0\1\0\0\0\xff\xff\xff\xff\1\0\0\0\0\0\0\0'

    def __init__(self, raw, at=0):
        self.b, self.at, self.left, self.things, self.kinds, self.root = raw, at, 400000, {}, {}, None

    def take(self, how):
        n = struct.calcsize(how)
        if self.at + n > len(self.b): raise ValueError('not the expected save')
        out = struct.unpack_from(how, self.b, self.at)[0]; self.at += n; return out

    def text(self):
        n = shift = 0
        while True:
            c = self.take('<B'); n |= (c & 127) << shift; shift += 7
            if c < 128: break
            if shift > 35: raise ValueError('not the expected save')
        if n > 4000000 or self.at + n > len(self.b): raise ValueError('not the expected save')
        self.at += n; return self.b[self.at - n:self.at].decode('utf-8', 'replace')

    def plain(self, kind):
        self.left -= 1
        if self.left < 0: raise ValueError('too big')
        if kind == 3:  # one letter, one to four bytes
            c = self.b[self.at] if self.at < len(self.b) else 0; n = 1 if c < 128 else 2 if c < 224 else 3 if c < 240 else 4; self.at += n; return self.b[self.at - n:self.at].decode('utf-8', 'replace')
        if kind in (5, 18): return self.text()
        if kind == 17: return None
        if kind not in self.PLAIN: raise ValueError('not the expected save')
        v = self.take(self.PLAIN[kind])
        if kind == 12: return v / 10 ** 7
        if kind == 13:
            ticks = v & (1 << 62) - 1
            return datetime.fromtimestamp(ticks / 10 ** 7 - 62135596800, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if 6 * 10 ** 17 < ticks < 7 * 10 ** 17 else ''
        return v

    def more(self, kind): return self.take('<B') if kind in (0, 7) else self.text() if kind == 3 else (self.text(), self.take('<i')) if kind == 4 else None

    def shape(self, typed):
        number, name, many = self.take('<i'), self.text(), self.take('<i')
        if not 0 <= many <= 5000: raise ValueError('not the expected save')
        names = [self.text() for _ in range(many)]
        kinds = [self.take('<B') for _ in names] if typed else [2] * many
        self.kinds[number] = (name, names, [(k, self.more(k)) for k in kinds]); return number, self.kinds[number]

    def fill(self, number, shape):
        name, names, kinds = shape; box = {}; self.things[number] = (name, box)
        for n, (kind, more) in zip(names, kinds):
            n = n.rpartition('+')[2]; back = re.fullmatch(r'<(.+)>k__BackingField', n); box[back.group(1) if back else n] = self.plain(more) if kind == 0 else self.record()
        return ('ref', number)

    def row(self, number, many, kind=2, more=None):
        if not 0 <= many <= 1000000: raise ValueError('not the expected save')
        box = []; self.things[number] = ('', box)
        while len(box) < many:
            got = self.plain(more) if kind == 0 else self.record()
            if isinstance(got, tuple) and got[0] == 'empty': box += [None] * min(got[1], many - len(box))
            else: box.append(got)
        return ('ref', number)

    def record(self):
        self.left -= 1
        if self.left < 0: raise ValueError('too big')
        kind = self.take('<B')
        if kind == 12: self.take('<i'); self.text(); return self.record()
        if kind == 1:
            number, like = self.take('<i'), self.take('<i')
            if like not in self.kinds: raise ValueError('not the expected save')
            self.kinds[number] = self.kinds[like]; return self.fill(number, self.kinds[like])
        if kind in (2, 3, 4, 5):
            number, shape = self.shape(kind in (4, 5))
            if kind in (3, 5): self.take('<i')
            return self.fill(number, shape)
        if kind == 6: number = self.take('<i'); self.things[number] = ('', self.text()); return ('ref', number)
        if kind == 7:
            number, form, rank = self.take('<i'), self.take('<B'), self.take('<i')
            if not 1 <= rank <= 32: raise ValueError('not the expected save')
            sizes = [self.take('<i') for _ in range(rank)]
            if form in (3, 4, 5): [self.take('<i') for _ in range(rank)]
            inner = self.take('<B'); more = self.more(inner); return self.row(number, math.prod(sizes), inner, more)
        if kind == 8: return self.plain(self.take('<B'))
        if kind == 9: return ('ref', self.take('<i'))
        if kind == 10: return None
        if kind == 13: return ('empty', self.take('<B'))
        if kind == 14: return ('empty', self.take('<i'))
        if kind == 15: number, many = self.take('<i'), self.take('<i'); return self.row(number, many, 0, self.take('<B'))
        if kind in (16, 17): number, many = self.take('<i'), self.take('<i'); return self.row(number, many)
        raise ValueError('not the expected save')

    def one(self):
        if self.take('<B') != 0: raise ValueError('not the expected save')
        root = self.take('<i'); self.take('<i'); self.take('<q')
        while self.at < len(self.b) and self.b[self.at] != 11: self.record()
        self.at += 1; self.left = 400000; return self.plainly(('ref', root), ())

    def plainly(self, v, way):
        """Names inside names, with .NET's own lists and dictionaries as what they stand for."""
        self.left -= 1
        if self.left < 0: raise ValueError('too big')
        if not isinstance(v, tuple): return v
        if v[0] != 'ref' or v[1] in way or len(way) > 40 or v[1] not in self.things: return None
        name, box = self.things[v[1]]; way += (v[1],); turn = lambda x: self.plainly(x, way)
        if isinstance(box, str): return box
        if isinstance(box, list): return [turn(x) for x in box]
        if set(box) == {'value__'}: return box['value__']
        if name.startswith('System.Collections.Generic.') or name.startswith('System.Collections.'):
            if '_items' in box and '_size' in box: return (turn(box['_items']) or [])[:box['_size']]
            if 'KeyValuePairs' in box or 'Version' in box and 'HashSize' in box:
                return {str(p.get('key')): p.get('value') for p in turn(box.get('KeyValuePairs')) or [] if isinstance(p, dict)}
            if 'Elements' in box: return turn(box['Elements']) or []
        return {k: turn(x) for k, x in box.items()}

    def tree(self):
        out = []
        while self.at + 17 <= len(self.b) and self.b[self.at] == 0 and len(out) < 50:
            try: out.append(self.one())
            except ValueError:
                if not out: raise
                break
            self.things, self.kinds = {}, {}
        first = out[0] if len(out) == 1 else {str(i + 1): x for i, x in enumerate(out)}
        if not isinstance(first, (dict, list)) or not first: raise ValueError('not the expected save')
        return first


def database(raw):
    """An SQLite file as {table: [rows]}. Read from a copy in memory, or a passing one on disk for older Pythons."""
    import sqlite3, tempfile
    if raw[:16] != b'SQLite format 3\0': raise ValueError('not the expected save')
    raw = raw[:18] + b'\1\1' + raw[20:]; spot = None  # as a plain file: what is still in its journal isn't here anyway
    try:
        c = sqlite3.connect(':memory:')
        if hasattr(c, 'deserialize'): c.deserialize(raw)
        else:
            c.close(); handle, spot = tempfile.mkstemp(); os.write(handle, raw); os.close(handle); c = sqlite3.connect(f'file:{Path(spot).as_posix()}?mode=ro&immutable=1', uri=True)
        try:
            c.execute('PRAGMA trusted_schema=OFF'); out, left = {}, 60000
            for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name LIMIT 300").fetchall():
                rows = c.execute('SELECT * FROM "' + name.replace('"', '""') + '" LIMIT 5000'); titles = [d[0] for d in rows.description]; out[name] = []
                for row in rows:
                    left -= 1
                    if left < 0: break
                    out[name].append({t: v for t, v in zip(titles, row) if not isinstance(v, bytes)})
            return out
        finally: c.close()
    except sqlite3.Error as error: raise ValueError('not the expected save') from error
    finally:
        if spot:
            try: os.unlink(spot)
            except OSError: pass


LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/='


def lz_string(raw):
    """LZ-string in base64, which RPG Maker MV writes its saves with."""
    text = raw.decode('ascii', 'strict').strip(); numbers = [LETTERS.index(c) for c in text]; at, mask, now = 0, 32, numbers[0] if numbers else 0
    def bits(n):
        nonlocal at, mask, now
        out = 0
        for i in range(n):
            if now & mask: out |= 1 << i
            mask >>= 1
            if not mask: mask = 32; at += 1; now = numbers[at] if at < len(numbers) else 0
        if at > len(numbers) + 1: raise ValueError('not all there')
        return out
    first = bits(2)
    if first == 2: return b''
    last = chr(bits(8 if first == 0 else 16)); words_, size, room, out, total = {3: last}, 3, 4, [last], 1; known, grow = 4, 4
    while True:
        c = bits(size)
        if c == 2: break
        if c in (0, 1): words_[known] = chr(bits(8 if c == 0 else 16)); c = known; known += 1; grow -= 1
        if grow == 0: grow = 1 << size; size += 1
        if c in words_: entry = words_[c]
        elif c == known: entry = last + last[0]
        else: raise ValueError('not all there')
        out.append(entry); total += len(entry); words_[known] = last + entry[0]; known += 1; grow -= 1; last = entry
        if total > OPEN: raise ValueError('too big')
        if grow == 0: grow = 1 << size; size += 1
    return ''.join(out).encode('utf-8', 'surrogatepass')


def unreal_blocks(raw):
    """The way Unreal Engine packs a file into pieces: a mark, sizes, and then each piece with zlib."""
    at, out = 0, []
    def number(): nonlocal at; v, = struct.unpack_from('<q', raw, at); at += 8; return v
    while at + 32 <= len(raw):
        mark = number()
        if mark & 0xffffffff != 0x9E2A83C1: break
        number()
        if mark >> 32: at += 1  # newer ones say which way it was packed
        _, whole_ = number(), number(); sizes, seen = [], 0
        while seen < whole_:
            small, big = number(), number()
            if not 0 < small <= len(raw) or not 0 < big <= OPEN or len(sizes) > 100000: raise ValueError('not all there')
            sizes.append(small); seen += big
        for small in sizes: out.append(zlib.decompress(raw[at:at + small])); at += small
        if sum(map(len, out)) > OPEN: raise ValueError('too big')
    if not out: raise ValueError('not the expected save')
    return b''.join(out)


class Unreal:
    """The saves Unreal Engine writes by itself (GVAS): every value has its name, its kind and its length, so what isn't understood can be skipped.

    Gives names inside names, like JSON. Positions, colours and pictures are left out: nothing in those is ever "done".
    """
    NUMBERS = {'IntProperty': '<i', 'UInt32Property': '<I', 'Int64Property': '<q', 'UInt64Property': '<Q', 'Int16Property': '<h', 'UInt16Property': '<H', 'Int8Property': '<b', 'FloatProperty': '<f', 'DoubleProperty': '<d'}
    WORDS = ('StrProperty', 'NameProperty', 'EnumProperty', 'ObjectProperty', 'SoftObjectProperty')
    NOTHING = ('Vector', 'Vector2D', 'Rotator', 'Quat', 'Color', 'LinearColor', 'IntPoint', 'IntVector', 'Timespan')

    def __init__(self, raw):
        self.b, self.at, self.left = raw, 0, 400000
        if raw[:4] != b'GVAS': raise ValueError('not the expected save')
        self.at = 4; kind, _ = self.take('<ii'); self.five = self.take('<i')[0] if kind >= 3 else 0
        self.take('<HHHI'); self.text(); _, many = self.take('<ii')
        if not 0 <= many <= 5000: raise ValueError('not the expected save')
        self.skip(20 * many); self.text(); self.full = self.five >= 1012  # 5.4 and later write the whole kind of a value
        if self.five >= 1011: self.skip(1)

    def skip(self, n):
        if n < 0 or self.at + n > len(self.b): raise ValueError('not the expected save')
        self.at += n

    def take(self, how):
        n = struct.calcsize(how)
        if self.at + n > len(self.b): raise ValueError('not the expected save')
        out = struct.unpack_from(how, self.b, self.at); self.at += n; return out

    def text(self):
        n, = self.take('<i')
        if n == 0: return ''
        size = -2 * n if n < 0 else n
        if size > 100000: raise ValueError('not the expected save')
        start = self.at; self.skip(size)
        return self.b[start:self.at].decode('utf-16-le' if n < 0 else 'utf-8', 'replace').rstrip('\0')

    def whole_kind(self, deep=0):
        """A name and the kinds it is made of, each the same way."""
        name = self.text(); many, = self.take('<i')
        if not 0 <= many <= 8 or deep > 12: raise ValueError('not the expected save')
        return name, [self.whole_kind(deep + 1) for _ in range(many)]

    def tag(self):
        """(name, kind, more about the kind, length, place in a fixed list, on or off), or None at the end of a list."""
        name = self.text()
        if name == 'None': return None
        if not name or len(name) > 300: raise ValueError('not the expected save')
        if self.full:
            kind, more = self.whole_kind(); size, flags = self.take('<iB'); index = self.take('<i')[0] if flags & 1 else 0
            if flags & 2: self.skip(16)
            if flags & 4 and self.take('<B')[0] & 2: self.skip(5)
            return name, kind, more, size, index, bool(flags & 16)
        kind = self.text(); size, index = self.take('<ii'); more, on = [], False
        if kind == 'StructProperty': more = [(self.text(), [])]; self.skip(16)
        elif kind == 'BoolProperty': on = bool(self.take('<B')[0])
        elif kind in ('ByteProperty', 'EnumProperty', 'ArrayProperty', 'SetProperty'): more = [(self.text(), [])]
        elif kind == 'MapProperty': more = [(self.text(), []), (self.text(), [])]
        if self.take('<B')[0]: self.skip(16)
        return name, kind, more, size, index, on

    def names(self, end, deep=0):
        out = {}
        if deep > 40: raise ValueError('not the expected save')
        while self.at < end:
            tag = self.tag()
            if tag is None: return out
            name, kind, more, size, index, on = tag; start = self.at; self.left -= 1
            if size < 0 or start + size > end or self.left < 0: raise ValueError('not the expected save')
            try: value = on if kind == 'BoolProperty' else self.value(kind, more, start + size, size, deep)
            except (ValueError, struct.error): value = GONE  # something this doesn't know. Its length says where the next one starts
            self.at = start + size
            if value is not GONE: out[name if not index else f'{name}[{index}]'] = value
        raise ValueError('not the expected save')

    def value(self, kind, more, end, size, deep, listed=False):
        self.left -= 1
        if self.left < 0: raise ValueError('too big')
        if kind in self.NUMBERS: return self.take(self.NUMBERS[kind])[0]
        if kind == 'BoolProperty': return bool(self.take('<B')[0])  # in a list
        if kind == 'ByteProperty': return self.take('<B')[0] if size == 1 or listed and (not more or more[0][0] in ('', 'None')) else self.text()
        if kind in self.WORDS: return self.text()
        if kind == 'StructProperty': return self.struct(more[0][0] if more else '', end, deep)
        if kind in ('ArrayProperty', 'SetProperty'):
            inner, below = more[0]
            if kind == 'SetProperty' and self.take('<i')[0]: raise ValueError('unknown')
            many, = self.take('<i')
            if not 0 <= many <= 100000: raise ValueError('unknown')
            if inner == 'ByteProperty' and size == 4 + many and many > 4096: return GONE  # a picture, or another file inside this one
            if inner == 'StructProperty' and kind == 'ArrayProperty' and not self.full:
                tag = self.tag(); below = tag[2] if tag else []
            return [self.value(inner, below, end, 0, deep, True) for _ in range(many)]
        if kind == 'MapProperty':
            if self.take('<i')[0]: raise ValueError('unknown')
            many, = self.take('<i'); out = {}
            if not 0 <= many <= 100000: raise ValueError('unknown')
            for _ in range(many):
                key = self.value(*more[0], end, 0, deep, True); key = key if isinstance(key, str) else json.dumps(key)
                out[key] = self.value(*more[1], end, 0, deep, True)
            return out
        raise ValueError('unknown')

    def struct(self, name, end, deep):
        if name == 'Guid': start = self.at; self.skip(16); return self.b[start:self.at].hex()
        if name == 'DateTime':
            ticks, = self.take('<q'); return datetime.fromtimestamp(ticks / 10 ** 7 - 62135596800, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ') if 6 * 10 ** 17 < ticks < 7 * 10 ** 17 else ''
        if name in self.NOTHING: raise ValueError('nothing in it')
        start = self.at
        try: return self.names(end, deep + 1)
        except (ValueError, struct.error):
            if name: raise
            self.at = start; self.skip(16); return self.b[start:self.at].hex()  # what a map goes by, when it isn't made of names: nearly always one of these

    def tree(self): return self.names(len(self.b))


# Pieces such as "str, TRAINING_OBJ2, state, 4", each with a backslash in front, between bytes that say nothing. Older engines keep objectives that way.
RECORD = re.compile(rb'(?:\\[A-Za-z_]\w{0,30}\\[\x14-\x16\x20-\x5b\x5d-\x7e]{0,200}){2,60}')


def records(b):
    """{name: {what: value}} for every such piece that has a name and a number."""
    out = {}
    for m in RECORD.finditer(b):
        at, text = m.start(), m.group()
        for size in (4, 2, 1):  # its length stands in front, usually. Without that, the length of the next one can stick to the end
            many = int.from_bytes(b[at - size:at], 'little') if at >= size else 0
            if many and len(text) - 1 <= many <= len(text): text = text[:many]; break
        bits = text[1:].decode('ascii').split('\\')
        if len(bits) % 2: continue
        one, name = {}, ''
        for k, v in zip(bits[::2], bits[1::2]):
            some = [x.strip() for x in re.split('[\x14-\x16]', v) if x.strip()] or ['']
            for n, x in enumerate(some): one[k if not n else f'{k} {n + 1}'] = x
            if not name and re.fullmatch(r'(?=.*[A-Za-z])[\w .:\-]{3,80}', some[0]): name = some[0]; own = k
        if not name or not any(re.fullmatch(r'-?\d{1,9}', x) for x in one.values()): continue
        del one[own]; key, n = name, 2
        while key in out: key = f'{name} ({n})'; n += 1
        out[key] = one
        if len(out) >= 5000: break
    return out


def packed_inside(raw, step='zlib', reach=65536):
    """What is packed somewhere in a file, behind a beginning that isn't always as long."""
    mark, bits = (b'\x78', 15) if step == 'zlib' else (b'\x1f\x8b', 31); at = raw.find(mark)
    while 0 <= at < reach:
        if step != 'zlib' or raw[at + 1:at + 2] in (b'\x01', b'\x5e', b'\x9c', b'\xda'):
            tool = zlib.decompressobj(bits)
            try: out = tool.decompress(raw[at:], OPEN + 1)
            except zlib.error: out = b''
            if tool.eof and len(out) > max(200, .5 * len(raw)) and len(tool.unused_data) <= .5 * len(raw): return out
        at = raw.find(mark, at + 1)
    if step == 'zlib' and len(raw) >= 16392 and len(raw) % 16392 == 0 and raw[4:5] == mark:   # blocks of 16 KB with four bytes before and after each
        tool = zlib.decompressobj()
        try: out = tool.decompress(b''.join(raw[i + 4:i + 16388] for i in range(0, len(raw), 16392)), OPEN + 1)
        except zlib.error: out = b''
        if tool.eof and out: return out
    raise ValueError('nothing packed in it')


# A name with its length in front, and right after it a few bytes that say how far it is, one after another. Many games written in C++ keep their
# progress that way: rN1_1_POS and a 1. Only a long row of them counts, each as far from the next, because a name and a number can stand together by chance.
PAIR = {2: re.compile(rb'(?=([\x02-\x40])\0[A-Za-z_])'), 4: re.compile(rb'(?=([\x02-\x40])\0\0\0[A-Za-z_])'), 1: re.compile(rb'(?=([\x03-\x40])[A-Za-z_])')}
NAMED = re.compile(rb'[A-Za-z_][\w .:\-/\\\[\]]+\0?')


def pair_value(b):
    """A whole number, or one with a point in it when that is what the four bytes say."""
    n = int.from_bytes(b, 'little')
    if len(b) != 4 or not n: return n
    f, = struct.unpack('<f', b)
    if 1e-4 <= abs(f) < 1e8 and n > 65535: return int(f) if f == int(f) else round(f, 4)
    return n if n < 2 ** 31 else n - 2 ** 32


def pairs(b, least=10):
    """{name: number}, or {name: {'1': number, '2': number}} when there are more of them behind each name."""
    if len(b) > 16 << 20: return {}
    out, taken = {}, bytearray(len(b) + 1)
    for front in (2, 4, 1):
        spots = {}
        for m in PAIR[front].finditer(b):
            at = m.start(); n = m[1][0]; text = b[at + front:at + front + n]
            if len(text) == n and NAMED.fullmatch(text) and not taken[at]: spots[at] = at + front + n
        if len(spots) < least: continue
        used = set()
        for gap in (4, 8, 1, 2, 12, 16, 5, 9, 6, 20, 24):
            for at in sorted(spots):
                if at in used or taken[at]: continue
                row, here = [], at
                while here in spots and here not in used: row.append(here); here = spots[here] + gap
                if len(row) < least or spots[row[-1]] + gap > len(b): continue
                used.update(row)
                cells = [b[spots[x]:spots[x] + gap] for x in row]; odd = gap % 4 if gap > 4 else 0; cut = [(0, odd)] * bool(odd) + [(i, i + 4) for i in range(odd, gap, 4)] if gap > 4 else [(0, gap)]
                rows = [[pair_value(c[i:j]) for i, j in cut] for c in cells]
                if len(cut) > 1 and all(isinstance(v, int) and 0 <= v <= 16 for r in rows for v in r[:-1]): rows = [r[-1:] for r in rows]   # what sort of number it is stands in front of it
                for x, r in zip(row, rows):
                    name = b[x + front:spots[x]].rstrip(b'\0').decode('ascii'); key, n = name, 2
                    while key in out: key = f'{name} ({n})'; n += 1
                    out[key] = r[0] if len(r) == 1 else {str(i + 1): v for i, v in enumerate(r)}
                    taken[x:spots[x] + gap] = b'\1' * (spots[x] + gap - x)
                if len(out) >= 8000: return out
    return out


def tree_of(b, kind):
    """What a file says, as names inside names. ValueError when it isn't written that way."""
    if kind == 'unreal': return Unreal(b).tree()
    if kind == 'dotnet': return DotNet(b).tree()
    if kind == 'database': return database(b)
    if kind in ('records', 'pairs'):
        told = records(b) if kind == 'records' else pairs(b)
        if not told: raise ValueError('nothing like that in it')
        return told
    text = words(b)
    if not text.strip(): raise ValueError('empty')
    return json.loads(text) if kind == 'json' else xml_tree(text) if kind == 'xml' else text_tree(text)


def words(raw):
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'): return raw.decode('utf-16').strip('\0')
    try: return raw.decode('utf-8-sig').strip('\0')
    except UnicodeDecodeError: return raw.decode('cp1252', 'replace').strip('\0')


def plain(value):
    """What is written after = in a text file."""
    value = value.strip(); quoted = re.match(r'"((?:\\.|[^"\\])*)"|\'([^\']*)\'', value)
    if quoted: return quoted.group(1) if quoted.group(1) is not None else quoted.group(2)
    if value[:1] in '[{' and value:
        try: return json.loads(value)
        except ValueError: pass
    return re.split(r'\s+[#;]', value, maxsplit=1)[0].strip()


def text_tree(text):
    """INI, simple TOML, CFG and other files with one "name = value" on a line, under [sections]."""
    tree = now = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in '#;' or line.startswith('//'): continue
        told = re.fullmatch(r'(?:set[asu]?\s+)?("?)([\w.\-]+)\1\s+"([^"]*)"', line) if '=' not in line.split('"')[0] else None
        if told and not re.match(r'(?:bind|unbind|alias|exec|echo)\b', line, re.I): now[told.group(2)] = told.group(3); continue
        if re.match(r'(?:bind|unbind\w*|alias)\s', line, re.I): continue
        many, one = re.fullmatch(r'\[\[(.+?)\]\]\s*(?:[#;].*)?', line), re.fullmatch(r'\[(.+?)\]\s*(?:[#;].*)?', line)
        if many:
            name = many.group(1).strip().strip('"'); now = {}
            if isinstance(tree.setdefault(name, []), list): tree[name].append(now)
        elif one:
            name = one.group(1).strip().strip('"')
            if not isinstance(tree.get(name), dict): tree[name] = {}
            now = tree[name]
        else:
            cut = re.match(r'("(?:\\.|[^"\\])*"|\'[^\']*\'|[^=:]*?)\s*[=:]\s*(.*)', line)
            if cut and cut.group(1): now[cut.group(1).strip('"\'')] = plain(cut.group(2))
    return tree


def xml_tree(text):
    if re.search(r'<!(?:DOCTYPE|ENTITY)', text, re.I): raise ValueError('not the expected save')  # nothing a save needs, and a way to make a small file huge
    def turn(el, deep=0):
        if deep > 200: raise ValueError('not the expected save')
        out = {'@' + k.split('}')[-1]: v for k, v in el.attrib.items()}; out['#'] = (el.text or '').strip()
        for child in el: out.setdefault(child.tag.split('}')[-1], []).append(turn(child, deep + 1))
        return out
    try: return turn(ET.fromstring(re.sub(r'^\s*<\?xml[^>]*\?>', '', text)))
    except ET.ParseError: raise ValueError('not the expected save') from None


GONE = object()


def walk(node, steps):
    for step in steps:
        if isinstance(node, list) and isinstance(step, str): node = node[0] if node else GONE  # <a><b/></a> has one b, usually
        if isinstance(node, dict): node = node.get(step, node.get(str(step), GONE)) if isinstance(step, (str, int)) else GONE
        elif isinstance(node, list): node = node[step] if type(step) is int and step < len(node) else GONE
        else: return GONE
    return node


def bare(node):
    """The value itself, for XML too, where it sits inside a tag."""
    if isinstance(node, list) and len(node) == 1 and isinstance(node[0], dict) and '#' in node[0]: node = node[0]
    return node['#'] if isinstance(node, dict) and '#' in node else node


def number(v):
    if isinstance(v, bool): return int(v)
    if isinstance(v, (int, float)): return v
    if isinstance(v, str) and len(v) < 40:
        t = v.strip().casefold()
        if t in ('true', 'yes', 'on'): return 1
        if t in ('false', 'no', 'off'): return 0
        try: return int(t, 16) if re.fullmatch(r'0x[0-9a-f]+', t) else float(t) if re.fullmatch(r'[+-]?\d*\.\d+(?:e[+-]?\d+)?', t) else int(t)
        except ValueError: pass
    return None


def grade(node, w, bit):
    """1 for done, or the medal. 0 for not done."""
    if node is GONE: return 0
    v = bare(node)
    if bit is not None: n = number(v); return n >> bit & 1 if type(n) is int and n >= 0 else 0
    if w['is'] is not None: return int(isinstance(v, (str, int, float)) and str(v).strip().casefold() in w['is'])
    if w['levels'] is not None: return w['levels'].get(str(v).strip().casefold(), 0) if isinstance(v, (str, int, float)) else 0
    if w['values']:
        n = number(v)
        if n is None or n != n or not w['values'][0] <= n <= w['values'][1]: return 0
        return max(int(n), 1)
    if v is None or v is False or isinstance(v, (dict, list)) and not v: return 0  # there is something there, such as a date
    return 0 if isinstance(v, (int, float)) and v == 0 or isinstance(v, str) and v.strip().casefold() in ('', '0', 'false', 'no', 'off', 'null', 'none', 'nil', 'locked') else 1


def day(v):
    """A moment in the way guides keep it, or None."""
    v = bare(v); n = number(v)
    try:
        if n is not None and not isinstance(v, bool):
            n = n / 1000 if n > 10 ** 11 else n; when = datetime.fromtimestamp(n, timezone.utc) if 946684800 < n < 4102444800 else None
        else:
            t = v.strip() if isinstance(v, str) else ''; t = re.sub(r'(\.\d{1,6})\d*', r'\1', t[:40]).replace('Z', '+00:00')
            when = datetime.fromisoformat(re.sub(r'\.\d+', '', t)) if re.match(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d', t) else None
            if when: when = when.astimezone(timezone.utc)  # without a time zone it is this PC's own time
        return when.strftime('%Y-%m-%dT%H:%M:%SZ') if when and 2000 <= when.year < 2100 else None
    except (ValueError, OverflowError, OSError): return None


def from_tree(tree, s):
    items, dates = {}, {}
    def give(item, node, record, w, bit=None):
        v = grade(node, w, bit)
        if v:
            items[item] = v
            if w['date'] is not None:
                at = day(walk(record, w['date']))
                if at: dates[item] = at
    lists = {}
    def by_id(name, w):
        if name not in lists:
            rows = walk(tree, w['at']); lists[name] = {}
            for row in (rows if isinstance(rows, list) else rows.values() if isinstance(rows, dict) else ()):
                key = bare(walk(row, w['id'])) if isinstance(row, dict) else GONE
                if isinstance(key, (str, int)): lists[name].setdefault(str(key), row)
        return lists[name]
    def having(name, w):
        if name not in lists: rows = walk(tree, w['at']); lists[name] = {str(bare(x)) for x in rows if isinstance(bare(x), (str, int))} if isinstance(rows, list) else set()
        return lists[name]
    if s['items'] is None:  # the file's own IDs are the guide's
        (name, w), = s['read'].items(); fix = lambda key: s['add'] + (key[len(s['cut']):] if s['cut'] and key.startswith(s['cut']) else key)
        if w['by'] == 'has': found = [(k, 1, {}) for k in having(name, w)]
        elif w['by'] == 'id': found = [(k, walk(row, w['field']), row) for k, row in by_id(name, w).items()]
        else: box = walk(tree, w['at']); found = [(k, walk(v, w['field']), v) for k, v in box.items()] if isinstance(box, dict) else []
        for key, node, record in found[:10000]:
            if w['by'] == 'path' and isinstance(record, dict) and '#' not in record and not w['field'] and w['date'] is None: continue  # a section, not an ID
            if 0 < len(fix(key)) <= 140: give(fix(key), node, record, {**w, 'values': None, 'is': None, 'levels': None} if w['by'] == 'has' else w)
        return items, dates
    for item, (name, key, bit) in s['items'].items():
        w = s['read'][name]
        if w['by'] == 'has':
            if str(key) in having(name, w): items[item] = 1
        elif w['by'] == 'id':
            row = by_id(name, w).get(str(key), GONE)
            if row is not GONE: give(item, walk(row, w['field']), row, w, bit)
        else: record = walk(tree, w['at'] + key); give(item, walk(record, w['field']), record, w, bit)
    return items, dates


def spots(b, s):
    """(item, how it's read, the bit it starts at, how many bits) for everything a map of tables or fixed places covers, as far as it's in this save."""
    if s['format'] == 'tables':
        t = s['tables']; at, tables = t['start'], {}
        for name, size in t['order']:
            if at + 4 > len(b): raise ValueError('not the expected save')
            n = int.from_bytes(b[at:at + 4], 'little')
            if n > t['most'] or at + 4 + n * size > len(b): raise ValueError('not the expected save')
            if name is not None: tables[name] = {int.from_bytes(b[at + 4 + i * size:][:4], 'little'): at + 4 + i * size for i in range(n)}
            at += 4 + n * size
        for item, (table, key, _) in s['items'].items():
            row = tables[table].get(key); w = s['read'][table]
            if row is not None: yield item, w, (row + w['at']) * 8, w['size'] * 8
        return
    base = {}
    for name, w in s['read'].items():
        if w['bytes'] is not None:
            at = b.find(w['bytes']); base[name] = None if at < 0 or b.find(w['bytes'], at + 1) >= 0 else at + len(w['bytes'])   # twice would be a guess
        elif w['after'] is None: base[name] = len(b) if w['end'] else 0
        else:
            at = b.find(w['after'].encode()); base[name] = None if at < 0 else at + len(w['after'].encode())
    if all(x is None for x in base.values()): raise ValueError('not the expected save')
    for item, (name, key, _) in s['items'].items():
        w, at = s['read'][name], base[name]
        if at is None: continue
        if w['named']:
            mark = key.encode(); at = b.find(mark, at)
            if at < 0: continue
            at += len(mark); key = 0
        at += w['at']; first, many = ((at + key * w['step']) * 8, w['size'] * w['sum'] * 8) if w['size'] else (at * 8 + key * w['step'], w['bits'])
        if first >= 0 and first + many <= len(b) * 8: yield item, w, first, many


def from_bytes(b, s):
    out = {}
    for item, w, first, many in spots(b, s):
        chunk = b[first // 8:(first + many + 7) // 8]
        if w.get('float'):
            v = struct.unpack(('>' if w.get('big') else '<') + ('f' if w['size'] == 4 else 'd'), chunk)[0]
            if v != v or abs(v) > 1e15: continue
            v = int(v)
        elif w['size']: v = sum(int.from_bytes(chunk[i:i + w['size']], 'big' if w.get('big') else 'little') for i in range(0, len(chunk), w['size']))
        else:  # some bits: counted from the top of each byte when "big", else from the bottom
            v = (int.from_bytes(chunk, 'big') >> len(chunk) * 8 - (first % 8 + many) if w['big'] else int.from_bytes(chunk, 'little') >> first % 8) & (1 << many) - 1
        if w['values'][0] <= v <= w['values'][1]: out[item] = v if s['format'] == 'tables' else max(v, 1)
    return out


def read(raw, s):
    """({item: value}, {item: when}) for everything one file says is done. ValueError when it isn't the file the map is about."""
    try:
        b, kind = unpack(raw, s['unpack']), s['format']
        if kind in ('tables', 'bytes'):
            if not b: raise ValueError('empty')
            return from_bytes(b, s), {}
        if kind == 'lines':
            text = words(b); (name, w), = s['read'].items(); rows = [x.strip() for x in text.splitlines()]
            if s['items'] is None: return {s['add'] + (r[len(s['cut']):] if s['cut'] and r.startswith(s['cut']) else r): 1 for r in rows[:10000] if 0 < len(r) <= 140 and r[0] not in '#;'}, {}
            exact = set(rows); return {item: 1 for item, (_, keys, _) in s['items'].items() if any(key.strip() in exact if w['whole'] else key in text for key in keys)}, {}
        tree = tree_of(b, kind)
        if not isinstance(tree, (dict, list)) or kind == 'text' and not tree: raise ValueError('not the expected save')
        return from_tree(tree, s)
    except (KeyError, zlib.error, zipfile.BadZipFile, RuntimeError, NotImplementedError, RecursionError, EOFError, struct.error, lzma.LZMAError, OSError, IndexError) as error: raise ValueError('not the expected save') from error


# ---------------------------------------------------------------- what the owner chose, on this PC only

def saved():
    try: value = json.loads(FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError, AttributeError): value = {}
    if not isinstance(value, dict): value = {}
    games, waiting = value.get('games'), value.get('unverified')
    return {'games': games if isinstance(games, dict) else {}, 'unverified': [x for x in waiting if isinstance(x, str)] if isinstance(waiting, list) else [], 'programs': value['programs'] if isinstance(value.get('programs'), dict) else {}, 'left': value['left'] if isinstance(value.get('left'), dict) else {}, 'again': value['again'] if isinstance(value.get('again'), dict) else {}}


def write(value):
    part = FILE.with_name(FILE.name + '.part'); part.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8'); os.replace(part, FILE)


def inside(raw):
    """The maps in a guide's file: a page, or a ZIP with pages in it."""
    pages = [raw]
    if raw[:4] == b'PK\x03\x04':
        with zipfile.ZipFile(io.BytesIO(raw)) as z: pages = [z.read(i) for i in z.infolist() if i.filename.lower().endswith(('.html', '.htm')) and i.file_size <= 20 * 1024 * 1024][:50]
    return {hashlib.sha256(text).hexdigest() for text in map(slot, pages) if text}


def came_from(raw, verified):
    """A ready-made guide was fetched: remember whether its map may be used. A guide someone made or was handed isn't known here."""
    marks = inside(raw)
    if not marks: return
    with LOCK:
        value = saved(); now = [x for x in value['unverified'] if x not in marks] + ([] if verified else sorted(marks))
        if now != value['unverified']: write({**value, 'unverified': now[-2000:]})


def refused(m): return m['mark'] in saved()['unverified']


def asked(m):
    """What the owner says yes to: these files and this program. A guide that wants others has to ask again."""
    files = [('' if s['in'] == 'game' else s['in'] + ':') + '/'.join(s['file']).lower() for s in m['sources']]
    return {'exe': '/'.join(m['exe'] or []).lower(), 'file': '|'.join(dict.fromkeys(files))}


def choice(item, m):
    """The folder chosen for this game, as long as the guide still asks for the same files."""
    one = saved()['games'].get(str(item))
    return one if isinstance(one, dict) and isinstance(one.get('folder'), str) and {k: one.get(k) for k in ('exe', 'file')} == asked(m) else None


def folder_of(m, program):
    """The game's folder, worked out from the program that was picked."""
    program, want = Path(program), [p.lower() for p in m['exe']]
    name, full = m['exe'][-1], '\\'.join(m['exe'])
    if [p.lower() for p in program.parts[-len(want):]] == want and len(program.parts) > len(want): return program.parents[len(want) - 1]
    # A launcher, or another copy of the program: look close by for the one the map means.
    near = [*list(program.parents)[:4]]
    try: near += [p for p in sorted(program.parent.iterdir())[:300] if p.is_dir()]
    except OSError: pass
    found = [p for p in near if p.joinpath(*m['exe']).is_file()]
    if len(found) == 1: return found[0]
    raise ValueError(f'That isn’t the program this guide reads. Choose {name}: its full place ends in {full}.')


def remember(title, program):
    """The program somebody chose for a game, for the next time a guide asks."""
    name = ' '.join(re.findall(r'\w+', str(title or '').lower()))[:150]
    if not name or not program: return
    with LOCK:
        value = saved(); old = [x for x in value['programs'].get(name, []) if isinstance(x, str) and x != str(program)]; value['programs'][name] = [str(program), *old][:4]; write(value)


def remembered(title): return [x for x in saved()['programs'].get(' '.join(re.findall(r'\w+', str(title or '').lower()))[:150], []) if isinstance(x, str) and Path(x).is_file()]


def pasted(text):
    """A map that came by itself, from an AI. ValueError, in plain words, when it can't be used."""
    text = str(text or ''); start, end = text.find('{'), text.rfind('}')
    if start < 0 or end < start: raise ValueError('There is no map in that. It starts with { and ends with }.')
    try: raw = json.loads(text[start:end + 1])
    except (ValueError, RecursionError) as error: raise ValueError(f'That isn’t complete, or has a typing mistake in it: {error}. Copy it again, or ask your AI for it once more.'[:300]) from None
    try: explain(raw)
    except Bad as why: raise ValueError(f'That map has a mistake: {why}. Tell your AI, and paste the new one.') from None
    return raw


def new_map(file, text):
    """Put a map that came by itself into a guide's file, in the place of the old one."""
    raw = pasted(text)
    page = file.read_bytes(); found = SLOT.search(page)
    if not found: raise ValueError('This guide has no place for a map yet.')
    fresh = b'\n' + json.dumps(raw, ensure_ascii=False).replace('<', '\\u003c').encode() + b'\n'; part = file.with_name(file.name + '.part'); part.write_bytes(page[:found.start(1)] + fresh + page[found.end(1):]); os.replace(part, file)


def put_map(file, raw):
    """A finished map into a guide, in the place of the old one, or just before the script that reads it."""
    explain(raw); page = file.read_bytes(); found = SLOT.search(page); text = json.dumps(raw, ensure_ascii=False).replace('<', '\\u003c').encode()
    if found: fresh = page[:found.start(1)] + b'\n' + text + b'\n' + page[found.end(1):]
    else:
        at = page.rfind(b'<script', 0, page.find(b'const SaveSync') if b'const SaveSync' in page else 0)
        if at < 0: raise ValueError('This guide can’t read a save. Make a new version of it, and that one can.')
        fresh = page[:at] + b'<script type="application/json" id="play-sync" data-guide>\n' + text + b'\n</script>\n' + page[at:]
    part = file.with_name(file.name + '.part'); part.write_bytes(fresh); os.replace(part, file)


def turn_on(item, m, program, skip=()):
    if refused(m): raise ValueError(WHY_NOT)
    folder = folder_of(m, program) if m['exe'] else ''
    if folder and not folder.joinpath(*m['exe']).is_file(): raise ValueError(f'{m["exe"][-1]} isn’t there any more.')
    with LOCK:
        value = saved(); value['games'][str(item)] = {'folder': str(folder), **asked(m), 'first': True, 'skip': sorted(skip)}
        write(value); _last.pop(str(item), None); put_runs(item, {**runs_of(item), 'runs': [], 'hush': ''})


def go_on(item, m, skip):
    """The guide got a better map, and goes on with the game that was chosen before."""
    with LOCK:
        value = saved(); one = value['games'].get(str(item))
        if not isinstance(one, dict) or not m or one.get('exe') != asked(m)['exe']: raise ValueError('Turn it on first.')
        one.update(asked(m)); one['skip'] = sorted(set(skip)); one.pop('paused', None); one.pop('seen', None); write(value); _last.pop(str(item), None)


def leave_out(item, skip):
    """The matches the owner doesn't want, for a game that is on already."""
    with LOCK:
        value = saved(); one = value['games'].get(str(item))
        if isinstance(one, dict): one['skip'] = sorted(skip); one.pop('paused', None); one.pop('seen', None); write(value); _last.pop(str(item), None)


def check(m, folder, since=0):
    """Every match with what the save says right now: [{id, name, value, there}]. there is False when its place isn't in the save. since: a save from before it is another game's, so nothing in it is done."""
    out, files = {}, 0
    for s in m['sources']:
        try:
            found = saves(s, folder)
            if not found: continue
            items, trees = {}, []; good = s['format'] == 'files'
            fresh = [f for f in found if f[0] / 1e9 > since]
            if good: items = by_name(s, fresh)
            for at, size, file in () if good else found[:60] if s['all'] else found[:1]:
                if size > MOST: continue
                try: raw = take_in(file, size); got, _ = read(raw, s)
                except ValueError: continue
                good = True
                for i, v in got.items(): items[i] = max(v if at / 1e9 > since else 0, items.get(i, 0))
                if s['format'] in TREES: trees.append(tree_of(unpack(raw, s['unpack']), s['format']))
            if not good: continue
        except (ValueError, OSError): continue
        files += 1
        for item in (s['items'] or items):
            there = True
            if trees and s['items']:
                name, key, _ = s['items'][item]; w = s['read'][name]; there = w['by'] != 'path' or any(walk(tree, w['at'] + key + w['field']) is not GONE for tree in trees)
            old = out.get(item, {'value': 0, 'there': False}); out[item] = {'id': item, 'name': m['names'].get(item, ''), 'value': max(old['value'], items.get(item, 0)), 'there': old['there'] or there}
    if not files: raise ValueError('The save that guide asks for isn’t there, or is written in another way. Save in the game once, then try again. If that doesn’t help, make the map again with the save you use now.')
    if m.get('links') is None: return list(out.values())
    seen = {f for f, x in out.items() if x['there']}; done, _ = apply(m, {f: x['value'] for f, x in out.items() if x['value']}, {})
    return [{'id': i, 'name': m['names'].get(i, ''), 'value': done.get(i, 0), 'there': could(m['links'][i], seen)} for i in covers(m)]


def turn_off(item):
    with LOCK:
        value = saved(); one = value['games'].pop(str(item), None)
        if one is not None:
            left = value.setdefault('left', {}); left.pop(str(item), None)
            if isinstance(one, dict) and one.get('skip'): left[str(item)] = one['skip'][:5000]
            value['left'] = dict(list(left.items())[-300:]); write(value)
        _last.pop(str(item), None)


def left_out(item):
    """What the owner said is wrong. Turning it off and on again doesn't bring that back."""
    value = saved(); one = value['games'].get(str(item)); return list((one or {}).get('skip') or (value.get('left') or {}).get(str(item)) or [])


# ---- starting again: only what the game saves from then on counts

def again_of(item):
    one = saved()['again'].get(str(item)); return one if isinstance(one, dict) and type(one.get('at')) in (int, float) else None


def put_again(item, mark):
    """This is when it started again, and what the old game had done. None: it never did."""
    with LOCK:
        value = saved(); one = value['games'].get(str(item))
        if mark: value['again'][str(item)] = mark
        else: value['again'].pop(str(item), None)
        if isinstance(one, dict): one.pop('paused', None); one.pop('seen', None)
        write(value); _last.pop(str(item), None); put_runs(item, {**runs_of(item), 'runs': [], 'hush': ''})


def start_again(item, m):
    """The save on disk is from the old game, so it says nothing until the game writes it again. What it says is done now is noted, to tell a new game from the old one going on."""
    one, old = choice(item, m) if m else None, None
    if one and not refused(m):
        try: old = {r['id']: r['value'] for r in check(m, one['folder']) if r['value']}
        except ValueError: old = (again_of(item) or {}).get('old')
    put_again(item, {'at': time.time(), 'old': old})
    if one: settled(item)
    return bool(old)  # whether a new game can be told from the old one


def count_them(item):
    """The owner says it is the new game, whatever it looks like."""
    if mark := again_of(item): put_again(item, {**mark, 'old': None})


def anew(item, mark, items, dates):
    """After starting again: what the old game had done already doesn't count, until it's gone from the save. ('' or 'same', how many are held back)"""
    old = mark.get('old') or {}; gone = [i for i, v in old.items() if items.get(i, 0) < v]; still = {i: v for i, v in old.items() if items.get(i, 0) == v}  # more than it was: done since
    if not old: return '', 0
    if len(gone) >= max(1, .3 * len(old)):  # much of it isn't done any more, or a lower medal: a new game, and everything it says is right
        put = saved(); put['again'][str(item)] = {**mark, 'old': None}; one = put['games'].get(str(item)); one.pop('seen', None) if isinstance(one, dict) else None; write(put); NEW_GAME(item); return '', 0
    if len(still) < len(old): put = saved(); put['again'][str(item)] = {**mark, 'old': still}; write(put)
    for i in still: items.pop(i, None); dates.pop(i, None)
    return ('same', len(still)) if still else ('', 0)


def settled(item):
    """The guide has saved what the first reading gave it."""
    with LOCK:
        value = saved(); one = value['games'].get(str(item))
        if isinstance(one, dict) and one.get('first'): one['first'] = False; write(value); return True
    return False


def first(item):
    one = saved()['games'].get(str(item)); return bool(isinstance(one, dict) and one.get('first'))


# ---------------------------------------------------------------- which save is whose
# A guide reads the save that was written last. When that's another one than before, it can be the same playthrough in a new file, a second playthrough, or
# somebody else's. What's known about each playthrough is kept in data/play-runs, next to play-sync.json: which files it's in, what was done in it, and a
# print of what it looked like. The print is made of numbers that say nothing by themselves.

ANCHOR = re.compile(rb'(?=([\x03\x13\x23\x33\x43\x53\x63\x73\x83\x93\xa3\xb3\xc3\xd3\xe3\xf3][\x00-\xff]{11}))', re.S)
PRINT, MOST_RUNS = 240, 12


def print_of_save(b):
    """Pieces from all over a save, chosen by what's in them, so that they're the same ones when things have moved. [] when it's too small to say anything."""
    if not b or len(b) > MOST: return []
    if len(b) > 1 << 23: b = b[:1 << 22] + b[-(1 << 22):]
    got = {zlib.crc32(x) for x in ANCHOR.findall(b)}; return sorted(got)[:PRINT] if len(got) >= 24 else []


def gap_between(new, old):
    """How much of one save wasn't in the other, from 0 to 1. None when there's no telling."""
    if not new or not old: return None
    both = sorted({*new, *old})[:PRINT]; a, b = set(new), set(old); return 1 - sum(x in a and x in b for x in both) / len(both)


def runs_file(item): return FILE.with_name('play-runs') / f'{int(item)}.json'


def runs_of(item):
    try: d = json.loads(runs_file(item).read_text(encoding='utf-8'))
    except (OSError, ValueError, AttributeError, TypeError): d = {}
    if not isinstance(d, dict): d = {}
    return {'mark': d.get('mark') or '', 'runs': [r for r in d.get('runs') or [] if isinstance(r, dict) and isinstance(r.get('files'), list) and isinstance(r.get('done'), dict)], 'out': [x for x in d.get('out') or [] if isinstance(x, str)], 'hush': d.get('hush') or ''}


def put_runs(item, d):
    file = runs_file(item)
    if not d: file.unlink(missing_ok=True); return
    file.parent.mkdir(parents=True, exist_ok=True); part = file.with_suffix('.part'); part.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); os.replace(part, file)


def goes_on(run, got, look_, path, total):
    """Whether this save goes on from that playthrough. What's done in it is the first thing to go by, and what the save looks like the second."""
    lost = sum(got.get(i, 0) < v for i, v in run['done'].items()); new = sum(i not in run['done'] for i in got); low = sorted(run.get('gaps') or []); usual = low[int(.8 * (len(low) - 1))] if low else None
    gaps = [g for old in run.get('prints') or [] if (g := gap_between(look_, old)) is not None]; gap = min(gaps, default=None)
    if lost == len(run['done']) >= 3 and not any(got.values()): return False, gap  # not one thing left: that's a new game, however small its save is
    if gap is not None and (usual is None or usual <= .8) and gap <= max(3 * min(usual or .02, .12) + .02, 1.3 * (usual or 0), .05): return True, gap  # hardly anything changed, also when an older save was loaded
    if lost >= 3 and lost >= .3 * len(run['done']): return False, gap
    if path in run['files']: return True, gap
    if gap is None or usual is not None and usual > .8: return not (new > 15 and new > .5 * max(1, total)), gap
    return gap <= max(.3 if usual is None else max(.25, 4 * usual), .6 if time.time() - run.get('at', 0) > 6 * 3600 else 0), gap  # somebody may have played for hours while nobody looked


def add_to(run, got, look_, path, gap):
    run['files'] = [*(x for x in run['files'] if x != path), path][-40:]; run['done'] = dict(list(got.items())[:5000]); run['at'] = time.time()
    if look_: run['prints'] = [*(run.get('prints') or []), look_][-6:]
    if gap is not None: run['gaps'] = [*(run.get('gaps') or []), round(gap, 4)][-12:]


def answer(item, m, what, key):
    """What the owner says a new save is: 'count' it next to the others, a 'new' playthrough that takes their place, or 'ignore' it. The file, for whoever learns from it."""
    with LOCK:
        look(item, m); kept = _last.get(str(item)) or {'files': []}; n, k = next(((n, k) for n, k in enumerate(kept['files']) if k.get('ask') and k['ask']['key'] == key), (0, None))
        if not k: raise ValueError('That question is gone. The save has changed since.')
        a, d = k['ask'], runs_of(item); mine = [r for r in d['runs'] if r.get('source', 0) == n]
        if what == 'ignore':
            if a['same']: d['hush'] = a['path']
            else: d['out'] = [*(x for x in d['out'] if x != a['path']), a['path']][-60:]
        elif what in ('count', 'new'):
            fresh = {'source': n, 'files': [], 'done': {}, 'prints': [], 'gaps': []}; add_to(fresh, a['got'], a['print'], a['path'], None); d['hush'] = ''
            for r in mine: r['files'] = [x for x in r['files'] if x != a['path']]
            if what == 'new': d['out'] = [x for x in dict.fromkeys([*d['out'], *(x for r in mine for x in r['files'])]) if x != a['path']][-60:]; d['runs'] = [r for r in d['runs'] if r not in mine]
            d['runs'] = [*d['runs'], fresh][-MOST_RUNS:]
        else: raise ValueError('Unknown request')
        put_runs(item, d); _last.pop(str(item), None); return a


def begin_with(item, a, out=()):
    """It was started again because of this save: it counts from the first thing in it, and there's no old game to tell it from."""
    with LOCK:
        d = runs_of(item); put_again(item, {'at': a['at'] - 1, 'old': None}); fresh = {'source': 0, 'files': [], 'done': {}, 'prints': [], 'gaps': []}; add_to(fresh, a['got'], a['print'], a['path'], None); put_runs(item, {**d, 'out': list(out), 'runs': [{**fresh, 'source': a['source']}], 'hush': ''})


def left_files(item): return runs_of(item)['out'] if FILE else []


def asks():
    """Games with a new save nobody has said anything about yet, for Your Overlay: {item: key}. Only what's in memory."""
    with LOCK: return {int(i): a['key'] for i, kept in _last.items() for k in kept['files'] if (a := k.get('ask')) and not (a['same'] and runs_of(i)['hush'] == a['path'])}


def leave_file(item, path, out=True):
    """Somebody else's save, or not after all."""
    with LOCK:
        d = runs_of(item); path = str(path).lower(); d['out'] = [x for x in d['out'] if x != path] + ([path] if out else [])
        if out:
            for r in d['runs']: r['files'] = [x for x in r['files'] if x != path]
            d['runs'] = [r for r in d['runs'] if r['files']]
        put_runs(item, d); _last.pop(str(item), None)


# ---------------------------------------------------------------- the files

REGISTRY = 'registry:'
KNOWN = {'documents': 'FDD39AD0-238F-46AF-ADB4-6C85480369C7', 'saved-games': '4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4', 'appdata': '3EB685DB-65F9-4CF6-A03A-E3EF65729F3D', 'localappdata': 'F1B32785-6FBA-4FCF-9D55-7B8E7F157091', 'locallow': 'A520A1A4-1780-4FF6-BD18-167343C5AF16', 'programdata': '62AB5D82-FDC1-4DC3-A9DD-070D1D495D97', 'public': 'DFDF76A2-C82A-4D63-906A-5644AC457385'}


def place(name):
    """One of the folders where Windows games keep their saves. Documents may have been moved, to OneDrive for one."""
    if os.name != 'nt': return Path.home() / PLACES[name].replace('\\', '/')
    if name == 'steam':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: return Path(winreg.QueryValueEx(k, 'SteamPath')[0]) / 'userdata'
        except (OSError, ValueError, TypeError): raise OSError('no Steam here') from None
    import ctypes, uuid
    ask = ctypes.WinDLL('shell32').SHGetKnownFolderPath; ask.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]; ask.restype = ctypes.c_long
    out = ctypes.c_void_p(); answer = ask(uuid.UUID(KNOWN[name]).bytes_le, 0x4000, None, ctypes.byref(out))  # its place, whether or not it is there
    free = ctypes.WinDLL('ole32').CoTaskMemFree; free.argtypes = [ctypes.c_void_p]
    try:
        if answer or not out.value: raise OSError('no such folder')
        return Path(ctypes.wstring_at(out.value))
    finally: free(out)


class Prefs:
    """What one Unity game keeps in the registry, as if it were a file. Only values Unity itself wrote are ever looked at."""

    def __init__(self, parts_): self.parts = list(parts_); self.name = parts_[-1]
    def __str__(self): return 'registry:' + '/'.join(self.parts)

    def read(self):
        if os.name != 'nt': raise OSError('only on Windows')
        import winreg
        out, n = {}, 0
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software\\' + '\\'.join(self.parts)) as k:
            changed = winreg.QueryInfoKey(k)[2]
            while n < 20000:
                try: name, value, kind = winreg.EnumValue(k, n)
                except OSError: break
                n += 1; mine = re.fullmatch(r'(.+)_h\d{1,10}', name)
                if not mine or re.match(r'unity\.|Screenmanager|UnitySelectMonitor|UnityGraphicsQuality', mine.group(1)): continue
                if isinstance(value, bytes):
                    if kind != winreg.REG_BINARY and len(value) == 8: value = struct.unpack('<d', value)[0]
                    else:
                        value = value.rstrip(b'\0').decode('utf-8', 'replace')
                        if value[:1] in ('{', '['):
                            try: value = json.loads(value)
                            except (ValueError, RecursionError): pass
                elif type(value) is int and value >= 2 ** 63: value -= 2 ** 64
                elif type(value) is int and 2 ** 31 <= value < 2 ** 32: value -= 2 ** 32
                out[mine.group(1)] = value
        return changed * 100, json.dumps(out, ensure_ascii=False).encode()

    def stat(self): when, raw = self.read(); return type('Stat', (), {'st_mtime_ns': when - 11644473600 * 10 ** 9, 'st_mtime': when / 10 ** 9 - 11644473600, 'st_size': len(raw), 'st_mode': stat.S_IFREG})()


def open_quietly(path):
    """Open for reading in a way that never gets in the game's way: on Windows it may write, rename or delete the file meanwhile."""
    if isinstance(path, Prefs): return io.BytesIO(path.read()[1])
    if os.name != 'nt': return open(path, 'rb')
    import ctypes, msvcrt
    from ctypes import wintypes as w
    make = ctypes.WinDLL('kernel32', use_last_error=True).CreateFileW
    make.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]; make.restype = w.HANDLE
    handle = make(str(path), 0x80000000, 7, None, 3, 0x80, None)  # read; share reading, writing and deleting; only if it exists
    if handle in (None, w.HANDLE(-1).value): raise OSError(ctypes.get_last_error(), 'could not be opened')
    return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY), 'rb')


def saves(s, folder):
    """Every file one source can mean, newest first. Nothing that turns out to be outside its folder, links included."""
    if s['in'] == 'registry': one = Prefs(s['file']); info = one.stat(); return [(info.st_mtime_ns, info.st_size, one)] if info.st_size > 2 else []
    home = (Path(folder) if s['in'] == 'game' else place(s['in'])).resolve(strict=True); spots = [home]
    for i, name in enumerate(s['file']):
        if '*' not in name: spots = [p / name for p in spots]; continue
        base = spots[0].resolve(strict=True)
        if not base.is_relative_to(home): return []
        spots = [p for p in sorted(base.iterdir())[:2000] if fnmatch.fnmatchcase(p.name.lower(), re.sub(r'\[', '[[]', name.lower()))][:300]
    out = []
    for spot in spots:
        try:
            real = spot.resolve(strict=True); info = real.stat()
            if real.is_relative_to(home) and stat.S_ISREG(info.st_mode): out.append((info.st_mtime_ns, info.st_size, real))
        except OSError: pass
    return sorted(out, key=lambda x: x[0], reverse=True)


def by_name(s, found):
    """What the names of the files say. Many older games name a save after the level it was made in."""
    (_, w), = s['read'].items(); names = [f[2].name.casefold() for f in found]
    if s['items'] is None: return {s['add'] + n[len(s['cut']):] if s['cut'] and n.startswith(s['cut']) else s['add'] + n: 1 for n in (x.rpartition('.')[0] or x for x in names)}
    return {item: 1 for item, (_, keys, _) in s['items'].items() if any((k.casefold() == n if w['whole'] else k.casefold() in n) for k in keys for n in names)}


def take_in(file, size):
    with open_quietly(file) as f: raw = f.read(MOST + 1)
    if len(raw) != size: raise BlockingIOError('still being written')
    return raw


WHY_PAUSED = {'update': 'the game was updated, so its save may be written in another way now', 'lost': 'your save looks different', 'jump': 'a lot is done all at once'}


def print_of(one, m):
    """The game's program as it is now. It changes with nearly every update."""
    try: info = Path(one['folder']).joinpath(*m['exe']).stat() if m['exe'] and one['folder'] else None
    except OSError: return None
    return [info.st_size, int(info.st_mtime)] if info else None


def judge(one, m, items):
    """Why this reading can't simply be believed, or ''. Compared with the last one that was."""
    seen = one.get('seen'); now = {i for i, v in items.items() if v}
    if not isinstance(seen, dict) or one.get('first'): return '', 0
    was = set(seen.get('done') or ()); total = max(1, len(covers(m))) if any(s['items'] for s in m['sources']) else 0
    fixed = any(s['format'] in ('bytes', 'lines', 'tables') for s in m['sources'])  # nothing in these says what a place means
    exe = print_of(one, m)
    if fixed and exe and seen.get('exe') and exe != seen['exe']: return 'update', 0
    lost, new = len(was - now), len(now - was)
    # For a guide that goes by the save that was written last, look() has asked whose it is already.
    if any(s['format'] in TREES or s['format'] == 'bytes' for s in m['sources']) and (one.get('runs') is not True) and lost >= 3 and lost >= .3 * len(was): return 'lost', lost
    if total and new > 15 and new > .5 * total: return 'jump', new
    return '', 0


def carry_on(item):
    """The owner has looked, and it's right: this reading is the one to compare with from now on."""
    with LOCK:
        value = saved(); one = value['games'].get(str(item))
        if isinstance(one, dict) and (one.pop('paused', None), one.pop('seen', None)) != (None, None): write(value)


def look(item, m):
    """What the files say now: {'items', 'dates', 'read' (when), 'problem', 'several'}. Whatever goes wrong, the last good reading stays."""
    one = choice(item, m)
    if not one or refused(m): return None
    with LOCK:
        kept = _last.get(str(item))
        if not kept or kept['mark'] != m['mark'] or kept['folder'] != one['folder']: kept = _last[str(item)] = {'mark': m['mark'], 'folder': one['folder'], 'read': None, 'files': [{'stamp': None, 'items': {}, 'dates': {}, 'several': 0} for _ in m['sources']]}
        book = runs_of(item); was = json.dumps(book, sort_keys=True)
        if book['mark'] != m['mark']:  # a better map calls things by other names: what was done is read anew
            book['mark'] = m['mark']
            for r in book['runs']: r['done'] = {}
        mark = again_of(item); since = mark['at'] if mark else 0; problems = [fresh_look(s, k, kept, one['folder'], since, book, n, len(s['items'] or ()), bool(mark and mark.get('old'))) for n, (s, k) in enumerate(zip(m['sources'], kept['files']))]
        if json.dumps(book, sort_keys=True) != was: put_runs(item, book)
        items, dates = {}, {}
        for k in kept['files']:
            for i, v in k['items'].items(): items[i] = max(v, items.get(i, 0))
            for i, at in k['dates'].items(): dates[i] = min(at, dates.get(i, at))
        items, dates = apply(m, items, dates); again, held = ('waiting', 0) if mark and not kept['read'] else anew(item, mark, items, dates) if mark else ('', 0)
        for i in one.get('skip') or (): items.pop(i, None); dates.pop(i, None)
        # A list of unlocks may not be there before the first one. That only matters when it was there earlier, or nothing else can be read either.
        problem = 'unreadable' if 'unreadable' in problems else 'missing' if all(p == 'missing' for p in problems) or any(p == 'missing' and k['stamp'] for p, k in zip(problems, kept['files'])) else ''
        if again == 'waiting' and problem == 'missing': problem = ''  # the old save may be gone by now, and the new one isn't there yet
        paused = one.get('paused')
        if not paused and kept['read'] and not problem and kept.get('judged') != kept['read']:
            why, many = judge({**one, 'runs': not any(s['all'] or s['format'] == 'files' for s in m['sources'])}, m, items); value = saved(); mine = value['games'].get(str(item)); done = sorted(i for i, v in items.items() if v)[:5000]
            if kept.pop('wider', False) and why == 'jump': why = ''  # one more save that counts, in a guide that adds them all together
            if why: paused = {'why': why, 'many': many}; mine['paused'] = paused; write(value)
            else:
                kept['judged'] = kept['read']; seen = {'done': done, 'exe': print_of(one, m)}
                if isinstance(mine, dict) and mine.get('seen') != seen: mine['seen'] = seen; write(value)
        if paused: kept['judged'] = None; items, dates = {}, {}
        return {'items': items, 'dates': dates, 'read': None if paused else kept['read'], 'paused': paused or None, 'several': max(k['several'] for k in kept['files']), 'problem': problem, 'again': again, 'held': held,
                'new': next(({'key': a['key'], 'at': int(a['at'] * 1000), 'done': len(a['got']), 'same': a['same'], 'path': a['path']} for k in kept['files'] if (a := k.get('ask')) and not (a['same'] and book['hush'] == a['path'])), None), 'left': len(book['out']), 'runs': len(book['runs'])}


def fresh_look(s, kept, whole_game, folder, since=0, book=None, n=0, total=0, anew_=False):
    try:
        found = saves(s, folder)
        if not found: return 'missing'
        found = [f for f in found if f[0] / 1e9 > since]
        if not found: return 'waiting'
        book = book if book is not None else {'runs': [], 'out': [], 'hush': '', 'mark': ''}; kept['several'] = len(found); found = [f for f in found if str(f[2]).lower() not in book['out']]
        if s['all'] or s['format'] == 'files': return every(s, kept, whole_game, found) if found else ''
        if not found: return ''  # nothing but saves of somebody else
        runs = [r for r in book['runs'] if r.get('source', 0) == n]; mine = {x for r in runs for x in r['files']}
        for turn, (when, size, file) in enumerate(found[:1] if not runs else [found[0], *(f for f in found[1:] if str(f[2]).lower() in mine)][:2]):
            stamp, path = (str(file), when, size), str(file).lower()
            if stamp == kept['stamp']:
                if not turn: kept['ask'] = None
                return ''
            if (kept.get('ask') or {}).get('stamp') == stamp: continue  # asked already: until there's an answer, the one before it counts
            if size > MOST: return 'unreadable'
            if 0 <= time.time() - when / 1e9 < 1.2: return ''  # the game may be halfway: next time
            with open_quietly(file) as f: raw = f.read(MOST + 1)
            now = file.stat()
            if len(raw) != size or (now.st_mtime_ns, now.st_size) != (when, size): return ''
            items, dates = read(raw, s)
            try: look_ = print_of_save(unpack(raw, s['unpack']))
            except Exception: look_ = []
            tries = sorted(((r, *goes_on(r, items, look_, path, total)) for r in runs), key=lambda t: (not t[1], path not in t[0]['files'], t[2] if t[2] is not None else 1)); run, good, gap = tries[0] if tries else ({'source': n, 'files': [], 'done': {}, 'prints': [], 'gaps': []}, True, None)
            if not good and anew_: good, gap = True, None  # it was started again a moment ago, and anew() tells the new game from the old one
            if not good:
                kept['ask'] = {'key': hashlib.sha256(f'{path}|{n}'.encode()).hexdigest()[:16], 'stamp': stamp, 'path': path, 'at': when / 1e9, 'got': items, 'print': look_, 'same': path in mine, 'source': n}; continue
            if not turn: kept['ask'] = None; book['hush'] = ''
            if not tries: book['runs'].append(run); runs = [run]
            add_to(run, items, look_, path, gap); sum_ = {}
            for r in runs:  # a better map came in: what the other playthroughs have done is read once more
                last = next((f for f in found if str(f[2]).lower() in r['files'][-1:]), None) if not r['done'] and r is not run else None
                if last and last[1] <= MOST:
                    try: r['done'] = dict(list(read(take_in(last[2], last[1]), s)[0].items())[:5000])
                    except (ValueError, OSError): pass
            for r in runs:
                for i, v in r['done'].items(): sum_[i] = max(v, sum_.get(i, 0))
            kept.update(items=sum_ if len(runs) > 1 else items, dates=dates, stamp=stamp); whole_game['read'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); return ''
        if kept['stamp'] is None and runs:  # only the new one is there, right after a start: what was known counts until there's an answer
            sum_ = {}
            for r in runs:
                for i, v in r['done'].items(): sum_[i] = max(v, sum_.get(i, 0))
            kept['items'] = sum_
        return ''
    except ValueError: return 'unreadable'
    except OSError: return 'missing'


def every(s, kept, whole_game, found):
    """All the files that fit, together: done in one of them is done."""
    each, stamp = kept.setdefault('each', {}), tuple((str(f), w, n) for w, n, f in found[:60]); kept['several'] = 0
    if stamp == kept['stamp']: return ''
    if s['format'] == 'files': kept.update(items=by_name(s, found), dates={}, stamp=stamp)
    else:
        waiting, bad = False, 0
        for when, size, file in found[:60]:
            old = each.get(str(file))
            if old and old[0] == (when, size): continue
            if size > MOST or 0 <= time.time() - when / 1e9 < 1.2: waiting |= size <= MOST; continue
            try: each[str(file)] = ((when, size), *read(take_in(file, size), s))
            except BlockingIOError: waiting = True
            except ValueError: bad += 1
        if not each: return '' if waiting else 'unreadable'
        items, dates = {}, {}
        for _, got, days in each.values():
            for i, v in got.items(): items[i] = max(v, items.get(i, 0))
            for i, at in days.items(): dates[i] = min(at, dates.get(i, at))
        if set(each) - kept.get('names', set(each)): whole_game['wider'] = True
        kept.update(items=items, dates=dates, stamp=None if waiting else stamp, names=set(each))
    whole_game['read'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'); return ''


# ---------------------------------------------------------------- making a map: python playsync.py   says how

HOW = """Try a map out:                       python playsync.py try my-tracker.html  save-file
                                     (one save for each file in the map, in the same order; a map on its own, as .json, works too)
Try it on every save in a folder:     python playsync.py try my-tracker.html  folder
See how a save is written:           python playsync.py look save-file
See what changed between two copies: python playsync.py compare before after
Nothing is ever changed by any of these."""


def spread(raw):
    """0 when every byte is the same, 8 when nothing repeats: packed or locked."""
    some = raw[:200000]; return -sum(n / len(some) * math.log2(n / len(some)) for n in Counter(some).values()) if some else 0


NAMELIKE = re.compile(rb'[A-Za-z][A-Za-z0-9_\-. ]{5,}')


def unscramble(raw):
    """The one number every byte was mixed with, when that is all that hides the names in a file. Else 0."""
    some = raw[:60000]
    if len(some) < 40 or spread(some) > 7.3: return 0
    def names(key):
        found = [m.group() for m in NAMELIKE.finditer(some.translate(bytes(i ^ key for i in range(256))) if key else some) if len(set(m.group())) > 3]
        return sum(map(len, found)) + sum(c in b'_-0123456789' for f in found for c in f) / 2 + sum(97 <= c < 123 for f in found for c in f) / 100
    usual = Counter(some).most_common(1)[0][0]  # nearly always an empty byte, which must not turn into a letter
    now = names(0); best = max((k for k in range(1, 256) if not 32 <= usual ^ k < 127), key=names); score = names(best)
    return best if score >= 24 and score > 3 * now + 10 and len(texts(some.translate(bytes(i ^ best for i in range(256))))) >= max(3, 2 * len(texts(some))) else 0


def packed_at(raw):
    """[steps] for something packed behind a few bytes of its own, or None."""
    for start in range(0, min(96, len(raw) - 8)):
        for step, bits in (('zlib', 15), ('gzip', 31), ('deflate', -15)):
            if step == 'zlib' and raw[start:start + 1] != b'\x78' or step == 'gzip' and raw[start:start + 2] != b'\x1f\x8b': continue
            tool = zlib.decompressobj(bits)
            try: out = tool.decompress(raw[start:], OPEN + 1)
            except zlib.error: continue
            if tool.eof and len(out) <= OPEN and len(tool.unused_data) <= 32 and len(out) > max(200, len(raw) * 1.05): return ([{'skip': start}] if start else []) + [step], out
    for step in ('zlib', 'gzip'):
        try: return [{'find': step}], packed_inside(raw, step)
        except ValueError: pass
    return None


def texts(b):
    """The pieces of text in a file that is not text, in order, each once."""
    found = [(m.start(), m.group().decode()) for m in re.finditer(rb'[\x20-\x7e]{4,300}', b)] + [(m.start(), m.group()[::2].decode()) for m in re.finditer(rb'(?:[\x20-\x7e]\0){4,300}', b)]
    def fits(t): return bool(re.fullmatch(r"[A-Za-z0-9_$][\w $.,:;'!?&()/\\+\-]*", t)) and (bool(re.fullmatch(r'[A-Za-z]{1,4}\d{1,4}(?:[-_.]\w{1,6})*', t)) or sum(c.isalpha() for c in t) >= .55 * len(t) and bool(re.search('[aeiouyAEIOUY]', t)) and not re.search('[b-df-hj-np-tv-xzB-DF-HJ-NP-TV-XZ]{6}', t) and len(set(t.lower())) > 2)
    out = {}
    for at, t in sorted(found):
        if fits(t.strip()): out.setdefault(t.strip(), at)
    return out


def is_lz(raw):
    try: json.loads(lz_string(raw)); return True
    except (ValueError, IndexError, RecursionError): return False


def guess(raw):
    """(steps to unpack it, format, what is in it) for a file nobody has described yet."""
    steps = []
    for _ in range(3):
        if raw[:2] == b'\x1f\x8b': step = 'gzip'
        elif raw[:1] == b'\x78' and raw[1:2] in (b'\x01', b'\x5e', b'\x9c', b'\xda'): step = 'zlib'
        elif raw[:3] == b'BZh': step = 'bz2'
        elif raw[:6] == b'\xfd7zXZ\0' or raw[:3] == b']\0\0': step = 'lzma'
        elif len(raw) >= 32 and raw[:4] == b'\xc1\x83\x2a\x9e': step = 'unreal-blocks'
        elif len(raw) > 40 and re.fullmatch(rb'\s*(?:[0-9A-Fa-f]{2}\s*)+', raw) and not raw.strip().isdigit(): step = 'hex'
        elif len(raw) > 40 and re.fullmatch(rb'[A-Za-z0-9+/\s]+={0,2}\s*', raw): step = 'lz-string' if is_lz(raw) else 'base64'
        else: break
        try: raw = unpack(raw, [(step, None)])
        except (ValueError, zlib.error, lzma.LZMAError, OSError, EOFError, IndexError, struct.error): break
        steps.append(step)
    if raw[8:11] == b'PlZ' and raw[11:12] in (b'1', b'2'):  # two sizes and a mark, then the same as above, once or twice
        packed = [('skip', 12)] + [('zlib', None)] * int(raw[11:12])
        try: inner = unpack(raw, packed)
        except (ValueError, zlib.error): inner = b''
        if inner[:4] == b'GVAS': raw = inner; steps += [{'skip': 12}] + ['zlib'] * (len(packed) - 1)
    if raw[:16] == b'SQLite format 3\0':
        try: return steps, 'database', database(raw)
        except ValueError: return steps, 'bytes', raw
    for mark, kind in ((b'GVAS', 'unreal'), (DotNet.MARK, 'dotnet')):  # some games put a few bytes of their own in front
        start = raw.find(mark, 0, 65536)
        if start < 0 or kind == 'unreal' and start and raw[start + 5:start + 8] != b'\0\0\0': continue
        try: tree = tree_of(raw[start:], kind)
        except (ValueError, RecursionError, struct.error, IndexError):
            if start == 0: return steps, 'bytes', raw
            continue
        if tree: return steps + ([{'skip': start}] if start else []), kind, tree
    odd = sum(c < 9 or 13 < c < 32 for c in raw[:4000])
    if not odd or raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = words(raw)
        for kind, turn in (('json', json.loads), ('xml', xml_tree), ('text', text_tree)):
            try: tree = turn(text)
            except (ValueError, RecursionError): continue
            if kind == 'text' and tree and not text_fits(text, tree): continue
            if isinstance(tree, (dict, list)) and tree: return steps, kind, tree
        return steps, 'lines', text.splitlines()
    told = pairs(raw)   # before the next: a long row of names is surer than a few bytes that happen to unpack
    if len(told) > 11: return steps, 'pairs', told
    if not steps and (inner := packed_at(raw)):
        more, kind, tree = guess(inner[1]); return inner[0] + more, kind, tree
    told = records(raw)
    if told: return steps, 'records', told
    key = unscramble(raw)
    if key: return steps + [{'xor': key}], 'bytes', unpack(raw, [('xor', key)])
    return steps, 'bytes', raw


def text_fits(text, tree):
    """Whether a file really is names and values, and not a story with a colon in it."""
    rows = [x for x in (r.strip() for r in text.splitlines()) if x and x[0] not in '#;[' and not x.startswith('//') and not re.match(r'(?:bind|unbind\w*|alias)\b', x, re.I)]
    return bool(rows) and sum(1 for _ in flat(tree)) >= .3 * len(rows)


def flat(node, at=()):
    if isinstance(node, dict) and node or isinstance(node, list) and node:
        for k, v in (node.items() if isinstance(node, dict) else enumerate(node)): yield from flat(v, at + (k,))
    else: yield at, node


def say_place(at): return json.dumps(list(at), ensure_ascii=False)


def changes(old, new):
    """What is different, as lines a map can be made from."""
    (_, kind, a), (steps, other, b) = guess(old), guess(new); out = [f'Format: {other}' + (f', after unpacking: {", ".join(map(str, steps))}' if steps else '')]
    if kind != other: return out + ['The two files aren’t written the same way.']
    if kind == 'lines': return out + [f'+ {x}' for x in b if x not in set(a)] + [f'- {x}' for x in a if x not in set(b)]
    if kind != 'bytes':
        a, b = dict(flat(a)), dict(flat(b))
        for at in [*b, *(k for k in a if k not in b)]:
            was, now = a.get(at, 'nothing'), b.get(at, 'nothing')
            if was != now or type(was) is not type(now):
                bits = [i for i in range(63) if (was ^ now) >> i & 1] if all(type(v) is int and 0 <= v < 2 ** 63 for v in (was, now)) else []
                out.append(f'{say_place(at)}: {was!r} -> {now!r}' + (f'   (bit {", ".join(map(str, bits))})' if 0 < len(bits) < 9 and max(was, now) > 1 else ''))
        return out
    if len(a) != len(b): out.append(f'The size changed: {len(a)} -> {len(b)} bytes, so what comes after an insertion looks different too.')
    return out + [f'byte {i}: {a[i]} -> {b[i]}   (bit {", ".join(str(n) for n in range(8) if (a[i] ^ b[i]) >> n & 1)} from the bottom)' for i in range(min(len(a), len(b))) if a[i] != b[i]]


def try_all(guide, folder):
    """One map on every save in a folder, for whoever is making it. Copies called 'name.svg.bin' count as 'name.svg'."""
    raw = guide.read_bytes(); text = slot(raw) if b'<' in raw[:300] else raw
    if not text: return 'There is no save map in that guide. It goes in <script type="application/json" id="play-sync">.'
    try: m = explain(json.loads(text))
    except Bad as why: return f'The dashboard would ignore this map: {why}.'
    except ValueError as error: return f'The map isn’t valid JSON: {error}'
    out, every, known, used = [], {}, [], 0
    for file in sorted(x for x in folder.iterdir() if x.is_file()):
        name = file.name[:-4] if file.name.lower().endswith('.bin') and '.' in file.name[:-4] else file.name; here, fits = {}, False
        for s in m['sources']:
            want = s['file'][-1].lower(); end = want[want.rfind('*') + 1:] if '*' in want else Path(want).suffix
            if s['format'] == 'files' or not name.lower().endswith(end) or not end and '.' in name or file.resolve() == guide.resolve(): continue
            known += [i for i in (s['items'] or {}) if i not in known]
            try: got, _ = read(file.read_bytes(), s)
            except ValueError: out.append(f'{file.name}: isn’t written the way the map says ({s["format"]}).'); continue
            fits = True
            for i, v in got.items(): here[i] = max(v, here.get(i, 0))
        if fits:
            used += 1; done = [i for i, v in here.items() if v]; out.append(f'{file.name}: {len(done)} done: ' + (', '.join(done) or 'none'))
            for i in done: every[i] = max(here[i], every.get(i, 0))
    if not used: return '\n'.join(out + ['No save here fits the files in this map.'])
    return '\n'.join(dict.fromkeys(out)) + '\n\nAll together:\n' + '\n'.join(f'{every.get(i, "-"):>3}  {i}' for i in known) + f'\n\n{len(every)} of {len(known)} are done in these saves.'


def main(args):
    if args and args[0] in ('try', 'look', 'compare'): do, args = args[0], args[1:]
    else: do = 'try'
    if do == 'look' and len(args) == 1:
        steps, kind, what = guess(Path(args[0]).read_bytes()); top = f'Format: {kind}' + (f', after unpacking: {", ".join(map(str, steps))}' if steps else '')
        if kind == 'bytes': return top + '\n' + '\n'.join(f'{i:>7}  {what[i:i + 16].hex(" "):<48} {"".join(chr(c) if 32 <= c < 127 else "." for c in what[i:i + 16])}' for i in range(0, min(len(what), 4096), 16))
        rows = [f'{say_place(k)}: {v!r}'[:200] for k, v in flat(what)] if kind != 'lines' else what
        return '\n'.join([top, *rows[:3000]] + ([f'… and {len(rows) - 3000} more'] if len(rows) > 3000 else []))
    if do == 'compare' and len(args) == 2: rows = changes(*(Path(a).read_bytes() for a in args)); return '\n'.join(rows[:2000] + (['Nothing changed.'] if len(rows) == 1 else []))
    if do != 'try' or len(args) < 2: return HOW
    if len(args) == 2 and Path(args[1]).is_dir(): return try_all(Path(args[0]), Path(args[1]))
    raw = Path(args[0]).read_bytes(); text = slot(raw) if b'<' in raw[:300] else raw
    if not text: return 'There is no save map in that guide. It goes in <script type="application/json" id="play-sync">.'
    try: m = explain(json.loads(text))
    except Bad as why: return f'The dashboard would ignore this map: {why}.'
    except ValueError as error: return f'The map isn’t valid JSON: {error}'
    if len(args) - 1 != len(m['sources']): return f'This map reads {len(m["sources"])} files, so give that many: ' + ', '.join(shown(s) for s in m['sources'])
    items, dates, known = {}, {}, []
    for s, file in zip(m['sources'], args[1:]):
        if s['format'] == 'files': got, when = by_name(s, [(0, 0, Path(file))]), {}
        else:
          try: got, when = read(Path(file).read_bytes(), s)
          except ValueError: return f'{shown(s)} isn’t written the way the map says ({s["format"]}).'
        dates.update(when); known += [i for i in (s['items'] or got) if i not in known]
        for i, v in got.items(): items[i] = max(v, items.get(i, 0))
    if m['links'] is not None: (items, dates), known = apply(m, items, dates), covers(m)
    return '\n'.join([f'{items.get(i, "-"):>3}  {i}' + (f'   {dates[i]}' if i in dates else '') for i in known] + ['', f'{len(items)} of {len(known)} are done in this save.'])


if __name__ == '__main__':
    import sys
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(errors='replace')
    print(main(sys.argv[1:]))
