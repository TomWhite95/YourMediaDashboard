"""The web routes for guides that tick themselves from a save: turning it on, what was learnt, putting wrong ticks right, and starting again.
"""
from friends import *


class PlayRoutes:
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
   else:playsync.turn_on(item_id,chart,wait['program'],skip);self.go_on_learning(item_id,chart,wait['program'],d.get('learn') is not False);builder.finish(item_id)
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
    if running.TOGETHER:running.TOGETHER.notice(item_id,meant=True)  # they were ticked wrongly, so a friend shouldn't keep them because of me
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
    if program:playsync.turn_on(item_id,chart,program);builder.finish(item_id)
   else:raise ValueError('Unknown request')
  why=ruled(item_id) if row else ''
  now=playsync.look(item_id,chart) if chart and not why else None
  how=mapping.progress(item_id) if row and row['walkthrough_dir'] and not why else {'ticks':0,'worked':0,'hand':0,'ask':False}
  self.result({'title':row['title'] if row else '','better':mapping.better(item_id) if row and not why else 0,'newer':mapping.newer(row['title']) if row and chart and not why else 0,'ready':how['hand'],'ask':how['ask'],'worked':how['worked'],'noted':how['ticks'],'follows':bool(chart),'on':bool(now),'here':here,'refused':why if chart and why else playsync.WHY_NOT if chart and playsync.refused(chart) else '','items':now['items'] if now else {},'dates':now['dates'] if now else {},'first':bool(now) and playsync.first(item_id),
               **self.learning(item_id,row,here),'ids':self.auto_ids(item_id,chart,now) if chart else [],'ruled':why,'paused':{**now['paused'],'text':playsync.WHY_PAUSED[now['paused']['why']]} if now and now.get('paused') else None,'undo':undo.told(item_id,row['title'],chart['names'] if chart else {}) if row else None,'read':now['read'] if now else None,'problem':now['problem'] if now else '','several':now['several'] if now else 0,'again':now['again'] if now else '','held':now['held'] if now else 0,'runs':now['runs'] if now else 0,
               'new':{**{k:v for k,v in now['new'].items() if k!='path'},**({'name':re.split(r'[\\/]',now['new']['path'])[-1]} if here else {})} if now and now.get('new') else None});return True
