"""Guide builder mode, also called Guide Mapping: it listens while you play, works out what done looks like in a save, and builds a guide that ticks itself.
The work is in builder.py, catalogue.py, checklist.py, matching.py and guidemake.py. This is how the page and the running dashboard reach it.
"""
from friends import *


def builder_ticked(item,titles):
  try:
   guide=guide_of(item);names=mapping.titles_of(guide['raw']) if guide else {};asking.ticked(item,{x for i in titles if i in names for x in (names[i],names[i].split(' - ',1)[0])})
  except (ValueError,OSError,KeyError,TypeError,IndexError) as e:print('Guide builder, tick:',type(e).__name__,str(e)[:120])
def builder_mine(item):
  """Whether the guide on this game is the quick version, made here from the list. One that an AI made links itself, so there's nothing to grow."""
  made=guidemake.load(item);guide=guide_of(item) if made and catalogue.load(item) and builder.load(item) else None
  if not guide:return False
  have={gamemap.plain(x) for t in mapping.titles_of(guide['raw']).values() for x in (t,t.split(' - ',1)[0])};return sum(gamemap.plain(r['title']) in have for r in made['rows'])*2>len(made['rows'])
def builder_grow(item):
  """What was found out since goes into the guide that was made here: which of its achievements count by themselves from now on. Nothing that ticks already is ever lost, and no tick is touched."""
  guide=guide_of(item);made=guidemake.load(item)
  if not guide or not made:return []
  try:
   m,moved=guidemake.join(item);titles=mapping.titles_of(guide['raw']);by={}
   for i,t in titles.items():by.setdefault(gamemap.plain(t),i)
   for i,t in titles.items():by.setdefault(gamemap.plain(t.split(' - ',1)[0]),i)
   links={}
   for r in made['rows']:
    i=by.get(gamemap.plain(r['title']));rule=guidemake.link(r.get('needs'),m,moved) if i and not r.get('out') else None
    if rule is not None and gamemap.usable(rule,m):links[i]=rule
   if not links:return []
   mapping.link(guide,m,m,links);every={**mapping.links_for(guide,m),**links};placed=gamemap.ticks(m);can={i for i,r in every.items() if playsync.could(playsync.rule(r,m['facts']),placed)};old=playsync.guide_map(guide['file']);now=set(playsync.covers(old)) if old else set();slot=mapping.slot_of(guide['raw']) or {}
   if not can or not now<=can or can==now and slot.get('links')=={k:v for k,v in every.items()}:return []
   on=playsync.choice(item,old) if old else None;out=playsync.left_out(item);raw=gamemap.block(m,every,titles)
   with LOCK:playsync.put_map(guide['file'],raw)
   if on:playsync.go_on(item,playsync.guide_map(guide['file']),out)
   return [titles[i] for i in every if i in can-now]
  except (ValueError,OSError,KeyError,TypeError) as e:print('Guide builder, more ticks:',type(e).__name__,str(e)[:160]);return []
def builder_game(item):
  with db() as c:
   row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone();linked=c.execute('SELECT appid FROM steam_games WHERE item_id=?',(item,)).fetchone() if row else None
  file=guide_file(row) if row else None
  try:at=file.stat().st_mtime if file else 0
  except OSError:at=0
  return {'title':row['title'],'appid':linked['appid'] if linked else 0,'guide':at,'listed':bool(at) and builder_listed(file,at)} if row else None
LISTED={}
def builder_listed(file,at):
  # made with the guide builder's own route, so it can be built again in its place
  if LISTED.get(str(file),(0,))[0]!=at:
   try:LISTED[str(file)]=(at,(remake.guidedata.block(file.read_bytes(),'guide-data') or {}).get('listed') is True)
   except (OSError,ValueError,AttributeError):return False
  return LISTED[str(file)][1]
def steam_wake():
 with steam.TOLD:steam.TOLD.notify_all()
def builder_ruled(title):
  known=playsync.remembered(title);kind,what=fairplay.look(title,0,[savekit.folder_of_game(known[0])] if known else []);return fairplay.why(title,what) if kind=='no' else ''
