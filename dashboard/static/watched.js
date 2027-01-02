/* Your Media Dashboard: what you watched on Jellyfin, or in anything that tells Trakt. It waits in a list, "Was this you?", until you say so.
   Loaded before app.js; everything runs once app.js has started. */
'use strict';
let watchedList=null,watchedAsk=null,watchedTimer=0;  // watchedAsk: a sign-in that's under way
async function loadWatched(fresh){if(!names.movies&&!names.shows)return;try{const r=await api('/more/watched');watchedList=r}catch{return}const b=$('#watched-news');if(b)b.innerHTML=watchedBanner();watchedDraw();if(fresh&&state.page==='watched')moreAgain()}
const watchedDraw=()=>{const b=$('#watched-box');if(b&&!b.contains(document.activeElement?.matches?.('input:not([type=checkbox])')?document.activeElement:null))b.innerHTML=watchedBox()};
const watchedNew=()=>(watchedList?.groups||[]).filter(g=>!g.later);
const watchedBanner=()=>{const n=watchedNew();return n.length?passing('watched:'+n[0].id+n[0].rows.length,`<div class="make-note start-banner"><b>Was this you?</b><p>${n.slice(0,3).map(g=>H(g.title)).join(', ')}${n.length>3?` and ${fmt(n.length-3)} more`:''}</p><div class="make-actions"><button type="button" class="button button-primary" data-to="watched">Have a look</button></div></div>`):''};
const watchedDay=d=>d?longDate(d):'No date';
// "S1 E1 to E4" says more than four lines.
function watchedRows(g){
 if(g.kind==='movie')return watchedDay(g.date);
 const runs=[];for(const r of g.rows){const last=runs.at(-1);if(last&&last.s===r.season&&r.number===last.to+1)last.to=r.number;else if(!(last&&last.s===r.season&&last.to===r.number))runs.push({s:r.season,from:r.number,to:r.number})}
 return `${runs.slice(0,8).map(r=>`S${r.s??'?'} E${r.from}${r.to>r.from?` to E${r.to}`:''}`).join(', ')}${runs.length>8?'…':''} · ${watchedDay(g.date)}`;
}
MORE.watched={crumb:'Was this you?',can:()=>Boolean(names.movies||names.shows),open(){loadWatched(true)},
 draw(){
  const l=watchedList,on=l&&Object.values(l.services).some(s=>s.on),groups=l?.groups||[],now=groups.filter(g=>!g.later),later=groups.filter(g=>g.later);
  const row=g=>`<li class="was-you"><div><b>${H(g.title)}${g.year?` (${g.year})`:''}</b><span>${H(watchedRows(g))} · ${H(g.from)}${g.have?'':' · New to your library'}</span></div><div class="make-actions"><button type="button" class="button button-primary" data-was="yes" data-id="${H(g.id)}">Yes</button><button type="button" class="button button-outline" data-was="no" data-id="${H(g.id)}">Not me</button>${g.later?'':`<button type="button" class="button button-outline" data-was="later" data-id="${H(g.id)}">Ask me later</button>`}${g.kind==='episode'?`<button type="button" class="subtle-link" data-was="always" data-id="${H(g.id)}">Always me</button><button type="button" class="subtle-link" data-was="never" data-id="${H(g.id)}">Never me</button>`:''}</div></li>`;
  return `${moreBack('settings','Settings')}${heading('Was this you?','What was watched elsewhere. Nothing goes in until you say so.','✦ — WATCHED ELSEWHERE —')}<section class="panel">${!l?'<p class="small muted" role="status">Loading…</p>':!on&&!groups.length?'<p>Connect <b>Jellyfin</b> or <b>Trakt</b> first.</p><button type="button" class="button button-primary" data-to-settings="watched-box">Connect one</button>':`
  <div class="make-actions">${now.length>1?`<button type="button" class="button button-primary" data-was="yes" data-all>Yes to all ${fmt(now.length)}</button>`:''}<button type="button" class="button button-outline" data-was-look>Look again</button></div>
  ${now.length?`<ul class="was-list">${now.map(row).join('')}</ul>`:'<p>Nothing new.</p>'}
  ${later.length?`<h3>You said later</h3><ul class="was-list">${later.map(row).join('')}</ul>`:''}
  ${l.waits.length?`<h3>Waiting for an episode guide</h3><p class="small muted">These shows are in your library. Their episodes get ticked as soon as the show has an episode guide.</p><ul class="was-list">${l.waits.map(w=>{const i=state.items.find(x=>x.type==='shows'&&x.title===w.title);return `<li class="was-you"><div><b>${H(w.title)}</b><span>${fmt(w.n)} ${w.n===1?'episode':'episodes'}</span></div>${i?`<button type="button" class="button button-outline" data-make-episodes="${i.id}">Add its guide</button>`:''}</li>`}).join('')}</ul>`:''}`}</section>`;
 },
 click(hit){let b;
  if(b=hit('[data-was]'))busyButton(b,async()=>{const ids=b.hasAttribute('data-all')?watchedNew().map(g=>g.id):[b.dataset.id],a=b.dataset.was;watchedList=await morePost('watched/answer',{answer:a,ids});if(a==='yes'||a==='always')takeItems(await api('/items'));toast({yes:'In your library',no:'Left out',later:'It asks again later, when you look here',always:'Added. This show goes in by itself from now on',never:'Left out, and it won’t ask about this show again'}[a]);moreAgain()});
  else if(b=hit('[data-was-look]'))busyButton(b,async()=>{const r=await morePost('watched/look');watchedList=r;takeItems(await api('/items'));moreAgain();toast(r.new?`${entries(r.new)} found`:'Nothing new')});
 }};
