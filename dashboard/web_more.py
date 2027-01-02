"""Routes for what came with version 8. Each part has its own file; what they need from the dashboard is handed over once, with bind(), so this file
doesn't care how the rest is split up."""
import json, re, threading, time
from datetime import datetime, timezone

import running
import autobackup, barcode, gamescan, gametime, guidecovers, ownlibs, services, sources, watched, wishsync
import artwork as artwork_

NEEDS = ('guides', 'fairplay', 'tick_episodes', 'episodes', 'store_image', 'known_type', 'several', 'VERSION', 'LAUNCHER', 'PROFILE', 'DATA', 'LOCK', 'db', 'setting', 'set_setting', 'item_json', 'clean_attrs', 'fill_later', 'several_filling', 'steam', 'shelf', 'samples', 'importer', 'artwork', 'like', 'fitted', 'private_ids', 'guide_file', 'sharing', 'fill_started', 'steam_filler')
_ready = {}


def bind(names):
    for n in NEEDS: globals()[n] = names[n]
    autobackup.bind(names); autobackup.after[:] = [sources_load]; _ready['yes'] = True


def stored(key, usual):
    try: return json.loads(setting(key) or 'null') or usual
    except ValueError: return usual


def store(key, value): set_setting(key, json.dumps(value, ensure_ascii=False))
def now(): return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


# ---------------------------------------------------------------- several entries in one go, with a way back
def add_games(rows, status, event, more=lambda r: {}):
    """rows: [{title, platform}]. Returns the new ids. Covers and details follow by themselves."""
    added = []
    with LOCK, db() as c:
        c.execute('BEGIN IMMEDIATE'); sample = samples.ids(c); have = {gamescan.plain(r['title']) for r in c.execute("SELECT id,title FROM items WHERE type='games'") if r['id'] not in sample}
        for r in rows:
            title = ' '.join(str(r.get('title') or '').split())[:300]; key = gamescan.plain(title)
            if not title or key in have and not r.get('anyway'): continue
            have.add(key); attrs = {'status': status, 'platform': str(r.get('platform') or '').strip()[:200], **more(r)}
            i = c.execute("INSERT INTO items(type,title,attrs,source_sheet) VALUES('games',?,?,?)", (title, json.dumps({k: v for k, v in fitted('games', clean_attrs(attrs)).items() if v}, ensure_ascii=False), event)).lastrowid
            added.append(i); fill_later(c, i)
        if added:
            left = c.execute('SELECT COUNT(*) FROM to_fill').fetchone()[0]; c.execute("INSERT INTO settings(key,value) VALUES('several_fill',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps({'total': left, 'none': 0}),))
            c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,NULL)', (event,))
    if added: store('more_added', {'at': now(), 'ids': added, 'what': event})
    return added


def take_back():
    """Only what nobody has touched since."""
    last = stored('more_added', {}); gone = 0
    with LOCK, db() as c:
        for i in last.get('ids', []):
            row = c.execute('SELECT attrs,walkthrough_dir,created_at,updated_at FROM items WHERE id=?', (i,)).fetchone()
            if row and not row['walkthrough_dir'] and row['created_at'] == row['updated_at']: c.execute('DELETE FROM items WHERE id=?', (i,)); c.execute('DELETE FROM to_fill WHERE item_id=?', (i,)); gone += 1
        c.execute("DELETE FROM settings WHERE key='more_added'")
    return gone


def games_here():
    with db() as c:
        sample = samples.ids(c); return [{'id': r['id'], 'title': r['title']} for r in c.execute("SELECT id,title FROM items WHERE type='games'") if r['id'] not in sample]


# ---------------------------------------------------------------- games that are on this PC already
def scan_route(self, part, method, q):
    if not self.at_this_pc(): raise ValueError('Do this on the PC your dashboard is installed on. That’s where the games are.')
    kept = stored('game_scan', {'folders': {}, 'no': []})
    if part == '' and method == 'GET': self.result({'there': gamescan.there(), 'folders': kept['folders'], 'consoles': gamescan.CONSOLES, 'last': len(stored('more_added', {}).get('ids', [])) if stored('more_added', {}).get('what') == 'scan' else 0}); return True
    if part == 'folders' and method == 'GET': self.result(gamescan.folders(q.get('at', [''])[0])); return True
    if method != 'POST': return False
    d = self.parse_body(4 * 1024 * 1024)
    if part == 'look':
        what, folder = d.get('what'), str(d.get('folder') or '')[:600]
        if what not in ('gog', 'epic', 'galaxy', 'roms', 'folder'): raise ValueError('Choose what to look for.')
        rows = gamescan.compare(gamescan.scan(what, folder), games_here(), set(kept['no']))
        if what in ('roms', 'folder'): kept['folders'][what] = folder; store('game_scan', kept)
        self.result({'rows': rows}); return True
    if part == 'add':
        rows = [r for r in d.get('rows') or [] if isinstance(r, dict)][:gamescan.MOST]; status = shelf.named(d.get('status') or 'Backlog', PROFILE.get()['statuses'])
        if not status: raise ValueError('Choose a status from the list.')
        no = [x for x in d.get('no') or [] if isinstance(x, str) and len(x) < 300]; yes = {f'{gamescan.plain(r.get("title"))}|{r.get("platform")}' for r in rows}
        kept['no'] = list(dict.fromkeys([*(x for x in kept['no'] if x not in yes), *no]))[-20000:]; store('game_scan', kept); added = add_games(rows, status, 'scan'); self.result({'added': len(added), 'filling': several_filling()}); return True
    if part == 'undo': self.result({'gone': take_back()}); return True
    return False


