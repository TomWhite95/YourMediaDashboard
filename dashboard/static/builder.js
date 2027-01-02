/* Guide builder mode: save in the game, then say what happened. Opened from the overlay, or in a browser next to the game. */
'use strict';
(()=>{
 const B=JSON.parse(document.getElementById('builder-data').textContent),root=document.getElementById('builder'),$=s=>root.querySelector(s);
 let s=null,busy=false,last='',error='',more=false,timer=0,flash='',flashTimer=0,about=0,pin=null,cover=true,adding=false,own='',counting=null,typed=new Map(),freshStat={name:'',value:''},picked=new Map(),fix=null;
 // The list of everything in the game: its names, what's typed in the boxes, and what's folded open.
 let names=[],namesAt=0,looking='',listText='',designText='',adding2=false,adding3=false,making=false,styles=null,style={type:'',voice:'',online:false},reveal=false,openKinds=new Set(),replace=false,copied='',adding4=false,folded=false,openGroups=new Set(['number']),allOf=new Set(),doneOf=new Set(),mine=null,editing=false,runMenu=false,linking=false,linkText='',peek=null,openChoice=new Set(['likely']);
 // The G bar keeps the last score a page gave it. Without one from here it would go on showing the game before this one. It gets an
 // address of its own, so the guide made later starts afresh. The overlay listens in on publish; in a browser it does nothing.
 const came=/^\/walkthrough\//.test(location.pathname)||history.state?.guide===true;let told='';
 if(/^\/walkthrough\//.test(location.pathname))history.replaceState({guide:true},'','/builder/'+B.id);
 window.MediaDashboardGamerscore={publish(){}};
 function bar(){
  const all=(s?.levels||[]).flatMap(l=>l.names),done=all.filter(x=>x.done).length,n=s?.told||0;
  const say=!s?'Guide builder':s.packed&&!s.fresh?'Your pack is ready':s.stage==='ready'?'Ready for your AI':s.stage==='stop'?'This save can’t be read':n?`${n} ${n===1?'report':'reports'} so far`:s.last?'Listening':'Waiting for a save';
  const now=[done,all.length,say].join();if(now===told)return;told=now;
  // say goes along with the objectives as well, because that's what the bar looks at to see if something changed
  window.MediaDashboardGamerscore.publish({game:B.title,earned:done,total:Math.max(1,all.length),objectives:{...(all.length?{completed:done,total:all.length}:{}),say},achievements:[{id:'say',title:say,earnedAt:null}]});
 }
 const make=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
 const add=(to,...kids)=>{to.append(...kids.filter(Boolean));return to};
 async function call(body){
  const r=await fetch('/api/builder/'+B.id,body?{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':B.csrf},body:JSON.stringify(body)}:{credentials:'same-origin'});
  const d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||'The dashboard didn’t answer. Try again.');return d;
 }
 const ago=n=>n<5?'just now':n<60?`${n} seconds ago`:n<3600?`${Math.round(n/60)} ${Math.round(n/60)===1?'minute':'minutes'} ago`:'earlier';
 const button=(text,go,cls='button-outline')=>{const b=make('button','button '+cls,text);b.type='button';b.onclick=go;return b};
 async function act(body,after){
  if(busy)return;busy=true;error='';try{s=await call(body);loadNames();if(after)after()}catch(e){error=e.message}busy=false;draw(true);
 }
 const SORTS=[['mission','Finished a mission'],['objective','Completed an objective'],['found','Found a collectible']];
 // The small panel over a game: only the question. The overlay makes its window small for this address.
 const panel=/[?&]panel\b/.test(location.search);let shut=0,showGone=false;if(panel)document.body.classList.add('b-panel');
 // Tells the overlay to go back to the game. It listens for this address, and nothing else happens in a browser.
 const close=()=>{location.hash='done';setTimeout(()=>history.replaceState(history.state,'',location.pathname+location.search),400)};
 // What was picked stays while the page looks for new saves, and until it's sent.
 function send(nothing){
  const things=nothing?[{kind:'nothing'}]:[...picked.values()].map(x=>({kind:x.kind,what:x.what,detail:x.detail.trim(),many:x.many,...(x.fact?{fact:x.fact}:{})}));
  if(!things.length){error='Pick at least one thing first.';draw(true);return}
  // What you say belongs to the save you opened this for, also when a newer one came in while you were typing.
  const save=about||pin?.n||s.last?.n;act({do:'happened',things,...(save?{save}:{}),...(!about&&!pin?.old&&s.skipped&&cover?{covers:true}:{})},()=>{picked.clear();about=0;pin=null;cover=true;adding=false;looking='';tell(nothing?'✓ Noted: nothing happened':`✓ Got it: ${things.length} ${things.length===1?'thing':'things'}`);if(panel){clearTimeout(shut);shut=setTimeout(()=>{if(!picked.size&&!s.last?.new)close()},900)}});
 }
 function tell(text){flash=text;clearTimeout(flashTimer);flashTimer=setTimeout(()=>{flash='';draw(true)},6000)}
 // The one line that says what to do now.
 // Something picked keeps the save it was picked for. old: a newer one has come in since.
 function pinned(){if(!picked.size){pin=null;return}if(!s.last)return;if(!pin)pin={n:s.last.n,at:s.last.at,fresh:s.last.new};pin.old=pin.n!==s.last.n}
 const newOne=()=>pin?pin.fresh:s.last?.new;
 function now(){
  if(!s.found)return ['find','Play, and let the game save','I’ll find its save by myself. If you can’t save, going back to the main menu often does it.'];
  if(!s.last)return ['save','Waiting for the first save','I’m watching its saves folder.'];
  if(!s.last.say)return ['save','Listening','I start from the save I found. Play on, and I’ll ask what happened when the game saves.'];
  if(pin?.old)return ['new',`What happened up to ${clock(pin.at)}?`,'The game has saved again since. I’ll ask about that one next.'];
  if(newOne())return ['new','Saved. What happened?',`Everything you did up to ${clock(s.last.at)}`+(s.sinceAt?`, since ${s.skipped&&cover?'the last time you told me, at':'the save at'} ${clock(s.skipped&&!cover?s.story[1]?.at||s.sinceAt:s.sinceAt)}.`:'.')];
  if(chk().run.waits)return ['save','OK, a new game','I’ll start from your next save. The one from before doesn’t count.'];
  if(s.last.calm)return ['save','Saved. Nothing to ask','I know everything that changed in it. If you did something else as well, tick it below.'];
  if(s.last.again)return ['save','Your save went back','I keep what I’ve learnt, and go on from here. Play on, and tell me what you did after the next save.'];
  return ['save','No new save yet',`Play on. When the game saves, I ask what happened. What you add now goes with your last save, at ${clock(s.last.at)}.`];
 }
 // What moved, and what it means when something filled up again.
 function moves(){
  if(about||pin?.old||!newOne())return [];const out=[],l=s.skipped&&cover?s.movedAll:s.moved;
  if(l.length)out.push(add(make('p','b-moved'),make('b','','What moved: '),document.createTextNode(l.join(', '))));
  if(s.refill){const p=make('p','b-moved'),b=make('button','subtle-link','Game over');b.type='button';b.id='b-over';b.onclick=()=>{picked.set('own-game over',{kind:'other',what:'Game over',detail:'',many:1});draw(true)};add(p,document.createTextNode(`“${s.refill[0]}” went from ${s.refill[1]} back up to ${s.refill[2]}. Was that a `),b,document.createTextNode('?'));out.push(p)}
  if(s.skipped){const l=make('label','tick b-cover'),c=make('input');c.type='checkbox';c.id='b-cover';c.checked=cover;c.onchange=()=>{cover=c.checked;for(const x of picked.values())if(x.auto)x.many=1;draw(true)};add(l,c,make('span','',`This covers the ${s.skipped===1?'save':s.skipped+' saves'} I skipped too`));out.push(l)}
  return out;
 }
 const known=k=>about||pin?.old||!newOne()?null:(s.skipped&&cover?s.expectAll:s.expect)[k]||null;

 // Is it time to give it to the AI? One answer, always at the top.
 const PROOF=[['objective','Objectives'],['mission','Missions'],['found','Collectables']];
 function prepare(main){return button('Prepare the pack for my AI',()=>{try{localStorage.setItem('make-builder',String(B.id))}catch{}location.href='/#make'},main?'button-primary':'button-outline')}
 function elsewhere(){const p=make('p','b-hint','To prepare the pack, open your dashboard in a browser on the PC the game is on: '),a=make('a','subtle-link',B.local.replace(/^http:\/\//,''));a.href=B.local;a.target='_blank';a.rel='noopener';p.append(a);return p}
 function verdict(){
  const p=make('section','panel b-stage '+s.stage),live=make('div','b-verdict');live.setAttribute('role','status');const sent=s.packed&&!s.fresh&&s.stage!=='stop',dot=make('i');dot.setAttribute('aria-hidden','true');
  add(live,dot,add(make('div'),make('h2','',sent?'Your pack is made. Give it to your AI':s.head),make('p','',sent?'You only need another one after you’ve reported something new.':s.next)));p.append(live);
  if(s.fresh)p.append(make('p','b-hint',`You’ve reported ${s.fresh} ${s.fresh===1?'thing':'things'} since your last pack. Make a new one if your guide misses something.`));
  if(s.told&&s.stage!=='stop'&&PROOF.some(([k])=>s.proof[k]!=='no')){const u=make('ul','b-proof');u.setAttribute('aria-label','What I have proof of');for(const [k,label] of PROOF.filter(([k])=>s.proof[k]!=='no')){const v=s.proof[k];u.append(add(make('li',v),make('b','',label),document.createTextNode(v==='yes'?' ✓':v==='tried'?': reported, but not found in the save':': none yet')))}p.append(u)}
  if(s.stage==='ready'||s.stage==='can'||sent)p.append(B.here?add(make('div','b-row'),prepare(s.stage==='ready'&&!sent)):elsewhere());
  return p;
 }
 const clock=at=>new Date(at).toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'}),nice=n=>n.replace(/\.[^.]{1,8}$/,'');
 // Always in sight: which save this is about.
 // The numbers the game shows on its own screen. counting: the save they're for, which stays the same while you type.
 const openStats=()=>{counting={n:s.last.n,at:s.last.at};draw(true);requestAnimationFrame(()=>(root.querySelector('.b-stat input')||document.getElementById('b-stat-name'))?.focus())};
 function shutStats(){counting=null;typed.clear();freshStat={name:'',value:''};error='';draw(true)}
 function saveStats(){
  const values=[...typed].filter(([,v])=>v.trim()).map(([name,value])=>({name,value:value.trim()}));if(freshStat.name.trim()||freshStat.value.trim())values.push({name:freshStat.name,value:freshStat.value});
  if(!values.length){error='Fill in at least one number.';draw(true);return}
  act({do:'stats',values,save:counting.n},()=>{counting=null;typed.clear();freshStat={name:'',value:''};const n=s.stats.filter(x=>x.v==='found').length;tell(`✓ Got it: ${values.length} ${values.length===1?'number':'numbers'}. ${n?`${n} found so far.`:'I’m narrowing it down.'}`)});
 }
 function another(){const n=freshStat.name.trim(),v=freshStat.value.trim();if(!n||!v){error='Give it a name and a number first.';draw(true);return}typed.set(n,v);freshStat={name:'',value:''};error='';draw(true);document.getElementById('b-stat-name')?.focus()}
 function statBox(){
  const g=make('form','b-stats'),field=(id,label,value,hint,go,num)=>{const i=make('input');i.id=id;i.value=value;i.placeholder=hint;i.maxLength=num?24:60;i.autocomplete='off';if(num)i.inputMode='decimal';i.setAttribute('aria-label',label);i.oninput=()=>go(i.value);return i};
  g.onsubmit=e=>{e.preventDefault();saveStats()};
  g.append(make('p','b-hint',`Type what the game shows, right after it saved${s.last?` (${clock(counting.at)})`:''}. Leave out what you can’t see now.`));
  const names=[...s.stats.map(x=>x.name),...[...typed.keys()].filter(k=>!s.stats.some(x=>x.name===k))];
  names.forEach((name,k)=>{const x=s.stats.find(y=>y.name===name),row=make('label','b-stat');add(row,add(make('span'),document.createTextNode(name),x?make('small','b-kept '+({found:'yes',likely:'yes',no:'no'}[x.v]||'maybe'),x.short):null),field('b-stat-'+k,name,typed.get(name)||'',x?'was '+x.last:'',v=>typed.set(name,v),true));g.append(row)});
  const n=make('div','b-stat b-stat-new'),more=make('button','button button-outline','Add another');more.type='button';more.id='b-stat-more';more.onclick=another;add(n,field('b-stat-name','What the number is',freshStat.name,'New one, such as Cars stolen',v=>{freshStat.name=v}),field('b-stat-value','The number',freshStat.value,'143',v=>{freshStat.value=v},true));
  const ok=make('button','button button-primary','Save the numbers');ok.type='submit';add(g,n,add(make('div','b-row'),ok,more,button('Never mind',shutStats)));return g;
 }
 function statList(){
  const u=make('ul');for(const x of s.stats){
   const li=make('li'),t=make('div'),b=make('button','subtle-link','Remove');b.type='button';b.id='b-stat-out-'+x.name.replace(/[^\w]+/g,'-');b.setAttribute('aria-label','Remove: '+x.name);b.onclick=()=>act({do:'stat-out',name:x.name});
   add(t,make('b','',`${x.name}: ${x.now!=null?x.now:x.last}`),make('span','b-kept '+({found:'yes',likely:'yes',no:'no'}[x.v]||'maybe'),(x.v==='found'?'✓ ':'')+x.say+(x.where?`, as “${x.where}”`:'')+'.'));
   if(x.odd){const p=make('span','b-off',`Was ${x.odd.v} right? Without it, I can find it. `),o=make('button','subtle-link',`Take ${x.odd.v} out`);o.type='button';o.onclick=()=>act({do:'stat-out',name:x.name,n:x.odd.n});p.append(o);t.append(p)}
   add(li,t,b);u.append(li)}return u;
 }
 function statPanel(){
  if(!s.found||!s.last)return null;const p=make('section','panel b-track b-numbers');add(p,make('h2','','Numbers the game shows'));
  if(counting)p.append(statBox());else{
   if(!s.stats.length)p.append(make('p','b-hint','Does the game have a page with stats, such as cars stolen or races won? Type them in after a save, and I look for where the save keeps them. Two or three times is mostly enough.'));else p.append(statList());
   const b=button('Update stats',openStats);b.id='b-stat-open';p.append(add(make('div','b-row'),b))}
  return p;
 }
 // ---- the catalogue: everything in the game, looked up by an AI or typed by hand
 const plainText=t=>String(t||'').normalize('NFD').toLowerCase().replace(/[^\p{L}\p{N} ]+/gu,' ').replace(/ +/g,' ').trim();
 async function loadNames(){if(!s?.list){names=[];namesAt=0;return}if(namesAt===s.list.at)return;namesAt=s.list.at;try{names=(await text('names')).names.map(x=>({id:x[0],name:x[1],safe:x[2],kind:x[3],total:x[4],group:x[5],own:x[6],a:plainText(x[1]),b:plainText(x[2])}));draw(true)}catch{namesAt=0}}
 async function text(part){const r=await fetch(`/api/builder/${B.id}/${part}`,{credentials:'same-origin'}),d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.error||'The dashboard didn’t answer. Try again.');return d}
 async function copy(part,id,name){
  if(busy)return;error='';try{const t=(await text(part)).text;
   if(name){const a=make('a');a.href=URL.createObjectURL(new Blob([t],{type:'text/plain'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)}
   else try{await navigator.clipboard.writeText(t)}catch{const box=document.createElement('textarea');box.value=t;document.body.append(box);box.select();document.execCommand('copy');box.remove()}
   copied=id;setTimeout(()=>{if(copied===id){copied='';draw(true)}},3500)}catch(e){error=e.message}draw(true)}
 // ---- the checklist: the catalogue itself. Ticks for what you do once, counters for what there's more of.
 const WORD={story:'Mission',side:'Side mission',challenge:'Challenge',collect:'Collectible',build:'Upgrade',online:'Online',number:'Counted'};
 const GROUPS=[['number','Counters'],['story','Main story'],['side','Side missions'],['challenge','Challenges'],['collect','Collectibles'],['build','Upgrades'],['online','Online']];
 const chk=()=>s.tick||{run:{how:''},done:{},hints:[],hintsAll:[],cut:''},doneNow=x=>{const p=chk().done[x.id];return !!p&&x.kind!=='number'&&!!(p.n||p.b||p.s)};
 const typedFor=x=>{const q=plainText(looking);if(q.length<2)return false;return q.split(' ').every(w=>x.a.includes(w))},safeFor=x=>x.b&&plainText(looking).split(' ').every(w=>x.b.includes(w));
 const nameOf=x=>!x.safe||reveal||doneNow(x)||picked.has('f-'+x.id)||typedFor(x)?x.name:x.safe;
 function pick(x,n){
  const k=x.kind,key='f-'+x.id;if(!n){picked.delete(key);return}
  picked.set(key,{fact:x.id,name:x.name.slice(0,150),counts:k==='number',kind:k==='story'?'mission':k==='collect'?'found':'other',what:k==='number'?x.name.slice(0,60):['side','challenge','build','online'].includes(k)?WORD[k]:'',detail:k==='number'?'':x.name.slice(0,150),many:k==='number'?Math.min(999,n):1});
  if(!newOne()&&!about)adding=true;   // without a new save it goes with the last one, and says so
 }
 const idOf=x=>x.id.replace(/[^\w]+/g,'-');
 function counterRow(x,why){
  const row=make('div','b-item b-counter'+(picked.has('f-'+x.id)?' on':'')),p=chk().done[x.id]||{},n=picked.get('f-'+x.id)?.many||0,t=make('div','b-item-name'),so=p.now!=null?p.now:p.n||0;t.append(make('span','',x.name));
  t.append(make('small','',why?why:(so||x.total?`${so.toLocaleString()}${x.total?` of ${x.total.toLocaleString()}`:''}${p.now!=null?', says your save':' so far'}`:'None yet')));row.append(t);
  if(editing)return add(row,cutter(x));
  if(p.now!=null)return add(row,make('span','b-kept yes','✓ Counts itself'));   // nothing to do, so no buttons
  const step=(sign,d,label)=>{const b=make('button','b-step',sign);b.type='button';b.id='b-c'+(d>0?'m':'l')+'-'+idOf(x);b.setAttribute('aria-label',label+': '+x.name);b.disabled=d<0&&!n;b.onclick=()=>{pick(x,Math.max(0,(picked.get('f-'+x.id)?.many||0)+d));draw(true)};return b},i=make('input','b-many');
  i.id='b-cn-'+idOf(x);i.inputMode='numeric';i.maxLength=3;i.value=n;i.setAttribute('aria-label','How many this time: '+x.name);i.onfocus=()=>i.select();i.oninput=()=>{const v=parseInt(i.value,10);pick(x,v>0?v:0);row.classList.toggle('on',v>0);sendSay()};i.onblur=()=>{i.value=picked.get('f-'+x.id)?.many||0};
  return add(row,add(make('div','b-item-end'),step('−',-1,'One fewer'),i,step('+',1,'One more')));
 }
 function tickRow(x,why){
  const p=chk().done[x.id]||{},is=doneNow(x),on=picked.has('f-'+x.id),row=make('label','b-item b-tick'+(is||on?' on':'')),c=make('input'),t=make('span','b-item-name');c.type='checkbox';c.id='b-t-'+idOf(x);c.checked=is||on;
  t.append(make('span','',nameOf(x)));const small=why||(is?p.n?'':p.b?'Done before':'Your save says so':x.group&&x.group!==WORD[x.kind]?x.group:'');if(small)t.append(make('small','',small));
  if(editing){const e=make('div','b-item');return add(e,t,cutter(x))}
  if(is&&!p.n&&!p.b)c.disabled=true;
  c.onchange=()=>{if(chk().run.setup)act({do:'before',ids:[x.id],on:c.checked});else if(is){if(p.n)act({do:'undo',n:p.r});else act({do:'before',ids:[x.id],on:false})}else{pick(x,c.checked?1:0);draw(true)}};
  add(row,c,t);if(!chk().run.setup||x.kind!=='story'||is)return row;
  const all=names.filter(y=>y.kind==='story'),upto=all.slice(0,all.indexOf(x)+1).filter(y=>!doneNow(y)).map(y=>y.id);if(upto.length<2)return row;
  const w=make('div','b-item-two'),b=make('button','subtle-link','and all before it');b.type='button';b.id='b-u-'+idOf(x);b.setAttribute('aria-label',nameOf(x)+' and all before it');b.onclick=()=>act({do:'before',ids:upto,on:true});return add(w,row,b);
 }
 const cutter=x=>{const b=make('button','b-drop','×');b.type='button';b.id='b-cut-'+idOf(x);b.setAttribute('aria-label','Take out of the list: '+nameOf(x));b.onclick=()=>act({do:'list-cut',id:x.id});return b};
 const rowFor=(x,why)=>x.kind==='number'?counterRow(x,why):tickRow(x,why);
 function sendSay(){const b=document.getElementById('b-all'),n=picked.size;if(b)b.textContent=n?`That’s everything (${n})`:'That’s everything'}
 // Where you are: a new game, or one you were in already.
 function runLine(){
  const r=chk().run,w=make('div','b-run');
  if(r.ask&&r.jump){add(w,make('b','',`Your save jumped ahead by ${r.jump} things at once. Is it another save?`),make('p','','If it’s another slot, I don’t count any of it as something you just did.'),add(make('div','b-row'),button('Another save',()=>act({do:'again',what:'older'})),button('No, I did all that',()=>act({do:'again',what:'new'}))));w.classList.add('ask');return w}
  if(r.ask){add(w,make('b','','Your save went back. Is this a new game, or did you load an older save?'),add(make('div','b-row'),button('New game',()=>act({do:'again',what:'new'})),button('An older save',()=>act({do:'again',what:'older'}))));w.classList.add('ask');return w}
  if(r.setup){add(w,make('b','','What had you done already?'),make('p','','Tick it below. It’s kept apart, so it never gets mixed up with what you do now. Counters can wait: use Update stats for those.'),add(make('div','b-row'),(()=>{const b=button('That’s it',()=>act({do:'before-done'}),'button-primary');b.id='b-setup-done';return b})()));w.classList.add('ask');return w}
  if(!r.how||runMenu){
   const a=button('New game',()=>act({do:'run',how:'new'},()=>{runMenu=false})),b=button('Carrying on',()=>act({do:'run',how:'on'},()=>{runMenu=false;openGroups.add('story')}));a.id='b-run-new';b.id='b-run-on';
   add(w,make('b','',r.how?'Where are you now?':'Where are you starting from?'),make('p','',r.how?'A new game starts the checklist again. What I’ve learnt stays.':'With a new game nothing is done yet. If you’re carrying on, you tick what you’d done already.'),add(make('div','b-row'),a,b,r.how?button('Never mind',()=>{runMenu=false;draw(true)}):null));w.classList.add('ask');return w}
  const n=names.filter(doneNow).length,b=make('button','subtle-link','Change');b.type='button';b.id='b-run';b.onclick=()=>{runMenu=true;draw(true)};
  return add(w,make('span','',`${r.how==='new'?'New game':'Carrying on'}, since ${when(r.at)}. ${n} of ${names.filter(x=>x.kind!=='number').length} done.`),b);
 }
 const when=at=>new Date(at).toDateString()===new Date().toDateString()?clock(at):new Date(at).toLocaleDateString(undefined,{day:'numeric',month:'short'})+', '+clock(at);
 function checklist(){
  pinned();const g=make('div','b-checklist'),setup=chk().run.setup,can=!setup&&s.last?.say;g.append(runLine());
  if(!names.length)return add(g,make('p','b-hint','Loading your list…'));
  const by=new Map(names.map(x=>[x.id,x])),hinted=new Set();
  if(can&&!about&&!pin?.old&&chk().self?.length)g.append(add(make('p','b-selfsaid'),make('b','','✓ Noted by itself: '),document.createTextNode(chk().self.map(x=>x.count?`${x.name} +${x.n.toLocaleString()}`:x.name).join(', ')+'.')));
  if(can&&newOne()&&!about&&!pin?.old){
   const l=(s.skipped&&cover?chk().hintsAll:chk().hints).filter(h=>by.has(h.id));
   if(l.length){
    const w=make('div','b-hinted');w.setAttribute('role','group');w.setAttribute('aria-label','Your save points at these');w.append(make('h3','','Your save points at these. Right?'));
    for(const h of l){hinted.add(h.id);const x=by.get(h.id),on=picked.has('f-'+x.id),row=make('div','b-item'+(on?' on':'')),t=make('div','b-item-name'),yes=make('button','button '+(on?'button-primary':'button-outline'),on?'✓ Yes':'Yes');yes.type='button';yes.id='b-y-'+idOf(x);yes.setAttribute('aria-pressed',String(on));
     yes.onclick=()=>{pick(x,on?0:h.n);draw(true)};add(t,make('span','',(h.sure||!x.safe||on||reveal?x.name:x.safe)+(x.kind==='number'?`: ${on?picked.get('f-'+x.id).many:h.n}`:'')),make('small','',h.say));yes.setAttribute('aria-label','Yes: '+t.firstChild.textContent);w.append(add(row,t,yes))}
    const left=l.filter(h=>!picked.has('f-'+h.id));if(left.length>1){const b=button(`Yes to all ${left.length}`,()=>{for(const h of left)pick(by.get(h.id),h.n);draw(true)});b.id='b-y-all';w.append(add(make('div','b-row'),b))}g.append(w)}
  }
  const i=make('input','b-seek');i.id='b-find';i.type='search';i.autocomplete='off';i.maxLength=80;i.value=looking;i.placeholder='Find it: rat, vase…';i.setAttribute('aria-label','Find something in the list');g.append(i);
  const lists=make('div','b-groups');g.append(lists);
  const fill=()=>{
   lists.replaceChildren();const usable=x=>can||setup&&x.kind!=='number'||editing;
   if(plainText(looking).length>1){
    const l=names.filter(x=>(typedFor(x)||safeFor(x))&&usable(x)).slice(0,30);if(l.length)for(const x of l)lists.append(rowFor(x));else lists.append(make('p','b-hint','That’s not in your list. You can add it below.'));return}
   for(const [kind,label] of GROUPS){
    const all=names.filter(x=>x.kind===kind);if(!all.length||setup&&kind==='number')continue;
    const todo=kind==='number'?all:all.filter(x=>!doneNow(x)),fin=kind==='number'?[]:all.filter(doneNow),d=make('details','b-group'),sum=make('summary');d.id='b-g-'+kind;d.open=openGroups.has(kind)||openGroups.has('+'+kind);d.ontoggle=()=>{if(d.open)openGroups.add(kind);else{openGroups.delete(kind);openGroups.delete('+'+kind)}};
    const here=all.filter(x=>picked.has('f-'+x.id)).length;add(sum,make('span','',label),make('small','',(kind==='number'?`${all.length}`:`${fin.length} of ${all.length} done`)+(here?`, ${here} now`:'')));d.append(sum);
    if(!usable({kind}))d.append(make('p','b-hint','You can tick these after the next save.'));
    else{const most=allOf.has(kind)?1e9:12;for(const x of todo.slice(0,most))d.append(rowFor(x));if(todo.length>most){const b=make('button','subtle-link',`Show all ${todo.length}`);b.type='button';b.id='b-more-'+kind;b.onclick=()=>{allOf.add(kind);draw(true)};d.append(b)}}
    if(fin.length){const b=make('button','subtle-link',doneOf.has(kind)?'Hide what’s done':`Show what’s done (${fin.length})`);b.type='button';b.id='b-fin-'+kind;b.setAttribute('aria-expanded',String(doneOf.has(kind)));b.onclick=()=>{if(!doneOf.delete(kind))doneOf.add(kind);draw(true)};d.append(b);if(doneOf.has(kind))for(const x of fin)d.append(tickRow(x))}
    lists.append(d)}
  };
  i.oninput=()=>{looking=i.value;fill()};i.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();const b=lists.querySelector('.b-step:last-of-type:not(:disabled),input[type=checkbox]:not(:checked)');if(b&&plainText(looking).length>1){looking='';b.click();document.getElementById('b-find')?.focus()}}};fill();
  const foot=make('div','b-ends b-left'),link=(t,id,go)=>{const b=make('button','subtle-link',t);b.type='button';b.id=id;b.onclick=go;return b};
  if(names.some(x=>x.safe)){const l=make('label','tick b-reveal'),c=make('input');c.type='checkbox';c.id='b-reveal';c.checked=reveal;c.onchange=()=>{reveal=c.checked;draw(true)};g.append(add(l,c,make('span','','Show the names of what I haven’t done')))}
  if(mine)g.append(ownForm());else{const used=s.repeat.filter(x=>!Object.values(WORD).some(w=>plainText(w)===plainText(x.what))&&!names.some(y=>plainText(y.name)===plainText(x.what))).slice(0,5);if(used.length&&!setup){const w=make('div','b-used');w.append(make('span','b-hint','Your own words from before, as counters: '));for(const x of used){const b=make('button','button button-outline','+ '+x.what);b.type='button';b.id='b-w-'+x.what.replace(/[^\w]+/g,'-');b.setAttribute('aria-label',`Add ${x.what} as a counter`);b.onclick=()=>act({do:'list-add',name:x.what,kind:'number'},()=>openGroups.add('number'));w.append(b)}g.append(w)}
   const b=button('Add something myself',()=>{mine={name:looking,kind:'number',under:'side',total:''};looking='';draw(true);document.getElementById('b-mine-name')?.focus()});b.id='b-mine';g.append(add(make('div','b-row'),b))}
  add(foot,link(editing?'Done':'Take things out','b-edit',()=>{editing=!editing;draw(true)}),chk().cut?link('Put back: '+chk().cut,'b-uncut',()=>act({do:'list-back'})):null);g.append(foot);
  if(can&&(newOne()||about||picked.size||adding)){const go=button('That’s everything',()=>send(),'button-primary');go.id='b-all';g.append(add(make('div','b-row b-send'),go,button('Nothing happened',()=>send(true))));if(picked.size)go.textContent=`That’s everything (${picked.size})`}
  return g;
 }
 // Something the list hasn't got: a counter, or a thing to tick once.
 function ownForm(){
  const f=make('form','b-mine'),n=make('input'),t=make('input'),u=make('select');n.id='b-mine-name';n.maxLength=120;n.autocomplete='off';n.value=mine.name;n.placeholder='Such as Rats killed';n.oninput=()=>{mine.name=n.value};
  const way=(v,label)=>{const l=make('label','tick'),c=make('input');c.type='radio';c.name='b-mine-kind';c.id='b-mine-'+v;c.checked=(mine.kind==='number')===(v==='count');c.onchange=()=>{mine.kind=v==='count'?'number':mine.under;draw(true)};return add(l,c,make('span','',label))};
  add(f,make('h3','','Add something myself'),add(make('label','b-choose','What is it?'),n),add(make('div','b-kinds2'),way('count','A counter, for something you do more than once'),way('once','A tick, for something you do once')));
  if(mine.kind==='number'){t.id='b-mine-total';t.inputMode='numeric';t.maxLength=6;t.value=mine.total;t.oninput=()=>{mine.total=t.value};f.append(add(make('label','b-choose','How many are there in all? Leave it empty if there’s no end to it.'),t))}
  else{u.id='b-mine-under';for(const [k,label] of GROUPS)if(k!=='number'){const o=make('option','',label);o.value=k;o.selected=k===mine.under;u.append(o)}u.onchange=()=>{mine.under=mine.kind=u.value};f.append(add(make('label','b-choose','Where does it go?'),u))}
  const ok=make('button','button button-primary','Add it');ok.type='submit';ok.id='b-mine-go';f.append(add(make('div','b-row'),ok,button('Never mind',()=>{mine=null;error='';draw(true)})));if(error)f.append(make('p','field-error',error));
  f.onsubmit=e=>{e.preventDefault();const k=mine.kind;act({do:'list-add',name:mine.name,kind:k,...(k==='number'?{total:mine.total}:{})},()=>{mine=null;openGroups.add(k)})};return f;
 }
 // A box to paste in, or to drop a file on.
 function pasteBox(id,label,hint,value,go){
  const w=make('div','b-paste'),l=make('label','',label),t=make('textarea'),f=make('input'),b=make('div','b-drophint');l.htmlFor=id;t.id=id;t.rows=5;t.value=value();t.placeholder=hint;t.spellcheck=false;t.oninput=()=>go(t.value);
  const read=file=>{if(!file)return;if(file.size>3<<20){error='That file is too big. Up to 3 MB fits.';draw(true);return}file.text().then(x=>{go(x);t.value=x;error='';draw(true)}).catch(()=>{error='That file can’t be read.';draw(true)})};
  f.type='file';f.accept='.txt,.md,.json,.csv,.text';f.id=id+'-file';f.className='b-file';f.onchange=()=>read(f.files[0]);const pick=make('label','subtle-link','choose a file');pick.htmlFor=f.id;pick.tabIndex=0;pick.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();f.click()}};add(b,document.createTextNode('Or drop a file here, or '),pick,document.createTextNode('.'));
  for(const k of ['dragenter','dragover'])w.addEventListener(k,e=>{e.preventDefault();w.classList.add('over')});for(const k of ['dragleave','drop'])w.addEventListener(k,e=>{e.preventDefault();w.classList.remove('over')});w.addEventListener('drop',e=>read(e.dataTransfer?.files?.[0]));
  return add(w,l,t,f,b);
 }
 const copyButton=(label,part,id,main)=>{const b=button(copied===id?'✓ Copied':label,()=>copy(part,id),main?'button-primary':'button-outline');b.id='b-copy-'+id;return b};
 const heading2=(n,t)=>{const h=make('h2','');add(h,make('span','b-num2',String(n)),document.createTextNode(t));return h};
 function locked(){
  const p=make('section','panel b-check no');p.id='b-check';add(p,make('h2','',s.check.say),make('p','',s.check.why));const u=make('ul','b-ways');
  add(u,add(make('li'),make('b','','Let Steam tick it. '),document.createTextNode('If the game has Steam achievements, make a guide with those. They don’t need your save.')),add(make('li'),make('b','','Tick it yourself. '),document.createTextNode('A guide works fine by hand.')),add(make('li'),make('b','','Have your AI look at the save. '),document.createTextNode('Sometimes it’s only lightly scrambled. Give your AI the save with this message, and tell whoever looks after your dashboard what it says.')));
  add(p,u,add(make('div','b-row'),copyButton('Copy the message for my AI','locked','locked',true),button('Make another kind of guide',()=>{location.href='/#make'})));if(error)p.append(make('p','field-error',error));return p;
 }
 // Before anything else: can it be read, and with or without a list?
 function first(){
  const p=make('section','panel b-check '+s.check.v);p.id='b-check';add(p,add(make('p','b-verdict2'),make('b','',(s.check.v==='yes'?'✓ ':'')+s.check.say+'. '),document.createTextNode(s.check.why)));
  add(p,make('h2','','How do you want to do it?'));const g=make('div','b-ways2'),way=(id,t,d,go)=>{const b=make('button','b-way');b.type='button';b.id=id;add(b,make('b','',t),make('span','',d));b.onclick=go;return b};
  add(g,way('b-way-list','Add a catalogue','A list of everything in the game, from your AI or your own. Then I know what there is, and can work out what you haven’t done yet.',()=>act({do:'way',way:'list'})),way('b-way-play','Just play','You say what happened after each save, in your own words. You can add a catalogue later.',()=>act({do:'way',way:'play'})));p.append(g,make('p','b-hint','You play and report the same way in both. Start your AI on the catalogue now if you like, and play on: what you’ve said already is matched when the list goes in.'));return p;
 }
 // What an AI gets out of the save, for whoever wants to see it first
 function keptBox(){
  if(!s.kept)return null;const d=make('details','b-peek'),t=make('pre');d.id='b-peek';d.open=peek!==null;d.append(make('summary','',`It also gets ${s.kept===1?'one name':`the ${s.kept} names`} your save uses, with their numbers. See what goes along`));t.textContent=peek||'Loading…';t.tabIndex=0;d.append(t);
  d.ontoggle=async()=>{if(!d.open){peek=null;return}if(peek===null){peek='';try{const r=await fetch(`/api/builder/${B.id}/kept`,{credentials:'same-origin'});peek=(await r.json()).text||'Nothing.'}catch{peek='That didn’t work.'}t.textContent=peek}};return d;
 }
 function listPanel(){
  const p=make('section','panel b-listing');p.id='b-listing';const l=s.list;
  if(!l||adding2){
   add(p,make('h2','',l?'Add to your catalogue':'Your catalogue'),make('p','',l?'Paste the rest, or more of your own. What’s there already stays.':'Everything there is in the game, one thing on each line. It has no style and no achievements yet, and it never ticks anything by itself.'));
   add(p,add(make('div','b-row'),copyButton(l?'Copy “go on” for my AI':'Copy the question for my AI',l?'rest':'ask','ask',true),l||!s.knows?null:button(`Use the ${s.knows} things your dashboard knows`,()=>act({do:'list-map'},()=>{adding2=false}))));
   if(!l){const k=keptBox();if(k)p.append(k);else if(s.last)p.append(make('p','b-hint','Your save has no names in it that an AI could go by, so it only gets the question.'))}
   if(!l)p.append(make('p','b-hint','Or look it up yourself. Type or paste one thing on each line, with a heading above each kind, such as Main story, Side missions or Collectibles. “Pigeons (50)” is fifty of them.'));
   p.append(pasteBox('b-list-text','Paste it here','story/the-slaver | The Slaver | Story mission 6 | story | Act 1',()=>listText,v=>{listText=v}));
   const go=button(l?'Add this':'Read my list',()=>act({do:'list',text:listText,...(l?{more:true}:{})},()=>{listText='';adding2=false;tell('✓ Got your catalogue: '+s.list.sum.map(x=>x.say).join(', '))}),'button-primary');go.id='b-list-go';add(p,add(make('div','b-row'),go,button('Never mind',()=>{if(l){adding2=false;listText='';error='';draw(true)}else act({do:'way',way:'play'},()=>{listText=''})})));
  }else{
   add(p,make('h2','','Your catalogue'),make('p','b-sum',l.sum.map(x=>x.say).join(', ')));
   if(!l.done){const w=make('div','b-cut');add(w,make('b','',l.missing.length?'It looks cut off.':'It may be cut off.'),make('span','',l.missing.length?` Your AI said there was more: ${l.missing.join(', ')}.`:' It doesn’t end with END.'));add(p,w,add(make('div','b-row'),copyButton('Copy “go on” for my AI','rest','rest',true),button('Paste the rest',()=>{adding2=true;draw(true);document.getElementById('b-list-text')?.focus()}),button('It’s complete',()=>act({do:'list-done'}))))}
   else{const r=make('div','b-ends b-left'),link=(t,id,go)=>{const b=make('button','subtle-link',t);b.type='button';b.id=id;b.onclick=go;return b};add(r,link('Add to it','b-list-more',()=>{adding2=true;draw(true);document.getElementById('b-list-text')?.focus()}),link('Take it out','b-list-out',()=>{if(confirm('Take your catalogue out? What you reported stays.'))act({do:'list-out'})}));p.append(r);
    if(s.kept){if(!linking){const z=make('p','b-hint b-done');add(z,document.createTextNode(s.linked?`${s.linked} of them are linked to a name in your save by your AI. `:'Your AI can work out which of these your save keeps, so you have to say less. '),link(s.linked?'Do it again':'Link it with my AI','b-link',()=>{linking=true;error='';draw(true)}));p.append(z)}
     else{const w=make('div','b-mine');add(w,make('h3','','Link it with my AI'),make('p','b-hint','It only says which name in your save stands for what. Your list and everything you reported stay. A link is a guess, until a save proves it.'),keptBox(),add(make('div','b-row'),copyButton('Copy the message for my AI','links','links',true)),pasteBox('b-link-text','Paste its answer','challenge/the-dogcatcher | finalBoss1Defeated',()=>linkText,v=>{linkText=v}));const go=button('Add the links',()=>act({do:'list-links',text:linkText},()=>{linkText='';linking=false;peek=null;tell(`✓ ${s.list.linked.n} linked${s.list.linked.new?`, and ${s.list.linked.new} new`:''}`)}),'button-primary');go.id='b-link-go';w.append(add(make('div','b-row'),go,button('Never mind',()=>{linking=false;linkText='';error='';draw(true)})));p.append(w)}}
    if(s.done){const z=make('p','b-hint b-done');add(z,document.createTextNode(`Comparing with your finished save, ${s.done.name}${s.done.what==='story'?' (main story done)':''}. It never counts as your progress. `),link('Take it out','b-done-out',()=>act({do:'finished-out'})));p.append(z)}
    else if(B.here&&s.last){const z=make('p','b-hint b-done');if(adding4)add(z,document.createTextNode('What’s done in it? '),link('Everything','b-done-all',()=>{adding4=false;act({do:'finished',what:'all'})}),document.createTextNode(' '),link('Only the main story','b-done-story',()=>{adding4=false;act({do:'finished',what:'story'})}));else add(z,document.createTextNode('Got a finished save of this game? It helps me check my guesses. '),link('Add it','b-done',()=>{adding4=true;draw(true)}));p.append(z)}}
  }
  if(error&&!making&&(!l||adding2||linking||!s.last?.new))p.append(make('p','field-error',error));return p;
 }
 // How much of it can tick, one kind at a time.
 function ablePanel(){
  const a=s.able;if(!a||!a.groups.length)return null;const p=make('section','panel b-able');p.id='b-able';add(p,make('h2','','What can tick so far'));for(const o of a.odd||[]){const w=make('div','b-run ask'),row=make('div','b-row');add(w,make('b','',`“${o.name}” isn’t where the others are in your save. Was it that one?`),make('p','',o.as?`By the order of the rest, it looks like “${o.asName}”. Until you say, it doesn’t tick.`:'Until you say, it doesn’t tick.'));if(o.as&&o.r){const b=button(`It was “${o.asName}”`,()=>act({do:'swap',n:o.r,id:o.as}));b.id='b-swap';row.append(b)}const k=button('No, it’s right',()=>act({do:'right',id:o.id}));k.id='b-right';row.append(k);w.append(row);p.append(w)}if(a.hint)p.append(make('p','b-hint',a.hint));const u=make('ul');
  for(const g of a.groups){
   const li=make('li'),top=make('div','b-kind'),v=g.proven?'yes':g.likely?'maybe':'';add(top,make('b','',g.label+(g.total?`, ${g.total.toLocaleString()}`:'')),make('span','b-kept '+v,(v==='yes'?'✓ ':'')+g.say));li.append(top);
   if(g.of>1){const bar=make('div','b-bar');bar.setAttribute('aria-hidden','true');const x=make('i','sure'),y=make('i','maybe');x.style.width=100*g.proven/g.of+'%';y.style.width=100*g.likely/g.of+'%';add(bar,x,y);li.append(bar);if(g.proven+g.likely)li.append(make('p','b-hint',`${g.proven} proven, ${g.likely} likely${g.proven?`. ${g.now} done in this game`:''}`))}
   if(g.pct!==null)li.append(make('p','b-hint',`Tried on your own saves: right in ${g.tests[0]} of ${g.tests[1]} (${g.pct}%)`));else if(g.twin)li.append(make('p','b-hint','Two places in your save fit equally well, so there’s no percentage yet. Doing them in another order, or a new game, can tell them apart.'));else if(g.tests&&g.n)li.append(make('p','b-hint','Too early for a percentage'));
   if(g.rows.length){const open=openKinds.has(g.id),b=make('button','subtle-link',open?'Hide them':'Show them');b.type='button';b.id='b-open-'+g.id;b.setAttribute('aria-expanded',String(open));b.onclick=()=>{open?openKinds.delete(g.id):openKinds.add(g.id);draw(true)};li.append(b);
    if(open){const w=make('ul','b-facts');let hidden=0;for(const x of g.rows){const plain=x.done||x.v==='proven'||reveal,name=plain?x.name:x.safe;if(!name){hidden++;continue}add(w,add(make('li'),make('span','',name),make('small','b-kept '+({proven:'yes',likely:'maybe'}[x.v]||''),x.v==='proven'?'✓ '+x.why:x.v==='likely'?'Likely. '+x.why:'Not yet')))}
     if(hidden)w.append(add(make('li'),make('span','',`${hidden} more you haven’t done`),make('small','','Names hidden')));li.append(w);const r=make('label','tick b-reveal'),c=make('input');c.type='checkbox';c.id='b-reveal-'+g.id;c.checked=reveal;c.onchange=()=>{reveal=c.checked;draw(true)};add(r,c,make('span','','Show the names of what I haven’t done'));li.append(r)}}
   u.append(li)}
  p.append(u,make('p','b-hint','Proven means two of your saves agree on it, or one does and it’s called just that, or your AI linked it. Likely follows the same pattern, and you tick those by hand until a save proves them.'));
  const r=make('div','b-row');if(!making)p.append(...packBox());if(a.can)r.append(button('Export the map',()=>act({do:'map'},()=>{try{localStorage.setItem('map-game',String(B.id))}catch{}location.href='/#maps'})));p.append(r);return p;
 }
 // The pack: the list, what was ticked, and the save. The AI makes the whole guide from it, with a design of its own.
 function packBox(){
  const out=[],told=s.reports.some(x=>x.kind!=='start'),sent=s.packed&&!s.fresh;out.push(make('h3','','Your guide'));
  if(!B.here){out.push(elsewhere());return out}
  const quick=make('button','subtle-link','Quick version instead');quick.type='button';quick.id='b-quick';quick.onclick=openMaking;
  const go=button(sent?'Download my pack again':'Download my pack',()=>{try{localStorage.setItem('make-builder',String(B.id))}catch{}location.href='/#make'},told&&!sent?'button-primary':'button-outline');go.id='b-pack';
  if(sent)out.push(make('p','b-selfsaid','✓ Your pack is made. Give it to your AI. When it gives you the guide, add it to this game.'));
  else if(s.packed)out.push(make('p','b-hint',`You’ve reported ${s.fresh} ${s.fresh===1?'thing':'things'} since your last pack.`));
  else out.push(make('p','',told?'Your AI makes the whole guide, with its own design. The pack has your list, what you ticked and your save, so it doesn’t have to look the game up again and can link levels you haven’t played.':'Play the first mission and tick what you did. Then your AI makes the whole guide from it.'));
  if(s.plain&&s.light!=='red'){const l=make('label','tick'),c=make('input'),t=make('span');c.type='checkbox';c.id='b-send';c.checked=s.send;c.onchange=()=>act({do:'send',on:c.checked});add(t,make('b','','Send a few of my saves along. '),document.createTextNode('Then your AI can try the guide on them before you get it. A save can have your player name in it.'));add(l,c,t);out.push(l)}
  out.push(add(make('div','b-row'),go,quick),make('p','b-hint','The quick version: your AI only writes the achievements, and your dashboard puts them in a standard page.'));return out;
 }
 async function openMaking(){making=true;error='';draw(true);document.getElementById('b-making')?.scrollIntoView({block:'start'});if(!styles)try{styles=await text('styles');style.type=style.type||styles.choice.type;style.voice=style.voice||styles.choice.voice}catch(e){error=e.message}draw(true)}
 function makingPanel(){
  const p=make('section','panel b-making');p.id='b-making';p.append(make('h2','','Quick version'));if(!styles){p.append(make('p','b-hint',error||'Loading…'));return p}
  const pick=(id,label,list,k)=>{const l=make('label','b-choose',label),x=make('select');x.id=id;for(const o of list){const y=make('option','',o.name);y.value=o.id;y.selected=o.id===style[k];x.append(y)}x.onchange=()=>{style[k]=x.value;draw(true)};l.append(x);const say=list.find(o=>o.id===style[k]);if(say?.text)l.append(make('small','',say.text));return l};
  add(p,heading2(1,'Style'),add(make('div','b-two'),pick('b-type','What goes in',styles.types,'type'),pick('b-voice','How it sounds',styles.voices,'voice')));const o=make('label','tick'),c=make('input');c.type='checkbox';c.id='b-online';c.checked=style.online;c.onchange=()=>{style.online=c.checked;draw(true)};add(o,c,make('span','','Include online achievements'));p.append(o);
  const part=`design?type=${encodeURIComponent(style.type)}&voice=${encodeURIComponent(style.voice)}&online=${style.online?1:0}`;
  add(p,heading2(2,'Your AI writes the achievements'),make('p','',`It gets your catalogue, what can tick, and the rules of your style. It only writes the achievements, so it’s one answer and no files${s.steam?'. The Steam ones go along as well':''}.`),add(make('div','b-row'),copyButton('Copy the message for my AI',part,'design',!s.design),button('Save it as a file',()=>copy(part,'file','Achievements for my AI.txt'))));
  add(p,heading2(3,'Put its answer here'));const d=s.design;
  if(!d||adding3){p.append(pasteBox('b-design-text','Paste the whole answer','{"format": "achievements", …',()=>designText,v=>{designText=v}));const go=button('Check it',()=>act({do:'design',text:designText,...(adding3?{more:true}:{})},()=>{designText='';adding3=false}),d?'button-outline':'button-primary');go.id='b-design-go';p.append(add(make('div','b-row'),go,adding3?button('Never mind',()=>{adding3=false;designText='';error='';draw(true)}):null))}
  else{
   const w=make('div','b-ready');add(w,make('b','',`✓ ${d.n} ${d.n===1?'achievement':'achievements'}, 1000 G`),make('p','',[d.proven&&`${d.proven} ${d.proven===1?'ticks itself':'tick themselves'}`,d.likely&&`${d.likely} once a save proves ${d.likely===1?'it':'them'}`,d.hand&&`${d.hand} by hand`].filter(Boolean).join(', ')+'.'));
   if(d.sum!==1000)w.append(make('p','b-hint',`Your AI’s points came to ${d.sum}. I share out 1000 in the same proportions.`));if(d.off.length)w.append(make('p','b-hint',`These pointed at something that isn’t in your catalogue, so you tick them by hand: ${d.off.join(', ')}.`));if(!d.final&&style.type!=='sandbox')w.append(make('p','b-hint','None of them is marked as the last one, so nothing gets the 100 G for the end.'));
   const sorts_=[['proven','Ticks itself','Your saves proved these.'],['likely','Probably','My best guesses. They don’t tick until they’re proven: turn on Guide builder mode in the guide’s options, and it asks you once when one happens. Take out what you don’t want.'],['hand','By hand','Your save doesn’t show these, so you tick them.']];
   const pickList=make('div','b-choices');for(const [k,title,say] of sorts_){const l=d.rows.filter(x=>x.v===k);if(!l.length)continue;const x=make('details','b-group'),sum=make('summary');x.id='b-ch-'+k;x.open=openChoice.has(k);x.ontoggle=()=>x.open?openChoice.add(k):openChoice.delete(k);const inn=l.filter(y=>!y.out).length;add(sum,make('span','',title),make('small','',inn===l.length?`${l.length}`:`${inn} of ${l.length} go in`));x.append(sum,make('p','b-hint',say));
    const loose=l.filter(y=>!y.final);if(loose.length>1){const all=loose.every(y=>!y.out),b=make('button','subtle-link',all?'Take them all out':'Put them all in');b.type='button';b.id='b-chall-'+k;b.onclick=()=>act({do:'design-pick',ids:loose.map(y=>y.i),on:!all});x.append(b)}
    for(const y of l){const row=make('label','b-item b-tick'+(y.out?'':' on')),c=make('input'),t=make('span','b-item-name');c.type='checkbox';c.id='b-pick-'+y.i;c.checked=!y.out;c.disabled=y.final;c.onchange=()=>act({do:'design-pick',ids:[y.i],on:c.checked});const h=!reveal&&y.safe;add(t,make('span','',h?h.title:y.title),make('small','',[h?h.desc:y.desc,y.final?'The last one, so it always goes in':y.why].filter(Boolean).join(' · ')));x.append(add(row,c,t))}pickList.append(x)}
   if(d.rows.some(y=>y.safe)){const l=make('label','tick b-reveal'),c=make('input');c.type='checkbox';c.id='b-reveal-pick';c.checked=reveal;c.onchange=()=>{reveal=c.checked;draw(true)};pickList.append(add(l,c,make('span','','Show the names of what I haven’t done')))}
   if(d.out)w.append(make('p','b-hint',`${d.out} left out. The 1000 G is shared among the rest.`));
   if(!d.whole){add(w,make('p','b-off','Its answer was cut off. The last whole one is “'+d.last+'”.'),add(make('div','b-row'),copyButton('Copy “go on” for my AI','again','again',true),button('Paste the rest',()=>{adding3=true;draw(true);document.getElementById('b-design-text')?.focus()})))}p.append(w,pickList);
   if(B.guide&&!s.listed){const l=make('label','tick'),x=make('input');x.type='checkbox';x.id='b-replace';x.checked=replace;x.onchange=()=>{replace=x.checked;draw(true)};add(l,x,make('span','','This game has a guide already. Put this one in its place. The old one is kept, and you can go back to it.'));p.append(l)}
   const go=button(s.listed?'Build it again':'Put it on my game',async()=>{if(busy)return;busy=true;error='';draw(true);try{await call({do:'make',type:style.type,voice:style.voice,replace});location.href='/walkthrough/'+B.id+'?guide';return}catch(e){error=e.message}busy=false;draw(true)},'button-primary');go.id='b-make-go';go.disabled=busy;const no=make('button','subtle-link','Use another answer');no.type='button';no.id='b-design-out';no.onclick=()=>act({do:'design-out'});p.append(add(make('div','b-row'),go,no),make('p','b-hint','Then press Turn it on in the guide. It shows what your save would tick now, and asks if that’s right. After that I stop listening, and your overlay is back to normal.'));
  }
  if(error){const e=make('p','field-error',error);e.setAttribute('role','alert');p.append(e);if(/which program/.test(error)&&B.here)p.append(add(make('div','b-row'),button('Choose the game',()=>act({do:'game'}))))}return p;
 }

 // Everything you're tracking: what helps most next time comes first.
 function tracking(){
  const all=Object.entries(s.kinds).filter(([k])=>!s.gone.includes(k)).map(([k,x])=>({k,...x}));if(!all.length)return null;const p=make('section','panel b-track');p.append(make('h2','','What you’re tracking'));
  const part=(v,title,say,line)=>{const l=all.filter(x=>x.v===v);if(!l.length)return;p.append(make('h3','b-kept '+v,title),make('p','b-hint',say));const u=make('ul');for(const x of l){const li=add(make('li'),make('b','',x.name),make('span','',line(x)));if(v!=='yes'){const b=make('button','subtle-link','Remove');b.type='button';b.id='b-rm-'+x.k.replace(/[^\w]+/g,'-');b.setAttribute('aria-label','Remove for this game: '+x.name);b.onclick=()=>act({do:'drop',kind:x.k.startsWith('own-')?'other':x.k,what:x.k.startsWith('own-')?x.name:''});li.append(b)}u.append(li)}p.append(u)};
  const times=n=>n===1?'said once':`said ${n} times`;
  part('maybe','Next time','Say these again when they happen. Remove one if it’s no use for this game.',x=>times(x.times)+(x.times>3?'. Best on a save where you did little else':''));
  part('yes','Got it','The save keeps these, so you can stop.',x=>x.where.length?`as ${x.where.map(w=>'“'+w+'”').join(' and ')}`:times(x.times));
  part('no','Don’t bother','I can’t find these in the save.',x=>times(x.times));
  const none=SORTS.filter(x=>!s.kinds[x[0]]&&!s.gone.includes(x[0]));if(none.length&&s.stage!=='ready')p.append(make('p','b-hint','Not tried yet: '+none.map(x=>x[1].toLowerCase()).join(', ')+'.'));return p;
 }
 function which(){
  const x=s.story[0];if(!x)return null;const p=make('p','b-save');add(p,make('b','','Newest save: '),document.createTextNode(`${nice(x.name)}, ${clock(x.at)}`+(x.level?`, in ${x.level}`:'')+(s.files.length>1?`. ${s.files.length} files make up this save, and I read all of them.`:'')));return p;
 }
 function sorts(){
  pinned();const g=make('div','b-sorts'),gone=k=>s.gone.includes(k),slot=(k,l)=>k==='other'?'own-'+l.toLowerCase().split(/\s+/).join(' '):k,mine=s.repeat.map(x=>['other',x.what]),extra=[...picked.values()].filter(x=>x.kind==='other'&&!x.fact&&!mine.some(m=>m[1].toLowerCase()===x.what.toLowerCase())).map(x=>['other',x.what]);
  for(const [kind,label] of [...mine,...SORTS.filter(x=>!gone(x[0])),...extra]){
   const id=kind==='other'?'own-'+label.toLowerCase():kind,hint=known(slot(kind,label)),x=picked.get(id),row=make('div','b-sort'+(x?' on':'')),top=make('div','b-sort-top'),b=make('button','b-do',label);b.type='button';b.id='b-k-'+id.replace(/[^\w]+/g,'-');b.setAttribute('aria-pressed',String(!!x));b.onclick=()=>{if(x)picked.delete(id);else picked.set(id,{kind,what:kind==='other'?label:'',detail:'',many:hint?.n||1,auto:!!hint?.n});draw(true)};top.append(b);const v=s.kinds[slot(kind,label)];if(hint?.n)b.append(make('small','b-kept yes',`The save says ${hint.n}`));else if(hint&&!s.refill)b.append(make('small','b-kept','None this time'));else if(v)b.append(make('small','b-kept '+v.v,v.say));
   if(x){
    const step=(t,d,l)=>{const q=make('button','b-step',t);q.type='button';q.id=b.id+(d>0?'-more':'-less');q.setAttribute('aria-label',l+': '+label);q.onclick=()=>{x.auto=false;x.many=Math.max(1,Math.min(999,x.many+d));draw(true)};return q},n=make('input','b-many');n.id=b.id+'-n';n.inputMode='numeric';n.maxLength=3;n.value=x.many;n.setAttribute('aria-label','How many: '+label);n.oninput=()=>{const v=parseInt(n.value,10);if(v>0){x.many=Math.min(999,v);x.auto=false}};n.onblur=()=>{n.value=x.many};
    top.append(step('−',-1,'One fewer'),n,step('+',1,'One more'));row.append(top);
    const d=make('input','b-detail');d.id=b.id+'-d';d.maxLength=160;d.autocomplete='off';d.placeholder=kind==='found'&&x.many>1?'Which ones? Bracelet, Amulet… (extra)':x.many>1?'Which ones? (extra)':'Which one? (extra)';d.value=x.detail;d.setAttribute('aria-label','Which one: '+label);d.oninput=()=>{x.detail=d.value};d.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();send()}};if(hint?.n&&hint.n!==x.many)row.append(add(make('p','b-off'),document.createTextNode(`The save counted ${hint.n}, not ${x.many}. `),(()=>{const u=make('button','subtle-link',`Use ${hint.n}`);u.type='button';u.id=b.id+'-use';u.onclick=()=>{x.many=hint.n;x.auto=true;draw(true)};return u})()));row.append(d);
   }else{const z=make('button','b-drop','×');z.type='button';z.id=b.id+'-x';z.title='Remove it for this game';z.setAttribute('aria-label','Remove for this game: '+label);z.onclick=()=>act({do:'drop',kind,what:kind==='other'?label:''});top.append(z);row.append(top)}g.append(row);
  }
  const f=make('form','b-own'),i=make('input');i.id='b-own';i.maxLength=60;i.autocomplete='off';i.placeholder='Something else, such as Won battle';i.setAttribute('aria-label','A kind of thing of your own');i.value=own;i.oninput=()=>{own=i.value};f.onsubmit=e=>{e.preventDefault();const t=own.trim();if(!t)return;picked.set('own-'+t.toLowerCase(),{kind:'other',what:t,detail:'',many:1});own='';draw(true)};const a=make('button','button button-outline','Add');a.type='submit';add(f,i,a);
  if(s.gone.length){const z=make('button','subtle-link',`Bring back what I removed (${s.gone.length})`);z.type='button';z.id='b-back';z.onclick=()=>act({do:'back'});f.append(z)}
  const go=button('That’s everything',()=>send(),'button-primary'),row=make('div','b-row b-send');row.append(go);row.append(button('Nothing happened',()=>send(true)));add(g,f,row);return g;
 }
 // Something you said that wasn't right: how many, which one, or what you called it.
 function fixer(x){
  const f=make('form','b-fixer'),field=(label,id,key,most,mode)=>{const l=make('label','',label),i=make('input');i.id=id;i.maxLength=most;i.autocomplete='off';if(mode)i.inputMode=mode;i.value=fix[key];i.oninput=()=>{fix[key]=i.value};l.append(i);return l};
  add(f,x.fix.kind==='other'?field('What it was','b-fix-w','what',60):null,field('How many','b-fix-n','many',3,'numeric'),field('Which one (extra)','b-fix-d','detail',160));
  const ok=make('button','button button-primary','Save the change');ok.type='submit';add(f,add(make('div','b-row'),ok,button('Never mind',()=>{fix=null;draw(true)})));
  f.onsubmit=e=>{e.preventDefault();act({do:'correct',n:x.n,what:fix.what,detail:fix.detail,many:/^\d+$/.test(String(fix.many).trim())?Number(fix.many):0},()=>{fix=null})};
  if(error)f.append(make('p','field-error',error));return f;
 }
 function small(){
  pinned();const said=newOne()?'':flash,[mode,title,text]=now(),p=make('section','b-now '+mode),live=make('div','b-live');live.setAttribute('role','status');add(live,make('h2','',said||title),make('p','',said?'':text));p.append(live);
  if(s.check?.v==='no'){live.replaceChildren(make('h2','',s.check.say),make('p','','Open everything to see what’s left to try.'))}
  else if(counting&&!said){live.replaceChildren(make('h2','','Update stats'));p.append(statBox())}
  else{if(!said)p.append(...moves());if(s.found&&s.last?.say&&!said)p.append(sorts());if(s.found&&s.last&&!said){const b=button('Update stats',openStats);b.id='b-stat-open';p.append(add(make('div','b-row b-stat-row'),b,s.stats.length?make('span','b-hint',(n=>n?`${n} of ${s.stats.length} found`:`${s.stats.length} being looked for`)(s.stats.filter(x=>x.v==='found').length)):null))}}
  if(error){const e=make('p','field-error',error);e.setAttribute('role','alert');p.append(e)}root.append(p);
  const foot=make('div','b-foot'),a=make('a','subtle-link','Open everything');a.href='/builder/'+B.id;const st=make('span','b-dot '+s.stage,s.head.split('. ')[0]);foot.append(st,a);root.append(foot);
 }
 function draw(force){
  bar();const key=JSON.stringify([s,error,more,busy,flash]);if(!force&&key===last)return;
  const box=document.activeElement,keep=box?.id&&root.contains(box)?{id:box.id,a:box.selectionStart,b:box.selectionEnd}:box?.dataset?.kind?{kind:box.dataset.kind}:null;last=key;root.replaceChildren();
  if(panel&&s?.on){small();if(keep){const x=keep.id?document.getElementById(keep.id):root.querySelector(`[data-kind="${keep.kind}"]`);if(x){x.focus({preventScroll:true});try{if(keep.a!=null)x.setSelectionRange(keep.a,keep.b)}catch{}}}return}
  const top=make('header','b-top');add(top,add(make('div'),make('p','eyebrow','GUIDE BUILDER'),make('h1','',s?.title||B.title)));const nav=make('nav','b-nav');nav.setAttribute('aria-label','Pages');
  if(B.guide){const a=make('a','button button-outline','My guide');a.href=`/walkthrough/${B.id}?guide`;nav.append(a)}const h=make('a','button button-outline','Dashboard');h.href='/';nav.append(h);top.append(nav);root.append(top);
  if(!s){root.append(make('p','b-hint',error||'Loading…'));return}
  if(!s.on){
   const p=make('section','panel b-now');add(p,make('h2','',s.started?'Guide builder mode is off':'Build a guide that ticks itself'),make('p','',s.started?'Everything you reported is still here. Turn it on to go on.':'I listen to your game’s saves while you play. Each time it saves, you tell me what happened. Then your AI gets it all in one go.'));
   const a=make('div','b-row');a.append(button('Turn it on',()=>act({do:'start'}),'button-primary'));if(s.started)a.append(button('Forget everything',forget));p.append(a);if(error)p.append(make('p','field-error',error));root.append(p);return;
  }
  if(s.check?.v==='no'){root.append(locked())}else if(s.found&&s.last&&!s.way&&!s.list&&!s.told)root.append(first());else if(s.list){const a=making?null:ablePanel();if(making)root.append(makingPanel());else if(a)root.append(a)}else root.append(verdict());
  if((s.way==='list'||s.list)&&(!s.list||!s.list.done||adding2))root.append(listPanel());const list=s.list?null:tracking();if(list)root.append(list);const nums=statPanel();const spot=n=>s.story.find(x=>x.n===n)||(x=>x&&{n,name:x.of,at:x.at})(s.reports.find(x=>x.save===n));if(about&&!spot(about))about=0;const old=about&&spot(about),[mode,title,text]=(pinned(),old)?['new',s.last?.same?`What happened up to ${clock(old.at)}?`:`What happened before “${nice(old.name)}”?`,`Saved at ${clock(old.at)}. Pick everything you did between the save before it and this one.`]:now(),p=make('section','panel b-now '+mode);pinned();const live=make('div','b-live');live.setAttribute('role','status');add(live,make('h2','',flash||title),make('p','',flash?.startsWith('✓')?`${title}${title.endsWith('?')?'':'.'} ${text}`:text));p.append(live);
  if(!old&&!panel){const w=which();if(w)p.append(w)}
  p.append(...moves());const first_=s.check?.v!=='no'&&!making&&(old||newOne()||adding||s.list&&s.last&&(!chk().run.how||chk().run.setup||chk().run.ask||runMenu))?root.querySelector('.panel'):null;   // a new save comes before everything else
  if(!s.found){
   if(s.maybe.length){p.append(make('p','tick-title','Is one of these it?'));const l=make('div','b-maybe');for(const m of s.maybe)l.append(button(m.label,()=>act({do:'choose',n:m.n})));p.append(l)}
   if(B.here){const a=make('div','b-row');add(a,button('Choose the game',()=>act({do:'game'})),button('Choose a save',()=>act({do:'file'})));p.append(a)}
  }
  if(s.list&&s.found&&s.last){
   p.append(checklist());if(old||adding&&!newOne())p.append(add(make('div','b-row'),button('Never mind',()=>{about=0;adding=false;picked.clear();draw(true)})));
  }else if(s.found&&s.last?.say&&(old||newOne()||picked.size||adding)){
   p.append(sorts());
   if(old||adding&&!newOne())p.append(add(make('div','b-row'),button('Never mind',()=>{about=0;adding=false;picked.clear();draw(true)})));
  }else if(s.found&&s.last?.say)p.append(add(make('div','b-row'),button('Add to my last save',()=>{adding=true;draw(true)})));
  if(error&&!mine&&!making&&!(s.way==='list'&&!s.list)&&!adding2&&!(s.list&&!s.last?.new)){const e=make('p','field-error',error);e.setAttribute('role','alert');p.append(e)}if(first_)first_.before(p);else root.append(p);
  if(nums)root.append(nums);
  if(s.list){if(s.list.done&&!adding2)root.append(listPanel())}else if(s.check?.v!=='no'&&s.found&&(s.way==='play'||s.told)&&s.way!=='list'){const c=make('p','b-hint b-later'),b=make('button','subtle-link','Add a catalogue');b.type='button';b.id='b-later';b.onclick=()=>act({do:'way',way:'list'},()=>document.getElementById('b-listing')?.scrollIntoView({block:'start'}));add(c,document.createTextNode('Want me to know everything that’s in the game? '),b);root.append(c)}
  // Saves nobody has said anything about yet
  const mute=s.story.filter((x,n)=>!x.said.length&&!x.same&&!s.calms.includes(x.n)&&!(n===0&&s.last?.new)).slice(0,6);
  if(mute.length){
   const m=make('section','panel b-list');add(m,make('h2','','Saves you haven’t told me about'),make('p','b-hint','Not needed, but each one can help. Pick one if you still know what you did.'));const u=make('ul');
   for(const x of mute){const li=make('li'),t=make('div');add(t,make('b','',s.last?.same?'Saved at '+clock(x.at):nice(x.name)),make('span','',(s.last?.same?'':clock(x.at))+(x.level?', in '+x.level:'')+(x.covered?(s.last?.same?'':'. ')+'The one after it covers this, so only if you want to':'')));const r=make('div','b-row b-mini');if(x.guess)r.append(button(`It was “${x.guess}”`,()=>act({do:'happened',things:[{kind:'other',what:x.guess}],save:x.n},()=>tell('✓ Got it: '+x.guess))));r.append(button(x.guess?'Something else':'Say what it was',()=>{about=x.n;adding=false;picked.clear();draw(true);root.querySelector('.b-now')?.scrollIntoView({block:'start'})}));add(li,t,r);u.append(li)}
   m.append(u);root.append(m);
  }
  // What it can read
  const f=make('section','panel b-found');add(f,make('h2','','What I can read'));
  f.append(make('p','b-rule',s.light==='green'?'I can read the names in this save.':s.say||'Nothing yet. It starts with your first save.'));
  if(s.counts.length)f.append(add(make('p','b-rule'),document.createTextNode('It keeps track of these by itself, so you needn’t count them: '),make('b','',s.counts.join(', '))));
  if(s.rule)f.append(make('p','b-rule',s.rule.field?`“${s.rule.field}” becomes ${s.rule.done} when something is done. ${s.rule.of===1?'One save shows':`${s.rule.agree} of ${s.rule.of} saves show`} it.`:`It becomes ${s.rule.done} when something is done.`));
  for(const l of s.levels){const d=make('details','b-level');d.open=!s.list&&(s.levels.length<3||l.level===s.last?.level);d.append(make('summary','',`${l.level||'Everything'}: ${l.names.filter(x=>x.done).length} of ${l.names.length} done`));const u=make('ul');for(const x of l.names){const li=make('li',x.done?'done':'');add(li,make('span','',x.name),make('small','',x.done?'✓ Done':'Not yet'));u.append(li)}d.append(u);f.append(d)}
  if(s.levels.length)f.append(make('p','b-hint','These are the game’s own codes. Your AI looks up what they’re really called. Some games only add an objective once you’re given it.'));
  if(s.list){const x=make('details','panel b-fold');x.id='b-fold';x.open=folded;x.ontoggle=()=>{folded=x.open};const t=tracking();add(x,make('summary','','What I found in your save'),t,f);root.append(x)}else root.append(f);
  // Reports
  if(s.reports.length||s.bin){
   const r=make('section','panel b-list');r.append(make('h2','','What you told me'));const u=make('ul');
   for(const x of s.reports){const li=make('li',x.tone||''),t=make('div');t.append(make('b','',x.said+(s.last?.same&&x.saved?` (${clock(x.saved)})`:x.of&&nice(x.of).toLowerCase()!==x.said.toLowerCase()?` (${nice(x.of)})`:'')));if(x.worth)t.append(make('span','b-worth '+x.worth,{good:'✓ ',some:'● ',poor:'✕ '}[x.worth]+x.why));for(const y of x.lines)t.append(make('span','',y));if(x.off){const o=make('span','b-off',`You said ${x.fix.many}. The save counted ${x.off}. `),u=make('button','subtle-link',`Use ${x.off}`);u.type='button';u.id='b-use-'+x.n;u.setAttribute('aria-label',`Use ${x.off} for ${x.said}`);u.onclick=()=>act({do:'correct',n:x.n,what:x.fix.what,detail:x.fix.detail,many:x.off});o.append(u);t.append(o)}if(x.with)t.append(make('span','',`In the same save as ${x.with} other ${x.with===1?'thing':'things'} you reported.`));
    const link=(w,id,go)=>{const b=make('button','subtle-link',w);b.type='button';b.id=id+x.n;b.setAttribute('aria-label',w+': '+x.said);b.onclick=go;return b},end=make('div','b-ends'),k=x.fix.kind;
    if(!['start','nothing','steam'].includes(k))end.append(link('Change','b-fix-',()=>{fix=fix?.n===x.n?null:{n:x.n,what:x.fix.what,detail:x.fix.detail,many:x.fix.many};draw(true);document.getElementById('b-fix-n')?.focus()}));
    if(x.save&&k!=='start')end.append(link('Add to this save','b-more-',()=>{about=x.save;adding=false;picked.clear();draw(true);root.querySelector('.b-now')?.scrollIntoView({block:'start'})}));
    end.append(link('Take out','b-out-',()=>act({do:'undo',n:x.n},()=>{if(fix?.n===x.n)fix=null})));add(li,t,end);if(fix?.n===x.n)li.append(fixer(x));u.append(li)}
   if(s.bin){const z=make('p','b-hint b-bin'),b=make('button','subtle-link','Put it back');b.type='button';b.id='b-restore';b.onclick=()=>act({do:'restore'});add(z,document.createTextNode(`Taken out: ${s.bin}. `),b);r.append(z)}

   r.append(u);root.append(r);
  }
  // The end
  const e=make('section','panel b-end');if(s.list)e.append(make('h2','','Settings'));else add(e,make('h2','',s.stage==='ready'||s.stage==='can'?'What goes in the pack':'The pack for your AI'),make('p','',s.light==='red'?'Your AI can still make a guide you tick yourself, and try the names of the saves.':'Your AI gets everything you said, with what changed each time, and builds the guide around what your save really holds. The rest you tick yourself.'));
  if(B.steam){const l=make('label','tick'),c=make('input'),t=make('span');c.type='checkbox';c.id='b-steam';c.checked=s.steam;c.onchange=()=>act({do:'steam',on:c.checked});add(t,make('b','','Merge its Steam achievements in. '),document.createTextNode('Steam ticks those. While I listen, one that unlocks counts as a report too.'));add(l,c,t);e.append(l)}
  if(s.plain&&s.light!=='red'&&s.saves&&!s.list){const l=make('label','tick'),c=make('input'),t=make('span');c.type='checkbox';c.id='b-send';c.checked=s.send;c.onchange=()=>act({do:'send',on:c.checked});add(t,make('b','','Send a few of my saves along. '),document.createTextNode('Then your AI can try the guide on them before you get it. A save can have your player name in it.'));add(l,c,t);e.append(l)}
  const a=make('div','b-row');if(!s.list&&s.stage!=='ready'&&s.stage!=='can'&&!(s.packed&&!s.fresh)){if(s.ready&&B.here)a.append(prepare(false));else if(!s.ready)e.append(make('p','b-hint','Report at least one thing first.'))}
  add(a,button('Turn off',()=>act({do:'off'})),button('Forget everything',forget));e.append(a,make('p','b-hint',`Experimental. It’s new and may have bugs, so download a backup first, and check what your guide ticks. I only read your saves, and never change them. Copies stay on this PC, up to 120 MB. ${s.saves} so far.${s.where.length?' Watching: '+s.where.join('; '):''}`));root.append(e);
  if(keep){const el=keep.id?document.getElementById(keep.id):$(`[data-kind="${keep.kind}"]`);if(el){el.focus({preventScroll:true});if(keep.a!=null)try{el.setSelectionRange(keep.a,keep.b)}catch{}}}
 }
 function forget(){if(confirm('Forget every report and every copy of your saves for this game? Your own saves stay.'))act({do:'forget'})}
 async function tick(){clearTimeout(timer);if(!busy&&(!document.hidden||window.__gsOverlay)){try{const n=await call();if(!busy){s=n;loadNames();if(came&&s.made){location.replace('/walkthrough/'+B.id);return}draw()}}catch(e){if(!s){error=e.message;draw(true)}}}timer=setTimeout(tick,1500)}
 // The overlay was opened: a new save's question first, ready to type in
 window.builderOpened=()=>{tick();if(!newOne()||making)return;scrollTo(0,0);document.getElementById('b-find')?.focus({preventScroll:true})};
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)tick()});draw(true);tick();
})();
