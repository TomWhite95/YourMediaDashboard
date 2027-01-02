/* Your Media Dashboard: guides for all your Steam games in one go. The making happens in the background on this PC; see bulk.py. */
'use strict';
let lots=null,lotJob=null,lotTimer=0,lotPace=[],lotView={off:new Set(),q:'',which:'all',redo:false,type:'',voice:'',online:false,art:true,more:100,error:''};
async function loadLots(){try{lots=await api('/build/steam');lotJob=lots.job;lotView.off=new Set(lots.games.filter(g=>g.none).map(g=>g.id))}catch(e){lots={error:e.message}}jobBar();if(state.page==='steam-guides')render();watchLots()}
const lotGames=()=>{const by=new Map(state.items.map(i=>[i.id,i]));return lots.games.filter(g=>by.has(g.id)&&(!g.guide||lotView.redo&&g.guide==='bulk')).map(g=>({...by.get(g.id),none:g.none,again:!!g.guide}))};
const LOT_SHOWS={all:['All',()=>true],played:['Played',i=>Number(i.attrs.length)>0],active:['In-Progress',i=>statusBase(i.attrs.status)==='In-Progress'],done:['Completed',i=>isCompleted(i)],unplayed:['Not played',i=>!(Number(i.attrs.length)>0)]};
const lotShown=()=>{const q=lotView.q.trim().toLowerCase();return lotGames().filter(i=>LOT_SHOWS[lotView.which][1](i)&&(!q||i.title.toLowerCase().includes(q)))};
const lotPicked=()=>lotGames().filter(i=>!lotView.off.has(i.id));
const lotType=()=>lotView.type||lots.choice.type,lotVoice=()=>lotView.voice||(lots.voices.some(v=>v.id===lots.choice.voice)?lots.choice.voice:'neutral');
const lotList=list=>`<ul class="lot-names">${list.slice(0,300).map(g=>`<li><button type="button" class="subtle-link" data-entry="${g.id}">${H(g.title)}</button></li>`).join('')}</ul>`;