def builder_unlocks(appid):
  if not steam.ready():return None
  names={a['api']:a['name'] for a in steam.achievements(appid)};return {names.get(k,k):v for k,v in steam.unlocked(appid).items()}


class BuilderRoutes:
 def my_list(self,token):
  item=savekit.get(token).get('builder');text=packlist.section(item) if item else '';return '\n\n'+text if text else ''
 def builder_page(self,item):
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone()
  if not row:self.error('That game isn’t in your library any more.',404);return
  title=html.escape(row['title'],quote=True);look=PROFILE.get()['theme'];tail='look='+theme.tag(look)+'&amp;mode='+PROFILE.get()['mode']+'&amp;v='+VERSION
  data=json.dumps({'id':item,'title':row['title'],'csrf':self.session()['csrf'],'here':self.at_this_pc(),'guide':bool(row['walkthrough_dir']),'steam':steam.ready(),'local':f'http://127.0.0.1:{PORT}/builder/{item}'}).replace('<','\\u003c')
  page=theme.paint(f'<!DOCTYPE html><html lang="en" data-mode="{PROFILE.get()["mode"]}" style="color-scheme:{scheme()}"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Guide builder · {title}</title>{tab_icons()}'
   +''.join(f'<link rel="stylesheet" href="/static/{x}.css?{tail}">' for x in ('styles','suite','makeguide','builder'))+f'</head><body class="builder"><main id="builder"></main><script type="application/json" id="builder-data">{data}</script><script src="/static/back.js?v={VERSION}"></script><script src="/static/builder.js?v={VERSION}"></script></body></html>',look)
  self.page_bytes(page.encode())
 def builder_routes(self,number,method):
  number,_,part=number.partition('/')
  if not number.isdigit():self.error('Not found',404);return True
  item=int(number)
  if part:return self.builder_text(item,part,method)
  if method=='GET':self.result(builder.state(item,self.at_this_pc()));return True
  if method!='POST':self.error('Not found',404);return True
  d=self.parse_body(4*1024*1024);do=d.get('do')
  if do in ('choose','game','file') and not self.at_this_pc():raise ValueError('Do this on the PC the game is on.')
  if do=='start':builder.start(item,d.get('steam') if type(d.get('steam')) is bool else None,d.get('make'))
  elif do=='report':builder.look(item);builder.report(item,d.get('kind'),d.get('what'),d.get('number'),d.get('save') if type(d.get('save')) is int else None)
  elif do=='undo':builder.undo(item,d.get('n'))
  elif do=='restore':builder.restore(item)
  elif do=='correct':builder.correct(item,d.get('n'),d.get('what'),d.get('detail'),d.get('many'))
  elif do=='stats':builder.look(item);builder.stats(item,d.get('values'),d.get('save') if type(d.get('save')) is int else None)
  elif do=='stat-out':builder.stat_out(item,d.get('name'),d.get('n') if type(d.get('n')) is int else None)
  elif do in ('drop','back'):builder.drop(item,d.get('kind'),d.get('what'),do=='back')
  elif do=='happened':builder.look(item);builder.happened(item,d.get('things'),d.get('save') if type(d.get('save')) is int else None,d.get('covers') is True)
  elif do=='steam':builder.change(item,steam=d.get('on') is True)
  elif do=='send':builder.change(item,send=d.get('on') is True)
  elif do=='auto':
   builder.change(item,auto=d.get('on') is True)
   if self.at_this_pc() or self.session():builder.seek(item)
  elif do=='choose':builder.choose(item,d.get('n'))
  elif do=='game':
   path=LAUNCHER.ask_program('Choose the game itself',False)
   if path:playsync.remember(builder.need(item)['title'],path);builder.seek(item)
  elif do=='file':
   path=LAUNCHER.ask_file('Choose a save of '+guides.one_line(builder.need(item)['title'],40))
   if path:builder.use(item,[path])
  elif do=='way':builder.change(item,way=d['way'] if d.get('way') in ('play','list') else '')
  elif do=='list':catalogue.bring(item,d.get('text'),d.get('more') is True);builder.change(item,way='list')
  elif do=='list-map':
   m=gamemap.load(builder.need(item)['title'])
   if not m:raise ValueError('There’s no list for this game on your PC.')
   catalogue.from_map(item,m);builder.change(item,way='list')
  elif do=='finished':
   path=LAUNCHER.ask_file('Choose a finished save of '+guides.one_line(builder.need(item)['title'],40))
   if path:builder.add_finished(item,path,d.get('what'))
  elif do=='finished-out':builder.drop_finished(item)
  elif do=='run':checklist.begin(item,'on' if d.get('how')=='on' else 'new')
  elif do=='again':checklist.answer(item,'older' if d.get('what')=='older' else 'new')
  elif do=='before':checklist.before(item,d.get('ids'),d.get('on') is not False)
  elif do=='before-done':checklist.ready(item)
  elif do=='list-add':checklist.own(item,d.get('name'),d.get('kind'),d.get('total'))
  elif do=='right':checklist.right(item,str(d.get('id') or ''))
  elif do=='swap':checklist.swap(item,d.get('n'),str(d.get('id') or ''))
  elif do=='list-cut':checklist.cut(item,str(d.get('id') or ''))
  elif do=='list-back':checklist.put_back(item)
  elif do=='list-done':catalogue.finish(item)
  elif do=='list-out':catalogue.drop(item);guidemake.drop(item);builder.change(item,way='')
  elif do=='design':guidemake.read(item,d.get('text'),d.get('more') is True)
  elif do=='design-out':guidemake.drop(item)
  elif do=='design-pick':guidemake.pick(item,d.get('ids'),d.get('on') is True)
  elif do=='list-links':savenames.bring(item,d.get('text'))
  elif do=='no':checklist.no(item,str(d.get('id') or ''))
  elif do=='quiet':
   asking.turn(item,d.get('on') is True);grown=builder_grow(item) if d.get('on') is True else [];self.result({'on':asking.on(item),'grown':grown});return True
  elif do=='yes':self.result(asking.yes(item,str(d.get('id') or ''),d.get('n')));return True
  elif do=='map':guidemake.join(item)
  elif do=='make':self.result(self.builder_make(item,d));return True
  elif do=='off':builder.change(item,on=False)
  elif do=='forget':builder.forget(item)
  else:raise ValueError('Unknown request')
  self.result(builder.state(item,self.at_this_pc()));return True
 def builder_text(self,item,part,method):
  """What the guide builder's page asks for by itself: the names in the list, and what to paste into an AI."""
  if method!='GET':self.error('Not found',404);return True
  q=parse_qs(urlsplit(self.path).query);get=lambda k:q.get(k,[''])[0]
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone()
  if not row:self.error('That game isn’t in your library any more.',404);return True
  platform=guides.one_line(json.loads(row['attrs'] or '{}').get('platform'),60);book=catalogue.load(item)
  if part=='names':self.result({'names':catalogue.names(book) if book else []})
  elif part=='ask':self.result({'text':catalogue.prompt(guides.one_line(row['title'],150),platform,savenames.section(item))})
  elif part=='links':self.result({'text':savenames.links_prompt(item)})
  elif part=='kept':self.result({'text':savenames.text(item)})
  elif part=='quiet':
   mine=builder_mine(item);on=asking.on(item)
   if on and not mine:asking.turn(item,False);on=False
   self.result({'on':on,'can':mine,'asks':asking.asks(item) if on else []})
  elif part=='rest':
   if not book:raise ValueError('There’s no list yet.')
   self.result({'text':catalogue.rest(guides.one_line(row['title'],150),book)})
  elif part=='styles':self.result({'types':[{'id':k,'name':v[0],'text':v[1]} for k,v in guides.TYPES.items()],'voices':[{'id':k,'name':v[0],'text':v[1]} for k,v in guides.VOICES.items()],'choice':PROFILE.get()['guide']})
  elif part=='design':
   d=builder.need(item);choice=guides.clean({'type':get('type'),'voice':get('voice')},PROFILE.get()['guide']);official=None
   if d.get('steam') and d.get('appid') and steam.ready():
    try:official=steam.achievements(d['appid'])
    except ValueError:official=None
   self.result({'text':guidemake.prompt(item,choice,platform,get('online')=='1',official)})
  elif part=='again':
   made=guidemake.load(item)
   if not made:raise ValueError('There’s nothing here yet.')
   self.result({'text':f'Your list stopped after the achievement “{made["rows"][-1]["title"]}”. Give me the rest in the same JSON, starting with the next one. All of them together are exactly 1000.'})
  elif part=='locked':self.result({'text':self.builder_locked(guides.one_line(row['title'],150))})
  else:self.error('Not found',404)
  return True
 @staticmethod
 def builder_locked(title):
  return f'''Attached is a save of the game {title}. My dashboard can’t read it. Find out whether anything can, by looking at the bytes with code.

- First look for the simple things: a header followed by something packed (zlib, gzip, deflate, LZ4, LZMA, Unreal’s blocks), base64, or every byte mixed with the same number (XOR).
- Then see what others found out about the saves of this game or its engine. Say where you read it.
- If it opens, tell me the steps in order, and show me the first names and numbers in it.
- If it’s really encrypted, say so, and don’t try to break it.

Finish with one line: “It can be read”, with the steps, or “It can’t be read”, with the reason.'''
 def builder_make(self,item,d):
  """The finished guide, put on the game. The one it had is kept, and what was ticked in an earlier copy of this one stays."""
  with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(item,)).fetchone();linked=c.execute('SELECT appid FROM steam_games WHERE item_id=?',(item,)).fetchone()
  if not row:raise ValueError('That game isn’t in your library any more.')
  old=guide_file(row);raw=old.read_bytes() if old and old.is_file() else b'';before=(remake.guidedata.block(raw,'guide-data') or {}) if raw else {};same=before.get('listed') is True
  if raw and not same and d.get('replace') is not True:raise ValueError('This game has a guide already. Tick that this one may take its place.')
  b=builder.need(item);choice=guides.clean({'type':d.get('type'),'voice':d.get('voice')},PROFILE.get()['guide']);kept_=re.search(rb'<html\b[^>]*\bdata-code="([a-z0-9-]{1,90})"',raw[:4000]) if same else None
  made=guidemake.build(item,choice,guides.one_line(json.loads(row['attrs'] or '{}').get('platform'),60),linked['appid'] if linked and b.get('steam') and steam.ready() else 0,kept_.group(1).decode() if kept_ else '')
  builder.change(item,packed=time.time()-1);folder,entry=unpack_walkthrough(made['file'],base64.b64encode(made['html'].encode()).decode());fresh=WALKS/folder/entry
  if raw:put_on(fresh,raw,old)
  with LOCK,db() as c:
   c.execute('UPDATE items SET walkthrough_dir=?,walkthrough_entry=?,guide_progress=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(folder,entry,row['guide_progress'] if same else None,item));c.execute('INSERT INTO audit_log(event,item_id) VALUES(?,?)',('walkthrough-upload',item))
  kept=originals()
  if raw and not same:kept[str(item)]=kept.get(str(item)) or {'dir':row['walkthrough_dir'],'entry':row['walkthrough_entry']};set_setting('originals',json.dumps(kept))
  elif same and re.fullmatch('[a-f0-9]{36}',row['walkthrough_dir'] or '') and row['walkthrough_dir'] not in {x.get('dir') for one in kept.values() if isinstance(one,dict) for x in (one,one.get('before') or {})}:shutil.rmtree(WALKS/row['walkthrough_dir'],ignore_errors=True)
  if b.get('program') and Path(b['program']).is_file():playsync.remember(row['title'],b['program'])   # so that turning it on needn't ask
  playsync.turn_off(item);steam.WAKE.set();guide=guide_of(item)
  if made['map'] and guide and made['links']:mapping.link(guide,made['map'],made['map'],made['links'])   # so that what's found out later goes to the right achievement
  builder.WAKE();return {'made':{k:made[k] for k in ('count','total','auto')},'item':item}