# ---------------------------------------------------------------- new on Steam since the last look
def steam_new():
    """The Steam games that are new. The first look takes everything as known, so nobody hears about the 400 games they chose not to add."""
    if not steam.ready(): return []
    kept = stored('steam_seen', {}); owned = steam.games()
    if not owned: return []
    if not kept.get('known'): store('steam_seen', {'known': sorted(g['appid'] for g in owned), 'new': []}); return []
    known = set(kept['known']); new = [n for n in kept.get('new', []) if any(g['appid'] == n for g in owned)]; fresh = [g['appid'] for g in owned if g['appid'] not in known]
    if fresh: new = list(dict.fromkeys([*new, *fresh])); store('steam_seen', {**kept, 'known': sorted(known | set(fresh)), 'new': new, 'at': now()})
    return new


def steam_new_rows(self):
    new = set(steam_new())
    if not new: return []
    return [{'appid': g['appid'], 'name': g['name'], 'state': g['state'], 'item': g.get('item')} for g in self.steam_library() if g['appid'] in new and g['state'] != 'linked']


def steam_add(rows, status):
    """Adds new Steam games. One that's here under the same name already is linked instead, and comes off the wishlist."""
    added, linked = [], []
    with LOCK, db() as c:
        c.execute('BEGIN IMMEDIATE'); left = c.execute("SELECT COUNT(*) FROM steam_games WHERE details IN ('steam','facts','wikipedia','redo')").fetchone()[0]
        for g in rows:
            if c.execute('SELECT 1 FROM steam_games WHERE appid=?', (g['appid'],)).fetchone(): continue
            row = c.execute("SELECT id,attrs FROM items WHERE id=? AND type='games'", (g.get('item'),)).fetchone() if g.get('item') and g['state'] == 'match' else None
            if row:
                attrs = json.loads(row['attrs'] or '{}')
                if like(attrs.get('status')) == 'Wishlist': attrs['status'] = status; c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?', (json.dumps(attrs, ensure_ascii=False), row['id']))
                c.execute("INSERT INTO steam_games(item_id,appid,hours) VALUES(?,?,'')", (row['id'], g['appid'])); linked.append(row['id'])
            else:
                i = c.execute("INSERT INTO items(type,title,attrs,source_sheet) VALUES('games',?,?,'Steam')", (g['name'], json.dumps({'status': status, 'platform': 'PC (Steam)'}, ensure_ascii=False))).lastrowid
                c.execute("INSERT INTO steam_games(item_id,appid,hours,details) VALUES(?,?,'','steam')", (i, g['appid'])); added.append(i)
        if added: fill_started(c, left, len(added))
    if added: steam_filler.wake.set()
    kept = stored('steam_seen', {}); store('steam_seen', {**kept, 'new': [n for n in kept.get('new', []) if n not in {g['appid'] for g in rows}]})
    return added, linked


def steam_came(library):
    """After every look at Steam, also with nobody at the page. Only adds by itself when that's switched on, and never one it isn't sure about."""
    new = set(steam_new()); status = setting('steam_new_add') or ''
    if not new or not status or setting('steam_new_off') == '1': return
    rows = [g for g in library() if g['appid'] in new and g['state'] in ('new', 'match')]; added, linked = steam_add(rows, status) if rows else ([], [])
    if added or linked: store('steam_new_added', {'at': now(), 'names': [g['name'] for g in rows][:40], 'many': len(rows), 'ids': added})


def steam_new_route(self, part, method):
    off = setting('steam_new_off') == '1'
    if method == 'GET': self.result({'games': [] if off else steam_new_rows(self), 'off': off, 'by_itself': setting('steam_new_add') or '', 'status': setting('steam_new_status') or 'Backlog', 'added': stored('steam_new_added', None)}); return True
    d = self.parse_body(200000); kept = stored('steam_seen', {})
    if part == 'done': ids = {n for n in d.get('games') or [] if type(n) is int}; store('steam_seen', {**kept, 'new': [n for n in kept.get('new', []) if n not in ids] if ids else []})
    elif part == 'set':
        if 'off' in d: set_setting('steam_new_off', '1' if d['off'] is True else '0')
        if 'by_itself' in d: set_setting('steam_new_add', shelf.named(d['by_itself'], PROFILE.get()['statuses']) or '' if d['by_itself'] else '')
    elif part == 'seen': set_setting('steam_new_added', 'null')
    elif part == 'undo':
        last = stored('steam_new_added', {})
        with LOCK, db() as c:
            for i in last.get('ids', []):
                if c.execute('SELECT 1 FROM items WHERE id=? AND walkthrough_dir IS NULL', (i,)).fetchone(): c.execute('DELETE FROM steam_games WHERE item_id=?', (i,)); c.execute('DELETE FROM items WHERE id=?', (i,))
        set_setting('steam_new_added', 'null')
    elif part == 'add':
        status = shelf.named(d.get('status') or 'Backlog', PROFILE.get()['statuses'])
        if not status: raise ValueError('Choose a status from the list.')
        ids = {n for n in d.get('games') or [] if type(n) is int}; rows = [g for g in self.steam_library() if g['appid'] in ids and g['state'] != 'linked']
        added, linked = steam_add([{**g, 'state': 'new' if g['state'] == 'maybe' else g['state']} for g in rows], status); set_setting('steam_new_status', status); self.result({'added': len(added), 'linked': len(linked), 'filling': self.steam_filling()}); return True
    else: return False
    self.result({'ok': True}); return True


# ---------------------------------------------------------------- the covers in the list of ready-made guides
def guide_cover_route(self, part, method, q):
    n = q.get('n', [''])[0]; guide = next((g for g in sharing.listing() if str(g['n']) == n), None) if method == 'GET' else None
    found = guidecovers.get(DATA, guide, steam) if guide else None
    if not found: self.error('No cover', 404); return True
    self.send_file(found[0], found[1], '', False); return True


