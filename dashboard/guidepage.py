"""A guide as it is shown: the sandbox it runs in, the helpers that go into its page, and the links and colours.
"""
from core import *


def walkthrough_token(item_id,folder,expiry):
 key=bytes.fromhex(setting('walkthrough_key'))
 message=f'{item_id}:{folder}:{expiry}'.encode()
 return f'{expiry}-{hmac.new(key,message,hashlib.sha256).hexdigest()}'

def check_walkthrough_token(item_id,folder,value):
 if not re.fullmatch(r'\d{10,12}-[0-9a-f]{64}',value or ''):return False
 expiry=int(value.split('-',1)[0])
 if expiry<int(time.time()) or expiry>int(time.time())+86401:return False
 return hmac.compare_digest(walkthrough_token(item_id,folder,expiry),value)


# A guide runs in an opaque-origin sandbox. Its own localStorage cannot be used.
# The adapter acts as per-guide storage and sends *only progress data* to an authenticated parent.
# Goes first in every guide page, the person's own and a friend's. Links to websites are handed to the dashboard, which asks
# before opening them, because the guide itself is not allowed to reach the web (see guide_policy).
GUIDE_LINKS_JS = br"""<script>
(()=>{
const tell=(kind,url)=>parent.postMessage({kind:'your-media-dashboard-guide-'+kind+'-v1',url:String(url)},'*');
const outside=a=>{const u=a&&a.href&&(typeof a.href==='string'?a.href:a.href.baseVal);if(!/^https?:/i.test(u||''))return '';try{return new URL(u).origin===new URL(document.baseURI).origin?'':u}catch{return ''}};
const press=e=>{if(e.defaultPrevented||e.button===2)return;const u=outside(e.target.closest&&e.target.closest('a[href],area[href]'));if(u){e.preventDefault();tell('link',u)}};
window.addEventListener('click',press);window.addEventListener('auxclick',press);
window.open=u=>{if(/^https?:/i.test(u))tell('link',u);return null};
document.addEventListener('securitypolicyviolation',e=>{if(/^(https?|wss?):/i.test(e.blockedURI))tell('blocked',e.blockedURI)});
// A page's content policy does not cover direct calls between browsers, and no guide needs them. A page made up inside the
// guide would get a fresh copy of them, so only frames showing the guide's own files may stay. This keeps its own copies of
// everything it uses, taken before the guide runs, so a guide cannot switch it off.
for(const n of ['RTCPeerConnection','webkitRTCPeerConnection','RTCDataChannel'])try{Object.defineProperty(window,n,{value:undefined,configurable:false,writable:false})}catch{}
const call=Reflect.apply,E=Element.prototype,get=(o,k)=>Object.getOwnPropertyDescriptor(o,k).get,has=E.hasAttribute,attr=E.getAttribute,gone=E.remove,find=E.querySelectorAll;
const U=URL,base=get(Node.prototype,'baseURI'),origin=get(U.prototype,'origin'),home=location.origin,count=get(NodeList.prototype,'length'),at=NodeList.prototype.item,open=get(E,'shadowRoot');
const fromRoot=DocumentFragment.prototype.querySelectorAll,fromDoc=Document.prototype.querySelectorAll,Watch=MutationObserver,watch=Watch.prototype.observe,test=RegExp.prototype.test,swap=String.prototype.replace;
const fine=f=>{if(call(has,f,['srcdoc'])||!call(has,f,['src']))return false;try{return call(origin,new U(call(attr,f,['src']),call(base,document,[])),[])===home}catch{return false}};
const sweep=(root,q)=>{const list=call(q,root,['iframe,frame']),n=call(count,list,[]);for(let i=0;i<n;i++){const f=call(at,list,[i]);if(!fine(f))call(gone,f,[])}};
const guard=(root,q)=>{call(watch,new Watch(()=>sweep(root,q)),[root,{childList:true,subtree:true,attributes:true,attributeFilter:['src','srcdoc']}]);sweep(root,q)};
guard(document,fromDoc);
const shadow=E.attachShadow;E.attachShadow=function(o){const root=call(shadow,this,[o]);guard(root,fromRoot);return root};
for(const [o,k] of [[E,'setHTMLUnsafe'],[ShadowRoot.prototype,'setHTMLUnsafe'],[Document,'parseHTMLUnsafe']])if(o[k])Object.defineProperty(o,k,{value:undefined});
for(const k of ['write','writeln']){const real=Document.prototype[k];Document.prototype[k]=function(...a){let t='';for(let i=0;i<a.length;i++)t+=a[i];return call(real,this,[call(swap,t,[/shadowroot/gi,'data-shadow'])])}}
})();
</script>"""
def guide_policy(host,more='',scripts=True):
 """What a guide page may do: run its own scripts and use its own files. Nothing on other websites can be loaded or contacted."""
 own="'self'"+(f' http://{host} https://{host}' if re.fullmatch(r'[A-Za-z0-9.-]{1,200}(:\d{1,5})?',host or '') else '')
 return (f"sandbox{' allow-scripts' if scripts else ''}{more}; default-src {own} data: blob: 'unsafe-inline'; connect-src {own} data: blob:; frame-src {own}; "
  f"base-uri {own}; form-action 'none'; object-src 'none'")
