#!/usr/bin/env python3
"""Your Media Dashboard · private, self-contained local web app.
Run: python app.py    Then open http://127.0.0.1:8790
Uses only the Python standard library. First run asks you to create a password.
"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote
from datetime import datetime, timezone, timedelta
import sys, ipaddress
import math, base64, hashlib, hmac, io, json, mimetypes, os, re, secrets, sqlite3, threading, time, zipfile, tempfile, shutil, html

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))  # the embeddable Python on Windows does not add this by itself
from peers import Peers, PeerError, MAX_GUIDE, PREFIX as PEER_PREFIX
from suite import Profile
import addguide, again, artwork, bulk, banner, clubs, covers, episodes, guideicons, guidein, guides, icons, importer, layout, lookup, noai,packs, ownlibs, services, playsync, releases, retro, rooms, samples, savekit, learn, gamemap, mapping, remake, whereabouts, fairplay, undo, several, sharing, shelf, steam, theme, together, updates, voices
import phone as phone_link
from launcher import Launcher, open_manager
VERSION='7.0.0'
# Personal data lives outside the program folder so updates never touch it.
DATA=Path(os.environ.get('MEDIA_DATA') or BASE/'data').resolve()
DB=DATA/'media.sqlite3'; STATIC=BASE/'static'; MEDIA=DATA/'assets'; WALKS=DATA/'walkthroughs'
PAGE_FILES=frozenset(re.findall(r'(?:src|href)="(/static/[\w-]+\.(?:js|css))[?"]',(STATIC/'index.html').read_text(encoding='utf-8')))  # what the sign-in page loads: the only files that anyone gets before signing in
HOST=os.environ.get('MEDIA_HOST','127.0.0.1'); PORT=int(os.environ.get('MEDIA_PORT','8790')); PEER_PORT=int(os.environ.get('MEDIA_PEER_PORT','8791'))
guides.HOME=f'http://127.0.0.1:{PORT}'
artwork.ART_CONFIG=DATA/'art-config.json';steam.FILE=DATA/'steam.json';playsync.NEW_GAME=learn.arrived;playsync.FILE=DATA/'play-sync.json';learn.FOLDER=DATA/'play-learn';services.KEEP=DATA/'services';gamemap.FOLDER=DATA/'play-maps';whereabouts.FILE=DATA/'save-places.gz';fairplay.FILE=DATA/'anticheat.json';undo.FOLDER=DATA/'play-undo';retro.FILE=DATA/'retro.json';retro.CACHE=DATA/'retro-lists.json'  # none of them is ever part of a backup
PROFILE=Profile(DATA,STATIC/'icons')
artwork.own_of=lambda kind:own_lib(kind) if ownlibs.ID.fullmatch(str(kind)) else None
artwork.shape_of=lambda kind:covers.nearest(PROFILE.get()['covers'],kind)  # so a search on SteamGridDB asks for the size that is shown
LAUNCHER=Launcher(DATA)
IMPORTS={}  # spreadsheets being looked at, before anything is saved
COOKIE_NAME=f'media_session_{PORT}'
SESSION_LIFE=60*60*24*30
MAX_BODY=22*1024*1024
WALK_EXT={'.html','.htm','.css','.js','.json','.jpg','.jpeg','.png','.gif','.webp','.svg','.ico','.woff','.woff2','.ttf','.txt','.map','.pdf','.mp4','.webm'}
ATTEMPTS={}
ALLOWED_TYPES={'games','books','movies','shows'}
def own_lib(kind):
 """A library somebody made themselves (experimental; see ownlibs.py), or None."""
 return next((l for l in PROFILE.get()['own'] if l['id']==kind),None)
def known_type(kind):return kind in ALLOWED_TYPES or bool(isinstance(kind,str) and own_lib(kind))
LOCK=threading.Lock()
def utcnow():return datetime.now(timezone.utc).replace(tzinfo=None)

def db():
 c=sqlite3.connect(DB,timeout=25)
 c.row_factory=sqlite3.Row
 c.execute('PRAGMA busy_timeout=25000')
 c.execute('PRAGMA foreign_keys=ON')
 return c

def initialize():
 for folder in (DATA,MEDIA,WALKS):folder.mkdir(parents=True,exist_ok=True)
 with db() as c:
  c.execute('''CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT NOT NULL, title TEXT NOT NULL,
    attrs TEXT NOT NULL DEFAULT '{}', cover TEXT, source_sheet TEXT, source_row INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    hero TEXT, walkthrough_dir TEXT, walkthrough_entry TEXT, guide_state TEXT, guide_progress TEXT)''')
  c.execute('CREATE INDEX IF NOT EXISTS idx_items_type ON items(type)')
  c.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS sessions (sid_hash TEXT PRIMARY KEY, csrf TEXT NOT NULL, expires INTEGER NOT NULL)')
  c.execute('CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT NOT NULL, item_id INTEGER, recorded_at TEXT DEFAULT CURRENT_TIMESTAMP)')
  cols={r[1] for r in c.execute('PRAGMA table_info(items)')}
  if 'hero' not in cols: c.execute('ALTER TABLE items ADD COLUMN hero TEXT')
  if 'walkthrough_dir' not in cols: c.execute('ALTER TABLE items ADD COLUMN walkthrough_dir TEXT')
  if 'walkthrough_entry' not in cols: c.execute('ALTER TABLE items ADD COLUMN walkthrough_entry TEXT')
  if 'guide_state' not in cols: c.execute('ALTER TABLE items ADD COLUMN guide_state TEXT')
  if 'guide_progress' not in cols: c.execute('ALTER TABLE items ADD COLUMN guide_progress TEXT')
  # Earned checklist items, recorded as real server timestamps only after tracking begins.
  # Initial imports of already-ticked objectives deliberately have NULL timestamps.
  c.execute('''CREATE TABLE IF NOT EXISTS achievement_unlocks (
    item_id INTEGER NOT NULL, objective_id TEXT NOT NULL, title TEXT NOT NULL,
    points INTEGER NOT NULL, earned_at TEXT, checked INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY(item_id, objective_id), FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE
  )''')
  c.execute('''CREATE TABLE IF NOT EXISTS achievement_tracking (
    item_id INTEGER PRIMARY KEY, initialized_at TEXT NOT NULL,
    FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE
  )''')
  c.execute('CREATE INDEX IF NOT EXISTS idx_achievement_unlocks_date ON achievement_unlocks(earned_at)')
  # Steam, for people who connect it. hours: what Steam filled in, so a number someone typed is never replaced. details: still to be looked up.
  c.execute('''CREATE TABLE IF NOT EXISTS steam_games (
    item_id INTEGER PRIMARY KEY, appid INTEGER NOT NULL UNIQUE, hours TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '',
    FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE
  )''')
  addguide.table(c)
  c.execute('CREATE TABLE IF NOT EXISTS to_fill (item_id INTEGER PRIMARY KEY, found TEXT NOT NULL, season INTEGER)')  # added together, cover and details still to come
  c.execute('CREATE TABLE IF NOT EXISTS releases (item_id INTEGER PRIMARY KEY, looked_for TEXT NOT NULL, checked INTEGER NOT NULL, events TEXT NOT NULL)')  # when things come out, for the calendar
  c.execute('CREATE TABLE IF NOT EXISTS episode_ticks (rev INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER NOT NULL, episode TEXT NOT NULL, ticked INTEGER NOT NULL)')  # ticked outside the guide itself
  c.execute('CREATE TABLE IF NOT EXISTS guide_queue (item_id INTEGER PRIMARY KEY, appid INTEGER NOT NULL, state TEXT NOT NULL, note TEXT NOT NULL DEFAULT \'\', folder TEXT, FOREIGN KEY(item_id) REFERENCES items(id) ON DELETE CASCADE)')  # guides for many Steam games at once
  c.execute('CREATE TABLE IF NOT EXISTS steam_unlocks (appid INTEGER NOT NULL, api TEXT NOT NULL, at INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(appid,api))')
  again.table(c);together.table(c)
  tidy_entries(c);waiting_lists(c)
  own=PROFILE.get()['own'];found=ownlibs.found_again(own,[(r[0],[k for k,v in json.loads(r[1] or '{}').items() if v]) for r in c.execute("SELECT type,attrs FROM items WHERE type LIKE 'own-%'")])
  if len(found)>len(own):PROFILE.save({'own':found})
  if not c.execute("SELECT 1 FROM settings WHERE key='walkthrough_key'").fetchone(): c.execute("INSERT INTO settings(key,value) VALUES('walkthrough_key',?)",(secrets.token_hex(32),))

def note_version():
 """Which version this person last read about, so what is new can be shown once after an update."""
 if not setting('seen_version'):set_setting('seen_version','2.1.0' if setting('password') else VERSION)

def first_samples():
 """A brand-new dashboard starts with a few sample entries. One that has ever been used never gets them by itself."""
 with db() as c:
  if c.execute("SELECT 1 FROM settings WHERE key IN ('password','samples_done')").fetchone() or c.execute('SELECT 1 FROM items').fetchone():return
  if os.environ.get('MEDIA_SAMPLES')!='0':samples.add(c,WALKS,MEDIA,PROFILE.on('achievements'))
  c.execute("INSERT INTO settings(key,value) VALUES('samples_done','1')")

def tidy_entries(c):
 """Once, for version 1.2: fields that said the same thing twice are joined, so nothing written is lost."""
 if c.execute("SELECT 1 FROM settings WHERE key='tidied_12'").fetchone():return
 for row in c.execute('SELECT id,type,attrs FROM items').fetchall():
  attrs=json.loads(row['attrs'] or '{}');before=dict(attrs)
  if row['type']=='games':
   comment=str(attrs.pop('comments','') or '').strip();note=str(attrs.get('notes') or '').strip()
   if comment and comment not in note:attrs['notes']='\n\n'.join(filter(None,[note,comment]))
   guide=str(attrs.pop('walkthrough_url','') or '').strip()
   if guide and guide not in str(attrs.get('links') or ''):attrs['links']='\n'.join(filter(None,['Walkthrough | '+guide,str(attrs.get('links') or '').strip()]))
  stars=re.fullmatch(r'([0-5](?:\.\d)?) / 5',str(attrs.get('rating') or ''))
  if stars:attrs['rating']=stars.group(1)
  if attrs!=before:c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),row['id']))
 c.execute("INSERT INTO settings(key,value) VALUES('tidied_12','1')")

def waiting_lists(c):
 """Once, for version 3: Wishlist becomes Watchlist for films and shows, and Reading List for books. And the guides learn which episode is next by name."""
 if c.execute("SELECT 1 FROM settings WHERE key='waiting_30'").fetchone():return
 for row in c.execute("SELECT id,type,attrs FROM items WHERE type IN ('books','movies','shows')").fetchall():
  attrs=json.loads(row['attrs'] or '{}');status=shelf.fit(attrs.get('status'),row['type'])
  if status!=attrs.get('status'):attrs['status']=status;c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),row['id']))
 for row in c.execute("SELECT * FROM items WHERE type='shows' AND walkthrough_dir IS NOT NULL").fetchall():with_episodes(c,row)
 c.execute("INSERT INTO settings(key,value) VALUES('waiting_30','1')")

def fitted(kind,attrs):
 """The fields of an entry, with the waiting list called what it is called in its library."""
 return {**attrs,'status':shelf.fit(attrs['status'],kind)} if attrs.get('status') else attrs

def setting(name):
 with db() as c:
  r=c.execute('SELECT value FROM settings WHERE key=?',(name,)).fetchone()
  return r['value'] if r else None

def set_setting(name,value):
 with db() as c:c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(name,str(value)))

def pw_hash(password,salt=None):
 salt=salt or secrets.token_bytes(16)
 h=hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,480000)
 return salt.hex()+':'+h.hex()

def pw_ok(password,encoded):
 try:
  salt,dig=encoded.split(':',1)
  return hmac.compare_digest(pw_hash(password,bytes.fromhex(salt)).split(':',1)[1],dig)
 except (ValueError,TypeError):return False

def extract_cookies(header):
 """Parse only our opaque session cookie; ignore unrelated malformed cookies.

 Browsers and Cloudflare may send other cookies with values that SimpleCookie
 rejects, making it discard the entire Cookie header. A stale domain-scoped
 duplicate of our cookie is also possible, so check all candidate values.
 """
 if not isinstance(header,str) or len(header)>32000:return []
 values=[]
 for segment in header.split(';'):
  key,sep,value=segment.strip().partition('=')
  if sep and key==COOKIE_NAME:
   value=value.strip().strip('"')
   if re.fullmatch(r'[a-f0-9]{64}',value) and value not in values:
    values.append(value)
    if len(values)>=8:break
 return values

_kinds={}
def achievement_kind(row):
 """Where a game's achievements come from: 'steam', 'retro', 'custom' (its guide's own), or '' for none."""
 if row['type']!='games' or not row['walkthrough_dir'] or not row['walkthrough_entry']:return ''
 file=guide_file(row)
 linked=steam.guide_map(file)
 if linked:return 'steam' if linked['appid']>0 else 'retro'
 try:
  if (json.loads(row['guide_progress'] or '{}').get('gamerscore') or {}).get('total',0)>0:return 'custom'
 except (ValueError,AttributeError,TypeError):pass
 try:
  stamp=(file.stat().st_mtime_ns,file.stat().st_size)
  if _kinds.get(str(file),(None,))[0]!=stamp:_kinds[str(file)]=(stamp,'custom' if re.search(rb'-ach-\d',file.read_bytes()) else '')  # the ids every guide type gives its achievements
  return _kinds[str(file)][1]
 except (OSError,AttributeError):return ''

def item_json(row):
 return {'id':row['id'],'type':row['type'],'title':row['title'],'attrs':json.loads(row['attrs'] or '{}'),
         'cover':row['cover'],'hero':row['hero'],'source_sheet':row['source_sheet'],'source_row':row['source_row'],
         'created_at':row['created_at'],'updated_at':row['updated_at'],
         'walkthrough_file':bool(row['walkthrough_dir'] and row['walkthrough_entry']),'achievement_kind':achievement_kind(row),
         'guide_progress':json.loads(row['guide_progress']) if row['guide_progress'] else None}

def own_items(kind):
 with db() as c:return [item_json(r) for r in c.execute('SELECT * FROM items WHERE type=? ORDER BY id',(kind,)).fetchall()]

def read_items():
 with db() as c: return [item_json(r) for r in c.execute("SELECT * FROM items WHERE type IN ('games','books','movies','shows') ORDER BY id").fetchall()]

def validate_book_percent(typ,attrs):
 if typ!='books':return
 value=attrs.get('progress_percent','')
 if value is None or str(value).strip()=='':return
 value=str(value).strip()
 if not re.fullmatch(r'(100|[1-9]?\d)',value):
  raise ValueError('Reading progress must be a whole percentage between 0 and 100')

def clean_attrs(attrs):
 if not isinstance(attrs,dict):raise ValueError('Entry fields must be an object')
 if len(attrs)>90:raise ValueError('Too many fields')
 output={}
 for k,v in attrs.items():
  if not isinstance(k,str) or len(k)>70 or not re.fullmatch('[A-Za-z_][A-Za-z_0-9]*',k):continue
  if k.startswith('_'):continue
  if isinstance(v,(str,int,float,bool)) or v is None:
   output[k]=str(v)[:8000] if v is not None else ''
 return output

def store_image(data_url):
 if not data_url:return None
 if not isinstance(data_url,str) or len(data_url)>9*1024*1024:raise ValueError('Image is too large')
 m=re.match(r'^data:image/(jpeg|png|webp|gif);base64,',data_url)
 if not m:raise ValueError('Please upload a JPG, PNG, GIF or WebP image')
 try:raw=base64.b64decode(data_url[m.end():],validate=True)
 except:raise ValueError('Invalid image data')
 if len(raw)>6*1024*1024:raise ValueError('Image must be less than 6 MB')
 ext={'jpeg':'jpg','png':'png','webp':'webp','gif':'gif'}[m.group(1)]
 signatures={'jpg':lambda x:x.startswith(b'\xff\xd8\xff'),'png':lambda x:x.startswith(b'\x89PNG\r\n\x1a\n'),'webp':lambda x:x.startswith(b'RIFF') and x[8:12]==b'WEBP','gif':lambda x:x[:6] in (b'GIF87a',b'GIF89a')}
 if not signatures[ext](raw):raise ValueError('File does not match its image format')
 name='user-'+secrets.token_hex(16)+'.'+ext
 (MEDIA/name).write_bytes(raw)
 return '/static/assets/'+name


def unpack_walkthrough(filename, encoded):
 """Store only a safe set of documentation files; HTML executes within sandboxed browser origin."""
 if not isinstance(filename,str) or not isinstance(encoded,str):raise ValueError('Choose an HTML or ZIP file')
 if len(encoded)>19*1024*1024:raise ValueError('Walkthrough is too large (14 MB max upload)')
 try:raw=base64.b64decode(encoded,validate=True)
 except (ValueError,base64.binascii.Error):raise ValueError('Invalid walkthrough upload')
 if len(raw)>14*1024*1024:raise ValueError('Walkthrough must be under 14 MB')
 suffix=Path(filename.lower()).suffix
 if suffix not in ('.html','.htm','.zip'):raise ValueError('Upload an .html or .zip file')
 files={}
 if suffix in ('.html','.htm'):
  files['index.html']=raw
 else:
  try:
   with zipfile.ZipFile(io.BytesIO(raw)) as z:
    members=[x for x in z.infolist() if not x.is_dir() and not x.filename.startswith('__MACOSX/') and not x.filename.endswith('/.DS_Store') and x.filename!='.DS_Store']
    if len(members)>200:raise ValueError('ZIP contains too many files (200 maximum)')
    total=0
    for member in members:
     name=member.filename.replace('\\','/')
     parts=name.split('/')
     if (not name or name.startswith('/') or any(x in ('','..','.') for x in parts)
          or ':' in name or any(ch in name for ch in ('?', '#', '%')) or any(ord(c)<32 for c in name)
          or Path(name).suffix.lower() not in WALK_EXT):
      raise ValueError('ZIP contains unsupported or unsafe file paths')
     if member.file_size>8*1024*1024:raise ValueError('An individual file is too large')
     total+=member.file_size
     if total>30*1024*1024:raise ValueError('ZIP expands beyond 30 MB')
     if member.compress_size and member.file_size/member.compress_size>350:raise ValueError('Suspicious ZIP compression ratio')
     if name in files:raise ValueError('Duplicate filename in ZIP')
     files[name]=z.read(member)
  except zipfile.BadZipFile:raise ValueError('Invalid ZIP file')
 html_files=[name for name in files if Path(name).suffix.lower() in ('.html','.htm')]
 if not html_files:raise ValueError('Walkthrough must contain an HTML page')
 entry=next((n for n in html_files if n.lower()=='index.html'),None)
 if not entry:entry=next((n for n in html_files if n.lower().endswith('/index.html')),None)
 if not entry:
  if len(html_files)!=1:raise ValueError('ZIP needs an index.html when it contains multiple HTML pages')
  entry=html_files[0]
 if any(len(b)>8*1024*1024 for b in files.values()):raise ValueError('File is too large')
 folder=secrets.token_hex(18)
 directory=WALKS/folder
 directory.mkdir(parents=True,exist_ok=False)
 try:
  for name,b in files.items():
   f=directory/name
   f.parent.mkdir(parents=True,exist_ok=True)
   f.write_bytes(b)
 except Exception:
  shutil.rmtree(directory,ignore_errors=True);raise
 return folder,entry

def with_episodes(c,row):
 """Works out what an episode guide made here has to say, from its own list and the saved ticks. Returns the progress, or None."""
 if not row or row['type']!='shows' or not row['walkthrough_dir']:return None
 try:data=episodes.read(guide_file(row).read_bytes())
 except OSError:data=None
 if not data:return None
 now=episodes.progress(data,json.loads(row['guide_state'] or '{}'))
 c.execute('UPDATE items SET guide_progress=? WHERE id=?',(json.dumps(now),row['id']));return now
def save_episodes(item_id,page,watched=False):
 """Puts an episode guide on an entry. Ticks and artwork of an earlier one for the same show carry on."""
 folder,entry=unpack_walkthrough('guide.html',base64.b64encode(page.encode('utf-8')).decode());fresh=WALKS/folder/entry;data=episodes.read(fresh.read_bytes())
 try:
  with LOCK,db() as c:
   c.execute('BEGIN IMMEDIATE');row=c.execute("SELECT * FROM items WHERE id=? AND type='shows'",(item_id,)).fetchone()
   if not row:raise ValueError('That show isn’t in your library any more.')
   try:previous=guide_file(row).read_bytes()
   except (OSError,AttributeError):previous=b''
   art=guide_art(previous) if guide_code(previous)==guide_code(fresh.read_bytes()) else None
   if art and art.get('savedAt'):
    try:put_art(fresh,clean_art(art))
    except (ValueError,OSError):pass
   state=json.loads(row['guide_state'] or '{}')
   if watched:
    now=datetime.now().astimezone();state[episodes.key(data)]=json.dumps({'done':{**{e['id']:'' for e in data['episodes'] if episodes.is_out(e,now)},**episodes.ticks(data,state)}})
   c.execute('UPDATE items SET walkthrough_dir=?,walkthrough_entry=?,guide_state=?,guide_progress=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(folder,entry,json.dumps(state,ensure_ascii=False) if state else None,json.dumps(episodes.progress(data,state)),item_id))
   c.execute("INSERT INTO audit_log(event,item_id) VALUES('walkthrough-upload',?)",(item_id,));old=row['walkthrough_dir']
   saved=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
 except Exception:
  shutil.rmtree(WALKS/folder,ignore_errors=True);raise
 if old and re.fullmatch('[a-f0-9]{36}',old):shutil.rmtree(WALKS/old,ignore_errors=True)
 return saved
def tick_episodes(item_id,wanted=None,on=True,every=False):
 """Ticks episodes from outside the guide. wanted None: the one that is next. Returns the entry and what was ticked."""
 with LOCK,db() as c:
  c.execute('BEGIN IMMEDIATE');row=c.execute("SELECT * FROM items WHERE id=? AND type='shows'",(item_id,)).fetchone()
  try:data=episodes.read(guide_file(row).read_bytes()) if row and row['walkthrough_dir'] else None
  except OSError:data=None
  if not data:raise ValueError('That show has no episode guide.')
  state=json.loads(row['guide_state'] or '{}');known={e['id']:e for e in data['episodes']}
  if every:now=datetime.now().astimezone();ids=[e['id'] for e in data['episodes'] if episodes.is_out(e,now)]
  elif wanted:ids=[wanted]
  else:up=episodes.upcoming(data,state);ids=[up['next']['id']] if up else []
  if not ids or any(i not in known for i in ids):raise ValueError('That episode isn’t in the guide any more. Reload the page.')
  put_episodes(c,row,data,state,ids,on);saved=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
 if TOGETHER:TOGETHER.notice(item_id)
 return saved,[{k:known[i].get(k) for k in ('id','s','n','title')} for i in ids[:1]]
def put_episodes(c,row,data,state,ids,on):
 c.execute('UPDATE items SET guide_state=? WHERE id=?',(json.dumps(episodes.tick(data,state,ids,on),ensure_ascii=False),row['id']))
 c.executemany('INSERT INTO episode_ticks(item_id,episode,ticked) VALUES(?,?,?)',[(row['id'],i,int(on)) for i in ids])
 with_episodes(c,c.execute('SELECT * FROM items WHERE id=?',(row['id'],)).fetchone())
def from_own_save(row):
 """What the save of a game says is done, as far as it's read. FriendSync never lets a friend take that away."""
 try:
  chart=playsync.guide_map(guide_file(row));said=playsync.look(row['id'],chart) if chart else None
  return {*(i for i,v in ((said or {}).get('items') or {}).items() if v),*(i for b in undo.load(row['id'],row['title']) for i in b['ids'])}
 except (OSError,ValueError,KeyError,TypeError):return set()
def friend_episode(c,row,episode,on):
 """An episode that a friend ticked in a show we link, or that is taken back again."""
 data=episodes.read(guide_file(row).read_bytes());put_episodes(c,row,data,json.loads(row['guide_state'] or '{}'),[episode],on)
def friend_watched(c,row,at,before=None):
 """A movie that a friend watched with me: finished, on that day unless there's a date already. Returns what it was.
 before: back to that. With at as well, it's the other way round: finished again, the way it was."""
 attrs=json.loads(row['attrs'] or '{}');was={k:attrs.get(k) for k in ('status','completed_date')}
 if before is None:
  attrs['status']='Completed'
  if not str(attrs.get('completed_date') or '').strip() and at>1:attrs['completed_date']=datetime.fromtimestamp(at/1000).date().isoformat()
 elif bool(at)!=(like(attrs.get('status'))=='Completed'):
  for k in was:
   if before.get(k):attrs[k]=before[k]
   else:attrs.pop(k,None)
  if not attrs.get('status'):attrs['status']='Completed' if at else 'Backlog'
 c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(attrs,ensure_ascii=False),row['id']));c.execute("INSERT INTO audit_log(event,item_id) VALUES('update',?)",(row['id'],))
 return was
def ticks_since(c,row,storage,rev):
 """A guide that was open all along doesn't know about ticks made elsewhere in the meantime, so they are put back into what it saves."""
 if type(rev) is not int:return storage
 later=c.execute('SELECT episode,ticked FROM episode_ticks WHERE item_id=? AND rev>? ORDER BY rev',(row['id'],rev)).fetchall()
 if not later:return storage
 try:data=episodes.read(guide_file(row).read_bytes())
 except OSError:data=None
 for r in later if data else []:storage=episodes.tick(data,storage,[r['episode']],bool(r['ticked']))
 return storage
def tick_rev(item_id):
 with db() as c:return c.execute('SELECT COALESCE(MAX(rev),0) FROM episode_ticks WHERE item_id=?',(item_id,)).fetchone()[0]
def renew_episodes(item_id):
 """(entry, how many are new) after fetching the newest list into its guide."""
 with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='shows'",(item_id,)).fetchone()
 file=guide_file(row) if row else None
 if not file or not file.is_file():raise ValueError('That show has no episode guide.')
 page,data,new=episodes.renew(file.read_bytes());page=page.encode('utf-8')  # asks TVmaze, so nothing is held up meanwhile
 with LOCK,db() as c:
  row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
  if not row or guide_file(row)!=file:raise ValueError('That guide was changed just now. Try again.')
  slot=ART_SLOT.search(file.read_bytes());fresh=ART_SLOT.sub(lambda m:m.group(1)+slot.group(2)+m.group(3),page,count=1) if slot else page
  temporary=file.with_name(file.name+'.'+secrets.token_hex(4)+'.tmp');temporary.write_bytes(fresh);os.replace(temporary,file)
  with_episodes(c,row);saved=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
 return saved,new

def art_keys():return {**{s:bool(artwork.key_for(s)) for s in artwork.KEYED},'services':{k:{'name':s['name'],'site':s['site'],'hint':s.get('hint',''),**({'keys':s['key']['page'],'where':s['key']['how']} if s.get('key') else {'note':'No key needed.'})} for k,s in services.ALL.items()}}
ART_SLOT=re.compile(rb'(<script\b[^>]*\bid="hero-art-data"[^>]*>)(.*?)(</script>)',re.S)
def ruled(item):
  with db() as c:row=c.execute('SELECT title FROM items WHERE id=?',(item,)).fetchone()
  known=(playsync.saved()['games'].get(str(item)) or {}).get('folder')
  kind,what=fairplay.look(row['title'],0,[known] if known else []) if row else ('',[])
  return fairplay.why(row['title'],what) if kind=='no' else ''
def still_there(item):
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone()
  return None if not row else bool(guide_file(row)) and not ruled(item)  # None: the game itself is gone, and what was learnt goes too
def guide_of(item):
  """The guide of a game, for the map of its save."""
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(int(item) if str(item).isdigit() else 0,)).fetchone()
  file=guide_file(row) if row else None
  if not file or not file.is_file():return None
  raw=file.read_bytes();return {'title':row['title'],'platform':json.loads(row['attrs'] or '{}').get('platform') or '','raw':raw,'code':(guide_code(raw) or b'guide').decode('ascii','ignore'),'file':file}
# ---- "Make my own version": the guide it came from is kept, so that nothing somebody left out is ever lost
def originals():
 try:kept=json.loads(setting('originals') or '{}')
 except ValueError:kept={}
 return kept if isinstance(kept,dict) else {}
def original_file(item):
 one=originals().get(str(item));file=WALKS/one['dir']/one['entry'] if isinstance(one,dict) and re.fullmatch('[a-f0-9]{36}',str(one.get('dir'))) else None
 return file if file and file.is_file() else None
def drop_original(item):
 kept=originals();one=kept.pop(str(item),None)
 if not one:return
 set_setting('originals',json.dumps(kept))
 for x in (one,one.get('before') or {}):
  if re.fullmatch('[a-f0-9]{36}',str(x.get('dir'))):shutil.rmtree(WALKS/x['dir'],ignore_errors=True)
def guide_credit(raw):
 """Who made a guide that came from the ready-made list, as far as that was noted when it was fetched."""
 try:known=json.loads(setting('guide_by') or '{}')
 except ValueError:known={}
 return str(known.get((guide_code(raw) or b'').decode('ascii','ignore')) or '')
def note_credit(raw,by):
 code=(guide_code(raw) or b'').decode('ascii','ignore')
 if not code or not by:return
 try:known=json.loads(setting('guide_by') or '{}')
 except ValueError:known={}
 if known.get(code)!=by:known.pop(code,None);known[code]=str(by)[:60];set_setting('guide_by',json.dumps(dict(list(known.items())[-300:]),ensure_ascii=False))

def waits_for(key):
  with db() as c:rows=c.execute("SELECT * FROM items WHERE type='games' AND walkthrough_dir IS NOT NULL").fetchall()
  return next((r['id'] for r in rows if learn.plain(r['title'])==key and guide_file(r) and guide_file(r).is_file() and playsync.slot(guide_file(r).read_bytes()) is None),None)
def guide_file(row):return WALKS/row['walkthrough_dir']/row['walkthrough_entry'] if row['walkthrough_dir'] and row['walkthrough_entry'] else None
def guide_code(raw):
 found=re.search(rb'<html\b[^>]*\bdata-code="([^"]{1,80})"',raw[:4000]);return found.group(1) if found else None
def guide_art(raw):
 slot=ART_SLOT.search(raw)
 try:art=json.loads(slot.group(2) or b'{}') if slot else None
 except ValueError:art=None
 return art if isinstance(art,dict) else ({} if slot else None)
def clean_art(art):
 if not isinstance(art,dict) or not re.fullmatch(r'\d{4}-\d\d-\d\dT[\d:.]{5,15}Z',str(art.get('savedAt'))):raise ValueError('That artwork could not be read')
 out={'savedAt':art['savedAt']}
 for k in ('wall','logo'):
  if art.get(k) is not None:
   if not isinstance(art[k],str) or not re.fullmatch(r'data:image/(?:jpeg|png|webp);base64,[A-Za-z0-9+/=]+',art[k]):raise ValueError('That artwork could not be read')
   out[k]=art[k]
 look=art.get('set')
 if isinstance(look,dict) and (out.keys()-{'savedAt'} or look):  # how it is placed and shaded: short words and numbers only
  plain=lambda v:isinstance(v,(bool,int,float)) and abs(v)<1e5 or isinstance(v,str) and re.fullmatch(r'[#\w]{0,8}',v)
  at=look.get('at');kept={k:v for k,v in list(look.items())[:40] if re.fullmatch(r'[a-z]{1,8}',str(k)) and plain(v)}
  if isinstance(at,dict):kept['at']={k:v for k,v in list(at.items())[:8] if re.fullmatch(r'[a-z]{1,8}',str(k)) and plain(v)}
  if kept:out['set']=kept
 return out
def put_on(fresh,raw,file=None):
 """The pictures of an earlier guide, wherever it kept them, on a page that has none."""
 try:
  page=fresh.read_bytes();got=remake.dress(page,raw,file.parent if file else None)
  if art:=remake.saved_art(got):clean_art(art)
  if got!=page and len(got)<=12*1024*1024:fresh.write_bytes(got)
 except (ValueError,OSError):pass
def put_art(file,art):
 raw=file.read_bytes();blob=json.dumps(art).replace('<','\\u003c').encode()
 fresh,count=ART_SLOT.subn(lambda m:m.group(1)+blob+m.group(3),raw,count=1)
 if not count:raise ValueError('This guide has no place for artwork')
 if len(fresh)>8*1024*1024:raise ValueError('That artwork is too large. Try smaller pictures.')
 temporary=file.with_name(file.name+'.'+secrets.token_hex(4)+'.tmp');temporary.write_bytes(fresh);os.replace(temporary,file)

def art_into(raw,art):
 """A finished page with pictures in its place for them, or the page as it was."""
 try:blob=json.dumps(clean_art(art)).replace('<','\\u003c').encode()
 except ValueError:return raw
 return ART_SLOT.sub(lambda m:m.group(1)+blob+m.group(3),raw,count=1) if len(raw)+len(blob)<8*1024*1024 else raw

def walkthrough_token(item_id,folder,expiry):
 key=bytes.fromhex(setting('walkthrough_key'))
 message=f'{item_id}:{folder}:{expiry}'.encode()
 return f'{expiry}-{hmac.new(key,message,hashlib.sha256).hexdigest()}'

def check_walkthrough_token(item_id,folder,value):
 if not re.fullmatch(r'\d{10,12}-[0-9a-f]{64}',value or ''):return False
 expiry=int(value.split('-',1)[0])
 if expiry<int(time.time()) or expiry>int(time.time())+86401:return False
 return hmac.compare_digest(walkthrough_token(item_id,folder,expiry),value)


# A guide runs in an opaque-origin sandbox. Its own localStorage cannot be used.
# The adapter acts as per-guide storage and sends *only progress data* to an authenticated parent.
# Goes first in every guide page, the person's own and a friend's. Links to websites are handed to the dashboard, which asks
# before opening them, because the guide itself is not allowed to reach the web (see guide_policy).
GUIDE_LINKS_JS = br"""<script>
(()=>{
const tell=(kind,url)=>parent.postMessage({kind:'your-media-dashboard-guide-'+kind+'-v1',url:String(url)},'*');
const outside=a=>{const u=a&&a.href&&(typeof a.href==='string'?a.href:a.href.baseVal);if(!/^https?:/i.test(u||''))return '';try{return new URL(u).origin===new URL(document.baseURI).origin?'':u}catch{return ''}};
const press=e=>{if(e.defaultPrevented||e.button===2)return;const u=outside(e.target.closest&&e.target.closest('a[href],area[href]'));if(u){e.preventDefault();tell('link',u)}};
window.addEventListener('click',press);window.addEventListener('auxclick',press);
window.open=u=>{if(/^https?:/i.test(u))tell('link',u);return null};
document.addEventListener('securitypolicyviolation',e=>{if(/^(https?|wss?):/i.test(e.blockedURI))tell('blocked',e.blockedURI)});
// A page's content policy does not cover direct calls between browsers, and no guide needs them. A page made up inside the
// guide would get a fresh copy of them, so only frames showing the guide's own files may stay. This keeps its own copies of
// everything it uses, taken before the guide runs, so a guide cannot switch it off.
for(const n of ['RTCPeerConnection','webkitRTCPeerConnection','RTCDataChannel'])try{Object.defineProperty(window,n,{value:undefined,configurable:false,writable:false})}catch{}
const call=Reflect.apply,E=Element.prototype,get=(o,k)=>Object.getOwnPropertyDescriptor(o,k).get,has=E.hasAttribute,attr=E.getAttribute,gone=E.remove,find=E.querySelectorAll;
const U=URL,base=get(Node.prototype,'baseURI'),origin=get(U.prototype,'origin'),home=location.origin,count=get(NodeList.prototype,'length'),at=NodeList.prototype.item,open=get(E,'shadowRoot');
const fromRoot=DocumentFragment.prototype.querySelectorAll,fromDoc=Document.prototype.querySelectorAll,Watch=MutationObserver,watch=Watch.prototype.observe,test=RegExp.prototype.test,swap=String.prototype.replace;
const fine=f=>{if(call(has,f,['srcdoc'])||!call(has,f,['src']))return false;try{return call(origin,new U(call(attr,f,['src']),call(base,document,[])),[])===home}catch{return false}};
const sweep=(root,q)=>{const list=call(q,root,['iframe,frame']),n=call(count,list,[]);for(let i=0;i<n;i++){const f=call(at,list,[i]);if(!fine(f))call(gone,f,[])}};
const guard=(root,q)=>{call(watch,new Watch(()=>sweep(root,q)),[root,{childList:true,subtree:true,attributes:true,attributeFilter:['src','srcdoc']}]);sweep(root,q)};
guard(document,fromDoc);
const shadow=E.attachShadow;E.attachShadow=function(o){const root=call(shadow,this,[o]);guard(root,fromRoot);return root};
for(const [o,k] of [[E,'setHTMLUnsafe'],[ShadowRoot.prototype,'setHTMLUnsafe'],[Document,'parseHTMLUnsafe']])if(o[k])Object.defineProperty(o,k,{value:undefined});
for(const k of ['write','writeln']){const real=Document.prototype[k];Document.prototype[k]=function(...a){let t='';for(let i=0;i<a.length;i++)t+=a[i];return call(real,this,[call(swap,t,[/shadowroot/gi,'data-shadow'])])}}
})();
</script>"""
def guide_policy(host,more='',scripts=True):
 """What a guide page may do: run its own scripts and use its own files. Nothing on other websites can be loaded or contacted."""
 own="'self'"+(f' http://{host} https://{host}' if re.fullmatch(r'[A-Za-z0-9.-]{1,200}(:\d{1,5})?',host or '') else '')
 return (f"sandbox{' allow-scripts' if scripts else ''}{more}; default-src {own} data: blob: 'unsafe-inline'; connect-src {own} data: blob:; frame-src {own}; "
  f"base-uri {own}; form-action 'none'; object-src 'none'")
def scheme():return {'light':'light','dark':'dark'}.get(PROFILE.get()['mode'],'light dark')
def with_look(raw):
 """Dark mode and colours for a guide, whoever made it: static/look.js, told what this dashboard wears."""
 if raw[:2] in (b'\xff\xfe',b'\xfe\xff') or b'<html' not in raw[:3000].lower():return raw
 mine=PROFILE.get();wears={'mode':mine['mode'],**(mine['theme'] or theme.CREATOR),'guides':mine['guide_colours']}
 js=('<script>window.GuideLookHost||Object.defineProperty(window,"GuideLookHost",{value:'+json.dumps(wears)+'});\n'+(STATIC/'look.js').read_text(encoding='utf-8')+'\n'+''.join((STATIC/x).read_text(encoding='utf-8')+'\n' for x in ('autotick.js','popcard.js','guidepop.js'))+'</script>').encode()
 for spot in (rb'(?i)</head\s*>',rb'(?i)<body\b'):
  at=re.search(spot,raw)
  if at:return raw[:at.start()]+js+raw[at.start():]
 return raw