# ---------------------------------------------------------------- how long a game takes
def takes_all():
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS game_takes(item_id INTEGER PRIMARY KEY, igdb INTEGER, data TEXT NOT NULL, asked INTEGER NOT NULL)')
        return {str(r['item_id']): {**json.loads(r['data']), 'asked': r['asked']} for r in c.execute('SELECT t.* FROM game_takes t JOIN items i ON i.id=t.item_id')}


def takes_look(item, game=None, fresh=False):
    """One game. A time that's known is kept for a month."""
    takes_all()
    with db() as c:
        row = c.execute("SELECT i.id,i.title,i.attrs,s.appid FROM items i LEFT JOIN steam_games s ON s.item_id=i.id WHERE i.id=? AND i.type='games'", (item,)).fetchone(); old = c.execute('SELECT * FROM game_takes WHERE item_id=?', (item,)).fetchone()
    if not row: raise ValueError('That game is gone.')
    if old and not game and not fresh and time.time() - old['asked'] < gametime.KEEP: return {'takes': json.loads(old['data']), 'kept': True}
    maybe = []
    if not game and old and old['igdb']: game = old['igdb']
    if not game: game, maybe = gametime.find(row['title'], json.loads(row['attrs'] or '{}').get('year', ''), row['appid'])
    data = {**(gametime.times(game) if game else {}), **({'maybe': maybe} if maybe else {})}
    with LOCK, db() as c: c.execute('INSERT OR REPLACE INTO game_takes(item_id,igdb,data,asked) VALUES(?,?,?,?)', (item, game, json.dumps(data), int(time.time())))
    return {'takes': data}


def takes_route(self, part, method, q):
    if part == '' and method == 'GET': self.result({'on': gametime.ready(), 'takes': takes_all()}); return True
    if method != 'POST': return False
    d = self.parse_body(4000)
    if part == 'connect': gametime.connect(d.get('id'), d.get('secret')); self.result({'on': True}); return True
    if part == 'disconnect': gametime.disconnect(); self.result({'on': False}); return True
    if part == 'look' and type(d.get('item')) is int: self.result(takes_look(d['item'], d.get('game') if type(d.get('game')) is int else None, d.get('fresh') is True)); return True
    return False


# ---------------------------------------------------------------- backups that make themselves
def backup_route(self, part, method, q):
    here = self.at_this_pc()
    if part == '' and method == 'GET': self.result(autobackup.state(here)); return True
    if part == 'list' and method == 'GET': self.result({'files': autobackup.listed() if here else []}); return True
    if method != 'POST': return False
    if not here: raise ValueError('Do this on the PC your dashboard is installed on.')
    d = self.parse_body(8000); where, name = d.get('where'), d.get('name')
    if part == 'set':
        more = {}
        if 'folder' in d: more['folder'] = str(autobackup.good_folder(d['folder'])) if d['folder'] else ''; more['made'] = [] if more['folder'] != autobackup.kept()['folder'] else autobackup.kept()['made']
        if d.get('every') in autobackup.EVERY: more['every'] = d['every']
        for k, most in (('days', 30), ('weeks', 26)):
            if type(d.get(k)) is int and 1 <= d[k] <= most: more[k] = d[k]
        if type(d.get('on')) is bool: more['on'] = d['on']
        kept = {**autobackup.kept(), **more}
        if kept['on'] and not kept['folder'] and not kept['web']: raise ValueError('Choose where backups go first.')
        autobackup.keep(**more)
    elif part == 'web': autobackup.web_connect(d.get('url'), d.get('user'), d.get('secret')); autobackup.keep(web=True, on=True, failed=None)
    elif part == 'web-off': autobackup.vault.put('webdav', None); k = autobackup.kept(); autobackup.keep(web=False, made_web=[], on=k['on'] and bool(k['folder']))
    elif part == 'run': self.result({**autobackup.run(True), **autobackup.state(here)}); return True
    elif part == 'choose':
        path = LAUNCHER.ask_file('Choose a backup of this dashboard')
        if not path: self.result({'closed': True}); return True
        autobackup.now_['chosen'] = path; self.result({'name': path.replace('\\', '/').rsplit('/', 1)[-1], **autobackup.look('file', '')}); return True
    elif part == 'look': self.result(autobackup.look(where, name)); return True
    elif part == 'restore': self.result(autobackup.put_back(where, name, VERSION)); return True
    elif part == 'undo': self.result(autobackup.put_back('before', '', VERSION, False)); return True
    else: return False
    self.result(autobackup.state(here)); return True


# ---------------------------------------------------------------- where details and artwork come from
OUR_HOSTS = tuple(artwork_.HOSTS)


def services_load():
    """Everything that knows the services by name hears about the ones somebody added."""
    for k in [k for k in services.ALL if k not in services.OURS]: services.ALL.pop(k); artwork_.NAMES.pop(k, None); ownlibs.SOURCES.pop(k, None); ownlibs.KEYED.pop(k, None)
    artwork_.KEYED = tuple(k for k in artwork_.KEYED if k in services.ALL or k in ('steamgriddb', 'tmdb', 'bgg')); mine = services.mine(); services.ALL.update(mine); artwork_.HOSTS = (*OUR_HOSTS, *(h for s in mine.values() for h in s['pictures']))
    for k, s in mine.items():
        artwork_.NAMES[k] = s['name']; ownlibs.SOURCES[k] = (s['name'], s['about'])
        if s.get('key'): artwork_.KEYED += (k,); ownlibs.KEYED[k] = s['key']['page']


