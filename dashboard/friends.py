"""What friends may see, what comes in from them, and the challenges. start_peers() sets it all up.
"""
from background import *
import fairplay, favours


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
 entry=next((i for i in (running.PEERS.snapshot_of(fid) or {}).get('library',[]) if type(d.get('id')) is int and i.get('id')==d['id']),None)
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
  try:folder,page=unpack_walkthrough('guide.zip',base64.b64encode(running.PEERS.copy(fid,entry['id'])).decode())
  except (PeerError,ValueError) as error:problem=str(error)
 if wants('cover') and entry.get('cover') and not (row and row['cover']):
  art=running.PEERS.art(fid,entry['id'])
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
  if any(isinstance(i,dict) and i.get('id')==packet['item'] for i in (running.PEERS.snapshot_of(fid) or {}).get('library',[])):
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
 link=next((l for l in running.TOGETHER.page()['links'] if l['id']==d.get('id') and l['state']=='on'),None);packet=(running.TOGETHER.told(link['friend']) or {}).get(link['id']) if link else None
 if not packet or not packet['guide']:raise ValueError('Your friend has no guide for this one yet.')
 folder,page=unpack_walkthrough('guide.zip',base64.b64encode(running.PEERS.copy(link['friend'],packet['item'])).decode())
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
 drop_original(link['item']);steam.WAKE.set();running.TOGETHER.arrived(link['friend']);running.PEERS.wake.set()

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
         'library':library_snapshot(hidden,libraries),**({'own':made} if (made:=own_snapshot(friend,hidden)) else {}),'avatar_v':profile['avatar'],'copies':profile['share_guides'],'championships':running.CLUBS.for_friend(friend) if running.CLUBS else {'v':1,'hosting':[],'answers':{}},'favours':running.FAVOURS.for_friend(friend) if running.FAVOURS else {'v':1,'asks':{},'answers':{}},'challenges':running.ROOMS.for_friend(friend) if running.ROOMS else {'v':1,'hosting':[],'answers':{}},'friendsync':running.TOGETHER.for_friend(friend) if running.TOGETHER else {'v':1,'links':[]}}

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
def favour_ruled(title):
 """Why nobody may send a save of this game along, or ''."""
 kind,what=fairplay.look(title,0,[]);return fairplay.why(title,what) if kind=='no' else ''
def start_peers():
 running.PEERS=Peers(DATA,me=lambda:{'name':PROFILE.display(),'gamertag':PROFILE.get()['gamertag']},snapshot=friend_snapshot,
             cover=lambda f,i:None if kept_from(f,i) or not (file:=shared_cover(i)) else file.read_bytes(),guide=lambda f,i,path:None if kept_from(f,i) else shared_guide(i,path),
             avatar=PROFILE.avatar_bytes,copy=lambda f,i:None if kept_from(f,i) else guide_copy(i))
 running.CLUBS=clubs.Clubs(lambda k:json.loads(setting(k) or '{}'),lambda k,v:set_setting(k,json.dumps(v,ensure_ascii=False)),running.PEERS,lambda:PROFILE.display(),own_figures)
 running.ROOMS=rooms.Rooms(lambda k:json.loads(setting(k) or '{}'),lambda k,v:set_setting(k,json.dumps(v,ensure_ascii=False)),running.PEERS,lambda:PROFILE.display(),challenge_figures,lambda:[l for l in PROFILE.get()['own'] if not l.get('off')],friends_on=lambda:PROFILE.on('friends'))
 running.TOGETHER=together.Together(db,LOCK,running.PEERS,file=guide_file,slot=ART_SLOT,code=guide_code,kept_from=kept_from,episode=friend_episode,status=lambda row:json.loads(row['attrs'] or '{}').get('status') or '',watched=friend_watched,like=like,sample=samples.ids,on=lambda:PROFILE.on('friends'),from_save=from_own_save)
 running.FAVOURS=favours.Favours(lambda k:json.loads(setting(k) or '{}'),lambda k,v:set_setting(k,json.dumps(v,ensure_ascii=False)),running.PEERS,DATA/'favours',favour_ruled,on=lambda:PROFILE.on('friends'))
 running.PEERS.arrived=lambda fid:(running.TOGETHER.arrived(fid),running.FAVOURS.heard(fid));running.PEERS.after=running.FAVOURS.carry;running.PEERS.favour=running.FAVOURS.asked
 if PROFILE.on('friends'):running.PEERS.start(PEER_PORT)

def friend_card(friend):
 """What the browser needs to know about one friend. The shared secret never leaves the server."""
 snap=running.PEERS.snapshot_of(friend['id']) or {}
 gaming=snap.get('gaming') or {}
 # Judged by when they were last in touch, which is right whichever of the two does the calling.
 fresh=bool(friend.get('last_ok')) and time.time()-friend['last_ok']<200
 return {'id':friend['id'],'name':friend['gamertag'] or friend['name'],'linked':bool(friend.get('linked')),'online':fresh,'invited':bool(friend.get('invited')),'shares':friend.get('shares') if isinstance(friend.get('shares'),list) else None,'own':[l['id'] for l in own_for(friend)],'clubs':isinstance(snap.get('championships'),dict),
         'url':friend.get('url',''),'last_ok':friend.get('last_ok'),'error':'' if fresh else friend.get('error',''),
         'avatar':f"/api/friends/{friend['id']}/avatar?v={hashlib.sha256((str(snap.get('avatar_v'))+friend['name']).encode()).hexdigest()[:8]}",
         'earned':gaming.get('earned',0),'possible':gaming.get('possible',0),'scored_games':gaming.get('scored_games',0),'tracks_achievements':bool(gaming.get('tracks_achievements'))}

def friends_like(kind):
 """What linked friends rated 4 stars or more and I haven't got, from what they share with me. For the prompt in "What next?"."""
 if kind not in ALLOWED_TYPES or not PROFILE.on('friends') or not running.PEERS:return {'rows':[]}
 same=lambda t:' '.join(re.findall(r'\w+',str(t).lower()))
 with db() as c:have={same(r['title']) for r in c.execute('SELECT title FROM items WHERE type=?',(kind,))}
 best={}
 for friend in running.PEERS.friends():
  for i in (running.PEERS.snapshot_of(friend['id']) or {}).get('library') or []:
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
 for f in running.PEERS.friends() if PROFILE.on('friends') else ():
  snap=running.PEERS.snapshot_of(f['id'])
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
 linked=[f for f in running.PEERS.friends() if running.PEERS.snapshot_of(f['id'])]
 return next((f for f in linked if f['id']==wanted),linked[0] if linked else None)