def with_links(raw):
 """The helper above, placed ahead of anything the guide does. Nothing written in the guide decides where it goes."""
 if raw[:2] in (b'\xff\xfe',b'\xfe\xff'):raw=raw.decode('utf-16','replace').encode('utf-8')
 raw=re.sub(rb'shadowroot',b'data-shadow',raw.removeprefix(b'\xef\xbb\xbf'),flags=re.I)  # hidden parts of a page that nothing could look into
 raw=re.sub(rb'<meta\b[^>]{0,400}\brefresh\b[^>]{0,400}//[^>]{0,2000}>',b'',raw,flags=re.I)  # a redirect to another website
 kind=re.match(rb'\s*<!doctype[^>]*>',raw,re.I)
 if kind:return kind.group(0)+GUIDE_LINKS_JS+raw[kind.end():]
 return (b'<!DOCTYPE html>' if re.search(rb'<!doctype html',raw[:4000],re.I) else b'')+GUIDE_LINKS_JS+raw

GUIDE_BRIDGE_JS = r"""<script>
/* Media Dashboard isolated guide adapter: mirrors localStorage in the private database.
   Detects original Arkham/Redout/Risk and episode-guide formats, plus semantic
   game-progress markers without changing the original file on disk. */
(()=>{
'use strict';
const memory=JSON.parse(decodeURIComponent(escape(atob('__STATE_BASE64__'))));
const mediaType='__MEDIA_GUIDE_TYPE__';
let debounce;
// Artwork imported inside a guide is kept by the dashboard. New guides ask for it directly.
const waiting={};let ticket=0;
window.MediaDashboardGuide=Object.freeze({popups:__POPUPS_ON__,saveArt(art){return new Promise((ok,no)=>{
 const id=++ticket;waiting[id]=[ok,no];
 setTimeout(()=>{if(waiting[id]){delete waiting[id];no(Error('No answer from the dashboard'))}},20000);
 parent.postMessage({kind:'your-media-dashboard-guide-art-v1',id,art},'*');
})},findArt(){parent.postMessage({kind:'your-media-dashboard-guide-find-art-v1'},'*')}});
window.addEventListener('message',e=>{
 if(e.source!==parent||!e.data||e.data.kind!=='your-media-dashboard-guide-art-saved-v1')return;
 const w=waiting[e.data.id];if(!w)return;delete waiting[e.data.id];e.data.ok?w[0]():w[1](Error(e.data.error||'Not saved'));
});
// A guide built around Steam's own achievements is told which ones are unlocked: now, and as they happen.
const steam=__STEAM_JSON__;
if(steam){
 window.MediaDashboardSteam={get unlocked(){return steam.map(x=>({...x}))}};
 window.addEventListener('message',e=>{
  if(e.source!==parent||e.data?.kind!=='your-media-dashboard-steam-v1'||!Array.isArray(e.data.unlocked))return;
  const fresh=e.data.unlocked.filter(x=>!steam.some(y=>y.id===x.id));if(!fresh.length)return;
  steam.push(...fresh);window.dispatchEvent(new CustomEvent('media-dashboard-steam',{detail:{unlocked:fresh.map(x=>({...x}))}}));
 });
}
// A guide with a map of the game's save is told what the save says is done: once it is open, and as it changes.
const play=window.MediaDashboardPlay={items:{},dates:{},first:false,read:null};let heard=false;
window.addEventListener('message',e=>{
 if(e.source!==parent||e.data?.kind!=='your-media-dashboard-play-v1'||!e.data.items||typeof e.data.items!=='object')return;
 const fresh={...e.data.items},dates=e.data.dates&&typeof e.data.dates==='object'?{...e.data.dates}:{};Object.assign(play.items,fresh);Object.assign(play.dates,dates);play.first=e.data.first===true;play.read=typeof e.data.read==='string'?e.data.read:null;
 const was={...memory};
 window.dispatchEvent(new CustomEvent('media-dashboard-play',{detail:{items:fresh,dates,first:play.first,read:play.read}}));
 setTimeout(()=>{const before={},after={};for(const k of new Set([...Object.keys(was),...Object.keys(memory)]))if(was[k]!==memory[k]){if(k in was)before[k]=was[k];if(k in memory)after[k]=memory[k]}if(Object.keys(before).length||Object.keys(after).length)parent.postMessage({kind:'your-media-dashboard-play-did-v1',before,after},'*')},350);
 heard=play.first;  // the guide has ticked these by now, so its next report is the first sync, whose dates nobody knows
});
// A friend ticked something in this guide. Once nobody is busy in it, the page around it loads it anew, and it opens where it was.
let touched=0,asked=0;for(const e of ['pointerdown','pointermove','wheel','keydown','touchstart','scroll'])addEventListener(e,()=>touched=Date.now(),{capture:true,passive:true});
const TAB='[role=tab][aria-selected=true],[aria-current=page],[aria-current=true]',nameOf=x=>x.id?'#'+CSS.escape(x.id):[...x.attributes].filter(a=>a.name.startsWith('data-')&&a.value&&a.value.length<80).map(a=>'['+a.name+'='+JSON.stringify(a.value)+']').join('');
window.addEventListener('message',e=>{
 if(e.source!==parent||e.data?.kind!=='your-media-dashboard-spot-v1')return;
 if(e.data.go){const g=e.data.go;for(const s of g.tabs||[])try{const x=document.querySelector(s);if(x&&!x.matches(TAB))x.click()}catch{}
  setTimeout(()=>{scrollTo(0,g.top||0);for(const [id,y] of g.inner||[]){const x=document.getElementById(id);if(x)x.scrollTop=y}},60);return}
 clearTimeout(asked);(function wait(){const busy=Date.now()-touched<4000||[...document.querySelectorAll('dialog[open],[role=dialog]')].some(d=>d.getClientRects().length);
  if(busy&&document.visibilityState==='visible'&&!e.data.now){asked=setTimeout(wait,1000);return}
  parent.postMessage({kind:'your-media-dashboard-spot-v1',top:scrollY,tabs:[...document.querySelectorAll(TAB)].map(nameOf).filter(Boolean).slice(0,6),inner:[...document.querySelectorAll('[id]')].filter(x=>x.scrollTop>0&&x!==document.documentElement&&x!==document.body).slice(0,6).map(x=>[x.id,x.scrollTop])},'*');
 })();
});
// Older guides download a copy of themselves with the artwork inside. Keep that artwork here too.
const makeUrl=URL.createObjectURL.bind(URL);
URL.createObjectURL=blob=>{
 if(blob instanceof Blob&&/^text\/html/.test(blob.type))blob.text().then(text=>{
  const slot=new DOMParser().parseFromString(text,'text/html').querySelector('script#hero-art-data'),art=slot&&JSON.parse(slot.textContent||'{}');
  if(art&&art.savedAt)return window.MediaDashboardGuide.saveArt(art);
 }).catch(()=>{});
 return makeUrl(blob);
};
// Rounded down, as in the guides themselves: 100% only ever means finished.
const clamp=n=>Math.min(100,Math.max(0,Math.floor(n+1e-9)));
function pctText(value){
 if(value===null||value===undefined)return null;
 const m=String(value).match(/(?:^|\s)(\d{1,3})(?:\.\d+)?\s*%/);
 return m?clamp(Number(m[1])):null;
}
function pct(s){
 const el=document.getElementById(s);if(!el)return null;
 const p=pctText(el.textContent||'');
 if(p!==null)return p;
 const m=(el.textContent||'').trim().match(/^(\d{1,3})$/);
 return m?clamp(Number(m[1])):null;
}
function ratio(s){
 const el=document.getElementById(s);if(!el)return null;
 const m=(el.textContent||'').match(/(\d+)\s*(?:\/|of)\s*(\d+)/i);
 return m?{done:+m[1],total:+m[2]}:null;
}
const valid=x=>x && Number.isSafeInteger(x.done) && Number.isSafeInteger(x.total) &&
 x.done>=0 && x.total>0 && x.done<=x.total && x.total<=100000 ? x:null;
function tvEpisodes(){
 const marker=document.querySelector('[data-media-progress="episodes"]');
 if(marker){const marked=valid({done:Number(marker.dataset.completed),total:Number(marker.dataset.total)});if(marked)return marked}
 const cards=[...document.querySelectorAll('[data-episode]')];
 if(cards.length){
  const seen=new Set();let done=0,total=0;
  for(const card of cards){
   const id=card.getAttribute('data-episode');
   const box=card.querySelector('input[type="checkbox"][data-check],input[type="checkbox"]');
   if(!id||seen.has(id)||!box)continue;
   seen.add(id);total++;if(box.checked)done++;
  }
  const counts=valid({done,total});if(counts)return counts;
 }
 const watched=document.getElementById('watched-count');
 const totalEl=document.getElementById('episode-total');
 if(watched&&totalEl){return valid({done:Number(watched.textContent.trim()),total:Number(totalEl.textContent.trim())})}
 return null;
}
function gameFallback(){
 // Explicit optional markers for new guides; never guess from unrelated percentages.
 for(const el of document.querySelectorAll('[data-media-progress="game"],[data-media-progress="core"]')){
   const core=valid({done:Number(el.dataset.completed),total:Number(el.dataset.total)});
   const direct=el.dataset.percent;
   const percent=direct!==undefined && direct!=='' && Number.isFinite(Number(direct))
     ?clamp(Number(direct)) : pctText(el.textContent||'');
   if(percent!==null)return {core,percent};
   if(core)return {core,percent:clamp(100*core.done/core.total)};
 }
 // Common, explicitly named live game completion labels (not decorative '100% guide' text).
 for(const id of ['core-percent','corePercent','core-percentage','corePercentage',
                    'game-percent','gamePercent','game-progress-percent',
                    'completion-percent','completionPercent','overall-percent','overallPercent','overall-pct']){
   const el=document.getElementById(id);
   if(!el)continue;
   const value=pct(id);
   if(value!==null)return {core:null,percent:value};
 }
 // Accessible progress gauges can expose a percent even when the page has no counter text.
 for(const el of document.querySelectorAll('[role="progressbar"],progress')){
   const description=[el.getAttribute('aria-label'),el.id,el.getAttribute('data-media-progress')].filter(Boolean).join(' ');
   if(!/(core|overall|game|completion)/i.test(description)||/(optional|bonus|archive)/i.test(description))continue;
   const now=Number(el.getAttribute('aria-valuenow') ?? el.value);
   const max=Number(el.getAttribute('aria-valuemax') ?? el.max ?? 100);
   if(Number.isFinite(now)&&Number.isFinite(max)&&max>0&&now>=0&&now<=max)
     return {core:null,percent:clamp(100*now/max)};
 }
 return null;
}
// Custom guide Gamerscore, not official Xbox achievements. Read the LIVE earned
// score after the guide has calculated checked objectives; never assume 1000G.
// ATS uses a fractional, tenths-of-a-point score. It exports the live earned
// results through a read-only public method; no changes to the guide are needed.
// STANDARD GAMERSCORE CONTRACT — independent of HTML layout, objective IDs, and game.
// Guides can call localStorage.setItem('gamerscore', JSON.stringify({...})) after
// every change. The adapter rewrites localStorage to private server-backed storage.
// Alternatively call window.MediaDashboardGamerscore.publish({...}) directly.
// No scanning arbitrary JSON files, DOM text or unsupported score formats.
function standardGamerscoreReading(){
 if(mediaType!=='games')return null;
 const raw=memory['media-dashboard-gamerscore-v1'] ?? memory.gamerscore;
 if(typeof raw!=='string' || raw.length>1800000)return null;
 let value;try{value=JSON.parse(raw)}catch{return null}
 if(!value || typeof value!=='object' || Array.isArray(value))return null;
 const earned=value.earned, total=value.total;
 if(!thousandthValue(earned,1000000)||!thousandthValue(total,1000000)||total<=0||earned>total)return null;
 let achievements=null;
 if('achievements' in value){
  if(!Array.isArray(value.achievements)||value.achievements.length>10000)return null;
  const out=[],seen=new Set();
  for(const entry of value.achievements){
   if(!entry||typeof entry!=='object'||typeof entry.id!=='string'||!entry.id.trim()||entry.id.length>140||
      typeof entry.title!=='string'||!entry.title.trim()||entry.title.length>300||
      !thousandthValue(entry.points,100000)||seen.has(entry.id))return null;
   seen.add(entry.id);
   // Entries can represent all objectives (earned:false), or just earned ones.
   if(entry.earned===false||entry.completed===false)continue;
   const a={id:entry.id,title:entry.title,points:Math.round(entry.points*1000)/1000};
   const at=entry.earnedAt??entry.completedAt;
   if(typeof at==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(at))a.earnedAt=at;
   out.push(a);
  }
  achievements=out;
 }
 let core=null,corePct=null;
 const counts=value.objectives;
 if(counts&&typeof counts==='object'){
  core=valid({done:counts.completed,total:counts.total});
  if(core)corePct=clamp(100*core.done/core.total);
 }
 if(corePct===null && value.percent!==undefined && typeof value.percent==='number' && Number.isFinite(value.percent) && value.percent>=0 && value.percent<=100)
  corePct=clamp(value.percent);
 return {score:{earned:Math.round(earned*1000)/1000,total:Math.round(total*1000)/1000},achievements,core,corePct};
}

function atsReading(){
 if(mediaType!=='games' || !window.ATSLongHaul || typeof window.ATSLongHaul.export!=='function')return null;
 try{
  const record=window.ATSLongHaul.export();
  return record && record.kind==='ATS-THE-LONG-HAUL' && Array.isArray(record.scoreRecords) && record.scoreRecords.length<=2000?record:null;
 }catch(_){return null}
}
// Automobili Lamborghini publishes an official-in-guide progress snapshot,
// including earned custom G and the signed objective catalog.
function lamborghiniReading(){
 if(mediaType!=='games' || !window.AutomobiliLamborghiniAchievements ||
    typeof window.AutomobiliLamborghiniAchievements.getState!=='function')return null;
 try{
  const snap=window.AutomobiliLamborghiniAchievements.getState();
  if(!snap || !Array.isArray(snap.achievements) || snap.achievements.length>2000)return null;
  return snap;
 }catch(_){return null}
}
// Alfa Romeo Racing Italiano provides a scored manifest and a live checkbox ledger.
// The catalog's "completed" values are static defaults: NEVER use them for earned G.
function alfaReading(){
 if(mediaType!=='games')return null;
 const node=document.getElementById('gamerscore-data');
 if(!node || !document.getElementById('total-score'))return null;
 try{
  const manifest=JSON.parse(node.textContent||'{}'),list=manifest.objectives;
  if(!Array.isArray(list) || list.length<1 || list.length>2000)return null;
  const total=Number(manifest.totalGamerscore);
  if(!Number.isFinite(total) || total<=0 || total>1000000)return null;
  let earned=0,coreEarned=0,coreTotal=0,optionalEarned=0,optionalTotal=0;
  let coreDone=0,coreCount=0,optionalDone=0,optionalCount=0;
  const achievements=[],seen=new Set();let catalogSum=0;
  for(const entry of list){
   if(!entry || typeof entry.id!=='string' || entry.id.length<1 || entry.id.length>140 || seen.has(entry.id) ||
     typeof entry.title!=='string' || !entry.title.trim() || entry.title.length>300 || !tenthValue(entry.gamerscore,100000))return null;
   seen.add(entry.id);catalogSum+=entry.gamerscore;
   const checkbox=document.getElementById('check-'+entry.id);
   if(!(checkbox instanceof HTMLInputElement) || checkbox.type!=='checkbox')return null;
   const checked=checkbox.checked,optional=entry.kind==='optional';
   if(optional){optionalTotal+=entry.gamerscore;optionalCount++}else{coreTotal+=entry.gamerscore;coreCount++}
   if(checked){
    earned+=entry.gamerscore;
    if(optional){optionalEarned+=entry.gamerscore;optionalDone++}else{coreEarned+=entry.gamerscore;coreDone++}
    achievements.push({id:entry.id,title:entry.title,points:entry.gamerscore});
   }
  }
  if(Math.abs(catalogSum-total)>0.000001)return null;
  return {earned:Math.round(earned*1000)/1000,total,achievements,
    core:{done:coreDone,total:coreCount}, optional:{done:optionalDone,total:optionalCount},
    corePct:coreTotal?clamp(100*coreEarned/coreTotal):null,
    optionalPct:optionalTotal?clamp(100*optionalEarned/optionalTotal):null};
 }catch(_){return null}
}
function thousandthValue(value,limit){
 return typeof value==='number' && Number.isFinite(value) && value>=0 && value<=limit &&
   Math.abs(value*1000-Math.round(value*1000))<0.000001;
}
const tenthValue=thousandthValue;
function gamerscoreReading(ats,lamb,alfa,standard){
 if(mediaType!=='games')return null;
 if(standard)return standard.score;
 if(ats){
  const totals=ats.totals||{};
  const earned=totals.earnedGamerscore,possible=totals.possibleGamerscore;
  if(tenthValue(earned,1000000)&&tenthValue(possible,1000000)&&possible>0&&earned<=possible)
   return {earned:Math.round(earned*1000)/1000,total:Math.round(possible*1000)/1000};
 }
 if(alfa)return {earned:alfa.earned,total:alfa.total};
 if(lamb){
  const earned=lamb.gamerscoreEarned,possible=lamb.gamerscoreTotal;
  if(tenthValue(earned,1000000)&&tenthValue(possible,1000000)&&possible>0&&earned<=possible)
   return {earned:Math.round(earned*1000)/1000,total:Math.round(possible*1000)/1000};
 }
 // Future guides may use an explicit, independently updated score marker.
 const marker=document.querySelector('[data-media-gamerscore]');
 if(marker){
  const earned=Number(marker.getAttribute('data-earned'));
  const possible=Number(marker.getAttribute('data-total'));
  if(tenthValue(earned,1000000)&&tenthValue(possible,1000000)&&possible>0&&earned<=possible)
    return {earned,total:possible};
 }
 // Some guides expose a numeric live G counter and explicit denominator.
 const atsCounter=document.getElementById('gamerscoreEarned');
 if(atsCounter){
  const number=Number((atsCounter.textContent||'').replace(/[,\s]/g,''));
  const max=document.querySelector('.score-main span');
  const cap=max?(max.textContent||'').match(/([\d,]+(?:\.\d+)?)\s*G/i):null;
  const total=cap?Number(cap[1].replace(/,/g,'')):null;
  if(tenthValue(number,1000000)&&tenthValue(total,1000000)&&total>0&&number<=total)
   return {earned:Math.round(number*10)/10,total};
 }
 // The supplied Arkham 1000G HTML supplies these two live widgets.
 const earnedEl=document.getElementById('gs-earned');
 const meter=document.getElementById('gs-meter');
 if(earnedEl&&meter){
  const earned=Number((earnedEl.textContent||'').replace(/[,\s]/g,''));
  const total=Number(meter.max);
  if(Number.isSafeInteger(earned)&&Number.isSafeInteger(total)&&total>0&&total<=1000000&&earned>=0&&earned<=total)
    return {earned,total};
 }
 return null;
}
function achievementsReading(ats,lamb,alfa,standard){
 if(mediaType!=='games')return null;
 if(standard && standard.achievements!==null)return standard.achievements;
 if(ats){
  const out=[],seen=new Set();
  for(const entry of ats.scoreRecords){
   if(!entry || typeof entry.id!=='string' || !entry.id.length || entry.id.length>140 || seen.has(entry.id))return null;
   seen.add(entry.id);
   if(entry.completed!==true)continue;
   const points=Number(entry.earnedGamerscore),name=String(entry.objective||entry.heading||'').trim();
   if(!tenthValue(points,100000) || !name || name.length>300)return null;
   out.push({id:entry.id,title:name,points:Math.round(points*1000)/1000});
  }
  const award=ats.finalAward;
  if(award && award.completed===true){
   const points=Number(award.earnedGamerscore);
   if(!tenthValue(points,100000) || seen.has('ats-finale-campaign-master'))return null;
   out.push({id:'ats-finale-campaign-master',title:'The Long Haul — Campaign Master',points:Math.round(points*1000)/1000});
  }
  return out;
 }
 if(alfa)return alfa.achievements;
 if(lamb){
  const result=[],seen=new Set();
  for(const entry of lamb.achievements){
   if(!entry || typeof entry.id!=='string' || !entry.id || entry.id.length>140 || seen.has(entry.id))return null;
   seen.add(entry.id);
   if(entry.earned!==true)continue;
   const points=entry.gamerscore,title=String(entry.title||'').trim();
   if(!tenthValue(points,100000) || !title || title.length>300)return null;
   result.push({id:entry.id,title,points:Math.round(points*1000)/1000});
  }
  return result;
 }
 const node=document.getElementById('arkham-gamerscore-manifest') || document.querySelector('script[type="application/json"][data-media-achievements]');
 if(!node)return null;
 let catalog;
 try{catalog=JSON.parse(node.textContent||'{}')}catch{return null}
 if(!Array.isArray(catalog.objectives) || catalog.objectives.length>2000)return null;
 const checked=new Set();
 for(const box of document.querySelectorAll('input[type="checkbox"][data-core],input[type="checkbox"][data-opt]')){
  if(box.checked)checked.add(box.dataset.core||box.dataset.opt);
 }
 const out=[],ids=new Set();
 for(const entry of catalog.objectives){
  if(!entry || typeof entry.id!=='string' || ids.has(entry.id) || entry.id.length>140 || typeof entry.title!=='string' || entry.title.length>300 || !Number.isSafeInteger(entry.gamerscore) || entry.gamerscore<0 || entry.gamerscore>100000) return null;
  ids.add(entry.id);
  if(checked.has(entry.id))out.push({id:entry.id,title:entry.title,points:entry.gamerscore});
 }
 return out;
}
function report(){
 let core=null,optional=null,episodes=null,mode=null,corePct=null,optPct=null;
 if(mediaType==='games' && document.getElementById('core-done') && document.getElementById('core-tab-count')){
   mode='arkham';core=ratio('core-tab-count');optional=ratio('opt-tab-count');
   corePct=core?.total?clamp(100*core.done/core.total):null;
   optPct=optional?.total?clamp(100*optional.done/optional.total):null;
 }else if(mediaType==='games' && document.getElementById('corePct') && document.getElementById('coreRatio')){
   mode='redout';core=ratio('coreRatio');optional=ratio('optionalRatio');
   corePct=pct('corePct');optPct=pct('optionalPct');
 }else if(mediaType==='games' && document.getElementById('core-pct') && document.getElementById('core-count')){
   mode='risk';core=ratio('core-count');optional=ratio('opt-count');
   corePct=pct('core-pct');optPct=pct('opt-pct');
 }else if(mediaType==='games'){
   const fallback=gameFallback();
   if(fallback){mode='game';core=fallback.core;corePct=fallback.percent}
 }else if(mediaType==='shows'){
   episodes=tvEpisodes();if(episodes)mode='episodes';
 }
 core=valid(core);optional=valid(optional);episodes=valid(episodes);
 // If the guide has no recognised LIVE progress reading, save its checkmarks but
 // clearly signal that the dashboard cannot determine a completion percentage.
 if(mediaType==='games' && (corePct===null||!Number.isInteger(corePct)))mode=null;
 const standard=standardGamerscoreReading();
 const ats=standard?null:atsReading();
 const lamb=standard?null:lamborghiniReading();
 const alfa=standard?null:alfaReading();
 const score=gamerscoreReading(ats,lamb,alfa,standard);
 const achievements=achievementsReading(ats,lamb,alfa,standard);
 if(standard && mediaType==='games'){
  mode='game';
  if(standard.core){core=standard.core;corePct=standard.corePct}
  else if(standard.corePct!==null)corePct=standard.corePct;
 }
 if(alfa && mediaType==='games'){
  mode='game';core=valid(alfa.core);optional=valid(alfa.optional);
  corePct=alfa.corePct;optPct=alfa.optionalPct;
 }
 // A valid score should save even when the guide's percentage format is unknown.
 if(lamb && mediaType==='games' && Number.isFinite(lamb.completionPercent) &&
     lamb.completionPercent>=0 && lamb.completionPercent<=100){
  mode='game';corePct=clamp(lamb.completionPercent);
 }
 if(ats && mediaType==='games' && !mode && ats.totals &&
    Number.isFinite(ats.totals.completedObjectives) &&
    Number.isFinite(ats.totals.originalObjectives) && ats.totals.originalObjectives>0){
  mode='game';corePct=clamp(100*ats.totals.completedObjectives/ats.totals.originalObjectives);
 }
 if(score && !mode && mediaType==='games')mode='game';
 const progress=mode?{mode,core,core_pct:corePct,optional,optional_pct:optPct,episodes,
   episodes_pct:episodes?clamp(episodes.done*100/episodes.total):null,
   ...(score?{gamerscore:score}:{}),
   ...(achievements!==null?{achievements}:{})}:null;
 parent.postMessage({kind:'your-media-dashboard-guide-progress-v1',storage:memory,progress,play:heard,wiped:Date.now()-emptied<120000,adapterVersion:'5.1',provider:standard?'gamerscore-contract':(memory['media-dashboard-gamerscore-v1'] || memory.gamerscore)?'invalid-gamerscore-payload':alfa?'alfa':ats?'ats':lamb?'lamborghini':score?'generic-score':mode||'unknown'},'*');
}
function queue(){clearTimeout(debounce);debounce=setTimeout(report,180)}
// A guide that is emptied isn't somebody unticking a lot, and only the guide knows which. So the last press on something like Reset is noted.
let emptied=0;const wipes=/\b(reset|restart|wipe|erase|start (?:again|over|fresh|anew)|new game|(?:clear|delete|remove|forget) (?:all|everything|my|the|progress|tracker|ticks))\b/i;
addEventListener('click',e=>{const b=e.target?.closest?.('button,a,[role=button],[role=menuitem],input,label,summary');if(!b||b.matches('[data-art]'))return;
 if(wipes.test([b.textContent,b.value,b.title,b.getAttribute('aria-label')].join(' ').slice(0,300))||/(^|[-_])(reset|wipe|rst)([-_]|$)/i.test([b.id,...Object.values(b.dataset)].join(' ').slice(0,200).replace(/ /g,'-')))emptied=Date.now()},true);
window.MediaDashboardGamerscore=Object.freeze({
 publish(payload){
  try{memory['media-dashboard-gamerscore-v1']=JSON.stringify(payload);queue();return true}
  catch(_){return false}
 }
});
// The guide's own pop-ups: on, unless Your Overlay is there to show them over the game. That is only where the guide's switch
// starts. Once somebody flips it, it stays the way they left it, whatever happens to the overlay.
const POPS='media-dashboard-popups-v1',popupsOn=__POPUPS_ON__,flips={};
function popSwitch(text){
 if(mediaType!=='games')return null;
 try{const o=JSON.parse(text);if(!o||typeof o!=='object'||Array.isArray(o))return null;
  const name=['notify','notifications','showNotifications','showToasts','toasts'].find(n=>typeof o[n]==='boolean');return name?{o,name,on:o[name]}:null}catch(_){return null}
}
window.guideStore={
 getItem(k){
  k=String(k);if(!Object.prototype.hasOwnProperty.call(memory,k))return null;
  const s=k===POPS?null:popSwitch(memory[k]);if(!s)return memory[k];
  if(!memory[POPS])memory[POPS]=s.on?'"start"':'"chosen"';   // from before this existed: off can only have been a choice
  if(memory[POPS]!=='"chosen"'&&s.on!==popupsOn){s.o[s.name]=s.on=popupsOn;memory[k]=JSON.stringify(s.o)}
  flips[k]=s.on;return memory[k];
 },
 setItem(k,v){
  k=String(k);v=String(v);const s=k===POPS?null:popSwitch(v);
  if(s){if(k in flips&&flips[k]!==s.on)memory[POPS]='"chosen"';else if(!memory[POPS])memory[POPS]='"start"';flips[k]=s.on}
  memory[k]=v;queue();
 },
 removeItem(k){k=String(k);if(String(memory[k]??'').length>60)emptied=Date.now();delete memory[k];queue()},  // short ones are only guides trying out whether they can keep anything
 clear(){for(const k of Object.keys(memory))delete memory[k];emptied=Date.now();queue()},
 key(n){return Object.keys(memory)[n]??null},
 get length(){return Object.keys(memory).length}
};
// The guide's own code stays exactly as written, so a copy it saves of itself also works outside the dashboard.
try{Object.defineProperty(window,'localStorage',{configurable:true,get:()=>window.guideStore})}catch(_){}
window.addEventListener('DOMContentLoaded',()=>{
 document.addEventListener('change',queue,true);
 document.addEventListener('input',queue,true);
 for(const action of ['al64:achievement-unlocked','al64:achievement-revoked','al64:progress-updated','al64:progress-reset'])
   window.addEventListener(action,queue);
 // Report programmatically updated percentages too, not only checkbox events.
 const observer=new MutationObserver(queue);
 observer.observe(document.body,{subtree:true,childList:true,characterData:true,
   attributes:true,attributeFilter:['aria-valuenow','data-completed','data-total','data-earned','data-percent','value']});
 setTimeout(report,300);
},{once:true});
})();
</script>"""

def adapted_guide_page(payload, row):
    if b'<html' not in payload[:3000].lower():
        return payload
    try: page=guides.renew(payload.decode('utf-8'))
    except UnicodeDecodeError: return payload
    initial=json.loads(row['guide_state'] or '{}')
    state_b64=base64.b64encode(json.dumps(initial,ensure_ascii=False).encode('utf-8')).decode('ascii')
    follows=None
    if PROFILE.on('achievements'):
        with db() as c:guide,rows=steam_rows(c,row)
        if guide:follows=[{k:r[k] for k in ('api','id','at')} for r in rows]
    js=GUIDE_BRIDGE_JS.replace('__STATE_BASE64__',state_b64).replace('__MEDIA_GUIDE_TYPE__',row['type']).replace('__POPUPS_ON__','false' if PROFILE.on('overlay') and not PROFILE.get().get('overlay_off') else 'true').replace('__STEAM_JSON__',json.dumps(follows).replace('<','\\u003c'))
    # Before any of the guide's own scripts.
    page,count=re.subn(r'(?i)<head(\s[^>]*)?>',lambda m:m.group(0)+js,page,count=1)
    if not count:page=re.sub(r'(?i)<html(\s[^>]*)?>',lambda m:m.group(0)+js,page,count=1)
    return page.encode('utf-8')


def gamers_public_snapshot(path,name,achievements=True,leave_out=()):
 """Minimal read-only gaming summary for private achievements and linked Friends.

 Never shares notes, passwords, walkthrough state, other media, or personal files.
 Game titles are matched for comparison; guide achievement definitions are NOT assumed equivalent.
 """
 uri=path.resolve().as_uri()+'?mode=ro'
 cx=sqlite3.connect(uri,uri=True,timeout=3)
 cx.row_factory=sqlite3.Row
 try:
  rows=cx.execute("SELECT id,title,cover,attrs,guide_progress,walkthrough_dir FROM items WHERE type='games' ORDER BY id LIMIT 10000").fetchall()
  has_achievements=cx.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='achievement_unlocks'").fetchone() is not None
  activity=cx.execute('SELECT item_id,objective_id,title,points,earned_at FROM achievement_unlocks WHERE checked=1 ORDER BY (earned_at IS NOT NULL) DESC, earned_at DESC, item_id, objective_id LIMIT 100000').fetchall() if has_achievements else []
 finally:cx.close()
 rows=[r for r in rows if r['id'] not in leave_out]
 earned=possible=scored=0;completed=[];games={};public_games=[]
 if not achievements:activity=[]
 for row in rows:
  game_id=row['id'];title=str(row['title'])[:300];cover=bool(row['cover'])
  games[game_id]={'title':title,'cover':cover}
  try:
   attrs=json.loads(row['attrs'] or '{}')
   if not isinstance(attrs,dict):attrs={}
  except (TypeError,ValueError):attrs={}
  try:
   progress=json.loads(row['guide_progress'] or '{}')
   if not isinstance(progress,dict):progress={}
  except (TypeError,ValueError):progress={}
  status=str(attrs.get('status',''))[:60].strip()
  date=attrs.get('completed_date','')
  date=date if isinstance(date,str) and re.fullmatch(r'\d{4}(-\d{2}(-\d{2})?)?',date) else None  # a day, a month or just a year
  score=progress.get('gamerscore')
  e=t=None
  if achievements and row['walkthrough_dir'] and isinstance(score,dict):
   maybe_e,maybe_t=score.get('earned'),score.get('total')
   if type(maybe_e) in (int,float) and type(maybe_t) in (int,float) and all(math.isfinite(z) for z in (maybe_e,maybe_t)) and 0<=maybe_e<=maybe_t<=1000000 and maybe_t>0 and all(abs(z*1000-round(z*1000))<0.000001 for z in (maybe_e,maybe_t)):
    e=round(maybe_e,3);t=round(maybe_t,3)
    earned+=e;possible+=t;scored+=1
  if like(status)=='Completed' and date:
   completed.append({'id':game_id,'title':title,'cover':cover,'date':date})
  public_games.append({'id':game_id,'title':title,'cover':cover,'status':status,'status_like':like(status),'completed_date':date,
                       'earned':e,'possible':t})
 completed.sort(key=lambda v:(v['date'],v['title']),reverse=True)
 achievements=[{'id':r['item_id'],'title':games[r['item_id']]['title'],'cover':games[r['item_id']]['cover'],
                'achievement':str(r['title'])[:300],'points':r['points'],'date':r['earned_at']}
               for r in activity if r['item_id'] in games]
 return {'name':name,'earned':round(earned,3),'possible':round(possible,3),'scored_games':scored,
         'completed_games':len(completed),'completions':completed,'achievements':achievements,'games':public_games}

def every_status():
 """The statuses somebody made, and those that come with a library of their own, such as Sealed and Built for LEGO."""
 p=PROFILE.get();return [*p['statuses'],*(x for l in p['own'] for x in l.get('statuses') or ())]
def like(status):
 """Which of the usual statuses this one counts as, or ''."""
 return shelf.base(status,every_status())

def record_achievements(c,item_id,achievements,undated=False):
 already_tracking=c.execute('SELECT 1 FROM achievement_tracking WHERE item_id=?',(item_id,)).fetchone() is not None
 if not already_tracking:
  c.execute('INSERT INTO achievement_tracking(item_id,initialized_at) VALUES (?,?)',(item_id,utcnow().isoformat()+'Z'))
 old_ids={r['objective_id']:r['checked'] for r in c.execute('SELECT objective_id,checked FROM achievement_unlocks WHERE item_id=?',(item_id,))}
 new_ids={e['id'] for e in achievements}
 for a in achievements:
  if a['id'] not in old_ids:
   date=a.get('earnedAt') or ((utcnow().isoformat()+'Z') if already_tracking and not undated else None)  # undated: read from a save, so nobody knows when
   c.execute('INSERT INTO achievement_unlocks(item_id,objective_id,title,points,earned_at,checked) VALUES (?,?,?,?,?,1)',(item_id,a['id'],a['title'],a['points'],date))
  elif not old_ids[a['id']]:
   c.execute('UPDATE achievement_unlocks SET title=?,points=?,earned_at=?,checked=1 WHERE item_id=? AND objective_id=?',(a['title'],a['points'],a.get('earnedAt') or (None if undated else utcnow().isoformat()+'Z'),item_id,a['id']))
  else:
   c.execute('UPDATE achievement_unlocks SET title=?,points=?,earned_at=COALESCE(earned_at,?) WHERE item_id=? AND objective_id=?',(a['title'],a['points'],a.get('earnedAt'),item_id,a['id']))
 if old_ids:
  c.executemany('UPDATE achievement_unlocks SET checked=0 WHERE item_id=? AND objective_id=?',[(item_id,x) for x in old_ids if x not in new_ids])

# ---------------------------------------------------------------- Steam

def watching(guide):
 """Whether the place a guide's achievements come from is connected."""
 return steam.ready() and steam.sync_on() if guide['appid']>0 else retro.following()

def unlocks_of(c,guide):return {r['api']:r['at'] for r in c.execute("SELECT api,at FROM steam_unlocks WHERE appid=? AND api!=''",(guide['appid'],))} if guide else {}

def steam_rows(c,row):
 """(the guide's Steam list or None, the ones this person has unlocked)"""
 guide=steam.guide_map(guide_file(row)) if row['type']=='games' else None
 if not guide or not watching(guide):return guide,[]
 return guide,steam.earned(guide,again.counts(c,row['id'],unlocks_of(c,guide)))

def steam_guides():
 """{appid: [entries]} for guides that use Steam's own achievements."""
 if not PROFILE.on('achievements'):return {}
 found={}
 with db() as c:rows=c.execute("SELECT * FROM items WHERE type='games' AND walkthrough_dir IS NOT NULL").fetchall()
 for row in rows:
  guide=steam.guide_map(guide_file(row))
  if guide:found.setdefault(guide['appid'],[]).append(row)
 return found

def steam_update(appid,have,entries=None):
 """Record what Steam has, and tick it off everywhere. The first look at a game is what you already had, not news."""
 entries=steam_guides().get(appid,[]) if entries is None else entries;now=int(time.time())
 told=[]
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  known={r['api']:r['at'] for r in c.execute('SELECT api,at FROM steam_unlocks WHERE appid=?',(appid,))}
  # One name for each, however it's written: Steam's website and its files on this PC needn't agree on capitals.
  names={a.casefold():a for a in known}
  for entry in entries:
   for a in (steam.guide_map(guide_file(entry)) or {'achievements':[]})['achievements']:names[a['api'].casefold()]=a['api']
  have={names.get(a.casefold(),a):t for a,t in have.items()}
  fresh={a for a in have if a not in known or 0<known[a]<have[a]-120};news={a for a in fresh if '' in known and now-have[a]<7200}
  c.executemany('INSERT INTO steam_unlocks(appid,api,at) VALUES(?,?,?) ON CONFLICT DO UPDATE SET at=CASE WHEN excluded.at>0 THEN excluded.at ELSE at END',[(appid,'',now),*((appid,a,t) for a,t in have.items())])
  for entry in entries:
   row=c.execute('SELECT * FROM items WHERE id=?',(entry['id'],)).fetchone()
   if not row or not row['walkthrough_dir']:continue
   guide,rows=steam_rows(c,row);before=json.loads(row['guide_progress'] or 'null')
   if not rows:continue
   after=steam.merge(before,guide,rows)
   if after!=before:
    record_achievements(c,row['id'],after['achievements'])
    c.execute('UPDATE items SET guide_progress=? WHERE id=?',(json.dumps(after),row['id']));addguide.after_ticks(c,row['id'],after,'' not in known)
   for r in rows:
    if r['api'] in news:steam.add_news({'item':row['id'],'game':row['title'],**{k:r[k] for k in ('id','title','points','toast','at')}})
   if '' in known:told.append((row['id'],[(r['id'],r['title'],have.get(r['api']) or now) for r in rows if r['api'] in fresh]))
 for item,new in told:learn.ticked(item,new,by='steam' if appid>0 else 'retro')  # an unlock says exactly when something happened

def start_again(c,row,site):
 """This guide from nothing. What Steam or RetroAchievements has is filled in again right away, unless that starts anew too."""
 guide=steam.guide_map(guide_file(row)) if row['type']=='games' else None
 again.start(c,row,site,playsync.guide_map(guide_file(row)) if row['type']=='games' else None,unlocks_of(c,guide));refill(c,row['id'])

def refill(c,item_id):
 row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
 if row['type']=='shows':with_episodes(c,row);return
 guide,rows=steam_rows(c,row) if PROFILE.on('achievements') else (None,[]);before=json.loads(row['guide_progress'] or 'null')
 if rows and (after:=steam.merge(before,guide,rows))!=before:record_achievements(c,item_id,after['achievements']);c.execute('UPDATE items SET guide_progress=? WHERE id=?',(json.dumps(after),item_id))