def sources_load(): sources.chosen.clear(); sources.chosen.update(stored('sources', {})); services_load()
def service_card(s): return {'id': s['id'], 'name': s['name'], 'about': s['about'], 'address': s['address'].split('/')[2], 'site': s['site'], 'pictures': s['pictures'], 'key': bool(s.get('key'))}


def sources_route(self, part, method, q):
    if part == '' and method == 'GET': self.result({**sources.state(), 'mine': [service_card(s) for s in services.mine().values()]}); return True
    if method != 'POST': return False
    d = self.parse_body(60000)
    if part in ('read', 'add', 'drop'):
        if not self.at_this_pc(): raise ValueError('Do this on the PC your dashboard is installed on.')
        if part == 'read': self.result(service_card(services.read_mine(str(d.get('file') or '')))); return True
        if part == 'add': services.add_mine(str(d.get('file') or ''))
        else:
            if any(l.get('source') == d.get('id') for l in PROFILE.get()['own']): raise ValueError('One of your libraries uses it. Change that library first.')
            services.drop_mine(d.get('id')); artwork_.remove_key(d['id'])
        services_load()
    elif part == 'set': store('sources', sources.set_order(d.get('kind'), d.get('what'), d.get('names')))
    elif part == 'normal': store('sources', {}); sources_load()
    else: return False
    self.result({**sources.state(), 'mine': [service_card(s) for s in services.mine().values()]}); return True


# ---------------------------------------------------------------- barcodes
def code_table(c): c.execute('CREATE TABLE IF NOT EXISTS barcodes(code TEXT NOT NULL, small TEXT NOT NULL DEFAULT \'\', kind TEXT NOT NULL, item_id INTEGER, hit TEXT NOT NULL, PRIMARY KEY(code,small,kind))')
def own_of(kind): return next((l for l in PROFILE.get()['own'] if l['id'] == kind), None)
def is_comics(lib): return bool(lib) and (lib.get('preset') == 'comics' or 'comic' in (lib['name'] + lib.get('one', '')).lower())


def code_look(kind, text, ask=''):
    """What a code is, in this library: {'code', 'small', 'have': [titles], 'hits': […], 'note', 'by': who said it}."""
    lib = own_of(kind); code, small = barcode.parts(text); source = lib['source'] if lib else ''; comics = is_comics(lib); books = kind == 'books' or source == 'openlibrary' or comics; out = {'code': code, 'small': small, 'have': [], 'hits': [], 'note': '', 'called': '', 'by': ''}
    with LOCK, db() as c:
        code_table(c); rows = c.execute('SELECT b.item_id,b.hit,i.title FROM barcodes b JOIN items i ON i.id=b.item_id WHERE b.code=? AND b.small=? AND b.kind=?', (code, small, kind)).fetchall()   # one you deleted is forgotten too
        for r in rows if not ask else ():
            out['have'].append({'id': r['item_id'], 'title': r['title']}); out['hits'].append({**json.loads(r['hit']), 'title': r['title'], 'known': True})
    if out['hits']: return out
    isbn = code.startswith(('978', '979'))
    if not comics and not isbn and (len(small) == 5 or small and kind == 'books'): out['note'] = 'comic'; return out   # a comic or a magazine: looked up as anything else, it's always something wrong
    if isbn and books: out['hits'] = barcode.isbn(code); out['by'] = 'Open Library'
    elif comics:
        if not small: out['note'] = 'small'; return out
        who = barcode.connected(ask or setting('comics_from') or ''); out['ask'] = [{'id': k, 'name': barcode.COMICS[k]} for k in barcode.signed() if k != who]; out['alone'] = not who
        if who: out['by'] = barcode.COMICS[who]; out['hits'] = barcode.comic(code, small, who)
        if not out['hits']:   # the long half is the same for a whole series, so one that was named before names the rest. A shop's list of products is never asked: it's often something else entirely
            with db() as c: before = [json.loads(r['attrs'] or '{}').get('series') or json.loads(r['hit']).get('attrs', {}).get('series') for r in c.execute('SELECT b.hit,i.attrs FROM barcodes b JOIN items i ON i.id=b.item_id WHERE b.code=? AND b.kind=? ORDER BY b.item_id DESC', (code, kind))]
            series = next(filter(None, before), '')
            if series and barcode.issue_of(small): out['hits'] = [barcode.next_issue(small, series, 'From the same series as one you have')]; out['by'] = 'your own comics'
            elif series: out['series'] = series
    elif source == 'musicbrainz': out['hits'] = barcode.record(code); out['by'] = 'MusicBrainz'
    else:
        name = out['called'] = barcode.called(code); clean = barcode.tidy(name); out['by'] = 'UPCitemdb, a list from shops' if name else ''
        if name and source in services.ALL:
            q = barcode.set_number(name) or clean; key = artwork.key_for(source)
            if services.ALL[source].get('key') and not key: raise ValueError(f'Add your free {services.ALL[source]["name"]} key to this library first.')
            out['hits'] = services.find(services.ALL[source], q, key)[:6]
        elif clean and lib and source not in ('', 'none', 'steamgriddb'): out['hits'] = ownlibs.find(source, clean, artwork.key_for(source), lib.get('one', ''))[:6]
        elif clean and not lib:
            try: out['hits'] = [{'id': h['id'], 'title': h['title'], 'about': h.get('about', ''), 'attrs': {}, 'cover': '', 'thumb': ''} for h in barcode.nearest(name, clean, several.lookup.search(kind, clean))[:5]]
            except ValueError: pass  # the name is something already
        if clean and not out['hits']: out['hits'] = [{'id': '', 'title': clean, 'about': 'The name a shop gave it', 'attrs': {}, 'cover': '', 'thumb': ''}]
    for h in out['hits']: out['have'] += [x for x in code_same(kind, h['title'], lib, h) if x not in out['have']]
    return out