def scheme():return {'light':'light','dark':'dark'}.get(PROFILE.get()['mode'],'light dark')
def with_look(raw):
 """Dark mode and colours for a guide, whoever made it: static/look.js, told what this dashboard wears."""
 if raw[:2] in (b'\xff\xfe',b'\xfe\xff') or b'<html' not in raw[:3000].lower():return raw
 mine=PROFILE.get();wears={'mode':mine['mode'],**(mine['theme'] or theme.CREATOR),'guides':mine['guide_colours']}
 js=('<script>window.GuideLookHost||Object.defineProperty(window,"GuideLookHost",{value:'+json.dumps(wears)+'});\n'+(STATIC/'look.js').read_text(encoding='utf-8')+'\n'+''.join((STATIC/x).read_text(encoding='utf-8')+'\n' for x in ('autotick.js','popcard.js','guidepop.js'))+'</script>').encode()
 for spot in (rb'(?i)</head\s*>',rb'(?i)<body\b'):
  at=re.search(spot,raw)
  if at:return raw[:at.start()]+js+raw[at.start():]
 return raw
def with_links(raw):
 """The helper above, placed ahead of anything the guide does. Nothing written in the guide decides where it goes."""
 if raw[:2] in (b'\xff\xfe',b'\xfe\xff'):raw=raw.decode('utf-16','replace').encode('utf-8')
 raw=re.sub(rb'shadowroot',b'data-shadow',raw.removeprefix(b'\xef\xbb\xbf'),flags=re.I)  # hidden parts of a page that nothing could look into
 raw=re.sub(rb'<meta\b[^>]{0,400}\brefresh\b[^>]{0,400}//[^>]{0,2000}>',b'',raw,flags=re.I)  # a redirect to another website
 kind=re.match(rb'\s*<!doctype[^>]*>',raw,re.I)
 if kind:return kind.group(0)+GUIDE_LINKS_JS+raw[kind.end():]
 return (b'<!DOCTYPE html>' if re.search(rb'<!doctype html',raw[:4000],re.I) else b'')+GUIDE_LINKS_JS+raw