function lotsPage(){
 const top=heading('Guides for your Steam games','Choose the style once, and every Steam game in your library gets a guide. No AI needed.','✦ — ALL AT ONCE —');
 if(!lots){if(!loadLots.busy){loadLots.busy=true;loadLots().finally(()=>loadLots.busy=false)}return `${top}<p class="small muted">Looking at your games…</p>`}
 if(lots.error)return `${top}<p class="field-error">${H(lots.error)}</p>`;
 if(!lots.ready)return `${top}<section class="panel make-part"><h2>Connect Steam first</h2><p>The achievements come from Steam’s own lists. Connecting is optional, and this app never sees your password.</p><button type="button" class="button button-primary" data-to="steam">Connect Steam</button></section>`;
 if(!lots.games.length)return `${top}<section class="panel make-part"><h2>No Steam games here yet</h2><p>Add some of your Steam games first. Then come back, and they all get a guide.</p><button type="button" class="button button-primary" data-to="steam">Add from Steam</button></section>`;
 if(lotJob?.left)return `${top}<div id="lot-now">${lotNow()}</div>`;
 const free=lotGames(),kept=lots.games.filter(g=>g.guide==='own').length,ours=lots.games.filter(g=>g.guide==='bulk').length;
 return `${top}<div id="lots">${lotResult()}
 <section class="panel make-part"><h2>1. The style</h2><p class="tick-title">What goes in</p>${guideCards('lot-type',lots.types,lotType())}<p class="tick-title">How the pop-ups sound</p>${voicePick('lot-voice',lots.voices,lotVoice())}
 <label class="tick"><input type="checkbox" id="lot-art" ${lotView.art?'checked':''}><span><b>Add the wallpaper and logo from Steam.</b> Makes each guide about half a megabyte bigger.</span></label>
 <label class="tick"><input type="checkbox" id="lot-online" ${lotView.online?'checked':''}><span><b>Include online achievements.</b> Not every game has any.</span></label></section>
 <section class="panel make-part"><h2>2. Which games</h2>${kept?`<p>${fmt(kept)} ${kept===1?'game has':'games have'} a guide of your own already. ${kept===1?'That one is':'Those are'} never touched.</p>`:''}
 ${ours?`<label class="tick"><input type="checkbox" id="lot-redo" ${lotView.redo?'checked':''}><span><b>Make the ${fmt(ours)} I made here before again too</b>, in this style. Ticks and artwork stay.</span></label>`:''}
 ${free.length?`<div class="steam-tools"><div class="where-tabs" role="radiogroup" aria-label="Which games to show">${Object.entries(LOT_SHOWS).map(([k,[label,test]])=>`<label><input type="radio" name="lot-which" value="${k}" ${lotView.which===k?'checked':''}><span>${label} <b>${fmt(free.filter(test).length)}</b></span></label>`).join('')}</div><input type="search" id="lot-q" placeholder="Search" aria-label="Search these games" value="${H(lotView.q)}"></div><div id="lot-list">${lotRows()}</div>`:'<p><b>Every Steam game here has a guide.</b></p>'}</section>
 <div class="before-you-start"><b>Good to know</b><ul><li>Rules decide what goes in, without understanding the game, so expect a few odd picks. Change any guide afterwards: open <button type="button" class="subtle-link" data-to="build">Build without AI</button> and choose it there.</li><li>Steam doesn’t say which achievements are from DLC, or in what order they come. The ones most players have come first.</li><li>Each guide is worth 1000 G, and what you’ve unlocked on Steam already counts. Your Gamerscore may jump, and friends you’ve linked see that.</li><li>Games without achievements on Steam are skipped.</li></ul></div></div>`;
}
function lotRows(){
 const rows=lotShown(),picked=lotPicked(),all=rows.length&&rows.every(i=>!lotView.off.has(i.id)),minutes=Math.max(1,Math.round(picked.length*(lotView.art?3:2)/60));
 return `<div class="steam-all"><button type="button" class="button button-outline" id="lot-all" ${rows.length?'':'disabled'}>${all?'Untick':'Tick'} all ${fmt(rows.length)} shown</button><span class="small muted">${fmt(picked.length)} ticked</span></div>
 ${rows.length?`<ul class="steam-rows">${rows.slice(0,lotView.more).map(i=>`<li class="steam-row"><label class="tick"><input type="checkbox" data-lot="${i.id}" ${lotView.off.has(i.id)?'':'checked'}><span><b>${H(i.title)}</b></span></label><span class="steam-hours">${Number(i.attrs.length)>0?`${H(i.attrs.length)} h`:H(status(i))}</span>${i.none||i.again?`<div class="steam-note">${i.none?'Steam had no achievements for this one last time.':'Made here before.'}</div>`:''}</li>`).join('')}</ul>${rows.length>lotView.more?`<button type="button" class="subtle-link" id="lot-more">Show more (${fmt(rows.length-lotView.more)} left)</button>`:''}`:'<p class="small muted">Nothing here.</p>'}
 <div class="steam-save"><span class="small muted">${picked.length?`Takes about ${minutes===1?'a minute':`${fmt(minutes)} minutes`}. You can carry on meanwhile.`:''}</span><button type="button" class="button button-primary" id="lot-go" ${picked.length?'':'disabled'}>Make ${picked.length?fmt(picked.length)+' ':''}${picked.length===1?'guide':'guides'}</button><div class="field-error" role="alert">${H(lotView.error)}</div></div>`;
}
const lotPct=j=>Math.round(100*(j.total-j.left)/Math.max(1,j.total));
function lotLeft(j){const [from,to]=[lotPace.at(-8)||lotPace[0],lotPace.at(-1)],each=from&&to&&from[1]>to[1]?(to[0]-from[0])/(from[1]-to[1])/60000:0,left=each*j.left;return left?left<1.5?'about a minute left':`about ${fmt(Math.round(left))} minutes left`:''}
function lotNow(){
 const j=lotJob,left=lotLeft(j);return `<section class="panel make-part"><h2>Making your guides</h2><p><b>${fmt(j.total-j.left)} of ${fmt(j.total)}</b>${left?` · ${left}`:''}</p><span class="job-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${lotPct(j)}" aria-label="Making guides"><i style="width:${Math.max(lotPct(j),2)}%"></i></span>${j.stuck?`<p class="field-error">${H(j.stuck)} It tries again by itself.</p>`:''}<p class="small muted">You can use the rest of your dashboard. If you close it, this carries on the next time it runs.</p><button type="button" class="button button-outline" id="lot-stop">Stop here</button></section>`;
}
function lotResult(){
 const j=lotJob;if(!j?.at||j.closed||!j.made&&!j.none.length&&!j.failed.length)return '';
 return `<section class="panel make-part" id="lot-done"><h2>✓ ${fmt(j.made)} ${j.made===1?'guide':'guides'} made</h2>${j.made?'<p>Open one from the game’s page, or from your home page while you play it.</p>'+steamQuiet(true):''}
 ${j.wider.length?`<details><summary>${fmt(j.wider.length)} had too little for this style, so more went in</summary>${lotList(j.wider)}</details>`:''}
 ${j.none.length?`<details><summary>${fmt(j.none.length)} ${j.none.length===1?'has':'have'} no achievements on Steam</summary>${lotList(j.none)}</details>`:''}
 ${j.failed.length?`<details open><summary>${fmt(j.failed.length)} didn’t work</summary>${lotList(j.failed)}<button type="button" class="button button-outline" id="lot-retry">Try those again</button></details>`:''}
 <div class="make-actions">${j.undo?`<button type="button" class="button button-outline" id="lot-undo">Undo: take ${j.undo===1?'it':`these ${fmt(j.undo)}`} out again</button>`:''}<button type="button" class="subtle-link" id="lot-close">Close this message</button></div></section>`;
}
function lotBar(){
 const j=lotJob;if(!j?.at||j.closed)return '';
 if(j.left)return `<div class="job"><span><b>Making guides for your Steam games:</b> ${fmt(j.total-j.left)} of ${fmt(j.total)}${j.stuck?' · Waiting for Steam. It tries again by itself.':lotLeft(j)?` · ${lotLeft(j)}`:''}</span><span class="job-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${lotPct(j)}" aria-label="Making guides"><i style="width:${Math.max(lotPct(j),2)}%"></i></span><b class="job-pct">${lotPct(j)}%</b></div>`;
 return state.page==='steam-guides'||!j.made&&!j.none.length&&!j.failed.length?'':passing('guides-made:'+j.at,`<div class="job done"><span><b>✓ ${fmt(j.made)} ${j.made===1?'guide':'guides'} made</b> for your Steam games${j.failed.length?`. ${fmt(j.failed.length)} didn’t work`:''}.</span><button type="button" class="button button-outline" data-lot-see>See them</button><button type="button" class="button button-outline" data-lot-close aria-label="Close this message">Close</button></div>`);
}
// Runs on every page while guides are being made, so the bar at the top is right.
async function watchLots(first=false){
 clearTimeout(lotTimer);if(!names.games)return;
 if(first)try{lotJob=await api('/build/steam/job')}catch{}
 jobBar();if(!lotJob?.left)return;
 lotTimer=setTimeout(async()=>{
  try{const was=lotJob,now=await api('/build/steam/job');lotJob=now;if(now.left!==was.left)lotPace.push([Date.now(),now.left]);
   if(!now.left){takeItems(await api('/items'));lots=null;lotPace=[];loadAchievements();toast(`${fmt(now.made)} ${now.made===1?'guide':'guides'} made`);if(state.page==='steam-guides'||state.page==='home'&&$('#modal-root').classList.contains('hidden'))render()}
   else if($('#lot-now'))$('#lot-now').innerHTML=lotNow()}catch{}
  watchLots()},document.hidden?10000:2500);
}
const redrawLots=()=>{const box=$('#lot-list');if(box)box.innerHTML=lotRows()};
const lotDo=async(what,body={})=>{lotJob=await api('/build/steam/'+what,{method:'POST',body:JSON.stringify(body)});lotPace=[];return lotJob};
function lotsClick(e){
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-lot-close]')||hit('#lot-close')){busyButton(b,async()=>{await lotDo('close');jobBar();if(state.page==='steam-guides')render()});return true}
 if(state.page!=='steam-guides')return false;
 if(hit('#lot-more')){lotView.more+=200;redrawLots();return true}
 if(hit('#lot-all')){const rows=lotShown(),all=rows.every(i=>!lotView.off.has(i.id));for(const i of rows)all?lotView.off.add(i.id):lotView.off.delete(i.id);redrawLots();return true}
 if(b=hit('#lot-go')){busyButton(b,async()=>{lotView.error='';try{await lotDo('start',{items:lotPicked().map(i=>i.id),type:lotType(),voice:lotVoice(),online:lotView.online,art:lotView.art});lotView.redo=false;render();window.scrollTo({top:0});watchLots()}catch(x){lotView.error=x.message;redrawLots()}});return true}
 if(b=hit('#lot-stop')){busyButton(b,async()=>{await lotDo('stop');takeItems(await api('/items'));lots=null;render()});return true}
 if(b=hit('#lot-retry')){busyButton(b,async()=>{await lotDo('retry');render();watchLots()});return true}
 if(b=hit('#lot-undo')){if(confirm(`Take ${lotJob.undo===1?'that guide':`those ${fmt(lotJob.undo)} guides`} out again? Guides you’ve replaced since stay. Your games stay too.`))busyButton(b,async()=>{const r=await lotDo('undo');takeItems(await api('/items'));lots=null;render();loadAchievements();toast(`${fmt(r.removed)} ${r.removed===1?'guide':'guides'} taken out`)});return true}
 return false;
}
document.addEventListener('change',e=>{
 const t=e.target;if(!t.closest?.('#lots'))return;
 if(t.name==='lot-type')lotView.type=t.value;else if(t.name==='lot-voice')lotView.voice=t.value;
 else if(t.id==='lot-online')lotView.online=t.checked;else if(t.id==='lot-art'){lotView.art=t.checked;redrawLots()}
 else if(t.id==='lot-redo'){lotView.redo=t.checked;const y=scrollY;render();window.scrollTo({top:y})}
 else if(t.name==='lot-which'){lotView.which=t.value;lotView.more=100;redrawLots()}
 else if(t.dataset.lot){const id=+t.dataset.lot;t.checked?lotView.off.delete(id):lotView.off.add(id);const y=scrollY;redrawLots();$(`[data-lot="${id}"]`)?.focus({preventScroll:true});window.scrollTo({top:y})}
});
document.addEventListener('input',e=>{if(e.target.id==='lot-q'){lotView.q=e.target.value;lotView.more=100;redrawLots()}});
// The bar at the top is outside the page itself.
document.addEventListener('click',e=>{const b=e.target.closest?.('#job-bar [data-lot-see],#job-bar [data-lot-close]');if(!b)return;if('lotSee' in b.dataset)navigate('steam-guides');else busyButton(b,async()=>{await lotDo('close');jobBar()})});
