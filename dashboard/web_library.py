"""The web routes for the libraries: own ones, statuses, adding several, episodes, and importing a list.
"""
from friends import *


class LibraryRoutes:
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
   PROFILE.save({'category_tones':mine,'category_icons':icons,**({'category_look':shelf.category_renamed(PROFILE.get()['category_look'],d['old'],name and shelf.line(d.get('name'),shelf.MAX_NAME+10)),'rotation':layout.renamed(PROFILE.get()['rotation'],d['old'],name and shelf.line(d.get('name'),shelf.MAX_NAME+10)),'home_hide':[x for c in PROFILE.get()['home_hide'] if (x:=(name and shelf.line(d.get('name'),shelf.MAX_NAME+10)) if c.casefold()==str(d['old']).casefold() else c)]} if d.get('old') else {})});self.result({'profile':{**PROFILE.public(),**art_keys()},'moved':0});return True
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
 def own_routes(self,part,method,q):
  """EXPERIMENTAL: libraries people make themselves; see ownlibs.py."""
  if part=='' and method=='GET':
   with db() as c:counts={r[0]:r[1] for r in c.execute("SELECT type,COUNT(*) FROM items WHERE type LIKE 'own-%' GROUP BY type")}
   self.result({'libraries':[{**l,'entries':counts.get(l['id'],0)} for l in PROFILE.get()['own']],'most':ownlibs.MOST,'fields':{k:{'label':v[0],'kind':v[1]} for k,v in ownlibs.FIELDS.items()},'presets':ownlibs.PRESETS,'details':{k:{'label':v[0],'words':v[1]} for k,v in ownlibs.DETAILS.items()},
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
  if part=='refill':
   if type(d.get('item')) is not int:raise ValueError('That entry is gone.')
   with db() as c:row=c.execute('SELECT * FROM items WHERE id=? AND type=?',(d['item'],lib['id'])).fetchone()
   if not row:self.result({'filled':False});return True
   attrs=json.loads(row['attrs'] or '{}');by=ownlibs.same_by(lib);number=str(attrs.get(by) or '').strip() if by else '';hits=ownlibs.find(lib['source'],number or row['title'],artwork.key_for(lib['source']),lib['one'])
   sure=[h for h in hits if (str(ownlibs.fitted(lib,h['attrs']).get(by) or '')==number if number else shelf.plain(h['title'])==shelf.plain(row['title']))]
   if len(sure)!=1 and not number:self.result({'filled':False});return True  # two of the same name: a wrong one is worse than none
   found=ownlibs.fitted(lib,sure[0]['attrs']) if sure else {};new={k:v for k,v in clean_attrs(found).items() if str(v).strip() and not str(attrs.get(k) or '').strip()}
   if new:
    with LOCK,db() as c:c.execute('UPDATE items SET attrs=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(json.dumps({**attrs,**new},ensure_ascii=False),row['id']))
   self.result({'filled':bool(new)});return True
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