def code_same(kind, title, lib=None, hit=None):
    want = gamescan.plain(title); field = ownlibs.field_for(lib, (services.ALL.get(lib['source']) or {}).get('same') or '') if lib and lib['source'] in services.ALL else ''; number = (hit or {}).get('attrs', {}).get((services.ALL.get((lib or {}).get('source')) or {}).get('same') or '', '')
    with db() as c: return [{'id': r['id'], 'title': r['title']} for r in c.execute('SELECT id,title,attrs FROM items WHERE type=?', (kind,)) if (number and field and str(json.loads(r['attrs'] or '{}').get(field) or '') == number) or not number and gamescan.plain(r['title']) == want][:5]


def code_add(kind, text, hit, status):
    lib = own_of(kind); code, small = barcode.parts(text); title = ' '.join(str(hit.get('title') or '').split())[:300]
    if not title: raise ValueError('Give it a name first.')
    got = {k: str(v)[:300] for k, v in (hit.get('attrs') or {}).items() if isinstance(k, str) and isinstance(v, (str, int, float))} if isinstance(hit.get('attrs'), dict) else {}
    if is_comics(lib) and small and not hit.get('attrs'):   # typed by hand: the small half says which issue
        series = re.sub(r'\s*#\s*[\w./-]+\s*$', '', title); n = (re.search(r'#\s*([\w./-]+)\s*$', title) or [0, barcode.issue_of(small)])[1]; title = f'{series} #{n}' if n else series; got = {'series': series, **({'series_number': n} if n else {})}
    if lib: got = ownlibs.fitted(lib, got)
    cover = None; url = str(hit.get('cover') or '')
    if url and artwork.allowed(url):
        try: raw = artwork.download(url, artwork.MAX_IMAGE, lib['source'] if lib and lib['source'] in artwork.NAMES else 'openlibrary'); mime = 'png' if raw[:4] == b'\x89PNG' else 'webp' if raw[:4] == b'RIFF' else 'jpeg'; cover = store_image(f'data:image/{mime};base64,' + __import__('base64').b64encode(raw).decode())
        except ValueError: cover = None
    with LOCK, db() as c:
        code_table(c); i = c.execute('INSERT INTO items(type,title,attrs,cover,source_sheet) VALUES(?,?,?,?,?)', (kind, title, json.dumps({k: v for k, v in fitted(kind, clean_attrs({**got, 'status': str(status or '')[:40]})).items() if v}, ensure_ascii=False), cover, 'Scanned')).lastrowid
        c.execute('INSERT OR REPLACE INTO barcodes(code,small,kind,item_id,hit) VALUES(?,?,?,?,?)', (code, small, kind, i, json.dumps({'id': str(hit.get('id') or '')[:100], 'title': title, 'about': str(hit.get('about') or '')[:140], 'attrs': got, 'cover': url[:400], 'thumb': str(hit.get('thumb') or '')[:400]}, ensure_ascii=False)))
        c.execute("INSERT INTO audit_log(event,item_id) VALUES('create',?)", (i,))
        if not lib and not cover: fill_later(c, i)
        row = c.execute('SELECT * FROM items WHERE id=?', (i,)).fetchone(); titles = [r['title'] for r in c.execute('SELECT title FROM items WHERE type=?', (kind,))] if is_comics(lib) else []
    return {'item': item_json(row), 'run': barcode.run_of(titles, title) if titles else ''}


def code_state(): return {'with': barcode.connected(setting('comics_from') or ''), 'signed': [{'id': k, 'name': barcode.COMICS[k]} for k in barcode.signed()], 'comics': [l['id'] for l in PROFILE.get()['own'] if is_comics(l)]}


def code_route(self, part, method, q):
    if part == '' and method == 'GET': self.result(code_state()); return True
    if method != 'POST': return False
    d = self.parse_body(20000); kind = d.get('kind'); who = d.get('who') if d.get('who') in barcode.COMICS else ''
    if part == 'metron': barcode.metron_connect(d.get('user'), d.get('secret')); set_setting('comics_from', 'metron'); self.result(code_state()); return True
    if part == 'versedb': barcode.versedb_connect(d.get('token')); set_setting('comics_from', 'versedb'); self.result(code_state()); return True
    if part == 'comics-off' and who: barcode.vault.put(who, None); self.result(code_state()); return True
    if part == 'comics-from' and who: set_setting('comics_from', who); self.result(code_state()); return True
    if not known_type(kind): raise ValueError('Choose a library first.')
    if part == 'look': self.result(code_look(kind, d.get('code'), who)); return True
    if part == 'forget':
        code, small = barcode.parts(d.get('code'))
        with LOCK, db() as c: code_table(c); c.execute('DELETE FROM barcodes WHERE kind=? AND code=?' + ('' if is_comics(own_of(kind)) else ' AND small=?'), (kind, code) if is_comics(own_of(kind)) else (kind, code, small))   # of a comic, what it said about the series goes too
        self.result({'ok': True}); return True
    if part == 'add' and isinstance(d.get('hit'), dict): self.result(code_add(kind, d.get('code'), d['hit'], d.get('status'))); return True
    return False


# ---------------------------------------------------------------- watched elsewhere: "Was this you?"
WATCH = threading.Lock()
def watch_table(c): c.execute("CREATE TABLE IF NOT EXISTS watched_elsewhere(same TEXT PRIMARY KEY, grp TEXT NOT NULL, data TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'ask', at INTEGER NOT NULL)")
def watch_set(): return {'auto': False, 'always': [], 'never': [], 'since': {}, 'told': {}, **stored('watched', {})}


