#!/usr/bin/env python3
"""Your Media Dashboard · private, self-contained local web app.
Run: python app.py    Then open http://127.0.0.1:8790
Uses only the Python standard library. First run asks you to create a password.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))  # the embeddable Python on Windows does not add this by itself
# The server in smaller files: core.py (settings, database, entries), guidepage.py, scores.py, background.py and friends.py, each building on the one
# before. The web routes that belong together are in web_*.py. What's here is the server itself and the routes that are left.
from friends import *
from web_library import LibraryRoutes
from web_steam import SteamRoutes
from web_play import PlayRoutes
from web_guides import GuideRoutes
from web_builder import *
import web_more
from web_more import MoreRoutes

def start_phone():
 running.PHONE=phone_link.Phone(DATA,os.environ.get('MEDIA_PHONE_HELPER',''),title=lambda:PROFILE.owner()+' dashboard',peers=running.PEERS,friends_on=lambda:PROFILE.on('friends'),look=lambda:{'key':icons.key(PROFILE) or PROFILE.icon('svg').stem,**(PROFILE.get()['theme'] or theme.CREATOR)});running.PHONE.open_door(App)

class App(LibraryRoutes, SteamRoutes, PlayRoutes, GuideRoutes, BuilderRoutes, MoreRoutes, BaseHTTPRequestHandler):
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
   if PROFILE.on('friends'):running.PEERS.answer(self)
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
   if not running.OVERLAY_KEY or not isinstance(key,str) or not hmac.compare_digest(key.encode(),running.OVERLAY_KEY.encode()):self.error('That key is not valid',401);return
   self.new_session();return
  if p=='/api/reset-link' and method=='POST':
   # Reset my password, in the Start menu. It proves itself with the same key as Your Overlay: being on this PC isn't enough, it has to be the same Windows account.
   if not self.at_this_pc():self.error('Only on the PC this is installed on',403);return
   key=self.parse_body(1000).get('key','')
   if not running.OVERLAY_KEY or not isinstance(key,str) or not hmac.compare_digest(key.encode(),running.OVERLAY_KEY.encode()):self.error('That key is not valid',401);return
   if not setting('password'):self.error('Please set up your account first',409);return
   self.result({'code':new_reset_code()});return
  if p=='/api/reset' and method=='POST':
   if not self.at_this_pc():self.error('Only on the PC this is installed on',403);return
   d=self.parse_body(4000);code,new=d.get('code',''),d.get('password','')
   if not isinstance(new,str) or len(new)<12:self.error('Use at least 12 characters for your password');return  # the code is still good
   if not use_reset_code(code):self.error('This page has been used already, or is more than 10 minutes old. Choose Reset my password in the Start menu again.',403);return
   set_setting('password',pw_hash(new))
   with LOCK,db() as c:c.execute('DELETE FROM sessions');ATTEMPTS.clear()
   if running.PHONE:running.PHONE.unlink()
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
     if running.TOGETHER:storage=running.TOGETHER.since(c,item_id,storage,data.get('mate'))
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
      if data.get('play') is not True and asking.on(item_id):
       had_={r[0] for r in c.execute('SELECT objective_id FROM achievement_unlocks WHERE item_id=? AND checked=1',(item_id,))};new_=[a['id'] for a in achievements if a['id'] not in had_]
       if 0<len(new_)<=20:threading.Thread(target=builder_ticked,args=(item_id,new_),daemon=True).start()
      record_achievements(c,item_id,achievements,undated=data.get('play') is True and playsync.first(item_id))
     c.execute('UPDATE items SET guide_state=?,guide_progress=? WHERE id=?',(json.dumps(storage,ensure_ascii=False),json.dumps(progress) if progress else None,item_id))
     if row['type']=='games' and progress:addguide.after_ticks(c,item_id,progress,data.get('play') is True and playsync.first(item_id))
     played=data.get('play') is True;finished=None
     if row['type']=='shows':
      now=with_episodes(c,c.execute('SELECT * FROM items WHERE id=?',(item_id,)).fetchone());full=c.execute('SELECT attrs FROM items WHERE id=?',(item_id,)).fetchone()
      if now and now['finished'] and like(json.loads(full['attrs'] or '{}').get('status'))!='Completed':finished=now['episodes']['total']
    if running.TOGETHER:running.TOGETHER.saved(item_id,data.get('mate'),played and playsync.first(item_id),data.get('wiped') is True)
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
    snap=running.PEERS.snapshot_of(friend['id']) or {};items=[i for i in snap.get('library',[]) if isinstance(i,dict)]
    with db() as c:mine=mine_like(c,items)
    theirs,more=ownlibs.received(snap.get('own'))
    self.result({'enabled':True,'friend':{**friend_card(friend),'copies':snap.get('copies')},'friend_name':friend['gamertag'] or friend['name'],'items':[{**i,'mine':m} for i,m in zip(items,mine)]+more,'own':theirs});return
   cover_match=re.fullmatch(r'/api/friends/(self|[0-9a-f]{12})/cover/(\d{1,12})',p)
   if cover_match and method=='GET':
    who,item_id=cover_match.group(1),int(cover_match.group(2))
    if who=='self':
     asset=shared_cover(item_id);art=(asset.read_bytes(),mimetypes.guess_type(asset.name)[0]) if asset else None
    else:art=running.PEERS.art(who,item_id) if PROFILE.on('friends') else None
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
    cards=[friend_card(f) for f in running.PEERS.friends()];friend=chosen_friend(q.get('friend',[''])[0])
    if not friend:self.result({'enabled':False,'friends':cards,'reason':'No friends linked yet. Add one in Settings → Friends.'});return
    card=friend_card(friend);theirs={**EMPTY_GAMING,**(running.PEERS.snapshot_of(friend['id']).get('gaming') or {})}
    on=PROFILE.on('achievements');theirs_too=(running.PEERS.snapshot_of(friend['id']) or {}).get('library') or []
    with db() as c:sample=set(samples.ids(c))
    self.result({'enabled':True,'friends':cards,'feed':{'self':activity(library_snapshot(sample)),'friend':activity(theirs_too)},
     'self':{**gamers_public_snapshot(DB,PROFILE.display(),on),'tracks_achievements':on,'id':'self','avatar':PROFILE.public()['avatar']},
     'friend':{**theirs,'name':card['name'],'id':card['id'],'avatar':card['avatar'],'online':card['online'],'last_ok':card['last_ok']}});return
   if p=='/api/championships' and method in ('GET','POST'):
    if not PROFILE.on('friends'):self.result({'off':True,'clubs':[],'friends':[]});return
    if method=='POST':
     d=self.parse_body(400000);do=d.get('do')
     if do=='save':saved=running.CLUBS.save(d)
     elif do=='delete':running.CLUBS.delete(d.get('id'));saved=None
     elif do=='answer':running.CLUBS.answer(d.get('id'),d.get('yes') is True,d.get('face'));saved=None
     elif do=='title':running.CLUBS.give(d.get('id'),d.get('player'),d.get('title'));saved=None
     else:self.error('Unknown request');return
     self.result({'ok':True,'id':saved,'clubs':running.CLUBS.all()});return
    self.result({'clubs':running.CLUBS.all(),'friends':[{k:f[k] for k in ('id','name','avatar','linked','clubs','tracks_achievements')} for f in (friend_card(x) for x in running.PEERS.friends())]});return
   if p=='/api/challenges' and method in ('GET','POST'):
    made=None
    if method=='POST':
     d=self.parse_body(400000);do=d.get('do')
     if do=='save':made=running.ROOMS.save(d)
     elif do=='delete':running.ROOMS.delete(d.get('id'))
     elif do=='answer':running.ROOMS.answer(d.get('id'),d.get('yes') is True,d.get('face'),d.get('lib') or '')
     elif do=='home':running.ROOMS.home(d.get('id'),d.get('on') is True)
     elif do=='pick':running.ROOMS.pick(d.get('id'),d.get('key'),d.get('pick'))
     elif do=='skip':running.ROOMS.skip(d.get('id'),d.get('key'))
     elif do=='write':running.ROOMS.write(d.get('id'),d.get('key'),d)
     else:self.error('Unknown request');return
    self.result({**running.ROOMS.page(),'id':made});return
   if p=='/api/friendsync' and method in ('GET','POST'):
    did=None
    if method=='POST':
     d=self.parse_body(20000);do=d.get('do')
     if do=='ask':did=running.TOGETHER.ask(d)
     elif do=='answer':did=running.TOGETHER.answer(d,bring_from_friend)
     elif do=='guide':friends_guide(d)
     else:running.TOGETHER.change(d)
    self.result({**running.TOGETHER.page(),'id':did});return
   mate_rev=re.fullmatch(r'/api/friendsync/rev/(\d+)',p)
   if mate_rev and method=='GET':
    item_id=int(mate_rev.group(1));said=running.TOGETHER.told_page(item_id)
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
    self.result({'items':[{**i,'walkthrough_file':True} if category=='games' and i.get('guide_builder') else i for i in map(item_json,rows)],'samples':sample,'known':known_days(),'steam':from_steam});return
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
    if running.PHONE:running.PHONE.unlink()
    self.result({'ok':True},headers={'Set-Cookie':f'{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0'});return
   self.error('Not found',404);return
  if method!='GET':self.error('Not found',404);return
  friend_walkthrough=re.fullmatch(r'/friends-walkthrough/([0-9a-f]{12})/(\d{1,12})',p)
  if friend_walkthrough:
   if not self.session():self.error('Please sign in',401);return
   fid,item_id=friend_walkthrough.group(1),int(friend_walkthrough.group(2))
   friend_row=running.PEERS.find(fid) if PROFILE.on('friends') else None
   entry=next((i for i in ((running.PEERS.snapshot_of(fid) or {}).get('library',[]) if friend_row else []) if i.get('id')==item_id and i.get('has_walkthrough')),None)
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
   try:content=running.PEERS.guide(fid,item_id,relative)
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
  build_view=re.fullmatch(r'/builder/(\d+)',p);walkthrough_view=re.fullmatch(r'/walkthrough/(\d+)',p)
  if build_view or walkthrough_view and 'quiet' not in q and 'guide' not in q and builder.front(int(walkthrough_view.group(1)),'Electron/' in self.headers.get('User-Agent','')):
   if not self.session():self.error('Please sign in',401);return
   self.builder_page(int((build_view or walkthrough_view).group(1)));return
  if walkthrough_view:
   if not self.session():self.error('Please sign in',401);return
   item_id=int(walkthrough_view.group(1));quiet='quiet' in q  # quiet: opened out of sight for a moment, so that the guide adds up what a friend ticked
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type IN ('games','shows')",(item_id,)).fetchone()
   if not row or not row['walkthrough_dir']:self.error('Walkthrough not found',404);return
   expiry=int(time.time())+60*60*12
   with db() as c:mated=running.TOGETHER.rev(c,item_id) if running.TOGETHER and running.TOGETHER.linked(c,item_id)[0] else None;now=again.row(c,item_id);started=now['rev'] if now else 0;before=json.loads(now['before']) if now and now['before'] else None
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
  if p.startswith('/api/more/'):return self.more_routes(p,method,q)
  if p=='/api/profile' and method=='GET':self.result({**PROFILE.public(),**art_keys()});return True
  if p=='/api/profile' and method=='POST':
   data=self.parse_body(6*1024*1024)
   if 'name' in data and not str(data.get('name') or '').strip():self.error('Your name can’t be empty');return True
   if 'avatar_data' in data:PROFILE.set_avatar(data['avatar_data'])
   before=PROFILE.on('friends')
   current=PROFILE.get();changes={k:data[k] for k in ('name','gamertag','libraries','share_notes','share_guides','guide','guide_ai','guide_where','overlay_off','theme','mode','guide_colours','category_look','cards','covers','rotation','calendar','feed','learn_saves','tell_updates','completion','completion_off','score_hidden','icon_style','tick_style','home','home_hide') if k in data}
   if isinstance(data.get('features'),dict):changes['features']={**current['features'],**{k:bool(v) for k,v in data['features'].items() if k in ('achievements','friends')}}
   PROFILE.save(changes)
   if 'theme' in changes or 'name' in changes:icons.settle(PROFILE,DATA.parent)
   if 'calendar' in changes:release_watcher.wake.set()
   if PROFILE.on('friends') and not before and not running.PEERS.port:running.PEERS.start(PEER_PORT)
   if running.PHONE and PROFILE.on('friends')!=before:running.PHONE.settle()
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
  if p=='/api/phone' and method=='GET':self.result(running.PHONE.status(self.at_this_pc()));return True
  if p=='/api/phone' and method=='POST':
   # A lost phone can be removed from anywhere you are signed in. Everything else happens on the PC itself.
   data=self.parse_body(500);do=data.get('do')
   if do=='unlink' and isinstance(data.get('id'),str) and data['id']:running.PHONE.unlink(data['id']);self.result(running.PHONE.status(self.at_this_pc()));return True
   if not self.at_this_pc():self.error('Do this on the PC where Your Media Dashboard is installed.',403);return True
   if do=='code':self.result(running.PHONE.code());return True
   if do=='on':running.PHONE.switch(True,browse=True)
   elif do=='off':running.PHONE.switch(False)
   elif do=='friends-on':
    if not PROFILE.on('friends'):self.error('Friends are switched off. Switch them on in Settings, under You.',409);return True
    running.PHONE.switch(True,browse=True,what='friends')
   elif do=='friends-off':running.PHONE.switch(False,what='friends')
   elif do=='forget':running.PHONE.forget()
   else:self.error('Unknown request');return True
   self.result(running.PHONE.status(True));return True
  if p=='/api/control' and method in ('GET','POST'):
   # Uninstalling and changing what is installed belong to the setup program. This only opens its window, and only for
   # someone sitting at this PC; nothing is removed until they confirm there.
   manager=os.environ.get('MEDIA_MANAGER','');here=self.at_this_pc();ready=bool(manager) and Path(manager).is_file()
   if method=='GET':self.result({'here':here,'ready':ready});return True
   what=self.parse_body(200).get('open')
   if what not in ('uninstall','panel','overlay','update'):self.error('Unknown request');return True
   if not here:self.error('Do this on the PC where Your Media Dashboard is installed.',403);return True
   if not ready:self.error('This copy wasn’t installed with the Your Media Dashboard installer, so there is nothing to open. Delete its folder to remove it.');return True
   if what=='update':web_more.autobackup.before_update()
   open_manager(manager,{'uninstall':['--uninstall'],'overlay':['--overlay'],'update':['--update']}.get(what,[]));self.result({'ok':True});return True
  if p=='/api/profile/avatar' and method=='GET':
   self.send_avatar(PROFILE.avatar_bytes(),PROFILE.display());return True
  if p.startswith('/api/builder/'):return self.builder_routes(p.removeprefix('/api/builder/'),method)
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
  handed=re.fullmatch(r'/api/items/(\d{1,12})/guide-file',p)
  if handed and method=='GET':
   import guideout
   with db() as c:row=c.execute("SELECT * FROM items WHERE id=? AND type='games'",(int(handed.group(1)),)).fetchone()
   file=guide_file(row) if row else None
   if not file or not file.is_file():self.error('No guide attached',404);return True
   page,pictures=guideout.page(file.read_bytes(),playsync.left_out(row['id']));self.result({'file':guideout.name(row['title']),'html':page.decode('utf-8','replace'),'pictures':pictures});return True
  drawn=re.fullmatch(r'/api/items/(\d{1,12})/icon',p)
  if drawn and method=='GET':
   with db() as c:row=c.execute('SELECT * FROM items WHERE id=?',(int(drawn.group(1)),)).fetchone()
   file=guide_file(row) if row else None;self.result({'icon':guideicons.icon(file,str(q.get('a',[''])[0])[:200]) if file else '','colour':guideicons.colour(file) if file else '','cover':row['cover'] if row and str(row['cover'] or '').startswith('/') else ''});return True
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
  if p=='/api/lookup/entry' and method=='GET':kind=q.get('type',[''])[0];self.result(several.sources.add_to(kind,q.get('title',[''])[0][:300],lookup.details(kind,q.get('id',[''])[0],q.get('title',[''])[0][:300])));return True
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
    self.result({'url':running.PEERS.state['url'],'open_port':running.PEERS.state['open_port'],'port':PEER_PORT,'dashboard_port':PORT,'phone':running.PHONE.status(self.at_this_pc()) if running.PHONE else None,'listen_error':running.PEERS.listen_error,'friends':[friend_card(f) for f in running.PEERS.friends()]});return True
   if p=='/api/friends/address' and method=='POST':
    if running.PHONE and running.PHONE.for_friends():self.error('Friends reach you through Tailscale now. Turn that off first.',409);return True
    data=self.parse_body(4096);running.PEERS.configure(data.get('url',''),data.get('open_port') is True)
    self.result({'url':running.PEERS.state['url'],'listen_error':running.PEERS.listen_error});return True
   if p=='/api/friends/invite' and method=='POST':
    data=self.parse_body(4096);fid,code=running.PEERS.invite(data.get('name',''),chosen_libraries(data.get('shares')));running.PEERS.update(fid,own=chosen_own(data.get('own')));self.result({'id':fid,'code':code});return True
   if p=='/api/friends/accept' and method=='POST':
    data=self.parse_body(8192);fid=running.PEERS.accept(data.get('code',''),chosen_libraries(data.get('shares')))
    if own:=chosen_own(data.get('own')):running.PEERS.update(fid,own=own);running.PEERS.wake.set()
    self.result({'friend':friend_card(running.PEERS.find(fid))});return True
   one=re.fullmatch(r'/api/friends/([0-9a-f]{12})(?:/(avatar|code|sync|address|add|shares))?',p)
   if not one:return False
   fid,action=one.groups()
   if not running.PEERS.find(fid):self.error('Unknown friend',404);return True
   if action=='avatar' and method=='GET':
    art=running.PEERS.art(fid,'avatar');self.send_avatar(art[0] if art else None,running.PEERS.find(fid)['gamertag'] or running.PEERS.find(fid)['name']);return True
   if action=='add' and method=='POST':self.result(add_from_friend(fid,self.parse_body(4096)));return True
   if action=='code' and method=='GET':self.result({'code':running.PEERS.code(fid)});return True
   if action=='shares' and method=='POST':data=self.parse_body(4096);running.PEERS.update(fid,own=chosen_own(data.get('own')) if 'own' in data else running.PEERS.find(fid).get('own'));running.PEERS.share(fid,chosen_libraries(data.get('shares')));self.result({'friend':friend_card(running.PEERS.find(fid))});return True
   if action=='sync' and method=='POST':running.PEERS.sync(fid);self.result({'friend':friend_card(running.PEERS.find(fid))});return True
   if action=='address' and method=='POST':running.PEERS.set_address(fid,self.parse_body(4096).get('url',''));self.result({'friend':friend_card(running.PEERS.find(fid))});return True
   if action is None and method=='DELETE':running.PEERS.remove(fid);self.result({'ok':True});return True
  except PeerError as error:self.error(str(error));return True
  return False
 def at_this_pc(self):
  """True only for a browser on this computer. Requests through a tunnel or proxy also arrive from 127.0.0.1, so look at the rest too."""
  host=urlsplit('//'+self.headers.get('Host','')).hostname
  return (ipaddress.ip_address(self.client_address[0]).is_loopback and host in ('127.0.0.1','localhost')
   and not any(self.headers.get(h) for h in ('CF-Connecting-IP','X-Forwarded-For','X-Forwarded-Host','X-Real-IP','Forwarded','Via')))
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

def new_overlay_key():
 """A fresh key at every start, in a file in the person's own data folder. Never part of a backup."""
 file=DATA/'overlay.key';key=secrets.token_hex(32)
 try:
  file.unlink(missing_ok=True);handle=os.open(file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  with os.fdopen(handle,'w') as f:f.write(key)
  running.OVERLAY_KEY=key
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
 initialize();web_more.bind(globals());steam_hours.then.append(lambda:web_more.steam_came(App.steam_library))
 if len(sys.argv)>2 and sys.argv[1]=='--backup':  # used by the uninstaller: app.py --backup FILE [wishlist backup]
  write_backup(Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else None);raise SystemExit(0)
 voices.wear(json.loads(setting('voices') or '{}'));web_more.sources_load();PROFILE.value=None;note_version();first_samples()
 try:
  server=ThreadingHTTPServer((HOST,PORT),App)
 except OSError as e:
  raise SystemExit(f'\nCould not start at http://{HOST}:{PORT}: {e}\nAnother program is probably using that port.')
 start_peers();start_phone();new_overlay_key();web_more.wish_key();threading.Thread(target=web_more.wish_loop,daemon=True).start();threading.Thread(target=web_more.autobackup.watch,daemon=True).start();threading.Thread(target=web_more.watch_loop,daemon=True).start()
 threading.Thread(target=steam.watch,args=(lambda:[a for a in steam_guides() if a>0],steam_update),daemon=True).start();threading.Thread(target=steam.watch_files,args=(lambda:[a for a in steam_guides() if a>0],steam_update),daemon=True).start();learn.KNOWN=still_there;builder.GAME=builder_game;asking.GROW=builder_grow;builder.WAKE=steam_wake;builder.RULED=builder_ruled;builder.UNLOCKS=builder_unlocks;threading.Thread(target=builder.watch,daemon=True).start();learn.AFTER=mapping.after;mapping.GUIDE=guide_of;learn.ALLOWED=lambda:PROFILE.get()['learn_saves'];learn.RULED=lambda title,program:fairplay.check(title,0,[savekit.folder_of_game(program)] if program else []);learn.FIND=waits_for;threading.Thread(target=learn.watch,daemon=True).start();threading.Thread(target=retro.watch,args=(lambda:[-a for a in steam_guides() if a<0],lambda game,have:steam_update(-game,have)),daemon=True).start();threading.Thread(target=steam_filler,daemon=True).start();threading.Thread(target=guide_maker,daemon=True).start();threading.Thread(target=steam_hours,daemon=True).start();threading.Thread(target=several_filler,daemon=True).start();os.environ.get('MEDIA_WATCH')=='0' or threading.Thread(target=release_watcher,daemon=True).start()
 with server as http:
  print(f'\n{PROFILE.owner()} dashboard (Your Media Dashboard {VERSION}) is ready: http://{HOST}:{PORT}',flush=True)
  if os.environ.get('MEDIA_OPEN_BROWSER')=='1':
   import webbrowser
   timer=threading.Timer(1.2,lambda:webbrowser.open(f'http://{HOST}:{PORT}/'))
   timer.daemon=True;timer.start()
  try:http.serve_forever()
  except KeyboardInterrupt:print('\nStopped. Your entries are saved in',DATA)
