/* Your Media Dashboard: how long a game takes to finish, next to how long it took you. The times come from IGDB, with your own free keys. Loaded
   before app.js; everything runs once app.js has started. */
'use strict';
let takes={on:false,takes:{}};
const TAKES_FEW=5;  // with fewer people than this it's only said, not sorted by
async function loadTakes(){if(!names.games)return;try{takes=await api('/more/takes')}catch{}}
const takesOf=i=>i?.type==='games'?takes.takes[i.id]||null:null;
// For sorting, and for "Something short": the story, or the next best thing.
const takesHours=i=>{const t=takesOf(i);return t&&t.people>=TAKES_FEW?t.story||t.extras||t.all||0:0};
const hltb=i=>ext(`https://howlongtobeat.com/?q=${encodeURIComponent(i.title)}`,'See it on HowLongToBeat');
const takesSay=h=>h<1?`${Math.round(h*60)} min`:`${fmt(Math.round(h*2)/2)} ${Math.round(h*2)/2===1?'hour':'hours'}`;
function takesBody(i){
 const t=takesOf(i),mine=Number(i.attrs.length)||0,done=isCompleted(i),rows=t?[['The story',t.story],['With extras',t.extras],['Everything',t.all]].filter(r=>r[1]):[];
 if(t?.maybe?.length)return `<div class="view-box"><b>Which one is it?</b><p class="small muted">More than one game has this name. Pick yours, to see how long it takes.</p><div class="make-actions">${t.maybe.map(m=>`<button type="button" class="button button-outline" data-takes-pick="${m.id}" data-for="${i.id}">${H(m.name)}${m.year?` (${m.year})`:''}</button>`).join('')}</div></div>`;
 if(!rows.length)return takes.on&&t?`<p class="small muted">Nobody has sent in how long this one takes yet. ${hltb(i)}</p>`:takes.on?'<p class="small muted" role="status">Looking up how long it takes…</p>':`<p class="small muted">${hltb(i)}</p>`;
 const near=rows.reduce((a,b)=>Math.abs(b[1]-mine)<Math.abs(a[1]-mine)?b:a);
 return `<div class="view-box takes"><b>How long it takes</b><dl>${rows.map(([k,h])=>`<div><dt>${k}</dt><dd>${takesSay(h)}</dd></div>`).join('')}</dl><p class="small muted">${done&&mine?`You took ${takesSay(mine)}. Most people take ${takesSay(near[1])} for ${near[0]==='Everything'?'everything':near[0]==='The story'?'the story':'the story with extras'}. `:''}From ${fmt(t.people)} ${t.people===1?'person':'people'}, on ${ext('https://www.igdb.com/','IGDB')}. ${hltb(i)}</p></div>`;
}
const takesBox=i=>i.type==='games'&&!state.samples?.includes(i.id)?`<div id="takes-box" data-takes="${i.id}">${takesBody(i)}</div>`:'';
const takesDraw=(id,html)=>{const b=$('#takes-box');if(b&&+b.dataset.takes===id)b.innerHTML=html};
async function takesFor(id,game){
 const i=state.items.find(x=>x.id===id);if(!i||i.type!=='games'||!takes.on||state.samples?.includes(id)||takes.takes[id]&&!game&&Date.now()/1000-takes.takes[id].asked<30*86400)return;
 try{const r=await morePost('takes/look',{item:id,...(game?{game}:{})});takes.takes[id]={...r.takes,asked:Date.now()/1000};
  takesDraw(id,takesBody(i))}
 catch(x){takesDraw(id,`<p class="small muted">${H(x.message)} ${hltb(i)}</p>`)}
}
let takesRun=null;
async function takesEverything(){
 if(takesRun){takesRun=null;return}const run=takesRun={n:0,of:0,got:0},list=state.items.filter(i=>i.type==='games'&&!state.samples?.includes(i.id)&&!takes.takes[i.id]);run.of=list.length;
 for(const i of list){if(takesRun!==run)return;run.n++;const b=$('#takes-all');if(b)b.textContent=`${fmt(run.n)} of ${fmt(run.of)} · Stop`;
  try{const r=await morePost('takes/look',{item:i.id});takes.takes[i.id]={...r.takes,asked:Date.now()/1000};if(r.takes.people)run.got++}catch(x){toast(x.message,true);break}
  await new Promise(ok=>setTimeout(ok,700))}
 if(takesRun===run){takesRun=null;toast(run.of?`Done. ${entries(run.got)} with a time`:'You have them all');const b=$('#takes-all');if(b)b.textContent='Look up the rest'}
}
const takesSettings=()=>`<p>Shows how long a game takes: the story, with extras, and everything. <b>Something short</b> uses it too, and you can sort by it. Your own hours are never changed.</p>${takes.on?`<p><i class="fit">Connected</i></p><div class="make-actions"><button type="button" class="button button-outline" id="takes-all">${takesRun?'Stop':'Look up all my games'}</button><button type="button" class="subtle-link danger" id="takes-off">Disconnect</button></div><p class="small muted">A game you open is looked up by itself. Times are kept for a month.</p>`
 :`<ol class="quick-steps"><li>Sign in at ${ext('https://dev.twitch.tv/console/apps/create','Twitch’s developer page')}. IGDB belongs to Twitch, and it wants two-step sign-in switched on.</li><li>Make an application. Any name will do, with <b>http://localhost</b> as the redirect address.</li><li>Open it, press <b>New Secret</b>, and copy both here.</li></ol><form id="takes-form"><label class="form-field"><span>Client ID</span><input name="client" autocomplete="off" spellcheck="false" required></label><label class="form-field"><span>Client Secret</span><input name="secret" type="password" autocomplete="off" required></label><div class="field-error" role="alert"></div><button class="button button-primary">Connect</button></form><p class="small muted">It’s free for personal use. Both stay on this PC, locked to your Windows account.</p>`}`;
document.addEventListener('click',e=>{const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-takes-pick]'))takesFor(+b.dataset.for,+b.dataset.takesPick);
 else if(hit('#takes-all'))takesEverything();
 else if(b=hit('#takes-off'))busyButton(b,async()=>{await morePost('takes/disconnect');takes.on=false;render()});
});
document.addEventListener('submit',e=>{
 if(e.target.id!=='takes-form')return;e.preventDefault();const f=e.target,b=f.querySelector('button'),say=f.querySelector('.field-error');say.textContent='';b.disabled=true;
 morePost('takes/connect',{id:f.elements.client.value,secret:f.elements.secret.value}).then(()=>{takes.on=true;toast('Connected');render()}).catch(x=>{say.textContent=x.message;b.disabled=false});
});