def watch_sync(only=None):
    """Ask every connected service what's new. What was answered before is never asked again."""
    with WATCH:
        s = watch_set(); new = 0
        for name in watched.NAMES:
            if only and name != only or not watched.connected(name): continue
            try: rows = watched.SEEN[name](s['since'].get(name, ''))
            except watched.Away as e: s['told'][name] = {'at': int(time.time()), 'why': '', 'away': str(e)}; continue
            except ValueError as e: s['told'][name] = {'at': int(time.time()), 'why': str(e)}; continue
            s['told'][name] = {'at': int(time.time()), 'why': ''}
            with LOCK, db() as c:
                watch_table(c)
                for x in rows:
                    g = watched.show_key(x); state = 'no' if g in s['never'] else 'yes' if s['auto'] or g in s['always'] else 'ask'
                    new += c.execute('INSERT OR IGNORE INTO watched_elsewhere(same,grp,data,state,at) VALUES(?,?,?,?,?)', (watched.same_thing(x), g, json.dumps({**x, 'from': name}, ensure_ascii=False), state, int(time.time()))).rowcount
        store('watched', s); watch_put(); return new


def watch_item(c, kind, title, year, season):
    """The entry this belongs to: that season when somebody keeps seasons apart, or the whole show."""
    want, whole_, sample = gamescan.plain(title), None, samples.ids(c)
    for r in c.execute('SELECT * FROM items WHERE type=?', (kind,)):
        if r['id'] in sample or gamescan.plain(r['title']) != want: continue
        a = json.loads(r['attrs'] or '{}'); number = str(a.get('series_number') or '') if kind == 'shows' else ''
        if kind == 'movies':
            if year and str(a.get('year') or '')[:4].isdigit() and abs(int(str(a['year'])[:4]) - int(year)) > 1: continue
            return r
        if number.isdigit() and season is not None and int(number) == season: return r
        if not number: whole_ = r
    return whole_


def watch_put():
    """What got a yes goes in. It never unticks, and never takes the place of a date or a rating that's there."""
    with db() as c: watch_table(c); rows = [(r['same'], json.loads(r['data'])) for r in c.execute("SELECT same,data FROM watched_elsewhere WHERE state IN ('yes','wait') ORDER BY at")]
    for same, x in sorted(rows, key=lambda r: (r[1]['date'], r[1]['season'] or 0, r[1]['number'] or 0)):
        tick, done = None, 'done'
        with LOCK, db() as c:
            r = watch_item(c, 'movies' if x['kind'] == 'movie' else 'shows', x['title'], x['year'], x['season'])
            if x['kind'] == 'movie':
                a = json.loads(r['attrs'] or '{}') if r else {'year': str(x['year'] or '')}
                if shelf.base(a.get('status')) != 'Completed': a['status'] = 'Completed'; a['completed_date'] = a.get('completed_date') or x['date']; a = {k: v for k, v in a.items() if v}
                else: a = None
                if r and a: c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?', (json.dumps(fitted('movies', clean_attrs(a)), ensure_ascii=False), r['id']))
                elif not r: fill_later(c, c.execute("INSERT INTO items(type,title,attrs,source_sheet) VALUES('movies',?,?,?)", (x['title'], json.dumps(fitted('movies', clean_attrs(a)), ensure_ascii=False), watched.NAMES[x['from']])).lastrowid)
            else:
                if not r: i = c.execute("INSERT INTO items(type,title,attrs,source_sheet) VALUES('shows',?,?,?)", (x['title'], json.dumps(fitted('shows', clean_attrs({'status': 'In-Progress', **({'start_date': x['date']} if x['date'] else {})})), ensure_ascii=False), watched.NAMES[x['from']])).lastrowid; fill_later(c, i); done = 'wait'
                elif not r['walkthrough_dir']: done = 'wait'   # ticked as soon as it has an episode guide
                else:
                    try: data = episodes.read(guide_file(r).read_bytes())
                    except OSError: data = None
                    hit = next((e for e in (data or {}).get('episodes', []) if e['s'] == x['season'] and e['n'] == x['number']), None); tick = (r['id'], hit['id']) if hit and hit['id'] not in episodes.ticks(data, json.loads(r['guide_state'] or '{}')) else None
        if tick:
            try: tick_episodes(*tick)
            except ValueError: done = 'wait'
        with LOCK, db() as c: c.execute('UPDATE watched_elsewhere SET state=? WHERE same=?', (done, same))


def watch_list():
    """What waits for an answer, a film or a show at a time, the newest first."""
    groups = {}
    with db() as c:
        watch_table(c); waits = {}
        for r in c.execute("SELECT grp,data FROM watched_elsewhere WHERE state='wait'"): waits.setdefault(json.loads(r['data'])['title'], 0); waits[json.loads(r['data'])['title']] += 1
        for r in c.execute("SELECT grp,data,state FROM watched_elsewhere WHERE state IN ('ask','later')"):
            x = json.loads(r['data']); g = groups.setdefault(r['grp'], {'id': r['grp'], 'kind': x['kind'], 'title': x['title'], 'year': x['year'], 'from': watched.NAMES.get(x['from'], ''), 'rows': [], 'later': True, 'date': ''})
            g['rows'].append({k: x[k] for k in ('season', 'number', 'name', 'date')}); g['later'] = g['later'] and r['state'] == 'later'; g['date'] = max(g['date'], x['date'])
        for g in groups.values(): g['rows'].sort(key=lambda x: (x['season'] or 0, x['number'] or 0)); g['have'] = bool(watch_item(c, 'movies' if g['kind'] == 'movie' else 'shows', g['title'], g['year'], g['rows'][0]['season']))
    s = watch_set()
    return {'groups': sorted(groups.values(), key=lambda g: g['date'], reverse=True)[:300], 'waits': [{'title': t, 'n': n} for t, n in waits.items()][:50], 'auto': s['auto'], 'never': len(s['never']), 'always': len(s['always']),
            'services': {n: {'on': watched.connected(n), 'told': s['told'].get(n), 'since': s['since'].get(n, ''), 'name': ' on '.join(filter(None, (k.get('name'), k.get('server')))) if (k := barcode.vault.get(n)) else ''} for n in watched.NAMES}}