def note_played(games):
 """Remember when Steam says each game was last played, so it can be offered even when Steam is out of reach."""
 with LOCK:
  days=json.loads(setting('steam_days') or '{}');new={**(days.get('played') or {}),**{str(g['appid']):g['played'] for g in games if g.get('played')}}
  if new!=days.get('played'):set_setting('steam_days',json.dumps({**days,'played':new}))

def known_days():
 """{entry: {'got', 'played'}} for games that are linked to Steam. Only the days we have."""
 days=json.loads(setting('steam_days') or '{}');out={}
 with db() as c:rows=c.execute('SELECT item_id,appid FROM steam_games').fetchall()
 for r in rows:
  found={k:days[k][str(r['appid'])] for k in ('got','played') if str(r['appid']) in (days.get(k) or {})}
  if found:out[str(r['item_id'])]=found
 return out

def day_added(row):
 """The day an entry was added here, by this PC's clock."""
 try:return datetime.fromisoformat(str(row['created_at']).replace(' ','T')[:19]+'+00:00').astimezone().strftime('%Y-%m-%d')
 except ValueError:return ''

def remove_files(rows):
 """The pictures and guides of entries that are gone. Anything another entry still uses stays."""
 for row in rows:
  if re.fullmatch('[a-f0-9]{36}',row['walkthrough_dir'] or ''):shutil.rmtree(WALKS/row['walkthrough_dir'],ignore_errors=True)
  drop_original(row['id']);playsync.put_runs(row['id'],None)
  for picture in {row['cover'],row['hero']}:
   name=Path(picture or 'x').name
   if not re.fullmatch(r'user-[a-f0-9]{32}\.\w+',name):continue
   with db() as c:used=c.execute('SELECT 1 FROM items WHERE cover=? OR hero=?',(picture,picture)).fetchone()
   if not used:(MEDIA/name).unlink(missing_ok=True)

def fill_started(c,before,fresh):
 """How many games the progress bar counts to. before: how many were still waiting when these joined."""
 row=c.execute("SELECT value FROM settings WHERE key='steam_fill'").fetchone();old=json.loads(row['value']) if row else {}
 c.execute("INSERT INTO settings(key,value) VALUES('steam_fill',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps({'total':(max(old.get('total',0),before) if before else 0)+fresh}),))

# ---------------------------------------------------------------- guides for many Steam games at once

def guide_job():
 """How far it is, and what came of the last lot."""
 job=json.loads(setting('guide_bulk') or '{}')
 with db() as c:rows=c.execute('SELECT q.state,q.note,q.folder,i.id,i.title,i.walkthrough_dir FROM guide_queue q JOIN items i ON i.id=q.item_id ORDER BY i.title COLLATE NOCASE').fetchall()
 mine=[r for r in rows if r['state']!='none' or r['note']==job.get('at')];of=lambda *s:[r for r in mine if r['state'] in s];names=lambda rows:[{'id':r['id'],'title':r['title']} for r in rows]
 return {'left':len(of('waiting','again')),'total':job.get('total',0),'made':len(of('made','remade')),'wider':names(r for r in of('made','remade') if r['note']=='wider'),'none':names(of('none')),'failed':names(of('failed')),
         'undo':sum(r['state']=='made' and r['folder']==r['walkthrough_dir'] for r in mine),'stuck':guide_maker.stuck,'at':job.get('at',''),'closed':job.get('closed') is True}

def attach_made(item_id,made,art):
 """Puts a finished guide on its game, unless something changed there in the meantime. Ticks from an earlier copy stay."""
 folder,entry=unpack_walkthrough(made['file'],base64.b64encode(made['html'].encode()).decode());old=None
 try:
  if art:put_art(WALKS/folder/entry,clean_art(art))
 except (ValueError,OSError):pass  # a guide without a picture is still a guide
 with LOCK,db() as c:
  c.execute('BEGIN IMMEDIATE');row=c.execute("SELECT i.*,q.state FROM items i JOIN guide_queue q ON q.item_id=i.id WHERE i.id=? AND i.type='games' AND q.state IN ('waiting','again')",(item_id,)).fetchone()
  again=bool(row) and row['state']=='again' and bool(row['walkthrough_dir']) and bool(bulk.ours(read_guide(row)))
  if row and (again or not row['walkthrough_dir']):
   old=row['walkthrough_dir'];c.execute('UPDATE items SET walkthrough_dir=?,walkthrough_entry=?,guide_progress=NULL WHERE id=?',(folder,entry,item_id))
   c.execute('UPDATE guide_queue SET state=?,note=?,folder=? WHERE item_id=?',('remade' if again else 'made','wider' if made['wider'] else '',folder,item_id));c.execute("INSERT INTO audit_log(event,item_id) VALUES('walkthrough-bulk',?)",(item_id,))
   kept=True
  else:c.execute("DELETE FROM guide_queue WHERE item_id=? AND state IN ('waiting','again')",(item_id,));kept=False  # it has a guide by now, or somebody pressed Stop
 gone=old if kept else folder
 if gone and re.fullmatch('[a-f0-9]{36}',gone):shutil.rmtree(WALKS/gone,ignore_errors=True)
 return kept

def read_guide(row):
 try:return guide_file(row).read_bytes()
 except (OSError,AttributeError):return b''

def guide_maker():
 """Makes the guides that are waiting, one by one. Closing the dashboard only pauses it."""
 misses=0;tries={};pause=float(os.environ.get('MEDIA_STEAM_PAUSE','.5'))
 while True:
  with db() as c:row=c.execute("SELECT q.appid,q.state,i.* FROM guide_queue q JOIN items i ON i.id=q.item_id WHERE q.state IN ('waiting','again') ORDER BY q.rowid LIMIT 1").fetchone()
  if not row:guide_maker.stuck='';misses=0;tries={};guide_maker.wake.wait(60);guide_maker.wake.clear();continue
  if not steam.ready():guide_maker.stuck='Steam isn’t connected. Connect it again and this carries on.';guide_maker.wake.wait(20);guide_maker.wake.clear();continue
  job=json.loads(setting('guide_bulk') or '{}');appid=row['appid'];state=note=''
  try:
   before=read_guide(row) if row['state']=='again' else b'';made=bulk.make(appid,row['title'],job,bulk.ours(before))
   was=guide_art(before);art=was if was and was.get('savedAt') else bulk.art(appid) if job.get('art') else None
   if attach_made(row['id'],made,art) and steam.sync_on() and PROFILE.on('achievements'):
    with db() as c:mine=c.execute('SELECT * FROM items WHERE id=?',(row['id'],)).fetchone()
    if mine:
     try:steam_update(appid,steam.unlocked(appid),[mine])  # what they had already is ticked right away
     except steam.SteamError:pass  # the guide is there; the usual check gets them later
   misses=0;guide_maker.stuck=''
  except steam.SteamError as error:
   if error.code==steam.NOTHING:state,note='none',job.get('at','')
   else:
    tries[appid]=tries.get(appid,0)+1;misses+=1
    if error.code>=400 and error.code not in (401,429) and tries[appid]>2:state='failed'  # this one game; out of reach or too busy is not its fault
    elif misses>1 or error.code in (401,429):guide_maker.stuck=str(error)
  except Exception as error:print('Making a guide failed:',type(error).__name__);state='failed'
  if state:
   with db() as c:c.execute("UPDATE guide_queue SET state=?,note=? WHERE item_id=? AND state IN ('waiting','again')",(state,note,row['id']))
  guide_maker.wake.wait(min(300,15*misses)*min(1,pause*2) if misses else pause);guide_maker.wake.clear()
guide_maker.wake=threading.Event();guide_maker.stuck=''

WAITING="SELECT COUNT(*) FROM steam_games WHERE details IN ('wikipedia','steam','facts','redo')"

def keep_picture(raw):
 name='user-'+secrets.token_hex(16)+('.jpg' if raw[:2]==b'\xff\xd8' else '.png' if raw[:4]==b'\x89PNG' else '.webp');(MEDIA/name).write_bytes(raw);return name
def drop_picture(name):
 if name and re.fullmatch(r'user-[a-f0-9]{32}\.\w+',name):(MEDIA/name).unlink(missing_ok=True)

def steam_covers():
 """Steam's own covers, for up to 40 games at once. None: nobody is waiting. True: Steam is out of reach for now."""
 with db() as c:
  c.execute("UPDATE steam_games SET details='facts' WHERE details='steam' AND item_id IN (SELECT id FROM items WHERE cover IS NOT NULL AND cover!='')")
  rows={r['appid']:r['item_id'] for r in c.execute("SELECT appid,item_id FROM steam_games WHERE details='steam' ORDER BY item_id LIMIT 40")}
 if not rows:return None
 away=False
 for appid,raw,again in steam.covers(list(rows),steam.ready(),covers.nearest(PROFILE.get()['covers'],'games')=='wide'):  # nothing is asked of Steam itself after disconnecting
  if again:away=True;continue
  name=keep_picture(raw) if raw else None
  with db() as c:
   # The entry may have been deleted, or given another cover, while this one was on its way.
   if name and c.execute("UPDATE items SET cover=? WHERE id=? AND (cover IS NULL OR cover='')",('/static/assets/'+name,rows[appid])).rowcount:name=None
   c.execute("UPDATE steam_games SET details='facts' WHERE item_id=? AND details='steam'",(rows[appid],))
  drop_picture(name)
 return away

def steam_filler():
 """Looks up the games a Steam import added. First the covers, straight from Steam and several at a time. Then the facts, from
 Wikipedia and slowly, so nobody's website is flooded; there one request asks about many games.

 details: 'steam' while waiting for Steam's cover, then 'facts'. 'wikipedia' takes that one's cover first. 'redo' is for games added by
 1.6.0, which took the first cover Wikipedia had. Then 'exact' or 'none'. Only empty fields are filled in. A redo replaces what the
 import itself wrote, and only in entries nobody has touched since.
 """
 misses=0;pause=lambda usual:float(os.environ.get('MEDIA_STEAM_PAUSE',usual))
 while True:
  try:away=steam_covers()
  except Exception as e:print('Loading covers failed:',type(e).__name__);away=True
  if away:
   misses+=1;steam_filler.stuck=misses>1
   if misses<8:time.sleep(min(600,15*misses));continue
   with db() as c:c.execute("UPDATE steam_games SET details='facts' WHERE details='steam'")
  if away is not None:misses=0;steam_filler.stuck=False;continue
  with db() as c:rows=c.execute("SELECT s.appid,s.details,i.*,i.updated_at=i.created_at AS untouched FROM steam_games s JOIN items i ON i.id=s.item_id WHERE s.details IN ('wikipedia','facts','redo') ORDER BY s.item_id LIMIT 16").fetchall()
  if not rows:steam_filler.wake.wait(60);steam_filler.wake.clear();continue
  try:ready=lookup.steam_batch([r['appid'] for r in rows],min(1,pause('1')))
  except lookup.Busy as busy:  # it said so four times: leave it alone for longer
   misses=min(misses+1,8);steam_filler.stuck=True;steam_filler.wake.wait(min(600,max(busy.wait,60*misses)));steam_filler.wake.clear();continue
  except Exception:ready=None  # one at a time then, which also tells whether it can be reached at all
  if ready:misses=0
  for row in rows:
   redo=row['details']=='redo' and bool(row['untouched'])
   try:found=steam.details(row['title'],row['appid'],row['details'] if row['details'] in ('wikipedia','facts') else 'steam',bool(row['cover']) and not redo,ready)
   except Exception as e:print('Looking up a game failed:',type(e).__name__);found={'attrs':{},'cover':None,'again':'','asked':True}
   retry=bool(found['again']) and misses<8;misses=misses+1 if found['again'] else 0;steam_filler.stuck=retry and misses>1
   spare=name=keep_picture(found['cover']) if found['cover'] and not (retry and redo) else None
   with db() as c:
    c.execute('BEGIN IMMEDIATE');now=c.execute('SELECT attrs,cover,updated_at=created_at AS untouched FROM items WHERE id=?',(row['id'],)).fetchone()
    if now:
     replace=redo and bool(now['untouched']);attrs=json.loads(now['attrs'] or '{}')
     attrs.update({k:v for k,v in clean_attrs(found['attrs']).items() if replace or not str(attrs.get(k) or '').strip()})
     cover=now['cover']
     if name and (replace or not cover):cover='/static/assets/'+name;spare=Path(now['cover']).name if now['cover'] else None
     c.execute('UPDATE items SET attrs=?,cover=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),cover,row['id']))
     if not retry:c.execute('UPDATE steam_games SET details=? WHERE item_id=?',('exact' if found['attrs'] or cover else 'none',row['id']))
   drop_picture(spare)
   if retry:time.sleep(min(600,30*misses));break
   if found['asked']:time.sleep(pause('1.5'))
   with db() as c:
    if c.execute("SELECT 1 FROM steam_games WHERE details='steam' LIMIT 1").fetchone():break  # another import: its covers go first
  else:
   if ready:time.sleep(pause('1.5'))
steam_filler.wake=threading.Event();steam_filler.stuck=False

def new_hours(owned):
 """Hours that Steam wrote follow Steam. A number someone typed or cleared is theirs, and is never replaced."""
 played={g['appid']:h for g in owned if (h:=steam.hours(g['minutes']))};n=0
 with LOCK,db() as c:
  c.execute('BEGIN IMMEDIATE')
  for r in c.execute('SELECT s.item_id,s.appid,s.hours,i.attrs FROM steam_games s JOIN items i ON i.id=s.item_id').fetchall():
   now=played.get(r['appid']);attrs=json.loads(r['attrs'] or '{}')
   if not now or now==r['hours'] or str(attrs.get('length') or '').strip()!=(r['hours'] or ''):continue
   attrs['length']=now;n+=1
   c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),r['item_id']));c.execute('UPDATE steam_games SET hours=? WHERE item_id=?',(now,r['item_id']))
 return n

def steam_hours():
 """Asks Steam for everyone's hours when the dashboard starts and every quarter of an hour: one request for all games."""
 while True:
  if steam.ready():
   try:
    owned=steam.games(fresh=True);note_played(owned)
    if steam.hours_on():new_hours(owned)
   except Exception:pass  # asked again next time, or when the Steam page is opened
  steam_hours.wake.wait(900);steam_hours.wake.clear()
steam_hours.wake=threading.Event()

