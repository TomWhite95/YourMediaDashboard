/* Your Media Dashboard: Latest unlocks. One row for each person, game and day, newest first, with everybody in it. Finished things are in it too.
   Loaded before app.js; everything here runs once app.js has started. */
'use strict';
const latest={people:null,error:'',who:'',open:new Set(),about:{},shown:30,busy:false};
const latestName=()=>feature('achievements')?'Latest unlocks':'Latest finished';
// The day something happened here, whichever time zone it was written down in. A month or a year stays what it is.
const localDay=v=>{const s=String(v||'');if(/^\d{4}-\d\d-\d\dT/.test(s)){const d=new Date(s);if(!isNaN(d))return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`}return PARTIAL.test(s.slice(0,10))?s.slice(0,10):''};
async function loadLatest(){
 if(latest.busy)return;latest.busy=true;const few=state.page!=='unlocks',first=!latest.people;
 try{const r=await api('/unlocks'+(few?'?most=60':''));latest.people=r.people;latest.error=''}catch(e){latest.error=e.message;latest.people=latest.people||[]}
 latest.busy=false;if(first&&state.page==='unlocks')render();else latestDraw();
}
function latestDraw(){const home=state.page==='home',box=$(home?'#latest-home':'#latest-rows');if(box){const at=document.activeElement?.closest?.('[data-latest]')?.dataset.latest;box.innerHTML=home?latestHomeBody():state.page==='unlocks'?latestRows():latestFew();if(at)document.querySelector(`[data-latest="${CSS.escape(at)}"] summary`)?.focus()}}
// Everything one person did in one game on one day is one row.
function latestGroups(){
 const all=new Map(),types=feedLibraries();
 for(const p of latest.people||[]){
  if(latest.who&&state.page==='unlocks'&&p.id!==latest.who)continue;
  for(const u of p.unlocks){const day=localDay(u.date),key=`${p.id}|${u.id}|${day}`;if(!all.has(key))all.set(key,{key,p,day,at:String(u.date||''),game:u,list:[]});all.get(key).list.push(u)}
  for(const f of p.finished)if(types.includes(f.type)){const day=localDay(f.date);all.set(`${p.id}|done${f.type}${f.id}|${day}`,{key:`${p.id}|done${f.type}${f.id}|${day}`,p,day,at:day+'T99',game:f,done:true,list:[]})}
 }
 return [...all.values()].sort((a,b)=>b.day.localeCompare(a.day)||b.at.localeCompare(a.at));
}
const latestDay=d=>{if(!d)return 'Date not recorded';if(d.length<10)return d.length===4?d:new Date(d+'-15T12:00:00').toLocaleDateString('en-GB',{month:'long',year:'numeric'});const n=Math.round((Date.parse(localDate())-Date.parse(d))/864e5);return n===0?'Today':n===1?'Yesterday':new Date(d+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'long',...(d.slice(0,4)===localDate().slice(0,4)?{}:{year:'numeric'})})};
const latestPic=g=>`<span class="latest-pic">${g.game.cover?`<img src="/api/friends/${g.p.id}/cover/${Number(g.game.id)}" alt="" loading="lazy">`:`<span aria-hidden="true">${typeMark(g.game.type||'games')}</span>`}<img class="latest-face" src="${H(g.p.avatar||'')}" alt="" loading="lazy"></span>`;
function latestRow(g,when=false){
 const who=`<b>${g.p.id==='self'?'You':H(g.p.name)}</b>`,game=`<b>${H(g.game.title)}</b>`,n=g.list.length,sum=achTotal(g.list.map(u=>u.points)),points=sum?`<em>+${fmt(sum)} G</em>`:'<em></em>',day=when?` · ${H(latestDay(g.day))}`:'';
 if(g.done)return `<div class="latest-row">${latestPic(g)}<span class="latest-text"><span>${who} finished ${game}${g.game.season?`, season ${H(g.game.season)}`:''}</span><small>${H(ONE_OF[g.game.type]||'')}${day}</small></span></div>`;
 if(n===1)return `<div class="latest-row">${latestPic(g)}<span class="latest-text"><span>${who} unlocked <b>${H(g.list[0].achievement||g.game.title)}</b></span><small>${H(g.game.title)}${day}</small></span>${points}</div>`;
 const first=g.list.slice(0,2).map(u=>H(u.achievement)),rest=n-2,open=latest.open.has(g.key),about=g.p.id==='self'&&latest.about[g.game.id]||{};
 return `<details data-latest="${H(g.key)}" ${open?'open':''}><summary class="latest-row">${latestPic(g)}<span class="latest-text"><span>${who} unlocked ${fmt(n)} in ${game}</span><small>${rest?`${first.join(', ')} and ${fmt(rest)} more`:first.join(' and ')}${day}</small></span>${points}</summary>${open?`<ul>${g.list.map(u=>`<li><span><b>${H(u.achievement)}</b>${about[u.one]?`<small>${H(about[u.one])}</small>`:''}</span><em>${u.points?`${fmt(u.points)} G`:''}</em></li>`).join('')}</ul>`:''}</details>`;
}
const ONE_OF={games:'A game',books:'A book',movies:'A film',shows:'A show'};
function latestList(groups){
 const days=[];for(const g of groups){if(days.at(-1)?.day!==g.day)days.push({day:g.day,rows:[]});days.at(-1).rows.push(g)}
 return days.map(d=>`<h2 class="latest-day">${H(latestDay(d.day))}</h2><div class="latest-box">${d.rows.map(latestRow).join('')}</div>`).join('');
}
const latestWait='<p class="guide-look"><i aria-hidden="true"></i>Looking…</p>';
function latestFew(){
 if(!latest.people)return latestWait;const groups=latestGroups();
 return groups.length?latestList(groups.slice(0,3))+(groups.length>3?`<div class="latest-all"><button type="button" class="button button-outline" data-to="unlocks">See all</button></div>`:''):'<p class="small muted">Nothing yet. It fills up as you all play.</p>';
}
function latestRows(){
 if(!latest.people)return latestWait;const groups=latestGroups(),more=groups.length-latest.shown;
 return groups.length?latestList(groups.slice(0,latest.shown))+(more>0?`<div class="latest-all"><button type="button" class="button button-outline" data-latest-more>Show ${fmt(Math.min(more,30))} more</button></div>`:''):`<div class="empty-state"><div class="empty-symbol">✦</div><h3>Nothing here yet</h3><p>${latest.who&&latest.who!=='self'?'They haven’t shared anything with a date yet.':'Tick something off in a guide, or finish something, and it shows up here.'}</p></div>`;
}
function latestPage(){
 const people=latest.people||[];if(!people.some(p=>p.id===latest.who))latest.who='';
 const chip=(id,label)=>`<button type="button" class="ready-chip who" data-latest-who="${H(id)}" aria-pressed="${latest.who===id}">${label}</button>`;
 return `<button type="button" class="subtle-link guides-back" data-to="home">← Home</button>${heading(latestName(),people.length>1?`What you and your friends have ${feature('achievements')?'earned and ':''}finished.`:`What you’ve ${feature('achievements')?'earned and ':''}finished.`,'✦ — LATELY —')}
 ${latest.error?`<p class="field-error" role="alert">${H(latest.error)}</p>`:''}${people.length>1?`<div class="ready-chips" role="group" aria-label="Whose">${chip('','Everyone')}${people.map(p=>chip(p.id,`<img src="${H(p.avatar||'')}" alt="">${p.id==='self'?'You':H(p.name)}`)).join('')}</div>`:''}<div id="latest-rows">${latestRows()}</div>`;
}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-latest-who],[data-latest-more]');if(!b)return;
 if(b.dataset.latestWho!==undefined){latest.who=b.dataset.latestWho;latest.shown=30;render();$(`[data-latest-who="${CSS.escape(latest.who)}"]`)?.focus();return}
 latest.shown+=30;latestDraw();
});
document.addEventListener('toggle',async e=>{
 const key=e.target.dataset?.latest;if(!key||e.target.open===latest.open.has(key))return;
 if(!e.target.open)return void latest.open.delete(key);
 latest.open.add(key);latestDraw();const [who,id]=key.split('|');if(who!=='self'||latest.about[id])return;
 try{latest.about[id]=(await api('/unlocks?about='+id)).about;latestDraw()}catch{latest.about[id]={}} // only the names, then
},true);
