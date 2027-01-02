/* The browser demo. It answers what the dashboard's own pages ask, from a made-up library that's in demo-data.js.
   Nothing is sent anywhere. What you change lasts until you refresh, or close the tab. */
'use strict';
(()=>{
 const D=window.DEMO,KEY='your-media-dashboard-demo',guide=document.currentScript.dataset.guide||'',GET='https://github.com/TomWhite95/YourMediaDashboard/releases/latest';
 const REAL=window.fetch.bind(window),H=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
 // ---- the made-up dates move along, so that there's always something from this week
 const DAY=864e5,today=new Date(),local=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`,gone=Math.round((Date.parse(local(today))-Date.parse(D.built))/DAY);
 const later=s=>{const t=new Date(Date.parse(s.slice(0,10))+gone*DAY).toISOString().slice(0,10);return t+s.slice(10)};
 const here=s=>new URL(s,document.baseURI).href;
 const moved=v=>typeof v==='string'?v.startsWith('static/')?here(v):(gone>0&&/^20\d\d-\d\d-\d\d(?:$|[T ])/.test(v)?later(v):v):Array.isArray(v)?v.map(moved):v&&typeof v==='object'?Object.fromEntries(Object.entries(v).map(([k,x])=>[/^20\d\d-\d\d-\d\d$/.test(k)&&gone>0?later(k):k,moved(x)])):v;
 // ---- what you changed: kept while you go to a guide and back, gone when you refresh
 let S=null;try{if(performance.getEntriesByType('navigation')[0]?.type==='reload')sessionStorage.removeItem(KEY);S=JSON.parse(sessionStorage.getItem(KEY)||'null')}catch{}
 if(!S||S.v!==D.version){const a=D.answers;S={v:D.version,items:moved(a['/items'].items),profile:moved(a['/profile']),next:9000,states:{},dares:moved(D.dares),achievements:moved(a['/achievements']),unlocks:moved(a['/unlocks'])}}
 const keep=()=>{try{sessionStorage.setItem(KEY,JSON.stringify(S))}catch{}};
 const stamp=()=>new Date().toISOString().slice(0,19).replace('T',' '),copy=x=>JSON.parse(JSON.stringify(x));
 // ---- what can't work here says what it does in the real thing
 const REASON=[[/^\/(steam|build\/steam)/,'Steam'],[/^\/more\/scan/,'Finding the games on your PC'],[/^\/more\/(code|sources|watched|takes)/,'Looking things up'],[/^\/(more\/backup|backup|export)/,'Backing up'],[/^\/(friends|friendsync|challenges|championships|more\/favour)/,'Linking up with friends'],
  [/^\/(lookup|several\/(?:find|search|look)|covers|art|next\/fill|episodes|retro|own\/)/,'Looking things up online'],[/^\/(builder|guides\/save|maps|items\/\d+\/play)/,'Reading a save'],[/^\/(guides|build|remake|voices|items\/\d+\/walkthrough|guide-builder)/,'Making and adding guides'],[/^\/(import|several)/,'Adding a whole list'],[/^\/(phone|control|update|password|logout|login)/,'That']];
 const cant=path=>`${REASON.find(([r])=>r.test(path))?.[1]||'That'} works in the real dashboard. This is only the demo.`;
 const fail=(status,error)=>({status,body:{error}}),ok=body=>({status:200,body});
 const mine=id=>S.items.find(i=>i.id===Number(id));
 const DEFAULT={theme:null};
 function item(method,id,d){
  const i=mine(id);if(!i)return fail(404,'That entry isn’t in the demo.');
  if(method==='DELETE'){S.items=S.items.filter(x=>x!==i);return ok({ok:true})}
  if(d.title)i.title=String(d.title).slice(0,300);if(d.type)i.type=d.type;
  for(const [k,v] of Object.entries(d.attrs||{}))if(v===''||v===null)delete i.attrs[k];else i.attrs[k]=String(v);
  if(d.image_data)i.cover=d.image_data;if(d.remove_cover||d.cover==='')i.cover=null;i.updated_at=stamp();return ok({item:copy(i)});
 }
 function progress(id,d){
  const i=mine(id);if(!i)return fail(404,'That entry isn’t in the demo.');S.states[id]=d.storage||{};i.guide_progress=d.progress||null;
  const got=d.progress?.achievements||[],had=S.achievements.achievements.filter(a=>a.id===i.id),name=x=>x.title,now=new Date().toISOString();
  const rest=S.achievements.achievements.filter(a=>a.id!==i.id),rows=got.map(x=>had.find(h=>h.achievement===name(x))||{id:i.id,title:i.title,cover:Boolean(i.cover),achievement:name(x),points:x.points,date:x.earnedAt||now});
  S.achievements.achievements=[...rows,...rest].sort((a,b)=>String(b.date).localeCompare(String(a.date)));
  const g=S.achievements.games.find(x=>x.id===i.id),score=d.progress?.gamerscore;if(g&&score){g.earned=score.earned;g.possible=score.total;S.achievements.earned=S.achievements.games.reduce((n,x)=>n+(x.earned||0),0)}
  return ok({ok:true});
 }
 function dares(method,id,d){
  const s=S.dares[id];if(method==='GET')return s?ok({dares:s,title:mine(id)?.title,picked:true}):ok({dares:null,title:mine(id)?.title,objectives:0,done:0,picked:true,kind:null,box:-1,boxes:[],often:[]});
  if(!s||!s.deck)return fail(400,'Dealing dares works in the real dashboard. In the demo, try the guide for Middle-earth: Shadow of Mordor.');
  if(d.do==='on'||d.do==='off'){s.on=d.do==='on';return ok({dares:s})}
  const next=wait=>{s.now=s.deck.length?{...s.deck.shift(),taken:false,ask:false,wait}:null};
  if(d.do==='press'&&s.now){const n=s.now;if(d.what==='swap'){next(1)}else if(d.what==='ignore'||d.what==='yes'&&!n.taken){n.taken=true;n.ask=d.what==='yes';n.wait=12}else if(d.what==='no'&&n.taken){n.ask=false}else{s.past.push({title:n.title,text:n.text,done:d.what==='yes'});if(d.what==='yes')s.done++;s.left--;next(20)}return ok({dares:s})}
  return ok({dares:s});
 }
 function profile(d){
  const p=S.profile;for(const [k,v] of Object.entries(d)){
   if(k==='theme')p.theme=!v||v==='creator'?null:{main:v.main,back:v.back};else if(k==='features')p.features={...p.features,...v};else if(v&&typeof v==='object'&&!Array.isArray(v)&&p[k]&&typeof p[k]==='object'&&!Array.isArray(p[k]))p[k]={...p[k],...v};else if(k!=='avatar')p[k]=v}
  if(typeof d.avatar==='string'&&d.avatar.startsWith('data:'))p.avatar=d.avatar;return ok(copy(p));
 }
 function answer(path,method,d){
  const [p,q]=path.split('?'),A=D.answers;let m;
  if(method==='GET'){
   if(p==='/items'){const t=new URLSearchParams(q||'').get('type');return ok({...A['/items'],items:copy(t?S.items.filter(i=>i.type===t):S.items)})}
   if(p==='/profile')return ok(copy(S.profile));if(p==='/achievements')return ok(copy(S.achievements));
   if(p==='/guide-progress')return ok({progress:Object.fromEntries(S.items.filter(i=>i.guide_progress).map(i=>[i.id,i.guide_progress]))});
   if(m=p.match(/^\/items\/(\d+)\/dares$/))return dares('GET',m[1],{});
   if(path in A)return ok(moved(A[path]));if(p in A)return ok(moved(A[p]));
   if(/^\/(friendsync|challenges)\/rev|^\/episodes\/rev/.test(p))return ok({rev:0});if(/^\/builder\/\d+\/quiet$/.test(p))return ok({on:false,can:false,asks:[]});
   return fail(400,cant(p));
  }
  if(p==='/items'&&method==='POST'){const i={id:S.next++,type:d.type,title:String(d.title||'').trim().slice(0,300),attrs:Object.fromEntries(Object.entries(d.attrs||{}).filter(([,v])=>v!==''&&v!=null).map(([k,v])=>[k,String(v)])),cover:d.image_data||null,hero:null,source_sheet:null,source_row:null,created_at:stamp(),updated_at:stamp(),walkthrough_file:false,achievement_kind:'',guide_progress:null};if(!i.title)return fail(400,'Give it a title first.');S.items.push(i);return ok({item:copy(i)})}
  if(m=p.match(/^\/items\/(\d+)$/))return item(method,m[1],d);if(m=p.match(/^\/items\/(\d+)\/guide-progress$/))return progress(m[1],d);if(m=p.match(/^\/items\/(\d+)\/dares$/))return dares('POST',m[1],d);
  if(p==='/profile')return profile(d);if(p==='/changes')return ok({ok:true});
  if(p==='/status')return ok(A['/status']);
  return fail(400,cant(p));
 }
 const asked=u=>{const s=String(u?.url||u);try{const x=new URL(s,location.href);const at=x.pathname.indexOf('/api/');return x.origin===location.origin&&at>=0?x.pathname.slice(at+4)+x.search:''}catch{return ''}};
 window.fetch=async(u,o={})=>{const path=asked(u);if(!path)return REAL(u,o);let d={};try{d=JSON.parse(o.body||'{}')}catch{}
  const method=(o.method||'GET').toUpperCase(),r=answer(path,method,d||{});if(method!=='GET')keep();await new Promise(ok=>setTimeout(ok,method==='GET'?0:120));return new Response(JSON.stringify(r.body),{status:r.status,headers:{'Content-Type':'application/json'}})};
 // ---- a small note, for what opens by itself
 let noted=0;const say=text=>{if(typeof toast==='function'){toast(text);return}const b=document.createElement('p');b.className='demo-note';b.setAttribute('role','status');b.textContent=text;document.body.append(b);clearTimeout(noted);noted=setTimeout(()=>b.remove(),6000)};
 Object.defineProperty(window,'demoGo',{set(u){say(cant(String(u).replace(/^\/?api/,'')))}});
 document.addEventListener('click',e=>{const a=e.target.closest?.('a[href]');if(!a)return;const h=a.getAttribute('href');if(/^\/?friends-walkthrough\//.test(h)){e.preventDefault();e.stopPropagation();say('A friend’s guide opens here in the real dashboard, to read along. This is only the demo.')}else if(/^\/?api\//.test(h)||/^\/?builder\//.test(h)){e.preventDefault();e.stopPropagation();say(cant(h.replace(/^\/?(api)?/,h.includes('builder')?'/':'')))}},true);
 // ---- dark mode and your own colours: worked out here, by the same code that guides use
 const sheets=new Map(),OWN=D.colours;
 async function dress(){
  const p=S.profile,dark=p.mode==='dark'||p.mode==='auto'&&matchMedia('(prefers-color-scheme:dark)').matches,pick=p.theme;document.documentElement.dataset.mode=p.mode;document.documentElement.style.colorScheme=dark?'dark':'light';
  for(const l of document.querySelectorAll('link[rel=stylesheet]')){
   const href=l.href.split('?')[0];if(/demo\.css$/.test(href))continue;let own=sheets.get(href);if(!own){own={text:REAL(href).then(r=>r.text()),style:null};sheets.set(href,own)}
   if(!dark&&!pick){if(own.style){l.media='';own.style.remove();own.style=null}continue}
   const text=await own.text,base=href.slice(0,href.lastIndexOf('/')+1),css=window.GuideLook.css(text,{dark,own:OWN,pick}).replace(/url\(\s*(['"]?)(?!data:|https?:|#|\/)([^'")]+)\1\s*\)/g,(_,q,u)=>`url("${new URL(u,base)}")`);
   if(!own.style){own.style=document.createElement('style');own.style.dataset.demo='1';l.after(own.style)}own.style.textContent=css;l.media='not all'}
 }
 window.demoDress=dress;
 // ---- the bar along the top
 const bar=()=>{
  const b=document.createElement('div');b.id='demo-bar';b.setAttribute('role','region');b.setAttribute('aria-label','About this demo');
  b.innerHTML=`<span><b>Demo.</b> <i>Everything here is made up. </i>Change what you like: refreshing puts it back.</span>${guide?'':'<button type="button" id="demo-pop">See a pop-up</button>'}<a href="${H(D.download||GET)}" target="_blank" rel="noopener">Download</a>`;document.body.prepend(b);document.documentElement.classList.add('has-demo');
  const high=()=>document.documentElement.style.setProperty('--demo',b.offsetHeight+'px');high();addEventListener('resize',high);
  b.querySelector('#demo-pop')?.addEventListener('click',()=>{const P=window.PopCard;if(!P)return;let box=document.getElementById('demo-pops');if(!box){const css=document.createElement('style');css.textContent=P.CSS;box=document.createElement('div');box.id='demo-pops';document.body.append(css,box)}box.replaceChildren();
   const card=P.make({title:'Look, No Hands',desc:'Try the dashboard in your browser',points:25,joke:'Over your game, it slides out just like this. Then it gets out of the way.',score:{before:110,after:135,total:1000},game:'Your Overlay',close(){card.go()}});box.append(card.el);setTimeout(()=>card.go(),9500)});
 };
 window.demoState=S;bar();
 if(guide){ // a guide of its own: with the ticks from this visit
  dress();const f=document.getElementById('guide-frame'),s=S.states[guide],info=D.guides[guide];
const src=new URL(f.dataset.src,document.baseURI).href,plain=()=>{f.src=src};
  if(s&&info)REAL(src).then(r=>r.text()).then(t=>{f.srcdoc=t.split(info.state).join(btoa(unescape(encodeURIComponent(JSON.stringify(s)))))}).catch(plain);else plain();
 }else{
  document.addEventListener('DOMContentLoaded',()=>{window.wearLook=()=>{dress()}});dress();matchMedia('(prefers-color-scheme:dark)').addEventListener('change',dress);
  try{if(typeof location!=='undefined'&&!location.hash)scrollTo(0,0)}catch{}
 }
})();