// ---- connecting, in Settings
const WATCHED={jellyfin:{name:'Jellyfin',text:'What you watch on your own Jellyfin server.',form:'<label class="form-field"><span>Your server’s address</span><input name="url" autocomplete="off" spellcheck="false" placeholder="http://192.168.1.20:8096" required></label>'},
 trakt:{name:'Trakt',text:'What you watch in anything that tells Trakt, such as Stremio, Plex and Jellyfin.',form:`<ol class="quick-steps"><li data-trakt-step>${''}</li><li>Any name will do. As the redirect address, put <b>urn:ietf:wg:oauth:2.0:oob</b></li><li>Copy its Client ID and Client Secret here.</li></ol><label class="form-field"><span>Client ID</span><input name="id1" autocomplete="off" spellcheck="false" required></label><label class="form-field"><span>Client Secret</span><input name="id2" type="password" autocomplete="off" required></label>`}};
function watchedBox(){
 const head=`<h3>${mark('movies')} What you watch elsewhere <i class="fit">Optional</i></h3><p>Films and episodes you watched somewhere else go into a list, <b>Was this you?</b> Nothing is added until you say so. It only reads, and it never unticks anything or changes your dates and ratings.</p>`,l=watchedList;
 if(!l){setTimeout(()=>watchedList||loadWatched());return head+'<p class="small muted" role="status">Loading…</p>'}
 const row=k=>{const s=l.services[k],w=WATCHED[k],a=watchedAsk?.service===k?watchedAsk:null;
  return `<div class="watched-way"><div class="backup-to"><div><b>${w.name}</b> <i class="fit ${s.on?'':'fit-off'}">${s.on?'Connected':'Not set up'}</i><span>${s.on&&s.name?H(s.name)+'. ':''}${s.told?.why?H(s.told.why):s.on&&s.told?.away?H(s.told.away)+' It tries again by itself.':s.on&&s.told?`Looked ${H(agoText(s.told.at))}.`:w.text}</span></div>${s.on?`<button type="button" class="subtle-link danger" data-watched-off="${k}">Disconnect</button>`:a?'':`<button type="button" class="button button-outline" data-watched-start="${k}">Connect</button>`}</div>
  ${a?.code?`<div class="make-note"><p>${k==='jellyfin'?`In Jellyfin, open your own user’s settings and choose <b>Quick Connect</b>. Type this code there:`:`Open ${ext(a.page,'this page on Trakt')} and type this code there:`}</p><p class="watched-code">${H(a.code)}</p><p class="small muted" role="status">Waiting for you…</p><button type="button" class="button button-outline" data-watched-no>Cancel</button></div>`
  :a?`<form data-watched-form="${k}">${k==='trakt'?w.form.replace('<li data-trakt-step></li>',`<li>Sign in to Trakt, and make an app of your own on ${ext('https://trakt.tv/oauth/applications/new','its page for that')}.</li>`):w.form}<fieldset class="form-field"><legend>What should it look at?</legend><label class="tick"><input type="radio" name="all" value="" checked><span>What I watch from today</span></label><label class="tick"><input type="radio" name="all" value="1"><span>My whole history too</span></label></fieldset><div class="field-error" role="alert"></div><div class="make-actions"><button class="button button-primary">Connect</button><button type="button" class="button button-outline" data-watched-no>Cancel</button></div></form>`:''}</div>`};
 return `${head}${row('jellyfin')}${row('trakt')}<label class="tick switch-line"><input type="checkbox" role="switch" id="watched-auto" ${l.auto?'checked':''}><span><b>Add everything without asking</b><br>Only when nobody else watches with your sign-in.</span></label><div class="make-actions"><button type="button" class="button button-outline" data-to="watched">Was this you?${watchedNew().length?` (${fmt(watchedNew().length)})`:''}</button></div><p class="small muted">Your sign-ins stay on this PC, locked to your Windows account. What you send to Trakt is stored with Trakt. This uses Trakt’s service, but Trakt hasn’t endorsed or certified it.</p>`;
}
async function watchedWait(){
 clearTimeout(watchedTimer);const a=watchedAsk;if(!a?.code)return;
 try{const r=await morePost('watched/ready',{service:a.service,all:a.all});if(watchedAsk!==a)return;if(r.services){watchedAsk=null;watchedList=r;toast(WATCHED[a.service].name+' connected');watchedDraw();setTimeout(()=>loadWatched(true),4000);return}}
 catch(x){if(watchedAsk!==a)return;watchedAsk=null;toast(x.message,true);watchedDraw();return}
 watchedTimer=setTimeout(watchedWait,(a.every||5)*1000);
}
document.addEventListener('click',e=>{const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-watched-start]')){watchedAsk={service:b.dataset.watchedStart};watchedDraw();$('[data-watched-form] input')?.focus()}
 else if(hit('[data-watched-no]')){clearTimeout(watchedTimer);watchedAsk=null;document.activeElement?.blur();watchedDraw()}
 else if(b=hit('[data-watched-off]'))busyButton(b,async()=>{watchedList=await morePost('watched/off',{service:b.dataset.watchedOff});toast('Disconnected. What you added stays');watchedDraw()});
});
document.addEventListener('change',e=>{if(e.target.id!=='watched-auto')return;const t=e.target;morePost('watched/auto',{on:t.checked}).then(r=>{watchedList=r}).catch(x=>{t.checked=!t.checked;toast(x.message,true)})});
document.addEventListener('submit',e=>{const k=e.target.dataset?.watchedForm;if(!k)return;e.preventDefault();const f=e.target,v=n=>f.elements[n]?.value;
 busyButton(f.querySelector('button'),async()=>{const all=f.elements.all.value==='1',r=await morePost('watched/start',{service:k,url:v('url'),id:v('id1'),secret:v('id2')});watchedAsk={service:k,all,...r};document.activeElement?.blur();watchedDraw();watchedTimer=setTimeout(watchedWait,(r.every||3)*1000)})});