def watch_answer(d):
    what = d.get('answer'); s = watch_set(); ids = [i for i in d.get('ids') or [] if isinstance(i, str)][:2000]
    if what not in ('yes', 'no', 'later', 'always', 'never') or not ids: raise ValueError('Choose an answer.')
    if what in ('always', 'never'): s[what] = list(dict.fromkeys([*s[what], *ids]))[-3000:]; other = 'never' if what == 'always' else 'always'; s[other] = [i for i in s[other] if i not in ids]; store('watched', s)
    with LOCK, db() as c: watch_table(c); c.executemany("UPDATE watched_elsewhere SET state=? WHERE grp=? AND state IN ('ask','later')", [({'always': 'yes', 'never': 'no'}.get(what, what), i) for i in ids])
    if what in ('yes', 'always'): watch_put()


def watch_route(self, part, method, q):
    if part == '' and method == 'GET': self.result(watch_list()); return True
    if method != 'POST': return False
    d = self.parse_body(200000); name = d.get('service')
    if part == 'answer': watch_answer(d)
    elif part == 'look': self.result({'new': watch_sync(), **watch_list()}); return True
    elif part == 'auto': store('watched', {**watch_set(), 'auto': d.get('on') is True})
    elif name not in watched.NAMES: raise ValueError('Unknown service')
    elif part == 'start': self.result(watched.jelly_start(d.get('url'), autobackup.home_address) if name == 'jellyfin' else watched.trakt_start(d.get('id'), d.get('secret'))); return True
    elif part == 'ready':
        if not watched.READY[name](): self.result({'on': False}); return True
        s = watch_set(); s['since'][name] = '' if d.get('all') is True else datetime.now().strftime('%Y-%m-%d'); s['told'].pop(name, None); store('watched', s); threading.Thread(target=watch_sync, args=(name,), daemon=True).start()
    elif part == 'off': watched.waiting.pop(name, None); barcode.vault.put(name, None)
    else: return False
    self.result(watch_list()); return True


def watch_loop():
    time.sleep(90)
    while True:
        try:
            if any(map(watched.connected, watched.NAMES)): watch_sync()
        except Exception as e: print('Looking for what was watched went wrong:', repr(e))
        time.sleep(1800)


# ---------------------------------------------------------------- a friend makes your guide
def favour_route(self, part, method, q):
    F = running.FAVOURS
    if not PROFILE.on('friends') or not F: raise ValueError('Friends are switched off in Settings.')
    if method == 'GET':
        if part == '': self.result(F.page()); return True
        i = q.get('id', [''])[0]; d = F.data(); side = 'theirs' if part == 'pack' and i in d['theirs'] else 'mine'; x = d[side].get(i) if part in ('pack', 'guide') else None
        if not x: self.error('That isn’t there any more.', 404); return True
        try: raw = F.file(part, i).read_bytes()
        except OSError: self.error('That hasn’t arrived yet. It comes when both PCs are on.', 404); return True
        name = re.sub(r'[^\w \-]', '', x['game']).strip() or 'Guide'; self.send_file(raw, 'application/zip' if part == 'pack' else 'application/octet-stream', f'{name} - pack for your AI.zip' if part == 'pack' else re.sub(r'\W+', '-', name.lower()).strip('-') + '-tracker.html'); return True
    if method != 'POST': return False
    d = self.parse_body(20 * 1024 * 1024); i = str(d.get('id') or ''); side = 'mine' if d.get('side') == 'mine' else 'theirs'
    if part == 'ask':
        raw = __import__('base64').b64decode(str(d.get('pack') or ''), validate=True); title = guides.one_line(d.get('game'), 150)
        if d.get('save') is True: fairplay.check(title, 0, [])
        F.ask(str(d.get('friend') or ''), title, d.get('platform'), d.get('note'), d.get('message'), raw, d.get('save') is True)
    elif part == 'answer': F.answer(i, d.get('yes') is True)
    elif part == 'give': F.give(i, __import__('base64').b64decode(str(d.get('file') or ''), validate=True))
    elif part == 'again': F.again(i, d.get('note'))
    elif part == 'got': F.change('mine', i, state='got')
    elif part == 'drop': F.drop(side, i)
    elif part == 'set':
        k = F.data()
        if type(d.get('off')) is bool: k['off'] = d['off']
        if isinstance(d.get('block'), str): k['blocked'] = [b for b in k['blocked'] if b != d['block']] + ([d['block']] if d.get('on') is True else [])
        F.save_('favours', k); [F.heard(f['id']) for f in running.PEERS.friends()]
    elif part == 'look':
        for f in running.PEERS.friends():
            if f.get('url'):
                try: running.PEERS.sync(f['id']); F.carry(f['id'])
                except (ValueError, running.PEERS.Error): pass
    else: return False
    self.result(F.page()); return True


# ---------------------------------------------------------------- Your Wishlist, the same list
WISH, wish_now = threading.Lock(), {'key': '', 'games': {}, 'there': False}


def wish_key():
    """A fresh key at every start. Only a program of the same person on this PC can read it."""
    import os, secrets
    file = DATA / 'wishlist.key'; key = secrets.token_hex(32)
    try:
        file.unlink(missing_ok=True); handle = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, 'w') as f: f.write(key)
        wish_now['key'] = key
    except OSError as e: print('Your Wishlist can’t be reached from here:', repr(e))