GUIDE_BRIDGE_JS = r"""<script>
/* Media Dashboard isolated guide adapter: mirrors localStorage in the private database.
   Detects original Arkham/Redout/Risk and episode-guide formats, plus semantic
   game-progress markers without changing the original file on disk. */
(()=>{
'use strict';
const memory=JSON.parse(decodeURIComponent(escape(atob('__STATE_BASE64__'))));
const mediaType='__MEDIA_GUIDE_TYPE__';
let debounce;
// Artwork imported inside a guide is kept by the dashboard. New guides ask for it directly.
const waiting={};let ticket=0;
window.MediaDashboardGuide=Object.freeze({popups:__POPUPS_ON__,saveArt(art){return new Promise((ok,no)=>{
 const id=++ticket;waiting[id]=[ok,no];
 setTimeout(()=>{if(waiting[id]){delete waiting[id];no(Error('No answer from the dashboard'))}},20000);
 parent.postMessage({kind:'your-media-dashboard-guide-art-v1',id,art},'*');
})},findArt(){parent.postMessage({kind:'your-media-dashboard-guide-find-art-v1'},'*')}});
window.addEventListener('message',e=>{
 if(e.source!==parent||!e.data||e.data.kind!=='your-media-dashboard-guide-art-saved-v1')return;
 const w=waiting[e.data.id];if(!w)return;delete waiting[e.data.id];e.data.ok?w[0]():w[1](Error(e.data.error||'Not saved'));
});
// A guide built around Steam's own achievements is told which ones are unlocked: now, and as they happen.
const steam=__STEAM_JSON__;
if(steam){
 window.MediaDashboardSteam={get unlocked(){return steam.map(x=>({...x}))}};
 window.addEventListener('message',e=>{
  if(e.source!==parent||e.data?.kind!=='your-media-dashboard-steam-v1'||!Array.isArray(e.data.unlocked))return;
  const fresh=e.data.unlocked.filter(x=>!steam.some(y=>y.id===x.id));if(!fresh.length)return;
  steam.push(...fresh);window.dispatchEvent(new CustomEvent('media-dashboard-steam',{detail:{unlocked:fresh.map(x=>({...x}))}}));
 });
}
// A guide with a map of the game's save is told what the save says is done: once it is open, and as it changes.
const play=window.MediaDashboardPlay={items:{},dates:{},first:false,read:null};let heard=false;
window.addEventListener('message',e=>{
 if(e.source!==parent||e.data?.kind!=='your-media-dashboard-play-v1'||!e.data.items||typeof e.data.items!=='object')return;
 const fresh={...e.data.items},dates=e.data.dates&&typeof e.data.dates==='object'?{...e.data.dates}:{};Object.assign(play.items,fresh);Object.assign(play.dates,dates);play.first=e.data.first===true;play.read=typeof e.data.read==='string'?e.data.read:null;
 const was={...memory};
 window.dispatchEvent(new CustomEvent('media-dashboard-play',{detail:{items:fresh,dates,first:play.first,read:play.read}}));
 setTimeout(()=>{const before={},after={};for(const k of new Set([...Object.keys(was),...Object.keys(memory)]))if(was[k]!==memory[k]){if(k in was)before[k]=was[k];if(k in memory)after[k]=memory[k]}if(Object.keys(before).length||Object.keys(after).length)parent.postMessage({kind:'your-media-dashboard-play-did-v1',before,after},'*')},350);
 heard=play.first;  // the guide has ticked these by now, so its next report is the first sync, whose dates nobody knows
});
// A friend ticked something in this guide. Once nobody is busy in it, the page around it loads it anew, and it opens where it was.
let touched=0,asked=0;for(const e of ['pointerdown','pointermove','wheel','keydown','touchstart','scroll'])addEventListener(e,()=>touched=Date.now(),{capture:true,passive:true});
const TAB='[role=tab][aria-selected=true],[aria-current=page],[aria-current=true]',nameOf=x=>x.id?'#'+CSS.escape(x.id):[...x.attributes].filter(a=>a.name.startsWith('data-')&&a.value&&a.value.length<80).map(a=>'['+a.name+'='+JSON.stringify(a.value)+']').join('');
window.addEventListener('message',e=>{
 if(e.source!==parent||e.data?.kind!=='your-media-dashboard-spot-v1')return;
 if(e.data.go){const g=e.data.go;for(const s of g.tabs||[])try{const x=document.querySelector(s);if(x&&!x.matches(TAB))x.click()}catch{}
  setTimeout(()=>{scrollTo(0,g.top||0);for(const [id,y] of g.inner||[]){const x=document.getElementById(id);if(x)x.scrollTop=y}},60);return}
 clearTimeout(asked);(function wait(){const busy=Date.now()-touched<4000||[...document.querySelectorAll('dialog[open],[role=dialog]')].some(d=>d.getClientRects().length);
  if(busy&&document.visibilityState==='visible'&&!e.data.now){asked=setTimeout(wait,1000);return}
  parent.postMessage({kind:'your-media-dashboard-spot-v1',top:scrollY,tabs:[...document.querySelectorAll(TAB)].map(nameOf).filter(Boolean).slice(0,6),inner:[...document.querySelectorAll('[id]')].filter(x=>x.scrollTop>0&&x!==document.documentElement&&x!==document.body).slice(0,6).map(x=>[x.id,x.scrollTop])},'*');
 })();
});
// Older guides download a copy of themselves with the artwork inside. Keep that artwork here too.
const makeUrl=URL.createObjectURL.bind(URL);
URL.createObjectURL=blob=>{
 if(blob instanceof Blob&&/^text\/html/.test(blob.type))blob.text().then(text=>{
  const slot=new DOMParser().parseFromString(text,'text/html').querySelector('script#hero-art-data'),art=slot&&JSON.parse(slot.textContent||'{}');
  if(art&&art.savedAt)return window.MediaDashboardGuide.saveArt(art);
 }).catch(()=>{});
 return makeUrl(blob);
};
// Rounded down, as in the guides themselves: 100% only ever means finished.
const clamp=n=>Math.min(100,Math.max(0,Math.floor(n+1e-9)));
function pctText(value){
 if(value===null||value===undefined)return null;
 const m=String(value).match(/(?:^|\s)(\d{1,3})(?:\.\d+)?\s*%/);
 return m?clamp(Number(m[1])):null;
}
function pct(s){
 const el=document.getElementById(s);if(!el)return null;
 const p=pctText(el.textContent||'');
 if(p!==null)return p;
 const m=(el.textContent||'').trim().match(/^(\d{1,3})$/);
 return m?clamp(Number(m[1])):null;
}
function ratio(s){
 const el=document.getElementById(s);if(!el)return null;
 const m=(el.textContent||'').match(/(\d+)\s*(?:\/|of)\s*(\d+)/i);
 return m?{done:+m[1],total:+m[2]}:null;
}
const valid=x=>x && Number.isSafeInteger(x.done) && Number.isSafeInteger(x.total) &&
 x.done>=0 && x.total>0 && x.done<=x.total && x.total<=100000 ? x:null;
function tvEpisodes(){
 const marker=document.querySelector('[data-media-progress="episodes"]');
 if(marker){const marked=valid({done:Number(marker.dataset.completed),total:Number(marker.dataset.total)});if(marked)return marked}
 const cards=[...document.querySelectorAll('[data-episode]')];
 if(cards.length){
  const seen=new Set();let done=0,total=0;
  for(const card of cards){
   const id=card.getAttribute('data-episode');
   const box=card.querySelector('input[type="checkbox"][data-check],input[type="checkbox"]');
   if(!id||seen.has(id)||!box)continue;
   seen.add(id);total++;if(box.checked)done++;
  }
  const counts=valid({done,total});if(counts)return counts;
 }
 const watched=document.getElementById('watched-count');
 const totalEl=document.getElementById('episode-total');
 if(watched&&totalEl){return valid({done:Number(watched.textContent.trim()),total:Number(totalEl.textContent.trim())})}
 return null;
}
function gameFallback(){
 // Explicit optional markers for new guides; never guess from unrelated percentages.
 for(const el of document.querySelectorAll('[data-media-progress="game"],[data-media-progress="core"]')){
   const core=valid({done:Number(el.dataset.completed),total:Number(el.dataset.total)});
   const direct=el.dataset.percent;
   const percent=direct!==undefined && direct!=='' && Number.isFinite(Number(direct))
     ?clamp(Number(direct)) : pctText(el.textContent||'');
   if(percent!==null)return {core,percent};
   if(core)return {core,percent:clamp(100*core.done/core.total)};
 }
 // Common, explicitly named live game completion labels (not decorative '100% guide' text).
 for(const id of ['core-percent','corePercent','core-percentage','corePercentage',
                    'game-percent','gamePercent','game-progress-percent',
                    'completion-percent','completionPercent','overall-percent','overallPercent','overall-pct']){
   const el=document.getElementById(id);
   if(!el)continue;
   const value=pct(id);
   if(value!==null)return {core:null,percent:value};
 }
 // Accessible progress gauges can expose a percent even when the page has no counter text.
 for(const el of document.querySelectorAll('[role="progressbar"],progress')){
   const description=[el.getAttribute('aria-label'),el.id,el.getAttribute('data-media-progress')].filter(Boolean).join(' ');
   if(!/(core|overall|game|completion)/i.test(description)||/(optional|bonus|archive)/i.test(description))continue;
   const now=Number(el.getAttribute('aria-valuenow') ?? el.value);
   const max=Number(el.getAttribute('aria-valuemax') ?? el.max ?? 100);
   if(Number.isFinite(now)&&Number.isFinite(max)&&max>0&&now>=0&&now<=max)
     return {core:null,percent:clamp(100*now/max)};
 }
 return null;
}
// Custom guide Gamerscore, not official Xbox achievements. Read the LIVE earned
// score after the guide has calculated checked objectives; never assume 1000G.
// ATS uses a fractional, tenths-of-a-point score. It exports the live earned
// results through a read-only public method; no changes to the guide are needed.
// STANDARD GAMERSCORE CONTRACT — independent of HTML layout, objective IDs, and game.
// Guides can call localStorage.setItem('gamerscore', JSON.stringify({...})) after
// every change. The adapter rewrites localStorage to private server-backed storage.
// Alternatively call window.MediaDashboardGamerscore.publish({...}) directly.
// No scanning arbitrary JSON files, DOM text or unsupported score formats.
function standardGamerscoreReading(){
 if(mediaType!=='games')return null;
 const raw=memory['media-dashboard-gamerscore-v1'] ?? memory.gamerscore;
 if(typeof raw!=='string' || raw.length>1800000)return null;
 let value;try{value=JSON.parse(raw)}catch{return null}
 if(!value || typeof value!=='object' || Array.isArray(value))return null;
 const earned=value.earned, total=value.total;
 if(!thousandthValue(earned,1000000)||!thousandthValue(total,1000000)||total<=0||earned>total)return null;
 let achievements=null;
 if('achievements' in value){
  if(!Array.isArray(value.achievements)||value.achievements.length>10000)return null;
  const out=[],seen=new Set();
  for(const entry of value.achievements){
   if(!entry||typeof entry!=='object'||typeof entry.id!=='string'||!entry.id.trim()||entry.id.length>140||
      typeof entry.title!=='string'||!entry.title.trim()||entry.title.length>300||
      !thousandthValue(entry.points,100000)||seen.has(entry.id))return null;
   seen.add(entry.id);
   // Entries can represent all objectives (earned:false), or just earned ones.
   if(entry.earned===false||entry.completed===false)continue;
   const a={id:entry.id,title:entry.title,points:Math.round(entry.points*1000)/1000};
   const at=entry.earnedAt??entry.completedAt;
   if(typeof at==='string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(at))a.earnedAt=at;
   out.push(a);
  }
  achievements=out;
 }
 let core=null,corePct=null;
 const counts=value.objectives;
 if(counts&&typeof counts==='object'){
  core=valid({done:counts.completed,total:counts.total});
  if(core)corePct=clamp(100*core.done/core.total);
 }
 if(corePct===null && value.percent!==undefined && typeof value.percent==='number' && Number.isFinite(value.percent) && value.percent>=0 && value.percent<=100)
  corePct=clamp(value.percent);
 return {score:{earned:Math.round(earned*1000)/1000,total:Math.round(total*1000)/1000},achievements,core,corePct};
}

function atsReading(){
 if(mediaType!=='games' || !window.ATSLongHaul || typeof window.ATSLongHaul.export!=='function')return null;
 try{
  const record=window.ATSLongHaul.export();
  return record && record.kind==='ATS-THE-LONG-HAUL' && Array.isArray(record.scoreRecords) && record.scoreRecords.length<=2000?record:null;
 }catch(_){return null}
}
// Automobili Lamborghini publishes an official-in-guide progress snapshot,
// including earned custom G and the signed objective catalog.
function lamborghiniReading(){
 if(mediaType!=='games' || !window.AutomobiliLamborghiniAchievements ||
    typeof window.AutomobiliLamborghiniAchievements.getState!=='function')return null;
 try{
  const snap=window.AutomobiliLamborghiniAchievements.getState();
  if(!snap || !Array.isArray(snap.achievements) || snap.achievements.length>2000)return null;
  return snap;
 }catch(_){return null}
}
// Alfa Romeo Racing Italiano provides a scored manifest and a live checkbox ledger.
// The catalog's "completed" values are static defaults: NEVER use them for earned G.
function alfaReading(){
 if(mediaType!=='games')return null;
 const node=document.getElementById('gamerscore-data');
 if(!node || !document.getElementById('total-score'))return null;
 try{
  const manifest=JSON.parse(node.textContent||'{}'),list=manifest.objectives;
  if(!Array.isArray(list) || list.length<1 || list.length>2000)return null;
  const total=Number(manifest.totalGamerscore);
  if(!Number.isFinite(total) || total<=0 || total>1000000)return null;
  let earned=0,coreEarned=0,coreTotal=0,optionalEarned=0,optionalTotal=0;
  let coreDone=0,coreCount=0,optionalDone=0,optionalCount=0;
  const achievements=[],seen=new Set();let catalogSum=0;
  for(const entry of list){
   if(!entry || typeof entry.id!=='string' || entry.id.length<1 || entry.id.length>140 || seen.has(entry.id) ||
     typeof entry.title!=='string' || !entry.title.trim() || entry.title.length>300 || !tenthValue(entry.gamerscore,100000))return null;
   seen.add(entry.id);catalogSum+=entry.gamerscore;
   const checkbox=document.getElementById('check-'+entry.id);
   if(!(checkbox instanceof HTMLInputElement) || checkbox.type!=='checkbox')return null;
   const checked=checkbox.checked,optional=entry.kind==='optional';
   if(optional){optionalTotal+=entry.gamerscore;optionalCount++}else{coreTotal+=entry.gamerscore;coreCount++}
   if(checked){
    earned+=entry.gamerscore;
    if(optional){optionalEarned+=entry.gamerscore;optionalDone++}else{coreEarned+=entry.gamerscore;coreDone++}
    achievements.push({id:entry.id,title:entry.title,points:entry.gamerscore});
   }
  }
  if(Math.abs(catalogSum-total)>0.000001)return null;
  return {earned:Math.round(earned*1000)/1000,total,achievements,
    core:{done:coreDone,total:coreCount}, optional:{done:optionalDone,total:optionalCount},
    corePct:coreTotal?clamp(100*coreEarned/coreTotal):null,
    optionalPct:optionalTotal?clamp(100*optionalEarned/optionalTotal):null};
 }catch(_){return null}
}
function thousandthValue(value,limit){
 return typeof value==='number' && Number.isFinite(value) && value>=0 && value<=limit &&
   Math.abs(value*1000-Math.round(value*1000))<0.000001;
}
const tenthValue=thousandthValue;
function gamerscoreReading(ats,lamb,alfa,standard){
 if(mediaType!=='games')return null;
 if(standard)return standard.score;
 if(ats){
  const totals=ats.totals||{};
  const earned=totals.earnedGamerscore,possible=totals.possibleGamerscore;
  if(tenthValue(earned,1000000)&&tenthValue(possible,1000000)&&possible>0&&earned<=possible)
   return {earned:Math.round(earned*1000)/1000,total:Math.round(possible*1000)/1000};
 }
 if(alfa)return {earned:alfa.earned,total:alfa.total};
 if(lamb){
  const earned=lamb.gamerscoreEarned,possible=lamb.gamerscoreTotal;
  if(tenthValue(earned,1000000)&&tenthValue(possible,1000000)&&possible>0&&earned<=possible)
   return {earned:Math.round(earned*1000)/1000,total:Math.round(possible*1000)/1000};
 }
 // Future guides may use an explicit, independently updated score marker.
 const marker=document.querySelector('[data-media-gamerscore]');
 if(marker){
  const earned=Number(marker.getAttribute('data-earned'));
  const possible=Number(marker.getAttribute('data-total'));
  if(tenthValue(earned,1000000)&&tenthValue(possible,1000000)&&possible>0&&earned<=possible)
    return {earned,total:possible};
 }
 // Some guides expose a numeric live G counter and explicit denominator.
 const atsCounter=document.getElementById('gamerscoreEarned');
 if(atsCounter){
  const number=Number((atsCounter.textContent||'').replace(/[,\s]/g,''));
  const max=document.querySelector('.score-main span');
  const cap=max?(max.textContent||'').match(/([\d,]+(?:\.\d+)?)\s*G/i):null;
  const total=cap?Number(cap[1].replace(/,/g,'')):null;
  if(tenthValue(number,1000000)&&tenthValue(total,1000000)&&total>0&&number<=total)
   return {earned:Math.round(number*10)/10,total};
 }
 // The supplied Arkham 1000G HTML supplies these two live widgets.
 const earnedEl=document.getElementById('gs-earned');
 const meter=document.getElementById('gs-meter');
 if(earnedEl&&meter){
  const earned=Number((earnedEl.textContent||'').replace(/[,\s]/g,''));
  const total=Number(meter.max);
  if(Number.isSafeInteger(earned)&&Number.isSafeInteger(total)&&total>0&&total<=1000000&&earned>=0&&earned<=total)
    return {earned,total};
 }
 return null;
}
function achievementsReading(ats,lamb,alfa,standard){
 if(mediaType!=='games')return null;
 if(standard && standard.achievements!==null)return standard.achievements;
 if(ats){
  const out=[],seen=new Set();
  for(const entry of ats.scoreRecords){
   if(!entry || typeof entry.id!=='string' || !entry.id.length || entry.id.length>140 || seen.has(entry.id))return null;
   seen.add(entry.id);
   if(entry.completed!==true)continue;
   const points=Number(entry.earnedGamerscore),name=String(entry.objective||entry.heading||'').trim();
   if(!tenthValue(points,100000) || !name || name.length>300)return null;
   out.push({id:entry.id,title:name,points:Math.round(points*1000)/1000});
  }
  const award=ats.finalAward;
  if(award && award.completed===true){
   const points=Number(award.earnedGamerscore);
   if(!tenthValue(points,100000) || seen.has('ats-finale-campaign-master'))return null;
   out.push({id:'ats-finale-campaign-master',title:'The Long Haul — Campaign Master',points:Math.round(points*1000)/1000});
  }
  return out;
 }
 if(alfa)return alfa.achievements;
 if(lamb){
  const result=[],seen=new Set();
  for(const entry of lamb.achievements){
   if(!entry || typeof entry.id!=='string' || !entry.id || entry.id.length>140 || seen.has(entry.id))return null;
   seen.add(entry.id);
   if(entry.earned!==true)continue;
   const points=entry.gamerscore,title=String(entry.title||'').trim();
   if(!tenthValue(points,100000) || !title || title.length>300)return null;
   result.push({id:entry.id,title,points:Math.round(points*1000)/1000});
  }
  return result;
 }
 const node=document.getElementById('arkham-gamerscore-manifest') || document.querySelector('script[type="application/json"][data-media-achievements]');
 if(!node)return null;
 let catalog;
 try{catalog=JSON.parse(node.textContent||'{}')}catch{return null}
 if(!Array.isArray(catalog.objectives) || catalog.objectives.length>2000)return null;
 const checked=new Set();
 for(const box of document.querySelectorAll('input[type="checkbox"][data-core],input[type="checkbox"][data-opt]')){
  if(box.checked)checked.add(box.dataset.core||box.dataset.opt);
 }
 const out=[],ids=new Set();
 for(const entry of catalog.objectives){
  if(!entry || typeof entry.id!=='string' || ids.has(entry.id) || entry.id.length>140 || typeof entry.title!=='string' || entry.title.length>300 || !Number.isSafeInteger(entry.gamerscore) || entry.gamerscore<0 || entry.gamerscore>100000) return null;
  ids.add(entry.id);
  if(checked.has(entry.id))out.push({id:entry.id,title:entry.title,points:entry.gamerscore});
 }
 return out;
}
function report(){
 let core=null,optional=null,episodes=null,mode=null,corePct=null,optPct=null;
 if(mediaType==='games' && document.getElementById('core-done') && document.getElementById('core-tab-count')){
   mode='arkham';core=ratio('core-tab-count');optional=ratio('opt-tab-count');
   corePct=core?.total?clamp(100*core.done/core.total):null;
   optPct=optional?.total?clamp(100*optional.done/optional.total):null;
 }else if(mediaType==='games' && document.getElementById('corePct') && document.getElementById('coreRatio')){
   mode='redout';core=ratio('coreRatio');optional=ratio('optionalRatio');
   corePct=pct('corePct');optPct=pct('optionalPct');
 }else if(mediaType==='games' && document.getElementById('core-pct') && document.getElementById('core-count')){
   mode='risk';core=ratio('core-count');optional=ratio('opt-count');
   corePct=pct('core-pct');optPct=pct('opt-pct');
 }else if(mediaType==='games'){
   const fallback=gameFallback();
   if(fallback){mode='game';core=fallback.core;corePct=fallback.percent}
 }else if(mediaType==='shows'){
   episodes=tvEpisodes();if(episodes)mode='episodes';
 }
 core=valid(core);optional=valid(optional);episodes=valid(episodes);
 // If the guide has no recognised LIVE progress reading, save its checkmarks but
 // clearly signal that the dashboard cannot determine a completion percentage.
 if(mediaType==='games' && (corePct===null||!Number.isInteger(corePct)))mode=null;
 const standard=standardGamerscoreReading();
 const ats=standard?null:atsReading();
 const lamb=standard?null:lamborghiniReading();
 const alfa=standard?null:alfaReading();
 const score=gamerscoreReading(ats,lamb,alfa,standard);
 const achievements=achievementsReading(ats,lamb,alfa,standard);
 if(standard && mediaType==='games'){
  mode='game';
  if(standard.core){core=standard.core;corePct=standard.corePct}
  else if(standard.corePct!==null)corePct=standard.corePct;
 }
 if(alfa && mediaType==='games'){
  mode='game';core=valid(alfa.core);optional=valid(alfa.optional);
  corePct=alfa.corePct;optPct=alfa.optionalPct;
 }
 // A valid score should save even when the guide's percentage format is unknown.
 if(lamb && mediaType==='games' && Number.isFinite(lamb.completionPercent) &&
     lamb.completionPercent>=0 && lamb.completionPercent<=100){
  mode='game';corePct=clamp(lamb.completionPercent);
 }
 if(ats && mediaType==='games' && !mode && ats.totals &&
    Number.isFinite(ats.totals.completedObjectives) &&
    Number.isFinite(ats.totals.originalObjectives) && ats.totals.originalObjectives>0){
  mode='game';corePct=clamp(100*ats.totals.completedObjectives/ats.totals.originalObjectives);
 }
 if(score && !mode && mediaType==='games')mode='game';
 const progress=mode?{mode,core,core_pct:corePct,optional,optional_pct:optPct,episodes,
   episodes_pct:episodes?clamp(episodes.done*100/episodes.total):null,
   ...(score?{gamerscore:score}:{}),
   ...(achievements!==null?{achievements}:{})}:null;
 parent.postMessage({kind:'your-media-dashboard-guide-progress-v1',storage:memory,progress,play:heard,wiped:Date.now()-emptied<120000,adapterVersion:'5.1',provider:standard?'gamerscore-contract':(memory['media-dashboard-gamerscore-v1'] || memory.gamerscore)?'invalid-gamerscore-payload':alfa?'alfa':ats?'ats':lamb?'lamborghini':score?'generic-score':mode||'unknown'},'*');
}
function queue(){clearTimeout(debounce);debounce=setTimeout(report,180)}
// A guide that is emptied isn't somebody unticking a lot, and only the guide knows which. So the last press on something like Reset is noted.
let emptied=0;const wipes=/\b(reset|restart|wipe|erase|start (?:again|over|fresh|anew)|new game|(?:clear|delete|remove|forget) (?:all|everything|my|the|progress|tracker|ticks))\b/i;
addEventListener('click',e=>{const b=e.target?.closest?.('button,a,[role=button],[role=menuitem],input,label,summary');if(!b||b.matches('[data-art]'))return;
 if(wipes.test([b.textContent,b.value,b.title,b.getAttribute('aria-label')].join(' ').slice(0,300))||/(^|[-_])(reset|wipe|rst)([-_]|$)/i.test([b.id,...Object.values(b.dataset)].join(' ').slice(0,200).replace(/ /g,'-')))emptied=Date.now()},true);
window.MediaDashboardGamerscore=Object.freeze({
 publish(payload){
  try{memory['media-dashboard-gamerscore-v1']=JSON.stringify(payload);queue();return true}
  catch(_){return false}
 }
});
// The guide's own pop-ups: on, unless Your Overlay is there to show them over the game. That is only where the guide's switch
// starts. Once somebody flips it, it stays the way they left it, whatever happens to the overlay.
const POPS='media-dashboard-popups-v1',popupsOn=__POPUPS_ON__,flips={};
function popSwitch(text){
 if(mediaType!=='games')return null;
 try{const o=JSON.parse(text);if(!o||typeof o!=='object'||Array.isArray(o))return null;
  const name=['notify','notifications','showNotifications','showToasts','toasts'].find(n=>typeof o[n]==='boolean');return name?{o,name,on:o[name]}:null}catch(_){return null}
}
window.guideStore={
 getItem(k){
  k=String(k);if(!Object.prototype.hasOwnProperty.call(memory,k))return null;
  const s=k===POPS?null:popSwitch(memory[k]);if(!s)return memory[k];
  if(!memory[POPS])memory[POPS]=s.on?'"start"':'"chosen"';   // from before this existed: off can only have been a choice
  if(memory[POPS]!=='"chosen"'&&s.on!==popupsOn){s.o[s.name]=s.on=popupsOn;memory[k]=JSON.stringify(s.o)}
  flips[k]=s.on;return memory[k];
 },
 setItem(k,v){
  k=String(k);v=String(v);const s=k===POPS?null:popSwitch(v);
  if(s){if(k in flips&&flips[k]!==s.on)memory[POPS]='"chosen"';else if(!memory[POPS])memory[POPS]='"start"';flips[k]=s.on}
  memory[k]=v;queue();
 },
 removeItem(k){k=String(k);if(String(memory[k]??'').length>60)emptied=Date.now();delete memory[k];queue()},  // short ones are only guides trying out whether they can keep anything
 clear(){for(const k of Object.keys(memory))delete memory[k];emptied=Date.now();queue()},
 key(n){return Object.keys(memory)[n]??null},
 get length(){return Object.keys(memory).length}
};
// The guide's own code stays exactly as written, so a copy it saves of itself also works outside the dashboard.
try{Object.defineProperty(window,'localStorage',{configurable:true,get:()=>window.guideStore})}catch(_){}
window.addEventListener('DOMContentLoaded',()=>{
 document.addEventListener('change',queue,true);
 document.addEventListener('input',queue,true);
 for(const action of ['al64:achievement-unlocked','al64:achievement-revoked','al64:progress-updated','al64:progress-reset'])
   window.addEventListener(action,queue);
 // Report programmatically updated percentages too, not only checkbox events.
 const observer=new MutationObserver(queue);
 observer.observe(document.body,{subtree:true,childList:true,characterData:true,
   attributes:true,attributeFilter:['aria-valuenow','data-completed','data-total','data-earned','data-percent','value']});
 setTimeout(report,300);
},{once:true});
})();
</script>"""

