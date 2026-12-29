'use strict';
// Ready-made guides: the list from the project's page on GitHub (fetched whole by sharing.py), matched with the games you have, and
// searched, filtered and sorted here (titles.js says how close a title is). What you look for never leaves this PC.

// ------------------------------------------------------------------ the list
const NO_FILTERS=()=>({on:new Set(),type:'',place:'',voice:'',by:'',tested:''});
let shared={list:null,error:'',home:'',accounts:{},asked:0,q:'',sort:'best',open:new Set(),busy:false,...NO_FILTERS()},sharedMine={for:null,list:null,map:new Map()};
async function loadShared(fresh=false){
 if(shared.busy)return;shared.busy=true;
 try{const r=await api('/guides/ready'+(fresh?'?fresh=1':''));shared={...shared,list:r.guides,home:r.home,accounts:r.accounts||{},asked:Date.now(),error:'',busy:false};if(fresh)toast('Up to date')}catch(e){shared={...shared,list:shared.list||[],error:e.message,busy:false}}
 if(state.page==='find-guide')render();else seekDraw();
}
function findGuide(title='',id=''){parkDraft(true)||closeModal();Object.assign(shared,NO_FILTERS(),{q:title,sort:'best'});inbox={...inbox,item:id?String(id):'',card:null,done:null,error:'',before:''};navigate('find-guide');$('#shared-q')?.focus()}

// Your game for each guide: the closest title first, then the one on the same platform, then one that has no guide yet.
function mineFor(g){
 const games=state.items.filter(i=>i.type==='games'),key=games.map(i=>i.id+i.title+(i.attrs.platform||'')+(i.walkthrough_file?1:0)).join('|');
 if(sharedMine.for!==key||sharedMine.list!==shared.list){
  sharedMine={for:key,list:shared.list,map:new Map()};
  for(const x of shared.list||[]){const place=placeOf(x.platform);let best=null;
   for(const i of games){const sure=sameTitle(i.title,x.game);if(!sure)continue;const own=placeOf(i.attrs.platform),other=Boolean(own&&place&&own!==place),score=sure*4+(other?0:2)+(i.walkthrough_file?0:1);if(!best||score>best.score)best={item:i,sure,other,score}}
   if(best)sharedMine.map.set(x.n,best)}
 }
 return sharedMine.map.get(g.n);
}

// ------------------------------------------------------------------ filters
// How much of the game each one has been tried with. That says nothing about how well it works, so it's never shown as good or bad, and never decides the order.
const TESTED={finished:['Fully','Somebody played to 100% with it'],mostly:['Mostly','The main story was played to the end with it'],partly:['Partly','It was tried with a real save, partway through the game'],hardly:['Hardly','It’s new, so it’s only been tried at the start of the game or with made-up saves']},LEVELS=['hardly','partly','mostly','finished'];
const NOT_A_MARK='This isn’t a mark for how well it works, only how much has been tried.';
// What ticks a guide. It can be more than one, and with none of them it's you.
const WAYS={
 hand:['✋ By hand','You tick everything yourself as you play',g=>!g.auto&&!g.steam&&!g.retro],
 auto:['⚡ From your save','It reads your game’s save. Experimental',g=>!!g.auto],
 steam:['With Steam','Its Steam achievements tick themselves when you unlock them, once Steam is connected here and the game is in your Steam library',g=>g.steam],
 retro:['With RetroAchievements','Its RetroAchievements tick themselves when you unlock them in an emulator, once RetroAchievements is connected here',g=>g.retro]};
