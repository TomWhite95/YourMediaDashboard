"""The web routes for getting a guide: with an AI, without one, ready-made ones, one's own version, and the maps of saves.
"""
from friends import *


class GuideRoutes:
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
 def remake_source(self,item,ready,made=''):
  """(the guide, read; who made it; whether its map may be used; the choices made before; the game's row)."""
  before={};row=None;known=None
  if made:raw=addguide.kept(made);by,trusted='',True
  elif ready:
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
  if not self.REMADE[key].game:self.REMADE[key].game=remake.line(listed.get('game') if ready else row['title'] if row else '',150)  # older guides don't say which game they're for
  self.SOURCE=raw;self.FOLDER=None if ready or made else (original_file(row['id']) or guide_file(row)).parent;return self.REMADE[key],str(by or ''),trusted,before,row
 def remake_routes(self,method,get):
  """Make my own version: what's in a finished guide, what goes when something is left out, and the new guide."""
  d=self.parse_body(400000) if method=='POST' else {};item,ready=(d.get('item'),d.get('ready')) if d else (get('item'),get('ready'));item,ready,made_=str(item or ''),str(ready or ''),str((d or {}).get('made') or get('made') or '')
  if made_:item=ready=''
  elif not re.fullmatch(r'\d{1,12}',ready or item):raise ValueError('Choose a guide first.')
  g,by,trusted,before,row=self.remake_source(item,ready,made_)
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
  if ready or made_ or d.get('to') not in (None,'',row and row['id']):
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
  token=token if what in ('custom','blend') and self.at_this_pc() else '';saves=guides.that_fit(choice,ai,controller,{**({'playsync.py':b''} if savekit.get(token).get('samples') and guides.AIS.get(ai,{}).get('zip',True) else {}),**savekit.attachments(token),**({'playsync.py':(BASE/'playsync.py').read_bytes()} if guides.AIS.get(ai,{}).get('zip',True) else {})}) if token else {}
  if token:fairplay.check(savekit.get(token)['title'],0,[savekit.folder_of_game(savekit.get(token)['program'])] if savekit.get(token)['program'] else [])
  return self.guide_text(get,online,kind,what,blend,('' if get('basis') else packlist.ASK if savekit.get(token).get('builder') else banner.ASK)+savekit.brief(token,blend,saves,'playsync.py' in saves)+self.my_list(token) if token else ''),saves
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
  elif do=='card':savekit.pick_save(token,d.get('n'),d.get('save'))
  elif do=='learnt':
   item=int(d['item']) if str(d.get('item')).isdigit() else 0
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone()
   token=learn.to_token(item,title,playsync.guide_map(guide_file(row)) if row and row['walkthrough_dir'] else None)
  elif do=='builder':token=builder.to_token(int(d['item']) if str(d.get('item')).isdigit() else 0)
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