def several_filler():
 """Covers and details for entries that were added together, one at a time. Only empty fields, and never what someone changed since."""
 misses=0
 while True:
  with db() as c:
   c.execute('DELETE FROM to_fill WHERE item_id NOT IN (SELECT id FROM items)')
   row=c.execute('SELECT f.found,f.season,i.* FROM to_fill f JOIN items i ON i.id=f.item_id ORDER BY f.item_id LIMIT 1').fetchone()
  if not row:several_filler.stuck=False;several_filler.wake.wait(60);several_filler.wake.clear();continue
  try:
   found=row['found'] if row['found']!='?' else several.surely(row['type'],row['title'])
   got=several.fill(row['type'],row['title'],found,row['season'],bool(row['cover'])) if found else {'attrs':{},'cover':None,'again':''}
  except ValueError as e:got={'attrs':{},'cover':None,'again':str(e) if re.search('limiting|busy|reach',str(e)) else ''}
  except Exception as e:print('Looking up an entry failed:',type(e).__name__);got={'attrs':{},'cover':None,'again':''}
  retry=bool(got['again']) and misses<8;misses=misses+1 if got['again'] else 0;name=None;several_filler.stuck=retry and misses>1
  if got['cover']:
   ext='jpg' if got['cover'][:2]==b'\xff\xd8' else 'png' if got['cover'][:4]==b'\x89PNG' else 'webp'
   name='user-'+secrets.token_hex(16)+'.'+ext;(MEDIA/name).write_bytes(got['cover'])
  spare=name
  with db() as c:
   c.execute('BEGIN IMMEDIATE');now=c.execute('SELECT attrs,cover FROM items WHERE id=?',(row['id'],)).fetchone()
   if now:
    attrs=json.loads(now['attrs'] or '{}');attrs.update({k:v for k,v in clean_attrs(got['attrs']).items() if not str(attrs.get(k) or '').strip()});cover=now['cover']
    if name and not cover:cover='/static/assets/'+name;spare=None
    c.execute('UPDATE items SET attrs=?,cover=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),cover,row['id']))  # updated_at stays, so Undo still knows it is untouched
   if not retry:
    c.execute('DELETE FROM to_fill WHERE item_id=?',(row['id'],))
    if now and not cover:c.execute("UPDATE settings SET value=json_set(value,'$.none',json_extract(value,'$.none')+1) WHERE key='several_fill'")
  if spare:(MEDIA/spare).unlink(missing_ok=True)
  time.sleep(min(600,20*misses) if retry else float(os.environ.get('MEDIA_STEAM_PAUSE','.4' if row['type']=='shows' else '2')))  # Wikipedia likes it slower
several_filler.wake=threading.Event();several_filler.stuck=False
def fill_later(c,item_id):
 """A game that came in with its guide has only a name. The rest is looked up quietly, and only what is surely the same one."""
 c.execute("INSERT OR IGNORE INTO to_fill(item_id,found,season) VALUES(?,'?',NULL)",(item_id,));several_filler.wake.set()

WAITING_NOW=('Wishlist','Up Next')
def season_of(attrs):n=str(attrs.get('series_number') or '').strip();return int(n) if attrs.get('scope','One season' if n else '')=='One season' and n.isdigit() else None
def release_country():return PROFILE.get()['calendar']['country']
def releases_due(c,fresh=False):
 """Entries whose dates have to be looked up now: new ones on a waiting list straight away, the rest as often as was chosen."""
 every=layout.EVERY[PROFILE.get()['calendar']['every']];country=release_country();now=int(time.time());out=[]
 if not every and not fresh:return []
 sample=samples.ids(c)
 for row in c.execute("SELECT i.*,r.looked_for,r.checked,r.events FROM items i LEFT JOIN releases r ON r.item_id=i.id WHERE i.type IN ('games','books','movies','shows') ORDER BY i.id DESC").fetchall():
  attrs=json.loads(row['attrs'] or '{}')
  if row['id'] in sample or row['type'] not in PROFILE.get()['libraries'] or attrs.get('release_date') or like(attrs.get('status')) not in WAITING_NOW or row['type']=='shows' and row['guide_progress'] and '"mode": "episodes"' in row['guide_progress']:continue
  key=releases.key(row,attrs,season_of(attrs),country)
  if row['looked_for']!=key or (fresh and now-row['checked']>60) or now-row['checked']>=every and not releases.settled(json.loads(row['events'])):out.append((row,attrs,key))
 return out
def guides_due(c,fresh=False):
 """Episode guides whose list may have grown, for every show that wasn't given up on."""
 if not layout.EVERY[PROFILE.get()['calendar']['every']] and not fresh:return []
 out=[]
 for row in c.execute("SELECT * FROM items WHERE type='shows' AND walkthrough_dir IS NOT NULL").fetchall():
  if like(json.loads(row['attrs'] or '{}').get('status'))=='Abandoned':continue
  try:data=episodes.read(guide_file(row).read_bytes())
  except OSError:continue
  if data and episodes.stale(data):out.append(row['id'])
 return out
def release_watcher():
 """Keeps the calendar right, quietly: one question at a time, and it waits when a website is busy."""
 pause=float(os.environ.get('MEDIA_STEAM_PAUSE','2'))
 while True:
  fresh,release_watcher.fresh=release_watcher.fresh,False;stuck=False
  try:
   with db() as c:todo=releases_due(c,fresh)
   release_watcher.left=len(todo)
   for row,attrs,key in todo:
    try:events=releases.find(row,attrs,season_of(attrs),release_country(),artwork.key_for('tmdb'))
    except ValueError as e:
     if re.search('limiting|busy|reach',str(e)):stuck=True;break
     events=[]
    except Exception as e:print('Looking up a release date failed:',type(e).__name__);events=[]
    with db() as c:
     if c.execute('SELECT 1 FROM items WHERE id=?',(row['id'],)).fetchone():c.execute('INSERT OR REPLACE INTO releases(item_id,looked_for,checked,events) VALUES(?,?,?,?)',(row['id'],key,int(time.time()),json.dumps(events,ensure_ascii=False)))
    release_watcher.left-=1;time.sleep(pause if row['type']!='shows' else pause/3)
   # Guides take their day from themselves: each asks at most once a day. With "once a week" the whole round waits.
   last=int(setting('guides_checked') or 0)
   if not stuck and (fresh or time.time()-last>=min(layout.EVERY[PROFILE.get()['calendar']['every']] or 1,12*3600)):
    with db() as c:due=guides_due(c,fresh)
    if PROFILE.get()['calendar']['every']!='week' or fresh or time.time()-last>=7*24*3600:
     for item_id in due:
      try:renew_episodes(item_id)
      except ValueError as e:
       if re.search('limiting|reach',str(e)):stuck=True;break
     if not stuck:set_setting('guides_checked',int(time.time()))
   if not stuck:set_setting('releases_checked',int(time.time()))
   with db() as c:c.execute('DELETE FROM releases WHERE item_id NOT IN (SELECT id FROM items)')
  except sqlite3.Error as e:print('The calendar could not be brought up to date:',repr(e))
  release_watcher.stuck=stuck;release_watcher.left=0 if not stuck else release_watcher.left;release_watcher.wake.wait(600);release_watcher.wake.clear()
release_watcher.wake=threading.Event();release_watcher.fresh=False;release_watcher.stuck=False;release_watcher.left=0

def calendar_events():
 """Everything with a day: episodes from the guides, and releases of what is on a waiting list, up next or dated by hand."""
 out=[];now=datetime.now().astimezone();since=(now.date()-timedelta(days=400)).isoformat()
 with db() as c:rows=c.execute("SELECT i.*,r.events AS found FROM items i LEFT JOIN releases r ON r.item_id=i.id WHERE i.type IN ('games','books','movies','shows')").fetchall()
 for row in rows:
  if row['type'] not in PROFILE.get()['libraries']:continue
  attrs=json.loads(row['attrs'] or '{}');state=like(attrs.get('status'));base={'item':row['id'],'type':row['type'],'title':row['title']}
  if state=='Abandoned':continue
  data=None
  if row['type']=='shows' and row['walkthrough_dir'] and row['guide_progress'] and '"mode": "episodes"' in row['guide_progress']:
   try:data=episodes.read(guide_file(row).read_bytes())
   except OSError:data=None
  if data:
   done=episodes.ticks(data,json.loads(row['guide_state'] or '{}'))
   for e in data['episodes']:
    if e['date']>=since and e['date']:out.append({**base,'date':e['date'],'kind':'episode','id':e['id'],'s':e['s'],'n':e['n'],'what':e['title'],'first':e['n']==1,'seen':e['id'] in done,'out':episodes.is_out(e,now)})
   continue
  mine=str(attrs.get('release_date') or '')
  if releases.PARTIAL.fullmatch(mine):out.append({**base,'date':mine,'kind':'release','what':'Out','own':True});continue
  if state not in (*WAITING_NOW,'In-Progress') or not row['found']:continue
  for e in json.loads(row['found']):
   if e['date'][:4]>=since[:4] and (len(e['date'])<10 or e['date']>=since):out.append({**base,'date':e['date'],'kind':'release','what':e['what'],'name':e.get('title','')})
 return sorted(out,key=lambda e:(e['date'],e['title'],e.get('s') or 0,e.get('n') or 0))
def unwatched():
 """Per show the one episode to watch now, never the whole list."""
 out=[]
 with db() as c:rows=c.execute("SELECT * FROM items WHERE type='shows' AND walkthrough_dir IS NOT NULL ORDER BY id").fetchall()
 for row in rows:
  state=like(json.loads(row['attrs'] or '{}').get('status'))
  if state=='Abandoned':continue
  try:data=episodes.read(guide_file(row).read_bytes())
  except OSError:continue
  if not data:continue
  storage=json.loads(row['guide_state'] or '{}');up=episodes.upcoming(data,storage);done=len(episodes.ticks(data,storage))
  if up:e=up['next'];out.append({'item':row['id'],'left':up['left'],'done':done,'total':len(data['episodes']),'status':state,'next':{k:e.get(k) for k in ('id','s','n','title','date','about','min')}})
 return out
def several_filling():
 with db() as c:left=c.execute('SELECT COUNT(*) FROM to_fill f JOIN items i ON i.id=f.item_id').fetchone()[0]
 job=json.loads(setting('several_fill') or '{}');return {'left':left,'total':max(left,job.get('total',0)),'none':job.get('none',0),'stuck':several_filler.stuck and left>0}
def tab_icons():
 """The dashboard's own icon for a guide's tab. The look is in the address, so new colours show there too."""
 key=icons.key(PROFILE) or PROFILE.icon('svg').stem
 return f'<link rel="icon" type="image/svg+xml" href="/static/favicon.svg?v={key}"><link rel="icon" sizes="32x32" href="/static/favicon.ico?v={key}"><link rel="apple-touch-icon" href="/static/apple-touch-icon.png?v={key}">'

def not_for_me():
 """{library: [{'title', 'year'}]} that somebody said isn't for them, so it's never suggested again."""
 try:kept=json.loads(setting('not_for_me') or '{}')
 except ValueError:kept={}
 return {k:[x for x in v if isinstance(x,dict) and isinstance(x.get('title'),str)] for k,v in kept.items() if isinstance(v,list)} if isinstance(kept,dict) else {}
def not_for_me_change(kind,add=(),drop=()):
 kept=not_for_me();gone={importer.same_title(str(t)) for t in drop};rows=[x for x in kept.get(kind,[]) if importer.same_title(x['title']) not in gone]
 for x in add:
  title=' '.join(str(x.get('title') if isinstance(x,dict) else x or '').split())[:300];year=str(x.get('year') or '') if isinstance(x,dict) else ''
  if title and all(importer.same_title(y['title'])!=importer.same_title(title) for y in rows):rows.append({'title':title,'year':year if re.fullmatch(r'\d{4}',year) else ''})
 kept[kind]=rows[-1000:];set_setting('not_for_me',json.dumps({k:v for k,v in kept.items() if v},ensure_ascii=False));return kept[kind]
def already_here(kind,title):
 """{'whole': bool, 'seasons': [numbers]} of this title in the library. Samples don't count."""
 out={'whole':False,'seasons':[]};same=importer.same_title(title)
 with db() as c:
  sample=samples.ids(c)
  for r in c.execute('SELECT id,title,attrs FROM items WHERE type=?',(kind,)):
   if r['id'] in sample or importer.same_title(r['title'])!=same:continue
   number=str(json.loads(r['attrs'] or '{}').get('series_number') or '').strip() if kind=='shows' else ''
   if number.isdigit():out['seasons'].append(int(number))
   else:out['whole']=True
 return out

def write_backup(target,wishlist=None):
 """Everything needed to put this dashboard back: entries, artwork, guides and progress. No sign-ins, keys or friend secrets."""
 with tempfile.TemporaryDirectory(prefix='media-dashboard-') as temp:
  snapshot=Path(temp)/'media.sqlite3'
  source=db();dest=sqlite3.connect(snapshot)
  try:source.backup(dest)
  finally:source.close();dest.close()
  d=sqlite3.connect(snapshot)
  try:
   d.execute('DELETE FROM sessions');d.commit()
   d.execute('PRAGMA wal_checkpoint(TRUNCATE)');d.execute('PRAGMA journal_mode=DELETE')
  finally:d.close()
  part=target.with_name(target.name+'.part')
  with zipfile.ZipFile(part,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3,allowZip64=True) as zz:
   zz.write(snapshot,'data/media.sqlite3')
   for extra in [PROFILE.file,*(PROFILE.images.glob('avatar-*'))]:
    if extra.is_file():zz.write(extra,'data/'+extra.relative_to(DATA).as_posix())
   # Friend links hold shared secrets, so they are left out: re-link friends after a restore.
   for art in MEDIA.iterdir():
    if art.is_file():zz.write(art,'data/assets/'+art.name)
   for doc in WALKS.rglob('*'):
    if doc.is_file():zz.write(doc,'data/'+doc.relative_to(DATA).as_posix())
   if wishlist and wishlist.is_file():zz.write(wishlist,'wishlist-data.json')
   zz.writestr('HOW-TO-RESTORE.txt','1. Install Your Media Dashboard, open its Control panel from the Start menu and press Stop.\r\n2. Press "Show folder" there, and open the folder called "data".\r\n3. Copy everything inside this backup\'s "data" folder into it, replacing what is there. If you see media.sqlite3-wal or media.sqlite3-shm, delete those two.\r\n4. Press Start. Your password is the one you had when you made this backup.\r\n'+('\r\nYour Wishlist: open it, go to Settings, press "Restore a backup" and choose wishlist-data.json from here.\r\n' if wishlist else ''))
  os.replace(part,target)

def is_private(attrs):return isinstance(attrs,dict) and attrs.get('private')=='yes'
def private_ids(c):
 out=set()
 for r in c.execute("SELECT id,attrs FROM items WHERE attrs LIKE '%\"private\"%'"):
  try:
   if is_private(json.loads(r['attrs'])):out.add(r['id'])
  except (ValueError,TypeError):pass
 return out
def libraries_for(friend):
 """What I share with this friend, of what is switched on. A friend without a choice of their own gets everything."""
 chosen=friend.get('shares');return [k for k in PROFILE.get()['libraries'] if not isinstance(chosen,list) or k in chosen]+[l['id'] for l in own_for(friend)]
def own_for(friend):
 """Libraries I made myself that this friend gets: only those ticked for them."""
 chosen=friend.get('own') if isinstance(friend.get('own'),list) else [];return [l for l in PROFILE.get()['own'] if not l['off'] and l['id'] in chosen]
def chosen_own(value):
 return [l['id'] for l in PROFILE.get()['own'] if l['id'] in value] if isinstance(value,list) else []
def kept_from(friend,item_id):
 """True when this friend has no business with that entry, whatever they ask for."""
 with db() as c:
  row=c.execute('SELECT type,attrs FROM items WHERE id=?',(item_id,)).fetchone()
 if not row or row['type'] not in libraries_for(friend):return True
 try:return is_private(json.loads(row['attrs'] or '{}'))
 except ValueError:return True
def chosen_libraries(value):
 if value is None:return None
 if not isinstance(value,list) or any(k not in ('games','books','movies','shows') for k in value):raise ValueError('Choose libraries from the list.')
 return [k for k in ('games','books','movies','shows') if k in value]

def shared_cover(item_id):
 # Only cover artwork of entries in the shared libraries, never any other file.
 with db() as c:
  row=c.execute("SELECT type,cover FROM items WHERE id=?",(item_id,)).fetchone()
 if not row or not known_type(row['type']) or row['type'] in ALLOWED_TYPES and row['type'] not in PROFILE.get()['libraries']:return None
 row=(row['cover'],)
 if not row or not row[0]:return None
 cover=row[0]
 if not isinstance(cover,str) or not re.fullmatch(r'/static/assets/[A-Za-z0-9_.-]+\.(?:webp|png|jpg|jpeg|gif)',cover,re.I):return None
 asset=(MEDIA/cover.rsplit('/',1)[-1]).resolve()
 if asset.parent!=MEDIA.resolve() or not asset.is_file() or asset.stat().st_size>6*1024*1024:return None
 return asset


def v71_guide_overall_pct(progress):
 """Return real all-objective guide completion, or None when unreported."""
 if not isinstance(progress,dict):return None
 score=progress.get('gamerscore')
 def ratio(c):
  return isinstance(c,dict) and type(c.get('done')) is int and type(c.get('total')) is int and c['total']>0 and 0<=c['done']<=c['total']
 def pct(done,total):return int(math.floor(100*done/total+1e-9))
 if isinstance(score,dict):
  objectives=score.get('objectives')
  if isinstance(objectives,dict) and type(objectives.get('completed')) is int and type(objectives.get('total')) is int and objectives['total']>0 and 0<=objectives['completed']<=objectives['total']:
   return pct(objectives['completed'],objectives['total'])
 valid_score=(isinstance(score,dict) and type(score.get('earned')) in (int,float) and type(score.get('total')) in (int,float) and math.isfinite(score['earned']) and math.isfinite(score['total']) and score['total']>0 and 0<=score['earned']<=score['total'])
 counts=[c for c in (progress.get('core'),progress.get('optional')) if ratio(c)]
 optional_pct=progress.get('optional_pct')
 if len(counts)==1 and type(optional_pct) is int and 0<=optional_pct<=100 and not ratio(progress.get('optional')) and valid_score:
  return pct(score['earned'],score['total'])
 if counts:return pct(sum(c['done'] for c in counts),sum(c['total'] for c in counts))
 if valid_score:return pct(score['earned'],score['total'])
 core_pct=progress.get('core_pct')
 if type(core_pct) is int and 0<=core_pct<=100 and type(optional_pct) is not int:return core_pct
 return None

# What a linked friend may see of this library. Notes stay private unless switched on in Settings.
def library_snapshot(leave_out=(),libraries=None):
 profile=PROFILE.get();allowed=set(profile['libraries'] if libraries is None else libraries);scores=PROFILE.on('achievements')
 with db() as cx:
  rows=cx.execute("SELECT id,type,title,attrs,cover,walkthrough_dir,walkthrough_entry,guide_progress,created_at FROM items WHERE type IN ('games','books','movies','shows') ORDER BY id DESC LIMIT 10000").fetchall()
 out=[]
 for row in rows:
  if row['type'] not in allowed or row['id'] in leave_out:continue
  try:
   attrs=json.loads(row['attrs'] or '{}')
   if not isinstance(attrs,dict):attrs={}
  except (ValueError,TypeError):attrs={}
  try:
   progress=json.loads(row['guide_progress'] or '{}')
   if not isinstance(progress,dict):progress={}
  except (ValueError,TypeError):progress={}
  gs=progress.get('gamerscore');score=None
  if scores and row['type']=='games' and row['walkthrough_dir'] and isinstance(gs,dict):
   e,t=gs.get('earned'),gs.get('total')
   if type(e) in (int,float) and type(t) in (int,float) and math.isfinite(e) and math.isfinite(t) and 0<=e<=t and t>0:
    score={'earned':round(e,3),'total':round(t,3)}
  item={'id':row['id'],'type':row['type'],'title':str(row['title'])[:300],
        'guide_entry':row['walkthrough_entry'] or '','cover':bool(row['cover']),'cover_v':hashlib.sha256(row['cover'].encode()).hexdigest()[:10] if row['cover'] else '','has_walkthrough':bool(row['walkthrough_dir'] and row['walkthrough_entry']),'score':score,
        'completion_pct':v71_guide_overall_pct(progress) if row['type']=='games' and row['walkthrough_dir'] and row['walkthrough_entry'] else None,
        'created_at':str(row['created_at'] or '')}
  for name in ('status','creator','genre','platform','year','rating','length','start_date','completed_date','stopped_date')+(('notes',) if profile['share_notes'] else ()):
   value=attrs.get(name)
   item[name]=str(value)[:2500] if isinstance(value,(str,int,float)) else ''
  item['status_like']=like(item['status'])
  if row['type']=='shows':item.update({k:str(attrs.get(k) or '')[:80] for k in ('scope','series_number')})  # which season it is
  out.append(item)
 return out

# Checkbox interactions are blocked in the companion iframe. Scripted navigation and
# expansion can still work; the parent deliberately has no saving message listener.
FRIEND_PREVIEW_LOCK = r'''<script>
document.addEventListener('click',function(e){
 const el=e.target;
 if(!el||!el.closest)return;
 const target=el.closest('input[type="checkbox"],label');
 if(!target)return;
 if(target.matches('input[type="checkbox"]') || (target.matches('label') && (target.querySelector('input[type="checkbox"]') || (target.htmlFor && document.getElementById(target.htmlFor)?.type==='checkbox')))){
  e.preventDefault();e.stopImmediatePropagation();
 }
},true);
</script>'''

def adapted_script(content):
 try:script=content.decode('utf-8')
 except UnicodeDecodeError:return content
 script=re.sub(r'(?:window|globalThis)\.localStorage(?=\.)','guideStore',script)
 return re.sub(r'(?<![\w.])localStorage(?=\.)','guideStore',script).encode('utf-8')

def shared_guide(item_id,relative):
 """A file of one of MY walkthroughs, prepared for a friend to look at. Read-only by construction."""
 with db() as c:row=c.execute("SELECT id,type,walkthrough_dir,walkthrough_entry,guide_state FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone()
 if not row or row['type'] not in PROFILE.get()['libraries'] or not re.fullmatch('[a-f0-9]{36}',row['walkthrough_dir'] or ''):return None
 folder=(WALKS/row['walkthrough_dir']).resolve();target=(folder/relative).resolve()
 if not target.is_relative_to(folder) or not target.is_file() or target.suffix.lower() not in WALK_EXT or target.stat().st_size>12*1024*1024:return None
 content=target.read_bytes()
 if target.suffix.lower() in ('.html','.htm'):
  content=adapted_guide_page(content,row)
  try:content=re.sub(r'(?i)</head\s*>',lambda m:FRIEND_PREVIEW_LOCK+m.group(0),content.decode('utf-8'),count=1).encode('utf-8')
  except UnicodeDecodeError:pass
 elif target.suffix.lower()=='.js':content=adapted_script(content)
 return content

def guide_copy(item_id):
 """One of MY walkthroughs for a friend to keep: the files as they are, never my ticks or score."""
 profile=PROFILE.get()
 with db() as c:row=c.execute("SELECT type,walkthrough_dir FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone();sample=samples.ids(c)
 if not profile['share_guides'] or not row or item_id in sample or row['type'] not in profile['libraries'] or not re.fullmatch('[a-f0-9]{36}',row['walkthrough_dir'] or ''):return None
 folder=WALKS/row['walkthrough_dir'];out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for file in sorted(folder.rglob('*')):
   if file.is_file() and not file.is_symlink() and file.suffix.lower() in WALK_EXT:z.write(file,file.relative_to(folder).as_posix())
 if out.tell()>MAX_GUIDE:raise PeerError('That walkthrough is too large to copy.')
 return out.getvalue()

def mine_like(c,entries):
 """For each of a friend's entries, the id of the same thing in my own library. Sample entries don't count."""
 sample=samples.ids(c);have={}
 for r in c.execute("SELECT id,type,title,attrs FROM items WHERE type IN ('games','books','movies','shows') ORDER BY id"):
  if r['id'] not in sample:have.setdefault(importer.entry_key(r['type'],r['title'],json.loads(r['attrs'] or '{}').get('series_number')),r['id'])
 return [have.get(importer.entry_key(e.get('type'),str(e.get('title') or ''),e.get('series_number'))) for e in entries]

def add_from_friend(fid,d):
 """Copy one entry from a friend's library into mine. What I already have is only filled in where it is empty."""
 entry=next((i for i in (PEERS.snapshot_of(fid) or {}).get('library',[]) if type(d.get('id')) is int and i.get('id')==d['id']),None)
 if not entry:raise ValueError('Your friend no longer has that entry.')
 kind,title=entry.get('type'),str(entry.get('title') or '').strip()[:300]
 if kind not in PROFILE.get()['libraries'] or not title:raise ValueError('Switch that library on in Settings → You first.')
 status=str(d.get('status') or '')  # left out: Backlog for something new, unchanged for what I have
 if status and status not in (*shelf.STATUSES,*shelf.WAITING.values()) and status not in [s['name'] for s in every_status()]:raise ValueError('Choose a status from the list.')
 wants=lambda k:d.get(k) is True
 # Hours and dates come along when it was done together. Their rating never does. Pages are the book's.
 take=(['creator','genre','year']+(['length'] if kind=='books' else []) if wants('details') else [])+(['platform'] if wants('platform') else [])+(['notes'] if wants('notes') else [])+(['length'] if wants('hours') and kind!='books' else [])+(['start_date','completed_date','stopped_date'] if wants('dates') else [])+(['scope','series_number'] if kind=='shows' else [])
 fresh=clean_attrs({k:entry.get(k) for k in take if str(entry.get(k) or '').strip()})
 with db() as c:
  known=mine_like(c,[entry])[0];row=c.execute('SELECT * FROM items WHERE id=?',(known,)).fetchone() if known else None
 problem='';folder=page=cover=None
 if wants('guide') and entry.get('has_walkthrough') and kind in ('games','shows') and not (row and row['walkthrough_dir']):
  try:folder,page=unpack_walkthrough('guide.zip',base64.b64encode(PEERS.copy(fid,entry['id'])).decode())
  except (PeerError,ValueError) as error:problem=str(error)
 if wants('cover') and entry.get('cover') and not (row and row['cover']):
  art=PEERS.art(fid,entry['id'])
  if art and art[1] and len(art[0])<=6*1024*1024:cover=store_image(f'data:{art[1]};base64,'+base64.b64encode(art[0]).decode())
 with LOCK,db() as c:
  c.execute('BEGIN IMMEDIATE')
  if row:row=c.execute('SELECT * FROM items WHERE id=?',(row['id'],)).fetchone()
  if row:
   attrs=json.loads(row['attrs'] or '{}');attrs.update({k:v for k,v in fresh.items() if not str(attrs.get(k) or '').strip()})
   if status:attrs['status']=shelf.fit(status,kind)
   c.execute('UPDATE items SET attrs=?,cover=COALESCE(cover,?),walkthrough_dir=COALESCE(walkthrough_dir,?),walkthrough_entry=COALESCE(walkthrough_entry,?),updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(attrs,ensure_ascii=False),cover,folder,page,row['id']));item_id=row['id']
  else:
   item_id=c.execute('INSERT INTO items (type,title,attrs,cover,walkthrough_dir,walkthrough_entry) VALUES(?,?,?,?,?,?)',(kind,title,json.dumps(fitted(kind,{**fresh,'status':status or 'Backlog'}),ensure_ascii=False),cover,folder,page)).lastrowid
  c.execute("INSERT INTO audit_log(event,item_id) VALUES('copy-from-friend',?)",(item_id,))
  if folder:with_episodes(c,c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone())
  saved=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
 if folder:steam.WAKE.set()
 return {'item':item_json(saved),'already':bool(row),'guide':bool(folder),'problem':problem,'art_wanted':bool(folder) and kind=='games' and guide_art((WALKS/folder/page).read_bytes())=={}}

def bring_from_friend(friend,asked,packet):
 """Makes sure I have what a friend wants to link with me, with a guide to tick in. Returns my entry."""
 fid,item=friend['id'],asked['mine'];who=friend['gamertag'] or friend['name'];kind=packet['type'];problem=''
 if kind not in PROFILE.get()['libraries']:raise ValueError('Switch that library on in Settings → You first.')
 if not item or kind!='movies' and asked['fit']=='none':
  if any(isinstance(i,dict) and i.get('id')==packet['item'] for i in (PEERS.snapshot_of(fid) or {}).get('library',[])):
   made=add_from_friend(fid,{'id':packet['item'],'details':True,'cover':True,'guide':True});item=made['item']['id'];problem=made['problem']
  elif not item:raise ValueError(f'{who}’s dashboard hasn’t sent that entry yet. Try again in a minute.')
 with db() as c:row=c.execute('SELECT * FROM items WHERE id=?',(item,)).fetchone()
 g=packet['guide']
 if kind=='shows' and not row['walkthrough_dir'] and g and g['kind']=='shows':  # every episode guide can be made here as well, with the same numbers
  try:save_episodes(item,episodes.make(episodes.tidy({'id':g['maze'],'seasons':g['seasons'],'specials':g['specials'],'fresh':True}))['html'],False)
  except (ValueError,OSError):pass  # it can still be added later: until then the ticks wait
 return item
def friends_guide(d):
 """The very guide a friend has for something we link, in place of mine. What was ticked in mine is kept, as with any new guide."""
 link=next((l for l in TOGETHER.page()['links'] if l['id']==d.get('id') and l['state']=='on'),None);packet=(TOGETHER.told(link['friend']) or {}).get(link['id']) if link else None
 if not packet or not packet['guide']:raise ValueError('Your friend has no guide for this one yet.')
 folder,page=unpack_walkthrough('guide.zip',base64.b64encode(PEERS.copy(link['friend'],packet['item'])).decode())
 with LOCK,db() as c:
  c.execute('BEGIN IMMEDIATE');row=c.execute('SELECT * FROM items WHERE id=?',(link['item'],)).fetchone()
  try:before=guide_file(row).read_bytes()
  except (OSError,AttributeError):before=b''
  now=(WALKS/folder/page).read_bytes();same=not before or guide_code(before)==guide_code(now)
  if before and same and guide_art(now)=={}:put_on(WALKS/folder/page,before,guide_file(row))
  c.execute('UPDATE items SET walkthrough_dir=?,walkthrough_entry=?,guide_progress=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(folder,page,row['guide_progress'] if same else None,row['id']))
  if row['type']=='shows':with_episodes(c,c.execute('SELECT * FROM items WHERE id=?',(row['id'],)).fetchone())
  c.execute("INSERT INTO audit_log(event,item_id) VALUES('walkthrough-upload',?)",(row['id'],));old=row['walkthrough_dir']
 if old and re.fullmatch('[a-f0-9]{36}',old):shutil.rmtree(WALKS/old,ignore_errors=True)
 drop_original(link['item']);steam.WAKE.set();TOGETHER.arrived(link['friend']);PEERS.wake.set()

def own_snapshot(friend,hidden):
 """The libraries of my own that this friend gets, next to the usual list, so that a dashboard from before 4.0 simply passes over them."""
 profile,out=PROFILE.get(),[]
 for lib in own_for(friend):
  with db() as c:rows=c.execute('SELECT id,title,attrs,cover,created_at FROM items WHERE type=? ORDER BY id DESC LIMIT 10000',(lib['id'],)).fetchall()
  items=[]
  for r in rows:
   if r['id'] in hidden:continue
   try:attrs=json.loads(r['attrs'] or '{}')
   except ValueError:attrs={}
   items.append(ownlibs.shared_item(lib,r['id'],r['title'],attrs,hashlib.sha256(r['cover'].encode()).hexdigest()[:10] if r['cover'] else '',r['created_at'],profile['share_notes'],like(str(attrs.get('status') or ''))))
  out.append({**ownlibs.to_share(lib),'look':profile['covers'].get(lib['id']) or profile['covers'].get('all'),'items':items})
 return out

def friend_snapshot(friend):
 """Everything this linked friend receives: gaming summary, library list, names. Never passwords, files or settings."""
 profile=PROFILE.get();on=PROFILE.on('achievements')
 libraries=libraries_for(friend)
 with db() as c:hidden=set(samples.ids(c))|private_ids(c)  # samples are yours to look at, not part of your collection
 return {'gaming':{**gamers_public_snapshot(DB,PROFILE.display(),on,hidden),'tracks_achievements':on} if 'games' in libraries else {**EMPTY_GAMING,'name':PROFILE.display()},
         'library':library_snapshot(hidden,libraries),**({'own':made} if (made:=own_snapshot(friend,hidden)) else {}),'avatar_v':profile['avatar'],'copies':profile['share_guides'],'championships':CLUBS.for_friend(friend) if CLUBS else {'v':1,'hosting':[],'answers':{}},'challenges':ROOMS.for_friend(friend) if ROOMS else {'v':1,'hosting':[],'answers':{}},'friendsync':TOGETHER.for_friend(friend) if TOGETHER else {'v':1,'links':[]}}

def activity(library):
 """What the feed shows of somebody, from every library they share: the latest they finished, and what they're in the middle of."""
 rows=[i for i in library if isinstance(i,dict) and i.get('type') in ALLOWED_TYPES and type(i.get('id')) is int];small=lambda i:{'id':i['id'],'type':i['type'],'title':str(i.get('title') or '')[:300],'cover':bool(i.get('cover')),'season':str(i.get('series_number') or '')[:8] if i['type']=='shows' and i.get('scope')!='Whole show' else ''}
 ended=[{**small(i),'date':i['completed_date']} for i in rows if i.get('status_like')=='Completed' and re.fullmatch(r'\d{4}(-\d\d(-\d\d)?)?',str(i.get('completed_date') or ''))]
 return {'finished':sorted(ended,key=lambda i:(i['date'],i['id']),reverse=True)[:240],'doing':[small(i) for i in rows if i.get('status_like')=='In-Progress'][:40],'next':[small(i) for i in rows if i.get('status_like')=='Up Next'][:40]}

EMPTY_GAMING={'earned':0,'possible':0,'scored_games':0,'completed_games':0,'completions':[],'achievements':[],'games':[],'tracks_achievements':False}

def own_figures():
 """My side of a championship: everything that isn't private or a sample."""
 with db() as c:hidden=set(samples.ids(c))|private_ids(c)
 return gamers_public_snapshot(DB,PROFILE.display(),PROFILE.on('achievements'),hidden),library_snapshot(hidden)
def challenge_figures():
 """What a challenge can count: every library, my own-made ones too, without anything private or a sample. Which parts are sent is decided in rooms.py."""
 with db() as c:hidden=set(samples.ids(c))|private_ids(c);rows=c.execute('SELECT id,type,title,attrs FROM items').fetchall()
 out=[]
 for r in rows:
  if r['id'] in hidden:continue
  try:attrs=json.loads(r['attrs'] or '{}')
  except ValueError:attrs={}
  out.append({'type':r['type'],'title':r['title'],'status_like':like(str(attrs.get('status') or '')),**{k:str(attrs.get(k) or '') for k in ('completed_date','length','rating')}})
 return gamers_public_snapshot(DB,PROFILE.display(),PROFILE.on('achievements'),hidden),out
PEERS=CLUBS=ROOMS=TOGETHER=None
def start_peers():
 global PEERS,CLUBS,ROOMS,TOGETHER
 PEERS=Peers(DATA,me=lambda:{'name':PROFILE.display(),'gamertag':PROFILE.get()['gamertag']},snapshot=friend_snapshot,
             cover=lambda f,i:None if kept_from(f,i) or not (file:=shared_cover(i)) else file.read_bytes(),guide=lambda f,i,path:None if kept_from(f,i) else shared_guide(i,path),
             avatar=PROFILE.avatar_bytes,copy=lambda f,i:None if kept_from(f,i) else guide_copy(i))
 CLUBS=clubs.Clubs(lambda k:json.loads(setting(k) or '{}'),lambda k,v:set_setting(k,json.dumps(v,ensure_ascii=False)),PEERS,lambda:PROFILE.display(),own_figures)
 ROOMS=rooms.Rooms(lambda k:json.loads(setting(k) or '{}'),lambda k,v:set_setting(k,json.dumps(v,ensure_ascii=False)),PEERS,lambda:PROFILE.display(),challenge_figures,lambda:[l for l in PROFILE.get()['own'] if not l.get('off')],friends_on=lambda:PROFILE.on('friends'))
 TOGETHER=together.Together(db,LOCK,PEERS,file=guide_file,slot=ART_SLOT,code=guide_code,kept_from=kept_from,episode=friend_episode,status=lambda row:json.loads(row['attrs'] or '{}').get('status') or '',watched=friend_watched,like=like,sample=samples.ids,on=lambda:PROFILE.on('friends'),from_save=from_own_save)
 PEERS.arrived=TOGETHER.arrived
 if PROFILE.on('friends'):PEERS.start(PEER_PORT)

PHONE=None
def start_phone():
 global PHONE
 PHONE=phone_link.Phone(DATA,os.environ.get('MEDIA_PHONE_HELPER',''),title=lambda:PROFILE.owner()+' dashboard',peers=PEERS,friends_on=lambda:PROFILE.on('friends'),look=lambda:{'key':icons.key(PROFILE) or PROFILE.icon('svg').stem,**(PROFILE.get()['theme'] or theme.CREATOR)});PHONE.open_door(App)

def friend_card(friend):
 """What the browser needs to know about one friend. The shared secret never leaves the server."""
 snap=PEERS.snapshot_of(friend['id']) or {}
 gaming=snap.get('gaming') or {}
 # Judged by when they were last in touch, which is right whichever of the two does the calling.
 fresh=bool(friend.get('last_ok')) and time.time()-friend['last_ok']<200
 return {'id':friend['id'],'name':friend['gamertag'] or friend['name'],'linked':bool(friend.get('linked')),'online':fresh,'invited':bool(friend.get('invited')),'shares':friend.get('shares') if isinstance(friend.get('shares'),list) else None,'own':[l['id'] for l in own_for(friend)],'clubs':isinstance(snap.get('championships'),dict),
         'url':friend.get('url',''),'last_ok':friend.get('last_ok'),'error':'' if fresh else friend.get('error',''),
         'avatar':f"/api/friends/{friend['id']}/avatar?v={hashlib.sha256((str(snap.get('avatar_v'))+friend['name']).encode()).hexdigest()[:8]}",
         'earned':gaming.get('earned',0),'possible':gaming.get('possible',0),'scored_games':gaming.get('scored_games',0),'tracks_achievements':bool(gaming.get('tracks_achievements'))}

def friends_like(kind):
 """What linked friends rated 4 stars or more and I haven't got, from what they share with me. For the prompt in "What next?"."""
 if kind not in ALLOWED_TYPES or not PROFILE.on('friends') or not PEERS:return {'rows':[]}
 same=lambda t:' '.join(re.findall(r'\w+',str(t).lower()))
 with db() as c:have={same(r['title']) for r in c.execute('SELECT title FROM items WHERE type=?',(kind,))}
 best={}
 for friend in PEERS.friends():
  for i in (PEERS.snapshot_of(friend['id']) or {}).get('library') or []:
   if not isinstance(i,dict) or i.get('type')!=kind or not i.get('title'):continue
   try:stars=float(str(i.get('rating') or '').strip())
   except ValueError:continue
   name=same(i['title'])
   if 4<=stars<=5 and name not in have and (name not in best or stars>best[name]['rating']):best[name]={'title':shelf.line(i['title'],200),'rating':stars if stars%1 else int(stars),'genre':shelf.line(i.get('genre'),120),'creator':shelf.line(i.get('creator'),120) if kind!='shows' else '','year':shelf.line(i.get('year'),4),'who':friend['gamertag'] or friend['name']}
 return {'rows':sorted(best.values(),key=lambda r:(-r['rating'],r['title'].lower()))[:60]}

def latest_news(most):
 """What everybody unlocked and finished lately, me first, for the page Latest unlocks. Only what each friend shares."""
 on=PROFILE.on('achievements');people=[]
 with db() as c:
  mine=[{'id':r['item_id'],'one':r['objective_id'],'title':r['game'][:300],'cover':bool(r['cover']),'achievement':r['title'][:300],'points':r['points'],'date':r['earned_at']} for r in c.execute('''SELECT a.item_id,a.objective_id,a.title,a.points,a.earned_at,i.title AS game,i.cover FROM achievement_unlocks a JOIN items i ON i.id=a.item_id
   WHERE a.checked=1 AND i.type='games' ORDER BY (a.earned_at IS NOT NULL) DESC,a.earned_at DESC,a.item_id,a.objective_id LIMIT ?''',(most,))] if on else []
  sample=set(samples.ids(c))
 people.append({'id':'self','name':PROFILE.display(),'avatar':PROFILE.public()['avatar'],'unlocks':mine,'finished':activity(library_snapshot(sample))['finished'][:most]})
 for f in PEERS.friends() if PROFILE.on('friends') else ():
  snap=PEERS.snapshot_of(f['id'])
  if not snap:continue
  card=friend_card(f);theirs=[u for u in (snap.get('gaming') or {}).get('achievements') or [] if isinstance(u,dict)][:most] if on else []
  people.append({'id':f['id'],'name':card['name'],'avatar':card['avatar'],'unlocks':[{'id':u.get('id'),'title':str(u.get('title') or '')[:300],'cover':bool(u.get('cover')),'achievement':str(u.get('achievement') or '')[:300],'points':u.get('points') if type(u.get('points')) in (int,float) else 0,'date':u.get('date') if isinstance(u.get('date'),str) else None} for u in theirs],'finished':activity(snap.get('library') or [])['finished'][:most]})
 return people

def what_they_are(item_id):
 """{ID: what it's for} of the achievements in one of my guides."""
 guide=guide_of(item_id)
 if not guide:return {}
 try:return {r['id']:r['desc'] for r in remake.Guide(guide['raw']).rows if r.get('desc')}
 except (ValueError,KeyError,TypeError,OSError):return {}

def chosen_friend(wanted):
 """The friend picked in the browser, else the first one that has delivered something."""
 linked=[f for f in PEERS.friends() if PEERS.snapshot_of(f['id'])]
 return next((f for f in linked if f['id']==wanted),linked[0] if linked else None)

class App(BaseHTTPRequestHandler):
 server_version='YourMediaDashboard'; sys_version=''
 def log_message(self,format,*args):
  if not self.path.startswith(('/api/status','/api/steam/news','/steam/return')):super().log_message(format,*args)
 def result(self,data,status=200,headers=None):
  raw=json.dumps(data,ensure_ascii=False,default=str).encode()
  self.send_response(status)
  self.send_header('Content-Type','application/json; charset=utf-8')
  self.send_header('Content-Length',str(len(raw)))
  self.send_header('Cache-Control','no-store')
  self.send_header('X-Robots-Tag','noindex, nofollow, noarchive')
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('X-Frame-Options','DENY')
  self.send_header('Referrer-Policy','no-referrer')
  for a,b in (headers or {}).items():self.send_header(a,b)
  self.end_headers();self.wfile.write(raw)
 def error(self,message,code=400):self.result({'error':message},code)
 def parse_body(self, limit=MAX_BODY):
  n=int(self.headers.get('Content-Length','0'))
  if n<=0 or n>limit:raise ValueError('Request is empty or too large')
  try:return json.loads(self.rfile.read(n))
  except json.JSONDecodeError:raise ValueError('Invalid JSON')
 def session(self):
  candidates=extract_cookies('; '.join(self.headers.get_all('Cookie',[])))
  if not candidates:return None
  now=time.time()
  with db() as c:
   for sid in candidates:
    token=hashlib.sha256(sid.encode()).hexdigest()
    r=c.execute('SELECT csrf,expires FROM sessions WHERE sid_hash=?',(token,)).fetchone()
    if r and r['expires']>now:return {'sid':token,'csrf':r['csrf']}
  return None
 def requires_login(self,unsafe=False):
  ss=self.session()
  if not ss:self.error('Please sign in',401);return False
  if unsafe:
   if not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),ss['csrf']):
    self.error('Session security token missing',403);return False
   origin=self.headers.get('Origin')
   if origin:
    target=self.headers.get('Host','')
    if urlsplit(origin).netloc!=target:
     self.error('Origin not allowed',403);return False
  return True
 def login_cookie(self,sid):
  cookie=f'{COOKIE_NAME}={sid}; HttpOnly; SameSite=Lax; Path=/; Max-Age={SESSION_LIFE}'
  if self.headers.get('X-Forwarded-Proto','').lower()=='https' or os.environ.get('MEDIA_HTTPS_ONLY')=='1':cookie+='; Secure'
  return cookie
 def new_session(self):
  sid=secrets.token_hex(32);csrf=secrets.token_hex(32)
  with db() as c:
   c.execute('DELETE FROM sessions WHERE expires<?',(int(time.time()),))
   c.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(sid.encode()).hexdigest(),csrf,int(time.time())+SESSION_LIFE))
  self.result({'ok':True,'csrf':csrf},headers={'Set-Cookie':self.login_cookie(sid)})
 def route(self):
  url=urlsplit(self.path);p=unquote(url.path);q=parse_qs(url.query)
  method=self.command
  # Friend links also work through the dashboard's own hostname, for people with a single tunnel.
  if self.path.startswith(PEER_PREFIX+'/'):
   if PROFILE.on('friends'):PEERS.answer(self)
   else:self.error('Not found',404)
   return
  if p=='/api/status' and method=='GET':
   ss=self.session();self.result({'app':'your-media-dashboard','version':VERSION,'needs_setup':not bool(setting('password')),'logged_in':bool(ss),'csrf':ss['csrf'] if ss else None,'look':PROFILE.get()['mode'],'colour':(PROFILE.get()['theme'] or {}).get('main','')});return  # for Your Overlay
  if p=='/api/setup' and method=='POST':
   if setting('password'):self.error('Account is already set up',409);return
   # Proxied remote requests can arrive from loopback via cloudflared; never allow remote first-run setup.
   if not ipaddress.ip_address(self.client_address[0]).is_loopback or any(self.headers.get(h) for h in ('CF-Connecting-IP','X-Forwarded-For','Forwarded')):
    self.error('Initial setup must be completed locally before enabling the tunnel',403);return
   data=self.parse_body();password=data.get('password','')
   if not isinstance(password,str) or len(password)<12:self.error('Use at least 12 characters for your password');return
   with LOCK:
    if setting('password'):self.error('Account is already set up',409);return
    set_setting('password',pw_hash(password))
   self.new_session();return
  if p=='/api/login' and method=='POST':
   if not setting('password'):self.error('Please set up your account first',409);return
   ip=self.client_address[0];now=time.monotonic()
   with LOCK:
    old=[t for t in ATTEMPTS.get(ip,[]) if now-t<300]
    if len(old)>=8:self.error('Too many login attempts. Try again later.',429);return
    ATTEMPTS[ip]=old
   data=self.parse_body()
   if not pw_ok(data.get('password',''),setting('password')):
    with LOCK:ATTEMPTS.setdefault(ip,[]).append(now)
    self.error('Incorrect password',401);return
   with LOCK:ATTEMPTS.pop(ip,None)
   self.new_session();return
  if p=='/api/overlay-login' and method=='POST':
   # Your Overlay runs on this PC for the same person, so it proves that with a key only they can read, not a password.
   if not self.at_this_pc():self.error('Only on this PC',403);return
   if not setting('password'):self.error('Please set up your account first',409);return
   key=self.parse_body(1000).get('key','')
   if not OVERLAY_KEY or not isinstance(key,str) or not hmac.compare_digest(key.encode(),OVERLAY_KEY.encode()):self.error('That key is not valid',401);return
   self.new_session();return
  if p=='/api/reset-link' and method=='POST':
   # Reset my password, in the Start menu. It proves itself with the same key as Your Overlay: being on this PC isn't enough, it has to be the same Windows account.
   if not self.at_this_pc():self.error('Only on the PC this is installed on',403);return
   key=self.parse_body(1000).get('key','')
   if not OVERLAY_KEY or not isinstance(key,str) or not hmac.compare_digest(key.encode(),OVERLAY_KEY.encode()):self.error('That key is not valid',401);return
   if not setting('password'):self.error('Please set up your account first',409);return
   self.result({'code':new_reset_code()});return
  if p=='/api/reset' and method=='POST':
   if not self.at_this_pc():self.error('Only on the PC this is installed on',403);return
   d=self.parse_body(4000);code,new=d.get('code',''),d.get('password','')
   if not isinstance(new,str) or len(new)<12:self.error('Use at least 12 characters for your password');return  # the code is still good
   if not use_reset_code(code):self.error('This page has been used already, or is more than 10 minutes old. Choose Reset my password in the Start menu again.',403);return
   set_setting('password',pw_hash(new))
   with LOCK,db() as c:c.execute('DELETE FROM sessions');ATTEMPTS.clear()
   if PHONE:PHONE.unlink()
   self.new_session();return
  if p=='/api/logout' and method=='POST':
   if not self.requires_login(True):return
   ss=self.session()
   with db() as c:c.execute('DELETE FROM sessions WHERE sid_hash=?',(ss['sid'],))
   self.result({'ok':True},headers={'Set-Cookie':f'{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'});return
  if p.startswith('/api/'):
   if not self.requires_login(method!='GET'):return
   if p.startswith('/api/art/'):artwork.art_route(self,p,q,method);return
   if self.suite_routes(p,method,q):return
   if p=='/api/backup' and method=='GET':
    with tempfile.TemporaryDirectory(prefix='media-dashboard-') as temp:
     backup=Path(temp)/'backup.zip';write_backup(backup);self.send_file(backup.read_bytes(),'application/zip','media-dashboard-full-backup.zip')
    return
   progress_match=re.fullmatch(r'/api/items/(\d+)/guide-progress',p)
   if progress_match and method=='POST':
    item_id=int(progress_match.group(1))
    data=self.parse_body(limit=600000)
    storage=data.get('storage'); progress=data.get('progress')
    if not isinstance(storage,dict) or len(storage)>40 or any(not isinstance(k,str) or len(k)>140 or not isinstance(v,str) or len(v)>300000 for k,v in storage.items()):
     self.error('Invalid guide state');return
    if len(json.dumps(storage))>2300000:self.error('Guide state too large');return
    if progress is not None:
     if not isinstance(progress,dict) or progress.get('mode') not in ('arkham','redout','risk','game','episodes'):
      self.error('Invalid guide progress');return
     for key in ('core','optional','episodes'):
      val=progress.get(key)
      if val is not None and (not isinstance(val,dict) or any(not isinstance(val.get(k),int) or isinstance(val.get(k),bool) for k in ('done','total')) or not 0<=val['done']<=val['total']<=100000):
       self.error('Invalid progress count');return
     for key in ('core_pct','optional_pct','episodes_pct'):
      val=progress.get(key)
      if val is not None and (not isinstance(val,int) or isinstance(val,bool) or not 0<=val<=100):self.error('Invalid progress percentage');return
     # Gamerscore may include fractional tenths, as in The Long Haul's 1,041
     # objective campaign. Only finite values with at most 1 decimal allowed.
     def points_ok(value,maximum):
      return type(value) in (int,float) and math.isfinite(value) and 0<=value<=maximum and abs(value*1000-round(value*1000))<0.000001
     achievements=progress.get('achievements')
     if achievements is not None:
      if not isinstance(achievements,list) or len(achievements)>10000:
       self.error('Invalid achievement list');return
      unique_ids=set()
      for a in achievements:
       if (not isinstance(a,dict) or not isinstance(a.get('id'),str) or
           not (1<=len(a['id'])<=140) or not isinstance(a.get('title'),str) or
           not (1<=len(a['title'])<=300) or not points_ok(a.get('points'),100000) or a['id'] in unique_ids):
        self.error('Invalid achievement details');return
       at=a.get('earnedAt')
       if at is not None:
        if not isinstance(at,str) or len(at)>40:
         self.error('Invalid achievement date');return
        try:
         parsed=datetime.fromisoformat(at.replace('Z','+00:00'))
         if parsed.tzinfo is None:raise ValueError('timezone required')
        except ValueError:
         self.error('Invalid achievement date');return
       unique_ids.add(a['id'])
     # Only games can contribute an earned custom Gamerscore; validate before storing.
     score=progress.get('gamerscore')
     if score is not None:
      valid_score=(isinstance(score,dict) and
        all(points_ok(score.get(k),1000000) for k in ('earned','total')) and
        0<=score['earned']<=score['total'] and score['total']>0)
      if not valid_score:self.error('Invalid guide Gamerscore');return
     # Achievements switched off: keep the checkmarks and completion, record no scores or unlocks.
     if not PROFILE.on('achievements'):progress={k:v for k,v in progress.items() if k not in ('achievements','gamerscore')}
    with db() as c:
     row=c.execute("SELECT id,type,walkthrough_dir,walkthrough_entry FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone()
     if not row or not row['walkthrough_dir']:self.error('No guide attached',404);return
     if (data.get('start') if type(data.get('start')) is int else 0)!=again.rev(c,item_id):self.result({'error':'This guide was started again. Load this page anew.','again':True},409);return  # its ticks are from before
     guide,rows=steam_rows(c,row) if PROFILE.on('achievements') else (None,[])
     if row['type']=='shows':storage=ticks_since(c,row,storage,data.get('rev'))
     if TOGETHER:storage=TOGETHER.since(c,item_id,storage,data.get('mate'))
     if rows:progress=steam.merge(progress,guide,rows)  # what Steam has counts, whatever the guide itself says
     if progress and progress.get('gamerscore') is not None and row['type']!='games':
      self.error('Gamerscore is only supported for games');return
     # Record earned checklist entries once per game. Historical checkmarks
     # already present at the first 4.7 sync are explicitly undated.
     if progress and progress.get('achievements') is not None:
      if row['type']!='games':self.error('Achievements are only supported for games');return
      achievements=progress['achievements']
      if data.get('play') is not True and learn.state(item_id):
       had={r[0] for r in c.execute('SELECT objective_id FROM achievement_unlocks WHERE item_id=? AND checked=1',(item_id,))};ids={a['id'] for a in achievements};chart=playsync.guide_map(guide_file(row)) if row['type']=='games' else None;told=(playsync.look(item_id,chart) or {}).get('items') or {} if chart else {}
       fresh=[(a['id'],a['title']) for a in achievements if a['id'] not in had and not told.get(a['id'])]  # what the save itself ticked says nothing new
       if len(fresh)<=20:learn.ticked(item_id,fresh,had-ids)
      record_achievements(c,item_id,achievements,undated=data.get('play') is True and playsync.first(item_id))
     c.execute('UPDATE items SET guide_state=?,guide_progress=? WHERE id=?',(json.dumps(storage,ensure_ascii=False),json.dumps(progress) if progress else None,item_id))
     if row['type']=='games' and progress:addguide.after_ticks(c,item_id,progress,data.get('play') is True and playsync.first(item_id))
     played=data.get('play') is True;finished=None
     if row['type']=='shows':
      now=with_episodes(c,c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone());full=c.execute('SELECT attrs FROM items WHERE id=?',(item_id,)).fetchone()
      if now and now['finished'] and like(json.loads(full['attrs'] or '{}').get('status'))!='Completed':finished=now['episodes']['total']
    if TOGETHER:TOGETHER.saved(item_id,data.get('mate'),played and playsync.first(item_id),data.get('wiped') is True)
    if played:playsync.settled(item_id)
    self.result({'ok':True,**({'finished':finished} if finished else {})});return
   art_match=re.fullmatch(r'/api/items/(\d+)/guide-art',p)
   if art_match and method=='POST':
    art=clean_art(self.parse_body(12*1024*1024).get('art'))
    with db() as c:row=c.execute("SELECT walkthrough_dir,walkthrough_entry FROM items WHERE id=? AND type IN ('games','shows')",(int(art_match.group(1)),)).fetchone()
    file=guide_file(row) if row else None
    if not file or not file.is_file():self.error('No guide attached',404);return
    with LOCK:
     if found:=self.headers.get('X-Found-Art'):  # new pictures from the search window: shading and spotlight stay as they were
      before=guide_art(file.read_bytes()) or {};look={k:v for k,v in (before.get('set') or {}).items() if k!='at'} if isinstance(before.get('set'),dict) else {}
      for k in ('wall','logo'):
       if k not in art and before.get(k):art[k]=before[k]
      if 'wall' in found.split(',') or not isinstance(before.get('set'),dict):pass
      elif before['set'].get('at'):look['at']=before['set']['at']
      if look:art=clean_art({**art,'set':look})
     put_art(file,art)
    self.result({'ok':True});return
   upload_match=re.fullmatch(r'/api/items/(\d+)/walkthrough',p)
   if upload_match and method in ('POST','DELETE'):
    item_id=int(upload_match.group(1))
    with db() as c:
     row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
     if row is None or row['type'] not in ('games','shows'):self.error('Game or TV show not found',404);return
     state,progress=row['guide_state'],row['guide_progress'];kept=True
     if method=='POST':
      data=self.parse_body()
      folder,entry=unpack_walkthrough(data.get('filename'),data.get('data'));fresh=WALKS/folder/entry
      try:previous=guide_file(row).read_bytes()
      except (OSError,AttributeError):previous=b''
      now=fresh.read_bytes()
      if row['type']=='games' and (full:=gamemap.complete(now,row['title']))!=now:fresh.write_bytes(full);now=full  # it only said which achievement is what: the places come from the game's map here
      if data.get('reset') is True:start_again(c,row,'keep');row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone();state=progress=None;kept=False
      elif previous and guide_code(previous) and guide_code(now) and guide_code(previous)!=guide_code(now):
       progress=None;kept=False  # a guide to something else: its score starts fresh, and the old ticks wait in case the old guide comes back
      # Artwork added in the old copy moves into the new one, unless the new one brings its own.
      # A guide from before there was such a place has its pictures in the page itself.
      if kept and previous and guide_art(now)=={}:put_on(fresh,previous,guide_file(row))
     else:folder,entry,progress=None,None,None  # the ticks stay, in case the guide is added again
     old_dir=row['walkthrough_dir'];addguide.changed(c,item_id,kept)
     c.execute('UPDATE items SET walkthrough_dir=?,walkthrough_entry=?,guide_state=?,guide_progress=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(folder,entry,state,progress,item_id))
     if method=='POST':with_episodes(c,c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone())
     c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,?)',('walkthrough-upload' if folder else 'walkthrough-remove',item_id))
     updated=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
    if old_dir and re.fullmatch('[a-f0-9]{36}',old_dir):shutil.rmtree(WALKS/old_dir,ignore_errors=True)
    drop_original(item_id)
    if method=='POST':steam.WAKE.set()
    # A guide with an empty place for artwork can be given some straight away.
    self.result({'item':item_json(updated),'art_wanted':method=='POST' and row['type']=='games' and guide_art(fresh.read_bytes())=={}});return
   if p=='/api/friends/library' and method=='GET':
    friend=chosen_friend(q.get('friend',[''])[0]) if PROFILE.on('friends') else None
    if not friend:self.result({'enabled':False,'reason':'No friends linked yet.'});return
    snap=PEERS.snapshot_of(friend['id']) or {};items=[i for i in snap.get('library',[]) if isinstance(i,dict)]
    with db() as c:mine=mine_like(c,items)
    theirs,more=ownlibs.received(snap.get('own'))
    self.result({'enabled':True,'friend':{**friend_card(friend),'copies':snap.get('copies')},'friend_name':friend['gamertag'] or friend['name'],'items':[{**i,'mine':m} for i,m in zip(items,mine)]+more,'own':theirs});return
   cover_match=re.fullmatch(r'/api/friends/(self|[0-9a-f]{12})/cover/(\d{1,12})',p)
   if cover_match and method=='GET':
    who,item_id=cover_match.group(1),int(cover_match.group(2))
    if who=='self':
     asset=shared_cover(item_id);art=(asset.read_bytes(),mimetypes.guess_type(asset.name)[0]) if asset else None
    else:art=PEERS.art(who,item_id) if PROFILE.on('friends') else None
    if not art:self.error('Cover unavailable',404);return
    self.send_file(art[0],art[1] or 'application/octet-stream','cover',attachment=False);return

   if p=='/api/achievements/reset' and method=='POST':
    # Strictly local to this installation. Never opens a peer database for writing.
    request=self.parse_body(4096)
    if not isinstance(request,dict):
     self.error('Invalid reset request');return
    password=request.get('password')
    if request.get('confirmation')!='WIPE' or not isinstance(password,str) or not password:
     self.error('Type WIPE and enter the dashboard password');return
    attempt_key='achievement-wipe:'+self.client_address[0]
    now=time.monotonic()
    with LOCK:
     recent=[t for t in ATTEMPTS.get(attempt_key,[]) if now-t<300]
     if len(recent)>=5:self.error('Too many incorrect passwords. Try again later.',429);return
     ATTEMPTS[attempt_key]=recent
    if not pw_ok(password,setting('password')):
     with LOCK:ATTEMPTS.setdefault(attempt_key,[]).append(now)
     self.error('Incorrect dashboard password',403);return
    with LOCK:ATTEMPTS.pop(attempt_key,None)
    # An automatic SQLite-safe snapshot is required BEFORE modifying any game record.
    # Keeping the file under private data/ prevents static HTTP access.
    backup_dir=BASE/'data'/'achievement-wipe-backups'
    backup_dir.mkdir(parents=True,exist_ok=True)
    snapshot=backup_dir/('before-wipe-'+utcnow().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(4)+'.sqlite3')
    with LOCK:
     try:
      source=db();destination=sqlite3.connect(snapshot)
      try:
       source.backup(destination)
       if destination.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise sqlite3.DatabaseError('Backup integrity check failed')
      finally:source.close();destination.close()
     except Exception:
      try:snapshot.unlink(missing_ok=True)
      except OSError:pass
      raise
     with db() as c:
      cleared=c.execute("SELECT COUNT(*) FROM achievement_unlocks WHERE item_id IN (SELECT id FROM items WHERE type='games')").fetchone()[0]
      games=c.execute("SELECT COUNT(*) FROM items WHERE type='games'").fetchone()[0]
      c.execute("DELETE FROM achievement_unlocks WHERE item_id IN (SELECT id FROM items WHERE type='games')")
      c.execute("DELETE FROM achievement_tracking WHERE item_id IN (SELECT id FROM items WHERE type='games')")
      c.execute("UPDATE items SET guide_state=NULL,guide_progress=NULL,updated_at=CURRENT_TIMESTAMP WHERE type='games'")
      c.execute("INSERT INTO guide_starts(item_id,rev,at) SELECT id,1,? FROM items WHERE type='games' ON CONFLICT(item_id) DO UPDATE SET rev=rev+1,before=NULL",(int(time.time()),))  # pages that are still open don't bring it back
      c.execute("INSERT INTO audit_log(event,item_id) VALUES('achievement-wipe',NULL)")
    with db() as c:rows=[r for r in c.execute("SELECT * FROM items WHERE type='games' AND walkthrough_dir IS NOT NULL").fetchall() if str(r['id']) in playsync.saved()['games']]
    for r in rows:undo.store(r['id'],r['title'],[]);learn.again(r['id'],playsync.start_again(r['id'],playsync.guide_map(guide_file(r))))  # what the old save says doesn't tick it all again
    self.result({'ok':True,'cleared_achievement_rows':cleared,'game_guides_reset':games,'backup_created':True});return
   if p=='/api/achievements' and method=='GET':
    if not PROFILE.on('achievements'):self.result({**EMPTY_GAMING,'name':PROFILE.display(),'enabled':False});return
    self.result(gamers_public_snapshot(DB,PROFILE.display()));return
   if p=='/api/unlocks' and method=='GET':
    about=q.get('about',[''])[0];most=q.get('most',[''])[0]
    self.result({'about':what_they_are(int(about))} if re.fullmatch(r'\d{1,12}',about) else {'people':latest_news(min(400,int(most) if re.fullmatch(r'\d{1,3}',most) else 400))});return
   if p=='/api/friends' and method=='GET':
    if not PROFILE.on('friends'):self.result({'enabled':False,'off':True,'reason':'Friends are switched off. Switch them on in Settings, under You.'});return
    cards=[friend_card(f) for f in PEERS.friends()];friend=chosen_friend(q.get('friend',[''])[0])
    if not friend:self.result({'enabled':False,'friends':cards,'reason':'No friends linked yet. Add one in Settings → Friends.'});return
    card=friend_card(friend);theirs={**EMPTY_GAMING,**(PEERS.snapshot_of(friend['id']).get('gaming') or {})}
    on=PROFILE.on('achievements');theirs_too=(PEERS.snapshot_of(friend['id']) or {}).get('library') or []
    with db() as c:sample=set(samples.ids(c))
    self.result({'enabled':True,'friends':cards,'feed':{'self':activity(library_snapshot(sample)),'friend':activity(theirs_too)},
     'self':{**gamers_public_snapshot(DB,PROFILE.display(),on),'tracks_achievements':on,'id':'self','avatar':PROFILE.public()['avatar']},
     'friend':{**theirs,'name':card['name'],'id':card['id'],'avatar':card['avatar'],'online':card['online'],'last_ok':card['last_ok']}});return
   if p=='/api/championships' and method in ('GET','POST'):
    if not PROFILE.on('friends'):self.result({'off':True,'clubs':[],'friends':[]});return
    if method=='POST':
     d=self.parse_body(400000);do=d.get('do')
     if do=='save':saved=CLUBS.save(d)
     elif do=='delete':CLUBS.delete(d.get('id'));saved=None
     elif do=='answer':CLUBS.answer(d.get('id'),d.get('yes') is True,d.get('face'));saved=None
     elif do=='title':CLUBS.give(d.get('id'),d.get('player'),d.get('title'));saved=None
     else:self.error('Unknown request');return
     self.result({'ok':True,'id':saved,'clubs':CLUBS.all()});return
    self.result({'clubs':CLUBS.all(),'friends':[{k:f[k] for k in ('id','name','avatar','linked','clubs','tracks_achievements')} for f in (friend_card(x) for x in PEERS.friends())]});return
   if p=='/api/challenges' and method in ('GET','POST'):
    made=None
    if method=='POST':
     d=self.parse_body(400000);do=d.get('do')
     if do=='save':made=ROOMS.save(d)
     elif do=='delete':ROOMS.delete(d.get('id'))
     elif do=='answer':ROOMS.answer(d.get('id'),d.get('yes') is True,d.get('face'),d.get('lib') or '')
     elif do=='home':ROOMS.home(d.get('id'),d.get('on') is True)
     elif do=='pick':ROOMS.pick(d.get('id'),d.get('key'),d.get('pick'))
     elif do=='skip':ROOMS.skip(d.get('id'),d.get('key'))
     elif do=='write':ROOMS.write(d.get('id'),d.get('key'),d)
     else:self.error('Unknown request');return
    self.result({**ROOMS.page(),'id':made});return
   if p=='/api/friendsync' and method in ('GET','POST'):
    did=None
    if method=='POST':
     d=self.parse_body(20000);do=d.get('do')
     if do=='ask':did=TOGETHER.ask(d)
     elif do=='answer':did=TOGETHER.answer(d,bring_from_friend)
     elif do=='guide':friends_guide(d)
     else:TOGETHER.change(d)
    self.result({**TOGETHER.page(),'id':did});return
   mate_rev=re.fullmatch(r'/api/friendsync/rev/(\d+)',p)
   if mate_rev and method=='GET':
    item_id=int(mate_rev.group(1));said=TOGETHER.told_page(item_id)
    with db() as c:show=c.execute("SELECT 1 FROM items WHERE id=? AND type='shows'",(item_id,)).fetchone()
    self.result({**said,'rev':tick_rev(item_id) if show else said['rev']});return
   if p=='/api/calendar' and method=='GET':
    self.result({'events':calendar_events(),'checked':int(setting('releases_checked') or 0),'left':release_watcher.left,'stuck':release_watcher.stuck,**PROFILE.get()['calendar']});return
   if p=='/api/calendar' and method=='POST':release_watcher.fresh=True;release_watcher.wake.set();self.result({'ok':True});return
   if p=='/api/changes':
    if method=='POST':set_setting('seen_version',VERSION);self.result({'ok':True});return
    if method=='GET':self.result({'version':VERSION,'since':setting('seen_version') or VERSION,'changes':json.loads((BASE/'whatsnew.json').read_text(encoding='utf-8'))});return
   if p=='/api/guide-progress' and method=='GET':
    with db() as c:
     rows=c.execute("SELECT id,guide_progress FROM items WHERE type IN ('games','shows') AND guide_progress IS NOT NULL").fetchall()
    self.result({'progress':{str(row['id']):json.loads(row['guide_progress']) for row in rows}});return
   if p=='/api/items' and method=='GET':
    category=q.get('type',['all'])[0]
    with db() as c:
     types=[category] if known_type(category) else [*sorted(ALLOWED_TYPES),*(l['id'] for l in PROFILE.get()['own'] if not l['off'])]
     rows=c.execute(f"SELECT * FROM items WHERE type IN ({','.join('?'*len(types))}) ORDER BY id",types).fetchall()
    with db() as c:sample=samples.ids(c);from_steam=[r[0] for r in c.execute('SELECT item_id FROM steam_games ORDER BY item_id')]
    self.result({'items':[item_json(r) for r in rows],'samples':sample,'known':known_days(),'steam':from_steam});return
   if p=='/api/items' and method=='POST':
    d=self.parse_body();typ=d.get('type');title=str(d.get('title','')).strip()
    if not known_type(typ) or not title or len(title)>300:self.error('Select a library and provide a title (300 characters max)');return
    attrs=fitted(typ,clean_attrs(d.get('attrs',{})));validate_book_percent(typ,attrs);cover=store_image(d.get('image_data')) if d.get('image_data') else None
    hero=store_image(d.get('hero_data')) if d.get('hero_data') else None
    with db() as c:
     cur=c.execute('INSERT INTO items (type,title,attrs,cover,hero) VALUES(?,?,?,?,?)',(typ,title,json.dumps(attrs,ensure_ascii=False),cover,hero))
     new_id=cur.lastrowid
     c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,?)',('create',new_id))
     if d.get('look') is True and typ in ('games','shows'):fill_later(c,new_id)
     row=c.execute('SELECT * FROM items WHERE id=?',(new_id,)).fetchone()
    self.result({'item':item_json(row)},201);return
   m=re.fullmatch(r'/api/items/(\d+)',p)
   if m and method in ('PATCH','DELETE'):
    item_id=int(m.group(1))
    with db() as c:
     row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
     if row is None:self.error('Entry not found',404);return
     if method=='DELETE':
      c.execute('DELETE FROM items WHERE id=?',(item_id,))
      c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,?)',('delete',item_id))
     else:
      d=self.parse_body()
    if method=='DELETE':remove_files([row]);self.result({'ok':True});return
    with db() as c:
     row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
     if row is None:self.error('Entry not found',404);return
     typ=d.get('type',row['type']);title=str(d.get('title',row['title'])).strip()
     if not known_type(typ) or not title or len(title)>300:self.error('Invalid entry title or type');return
     new_attrs=clean_attrs(d.get('attrs',{}));validate_book_percent(typ,new_attrs);old=json.loads(row['attrs']);old.update(new_attrs);old=fitted(typ,old)
     cover=store_image(d.get('image_data')) if d.get('image_data') else row['cover']
     if d.get('remove_cover'):cover=None
     hero=store_image(d.get('hero_data')) if d.get('hero_data') else row['hero']
     if d.get('remove_hero'):hero=None
     c.execute('UPDATE items SET type=?,title=?,attrs=?,cover=?,hero=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(typ,title,json.dumps(old,ensure_ascii=False),cover,hero,item_id))
     c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,?)',('update',item_id))
     new=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
    self.result({'item':item_json(new)});return
   if p=='/api/export' and method=='GET':
    kind=q.get('type',['all'])[0]
    if kind!='all' and not known_type(kind):self.error('Choose one of your libraries, or everything');return
    data={'exported_at':utcnow().isoformat()+'Z','items':[i for i in read_items() if kind in ('all',i['type'])]}
    if made:=[{**l,'items':own_items(l['id'])} for l in PROFILE.get()['own'] if kind in ('all',l['id'])]:data['own_libraries']=made  # apart from the rest, so that an import never takes an album for a game
    blob=json.dumps(data,ensure_ascii=False,indent=2).encode()
    self.send_file(blob,'application/json',f"media-dashboard-{'export' if kind=='all' else kind}.json");return
   if p=='/api/password' and method=='POST':
    d=self.parse_body();new=d.get('new','')
    if not pw_ok(d.get('current',''),setting('password')):self.error('Current password is incorrect',401);return
    if len(new)<12:self.error('New password must be at least 12 characters');return
    set_setting('password',pw_hash(new))
    with db() as c:c.execute('DELETE FROM sessions')
    if PHONE:PHONE.unlink()
    self.result({'ok':True},headers={'Set-Cookie':f'{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'});return
   self.error('Not found',404);return
  if method!='GET':self.error('Not found',404);return
  friend_walkthrough=re.fullmatch(r'/friends-walkthrough/([0-9a-f]{12})/(\d{1,12})',p)
  if friend_walkthrough:
   if not self.session():self.error('Please sign in',401);return
   fid,item_id=friend_walkthrough.group(1),int(friend_walkthrough.group(2))
   friend_row=PEERS.find(fid) if PROFILE.on('friends') else None
   entry=next((i for i in ((PEERS.snapshot_of(fid) or {}).get('library',[]) if friend_row else []) if i.get('id')==item_id and i.get('has_walkthrough')),None)
   if not entry:self.error('That walkthrough is not available',404);return
   # Signed URLs avoid sandbox cookie restrictions. This route never accepts POST.
   token=walkthrough_token(item_id,'friend-'+fid,int(time.time())+60*60*12)
   from urllib.parse import quote
   src=f'/friends-walkthrough-files/{fid}/{item_id}/{token}/{quote(str(entry.get("guide_entry") or "index.html"),safe="/")}'
   title=html.escape(str(entry.get('title','')),quote=True)
   friend=html.escape(friend_row['gamertag'] or friend_row['name'],quote=True)
   page=(f'<!DOCTYPE html><html lang="en" style="color-scheme:{scheme()}"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
     f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>Read-only guide · {title}</title>{tab_icons()}'
     '<style>body{margin:0;background:#1a2823;color:#fdf7ed;font-family:system-ui}header{padding:14px 24px;display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap}header a{color:#c2d6ca}iframe{box-sizing:border-box;width:100%;height:calc(100dvh - 104px);border:0;background:white;background:light-dark(white,#211d18)}.look{border:1px solid #fff5;border-radius:9px;background:none;color:inherit;font:600 13px system-ui;padding:7px 13px;cursor:pointer;margin-right:14px}.note{background:light-dark(#fff0db,#3d2f14);color:light-dark(#634a25,#f0d9ae);padding:8px 24px;font-size:12px}</style></head>'
     f'<body><header><div><strong>{title}</strong> · {friend}’s walkthrough</div><nav><button type="button" class="look" id="guide-look">Colours</button><a href="/">Back to my dashboard</a></nav></header>'
     '<div class="note">READ-ONLY PREVIEW · Achievement checkboxes are locked. Your friend’s saved progress cannot be changed here.</div>'
     f'<iframe title="Read-only walkthrough for {title}" sandbox="allow-scripts" src="{html.escape(src,quote=True)}"></iframe><script src="/static/guidelinks.js?v={VERSION}"></script></body></html>').encode('utf-8')
   self.send_response(200)
   for k,v in [('Content-Security-Policy',"frame-src 'self'"),('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(page))),('Cache-Control','no-store'),('X-Robots-Tag','noindex, nofollow, noarchive'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer')]:self.send_header(k,v)
   self.end_headers();self.wfile.write(page);return
  friend_file=re.fullmatch(r'/friends-walkthrough-files/([0-9a-f]{12})/(\d{1,12})/(\d{10,12}-[a-f0-9]{64})/(.+)',p)
  if friend_file:
   fid,item_id,token,relative=friend_file.group(1),int(friend_file.group(2)),friend_file.group(3),friend_file.group(4)
   if not PROFILE.on('friends') or not check_walkthrough_token(item_id,'friend-'+fid,token):self.error('Preview unavailable',404);return
   suffix=Path(relative).suffix.lower()
   if suffix not in WALK_EXT:self.error('Preview file not found',404);return
   try:content=PEERS.guide(fid,item_id,relative)
   except PeerError as error:
    content=('<!DOCTYPE html><html style="color-scheme:'+scheme()+'"><meta charset="utf-8"><body style="font:16px system-ui;background:light-dark(#fdf7ed,#201c13);color:light-dark(#304337,#dfe6e0);padding:40px;max-width:560px;margin:auto"><h2>Can’t open this one</h2><p>'+html.escape(str(error))+'</p>').encode();suffix='.html'
   if suffix in ('.html','.htm'):content=with_links(with_look(content))
   ctype='text/html; charset=utf-8' if suffix in ('.html','.htm') else mimetypes.guess_type('x'+suffix)[0] or 'application/octet-stream'
   self.send_response(200)
   for k,v in [('Content-Type',ctype),('Content-Length',str(len(content))),('Cache-Control','no-store'),('X-Robots-Tag','noindex, nofollow, noarchive'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer')]:self.send_header(k,v)
   self.send_header('Access-Control-Allow-Origin','*')
   if suffix in ('.html','.htm','.svg'):
    self.send_header('Content-Security-Policy',guide_policy(self.headers.get('Host'),scripts=suffix!='.svg'));self.send_header('X-DNS-Prefetch-Control','off')
   self.end_headers();self.wfile.write(content);return
  if p=='/steam/return' and method=='GET':self.steam_return(q);return
  walkthrough_view=re.fullmatch(r'/walkthrough/(\d+)',p)
  if walkthrough_view:
   if not self.session():self.error('Please sign in',401);return
   item_id=int(walkthrough_view.group(1));quiet='quiet' in q  # quiet: opened out of sight for a moment, so that the guide adds up what a friend ticked
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone()
   if not row or not row['walkthrough_dir']:self.error('Walkthrough not found',404);return
   expiry=int(time.time())+60*60*12
   with db() as c:mated=TOGETHER.rev(c,item_id) if TOGETHER and TOGETHER.linked(c,item_id)[0] else None;now=again.row(c,item_id);started=now['rev'] if now else 0;before=json.loads(now['before']) if now and now['before'] else None
   token=walkthrough_token(item_id,row['walkthrough_dir'],expiry)
   src=f'/walkthrough-files/{item_id}/{token}/{row["walkthrough_entry"]}'
   title=html.escape(row['title'],quote=True)
   try:raw=guide_file(row).read_bytes();has_place=guide_art(raw) is not None;facts=episodes.read(raw) if row['type']=='shows' else None
   except OSError:has_place=False;facts=None
   follows=steam.guide_map(guide_file(row)) if row['type']=='games' and PROFILE.on('achievements') else None;live=bool(follows) and watching(follows);site=follows['site'] if follows else '';soon='as you earn them on this PC' if site=='Steam' and steam.public()['here'] else 'usually within a minute'
   if site=='RetroAchievements':retro.nudge(-follows['appid'])
   chart=playsync.guide_map(guide_file(row)) if row['type']=='games' else None;mine_own=row['type']=='games' and bool((remake.guidedata.block(guide_file(row).read_bytes(),'guide-data') or {}).get('based'))
   pace=2000 if site=='Steam' else 4000;ticking,whole=(len(follows['achievements']),follows['count']) if follows else (0,0);reads=row['type']=='games' and (PROFILE.on('achievements') or bool(chart))
   broken='' if chart or row['type']!='games' else playsync.mistake(guide_file(row));js=lambda x:json.dumps(x).replace('<','\\u003c')
   find_art='<button type="button" id="find-art" hidden>Find art</button>' if has_place else ''
   bar={'id':item_id,'started':started,'before':{k:before.get(k) for k in ('at','many','score')} if before else None,'type':row['type'],'csrf':self.session()['csrf'],'broken':broken,'reads':reads,'steam':{'site':site,'live':live,'ticking':ticking,'whole':whole,'soon':soon} if follows else None,'own':{'can':row['type']=='games' and PROFILE.on('achievements'),'mine':mine_own},'art':{'find':has_place},'episodes':bool(facts),
    'game':{'exe':chart['exe'][-1] if chart and chart['exe'] else '','files':list(dict.fromkeys(playsync.shown(x) for x in chart['sources'])) if chart and self.at_this_pc() else []}}
   art_script=json.dumps({'id':item_id,'name':facts['show'] if facts else row['title'],'type':row['type'],'maze':str(facts['maze']) if facts else '','csrf':self.session()['csrf']}).replace('<','\\u003c')
   look=PROFILE.get()['theme'];page=theme.paint((f'<!DOCTYPE html><html lang="en" style="color-scheme:{scheme()}"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
         f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Guide · {title}</title>{tab_icons()}<link rel="stylesheet" href="/static/guidebar.css?look={theme.tag(look)}&amp;mode={PROFILE.get()["mode"]}&amp;v={VERSION}"></head>'
         f'<body><header class="strip" id="strip"><a class="strip-back" href="/" aria-label="Back to dashboard"></a><div class="strip-what"><h1>{title}</h1><p id="strip-line" role="status" data-tone="hand"><i aria-hidden="true"></i><span id="strip-say"></span></p></div>'
         f'<div class="strip-do"><button type="button" id="strip-act" hidden></button><button type="button" id="strip-no" hidden>Not now</button><button type="button" id="strip-options" aria-haspopup="dialog" aria-expanded="false">Options</button><a class="strip-home" href="/">Back to dashboard</a></div></header>'
         f'<button type="button" id="guide-look" hidden>Colours</button>{find_art}'
         '<p id="guide-note" role="status" hidden></p>'
         f'<iframe id="guide-frame" title="Guide for {title}" sandbox="allow-scripts allow-forms allow-downloads allow-modals" src="{html.escape(src,quote=True)}"></iframe>'
         f'<script src="/static/back.js?v={VERSION}"></script><script src="/static/guideart.js?v={VERSION}"></script><script src="/static/guidelinks.js?v={VERSION}"></script><script src="/static/autotick.js?v={VERSION}"></script>'
         +(f'<script>AutoTick.set({json.dumps(site)},{json.dumps([a["id"] for a in follows["achievements"]]).replace("<",chr(92)+"u003c")},{json.dumps(live)})</script>' if follows else '')
         +f'<script src="/static/again.js?v={VERSION}"></script><script src="/static/guidebar.js?v={VERSION}"></script><script src="/static/darecard.js?v={VERSION}"></script><script src="/static/dareshow.js?v={VERSION}"></script>'
         +(f'<script>let rev={tick_rev(item_id)};window.addEventListener("focus",async()=>{{try{{await pending.catch(()=>{{}});const r=await(await fetch("/api/episodes/rev/{item_id}",{{credentials:"same-origin"}})).json();if(r.rev>rev){{rev=r.rev;frame.src=frame.src}}}}catch{{}}}});'
           f'const doneBar=(total)=>{{const key="finish-asked",asked=(()=>{{try{{return JSON.parse(localStorage.getItem(key)||"{{}}")}}catch{{return {{}}}}}})();if(asked[{item_id}]===total||document.getElementById("guide-done"))return;const box=document.createElement("div");box.id="guide-done";box.setAttribute("role","dialog");box.style.cssText="position:fixed;z-index:8;left:50%;bottom:22px;transform:translateX(-50%);background:light-dark(#fffdf8,#28261f);color:light-dark(#26302a,#ece7da);border-radius:16px;padding:18px 22px;box-shadow:0 14px 50px #0008;max-width:min(460px,86vw);font:15px/1.5 system-ui";'
           f'box.innerHTML="<b style=\\"font-size:17px\\">Looks like you’ve finished this one.</b><p style=\\"margin:4px 0 14px\\">Mark it as complete?</p>";const keep=()=>{{asked[{item_id}]=total;try{{localStorage.setItem(key,JSON.stringify(asked))}}catch{{}}box.remove()}},b=(t,main,go)=>{{const x=document.createElement("button");x.textContent=t;x.style.cssText="font:600 14px system-ui;padding:10px 16px;border-radius:10px;cursor:pointer;margin-right:8px;border:1px solid #3f5e4f;"+(main?"background:#3f5e4f;color:#fff":"background:none;color:light-dark(#3f5e4f,#b9d6c5)");x.onclick=go;box.append(x)}};'
           f'b("Yes, mark it complete",true,async()=>{{try{{const r=await fetch("/api/episodes/complete",{{method:"POST",credentials:"same-origin",headers:{{"Content-Type":"application/json","X-CSRF-Token":"{self.session()["csrf"]}"}},body:JSON.stringify({{item:{item_id}}})}});if(!r.ok)throw Error();keep();say("✓ Marked as complete")}}catch{{say("⚠ That didn’t work. Try it from your dashboard.",true)}}}});b("Not yet",false,keep);document.body.append(box)}};</script>' if row['type']=='shows' else '')+
         f'<script>const frame=document.getElementById("guide-frame");{"let mate="+str(mated)+";" if mated is not None else ""}'
         f'const note=document.getElementById("guide-note");let noteTimer;const say=(text,bad)=>{{note.textContent=text;note.style.background=bad?"#7d3f38":"#2e5a43";note.hidden=false;clearTimeout(noteTimer);noteTimer=setTimeout(()=>note.hidden=true,9000)}};'
         f'window.addEventListener("message",async event=>{{if(event.source!==frame.contentWindow||!event.data||event.data.kind!=="your-media-dashboard-guide-art-v1")return;'
         f'const answer={{kind:"your-media-dashboard-guide-art-saved-v1",id:event.data.id,ok:false,error:""}};'
         f'try{{const res=await fetch("/api/items/{item_id}/guide-art",{{method:"POST",credentials:"same-origin",headers:{{"Content-Type":"application/json","X-CSRF-Token":"{self.session()["csrf"]}"}},body:JSON.stringify({{art:event.data.art}})}});'
         f'if(!res.ok)throw Error((await res.json().catch(()=>null))?.error||"Not saved");answer.ok=true;say(event.data.art.wall||event.data.art.logo?"✓ Artwork saved in your dashboard. If a copy was downloaded, you don’t need it.":"✓ Artwork removed")}}'
         f'catch(err){{answer.error=err.message;say("⚠ Artwork not saved: "+err.message,true)}}frame.contentWindow.postMessage(answer,"*")}});'
         f'const findArt=()=>GuideArt.open({{...{art_script},onSaved:async()=>{{await pending.catch(()=>{{}});frame.src=frame.src;say("✓ Artwork added. It stays with this guide.")}}}});document.getElementById("find-art")?.addEventListener("click",findArt);window.addEventListener("message",event=>{{if(event.source===frame.contentWindow&&event.data?.kind==="your-media-dashboard-guide-find-art-v1"&&document.getElementById("find-art"))findArt()}});'
         f'let lastPayload="",pending=Promise.resolve();window.addEventListener("message",event=>{{'
         f'if(event.source!==frame.contentWindow || !event.data || event.data.kind!=="your-media-dashboard-guide-progress-v1")return;'
         f'const recognised=Boolean(event.data.progress),score=event.data.progress?.gamerscore;const provider=event.data.provider||"unknown";const payload=JSON.stringify({{start:{started},storage:event.data.storage,progress:event.data.progress{",rev" if row["type"]=="shows" else ""}{",mate" if mated is not None else ""}{",...(event.data.play===true?{play:true}:{})" if chart else ""}{",...(event.data.wiped===true?{wiped:true}:{})" if mated is not None else ""}}});'
         f'if(payload===lastPayload)return;lastPayload=payload;'
         f'pending=pending.catch(()=>{{}}).then(async()=>{{'
         f'const res=await fetch("/api/items/{item_id}/guide-progress",{{method:"POST",credentials:"same-origin",'
         f'headers:{{"Content-Type":"application/json","X-CSRF-Token":"{self.session()["csrf"]}"}},body:payload}});'
         f'if(!res.ok){{const reason=await res.json().catch(()=>null);if(reason?.again){{location.reload();await new Promise(()=>{{}})}}throw Error(reason?.error||("Save failed ("+res.status+")"))}}{"const said=await res.json().catch(()=>null);if(said?.finished)doneBar(said.finished);" if row["type"]=="shows" else ""}GuideBar.saved({str(PROFILE.on("achievements") and row["type"]=="games").lower()}&&!score?(recognised?"But this guide shows no Gamerscore":"But this guide doesn’t say how far you are"):"");'
         f'}}).catch(err=>{{GuideBar.failed(err.message);lastPayload=""}});'
         f'}});'
         +(f'const told=new Set();setInterval(async()=>{{try{{const r=await fetch("/api/items/{item_id}/steam",{{credentials:"same-origin"}});if(!r.ok)return;const now=(await r.json()).unlocked,fresh=now.filter(x=>!told.has(x.id));if(fresh.length){{fresh.forEach(x=>told.add(x.id));frame.contentWindow.postMessage({{kind:"your-media-dashboard-steam-v1",unlocked:fresh}},"*")}}}}catch{{}}}},{pace});frame.addEventListener("load",()=>told.clear());' if live else '')+
         (f'let mateBusy=false,mateGo=null;const mateLook=async()=>{{if(mateBusy)return;try{{const r=await(await fetch("/api/friendsync/rev/{item_id}",{{credentials:"same-origin"}})).json();if(!(r.rev>{"rev" if row["type"]=="shows" else "mate"}))return;mateBusy=true;'
          f'const spot=await new Promise(ok=>{{const hear=e=>{{if(e.source!==frame.contentWindow||e.data?.kind!=="your-media-dashboard-spot-v1")return;window.removeEventListener("message",hear);ok(e.data)}};window.addEventListener("message",hear);frame.contentWindow.postMessage({{kind:"your-media-dashboard-spot-v1",now:document.hidden||{js(quiet)}}},"*")}});'
          f'await pending.catch(()=>{{}});{"rev" if row["type"]=="shows" else "mate"}=r.rev;lastPayload="";frame.addEventListener("load",()=>setTimeout(()=>frame.contentWindow.postMessage({{kind:"your-media-dashboard-spot-v1",go:{{top:spot.top,tabs:spot.tabs,inner:spot.inner}}}},"*"),250),{{once:true}});frame.src=frame.src;if(r.say)say("✓ "+r.say)}}catch{{}}finally{{mateBusy=false}}}};setInterval(mateLook,{2000 if quiet else 10000});' if mated is not None else '')+
         f'GuideBar.start({{...{js(bar)},findArt}});</script></body></html>'),look).encode()
   self.send_response(200)
   for key,val in [('Content-Security-Policy',"frame-src 'self'"),('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(page))),('Cache-Control','no-store'),('X-Robots-Tag','noindex, nofollow, noarchive'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer')]:self.send_header(key,val)
   self.end_headers();self.wfile.write(page);return
  file_match=re.fullmatch(r'/walkthrough-files/(\d+)/(\d{10,12}-[a-f0-9]{64})/(.+)',p)
  if file_match:
   item_id=int(file_match.group(1));token=file_match.group(2);relative=file_match.group(3)
   with db() as c:row=c.execute("SELECT id, type, walkthrough_dir, walkthrough_entry, guide_state FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone()
   if not row or not row['walkthrough_dir'] or not check_walkthrough_token(item_id,row['walkthrough_dir'],token):self.error('Walkthrough unavailable',404);return
   root=(WALKS/row['walkthrough_dir']).resolve();target=(root/relative).resolve()
   if not target.is_relative_to(root) or not target.is_file():self.error('Walkthrough file not found',404);return
   content=target.read_bytes()
   if target.suffix.lower() in ('.html','.htm'):
    content=with_links(with_look(adapted_guide_page(noai.with_pad(content),row)))
   elif target.suffix.lower()=='.js':
    pass  # external scripts share the page's storage bridge
   ctype=mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
   if target.suffix.lower() in ('.html','.htm'):ctype='text/html; charset=utf-8'
   self.send_response(200)
   for key,val in [('Content-Type',ctype),('Content-Length',str(len(content))),('Cache-Control','no-store'),('X-Robots-Tag','noindex, nofollow, noarchive'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer')]:self.send_header(key,val)
   self.send_header('Access-Control-Allow-Origin','*')
   if target.suffix.lower() in ('.html','.htm','.svg'):
    # Prevent local HTML/JavaScript from gaining access to the dashboard's origin or auth state.
    self.send_header('Content-Security-Policy',guide_policy(self.headers.get('Host'),' allow-forms allow-downloads allow-modals',target.suffix.lower()!='.svg'));self.send_header('X-DNS-Prefetch-Control','off')
   self.end_headers();self.wfile.write(content);return
  if p=='/robots.txt':
   raw=b'User-agent: *\nDisallow: /\n'
   self.send_response(200)
   self.send_header('Content-Type','text/plain; charset=utf-8')
   self.send_header('Cache-Control','no-store')
   self.send_header('X-Robots-Tag','noindex, nofollow, noarchive')
   self.send_header('Content-Length',str(len(raw)))
   self.end_headers();self.wfile.write(raw);return
  if p in ('/','/static/index.html'):
   look=PROFILE.get()['theme'];self.page_bytes(theme.paint(PROFILE.page((STATIC/'index.html').read_text(encoding='utf-8')),look).replace('.css?v=','.css?look='+theme.tag(look)+'&mode='+PROFILE.get()['mode']+'&v=').encode('utf-8'));return
  icon={'/static/favicon.svg':'svg','/favicon.ico':'ico','/static/favicon.ico':'ico','/static/apple-touch-icon.png':'png'}.get(p)
  if icon:
   file=icons.file(PROFILE,icon);self.send_file(theme.paint(file.read_text(encoding='utf-8'),PROFILE.get()['theme']).encode() if icon=='svg' else file.read_bytes(),{'svg':'image/svg+xml','ico':'image/x-icon','png':'image/png'}[icon],('favicon.' if icon!='png' else 'icon.')+icon,attachment=False);return
  if not p.startswith('/static/') or '..' in p:self.error('Not found',404);return
  if not self.session() and p not in PAGE_FILES:
   self.error('Please sign in',401);return
  if p in ('/static/styles.css','/static/suite.css','/static/makeguide.css','/static/addguide.css','/static/guidebar.css','/static/guideart.js','/static/guidelinks.js'):
   # The colours are in the address, so Settings can show a scheme before it is saved.
   asked=re.fullmatch(r'([0-9a-f]{6})-([0-9a-f]{6})',parse_qs(url.query).get('look',[''])[0]);look=theme.clean({'main':'#'+asked.group(1),'back':'#'+asked.group(2)}) if asked else None if 'look' in parse_qs(url.query) else PROFILE.get()['theme'];how=theme.mode(parse_qs(url.query).get('mode',['light'])[0]) if p.endswith('.css') else 'light'
   if look or how!='light':
    text=(BASE/p.lstrip('/')).read_text(encoding='utf-8');same,_,text=text.partition('/* ---- from here on') if p.endswith('guidebar.css') else ('','',text)
    raw=(theme.paint(same,look)+theme.wear(('/* '+text) if same else text,look,how,(STATIC/'dark.css').read_text(encoding='utf-8') if p.endswith('suite.css') else '')).encode();self.send_response(200)
    for k,v in [('Content-Type','text/css; charset=utf-8' if p.endswith('.css') else 'text/javascript; charset=utf-8'),('Content-Length',str(len(raw))),('Cache-Control','no-store'),('X-Robots-Tag','noindex, nofollow, noarchive'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff')]:self.send_header(k,v)
    self.end_headers();self.wfile.write(raw);return
  self.static_file(p)
 def suite_routes(self,p,method,q):
  """Profile, friends and guide-builder routes. Signed in and CSRF-checked before we get here."""
  if p=='/api/profile' and method=='GET':self.result({**PROFILE.public(),**art_keys()});return True
  if p=='/api/profile' and method=='POST':
   data=self.parse_body(6*1024*1024)
   if 'name' in data and not str(data.get('name') or '').strip():self.error('Your name can’t be empty');return True
   if 'avatar_data' in data:PROFILE.set_avatar(data['avatar_data'])
   before=PROFILE.on('friends')
   current=PROFILE.get();changes={k:data[k] for k in ('name','gamertag','libraries','share_notes','share_guides','guide','guide_ai','guide_where','overlay_off','theme','mode','guide_colours','cards','covers','rotation','calendar','feed','learn_saves','tell_updates','completion','completion_off','score_hidden','icon_style','tick_style','home','home_hide') if k in data}
   if isinstance(data.get('features'),dict):changes['features']={**current['features'],**{k:bool(v) for k,v in data['features'].items() if k in ('achievements','friends')}}
   PROFILE.save(changes)
   if 'theme' in changes or 'name' in changes:icons.settle(PROFILE,DATA.parent)
   if 'calendar' in changes:release_watcher.wake.set()
   if PROFILE.on('friends') and not before and not PEERS.port:PEERS.start(PEER_PORT)
   if PHONE and PROFILE.on('friends')!=before:PHONE.settle()
   self.result({**PROFILE.public(),**art_keys()});return True
  if p=='/api/profile/icons' and method=='POST':
   d=self.parse_body(2*1024*1024)
   if icons.keep(PROFILE,d.get('key'),d.get('pictures')):icons.settle(PROFILE,DATA.parent)
   self.result({'icon':PROFILE.public()['icon']});return True
  if p in ('/api/voices','/api/voices/list','/api/voices/file'):
   if p=='/api/voices/list' and method=='GET':self.result({'voices':voices.shelf(q.get('fresh',['0'])[0]=='1')});return True
   if p=='/api/voices/file' and method=='GET':
    vid=q.get('id',[''])[0];voice=voices.one(vid)
    if not voice:self.error('That voice isn’t here any more.',404);return True
    self.send_file(voices.write(voice).encode('utf-8'),'text/plain; charset=utf-8',vid[2:]+'.txt');return True
   if p!='/api/voices':return False
   vid=''
   if method=='POST':
    d=self.parse_body(400000);do=d.get('do')
    with LOCK:
     kept=json.loads(setting('voices') or '{}')
     if do=='add':
      wanted=voices.listing().get(d.get('id') if isinstance(d.get('id'),str) else '')
      if not wanted:raise ValueError('That voice isn’t in the list any more.')
      kept,vid=voices.add(kept,wanted,'list')
     elif do=='file':kept,vid=voices.add(kept,voices.parse(str(d.get('text') or '')),'file')
     elif do=='remove':
      kept.pop(d.get('id'),None)
      if PROFILE.get()['guide']['voice']==d.get('id'):PROFILE.save({'guide':{**PROFILE.get()['guide'],'voice':'neutral'}})
     else:raise ValueError('Unknown request')
     set_setting('voices',json.dumps(kept,ensure_ascii=False));voices.wear(kept)
   elif method!='GET':return False
   self.result({'id':vid,'mine':voices.mine(),'moods':voices.MOODS,'voices':[{'id':k,'name':v[0],'text':v[1]} for k,v in guides.VOICES.items()],'guide':PROFILE.get()['guide']});return True
  if p=='/api/next/friends' and method=='GET':self.result(friends_like(q.get('type',[''])[0]));return True
  if p=='/api/next/fill' and method=='POST':
   d=self.parse_body(20000);queued=0
   with db() as c:
    for e in (d.get('items') if isinstance(d.get('items'),list) else [])[:50]:
     if not isinstance(e,dict) or type(e.get('id')) is not int or not re.fullmatch(r'\d{1,9}|Q\d{1,12}',str(e.get('found') or '')):continue
     row=c.execute("SELECT attrs FROM items WHERE id=? AND type IN ('games','books','movies','shows')",(e['id'],)).fetchone()
     if not row:continue
     attrs=json.loads(row['attrs'] or '{}');season=str(attrs.get('series_number') or '') if attrs.get('scope')=='One season' else ''
     c.execute('INSERT OR IGNORE INTO to_fill(item_id,found,season) VALUES(?,?,?)',(e['id'],e['found'],int(season) if season.isdigit() else None));queued+=1
    if queued:c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('several_fill',json.dumps({'total':c.execute('SELECT COUNT(*) FROM to_fill').fetchone()[0],'none':0})))
   several_filler.wake.set();self.result({'queued':queued});return True
  if p=='/api/update' and method=='GET':
   manager=os.environ.get('MEDIA_MANAGER','');self.result({**updates.look(VERSION,q.get('fresh',['0'])[0]=='1'),'here':self.at_this_pc(),'can':bool(manager) and Path(manager).is_file()});return True
  if p=='/api/phone' and method=='GET':self.result(PHONE.status(self.at_this_pc()));return True
  if p=='/api/phone' and method=='POST':
   # A lost phone can be removed from anywhere you are signed in. Everything else happens on the PC itself.
   data=self.parse_body(500);do=data.get('do')
   if do=='unlink' and isinstance(data.get('id'),str) and data['id']:PHONE.unlink(data['id']);self.result(PHONE.status(self.at_this_pc()));return True
   if not self.at_this_pc():self.error('Do this on the PC where Your Media Dashboard is installed.',403);return True
   if do=='code':self.result(PHONE.code());return True
   if do=='on':PHONE.switch(True,browse=True)
   elif do=='off':PHONE.switch(False)
   elif do=='friends-on':
    if not PROFILE.on('friends'):self.error('Friends are switched off. Switch them on in Settings, under You.',409);return True
    PHONE.switch(True,browse=True,what='friends')
   elif do=='friends-off':PHONE.switch(False,what='friends')
   elif do=='forget':PHONE.forget()
   else:self.error('Unknown request');return True
   self.result(PHONE.status(True));return True
  if p=='/api/control' and method in ('GET','POST'):
   # Uninstalling and changing what is installed belong to the setup program. This only opens its window, and only for
   # someone sitting at this PC; nothing is removed until they confirm there.
   manager=os.environ.get('MEDIA_MANAGER','');here=self.at_this_pc();ready=bool(manager) and Path(manager).is_file()
   if method=='GET':self.result({'here':here,'ready':ready});return True
   what=self.parse_body(200).get('open')
   if what not in ('uninstall','panel','overlay','update'):self.error('Unknown request');return True
   if not here:self.error('Do this on the PC where Your Media Dashboard is installed.',403);return True
   if not ready:self.error('This copy wasn’t installed with the Your Media Dashboard installer, so there is nothing to open. Delete its folder to remove it.');return True
   open_manager(manager,{'uninstall':['--uninstall'],'overlay':['--overlay'],'update':['--update']}.get(what,[]));self.result({'ok':True});return True
  if p=='/api/profile/avatar' and method=='GET':
   self.send_avatar(PROFILE.avatar_bytes(),PROFILE.display());return True
  if p=='/api/guide-builder' and method=='GET':
   choice=guides.clean({k:q.get(k,[''])[0] for k in ('type','voice')},PROFILE.get()['guide'])
   ai=q.get('ai',['other'])[0];controller=q.get('controller',[''])[0]=='1';controller=controller
   if q.get('upgrade'):
    name,files,_=self.guide_upgrade(lambda k:q.get(k,[''])[0],ai);self.send_file(guides.zipped(files),'application/zip',name);return True
   extra,saves=self.guide_choices(lambda k:q.get(k,[''])[0],ai,controller);self.send_file(guides.pack(choice,ai,controller,extra,saves),'application/zip',guides.file_name(choice));return True
  if p.startswith('/api/guides'):return self.guide_routes(p,method)
  if p=='/api/remake':self.result(self.remake_routes(method,lambda k:q.get(k,[''])[0]));return True
  if p=='/api/maps' or p.startswith('/api/maps/'):return self.map_routes(p.removeprefix('/api/maps').strip('/'),method,lambda k:q.get(k,[''])[0])
  rev=re.fullmatch(r'/api/episodes/rev/(\d{1,12})',p)
  if rev and method=='GET':self.result({'rev':tick_rev(int(rev.group(1)))});return True
  if p.startswith('/api/episodes/') and method=='POST':return self.episode_routes(p[14:])
  if p=='/api/build' or p.startswith('/api/build/'):return self.build_routes(p.removeprefix('/api/build').strip('/'),method,q)
  if p=='/api/steam' or p.startswith('/api/steam/'):return self.steam_routes(p,method,q)
  if p=='/api/guide-add' and method=='GET':self.result(addguide.options(q.get('title',[''])[0],q.get('platform',[''])[0],self.steam_game));return True
  if p=='/api/guide-add' and method=='POST':self.result(addguide.make(self.parse_body(4000),art_into));return True
  dared=re.fullmatch(r'/api/items/(\d{1,12})/dares',p)
  if dared and method in ('GET','POST'):
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(int(dared.group(1)),)).fetchone();linked=c.execute('SELECT appid FROM steam_games WHERE item_id=?',(int(dared.group(1)),)).fetchone()
   if not row or not row['walkthrough_dir']:self.error('No guide attached',404);return True
   self.result(addguide.about(row,linked['appid'] if linked else 0,q.get('look',[''])[0]!='0') if method=='GET' else addguide.post(row,self.parse_body(4000),linked['appid'] if linked else 0));return True
  drawn=re.fullmatch(r'/api/items/(\d{1,12})/icon',p)
  if drawn and method=='GET':
   with db() as c:row=c.execute('SELECT * FROM items WHERE id=?',(int(drawn.group(1)),)).fetchone()
   file=guide_file(row) if row else None;self.result({'icon':guideicons.icon(file,str(q.get('a',[''])[0])[:200]) if file else '','colour':guideicons.colour(file) if file else ''});return True
  follow=re.fullmatch(r'/api/items/(\d+)/steam',p)
  if follow and method=='GET':
   with db() as c:
    row=c.execute('SELECT * FROM items WHERE id=?',(int(follow.group(1)),)).fetchone()
    guide,rows=steam_rows(c,row) if row and row['walkthrough_dir'] and PROFILE.on('achievements') else (None,[])
   if guide and guide['appid']<0:retro.nudge(-guide['appid'])
   self.result({'follows':bool(guide),'unlocked':[{k:r[k] for k in ('api','id','at')} for r in rows]});return True
  played=re.fullmatch(r'/api/items/(\d{1,12})/play',p)
  if played and method in ('GET','POST'):return self.play_routes(int(played.group(1)),method)
  anew=re.fullmatch(r'/api/items/(\d{1,12})/again',p)
  if anew and method in ('GET','POST'):return self.again_routes(int(anew.group(1)),method)
  days=re.fullmatch(r'/api/items/(\d+)/dates',p)
  if days and method=='GET':self.result(self.item_days(int(days.group(1))));return True
  if p=='/api/items/bulk' and method=='POST':return self.bulk(self.parse_body(8*1024*1024))
  if p=='/api/statuses' and method=='POST':return self.statuses(self.parse_body(65536))
  if p.startswith('/api/import/'):return self.import_routes(p,method)
  if p.startswith('/api/several'):return self.several_routes(p,method,q)
  if p=='/api/samples' and method=='POST':
   action=self.parse_body(256).get('action')
   with LOCK,db() as c:
    folders,pictures=samples.remove(c) if action=='remove' else ([],[])
    if action=='keep':samples.keep(c)
    if action=='add' and not samples.ids(c):samples.add(c,WALKS,MEDIA,PROFILE.on('achievements'))
   for folder in folders:
    if re.fullmatch('[a-f0-9]{36}',folder):shutil.rmtree(WALKS/folder,ignore_errors=True)
   for picture in pictures:
    file=MEDIA/Path(picture).name
    if re.fullmatch(r'user-[a-f0-9]{32}\.\w+',file.name):file.unlink(missing_ok=True)
   self.result({'ok':True});return True
  if p=='/api/own' or p.startswith('/api/own/'):return self.own_routes(p.removeprefix('/api/own').strip('/'),method,q)
  if p=='/api/lookup' and method=='GET':self.result({'found':lookup.search(q.get('type',[''])[0],q.get('q',[''])[0])});return True
  if p=='/api/lookup/entry' and method=='GET':self.result(lookup.details(q.get('type',[''])[0],q.get('id',[''])[0],q.get('title',[''])[0][:300]));return True
  if p in ('/api/lookup/pick','/api/lookup/cover') and method=='GET':
   kind,item,title,number=q.get('type',[''])[0],q.get('id',[''])[0],q.get('title',[''])[0][:300],q.get('season',[''])[0]
   if p.endswith('pick'):self.result(several.facts(kind,title,item));return True
   raw=several.cover(kind,title,item,int(number) if re.fullmatch(r'\d{1,4}',number) else None)
   if not raw:self.error('No cover was found',404);return True
   self.send_file(raw,'image/png' if raw[:4]==b'\x89PNG' else 'image/webp' if raw[:4]==b'RIFF' else 'image/jpeg','cover',attachment=False);return True
  if not p.startswith('/api/friends/'):return False
  if not PROFILE.on('friends'):self.error('Friends are switched off in Settings',409);return True
  try:
   if p=='/api/friends/manage' and method=='GET':
    self.result({'url':PEERS.state['url'],'open_port':PEERS.state['open_port'],'port':PEER_PORT,'dashboard_port':PORT,'phone':PHONE.status(self.at_this_pc()) if PHONE else None,'listen_error':PEERS.listen_error,'friends':[friend_card(f) for f in PEERS.friends()]});return True
   if p=='/api/friends/address' and method=='POST':
    if PHONE and PHONE.for_friends():self.error('Friends reach you through Tailscale now. Turn that off first.',409);return True
    data=self.parse_body(4096);PEERS.configure(data.get('url',''),data.get('open_port') is True)
    self.result({'url':PEERS.state['url'],'listen_error':PEERS.listen_error});return True
   if p=='/api/friends/invite' and method=='POST':
    data=self.parse_body(4096);fid,code=PEERS.invite(data.get('name',''),chosen_libraries(data.get('shares')));PEERS.update(fid,own=chosen_own(data.get('own')));self.result({'id':fid,'code':code});return True
   if p=='/api/friends/accept' and method=='POST':
    data=self.parse_body(8192);fid=PEERS.accept(data.get('code',''),chosen_libraries(data.get('shares')))
    if own:=chosen_own(data.get('own')):PEERS.update(fid,own=own);PEERS.wake.set()
    self.result({'friend':friend_card(PEERS.find(fid))});return True
   one=re.fullmatch(r'/api/friends/([0-9a-f]{12})(?:/(avatar|code|sync|address|add|shares))?',p)
   if not one:return False
   fid,action=one.groups()
   if not PEERS.find(fid):self.error('Unknown friend',404);return True
   if action=='avatar' and method=='GET':
    art=PEERS.art(fid,'avatar');self.send_avatar(art[0] if art else None,PEERS.find(fid)['gamertag'] or PEERS.find(fid)['name']);return True
   if action=='add' and method=='POST':self.result(add_from_friend(fid,self.parse_body(4096)));return True
   if action=='code' and method=='GET':self.result({'code':PEERS.code(fid)});return True
   if action=='shares' and method=='POST':data=self.parse_body(4096);PEERS.update(fid,own=chosen_own(data.get('own')) if 'own' in data else PEERS.find(fid).get('own'));PEERS.share(fid,chosen_libraries(data.get('shares')));self.result({'friend':friend_card(PEERS.find(fid))});return True
   if action=='sync' and method=='POST':PEERS.sync(fid);self.result({'friend':friend_card(PEERS.find(fid))});return True
   if action=='address' and method=='POST':PEERS.set_address(fid,self.parse_body(4096).get('url',''));self.result({'friend':friend_card(PEERS.find(fid))});return True
   if action is None and method=='DELETE':PEERS.remove(fid);self.result({'ok':True});return True
  except PeerError as error:self.error(str(error));return True
  return False
 @staticmethod
 def item_days(item_id):
  """The days we can tell for one entry: added here, and what Steam knows when it is a Steam game."""
  with db() as c:
   row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone();link=c.execute('SELECT appid FROM steam_games WHERE item_id=?',(item_id,)).fetchone()
  if not row:raise ValueError('That entry is gone.')
  out={'here':day_added(row),'steam':False}
  if row['type']!='games' or not steam.ready() and not link:return out
  appid=link['appid'] if link else None
  try:
   if steam.ready():
    owned=steam.games();note_played(owned)
    if not appid:appid=next((r['appid'] for r in steam.match(owned,[{'id':1,'title':row['title'],'length':''}],{}) if r['state']=='match'),None)
    if appid:out['first']=steam.local_day(min((t for t in steam.unlocked(appid).values() if t),default=0))
  except steam.SteamError:pass  # what was written down earlier will do
  if not appid:return out
  days=json.loads(setting('steam_days') or '{}')
  return {**out,'steam':True,**{k:(days.get(k) or {}).get(str(appid),'') for k in ('got','played')}}
 def bulk(self,d):
  """Edit or delete several entries at once."""
  undo=d.get('undo');ids=[u.get('id') for u in undo if isinstance(u,dict)] if isinstance(undo,list) else d.get('ids')
  if not isinstance(ids,list) or not ids or len(ids)>20000 or any(type(i) is not int for i in ids):raise ValueError('Choose at least one entry.')
  own=every_status();known=known_days();rows=[];aired=d.get('aired') if isinstance(d.get('aired'),dict) and all(isinstance(x,dict) for x in d['aired'].values()) else {}  # looked up by the page, before it asks for the change
  with LOCK,db() as c:
   c.execute('BEGIN IMMEDIATE')
   for i in dict.fromkeys(ids):
    row=c.execute('SELECT * FROM items WHERE id=?',(i,)).fetchone()
    if row:rows.append(row)
   if d.get('action')=='delete':
    if d.get('confirm')!='DELETE':raise ValueError('Type DELETE to confirm.')
    c.executemany('DELETE FROM items WHERE id=?',[(r['id'],) for r in rows]);c.executemany("INSERT INTO audit_log(event,item_id) VALUES('delete',?)",[(r['id'],) for r in rows])
   else:
    back=[];changed=[];before={u['id']:u.get('attrs') for u in undo if isinstance(u,dict)} if undo else {}
    for row in rows:
     attrs=json.loads(row['attrs'] or '{}')
     if undo:
      old=clean_attrs({k:v for k,v in (before[row['id']] or {}).items() if k in shelf.KEEP});new={**{k:v for k,v in attrs.items() if k not in shelf.KEEP},**old}
     else:new=fitted(row['type'],shelf.change(attrs,d,own,{'here':day_added(row),**known.get(str(row['id']),{}),**{k:x for k,x in (aired.get(str(row['id'])) or {}).items() if k in ('first','last')}}))
     if new==attrs:continue
     back.append({'id':row['id'],'attrs':{k:attrs[k] for k in shelf.KEEP if k in attrs}});changed.append(row['id'])
     c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(new,ensure_ascii=False),row['id']))
    c.execute("INSERT INTO audit_log(event,item_id) VALUES('bulk-edit',NULL)")
  if d.get('action')=='delete':remove_files(rows);self.result({'deleted':[r['id'] for r in rows]});return True
  self.result({'changed':len(changed),'undo':back});return True
 def statuses(self,d):
  """Your own statuses and the colours they all wear. Renaming or removing one takes its entries along."""
  own=[dict(s) for s in PROFILE.get()['statuses']];look=json.loads(json.dumps(PROFILE.get()['status_look']));action=d.get('action');move=None
  if action=='category':  # a colour and an emoji for one of your categories; a new name takes them along
   mine=dict(PROFILE.get()['category_tones']);name,old=(shelf.line(d.get(k),shelf.MAX_NAME+10).lower() for k in ('name','old'));tone=d.get('tone') or mine.get(old) or mine.get(name) or 'grey'
   if tone not in shelf.TONES:raise ValueError('Choose one of the colours.')
   icons=dict(PROFILE.get()['category_icons']);icon=icons.get(old) or icons.get(name) or ''
   if isinstance(d.get('icon'),str):
    icon=shelf.icon(d['icon'])
    if d['icon'].strip() and not icon:raise ValueError('That isn’t an emoji. Pick one from the list, or paste one.')
   mine.pop(old,None);icons.pop(old,None);icons.pop(name,None)
   if name:mine[name]=tone
   if name and icon:icons[name]=icon
   PROFILE.save({'category_tones':mine,'category_icons':icons,**({'rotation':layout.renamed(PROFILE.get()['rotation'],d['old'],name and shelf.line(d.get('name'),shelf.MAX_NAME+10)),'home_hide':[x for c in PROFILE.get()['home_hide'] if (x:=(name and shelf.line(d.get('name'),shelf.MAX_NAME+10)) if c.casefold()==str(d['old']).casefold() else c)]} if d.get('old') else {})});self.result({'profile':{**PROFILE.public(),**art_keys()},'moved':0});return True
  if action=='look':look=shelf.look({**(d.get('look') if isinstance(d.get('look'),dict) else {}),'hidden':look['hidden']})
  elif action=='hide':  # only out of sight on your own library pages: nothing is changed, counted differently or kept from friends
   name=shelf.named(d.get('name'),own)
   if not name:raise ValueError('That status is gone. Reload the page.')
   look['hidden']=[h for h in look['hidden'] if h!=name]+([name] if d.get('on') is True else [])
  else:
   name=shelf.line(d.get('name'),shelf.MAX_NAME);old=next((s for s in own if s['name']==d.get('old')),None)
   if action in ('add','change'):
    if not name:raise ValueError('Give it a name first.')
    if d.get('like') not in shelf.STATUSES:raise ValueError('Choose what it counts as.')
    if shelf.plain(name) in shelf.ALSO or any(shelf.plain(s['name'])==shelf.plain(name) for s in own if s is not old):raise ValueError(f'There already is a status called “{name}”, or one that means the same.')
    if action=='add':
     if len(own)>=shelf.MAX_OWN:raise ValueError(f'You can have {shelf.MAX_OWN} statuses of your own.')
     own.append({'name':name,'like':d['like']})
    elif old:move=(old['name'],name);old.update(name=name,like=d['like'])
   elif action=='remove' and old:own.remove(old);move=(old['name'],old['like']);look['tones'].pop(old['name'],None)
   if action!='add' and not old:raise ValueError('That status is gone. Reload the page.')
   if move:look['hidden']=[name if h==move[0] and action=='change' else h for h in look['hidden'] if h!=move[0] or action=='change']
   if action=='change' and move[0]!=move[1] and move[0] in look['tones']:look['tones'][move[1]]=look['tones'].pop(move[0])
   if d.get('tone') in shelf.TONES and action!='remove':look['tones'][name]=d['tone']
  moved=0
  with LOCK:
   if move and move[0]!=move[1]:
    with db() as c:
     for row in c.execute('SELECT id,attrs FROM items').fetchall():
      attrs=json.loads(row['attrs'] or '{}')
      if shelf.plain(attrs.get('status'))==shelf.plain(move[0]):attrs['status']=move[1];moved+=1;c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),row['id']))
  PROFILE.save({'statuses':own,'status_look':look});self.result({'profile':{**PROFILE.public(),**art_keys()},'moved':moved});return True
 CHECKING={}
 def map_learnt(self,item_id):
  """What an AI worked out belongs to the game, so its other guides get it too."""
  try:mapping.take(guide_of(item_id))
  except (ValueError,OSError):pass
 COUNTED={}
 def standing(self,row):
  """How one game's guide is doing: how much of it ticks itself, and whether there's something to do. For the pages What ticks itself and Ask my AI."""
  item=row['id'];file=guide_file(row);chart=playsync.guide_map(file);follows=steam.guide_map(file) if PROFILE.on('achievements') else None;live=bool(follows) and watching(follows);why=ruled(item) if chart else ''
  chart=None if why or chart and playsync.refused(chart) else chart;on=bool(chart and playsync.choice(item,chart));now=learn.state(item);learning=bool(now and not now['off'] and not now['blind'] and learn.ALLOWED());how=mapping.progress(item)
  more=0 if why else mapping.better(item) or (mapping.newer(row['title']) if chart else 0) or how['hand'];auto=total=0
  if chart or live:
   key=(str(file),file.stat().st_mtime_ns,live,tuple(playsync.left_out(item)))
   if self.COUNTED.get(item,(None,))[0]!=key:
    try:
     g=remake.Guide(file.read_bytes());rows,_=remake.picked(g,[]);links=remake.links_of(g,rows) if chart else {};out=set(key[3]);got=(sum(r['id'] in links and r['id'] not in out or live and bool(r.get('api')) for r in rows),len(rows))
    except (ValueError,KeyError,TypeError,OSError):got=(len(playsync.covers(chart)) if chart else len(follows['achievements']),0)
    self.COUNTED[item]=(key,got)
   auto,total=self.COUNTED[item][1]
  return {'id':item,'title':row['title'],'auto':auto,'total':total,'more':more,'learning':learning,'on':on or live,'can':bool(chart),'left':how['ticks']-how['worked'],'reads':bool(chart),
   'state':'ready' if more else 'off' if chart and not on and not live else 'learning' if learning else 'on' if on or live else 'hand'}
 def play_check(self,item_id,chart,do,d):
  """Which program it is, what the save says about each match, and only then: on. more, add: only what the guide gets on top of that."""
  full=None
  if do=='more':
   guide=guide_of(item_id);_,full=mapping.improved(guide) if guide else (0,None)
   if not full:raise ValueError('This guide has everything already.')
   old,chart=chart,playsync.understand(full);chart['mark']='more '+gamemap.rev(gamemap.load(guide['title']))
   if not playsync.choice(item_id,old):raise ValueError('Turn it on first.')
  if playsync.refused(chart):raise ValueError(playsync.WHY_NOT)
  known=playsync.choice(item_id,chart)
  title=self.game_title(item_id);fairplay.check(title,0,[known['folder']] if known and known['folder'] else [])
  if do=='on':
   wait=self.CHECKING.get(item_id)
   if wait and wait['program'] is not None and wait['single'] and d.get('offline') is not True:raise ValueError('Tick first that you play this in single player.')
   if not wait or wait['mark']!=chart['mark']:raise ValueError('It has to look at your save again first.')
   ids=set(playsync.covers(chart))|wait['ids'];skip=[x for x in (d.get('skip') if isinstance(d.get('skip'),list) else []) if isinstance(x,str) and x in ids]
   if wait['program'] is None:playsync.leave_out(item_id,skip)
   else:playsync.turn_on(item_id,chart,wait['program'],skip);self.go_on_learning(item_id,chart,wait['program'],d.get('learn') is not False)
   self.CHECKING.pop(item_id,None);return {'on':True}
  if do=='got':
   # What an AI gave back for a guide that reads the save already. Only what's new is looked at, and nothing may get lost.
   if not self.at_this_pc():raise ValueError(self.NEEDS_PC)
   raw=playsync.pasted(d.get('text'));guide=guide_of(item_id);names={**mapping.titles_of(guide['raw']),**{k:v for k,v in chart['names'].items() if v}};fresh=playsync.understand(raw)
   lost=set(playsync.covers(chart))-set(playsync.covers(fresh))-set(playsync.left_out(item_id))
   if lost:raise ValueError(f'It leaves out {len(lost)} that tick{"s itself" if len(lost)==1 else " themselves"} now. Ask your AI: “Give me the complete map again, with everything that was in it already.”')
   if not known or playsync.asked(fresh)['exe']!=known.get('exe'):
    with LOCK:playsync.put_map(guide['file'],raw)
    playsync.turn_off(item_id);self.map_learnt(item_id);return {'off':True}
   have={*playsync.covers(chart),*((playsync.look(item_id,chart) or {}).get('items') or ())};rows=[{**r,'name':r['name'] or names.get(r['id'],'')} for r in playsync.check(fresh,known['folder']) if r['id'] not in have]
   self.CHECKING[item_id]={'mark':'got','program':None,'single':False,'ids':{r['id'] for r in rows},'full':raw};return {'matches':rows}
  if do=='add':
   wait=self.CHECKING.get(item_id);guide=guide_of(item_id)
   if not wait or not wait.get('full') or not guide or wait['mark']!='got' and wait['mark']!='more '+gamemap.rev(gamemap.load(guide['title']) or {'sources':[],'facts':{}}):raise ValueError('It has to look at your save again first.')
   skip=[x for x in (d.get('skip') if isinstance(d.get('skip'),list) else []) if isinstance(x,str) and x in wait['ids']]
   with LOCK:playsync.put_map(guide['file'],wait['full'])
   playsync.go_on(item_id,playsync.guide_map(guide['file']),[*playsync.left_out(item_id),*skip])
   if self.CHECKING.pop(item_id)['mark']=='got':self.map_learnt(item_id)
   return {'on':True}
  if do=='more':
   if known is None:known=playsync.choice(item_id,old)
   folder=known['folder'];have={*playsync.covers(old),*((playsync.look(item_id,old) or {}).get('items') or ())};rows=[r for r in playsync.check(chart,folder) if r['id'] not in have]
   self.CHECKING[item_id]={'mark':chart['mark'],'program':None,'single':False,'ids':{r['id'] for r in rows},'full':full};read_=lambda m:list(dict.fromkeys(playsync.shown(x) for x in m['sources']));return {'matches':rows,'also':[x for x in read_(chart) if x not in read_(old)] if self.at_this_pc() else []}
  if do=='matches':
   if not known:raise ValueError('Turn it on first.')
   program,folder=None,known['folder']
  else:
   program=folder=None;title=self.game_title(item_id)
   if not chart['exe']:program,folder='none needed',''
   elif d.get('ask') is not True:
    spots=[]
    for x in playsync.remembered(title)+[str(h.joinpath(*chart['exe'])) for h in savekit.game_homes(savekit.titles(title)+savekit.titles(chart['game']))]:
     try:spot=playsync.folder_of(chart,x)
     except (ValueError,OSError):continue
     if spot.joinpath(*chart['exe']).is_file() and spot not in [a for _,a in spots]:spots.append((x,spot))
    if len(spots)==1:program,folder=spots[0][0],str(spots[0][1])
   if not program:
    if not self.at_this_pc():raise ValueError('Your dashboard can’t tell which game it is by itself. Do this on the PC you play on, and choose it there.')
    program=LAUNCHER.ask_program('Choose '+chart['exe'][-1],False)
    if not program:return {'closed':True}
    folder=str(playsync.folder_of(chart,program));playsync.remember(title,program)
  kind,what=fairplay.look(title,0,[folder] if folder else [])
  if kind=='no':raise ValueError(fairplay.why(title,what))
  rows=playsync.check(chart,folder,(playsync.again_of(item_id) or {}).get('at',0));self.CHECKING[item_id]={'mark':chart['mark'],'program':program,'single':kind=='ask','ids':{r['id'] for r in rows}}
  return {'matches':rows,'skip':playsync.left_out(item_id),'game':chart['game'],'warning':fairplay.warning(title,what) if kind=='ask' else '','place':' › '.join(Path(folder).parts[-2:]) if folder and self.at_this_pc() else ''}
 def game_title(self,item_id):
  with db() as c:row=c.execute('SELECT title FROM items WHERE id=?',(item_id,)).fetchone()
  return row['title'] if row else ''
 def auto_ids(self,item_id,chart,now):
  """What the guide's map covers, apart from the matches the owner left out."""
  skip=set((playsync.choice(item_id,chart) or {}).get('skip') or [])
  return [i for i in dict.fromkeys([*playsync.covers(chart),*(now['items'] if now else ())]) if i not in skip][:3000]
 def go_on_learning(self,item_id,chart,program=None,wanted=True):
  """A guide that ticks itself goes on learning from the files its map reads, unless its owner would rather not. What was noted before stays either way."""
  if not learn.ALLOWED():return False
  if not wanted:learn.rest(item_id);return False
  known=playsync.choice(item_id,chart);program=program if program and Path(program).is_file() else str(Path(known['folder']).joinpath(*chart['exe'])) if known and known['folder'] and chart['exe'] else None
  try:return learn.follow_map(item_id,self.game_title(item_id),chart,known['folder'] if known else '',program)
  except ValueError:return False
 def learning(self,item_id,row,here):
  """What is being learnt from the save, whether or not the guide ticks itself."""
  now=learn.state(item_id) if row else None
  if now and not here:now['names']=[]  # where the save is stays on this PC
  if now:now.pop('files',None)
  return {'learning':now,'saves':self.saves_told(item_id,here) if row else None,'learns':learn.ALLOWED(),'learnt':bool(now),'waiting':(('locked' if one.get('locked') else True) if row and (one:=learn.waits().get(learn.plain(row['title']))) else False)}
 @staticmethod
 def save_key(path):return hashlib.sha256(str(path).lower().encode()).hexdigest()[:12]
 def saves_told(self,item_id,here):
  """Which saves it learns from, and which are left out. Their names and their folder are only told on this PC."""
  now=learn.state(item_id) or {};out=playsync.left_files(item_id);rows=[{'path':f['path'].lower(),'name':f['name'],'at':f['at'],'times':f['times'],'out':f['out'] or f['path'].lower() in out} for f in now.get('files') or []]
  rows+=[{'path':p,'name':re.split(r'[\\/]',p)[-1],'at':0,'times':0,'out':True} for p in out if p not in {r['path'] for r in rows}];folder=re.split(r'[\\/]',(now.get('files') or [{'path':''}])[0]['path'])[-2:-1]
  if not rows:return None
  return {'files':[{'key':self.save_key(r['path']),**({'name':r['name']} if here else {}),'at':r['at'],'times':r['times'],'out':r['out']} for r in rows[:30]],'folder':folder[0] if folder and here else ''}
 def save_answer(self,c,row,chart,d):
  """New save found. What is it?"""
  item=row['id'];what=d.get('what');playsync.look(item,chart);was=playsync.runs_of(item);a=playsync.answer(item,chart,what,str(d.get('key') or ''));now=playsync.runs_of(item)
  if what=='ignore' and not a['same']:learn.leave(item,path=a['path'])
  if what=='new':playsync.put_runs(item,was);start_again(c,row,'keep');playsync.begin_with(item,a,now['out']);learn.arrived(item)  # what was known goes with what can be brought back
  return {'ok':True}
 BODY=None
 def play_first(self,item_id,row):
  """The steps that work without a map in the guide: learning from play, and a map that came by itself."""
  d=self.parse_body(6*1024*1024);self.BODY=d;do=d.get('do')
  if do in ('map','unlearn') and not self.at_this_pc():self.error(self.NEEDS_PC,403);return True
  if do=='unlearn':learn.forget(item_id);mapping.forget(row['title']);learn.unwait(row['title']);return {'learning':None}
  if do=='rest':learn.rest(item_id);return {'learning':learn.state(item_id)}
  if do=='learn':
   learn.allowed()
   chart=playsync.guide_map(guide_file(row));fairplay.check(row['title'],0,[])
   if learn.there(item_id):learn.rest(item_id,False)
   if chart and playsync.choice(item_id,chart):self.go_on_learning(item_id,chart)
   if not learn.there(item_id):raise ValueError('There’s nothing in this game’s save to learn from. It may be locked, or the game hasn’t saved yet.')
   return {'learning':learn.state(item_id)}
  if do=='did':
   title=row['title'];chart=playsync.guide_map(guide_file(row));before,after=d.get('before'),d.get('after')
   if chart and all(isinstance(x,dict) and len(x)<=40 and all(isinstance(k,str) and isinstance(v,str) for k,v in x.items()) for x in (before,after)):undo.note(item_id,title,before,after,self.auto_ids(item_id,chart,playsync.look(item_id,chart)))
   return {'ok':True}
  if do=='undo':
   chart=playsync.guide_map(guide_file(row))
   with together.LOCK:
    with LOCK,db() as c:
     kept=json.loads(c.execute('SELECT guide_state FROM items WHERE id=?',(item_id,)).fetchone()[0] or '{}');fresh,many=undo.take_back(item_id,row['title'],kept,d.get('last') is True)
     c.execute('UPDATE items SET guide_state=? WHERE id=?',(json.dumps(fresh,ensure_ascii=False),item_id))
    if TOGETHER:TOGETHER.notice(item_id,meant=True)  # they were ticked wrongly, so a friend shouldn't keep them because of me
   playsync.turn_off(item_id);return {'undone':many}
  if do=='sent':mapping.sent(item_id);return {'ok':True}
  if do=='save':
   chart=playsync.guide_map(guide_file(row))
   if not chart:raise ValueError('That question is gone. The save has changed since.')
   with LOCK,db() as c:return self.save_answer(c,row,chart,d)
  if do=='leave':  # somebody else's save, or back again
   key,off=d.get('key'),d.get('out') is not False;known={self.save_key(p):p for p in [*(f['path'].lower() for f in (learn.state(item_id) or {}).get('files') or []),*playsync.left_files(item_id)]}
   if key not in known:raise ValueError('That save isn’t there any more.')
   playsync.leave_file(item_id,known[key],off);learn.leave(item_id,path=known[key],out=off);return {'ok':True}
  if do=='last':
   chart=playsync.guide_map(guide_file(row));names={**mapping.titles_of(guide_file(row).read_bytes()),**({k:v for k,v in chart['names'].items() if v} if chart else {})}
   return {'ticks':undo.recent(item_id,row['title'],names,playsync.left_out(item_id))}
  if do=='wrong':return self.play_wrong(item_id,row,d.get('id'))
  if do=='carry':playsync.carry_on(item_id);return {'ok':True}
  if do=='map':
   with LOCK:playsync.new_map(guide_file(row),d.get('text'))
   return {'ok':True}
  return None
 NEEDS_PC='Do this on the PC you play on.'
 def play_wrong(self,item_id,row,i):
  """One thing ticked itself and shouldn't have: it unticks, and stays that way. What was learnt about it is thrown away too, so no other guide gets it."""
  chart=playsync.guide_map(guide_file(row));known=undo.recent(item_id,row['title'],{},(),5000)
  if not isinstance(i,str) or i not in {x['id'] for x in known} and i not in (playsync.covers(chart) if chart else ()):raise ValueError('That one isn’t in this guide any more.')
  with LOCK,db() as c:
   kept=json.loads(c.execute('SELECT guide_state FROM items WHERE id=?',(item_id,)).fetchone()[0] or '{}');fresh,found=undo.untick(item_id,row['title'],kept,i)
   if found:c.execute('UPDATE items SET guide_state=? WHERE id=?',(json.dumps(fresh,ensure_ascii=False),item_id))
  if chart and playsync.choice(item_id,chart):playsync.leave_out(item_id,sorted({*playsync.left_out(item_id),i}))
  mapping.wrong(item_id,i);return {'unticked':found}
 def again_routes(self,item_id,method):
  """Starting this guide again from nothing, and going back to what was there. See again.py."""
  d=self.parse_body(1000) if method=='POST' else {}
  with LOCK,db() as c:
   row=c.execute("SELECT * FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone()
   if not row or not row['walkthrough_dir']:self.error('That one has no guide.',404);return True
   if d.get('do')=='start':start_again(c,row,d.get('site'))
   elif d.get('do')=='back':again.back(c,row);refill(c,item_id)
   elif d.get('do')=='count':playsync.count_them(item_id);learn.arrived(item_id)
   elif method=='POST':raise ValueError('Unknown request')
   row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone();guide=steam.guide_map(guide_file(row)) if row['type']=='games' and PROFILE.on('achievements') else None
   told=again.told(c,row,playsync.guide_map(guide_file(row)) if row['type']=='games' else None,guide,bool(guide) and watching(guide),unlocks_of(c,guide));item=item_json(row)
  if method=='POST':steam.WAKE.set();retro.WAKE.set()
  self.result({**told,'item':item});return True
 def play_routes(self,item_id,method):
  """What a game's own save says is done, for a guide that brings a map of it. Which folder that save is in is never told."""
  here=self.at_this_pc()
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item_id,)).fetchone()
  chart=playsync.guide_map(guide_file(row)) if row and row['walkthrough_dir'] else None
  if method=='POST':
   if row and row['walkthrough_dir'] and (first:=self.play_first(item_id,row)) is not None:
    if first is not True:self.result(first)
    return True
   if not chart:self.error('That game has no guide that can read its save.',404);return True
   d=self.BODY;do=d.get('do')
   if do=='off':playsync.turn_off(item_id);learn.rest(item_id)
   elif do in ('check','on','matches','more','got','add'):self.result(self.play_check(item_id,chart,do,d));return True
   elif do=='choose':
    if not here:self.error(self.NEEDS_PC,403);return True
    if playsync.refused(chart):raise ValueError(playsync.WHY_NOT)
    program=LAUNCHER.ask_program('Choose '+chart['exe'][-1],False) if chart['exe'] else 'none needed'
    if program:playsync.turn_on(item_id,chart,program)
   else:raise ValueError('Unknown request')
  why=ruled(item_id) if row else ''
  now=playsync.look(item_id,chart) if chart and not why else None
  how=mapping.progress(item_id) if row and row['walkthrough_dir'] and not why else {'ticks':0,'worked':0,'hand':0,'ask':False}
  self.result({'title':row['title'] if row else '','better':mapping.better(item_id) if row and not why else 0,'newer':mapping.newer(row['title']) if row and chart and not why else 0,'ready':how['hand'],'ask':how['ask'],'worked':how['worked'],'noted':how['ticks'],'follows':bool(chart),'on':bool(now),'here':here,'refused':why if chart and why else playsync.WHY_NOT if chart and playsync.refused(chart) else '','items':now['items'] if now else {},'dates':now['dates'] if now else {},'first':bool(now) and playsync.first(item_id),
               **self.learning(item_id,row,here),'ids':self.auto_ids(item_id,chart,now) if chart else [],'ruled':why,'paused':{**now['paused'],'text':playsync.WHY_PAUSED[now['paused']['why']]} if now and now.get('paused') else None,'undo':undo.told(item_id,row['title'],chart['names'] if chart else {}) if row else None,'read':now['read'] if now else None,'problem':now['problem'] if now else '','several':now['several'] if now else 0,'again':now['again'] if now else '','held':now['held'] if now else 0,'runs':now['runs'] if now else 0,
               'new':{**{k:v for k,v in now['new'].items() if k!='path'},**({'name':re.split(r'[\\/]',now['new']['path'])[-1]} if here else {})} if now and now.get('new') else None});return True
 def at_this_pc(self):
  """True only for a browser on this computer. Requests through a tunnel or proxy also arrive from 127.0.0.1, so look at the rest too."""
  host=urlsplit('//'+self.headers.get('Host','')).hostname
  return (ipaddress.ip_address(self.client_address[0]).is_loopback and host in ('127.0.0.1','localhost')
   and not any(self.headers.get(h) for h in ('CF-Connecting-IP','X-Forwarded-For','X-Forwarded-Host','X-Real-IP','Forwarded','Via')))
 def steam_return(self,q):
  """Back from Steam's sign-in page."""
  if not self.session():problem='Sign in to your dashboard first, then try again.'
  else:
   try:steam.finish_login(q);problem=''
   except steam.SteamError as error:problem=str(error)
  self.page_bytes((f'<!DOCTYPE html><html lang="en" style="color-scheme:{scheme()}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Steam</title>'
   +('' if problem else '<meta http-equiv="refresh" content="0;url=/#steam">')
   +f'<body style="font:600 16px system-ui;background:light-dark(#fbf6ea,#201c13);color:light-dark(#274a3a,#cfe0d6);display:grid;place-items:center;min-height:90vh;margin:0;padding:20px;text-align:center"><div><p>{html.escape(problem or "Signed in. Taking you back…")}</p><p><a href="/#steam" style="color:inherit">Back to your dashboard</a></p></div></body></html>').encode())
 def steam_routes(self,p,method,q):
  """Optional. See steam.py for what is asked of Steam, and what is kept."""
  part=p.removeprefix('/api/steam').strip('/')
  if part=='' and method=='GET':self.result(steam.public());return True
  if part=='' and method=='DELETE':
   steam.forget()
   with db() as c:c.execute('DELETE FROM steam_unlocks');c.execute("DELETE FROM settings WHERE key='steam_days'")
   self.result(steam.public());return True
  if part=='login' and method=='POST':
   origin=self.headers.get('Origin') or 'http://'+self.headers.get('Host','')
   if not re.fullmatch(r'https?://[A-Za-z0-9.\-\[\]:]{1,250}',origin):self.error('Open your dashboard by its usual address first.');return True
   self.result({'url':steam.start_login(origin)});return True
  if part=='key' and method=='POST':
   steam.save_key(self.parse_body(2000).get('key'));steam.WAKE.set();self.result(steam.public());return True
  if part=='news' and method=='GET':
   after=q.get('after',['-1'])[0];told=steam.news(int(after) if re.fullmatch(r'\d{1,9}',after) else -1,6 if q.get('wait',[''])[0]=='1' else 0);asks=playsync.asks()
   if asks:
    with db() as c:told={**told,'saves':[{'item':i,'key':k,'game':r['title']} for i,k in list(asks.items())[:5] if (r:=c.execute('SELECT title FROM items WHERE id=?',(i,)).fetchone())]}
   self.result(told);return True
  if part=='filling' and method=='GET':self.result(self.steam_filling());return True
  if part=='filling' and method=='DELETE':
   with db() as c:c.execute("DELETE FROM settings WHERE key='steam_fill'")
   self.result(self.steam_filling());return True
  if part=='sync' and method=='POST':
   with steam.LOCK:
    body=self.parse_body(200)
    if steam.saved():steam.write({**steam.saved(),**({'hours':body['hours'] is True} if 'hours' in body else {'sync':body.get('on') is True})})
   steam.WAKE.set();steam_hours.wake.set();self.result(steam.public());return True
  if not steam.ready():self.error('Connect Steam first.',409);return True
  if part=='check' and method=='POST':steam.WAKE.set();steam_hours.wake.set();self.result({'ok':True});return True
  if part=='library' and method=='GET':self.result({'games':self.steam_library(q.get('fresh',[''])[0]=='1'),'last':self.steam_last(),'filling':self.steam_filling()});return True
  if part=='game' and method=='GET':self.result(self.steam_game(q.get('title',[''])[0],q.get('appid',[''])[0]));return True
  if part=='retry' and method=='POST':
   with db() as c:before=c.execute(WAITING).fetchone()[0];fill_started(c,before,c.execute("UPDATE steam_games SET details='steam' WHERE details='none'").rowcount)
   steam_filler.wake.set();self.result(self.steam_filling());return True
  if part=='redo' and method=='POST':
   with db() as c:before=c.execute(WAITING).fetchone()[0];fill_started(c,before,c.execute("UPDATE steam_games SET details='redo' WHERE details='done' AND item_id IN (SELECT id FROM items WHERE updated_at=created_at)").rowcount)
   steam_filler.wake.set();self.result(self.steam_filling());return True
  if part=='import' and method=='POST':return self.steam_import()
  if part=='licences' and method=='POST':
   rows,got=steam.licences(self.parse_body(6*1024*1024).get('text'),steam.games())
   if not rows:raise ValueError('No dates were found in that. On Steam’s licences page, press Ctrl + A, then Ctrl + C, and paste it here.')
   with LOCK:days=json.loads(setting('steam_days') or '{}');set_setting('steam_days',json.dumps({**days,'got':{**(days.get('got') or {}),**{str(k):v for k,v in got.items()}}}))
   self.result({'found':len(got),'games':len(steam.games()),'known':known_days()});return True
  if part=='undo' and method=='POST':return self.steam_undo()
  return False
 @staticmethod
 def steam_filling():
  with db() as c:
   n={r[0]:r[1] for r in c.execute('SELECT details,COUNT(*) FROM steam_games GROUP BY details')}
   old=c.execute("SELECT COUNT(*) FROM steam_games s JOIN items i ON i.id=s.item_id WHERE s.details='done' AND i.updated_at=i.created_at").fetchone()[0]
  left=sum(n.get(k,0) for k in ('wikipedia','steam','facts','redo'))
  return {'left':left,'covers':n.get('steam',0),'done':n.get('done',0)+n.get('exact',0),'none':n.get('none',0),'old':old,'total':max(left,json.loads(setting('steam_fill') or '{}').get('total',0)),'stuck':steam_filler.stuck and left>0}
 @staticmethod
 def steam_last():
  batches=json.loads(setting('steam_imports') or '[]')
  return {'at':batches[-1]['at'],'added':len(batches[-1]['added']),'filled':len(batches[-1]['filled'])} if batches else None
 @staticmethod
 def steam_library(fresh=False):
  owned=steam.games(fresh=fresh);note_played(owned)
  if steam.hours_on():new_hours(owned)
  with db() as c:
   items=[{'id':r['id'],'title':r['title'],'length':json.loads(r['attrs'] or '{}').get('length','')} for r in c.execute("SELECT id,title,attrs FROM items WHERE type='games' ORDER BY id")]
   links={r['appid']:{'item':r['item_id'],'hours':r['hours']} for r in c.execute('SELECT * FROM steam_games')}
  return steam.match(owned,items,links)
 def steam_game(self,title,appid=''):
  """Which Steam game a guide is for: the one linked to that entry, the one with that name, or a store address someone pasted."""
  found=re.fullmatch(r'\s*(?:https?://store\.steampowered\.com/app/)?(\d{1,10})(?:[/?#].*)?\s*',str(appid or ''));name=str(title or '')[:300]
  if appid and not found:raise ValueError('Paste the address of its Steam store page, such as store.steampowered.com/app/620.')
  if found:number=int(found.group(1));game=next((g for g in steam.games() if g['appid']==number),None);name=game['name'] if game else name
  else:
   with db() as c:row=next((r for r in c.execute("SELECT i.title,s.appid FROM steam_games s JOIN items i ON i.id=s.item_id") if steam.plain(r['title'])==steam.plain(name)),None)
   number=row['appid'] if row else next((r['appid'] for r in steam.match(steam.games(),[{'id':1,'title':name,'length':''}],{}) if r['state'] in ('match','maybe')),None)
   if not number:return {'appid':None}
   game=next((g for g in steam.games() if g['appid']==number),None);name=game['name'] if game else name
  rows=steam.achievements(number);return {'appid':number,'name':name,'count':len(rows)}
 def steam_import(self):
  d=self.parse_body(2*1024*1024);wanted={r['appid']:r for r in (d.get('games') or []) if isinstance(r,dict) and type(r.get('appid')) is int}
  status=shelf.named(d.get('status'),PROFILE.get()['statuses']) or 'Backlog';played=d.get('played') is True and like(status)=='Completed';prefer='wikipedia' if d.get('covers')=='wikipedia' else 'steam'
  chosen=[(g,wanted[g['appid']].get('do')) for g in self.steam_library() if g['appid'] in wanted]
  if not chosen:self.error('Choose at least one game.');return True
  added,filled=[],[]
  with LOCK,db() as c:
   c.execute('BEGIN IMMEDIATE');waiting=c.execute(WAITING).fetchone()[0]
   for g,do in chosen:
    row=c.execute("SELECT id,attrs FROM items WHERE id=? AND type='games'",(g['item'],)).fetchone() if g.get('item') and do!='add' else None
    if row:
     # An entry that is already there keeps everything. Its hours are filled in when empty, when Steam wrote them before, or when asked.
     attrs=json.loads(row['attrs'] or '{}');before=str(attrs.get('length') or '');link=c.execute('SELECT appid,hours FROM steam_games WHERE item_id=?',(row['id'],)).fetchone()
     write=bool(g['hours']) and (not before.strip() or do=='hours' or bool(link) and link['hours']==before)
     filled.append([row['id'],before,g['hours'] if write else None,[link['appid'],link['hours']] if link else None])
     if write:attrs['length']=g['hours'];c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),row['id']))
     c.execute('DELETE FROM steam_games WHERE item_id=? OR appid=?',(row['id'],g['appid']))
     c.execute('INSERT INTO steam_games(item_id,appid,hours) VALUES(?,?,?)',(row['id'],g['appid'],g['hours'] if write else ''))
    elif g['state'] in ('new','match','maybe'):
     attrs={'status':status,'platform':'PC (Steam)',**({'length':g['hours']} if g['hours'] else {}),**({'completed_date':g['played']} if played and g['played'] else {})}
     item=c.execute("INSERT INTO items(type,title,attrs,source_sheet) VALUES('games',?,?,'Steam')",(g['name'],json.dumps(attrs,ensure_ascii=False))).lastrowid
     c.execute('INSERT INTO steam_games(item_id,appid,hours,details) VALUES(?,?,?,?)',(item,g['appid'],g['hours'],prefer));added.append(item)
   if added:fill_started(c,waiting,len(added))
   if added or filled:
    old=c.execute("SELECT value FROM settings WHERE key='steam_imports'").fetchone();batches=(json.loads(old['value']) if old else [])[-9:]
    batches.append({'at':utcnow().isoformat()+'Z','added':added,'filled':filled})
    c.execute("INSERT INTO settings(key,value) VALUES('steam_imports',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(batches),))
    c.execute("INSERT INTO audit_log(event,item_id) VALUES('steam-import',NULL)")
  steam_filler.wake.set();self.result({'added':len(added),'filled':len(filled),'last':self.steam_last(),'filling':self.steam_filling()});return True
 def steam_undo(self):
  removed=kept=restored=0;pictures=[]
  with LOCK,db() as c:
   c.execute('BEGIN IMMEDIATE');row=c.execute("SELECT value FROM settings WHERE key='steam_imports'").fetchone();batches=json.loads(row['value']) if row else []
   if not batches:self.error('There is no Steam import to undo.');return True
   last=batches.pop()
   for item in last['added']:
    # Anything edited or given a guide since then is the person's own work now.
    now=c.execute('SELECT cover,updated_at=created_at AND walkthrough_dir IS NULL AND guide_state IS NULL AS untouched FROM items WHERE id=?',(item,)).fetchone()
    if not now:continue
    if now['untouched']:c.execute('DELETE FROM items WHERE id=?',(item,));removed+=1;pictures.append(now['cover'])
    else:kept+=1
   for item,before,written,link in last['filled']:
    now=c.execute('SELECT attrs FROM items WHERE id=?',(item,)).fetchone()
    if not now:continue
    attrs=json.loads(now['attrs'] or '{}')
    steams=c.execute('SELECT hours FROM steam_games WHERE item_id=?',(item,)).fetchone()  # may have grown since
    if written is not None and attrs.get('length') in (written,steams and steams['hours']):
     attrs['length']=before;c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),item))
    c.execute('DELETE FROM steam_games WHERE item_id=?',(item,));restored+=1
    if link and not c.execute('SELECT 1 FROM steam_games WHERE appid=?',(link[0],)).fetchone():c.execute('INSERT INTO steam_games(item_id,appid,hours) VALUES(?,?,?)',(item,*link))
   c.execute("UPDATE settings SET value=? WHERE key='steam_imports'",(json.dumps(batches),))
  for picture in pictures:
   file=MEDIA/Path(picture or 'x').name
   if re.fullmatch(r'user-[a-f0-9]{32}\.\w+',file.name):file.unlink(missing_ok=True)
  self.result({'removed':removed,'kept':kept,'restored':restored,'last':self.steam_last()});return True
 @staticmethod
 def built_here():
  """Games whose guide was made with Build without AI, so it can be opened there again."""
  with db() as c:rows=c.execute("SELECT * FROM items WHERE type='games' AND walkthrough_dir IS NOT NULL ORDER BY title COLLATE NOCASE").fetchall()
  found=[]
  for row in rows:
   try:
    raw=guide_file(row).read_bytes()
    if b'id="guide-data"' in raw and not (remake.guidedata.block(raw,'guide-data') or {}).get('based'):found.append({'id':row['id'],'title':row['title']})
   except OSError:pass
  return found
 REMADE={}
 def remake_source(self,item,ready):
  """(the guide, read; who made it; whether its map may be used; the choices made before; the game's row)."""
  before={};row=None;known=None
  if ready:
   listed,raw=sharing.raw_of(int(ready));page=guidein.read(listed['name'],raw)
   if page['filename'].endswith('.zip'):raise ValueError('That guide has several files, so it can’t be changed here.')
   raw=base64.b64decode(page['data']);by,trusted=re.sub(r',? with AI$','',listed.get('by') or ''),bool(listed['verified'])
  else:
   row=self.game_with_guide(item);file=guide_file(row);raw=file.read_bytes();now=remake.guidedata.block(raw,'guide-data') or {}
   if isinstance(now.get('based'),dict):before=now['based'];first=original_file(row['id']);raw=first.read_bytes() if first else raw
   if before and not original_file(row['id']):before={**before,'out':[],'anyway':[],'add':[]}
   slot=playsync.slot(raw);trusted=not(slot and playsync.refused({'mark':hashlib.sha256(slot).hexdigest()}));by=before.get('by') or guide_credit(raw)
   # A guide that can't read a save gets what was learnt about the game while it was ticked by hand.
   if not slot and (m:=gamemap.load(row['title'])) and gamemap.ticks(m):known=(m,mapping.links_for(guide_of(row['id']),m))
  key=hashlib.sha256(raw).hexdigest()+(gamemap.rev(known[0])+str(len(known[1])) if known else '')
  if key not in self.REMADE:
   if len(self.REMADE)>5:self.REMADE.clear()
   self.REMADE[key]=remake.Guide(raw,known)
  if not self.REMADE[key].game:self.REMADE[key].game=remake.line(listed.get('game') if ready else row['title'],150)  # older guides don't say which game they're for
  self.SOURCE=raw;self.FOLDER=None if ready else (original_file(row['id']) or guide_file(row)).parent;return self.REMADE[key],str(by or ''),trusted,before,row
 def remake_routes(self,method,get):
  """Make my own version: what's in a finished guide, what goes when something is left out, and the new guide."""
  d=self.parse_body(400000) if method=='POST' else {};item,ready=(d.get('item'),d.get('ready')) if d else (get('item'),get('ready'));item,ready=str(item or ''),str(ready or '')
  if not re.fullmatch(r'\d{1,12}',ready or item):raise ValueError('Choose a guide first.')
  g,by,trusted,before,row=self.remake_source(item,ready)
  ids=lambda k:[x for x in (d.get(k) if isinstance(d.get(k),list) else [])[:5000] if isinstance(x,str)]
  if method=='GET':
   with db() as c:games=[{'id':r['id'],'title':r['title'],'guide':bool(r['walkthrough_dir'])} for r in c.execute("SELECT id,title,walkthrough_dir FROM items WHERE type='games' ORDER BY title COLLATE NOCASE")]
   return {**remake.show(g),'by':by,'trusted':trusted,'art':remake.has_art(self.SOURCE,self.FOLDER) or bool(row and remake.saved_art(guide_file(row).read_bytes())),'before':{k:before[k] for k in ('out','anyway','add') if isinstance(before.get(k),list)}|({'voice':before['voice']} if isinstance(before.get('voice'),str) else {}),'item':row['id'] if row else None,'title':row['title'] if row else g.game,'back':'' if not (row and before and original_file(row['id'])) else 'before' if originals()[str(row['id'])].get('before') else 'source','games':games,
    'voices':[{'id':k,'name':guides.VOICES[k][0],'text':guides.VOICES[k][1]} for k in noai.VOICES]}
  do=d.get('do')
  if do=='count':return remake.count(g,ids('out'),ids('anyway'),ids('add'),trusted)
  if do=='back':
   if not row or not original_file(row['id']):raise ValueError('The guide it came from isn’t here any more.')
   return self.remake_put(row,None,g)
  if do!='build':raise ValueError('Unknown request')
  to=row
  if ready or d.get('to') not in (None,'',row and row['id']):
   with db() as c:to=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(d['to'] if type(d.get('to')) is int else 0,)).fetchone()
  if d.get('to')=='file':to=None
  made=remake.build(g,ids('out'),ids('anyway'),ids('add'),str(d.get('voice') or 'own'),row['title'] if row else g.game or (to['title'] if to else ''),json.loads(to['attrs'] or '{}').get('platform') or '' if to else '',by,trusted)
  if d.get('to')=='file':return {**made,'html':remake.dress(made['html'].encode(),self.SOURCE,self.FOLDER).decode()}
  if not to:
   if d.get('to')!='new':raise ValueError('Choose which game it’s for.')
   with db() as c:to=c.execute('SELECT * FROM items WHERE id=?',(c.execute("INSERT INTO items(type,title,attrs) VALUES('games',?,?)",(g.game or 'My game',json.dumps({'status':'Backlog'}))).lastrowid,)).fetchone()
  return {**{k:v for k,v in made.items() if k not in ('html','gone')},**self.remake_put(to,made,g,self.SOURCE if not row or to['id']!=row['id'] else None)}
 def remake_put(self,row,made,g,source=None):
  """The new guide in the place of the one it came from, which is kept. What was earned stays earned. made: None to go back."""
  item=row['id'];file=guide_file(row);old=file.read_bytes() if file and file.is_file() else b'';kept=originals();back=made is None
  if back:one=kept.pop(str(item));one=one.get('before') or one;folder,entry=one['dir'],one['entry'];fresh=WALKS/folder/entry
  else:folder,entry=unpack_walkthrough(made['file'],base64.b64encode(made['html'].encode()).decode());fresh=WALKS/folder/entry
  # What was put on this game's guide by hand comes first, then what the guide it came from has.
  if not back:
   if remake.saved_art(old):put_on(fresh,old)
   put_on(fresh,self.SOURCE,(self.FOLDER/'x') if self.FOLDER else None)
  elif (art:=guide_art(old)) and art.get('savedAt'):
   try:put_art(fresh,clean_art(art))
   except (ValueError,OSError):pass
  with LOCK,db() as c:
   mine={a['id']:a for a in g.rows};earned=c.execute('SELECT objective_id,earned_at,checked FROM achievement_unlocks WHERE item_id=? AND checked=1',(item,)).fetchall() if old else []
   state=json.loads(row['guide_state'] or '{}');state=state if isinstance(state,dict) else {}
   if not back:
    here={a['id']:a for a in (remake.guidedata.block(made['html'].encode(),'guide-data') or {}).get('achievements') or []};done={r['objective_id']:r['earned_at'] or 'before' for r in earned if r['objective_id'] in here}
    was=state.get(made['code']+'-tracker-v1')
    try:was=json.loads(was) if isinstance(was,str) else {}
    except ValueError:was={}
    was=was if isinstance(was,dict) else {};state[made['code']+'-tracker-v1']=json.dumps({**was,'done':{**done,**{k:v for k,v in (was.get('done') or {}).items() if k in here}},'parts':{**{i:list(range(len(here[i].get('parts') or []))) for i in done if here[i].get('parts')},**(was.get('parts') or {})}})
    points=sum(here[i]['points'] for i in done);progress=json.dumps({'mode':'game','core':{'done':len(done),'total':len(here)},'optional':None,'episodes':None,'core_pct':100*len(done)//max(1,len(here)),'gamerscore':{'earned':points,'total':1000}}) if done else None
   else:progress=None
   c.execute('UPDATE items SET walkthrough_dir=?,walkthrough_entry=?,guide_state=?,guide_progress=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(folder,entry,json.dumps(state,ensure_ascii=False),progress,item));c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,?)',('walkthrough-upload',item));saved=item_json(c.execute('SELECT * FROM items WHERE id=?',(item,)).fetchone())
  now={'dir':row['walkthrough_dir'],'entry':row['walkthrough_entry']} if row['walkthrough_dir'] else None;had=originals().get(str(item)) or None
  if not back:
   if source is not None:  # from the ready-made list: that guide is what it came from, and the one this game had is kept next to it
    where,page=unpack_walkthrough('guide.html',base64.b64encode(source).decode());kept[str(item)]={'dir':where,'entry':page,**({'before':x} if (x:=(had or {}).get('before') or had or now) else {})}
   elif not had:kept[str(item)]=now
  keep={x['dir'] for one in [*kept.values()] for x in (one,one.get('before') or {}) if x.get('dir')}|{folder}
  for x in (now,had,(had or {}).get('before')):
   if x and x['dir'] not in keep and re.fullmatch('[a-f0-9]{36}',x['dir']):shutil.rmtree(WALKS/x['dir'],ignore_errors=True)
  set_setting('originals',json.dumps(kept));playsync.turn_off(item);steam.WAKE.set();return {'item':saved,'moved':len(done) if not back else 0,'art_wanted':not back and guide_art(page_:=fresh.read_bytes())=={} and b'.hero-art{background-image:url("data:image/svg' not in page_}
 def map_routes(self,part,method,get):
  """One save map for each game: what's in it, what's still missing, and where it came from."""
  if method=='GET':
   game=guides.one_line(get('game'),150)
   if part=='':
    with db() as c:mine=next((r['id'] for r in c.execute("SELECT id,title FROM items WHERE type='games' AND walkthrough_dir IS NOT NULL ORDER BY id") if gamemap.key_of(r['title'])==gamemap.key_of(game)),None)
    if mine and (g:=guide_of(mine)) and not ((chart:=playsync.guide_map(g['file'])) and playsync.refused(chart)):mapping.known(mine)
    self.result({**mapping.told(game),'offer':mapping.offer(game,guides.one_line(get('platform'),60),get('look')=='1')});return True
   if part=='games':
    with db() as c:rows=c.execute("SELECT * FROM items WHERE type='games' AND walkthrough_dir IS NOT NULL ORDER BY title COLLATE NOCASE").fetchall()
    self.result({'games':[self.standing(r) for r in rows if (get('item') in ('',str(r['id']))) and (f:=guide_file(r)) and f.is_file()],'here':self.at_this_pc()});return True
   if part=='offer':self.result({'offer':None if fairplay.look(game,0,[])[0]=='no' else mapping.offer(game,guides.one_line(get('platform'),60))});return True
   if part=='waiting':self.result({'games':mapping.waiting() if self.at_this_pc() else []});return True
   if part=='mine':self.result({'maps':mapping.mine()});return True
   if part=='list':self.result({'maps':list(mapping.shelf(get('fresh')=='1').values())});return True
   if part=='values':self.result({'values':mapping.values(game) if self.at_this_pc() else {}});return True
   if part=='ai':self.result({'text':mapping.ask_ai(game,gamemap.load(game))});return True
   return False
  if part or method!='POST':return False
  d=self.parse_body(gamemap.MOST_BYTES+100000);do=d.get('do');game=guides.one_line(d.get('game'),150);told=None
  if do=='take' or do=='better':
   guide=guide_of(d.get('item'))
   if not guide:raise ValueError('That game has no guide yet.')
   game=guide['title']
   if do=='take':told=mapping.take(guide)[1]
   else:
    many,full=mapping.improved(guide)
    if not full:raise ValueError('This guide has everything the map knows already.')
    kept=((playsync.saved()['games'].get(str(d.get('item'))) or {}).get('skip') or [])
    with LOCK:playsync.put_map(guide['file'],full)
    playsync.turn_off(int(d['item']));told={'more':many,'skip':kept}  # the matches are looked at again before anything new is ticked
  elif do=='mode':mapping.change(game,mode='mapping' if d.get('mode')=='mapping' else None,**({'asked':time.time(),'news':[]} if d.get('mode')=='mapping' else {'news':[]}))
  elif do=='get':told=mapping.fetch(game)[1]
  elif do=='no':mapping.no_thanks(d.get('item'),d.get('shared') is True);self.result({'ok':True});return True
  elif do=='ready':mapping.from_ready(d['n'] if type(d.get('n')) is int else 0,game)
  elif do=='finished':
   if not self.at_this_pc():raise ValueError('Do this on the PC you play on.')
   good,wrong=mapping.finished(game);told={'surer':good,'wrong':wrong}
  elif do=='paste':told=mapping.bring(game,d.get('text'))[1]
  elif do=='reply':mapping.reply(game,d.get('n'),d.get('fact') if isinstance(d.get('fact'),str) else '',gamemap.line(d.get('name'),160))
  elif do=='share':self.result(mapping.share(game,d.get('by'),d.get('tested'),d.get('store'),d.get('build')));return True
  elif do=='drop':gamemap.drop(game);mapping.change(game,links=None,news=None,files=None,**{'from':None})
  elif do in ('settle','rename','wrong'):
   with gamemap.LOCK:
    m=gamemap.load(game);f=m and m['facts'].get(d.get('fact'))
    if not f:raise ValueError('That one isn’t in the map any more.')
    if do=='settle':gamemap.settle(m,d['fact'],d.get('n'))
    elif do=='rename':
     name,safe=gamemap.line(d.get('name'),160),gamemap.line(d.get('safe'),160)
     if not name:raise ValueError('It needs a name.')
     f['name']=name;f.pop('safe',None);f.update({'safe':safe} if safe else {})
    else:gamemap.not_there(m,d['fact'])
    gamemap.save(m)
  else:raise ValueError('Unknown request')
  self.result({**mapping.told(game),'told':told});return True
 def build_routes(self,part,method,q):
  """Build without AI. Everything happens here, by rules; see noai.py."""
  if part=='' and method=='GET':self.result({'steam':steam.ready(),'retro':bool(retro.key()),'retro_name':retro.name(),'kinds':noai.KINDS,'types':[{'id':k,'name':v[0],'text':v[1]} for k,v in guides.TYPES.items()],'voices':[{'id':k,'name':guides.VOICES[k][0],'text':guides.VOICES[k][1]} for k in noai.VOICES],'choice':PROFILE.get()['guide'],'built':self.built_here(),
   'genres':[{'id':k,'name':v['name']} for k,v in packs.decks().items() if k not in packs.HOUSE],'packs':packs.titles()});return True
  if part=='retro/key' and method=='POST':d=self.parse_body(2000);retro.save_key(d.get('key'),d.get('user'));self.result({'retro':True,'retro_name':retro.name()});return True
  if part=='retro/key' and method=='DELETE':retro.forget();self.result({'retro':False});return True
  if part=='retro/consoles' and method=='GET':self.result({'consoles':retro.consoles()});return True
  if part=='retro/match' and method=='GET':self.result(retro.match(q.get('title',[''])[0][:150],q.get('platform',[''])[0][:60]));return True
  if part=='retro/games' and method=='GET':
   console=q.get('console',[''])[0]
   if not re.fullmatch(r'\d{1,5}',console):raise ValueError('Choose the console first.')
   self.result({'games':retro.search(console,q.get('q',[''])[0][:150])});return True
  if part=='steam' or part.startswith('steam/'):return self.bulk_routes(part[6:],method)
  if part=='map' and method=='GET':
   game=noai.line(q.get('game',[''])[0],150);fairplay.check(game,0,[]);m=mapping.ready(game)
   if not m or not gamemap.mapped(m):raise ValueError('Nobody has mapped that game yet.')
   rows=noai.identify(mapping.rows(m),noai.code_for(game));self.result({'game':game,'platform':m['platform'],'appid':0,'rows':noai.share(rows,'creators-vision',False)});return True
  opened=re.fullmatch(r'open/(\d{1,12})',part)
  if opened and method=='GET':
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(int(opened.group(1)),)).fetchone()
   file=guide_file(row) if row else None
   if not file or not file.is_file():self.error('No guide attached',404);return True
   self.result({**noai.reopen(file.read_bytes()),'item':row['id']});return True
  if method!='POST':return False
  d=self.parse_body(6*1024*1024);kind=d.get('type') if d.get('type') in guides.TYPES else 'creators-vision';online=d.get('online') is True
  if part=='official':
   if d.get('source')=='retro':
    if type(d.get('id')) is not int:raise ValueError('Choose a game first.')
    found=retro.achievements(d['id']);out={'game':found['title'],'platform':found['console'],'appid':-d['id'],'rows':noai.from_retro(found['rows'])}
   else:
    if not steam.ready():raise ValueError('Connect Steam first.')
    game=self.steam_game(d.get('game'),d.get('store'))
    if not game['appid']:raise ValueError('That game isn’t in your Steam library. Check the name, or paste the address of its store page.')
    out={'game':game['name'] or noai.line(d.get('game'),150),'platform':'PC (Steam)','appid':game['appid'],'rows':noai.from_steam(steam.achievements(game['appid']))}
  elif part=='read':
   rows=(noai.read_walkthrough if d.get('what')=='walkthrough' else noai.read_list)(d.get('text'))
   if not rows:raise ValueError('No chapters, missions or quests could be found. It needs headings, such as “Chapter 1: The Harbour” on a line of its own. Add a few and try again.' if d.get('what')=='walkthrough' else 'No achievements could be found in that. Put each one on its own line, such as “First Light - Finish chapter one”.')
   out={'game':'','platform':'','appid':0,'rows':rows}
  elif part=='facts':
   # What the game has in it: a pack if there is one, or what Wikipedia says. Either way it goes back to the person to check.
   if isinstance(d.get('pack'),str):
    raw=next(packs.blocks(d['pack']),None)
    if not raw or not any(raw.get(k) for k in ('levels','bosses','goal','dare','kind')):raise ValueError('That isn’t a game pack. It’s a text file that starts with == and the name of the game.')
    self.result({'found':'file','form':packs.as_form(packs.facts_of({**raw,'goals':raw['goal'],'dares':raw['dare']}))});return True
   name=noai.line(d.get('game'),150)
   if not name:raise ValueError('Type the game’s name first.')
   raw=packs.find(name)
   if raw:self.result({'found':'pack','form':packs.as_form(packs.facts_of({**raw,'goals':raw['goal'],'dares':raw['dare']}))});return True
   try:found=packs.from_wikipedia(name)
   except ValueError as e:self.result({'found':'','why':str(e)});return True
   self.result({'found':'wikipedia',**found} if found else {'found':''});return True
  elif part=='facts/read':
   form,said=noai.merge_names(d.get('facts'),d.get('text'))
   if not any(said.values()):raise ValueError('No level or boss names could be found in that. It looks for headings such as “Level 1: La Roca” and lines such as “Boss: Le Rauxe”. You can type them into the boxes instead.')
   self.result({'form':form,**said});return True
  elif part=='pack':
   self.result({'text':packs.as_pack(packs.facts_of(d.get('facts')),(PROFILE.get().get('gamertag') or '') if d.get('signed') is True else ''),'file':packs.slug(d.get('game'))+'-pack.txt'});return True
  elif part=='deal':
   facts=packs.facts_of(d.get('facts'));facts['title']=facts['title'] or noai.line(d.get('game'),150);seed=d['seed'] if type(d.get('seed')) is int else 0
   used=[u for u in (d.get('used') if isinstance(d.get('used'),list) else [])[:3000] if isinstance(u,str)];many=d['n'] if type(d.get('n')) is int and 1<=d['n']<=24 else 8
   out={'game':'','platform':facts['platform'],'appid':0,'rows':[],'cards':[],'used':[]}
   if d.get('what')=='sealed':out['rows'],out['used']=packs.sealed(facts,kind,min(many,packs.SEALS),used,seed)
   else:
    if d.get('what')=='start':out['rows']=packs.spine(facts,d.get('voice'),seed,d['count'] if type(d.get('count')) is int and 0<d['count']<=120 else 0)
    out['cards'],out['used']=packs.deal(facts,kind,many,used,seed,online)
    if not out['cards']:raise ValueError('That’s the whole deck. Choose another kind of game to get more.')
  elif part=='spice':out={'rows':packs.spice(noai.clean(d.get('rows')))}
  elif part=='sort':out={'rows':noai.clean(d.get('rows'))}
  elif part=='match':
   # Names that are the same as one of Steam's own achievements for this game tick themselves.
   out={'rows':noai.clean(d.get('rows')),'appid':0}
   if d.get('keep') is not True:
    for r in out['rows']:r['api']=''
   if steam.ready():
    try:
     game=self.steam_game(d.get('game'),d.get('store'))
     if game['appid']:out['appid']=game['appid'];noai.link_steam(out['rows'],steam.achievements(game['appid']))
    except ValueError:pass  # not on Steam, or Steam is busy: the guide is ticked by hand
  elif part=='make':
   self.result(noai.page(d.get('game'),noai.clean(d.get('rows')),kind,d.get('voice'),d.get('byPoints') is True,d['appid'] if type(d.get('appid')) is int and 0<abs(d['appid'])<2**32 else 0,d.get('platform'),d.get('code'),chart=mapping.chart(noai.line(d.get('game'),150))));return True
  else:return False
  if part not in ('sort','match','spice') or d.get('resort') is True:noai.sort(out['rows'],kind,online)
  if m:=gamemap.load(noai.line(d.get('game') or out.get('game'),150)):mapping.attach(out['rows'],m)
  noai.identify(out['rows'],noai.code_for(d.get('game') or out.get('game'),d.get('code')))
  noai.share(out['rows'],kind,d.get('byPoints') is True);out['check']=packs.check(out['rows']);self.result(out);return True
 def bulk_routes(self,part,method):
  """One guide for each Steam game in the library, by the same rules; see bulk.py."""
  if part=='job' and method=='GET':self.result(guide_job());return True
  if part=='' and method=='GET':
   with db() as c:rows=c.execute("SELECT i.*,s.appid,q.state AS last FROM steam_games s JOIN items i ON i.id=s.item_id LEFT JOIN guide_queue q ON q.item_id=i.id WHERE i.type='games' ORDER BY i.title COLLATE NOCASE").fetchall()
   self.result({'ready':steam.ready(),'job':guide_job(),'choice':PROFILE.get()['guide'],'types':[{'id':k,'name':v[0],'text':v[1]} for k,v in guides.TYPES.items()],'voices':[{'id':k,'name':guides.VOICES[k][0],'text':guides.VOICES[k][1]} for k in noai.VOICES],
                'games':[{'id':r['id'],'guide':('bulk' if bulk.ours(read_guide(r)) else 'own') if r['walkthrough_dir'] else '','none':r['last']=='none'} for r in rows]});return True
  if method!='POST':return False
  d=self.parse_body(2*1024*1024)
  if part=='start':
   ids={x for x in (d.get('items') if isinstance(d.get('items'),list) else []) if type(x) is int}
   if not ids:raise ValueError('Tick at least one game.')
   if not steam.ready():raise ValueError('Connect Steam first.')
   steam.games(fresh=True)  # says so now when the key doesn't work, not once for every game
   how=bulk.choices(d,PROFILE.get()['guide']);at=utcnow().isoformat()+'Z'
   with db() as c:
    if c.execute("SELECT 1 FROM guide_queue WHERE state IN ('waiting','again')").fetchone():raise ValueError('It’s still busy with the last lot. Wait for that, or press Stop.')
    rows=c.execute("SELECT i.*,s.appid FROM steam_games s JOIN items i ON i.id=s.item_id WHERE i.type='games' ORDER BY i.title COLLATE NOCASE").fetchall()
   chosen=[(r['id'],r['appid'],'again' if r['walkthrough_dir'] else 'waiting') for r in rows if r['id'] in ids and (not r['walkthrough_dir'] or bulk.ours(read_guide(r)))]
   if not chosen:raise ValueError('Those games have a guide already.')
   with LOCK,db() as c:
    c.execute('BEGIN IMMEDIATE');c.execute("DELETE FROM guide_queue WHERE state!='none'");c.executemany("INSERT OR REPLACE INTO guide_queue(item_id,appid,state) VALUES(?,?,?)",chosen)
    c.execute("INSERT INTO settings(key,value) VALUES('guide_bulk',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps({**how,'at':at,'total':len(chosen)}),))
  elif part=='stop':
   with LOCK,db() as c:c.execute("DELETE FROM guide_queue WHERE state IN ('waiting','again')")
  elif part=='retry':
   with LOCK,db() as c:c.execute("UPDATE guide_queue SET state=CASE WHEN (SELECT walkthrough_dir FROM items WHERE id=item_id) IS NULL THEN 'waiting' ELSE 'again' END WHERE state='failed'")
  elif part=='undo':
   with LOCK,db() as c:
    c.execute('BEGIN IMMEDIATE');rows=c.execute("SELECT i.id,q.folder FROM guide_queue q JOIN items i ON i.id=q.item_id WHERE q.state='made' AND q.folder=i.walkthrough_dir").fetchall()
    for r in rows:c.execute('UPDATE items SET walkthrough_dir=NULL,walkthrough_entry=NULL,guide_progress=NULL WHERE id=?',(r['id'],));c.execute('UPDATE achievement_unlocks SET checked=0 WHERE item_id=?',(r['id'],));c.execute("INSERT INTO audit_log(event,item_id) VALUES('walkthrough-remove',?)",(r['id'],))
    c.execute("DELETE FROM guide_queue WHERE state!='none'")
   for r in rows:
    if re.fullmatch('[a-f0-9]{36}',r['folder']):shutil.rmtree(WALKS/r['folder'],ignore_errors=True)
   job=json.loads(setting('guide_bulk') or '{}');set_setting('guide_bulk',json.dumps({**job,'closed':True}));self.result({'removed':len(rows),**guide_job()});return True
  elif part=='close':job=json.loads(setting('guide_bulk') or '{}');set_setting('guide_bulk',json.dumps({**job,'closed':True}))
  else:return False
  guide_maker.wake.set();self.result(guide_job());return True
 def own_routes(self,part,method,q):
  """EXPERIMENTAL: libraries people make themselves; see ownlibs.py."""
  if part=='' and method=='GET':
   with db() as c:counts={r[0]:r[1] for r in c.execute("SELECT type,COUNT(*) FROM items WHERE type LIKE 'own-%' GROUP BY type")}
   self.result({'libraries':[{**l,'entries':counts.get(l['id'],0)} for l in PROFILE.get()['own']],'most':ownlibs.MOST,'fields':{k:{'label':v[0],'kind':v[1]} for k,v in ownlibs.FIELDS.items()},'presets':ownlibs.PRESETS,
                'sources':[{'id':k,'name':v[0],'text':v[1],'key':ownlibs.KEYED.get(k,''),'ready':k not in ownlibs.KEYED or bool(artwork.key_for(k)),'how':(services.ALL.get(k) or {}).get('key',{}).get('how','')} for k,v in ownlibs.SOURCES.items()]});return True
  if part in ('find','facts') and method=='GET':
   lib=own_lib(q.get('lib',[''])[0])
   if not lib:raise ValueError('That library is gone. Reload the page.')
   if part=='facts':self.result({'attrs':ownlibs.fitted(lib,ownlibs.facts(q.get('id',[''])[0]))});return True
   self.result({'found':[{**r,'attrs':ownlibs.fitted(lib,r['attrs']),'cover':r['cover'] if artwork.allowed(r['cover']) else '','thumb':r['thumb'] if artwork.allowed(r['thumb']) else ''} for r in ownlibs.find(lib['source'],q.get('q',[''])[0],artwork.key_for(lib['source']),lib['one'])],'same':ownlibs.same_by(lib)});return True
  if method!='POST':return False
  d=self.parse_body(60000);libs=PROFILE.get()['own'];lib=own_lib(d.get('id'))
  if part=='build':
   if d.get('confirm')!='CONFIRM':raise ValueError('Type CONFIRM to build it.')
   if len(libs)>=ownlibs.MOST:raise ValueError(f'You can have {ownlibs.MOST} libraries of your own.')
   raw=d.get('library') if isinstance(d.get('library'),dict) else {};new=ownlibs.clean_one({k:v for k,v in raw.items() if k not in ('id','off','next')})
   if not new:raise ValueError('Give your library a name.')
   if any(shelf.plain(new['name'])==shelf.plain(n) for n in ('Games','Books','Movies','Shows',*(l['name'] for l in libs))):raise ValueError(f'You already have a library called “{new["name"]}”.')
   changes={'own':[*libs,new]};look=covers.clean({'all':raw.get('cover')}).get('all') if isinstance(raw.get('cover'),dict) else None
   if look:changes['covers']={**PROFILE.get()['covers'],new['id']:look}
   PROFILE.save(changes)
   with db() as c:c.execute("INSERT INTO audit_log(event,item_id) VALUES('own-library-build',NULL)")
   self.result({'id':new['id'],'profile':{**PROFILE.public(),**art_keys()}},201);return True
  if not lib:raise ValueError('That library is gone. Reload the page.')
  if part=='change':
   new=ownlibs.clean_one({**lib,**{k:v for k,v in (d.get('library') or {}).items() if k in ('name','one','icon','fields','extra','unit','source','rotation','off')}},lib['id'])
   if not new:raise ValueError('Give your library a name.')
   PROFILE.save({'own':[new if l is lib else l for l in libs]})
  elif part=='delete':
   # Its entries go for good, so the same word is asked for as anywhere else.
   if d.get('confirm')!='DELETE':raise ValueError('Type DELETE to delete it.')
   with LOCK,db() as c:
    c.execute('BEGIN IMMEDIATE');rows=c.execute('SELECT * FROM items WHERE type=?',(lib['id'],)).fetchall();c.execute('DELETE FROM items WHERE type=?',(lib['id'],));c.execute("INSERT INTO audit_log(event,item_id) VALUES('own-library-delete',NULL)")
   remove_files(rows);PROFILE.save({'own':[l for l in libs if l is not lib],'covers':{k:v for k,v in PROFILE.get()['covers'].items() if k!=lib['id']},'rotation':[r for r in PROFILE.get()['rotation'] if r['key']!=lib['id']]})
  else:return False
  self.result({'profile':{**PROFILE.public(),**art_keys()}});return True
 def episode_routes(self,part):
  """Episode guides for shows; see episodes.py."""
  if 'shows' not in PROFILE.get()['libraries']:raise ValueError('Switch TV shows on in Settings → You first.')
  d=self.parse_body(20000)
  if part=='look':self.result(episodes.look(d.get('id')));return True
  if part=='unwatched':self.result({'shows':unwatched()});return True
  if part in ('tick','complete') and type(d.get('item')) is not int:raise ValueError('Unknown show')
  if part=='tick':
   saved,first=tick_episodes(d['item'],str(d['id']) if d.get('id') else None,d.get('on') is not False,d.get('all') is True);self.result({'item':item_json(saved),'episode':first[0]});return True
  if part=='complete':
   with LOCK,db() as c:
    c.execute('BEGIN IMMEDIATE');row=c.execute("SELECT * FROM items WHERE id=? AND type='shows'",(d['item'],)).fetchone()
    if not row:raise ValueError('That show isn’t in your library any more.')
    attrs=json.loads(row['attrs'] or '{}');attrs['status']='Completed'
    if not str(attrs.get('completed_date') or '').strip():attrs['completed_date']=datetime.now().date().isoformat()
    c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps(attrs,ensure_ascii=False),row['id']));c.execute("INSERT INTO audit_log(event,item_id) VALUES('update',?)",(row['id'],))
    saved=c.execute('SELECT * FROM items WHERE id=?',(row['id'],)).fetchone()
   self.result({'item':item_json(saved)});return True
  if part=='page':
   made=episodes.make(episodes.tidy(d));self.result({'html':made['html'],'file':made['file'],'count':len(made['data']['episodes'])});return True
  if part=='save':
   choice=episodes.tidy(d);item_id=d.get('item');made=episodes.make(choice);data=made['data'];added=False
   if item_id is None:
    title=data['show'];one=choice['seasons'][0] if data['one'] else None
    attrs={'status':'Backlog',**({'scope':'Whole show','year':next((e['date'][:4] for e in data['episodes'] if e['date']),'')} if one is None else {'scope':'One season','series_number':str(one),'year':data['episodes'][0]['date'][:4]})}
    with LOCK,db() as c:
     item_id=c.execute("INSERT INTO items(type,title,attrs) VALUES('shows',?,?)",(title,json.dumps({k:v for k,v in attrs.items() if v},ensure_ascii=False))).lastrowid;added=True
     c.execute('INSERT OR REPLACE INTO to_fill(item_id,found,season) VALUES(?,?,?)',(item_id,str(choice['maze']),one))
    several_filler.wake.set()
   elif type(item_id) is not int:raise ValueError('Choose where to save it.')
   saved=save_episodes(item_id,made['html'],d.get('watched') is True)
   self.result({'item':item_json(saved),'added':added,'count':len(data['episodes']),'art_wanted':guide_art(guide_file(saved).read_bytes())=={}});return True
  if part=='fresh' and d.get('item') is not None:
   if type(d['item']) is not int:raise ValueError('Unknown show')
   saved,new=renew_episodes(d['item']);self.result({'item':item_json(saved),'new':new});return True
  if part=='fresh' and PROFILE.get()['calendar']['every']=='off':self.result({'items':[]});return True
  if part=='fresh':
   # Shows on the go whose list may have grown: once a day each, and only the ones that asked for it.
   own=PROFILE.get()['statuses'];changed=[]
   with db() as c:rows=c.execute("SELECT * FROM items WHERE type='shows' AND walkthrough_dir IS NOT NULL").fetchall()
   for row in rows:
    if shelf.base(json.loads(row['attrs'] or '{}').get('status'),own)!='In-Progress':continue
    try:data=episodes.read(guide_file(row).read_bytes())
    except OSError:continue
    if not data or not episodes.stale(data):continue
    try:saved,new=renew_episodes(row['id']);changed.append(item_json(saved))
    except ValueError as error:
     if re.search('limiting|reach',str(error)):break  # the rest can wait until next time
    if len(changed)>=12:break
   self.result({'items':changed});return True
  return False
 def official_list(self,site,number):
  """(the game's name, its official achievements), each with a short mark of its own, so that a long list of what to leave out stays short."""
  if not re.fullmatch(r'\d{1,10}',str(number or '')):raise ValueError(f'Choose the {"" if site=="retro" else "Steam "}game first, so its achievements can be copied.')
  if site=='retro':found=retro.achievements(int(number));name=found['title'];rows=[{'api':str(a['id']),'name':a['title'],'description':a['about'],'type':a['type'] or '','points':a['points']} for a in sorted(found['rows'],key=lambda a:(a['order'],a['id']))]
  else:name=self.steam_game('',str(number))['name'];rows=steam.achievements(int(number))
  return name,[{**a,'k':hashlib.sha1(a['api'].encode()).hexdigest()[:8]} for a in rows]
 def guide_basis(self,get):
  """The finished guide somebody wants another version of: (its file for the AI, what the choices file says about it)."""
  kind,_,number=str(get('basis') or '').partition(':')
  if kind not in ('item','ready') or not re.fullmatch(r'\d{1,12}',number):raise ValueError('Choose a guide first.')
  if kind=='ready':
   listed,raw=sharing.raw_of(int(number));page=guidein.read(listed['name'],raw)
   if page['filename'].endswith('.zip'):raise ValueError('That guide has several files, so it can’t go along. Add it to a game first.')
   raw=base64.b64decode(page['data']);by=re.sub(r',? with AI$','',listed.get('by') or '');note_credit(raw,by);game=listed.get('game') or get('game')
  else:
   row=self.game_with_guide(number);raw=guide_file(row).read_bytes();now=remake.guidedata.block(raw,'guide-data') or {};based=now.get('based') if isinstance(now.get('based'),dict) else {};by=str(based.get('by') or '') or guide_credit(raw);game=row['title']
  code=re.sub(r'[^\w-]','',(guide_code(raw) or b'').decode('ascii','ignore'))[:60] or re.sub(r'[^A-Za-z0-9]+','_',str(game))[:50].strip('_') or 'guide';limits=guides.AIS.get(get('ai'),guides.AIS['other']);name=f'My_Guide_{code}.html'+('' if limits['zip'] else '.txt')
  return {name:remake.for_ai(raw)},remake.wish(game,get('want'),by,name,get('restyle') in (True,'1'))
 def guide_choices(self,get,ai='other',controller=False):
  """guide_extras(), with the guide it starts from in front when there is one."""
  if not get('basis'):
   extra,saves=self.guide_extras(get,ai,controller);name=guides.one_line(get('game'),150)
   return addguide.into_pack(get,*banner.into(extra,saves,name,self.new_code(name),ai),ai) if name else (extra,saves)
  mine,said=self.guide_basis(lambda k:ai if k=='ai' else get(k));extra,saves=self.guide_extras(get,ai,controller)
  head='# My choices for this guide\n\nRead this after Project_Instructions.txt. Where it differs from any other file here, this file wins. Everything it does not mention stays exactly as the other files say.\n\n';most=guides.AIS.get(ai,guides.AIS['other']).get('most')
  if most and saves:saves=dict(list(saves.items())[:max(0,len(saves)-1)])
  return addguide.into_pack(get,head+said+'\n'+(extra[len(head):] if extra.startswith(head) else extra)+banner.AGAIN,{**mine,**saves},ai)
 def guide_extras(self,get,ai='other',controller=False):
  """(the extra file for a guide that differs from the usual recipe or '', {name: contents} of saves that go along whole)."""
  online=get('online') in (True,'1');choice=guides.clean({'type':get('type'),'voice':get('voice')},PROFILE.get()['guide']);kind=choice['type'];what=get('achievements');blend=what=='blend';token=str(get('save') or '')
  if what in ('custom','blend') and get('map') in (True,'1'):
   game=guides.one_line(get('game'),150);fairplay.check(game,0,[]);m=mapping.ready(game)
   if not m or not gamemap.mapped(m):raise ValueError('Nobody has mapped that game yet. Choose another way for it to tick itself.')
   return self.guide_text(get,online,kind,what,blend,('' if get('basis') else banner.ASK)+mapping.brief(m,blend)),{}
  token=token if what in ('custom','blend') and self.at_this_pc() else '';saves=guides.that_fit(choice,ai,controller,{**savekit.attachments(token),**({'playsync.py':(BASE/'playsync.py').read_bytes()} if guides.AIS.get(ai,{}).get('zip',True) else {})}) if token else {}
  if token:fairplay.check(savekit.get(token)['title'],0,[savekit.folder_of_game(savekit.get(token)['program'])] if savekit.get(token)['program'] else [])
  return self.guide_text(get,online,kind,what,blend,('' if get('basis') else banner.ASK)+savekit.brief(token,blend,saves,'playsync.py' in saves) if token else ''),saves
 def new_code(self,name):
  # a short name that none of the other guides has or had: ticks are filed under it
  used=set()
  with db() as c:
   for row in c.execute("SELECT walkthrough_dir,walkthrough_entry FROM items WHERE walkthrough_dir!='' AND walkthrough_entry!=''").fetchall():
    try:
     with open(guide_file(row),'rb') as f:used.add((guide_code(f.read(4000)) or b'').decode('ascii','ignore'))
    except OSError:pass
   used|={str(r[0]).split('-')[0] for r in c.execute('SELECT DISTINCT objective_id FROM achievement_unlocks')}
  return banner.code_for(name,used)
 def asks_first(self,get):
  return get('achievements') in ('custom','blend') and not get('basis') and bool(get('map') in (True,'1') or get('save') and self.at_this_pc())
 def game_with_guide(self,item):
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(int(item) if str(item).isdigit() else 0,)).fetchone()
  if not row or not guide_file(row) or not guide_file(row).is_file():raise ValueError('That game has no guide yet.')
  return row
 def guide_upgrade(self,get,ai):
  """(name of the pack, its files, the message) for an AI that makes a finished guide read the save."""
  if not self.at_this_pc():raise ValueError('Do this on the PC the game is on.')
  row=self.game_with_guide(get('upgrade'));file=guide_file(row);raw=file.read_bytes();page=guides.ART_DATA.sub(lambda m:m.group(1)+'{}'+m.group(3),raw.decode('utf-8','replace'),count=1)
  code=(guide_code(raw) or b'guide').decode('ascii','ignore');name=re.sub(r'[^\w-]','',code)+'-tracker.html';ready=playsync.slot(raw) is not None and b'SaveSync' in raw;limits=guides.AIS.get(ai,guides.AIS['other']);token=str(get('save') or '')
  saves={**savekit.attachments(token),'playsync.py':(BASE/'playsync.py').read_bytes()} if limits['zip'] else {}
  if limits.get('most'):saves=dict(list(saves.items())[-(limits['most']-2):])
  text=savekit.brief(token,bool(steam.guide_map(file)),saves,'playsync.py' in saves,{'file':name,'map':ready})
  icons=not ready and banner.needs_icons(raw)
  if icons:text=text.replace('that only the two additions differ','that only the additions asked for here differ')+banner.ADDED
  files={'Read_My_Save.md':text.encode(),name+('' if limits['zip'] else '.txt'):page.encode(),**saves}
  mapping.sent(row['id']);return f'Read my save - {savekit.words_of(row["title"]) and re.sub(chr(91)+"^A-Za-z0-9 "+chr(93),"",row["title"])[:60] or name}.zip',files,guides.upgrade_message(row['title'],name,ai,ready,icons)
 def guide_text(self,get,online,kind,what,blend,save):
  if what not in ('steam','retro','blend'):return guides.choices(online,save=save,box=get('box') in (True,'1'),scope=get('scope') if get('scope') in ('base','with','only') else '',dlc=get('dlc'))
  scope=get('scope') if get('scope') in ('base','with','only') else ''
  site='retro' if what=='retro' or blend and get('site')=='retro' else 'steam';by_hand=get('own') in (True,'1');name,rows=self.official_list(site,get('appid'))
  if by_hand:out=set(str(get('leave') or '').split(','));rows=[r for r in rows if r['k'] not in out]
  if not rows:raise ValueError('Tick at least one achievement, or choose Custom achievements.')
  return guides.choices(online,{'site':'RetroAchievements' if site=='retro' else 'Steam','id':int(get('appid')),'name':name or guides.one_line(get('game'),150),'achievements':rows},kind,get('dlc'),by_hand,blend,save,scope,box=get('box') in (True,'1'))
 def save_routes(self,d):
  """One step of picking the save a new guide should read. Only at this PC, and nothing of it is written down."""
  do,token=d.get('do'),d.get('token')
  title=guides.one_line(d.get('game'),150);scope=d.get('scope');more=guides.one_line(d.get('dlc'),100);called=f'{title}: {more}' if scope=='only' and more else title
  if do in ('find','game','saved','paste','choose','wait','learnt','watch'):
   number=str(d.get('appid') or '');number=int(number) if re.fullmatch(r'\d{1,10}',number) else 0;kind,what=fairplay.look(title,number,[savekit.folder_of_game(x) for x in playsync.remembered(title)[:1]])
   if kind=='no':return {'ruled':fairplay.why(title,what)}
  if do in ('find','game','saved','paste'):
   appid=str(d.get('appid') or '');appid=int(appid) if re.fullmatch(r'\d{1,10}',appid) else 0;known=playsync.remembered(title);program=known[0] if known else None
   if do=='game':
    program=LAUNCHER.ask_program('Choose the game itself',False)
    if not program:return {'closed':True}
    playsync.remember(title,program)
   if do=='saved':found=savekit.just_saved(called,appid)
   elif do=='paste':
    page,lines,here=whereabouts.pasted(d.get('text'))
    if not (page or lines or here):raise ValueError('That doesn’t look like a place on a PC. Paste a line such as %USERPROFILE%\\Documents\\My Games\\Name\\Saves, or the address of the game’s page on PCGamingWiki.')
    here=[x for x in here if Path(x).exists() and len(Path(x).parts)>2]
    if not (page or lines or here):raise ValueError('That folder isn’t on this PC. Check it, or save in the game once first.')
    if page and not whereabouts.entry([page]):raise ValueError('The list of save places has nothing for that page yet. Copy the line under “Save game data location” there, and paste that.')
    found=savekit.look_for(page or called,0 if page else appid,program,lines or None,here)
    if (lines or here) and not found['sure']:raise ValueError('There is nothing there yet that could be a save.'+(' It was looked for in: '+'; '.join(found['where'])+'.' if found['where'] else ''))
   else:found=savekit.look_for(called,appid,program)
   kind,what=fairplay.look(title,appid,found['own'])
   if kind=='no':return {'ruled':fairplay.why(title,what)}
   own=found['own'];ticks=savekit.picks(found);program=program or next((x for h in own if (x:=savekit.program_in(h))),None);self.FOUND[:]=[(p,program) for p,*_ in found['files']]
   return {'found':[{'n':n,'label':savekit.label(p),'what':what,'at':int(at*1000),'pick':n in ticks,'part':part,'sure':p in found['sure']} for n,(p,_,what,at,part) in enumerate(found['files'])],'parts':[{'id':x,'name':savekit.part_name(x)} for x in found['parts']],'part':found['part'],'game':do=='game','how':do,'own':bool(own),'where':found['where'],'big':found['big'],'warning':fairplay.warning(title,what) if kind=='ask' else ''}
  if do=='choose':
   path=LAUNCHER.ask_file('Choose the save of '+(guides.one_line(d.get('game'),40) or 'your game'))
   if not path:return {'closed':True}
   if token:savekit.add_file(savekit.get(token),path);return savekit.state(token)
   return savekit.state(savekit.take([path],title,next(iter(playsync.remembered(title)),None)))
  if do=='use':
   ns=[n for n in d.get('ns') if type(n) is int and 0<=n<len(self.FOUND)] if isinstance(d.get('ns'),list) else []
   if not ns:raise ValueError('Tick at least one file.')
   return savekit.state(savekit.take([self.FOUND[n][0] for n in ns],title,self.FOUND[ns[0]][1]))
  if do=='program':
   path=LAUNCHER.ask_program('Choose the game itself',False)
   if not path:return {'closed':True}
   savekit.program(token,path);playsync.remember(savekit.get(token)['title'],path)
  elif do=='options':savekit.options(token,d.get('n',0),d.get('newest'),d.get('words'),d.get('skip'),d.get('send'))
  elif do=='drop':savekit.drop(token,d.get('n'))
  elif do=='learnt':
   item=int(d['item']) if str(d.get('item')).isdigit() else 0
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone()
   token=learn.to_token(item,title,playsync.guide_map(guide_file(row)) if row and row['walkthrough_dir'] else None)
  elif do=='wait':
   item=d.get('item');row=self.game_with_guide(item) if item else None;appid=str(d.get('appid') or '');learn.wait(row['title'] if row else title,'' if row else called,int(appid) if re.fullmatch(r'\d{1,10}',appid) else 0);return {'waiting':True}
  elif do=='unwait':learn.unwait(title);return {'waiting':False}
  elif do=='watch':
   item=self.game_with_guide(d.get('item'));learn.start(item['id'],token);return {'watching':True}
  elif do=='learn':savekit.learn(token,d.get('what'),d.get('nothing') is True)
  elif do!='look':raise ValueError('Unknown request')
  return savekit.state(token)
 FOUND=[]
 def guide_routes(self,p,method):
  """Making a guide: the pack, the message, and opening the person's own AI app."""
  can_open=os.name=='nt' and self.at_this_pc()
  if p=='/api/guides' and method=='GET':
   if self.at_this_pc() and PROFILE.on('achievements'):whereabouts.warm(lambda:fairplay.load(True))
   listing=lambda source:[{'id':k,'name':v[0],'text':v[1]} for k,v in source.items()]
   self.result({'types':listing(guides.TYPES),'voices':listing(guides.VOICES),'ais':[{'id':k,**{x:v[x] for x in ('name','fit','text','url','zip')}} for k,v in guides.AIS.items()],'choice':PROFILE.get()['guide'],'kind':PROFILE.get()['guide_ai'],'where':PROFILE.get()['guide_where'],'can_open':can_open,'here':self.at_this_pc(),'retro':retro.name() if retro.following() else '','retro_key':bool(retro.key()),'ai':LAUNCHER.public() if can_open else None});return True
  if p=='/api/guides/message' and method=='POST':
   d=self.parse_body(65536);self.result({'message':(self.guide_upgrade(d.get,d.get('ai'))[2] if d.get('upgrade') else '') or guides.message(guides.called(d.get('game'),d.get('scope'),d.get('dlc')),d.get('platform'),d.get('controller') is True,d.get('separate') is True,d.get('ai'),bool(d.get('game')) or d.get('online') is True or d.get('achievements') in ('steam','retro','blend') or bool(d.get('save')) or bool(d.get('map')) or bool(d.get('box')) or bool(d.get('scope')) or bool(d.get('basis')),self.asks_first(d.get))});return True
  if p=='/api/guides/official' and method=='GET':
   q=parse_qs(urlsplit(self.path).query);name,rows=self.official_list(q.get('site',[''])[0],q.get('id',[''])[0]);self.result({'name':name,'rows':[{x:r[x] for x in ('k','name','description','hidden','percent','type') if r.get(x) not in (None,'')} for r in rows]});return True
  # Finished guides coming in.
  if p=='/api/guides/read' and method=='POST':
   d=self.parse_body();data=d.get('data')
   if not isinstance(data,str) or len(data)>19*1024*1024:raise ValueError('That is too big to be a guide.')
   try:raw=base64.b64decode(data,validate=True)
   except ValueError:raise ValueError('That could not be read. Try again.')
   self.result(guidein.read(d.get('filename'),raw,str(d.get('before') or '')[:guidein.LIMIT]));return True
  if p=='/api/guides/ready' and method=='GET':self.result({'guides':[sharing.public(g) for g in sharing.listing(self.path.endswith('?fresh=1'))],'home':sharing.HOME,
    'accounts':{'steam':'off' if not steam.ready() else 'on' if steam.sync_on() else 'paused','retro':'on' if retro.following() else 'off'}});return True
  shared=re.fullmatch(r'/api/guides/ready/(\d{1,9})',p)
  if shared and method=='GET':
   got=sharing.take(int(shared.group(1)))
   if got['filename'].endswith('.html'):note_credit(base64.b64decode(got['data']),re.sub(r',? with AI$','',got.get('by') or ''))
   self.result(got);return True
  if p=='/api/guides/found' or p.startswith('/api/guides/found/'):
   # Only for someone sitting at this PC: these are the files of whoever uses it.
   if not self.at_this_pc():self.result({'here':False,'found':[]});return True
   done=json.loads(setting('guides_seen') or '[]');one=p.removeprefix('/api/guides/found').strip('/')
   if not one and method=='GET':
    def have():
     with db() as c:return [guidein.same_file(f) for r in c.execute('SELECT * FROM items WHERE walkthrough_dir IS NOT NULL') if (f:=guide_file(r))]
    self.result({'here':True,'found':guidein.find(done,have=have)});return True
   if not re.fullmatch('[0-9a-f]{24}',one):self.error('Not found',404);return True
   if method=='GET':self.result(guidein.find((),one));return True
   if method=='DELETE':set_setting('guides_seen',json.dumps([x for x in done if x!=one][-300:]+[one]));self.result({'ok':True});return True
  if p=='/api/guides/learning' and self.at_this_pc():
   if method=='POST' and self.parse_body(1000).get('forget') is True:
    for item in learn.items():learn.forget(item)
    mapping.forget()
   kept=[x for x in map(learn.state,learn.items()) if x];self.result({'games':len(kept),'room':sum(x['room'] for x in kept)});return True
  if p=='/api/guides/save' and method=='POST':
   if not self.at_this_pc():self.error('Do this on the PC the game is on.',403);return True
   self.result(self.save_routes(self.parse_body(100000)));return True
  if not can_open:self.error('Your AI can only be opened from the PC your dashboard runs on.',403);return True
  if p=='/api/guides/apps' and method=='GET':self.result({'apps':[{k:a[k] for k in ('id','name','note') if k in a} for a in LAUNCHER.apps()]});return True
  if p=='/api/guides/app' and method=='POST':self.result({'ai':LAUNCHER.pick(str(self.parse_body(4096).get('id','')))});return True
  if p=='/api/guides/program' and method=='POST':self.result({'ai':LAUNCHER.choose_program()});return True
  if p=='/api/guides/job' and method=='GET':self.result(LAUNCHER.job);return True
  if p=='/api/guides/clipboard' and method=='POST':LAUNCHER.clipboard('message' if self.parse_body(256).get('what')=='message' else 'files');self.result({'ok':True});return True
  if p in ('/api/guides/start','/api/guides/web') and method=='POST':
   d=self.parse_body(65536);choice=guides.clean(d,PROFILE.get()['guide']);controller=d.get('controller') is True;web=p.endswith('web')
   ai=d.get('ai') if web and d.get('ai') in guides.AIS else guides.kind_of((LAUNCHER.chosen() or {}).get('name',''))
   separate=not guides.AIS[ai]['zip'] or ai=='other' and d.get('separate') is True
   if d.get('upgrade'):name,files,message=self.guide_upgrade(d.get,ai);ready=(name,guides.zipped(files),files if separate else None,message)
   else:extra,saves=self.guide_choices(d.get,ai,controller);message=guides.message(guides.called(d.get('game'),d.get('scope'),d.get('dlc')),d.get('platform'),controller,separate,ai,bool(extra),self.asks_first(d.get))
   if not d.get('upgrade'):ready=(guides.file_name(choice),guides.pack(choice,ai,controller,extra,saves),guides.pack_files(choice,ai,controller,extra,saves) if separate else None,message)
   if web:LAUNCHER.ready_for_web(*ready);self.result({'ok':True});return True
   LAUNCHER.start(*ready,d.get('automatic') is True);self.result(LAUNCHER.job);return True
  return False
 def several_routes(self,p,method,q):
  """Several titles, or several seasons, in one go: look up, add, and how the covers are coming along."""
  if p=='/api/several/filling' and method=='GET':self.result(several_filling());return True
  if p=='/api/several/filling' and method=='DELETE':
   with db() as c:c.execute("DELETE FROM settings WHERE key='several_fill'")
   self.result(several_filling());return True
  if p=='/api/several/find' and method=='POST':
   d=self.parse_body(4096);kind=d.get('type')
   if kind not in PROFILE.get()['libraries']:raise ValueError('Switch that library on in Settings → You first.')
   found=several.find(kind,d.get('line'),d.get('quick') is not True)
   for hit in found['hits']:hit['have']=already_here(kind,hit['title'])
   self.result({**found,'have':already_here(kind,found['title'])});return True
  if p=='/api/several/no':  # "Not for me"
   if method=='GET':self.result({'list':not_for_me()});return True
   d=self.parse_body(65536);kind=d.get('type')
   if not known_type(kind) or method!='POST':raise ValueError('Unknown library')
   self.result({'list':{**not_for_me(),kind:not_for_me_change(kind,[],d['drop'] if isinstance(d.get('drop'),list) else [])}});return True
  if p=='/api/several/seasons' and method=='GET':self.result({'seasons':several.seasons(q.get('id',[''])[0])});return True
  if p=='/api/several' and method=='POST':
   d=self.parse_body(1024*1024);kind=d.get('type');rows=d.get('entries');own=PROFILE.get()['statuses'];no=[x for x in d['no'][:several.MAX_LINES] if isinstance(x,dict)] if isinstance(d.get('no'),list) else []
   if kind not in PROFILE.get()['libraries'] and not (known_type(kind) and own_lib(kind)):raise ValueError('Switch that library on in Settings → You first.')
   if not isinstance(rows,list) or not rows and not no:raise ValueError('Choose at least one.')
   if len(rows)>several.MAX_ENTRIES:raise ValueError(f'That is more than {several.MAX_ENTRIES} at once. Add them in two goes.')
   status=shelf.named(d.get('status') or 'Backlog',own)
   if not status:raise ValueError('Choose a status from the list.')
   shared={'status':status,'platform':str(d.get('platform') or '').strip()[:200],'categories':shelf.join([str(d.get('categories') or '')]),'private':'yes' if d.get('private') is True else ''}
   added=[];skipped=0;seen=set()
   with LOCK,db() as c:
    c.execute('BEGIN IMMEDIATE');sample=samples.ids(c)
    for r in c.execute('SELECT id,title,attrs FROM items WHERE type=?',(kind,)):
     if r['id'] not in sample:seen.add(importer.entry_key(kind,r['title'],json.loads(r['attrs'] or '{}').get('series_number')))
    for e in rows:
     if not isinstance(e,dict):raise ValueError('Invalid entry')
     title=str(e.get('title') or '').strip()[:300];number=e.get('season') if kind=='shows' else None
     if number is not None and (type(number) is not int or not 0<=number<=9999):raise ValueError('Invalid season')
     key=importer.entry_key(kind,title,'' if number is None else number)
     if not title:continue
     if key in seen:skipped+=1;continue
     seen.add(key);say={'want':{'status':'Wishlist'},'seen':{'status':'Completed','date_unknown':'yes','rating':str(e['rating']) if type(e.get('rating')) in (int,float) and .5<=e['rating']<=5 else ''}}.get(e.get('as'),{});attrs={**shared,**say,**{k:str(e.get(k) or '')[:20] for k in ('year','length') if re.fullmatch(r'\d{1,5}(\.\d{1,2})?',str(e.get(k) or ''))}}
     if kind=='shows':attrs.update({'scope':'Whole show'} if number is None else {'scope':'One season','series_number':str(number)})
     item_id=c.execute('INSERT INTO items(type,title,attrs) VALUES(?,?,?)',(kind,title,json.dumps({k:v for k,v in fitted(kind,clean_attrs(attrs)).items() if v},ensure_ascii=False))).lastrowid;added.append(item_id)
     found=str(e.get('id') or '')
     if re.fullmatch(r'\d{1,9}|Q\d{1,12}',found):c.execute('INSERT OR REPLACE INTO to_fill(item_id,found,season) VALUES(?,?,?)',(item_id,found,number))
    if not added and not no:raise ValueError('You have all of these already.')
    if not added:rows=[]
    waiting=c.execute('SELECT COUNT(*) FROM to_fill').fetchone()[0];c.execute("INSERT INTO audit_log(event,item_id) VALUES('add-several',NULL)")
    for name,value in () if not added else (('several_fill',{'total':waiting,'none':0}),('last_import',{'file':f'{len(added)} added together','at':utcnow().isoformat()+'Z','added':added,'filled':[]})):
     c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(name,json.dumps(value)))
   # What's in the library now can't be on the list of what isn't for you.
   not_for_me_change(kind,no,[e.get('title') for e in rows]);several_filler.wake.set();self.result({'added':len(added),'skipped':skipped,'no':len(no),'filling':several_filling()});return True
  return False
 def import_routes(self,p,method):
  """CSV and Excel import: open, preview as often as needed, save, undo."""
  if p=='/api/import/last' and method=='GET':
   last=json.loads(setting('last_import') or 'null')
   self.result({'last':last and {'file':last['file'],'at':last['at'],'added':len(last['added']),'filled':len(last['filled'])}});return True
  if method!='POST':return False
  if p=='/api/import/open':
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=importer.MAX_FILE:
    self.close_connection=True;self.error('Choose a file under 25 MB.' if size else 'That file is empty.');return True
   name=unquote(self.headers.get('X-File-Name','')).replace('\\','/').split('/')[-1][:120]
   left_out=[];sheets=importer.read(name,self.rfile.read(size),left_out);token=secrets.token_hex(8)
   with LOCK:
    for old in sorted(IMPORTS,key=lambda k:IMPORTS[k]['at'])[:-2]:del IMPORTS[old]
    IMPORTS[token]={'at':time.time(),'name':name,'sheets':sheets}
   def sample(sheet,column):return list(dict.fromkeys(r[column][:60] for r in sheet['rows'][:200] if r[column]))[:3]
   self.result({'token':token,'file':name,'left_out':left_out[:30],'fields':importer.LABELS,'sheets':[{'name':s['name'],'on':s['on'],'type':s['type'],'rows':len(s['rows']),'truncated':s['truncated'],
    'columns':[{'name':h,'field':s['map'].get(i,''),'sample':sample(s,i)} for i,h in enumerate(s['headers'])]} for s in sheets]});return True
  if p in ('/api/import/preview','/api/import/save'):
   d=self.parse_body(1024*1024);held=IMPORTS.get(d.get('token'))
   if not held:self.error('That file is no longer open. Choose it again.',410);return True
   choices={}
   for i,(sheet,wanted) in enumerate(zip(held['sheets'],d.get('sheets') or [])):
    columns={}
    for c,field in enumerate((wanted.get('columns') or [])[:len(sheet['headers'])]):
     if field=='to_notes' or field in importer.FIELDS and field not in columns.values():columns[c]=field
    scale=wanted.get('scale')
    choices[i]={'include':wanted.get('include') is not False,'type':wanted.get('type') if wanted.get('type') in ALLOWED_TYPES else None,'map':columns,'scale':scale if scale in (5,10,100) else None}
    if choices[i]['include'] and 'title' not in columns.values():self.error(f'Say which column of “{sheet["name"]}” holds the titles, or leave that sheet out.');return True
   with db() as c:rows=c.execute('SELECT id,type,title,attrs FROM items').fetchall()
   have={}
   for r in rows:have.setdefault(importer.entry_key(r['type'],r['title'],json.loads(r['attrs'] or '{}').get('series_number')),r)
   result=importer.prepare(held['sheets'],choices,have,d.get('day_first') is not False,PROFILE.get()['libraries'],held['name'],PROFILE.get()['statuses'])
   fresh=[e for e in result['entries'] if not e['exists']];fill=[]
   if d.get('fill') is True:
    for e in result['entries']:
     if e['exists']:
      row=have[importer.entry_key(e['type'],e['title'],e['attrs'].get('series_number'))];old=json.loads(row['attrs'])
      extra={k:v for k,v in e['attrs'].items() if not str(old.get(k) or '').strip() and k!='status'}
      if extra:fill.append((row['id'],old,extra))
   if p.endswith('preview'):
    self.result({'new':len(fresh),'fill':len(fill),'counts':{t:sum(1 for e in fresh if e['type']==t) for t in importer.TYPES},'skipped':result['skipped'],'problems':result['problems'],'problem_count':result['problem_count'],
     'sheets':result['sheets'],'examples':[{k:e[k] for k in ('type','title','attrs','row')} for e in fresh[:60]]});return True
   if not fresh and not fill:self.error('There is nothing new to add.');return True
   added=[]
   with db() as c:
    for e in fresh:
     attrs=clean_attrs(e['attrs']);validate_book_percent(e['type'],attrs)
     added.append(c.execute('INSERT INTO items(type,title,attrs,source_sheet,source_row) VALUES(?,?,?,?,?)',(e['type'],e['title'],json.dumps(fitted(e['type'],attrs),ensure_ascii=False),e['sheet'],e['row'])).lastrowid)
    for item_id,old,extra in fill:c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps({**old,**clean_attrs(extra)},ensure_ascii=False),item_id))
    c.execute("INSERT INTO audit_log(event,item_id) VALUES('import',NULL)")
    c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('last_import',json.dumps(
     {'file':held['name'],'at':utcnow().isoformat()+'Z','added':added,'filled':[[i,clean_attrs(extra)] for i,_,extra in fill]},ensure_ascii=False)))
   with LOCK:IMPORTS.pop(d.get('token'),None)
   self.result({'added':len(added),'filled':len(fill)});return True
  if p=='/api/import/undo':
   last=json.loads(setting('last_import') or 'null')
   if not last:self.error('There is no import to undo.');return True
   removed=kept=0;files=[]
   with db() as c:
    for item_id in last['added']:
     row=c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone()
     # Anything edited, illustrated or given a guide since then is the person's own work now.
     gone=c.execute('DELETE FROM items WHERE id=? AND updated_at=created_at AND walkthrough_dir IS NULL',(item_id,)).rowcount
     removed+=gone
     if gone:files.append(row)
     if not gone and c.execute('SELECT 1 FROM items WHERE id=?',(item_id,)).fetchone():kept+=1
    for item_id,extra in last['filled']:
     row=c.execute('SELECT attrs FROM items WHERE id=?',(item_id,)).fetchone()
     if row:
      attrs=json.loads(row['attrs'])
      for k,v in extra.items():
       if attrs.get(k)==v:attrs.pop(k)
      c.execute('UPDATE items SET attrs=? WHERE id=?',(json.dumps(attrs,ensure_ascii=False),item_id))
    c.execute("DELETE FROM settings WHERE key='last_import'")
   remove_files(files)  # covers that came with them
   self.result({'removed':removed,'kept':kept,'restored':len(last['filled'])});return True
  return False
 def send_avatar(self,raw,name):
  from peers import image_type
  if raw:self.send_file(raw,image_type(raw) or 'application/octet-stream','avatar',attachment=False)
  else:self.send_file(Profile.letter_avatar(name),'image/svg+xml','avatar.svg',attachment=False)
 def page_bytes(self,raw):
  self.send_response(200)
  for k,v in [('Content-Type','text/html; charset=utf-8'),('Content-Length',str(len(raw))),('Cache-Control','no-store'),('X-Robots-Tag','noindex, nofollow, noarchive'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY')]:self.send_header(k,v)
  self.end_headers();self.wfile.write(raw)
 def send_file(self,contents,ctype,filename,attachment=True):
  self.send_response(200);self.send_header('Content-Type',ctype)
  if attachment:self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
  self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(contents)))
  self.send_header('X-Robots-Tag','noindex, nofollow, noarchive')
  self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(contents)
 def static_file(self,p):
  # Uploaded artwork lives in the data folder; bundled files live next to the program.
  file=(MEDIA/p[len('/static/assets/'):]).resolve() if p.startswith('/static/assets/') else None
  if not file or not file.is_relative_to(MEDIA.resolve()) or not file.is_file():
   file=(BASE/p.lstrip('/')).resolve()
   if not file.is_relative_to(STATIC.resolve()) or not file.is_file():self.error('File not found',404);return
  ctype=mimetypes.guess_type(file.name)[0] or 'application/octet-stream'
  self.send_response(200);self.send_header('Content-Type',ctype)
  self.send_header('Content-Length',str(file.stat().st_size))
  self.send_header('X-Robots-Tag','noindex, nofollow, noarchive')
  self.send_header('Referrer-Policy','no-referrer')
  self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY')
  self.send_header('Cache-Control','no-store' if p.endswith(('.html','.js','.css')) else 'private, max-age=3600')
  self.end_headers()
  with file.open('rb') as f:
   while True:
    b=f.read(65536)
    if not b:break
    self.wfile.write(b)
 def do_GET(self):
  try:self.route()
  except (BrokenPipeError,ConnectionResetError):pass
  except (ValueError,TypeError) as e:self.error(str(e),400)
  except Exception as e:
   print('Server exception:',repr(e));self.error('Server error',500)
 def do_POST(self):self.do_GET()
 def do_PATCH(self):self.do_GET()
 def do_DELETE(self):self.do_GET()