const OFFICIAL={steam:'Steam',retro:'RetroAchievements'},accountOn=k=>shared.accounts[k]==='on';
const ticksItself=g=>!!g.auto||g.steam&&accountOn('steam')||g.retro&&accountOn('retro');
const accountNote=k=>shared.accounts[k]==='paused'?`${OFFICIAL[k]} is connected, but ticking guides by itself is switched off. <button type="button" class="subtle-link" data-ready-connect="paused">Open its settings</button>`:`${OFFICIAL[k]} isn’t connected. Until it is, you tick ${k==='steam'?'its Steam achievements':'these'} by hand. <button type="button" class="subtle-link" data-ready-connect="${k}">Connect ${OFFICIAL[k]}</button>`;
const SWITCHES={mine:['For games I have',g=>!!mineFor(g)],fresh:['Without a guide yet',g=>!mineFor(g)?.item.walkthrough_file],hand:[WAYS.hand[0],WAYS.hand[2]],auto:[WAYS.auto[0],WAYS.auto[2]],steam:[WAYS.steam[0],WAYS.steam[2]],retro:[WAYS.retro[0],WAYS.retro[2]],blended:['Custom and official',g=>g.blended],pad:['🎮 Controller',g=>g.pad===true],nodlc:['No DLC needed',g=>!g.needs],offline:['Offline only',g=>g.offline===true]};
const PICKS={place:['Platform','Every platform',g=>placeOf(g.platform)||'Other'],type:['Guide type','Every type',g=>g.type],voice:['Voice','Every voice',g=>g.voice],by:['Made by','Everyone',g=>g.by]};
const passes=(g,but='')=>[...shared.on].every(k=>k===but||SWITCHES[k][1](g))&&Object.entries(PICKS).every(([k,[,,get]])=>k===but||!shared[k]||get(g)===shared[k])&&(!shared.tested||!shared.on.has('auto')||LEVELS.indexOf(g.auto?.tested)>=LEVELS.indexOf(shared.tested));
const filtersOn=()=>shared.on.size||Object.keys(PICKS).some(k=>shared[k]);
const SORTS={best:['Best for me',(a,b)=>sortBest(b)-sortBest(a)],name:['A to Z',()=>0],new:['Newest first',(a,b)=>b.at.localeCompare(a.at)||b.n-a.n],most:['Most achievements',(a,b)=>b.count-a.count],few:['Fewest achievements',(a,b)=>(a.count||1e9)-(b.count||1e9)],liked:['Most liked',(a,b)=>b.likes-a.likes]};
// Yours without a guide, then the ones that tick themselves, then the rest.
const sortBest=g=>{const m=mineFor(g);return (m?(m.item.walkthrough_file?4:10+m.sure*2)-(m.other?1:0):0)+(ticksItself(g)?3:0)};
const byName=(a,b)=>titleWords(a.game).join(' ').localeCompare(titleWords(b.game).join(' '),undefined,{numeric:true})||b.n-a.n;
function sharedFound(but=''){
 const q=shared.q.trim(),rows=shared.list.filter(g=>passes(g,but)).map(g=>({g,score:q?howWell(g,q):1})).filter(x=>x.score);
 const top=Math.max(0,...rows.map(x=>x.score)),kept=top>=100?rows.filter(x=>x.score>=20):rows; // the very game was found, so a stray word in another one doesn't count
 return kept.sort((a,b)=>(q&&shared.sort==='best'?b.score-a.score:0)||SORTS[shared.sort][1](a.g,b.g)||byName(a.g,b.g)).map(x=>x.g);
}

