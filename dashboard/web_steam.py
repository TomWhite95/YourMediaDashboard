"""The web routes for Steam: signing in, games, hours, undoing an import, and guides for many games at once.
"""
from friends import *


class SteamRoutes:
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
   say=builder.notes()
   if say:told={**told,'notes':say}
   told={**told,'building':builder.lights()}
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
