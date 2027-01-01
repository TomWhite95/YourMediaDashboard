"""Gamerscore and ticks: what a guide says is done, what Steam and RetroAchievements add, starting again, and the queue that makes many guides.
"""
from guidepage import *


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