// ------------------------------------------------------------------ one guide
const marked=(title,q)=>{const words=q.trim().split(/\s+/).filter(w=>w.length>1).map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));if(!words.length)return H(title);return title.split(new RegExp('('+words.join('|')+')','gi')).map((x,n)=>n%2?`<mark>${H(x)}</mark>`:H(x)).join('')};
const letters=title=>titleWords(title).filter(w=>!SMALL.has(w)).slice(0,3).map(w=>/^\d/.test(w)?w:w[0].toUpperCase()).join('').slice(0,4)||'?';
function sharedCard(g){
 const m=mineFor(g),a=g.auto,t=a&&TESTED[a.tested],row=(name,value)=>value?`<dt>${name}</dt><dd>${H(value)}</dd>`:'';
 const badges=[m?`<i class="fit fit-claude">${m.item.walkthrough_file?'You have a guide for it':'In your collection'}</i>`:'',...Object.entries(WAYS).filter(([,[,,is]])=>is(g)).map(([k,[name,about]])=>`<i class="fit ${k==='hand'?'':'ready-auto'}" title="${H(about)}">${name}${k==='auto'?' (experimental)':''}</i>`),g.blended?'<i class="fit" title="Custom achievements as well as the official ones">Custom and official</i>':'',a&&t?`<i class="fit" title="${H(t[1])}. ${NOT_A_MARK}">${t[0]} tested so far</i>`:'',g.pad?'<i class="fit">🎮 Controller</i>':'',g.needs?'<i class="fit">Needs DLC</i>':'',g.verified?'':'<i class="fit ready-warn">Not checked yet</i>'].filter(Boolean).join(' ');
 const notes=m?[m.sure<3?`Yours is called <b>${H(m.item.title)}</b>. Check that it’s the same ${m.sure===2?'edition':'game'}.`:'',m.other?`Yours is on ${H(m.item.attrs.platform)}, and this guide is for ${H(g.platform)}. Some things may differ${a?', and it probably can’t read your save':''}.`:''].filter(Boolean):[];
 for(const k of ['steam','retro'])if(g[k]&&!accountOn(k))notes.push(accountNote(k));
 const how=[...Object.entries(WAYS).filter(([k,[,,is]])=>k!=='auto'&&is(g)).map(([k,[,about]])=>about+'.'),g.blended?'It has custom achievements as well as the official ones.'+(a?'':' You tick the custom ones by hand.'):''].filter(Boolean).join(' ');
 return `<li class="ready-card"><div class="ready-top"><span class="ready-art" aria-hidden="true">${m&&cover(m.item)||`<b style="--tone:${[...g.game].reduce((n,c)=>(n*31+c.codePointAt(0))%360,7)}">${H(letters(g.game))}</b>`}</span><div><h3>${marked(g.game,shared.q)}</h3><p class="ready-facts">${[g.platform,g.count?`${fmt(g.count)} achievements`:'',g.type].filter(Boolean).map(H).join(' · ')}</p><p class="ready-badges">${badges}</p></div></div>
 ${g.about?`<p>${H(g.about)}</p>`:''}${notes.map(n=>`<p class="ready-note">${n}</p>`).join('')}
 <details data-ready-more="${g.n}" ${shared.open.has(g.n)?'open':''}><summary>${a?'What it ticks, and what’s been tested':'More about it'}</summary>
 ${a?`<p class="ready-note"><b>⚠ Experimental.</b> It can tick itself from your game’s save, once you turn that on. It’s new and may have bugs, so download a backup first.</p><dl>${t?`<dt>Tested so far</dt><dd>${t[0]}. ${t[1]}. <small>${NOT_A_MARK}</small></dd>`:''}${row('Exact version',a.version)}${a.ticks?`<dt>Ticks itself</dt><dd>${fmt(a.ticks[0])} of ${fmt(a.ticks[1])} achievements</dd>`:''}${row('Still by hand',a.hand)}${row('What was tested',a.was)}${row('Not tested yet',a.left)}${row('Other versions',a.others)}${/^no\b/i.test(a.mods)?'':row('Needs mods or a port',a.mods)}${row('Known problems',a.known)}${row('Last checked',a.checked)}</dl>`:''}
 <dl>${row('How it’s ticked',how)}${row('Needs DLC',g.needs)}${g.offline===true?row('Online','Not needed. Offline only'):g.offline===false?row('Online','Some of it is online'):''}${row('Voice',g.voice)}${row('Score',g.score)}${row('Sources',g.sources)}${row('Made by',g.by)}${row('Shared',g.at?labelDate(g.at):'')}</dl></details>
 <div class="ready-actions">${g.ready?`<button type="button" class="button button-primary" data-shared="${g.n}" aria-label="Add the guide for ${H(g.game)}">${m&&!m.item.walkthrough_file?'Add it to my game':'Add it'}</button>`:'<span class="small muted">No file yet</span>'}${externalLink(g.url,g.likes?`On GitHub · 👍 ${fmt(g.likes)}`:'On GitHub','subtle-link')}</div>${g.ready?`<div class="ready-own"><span><b>Not your style?</b> Untick what you don’t want, and keep the rest.</span><button type="button" class="button button-outline" data-remake="${g.n}">Make my own version</button></div>`:''}</li>`;
}
const sharedCards=rows=>`<ul class="ready-guides">${rows.map(sharedCard).join('')}</ul>`;
function sharedRows(){
 const rows=sharedFound(),all=shared.list.length,q=shared.q.trim();
 if(!rows.length){
  const wider=filtersOn()&&all?shared.list.filter(g=>!q||howWell(g,q)).length:0;
  return `<div class="empty-state"><div class="empty-symbol">✦</div><h3>${wider?'Nothing fits all of that':all?'Nobody has shared that one yet':'No guides have been shared yet'}</h3><p>${wider?`Without your filters there ${wider===1?'is 1 guide':`are ${fmt(wider)} guides`}.`:all?'Try another word, or make your own.':'This list fills up as people share theirs. Until then, make your own.'}</p><div class="make-actions" style="justify-content:center">${wider?'<button type="button" class="button button-primary" data-ready-clear>Clear the filters</button>':''}<button type="button" class="button ${wider?'button-outline':'button-primary'}" data-shared-make>✦ Make it with my AI</button><button type="button" class="button button-outline" data-to="build">⚒ Build without AI</button></div></div>`;
 }
 const waiting=shared.sort==='best'&&!q&&!filtersOn()?rows.filter(g=>g.ready&&mineFor(g)&&!mineFor(g).item.walkthrough_file):[],rest=rows.filter(g=>!waiting.includes(g));
 return `${waiting.length?`<h2 class="ready-head">Ready for games you have <small>${fmt(waiting.length)}</small></h2>${sharedCards(waiting)}`:''}${waiting.length&&rest.length?`<h2 class="ready-head">Everything else <small>${fmt(rest.length)}</small></h2>`:''}${sharedCards(rest.slice(0,200))}${rest.length>200?'<p class="small muted">Showing the first 200. Search or filter to narrow it down.</p>':''}`;
}
// Only what tells these guides apart is offered, each with how many you'd get.
function sharedBar(){
 const list=shared.list,chips=Object.entries(SWITCHES).filter(([k,[,is]])=>{const n=list.filter(is).length;return shared.on.has(k)||n&&n<list.length&&(k!=='offline'||list.some(g=>g.offline===false))}).map(([k,[name,is]])=>{const on=shared.on.has(k),n=sharedFound(k).filter(is).length;return `<button type="button" class="ready-chip" data-ready-on="${k}" aria-pressed="${on}" ${!n&&!on?'disabled':''}>${name} <small>${fmt(n)}</small></button>`}).join('');
 const picks=Object.entries(PICKS).map(([k,[name,every,get]])=>{const have=new Map();for(const g of sharedFound(k)){const v=get(g);if(v)have.set(v,(have.get(v)||0)+1)}const all=[...new Set(list.map(get).filter(Boolean))].sort();return all.length>1||shared[k]?`<select class="filter-select" data-ready-pick="${k}" aria-label="${name}"><option value="">${every}</option>${all.map(v=>`<option value="${H(v)}" ${v===shared[k]?'selected':''}>${H(v)} (${fmt(have.get(v)||0)})</option>`).join('')}</select>`:''}).join('');
 const levels=LEVELS.filter(l=>list.some(g=>g.auto?.tested===l)),tested=shared.on.has('auto')&&levels.length>1?`<select class="filter-select" data-ready-pick="tested" aria-label="How much has been tested so far"><option value="">Any amount of testing</option>${levels.slice(1).map(l=>`<option value="${l}" ${l===shared.tested?'selected':''}>${TESTED[l][0]} tested${l==='finished'?'':', or more'}</option>`).join('')}</select>`:'';
 const n=sharedFound().length;
 return `<div class="ready-chips" role="group" aria-label="Show only">${chips}${filtersOn()?'<button type="button" class="subtle-link" data-ready-clear>Clear</button>':''}</div>${picks||tested?`<div class="ready-picks">${tested}${picks}</div>`:''}<p class="small muted" role="status">${n===list.length?`${fmt(n)} ${n===1?'guide':'guides'}`:`${fmt(n)} of ${fmt(list.length)} guides`}</p>`;
}
function sharedDraw(){const bar=$('#shared-bar'),rows=$('#shared-rows'),el=document.activeElement,key=el?.dataset?.readyOn?`[data-ready-on="${el.dataset.readyOn}"]`:el?.dataset?.readyPick?`[data-ready-pick="${el.dataset.readyPick}"]`:'';if(!bar)return seekDraw();bar.innerHTML=sharedBar();rows.innerHTML=sharedRows();if(key)$(key)?.focus()}
function findGuidePage(){
 const top=heading('Ready-made guides','Finished guides that other people have shared. No AI needed.','✦ — GUIDES —',shared.list?'<div class="heading-actions"><button type="button" class="button button-outline" id="shared-refresh">Look again</button></div>':'');
 if(shared.list&&Date.now()-shared.asked>4000){shared.asked=Date.now();api('/guides/ready').then(r=>{if(JSON.stringify(r.accounts)!==JSON.stringify(shared.accounts)){shared.accounts=r.accounts;sharedDraw()}}).catch(()=>{})} // Steam may have been connected since
 if(!shared.list){loadShared();return `${top}<p class="guide-look"><i aria-hidden="true"></i>Fetching the list from GitHub…</p>`}
 return `${top}${shared.error?`<div class="make-note" role="alert"><b>The list couldn’t be fetched.</b><p>${H(shared.error)}</p></div>`:''}
 ${shared.error&&!shared.list.length?'':`<div class="ready-search"><input id="shared-q" class="search-input" type="search" placeholder="Search for a game…" aria-label="Search ready-made guides" value="${H(shared.q)}" autocomplete="off"><select id="shared-sort" class="filter-select" aria-label="Sort by">${Object.entries(SORTS).filter(([k])=>k!=='liked'||shared.list.some(g=>g.likes)).map(([k,[name]])=>`<option value="${k}" ${k===shared.sort?'selected':''}>${name}</option>`).join('')}</select></div><div id="shared-bar">${sharedBar()}</div><div id="shared-rows">${sharedRows()}</div>`}
 <p class="small muted">The list comes from ${externalLink(shared.home||'https://github.com/TomWhite95/YourMediaDashboard/issues/1','this project’s page on GitHub','subtle-link')}. What you search for stays on your PC. Guides are made by other people, so check anything that looks odd. They can’t see your dashboard, your files or the internet.</p>`;
}

