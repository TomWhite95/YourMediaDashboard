"""What goes on by itself while the server runs: covers and details, hours from Steam, new episodes and release dates. Also the calendar and the backup.
"""
from scores import *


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
    for then in steam_hours.then:then()
   except Exception:pass  # asked again next time, or when the Steam page is opened
  steam_hours.wake.wait(900);steam_hours.wake.clear()
steam_hours.wake=threading.Event();steam_hours.then=[]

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
 with db() as c:rows=c.execute("SELECT i.*,r.events AS found FROM items i LEFT JOIN releases r ON r.item_id=i.id WHERE i.type IN ('games','books','movies','shows') OR i.type LIKE 'own-%'").fetchall();own={l['id'] for l in PROFILE.get()['own'] if not l['off']}
 for row in rows:
  if row['type'] not in PROFILE.get()['libraries'] and row['type'] not in own:continue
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
   for one in (DATA/'my-services').glob('*.json'):zz.write(one,'data/my-services/'+one.name)
   for art in MEDIA.iterdir():
    if art.is_file():zz.write(art,'data/assets/'+art.name)
   for doc in WALKS.rglob('*'):
    if doc.is_file():zz.write(doc,'data/'+doc.relative_to(DATA).as_posix())
   if wishlist and wishlist.is_file():zz.write(wishlist,'wishlist-data.json')
   zz.writestr('HOW-TO-RESTORE.txt','1. Install Your Media Dashboard, open its Control panel from the Start menu and press Stop.\r\n2. Press "Show folder" there, and open the folder called "data".\r\n3. Copy everything inside this backup\'s "data" folder into it, replacing what is there. If you see media.sqlite3-wal or media.sqlite3-shm, delete those two.\r\n4. Press Start. Your password is the one you had when you made this backup.\r\n'+('\r\nYour Wishlist: open it, go to Settings, press "Restore a backup" and choose wishlist-data.json from here.\r\n' if wishlist else ''))
  os.replace(part,target)