def wish_kept(): return {'on': False, 'off': False, 'pairs': {}, 'apart_wish': [], 'apart_mine': [], **stored('wishsync', {})}
def wish_port(): return PROFILE.get()['ports'].get('gamevault') if 'games' in PROFILE.get()['libraries'] else None


def wish_mine():
    with db() as c:
        sample = samples.ids(c); steam_ = {r['item_id']: r['appid'] for r in c.execute('SELECT item_id,appid FROM steam_games WHERE item_id IS NOT NULL')}
        return [{'id': r['id'], 'title': r['title'], 'appid': steam_.get(r['id']), 'waits': shelf.base(json.loads(r['attrs'] or '{}').get('status')) == 'Wishlist'} for r in c.execute("SELECT id,title,attrs FROM items WHERE type='games'") if r['id'] not in sample]


def wish_sync(do=True):
    """Look at both, and make them the same. do False: only what would happen."""
    with WISH:
        port, kept = wish_port(), wish_kept(); said = port and wishsync.talk(port, wish_now['key']); wish_now['there'] = bool(said and said.get('ready'))
        if not wish_now['there']: return None
        p = wishsync.plan(said['games'], wish_mine(), kept)
        if do and kept['on']:
            if p['add_here']:
                with LOCK, db() as c:
                    for g in p['add_here']: i = c.execute("INSERT INTO items(type,title,attrs,source_sheet) VALUES('games',?,?,'Your Wishlist')", (g['title'][:300], json.dumps({'status': 'Wishlist'}))).lastrowid; fill_later(c, i); p['pairs'][g['id']] = i
            if p['add_there'] or p['got']:
                back = wishsync.talk(port, wish_now['key'], {'add': [{'title': m['title'], 'app_id': m['appid']} for m in p['add_there']], 'remove': p['got']})
                if back:
                    said = back; ids = {a['title']: a['id'] for a in back.get('added', [])}
                    for m in p['add_there']:
                        if m['title'].strip()[:240] in ids: p['pairs'][ids[m['title'].strip()[:240]]] = m['id']
                else: p['pairs'].update({w: kept['pairs'][w] for w in p['got'] if w in kept['pairs']})
            for a in p['ask']: p['pairs'].setdefault(a['wish'], a['mine'])   # remembered until it's answered
            store('wishsync', {**kept, **{k: p[k] for k in ('pairs', 'apart_wish', 'apart_mine')}})
        by = {g['id']: g for g in said['games']}; wish_now['games'] = {str(m): {k: by[w].get(k) for k in ('price', 'was', 'cut', 'deal', 'score')} for w, m in p['pairs'].items() if w in by}
        return p


def wish_state():
    kept = wish_kept(); return {'can': bool(wish_port()), 'port': wish_port() or 0, 'there': wish_now['there'], 'on': kept['on'], 'off': kept['off'], 'games': wish_now['games'] if kept['on'] else {}}


def wish_route(self, part, method, q):
    if part == '' and method == 'GET':
        if wish_port() and not wish_now['there']: wish_sync(False)
        self.result(wish_state()); return True
    if part == 'plan' and method == 'GET':
        p = wish_sync(False)
        if p is None: raise ValueError('Your Wishlist isn’t running, or has no password yet. Open it once, then try again.')
        self.result({'here': [g['title'] for g in p['add_here']], 'there': [m['title'] for m in p['add_there']], 'same': len(p['pairs']), 'ask': p['ask']}); return True
    if method != 'POST': return False
    d = self.parse_body(8000); kept = wish_kept()
    if part == 'on': store('wishsync', {**kept, 'on': True, 'off': False}); p = wish_sync(); self.result({**wish_state(), 'ask': (p or {}).get('ask', [])}); return True
    if part == 'off': store('wishsync', {**kept, 'on': False, 'off': True}); self.result(wish_state()); return True
    if part == 'look': p = wish_sync(); self.result({**wish_state(), 'ask': (p or {}).get('ask', []), 'changed': bool(p and (p['add_here'] or p['got']))}); return True
    if part == 'answer':
        w = str(d.get('wish') or ''); m = kept['pairs'].get(w); both = d.get('both') is True
        if m is None: raise ValueError('That was answered already.')
        kept['pairs'].pop(w)
        if d.get('side') == 'wish':
            if both: wishsync.talk(wish_port(), wish_now['key'], {'remove': [w]})
            else: kept['apart_wish'].append(w)
        elif both:
            with LOCK, db() as c: c.execute("DELETE FROM items WHERE id=? AND type='games' AND walkthrough_dir IS NULL", (m,))
        else: kept['apart_mine'].append(m)
        store('wishsync', kept); p = wish_sync(); self.result({**wish_state(), 'ask': (p or {}).get('ask', [])}); return True
    return False


def wish_loop():
    time.sleep(40)
    while True:
        try:
            if wish_port() and wish_kept()['on']: wish_sync()
        except Exception as e: print('The two wishlists could not be kept the same:', repr(e))
        time.sleep(300)


PARTS = {'wish': wish_route, 'favour': favour_route, 'watched': watch_route, 'code': code_route, 'sources': sources_route, 'backup': backup_route, 'scan': scan_route, 'takes': takes_route, 'cover': guide_cover_route}


class MoreRoutes:
    def more_routes(self, p, method, q):
        """True when one of these dealt with it. Signed in and checked before we get here."""
        m = re.fullmatch(r'/api/more/([a-z]+)(?:/([a-z-]+))?', p)
        if not m or not _ready: return False
        part, rest = m.group(1), m.group(2) or ''
        if part == 'steam': return steam_new_route(self, rest, method)
        return PARTS[part](self, rest, method, q) if part in PARTS else False