// Steam has a page of its own. RetroAchievements needs only a name and a key.
function retroConnect(){
 $('#modal-root').innerHTML=`<div class="modal type-modal" role="dialog" aria-modal="true" aria-label="Connect RetroAchievements"><div class="modal-head"><div><div class="eyebrow">OPTIONAL</div><h2>Connect RetroAchievements</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <p>It’s free. You do this once, and it takes a minute.</p>${retroHow(false)}<ol class="quick-steps"><li>${ext('https://retroachievements.org/createaccount.php','Make a free account')} if you don’t have one.</li><li>Open ${ext('https://retroachievements.org/settings','your settings there')}, and under <b>Keys</b>, copy the <b>web API key</b>. It lets your dashboard see what you’ve unlocked.</li><li>Fill in both here.</li></ol>
 <form id="ready-retro"><div class="form-field"><label for="ready-retro-user">Your username there</label><input id="ready-retro-user" name="user" maxlength="30" required autocomplete="off" spellcheck="false"></div><div class="form-field"><label for="ready-retro-key">Web API key</label><input id="ready-retro-key" name="key" type="password" maxlength="64" required autocomplete="off" spellcheck="false"></div><p class="small muted">Your key stays on this PC and goes only to RetroAchievements. Never type your password for it here.</p><p class="field-error" role="alert"></p><button class="button button-primary" type="submit">Connect</button></form></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('#ready-retro-user').focus();
}
document.addEventListener('submit',async e=>{
 if(e.target.id!=='ready-retro')return;e.preventDefault();const form=e.target,b=form.querySelector('[type=submit]');b.disabled=true;form.querySelector('.field-error').textContent='';
 try{const r=await api('/build/retro/key',{method:'POST',body:JSON.stringify({key:form.key.value,user:form.user.value})});shared.accounts={...shared.accounts,retro:'on'};if(guideInfo){guideInfo.retro_key=true;guideInfo.retro=r.retro_name}if(ownInfo){ownInfo.retro=true;ownInfo.retro_name=r.retro_name}closeModal();toast('RetroAchievements connected');sharedDraw()}
 catch(err){b.disabled=false;form.querySelector('.field-error').textContent=err.message}
});

// ------------------------------------------------------------------ events
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-shared]')){const g=shared.list.find(x=>x.n===+b.dataset.shared),from=state.items.find(i=>String(i.id)===inbox.item);if(!from||g&&!sameTitle(from.title,g.game)&&!howWell(g,from.title))inbox.item=g&&mineFor(g)?String(mineFor(g).item.id):'';takeGuide(()=>api('/guides/ready/'+b.dataset.shared),'Fetching the guide…')}
 else if(b=hit('#shared-refresh'))busyButton(b,()=>loadShared(true));
 else if(hit('[data-shared-make]')){if(shared.q)Object.assign(make,{game:shared.q.trim(),steam:null,store:'',dlc:''});navigate('make')}
 else if(b=hit('[data-ready-on]')){const k=b.dataset.readyOn;shared.on.has(k)?shared.on.delete(k):shared.on.add(k);if(k==='auto'&&!shared.on.has(k))shared.tested='';sharedDraw()}
 else if(b=hit('[data-ready-connect]')){const k=b.dataset.readyConnect;k==='retro'?retroConnect():k==='paused'?navigate('settings','connections'):navigate('steam')}
 else if(hit('[data-ready-clear]')){Object.assign(shared,NO_FILTERS());sharedDraw();$('#shared-q')?.focus()}
 else if(b=hit('[data-find-guide]')){const form=$('#entry-form');findGuide(b.dataset.findGuide||(form?$('#edit-title').value.trim():$('#make-game')?.value.trim())||'',b.dataset.item||form?.dataset.itemId)}
});
document.addEventListener('input',e=>{if(e.target.id==='shared-q'){shared.q=e.target.value;sharedDraw()}});
document.addEventListener('change',e=>{if(e.target.id==='shared-sort')shared.sort=e.target.value;else if(e.target.dataset?.readyPick)shared[e.target.dataset.readyPick]=e.target.value;else return;sharedDraw()});
document.addEventListener('toggle',e=>{const n=+e.target.dataset?.readyMore;if(n)e.target.open?shared.open.add(n):shared.open.delete(n)},true);