def adapted_guide_page(payload, row):
    if b'<html' not in payload[:3000].lower():
        return payload
    try: page=guides.renew(payload.decode('utf-8'))
    except UnicodeDecodeError: return payload
    initial=json.loads(row['guide_state'] or '{}')
    state_b64=base64.b64encode(json.dumps(initial,ensure_ascii=False).encode('utf-8')).decode('ascii')
    follows=None
    if PROFILE.on('achievements'):
        with db() as c:guide,rows=steam_rows(c,row)
        if guide:follows=[{k:r[k] for k in ('api','id','at')} for r in rows]
    js=GUIDE_BRIDGE_JS.replace('__STATE_BASE64__',state_b64).replace('__MEDIA_GUIDE_TYPE__',row['type']).replace('__POPUPS_ON__','false' if PROFILE.on('overlay') and not PROFILE.get().get('overlay_off') else 'true').replace('__STEAM_JSON__',json.dumps(follows).replace('<','\\u003c'))
    # Before any of the guide's own scripts.
    page,count=re.subn(r'(?i)<head(\s[^>]*)?>',lambda m:m.group(0)+js,page,count=1)
    if not count:page=re.sub(r'(?i)<html(\s[^>]*)?>',lambda m:m.group(0)+js,page,count=1)
    return page.encode('utf-8')