OVERLAY_KEY=''
def new_overlay_key():
 """A fresh key at every start, in a file in the person's own data folder. Never part of a backup."""
 global OVERLAY_KEY
 file=DATA/'overlay.key';key=secrets.token_hex(32)
 try:
  file.unlink(missing_ok=True);handle=os.open(file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  with os.fdopen(handle,'w') as f:f.write(key)
  OVERLAY_KEY=key
 except OSError as e:print('Your Overlay cannot sign in by itself:',repr(e))

RESET={'code':b'','until':0}
def new_reset_code():
 """Good for one new password, within ten minutes. A newer one takes its place, and only its fingerprint is kept."""
 code=secrets.token_hex(32)
 with LOCK:RESET.update(code=hashlib.sha256(code.encode()).digest(),until=time.monotonic()+600)
 return code
def use_reset_code(code):
 with LOCK:
  good=isinstance(code,str) and bool(RESET['code']) and time.monotonic()<RESET['until'] and hmac.compare_digest(hashlib.sha256(code.encode()).digest(),RESET['code'])
  if good:RESET.update(code=b'',until=0)
  return good

addguide.connect(db=db,setting=setting,set_setting=set_setting,guide_file=guide_file,profile=lambda:PROFILE.get(),lock=LOCK)

if __name__=='__main__':
 for stream in (sys.stdout,sys.stderr):
  if stream:stream.reconfigure(errors='backslashreplace')  # a window that can't show a name must not stop the program
 initialize()
 if len(sys.argv)>2 and sys.argv[1]=='--backup':  # used by the uninstaller: app.py --backup FILE [wishlist backup]
  write_backup(Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else None);raise SystemExit(0)
 voices.wear(json.loads(setting('voices') or '{}'));PROFILE.value=None;note_version();first_samples()
 try:
  server=ThreadingHTTPServer((HOST,PORT),App)
 except OSError as e:
  raise SystemExit(f'\nCould not start at http://{HOST}:{PORT}: {e}\nAnother program is probably using that port.')
 start_peers();start_phone();new_overlay_key()
 threading.Thread(target=steam.watch,args=(lambda:[a for a in steam_guides() if a>0],steam_update),daemon=True).start();threading.Thread(target=steam.watch_files,args=(lambda:[a for a in steam_guides() if a>0],steam_update),daemon=True).start();learn.KNOWN=still_there;learn.AFTER=mapping.after;mapping.GUIDE=guide_of;learn.ALLOWED=lambda:PROFILE.get()['learn_saves'];learn.RULED=lambda title,program:fairplay.check(title,0,[savekit.folder_of_game(program)] if program else []);learn.FIND=waits_for;threading.Thread(target=learn.watch,daemon=True).start();threading.Thread(target=retro.watch,args=(lambda:[-a for a in steam_guides() if a<0],lambda game,have:steam_update(-game,have)),daemon=True).start();threading.Thread(target=steam_filler,daemon=True).start();threading.Thread(target=guide_maker,daemon=True).start();threading.Thread(target=steam_hours,daemon=True).start();threading.Thread(target=several_filler,daemon=True).start();os.environ.get('MEDIA_WATCH')=='0' or threading.Thread(target=release_watcher,daemon=True).start()
 with server as http:
  print(f'\n{PROFILE.owner()} dashboard (Your Media Dashboard {VERSION}) is ready: http://{HOST}:{PORT}',flush=True)
  if os.environ.get('MEDIA_OPEN_BROWSER')=='1':
   import webbrowser
   timer=threading.Timer(1.2,lambda:webbrowser.open(f'http://{HOST}:{PORT}/'))
   timer.daemon=True;timer.start()
  try:http.serve_forever()
  except KeyboardInterrupt:print('\nStopped. Your entries are saved in',DATA)
