"""The settings, the database, the entries in it and the files of the guides. Everything else in the server starts from here:
`from core import *` gives the other files these names, and the modules they use.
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
import addguide, again, artwork, bulk, banner, builder, catalogue, checklist, clubs, covers, episodes, guideicons, guidein, guides, icons, importer, layout, lookup, noai,packs, ownlibs, services, playsync, releases, retro, rooms, samples, savekit, learn, gamemap, mapping, remake, whereabouts, fairplay, undo, several, sharing, shelf, guidemake, packlist, savenames, steam, theme, together, updates, voices
import quiet as asking
import running
import phone as phone_link
from launcher import Launcher, open_manager
VERSION='8.0.1'
# Personal data lives outside the program folder so updates never touch it.
DATA=Path(os.environ.get('MEDIA_DATA') or BASE/'data').resolve()
DB=DATA/'media.sqlite3'; STATIC=BASE/'static'; MEDIA=DATA/'assets'; WALKS=DATA/'walkthroughs'
PAGE_FILES=frozenset(re.findall(r'(?:src|href)="(/static/[\w-]+\.(?:js|css))[?"]',(STATIC/'index.html').read_text(encoding='utf-8')))  # what the sign-in page loads: the only files that anyone gets before signing in
HOST=os.environ.get('MEDIA_HOST','127.0.0.1'); PORT=int(os.environ.get('MEDIA_PORT','8790')); PEER_PORT=int(os.environ.get('MEDIA_PEER_PORT','8791'))
guides.HOME=f'http://127.0.0.1:{PORT}'
artwork.ART_CONFIG=DATA/'art-config.json';steam.FILE=DATA/'steam.json';playsync.NEW_GAME=learn.arrived;playsync.FILE=DATA/'play-sync.json';learn.FOLDER=DATA/'play-learn';builder.FOLDER=DATA/'guide-builder';services.KEEP=DATA/'services';services.MINE=DATA/'my-services';gamemap.FOLDER=DATA/'play-maps';whereabouts.FILE=DATA/'save-places.gz';fairplay.FILE=DATA/'anticheat.json';undo.FOLDER=DATA/'play-undo';retro.FILE=DATA/'retro.json';retro.CACHE=DATA/'retro-lists.json'  # none of them is ever part of a backup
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
         'walkthrough_file':bool(row['walkthrough_dir'] and row['walkthrough_entry']),'achievement_kind':achievement_kind(row),**({'guide_builder':used} if row['type']=='games' and (used:=builder.used(row['id'])) else {}),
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
 if running.TOGETHER:running.TOGETHER.notice(item_id)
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

def every_status():
 """The statuses somebody made, and those that come with a library of their own, such as Sealed and Built for LEGO."""
 p=PROFILE.get();return [*p['statuses'],*(x for l in p['own'] for x in l.get('statuses') or ())]
def like(status):
 """Which of the usual statuses this one counts as, or ''."""
 return shelf.base(status,every_status())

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
