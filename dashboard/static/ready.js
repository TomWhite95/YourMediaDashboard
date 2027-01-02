'use strict';
// Ready-made guides: the list from the project's page on GitHub (fetched whole by sharing.py), matched with the games you have, and
// searched, filtered and sorted here (titles.js says how close a title is). What you look for never leaves this PC.

// ------------------------------------------------------------------ the list
const NO_FILTERS=()=>({on:new Set(),type:'',place:'',voice:'',by:'',tested:''});
let shared={list:null,error:'',home:'',accounts:{},asked:0,q:'',sort:'best',one:0,panel:false,more:false,busy:false,...NO_FILTERS()},sharedMine={for:null,list:null,map:new Map()};
async function loadShared(fresh=false){
 if(shared.busy)return;shared.busy=true;
 try{const r=await api('/guides/ready'+(fresh?'?fresh=1':''));shared={...shared,list:r.guides,home:r.home,accounts:r.accounts||{},asked:Date.now(),error:'',busy:false};if(fresh)toast('Up to date')}catch(e){shared={...shared,list:shared.list||[],error:e.message,busy:false}}
 if(state.page==='find-guide')render();else seekDraw();
}
function findGuide(title='',id=''){parkDraft(true)||closeModal();Object.assign(shared,NO_FILTERS(),{q:title,sort:'best',one:0,panel:false});inbox={...inbox,item:id?String(id):'',card:null,done:null,error:'',before:''};navigate('find-guide');$('#shared-q')?.focus()}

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
 hand:['By hand','You tick everything yourself as you play',g=>!g.auto&&!g.steam&&!g.retro],
 auto:['From your save','It reads your game’s save. Experimental',g=>!!g.auto],
 steam:['With Steam','Its Steam achievements tick themselves when you unlock them, once Steam is connected here and the game is in your Steam library',g=>g.steam],
 retro:['With RetroAchievements','Its RetroAchievements tick themselves when you unlock them in an emulator, once RetroAchievements is connected here',g=>g.retro]};
const OFFICIAL={steam:'Steam',retro:'RetroAchievements'},accountOn=k=>shared.accounts[k]==='on';
const ticksItself=g=>!!g.auto||g.steam&&accountOn('steam')||g.retro&&accountOn('retro');
const accountNote=k=>shared.accounts[k]==='paused'?`${OFFICIAL[k]} is connected, but ticking guides by itself is switched off. <button type="button" class="subtle-link" data-ready-connect="paused">Open its settings</button>`:`${OFFICIAL[k]} isn’t connected. Until it is, you tick ${k==='steam'?'its Steam achievements':'these'} by hand. <button type="button" class="subtle-link" data-ready-connect="${k}">Connect ${OFFICIAL[k]}</button>`;
const SWITCHES={tick:['Ticks itself',g=>!!g.auto||g.steam||g.retro],mine:['For games I have',g=>!!mineFor(g)],fresh:['I haven’t got a guide yet',g=>!mineFor(g)?.item.walkthrough_file],hand:[WAYS.hand[0],WAYS.hand[2]],auto:[WAYS.auto[0],WAYS.auto[2]],steam:[WAYS.steam[0],WAYS.steam[2]],retro:[WAYS.retro[0],WAYS.retro[2]],blended:['Official ones mixed with custom',g=>g.blended],pad:['Controller',g=>g.pad===true],nodlc:['No DLC needed',g=>!g.needs],offline:['Offline only',g=>g.offline===true]};
const PICKS={place:['Platform','Every platform',g=>placeOf(g.platform)||'Other'],type:['Guide type','Every type',g=>g.type],voice:['Voice','Every voice',g=>g.voice],by:['Made by','Everyone',g=>g.by]};
const passes=(g,but=[])=>[...shared.on].every(k=>but.includes(k)||SWITCHES[k][1](g))&&Object.entries(PICKS).every(([k,[,,get]])=>but.includes(k)||!shared[k]||get(g)===shared[k])&&(!shared.tested||!shared.on.has('auto')||LEVELS.indexOf(g.auto?.tested)>=LEVELS.indexOf(shared.tested));
const filtersOn=()=>shared.on.size||Object.keys(PICKS).some(k=>shared[k]);
const SORTS={best:['Best for me',(a,b)=>sortBest(b)-sortBest(a)],name:['A to Z',()=>0],new:['Newest first',(a,b)=>b.at.localeCompare(a.at)||b.n-a.n],most:['Most achievements',(a,b)=>b.count-a.count],few:['Fewest achievements',(a,b)=>(a.count||1e9)-(b.count||1e9)],liked:['Most liked',(a,b)=>b.likes-a.likes]};
// Yours without a guide, then the ones that tick themselves, then the rest.
const sortBest=g=>{const m=mineFor(g);return (m?(m.item.walkthrough_file?4:10+m.sure*2)-(m.other?1:0):0)+(ticksItself(g)?3:0)};
const byName=(a,b)=>titleWords(a.game).join(' ').localeCompare(titleWords(b.game).join(' '),undefined,{numeric:true})||b.n-a.n;
function sharedFound(but=[]){
 const q=shared.q.trim(),rows=shared.list.filter(g=>passes(g,but)).map(g=>({g,score:q?howWell(g,q):1})).filter(x=>x.score);
 const top=Math.max(0,...rows.map(x=>x.score)),kept=top>=100?rows.filter(x=>x.score>=20):rows; // the very game was found, so a stray word in another one doesn't count
 return kept.sort((a,b)=>(q&&shared.sort==='best'?b.score-a.score:0)||SORTS[shared.sort][1](a.g,b.g)||byName(a.g,b.g)).map(x=>x.g);
}

// ------------------------------------------------------------------ one guide
const marked=(title,q)=>{const words=q.trim().split(/\s+/).filter(w=>w.length>1).map(w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));if(!words.length)return H(title);return title.split(new RegExp('('+words.join('|')+')','gi')).map((x,n)=>n%2?`<mark>${H(x)}</mark>`:H(x)).join('')};
const letters=title=>titleWords(title).filter(w=>!SMALL.has(w)).slice(0,3).map(w=>/^\d/.test(w)?w:w[0].toUpperCase()).join('').slice(0,4)||'?';
const hasGuide=g=>Boolean(mineFor(g)?.item.walkthrough_file),canTick=g=>!!g.auto||g.steam||g.retro;
const readyArt=g=>{const m=mineFor(g);return `<span class="ready-art" aria-hidden="true">${m&&cover(m.item)||(g.cover?`<img src="/api/more/cover?n=${g.n}" alt="" loading="lazy" data-ready-cover>`:'')+`<b style="--tone:${[...g.game].reduce((n,c)=>(n*31+c.codePointAt(0))%360,7)}">${H(letters(g.game))}</b>`}</span>`};
// “PC (Steam), the 2018 release” is PC on a card. All of it is on the guide's own page.
const shortPlatform=p=>String(p||'').split(/[,.(;]/)[0].trim();
// A card is for picking one. Everything else is on the guide's own page.
function sharedCard(g){
 return `<li class="ready-card">${readyArt(g)}<div class="ready-what"><h3><button type="button" data-ready-open="${g.n}">${marked(g.game,shared.q)}</button></h3><p>${[shortPlatform(g.platform),g.count?`${fmt(g.count)} achievements`:''].filter(Boolean).map(H).join(', ')}</p>${g.type||g.voice?`<p class="ready-style">${[...new Set([g.type,g.voice])].filter(Boolean).map(H).join(', ')}</p>`:''}<p class="${canTick(g)?'ready-tick':''}">${canTick(g)?'Ticks itself':'Tick by hand'}</p></div>${g.ready&&!hasGuide(g)?`<button type="button" class="button button-primary" data-shared="${g.n}" aria-label="Add the guide for ${H(g.game)}">Add it</button>`:`<button type="button" class="button button-outline" data-ready-open="${g.n}" aria-label="Look at the guide for ${H(g.game)}">Look</button>`}</li>`;
}
const sharedCards=rows=>`<ul class="ready-guides">${rows.map(sharedCard).join('')}</ul>`;
// Everything its maker said about it. Add a guide shows this as well.
function readyFacts(g){
 const a=g.auto,t=a&&TESTED[a.tested],row=(name,html)=>html?`<div><dt>${name}</dt><dd>${html}</dd></div>`:'',no=v=>/^(no|none|nothing)\b/i.test(v||'');
 const ways=[a?`${a.ticks?`<b>${fmt(a.ticks[0])} of ${fmt(a.ticks[1])}</b>, from`:'From'} your save. Experimental`:'',g.steam?'Its Steam achievements, when you unlock them':'',g.retro?'Its RetroAchievements, when you unlock them in an emulator':''].filter(Boolean),deep=a?[['Still by hand',a.hand],['What was tested',a.was],['Not tested yet',a.left],['Other versions',a.others],['Known problems',a.known],['Last checked',a.checked]].filter(x=>x[1]):[];
 return `<section class="panel ready-facts"><dl>${row(ways.length?'Ticks itself':'How it’s ticked',ways.length?ways.join('.<br>'):'By hand, as you play')}${a?row('Tested',`${t?`${t[0]}. `:'Not said. '}${deep.length?`<button type="button" class="subtle-link" data-ready-tests aria-expanded="${shared.more}">${shared.more?'Hide it':'See what'}</button>`:''}${shared.more?`<div class="ready-tests">${t?`<p>${t[1]}. ${NOT_A_MARK}</p>`:''}${deep.map(([k,v])=>`<p><b>${k}:</b> ${H(v)}</p>`).join('')}</div>`:''}`):''}
 ${row('You need',H([g.platform,a?.version,g.needs&&!no(g.needs)?`DLC: ${g.needs.replace(/^yes\b[\s:.,-]*/i,'')||'yes'}`:'No DLC needed',a?.mods&&!no(a.mods)?a.mods:''].filter(Boolean).map(x=>x.replace(/\.$/,'')).join('. ')))}${g.pad===true?row('Controller','Yes'):g.pad===false?row('Controller','No'):''}${g.offline===true?row('Online','No, it’s all offline'):g.offline===false?row('Online','Some of it is online'):''}${g.blended?row('Achievements',`Custom ones as well as the official ones.${a?'':' You tick the custom ones by hand.'}`):''}
 ${row('Style',`${[...new Set([g.type,g.voice])].filter(Boolean).map(H).join(', ')}${g.by?`${g.type||g.voice?', by ':'By '}${H(g.by)}`:''}. ${externalLink(g.url,'On GitHub','subtle-link')}${g.likes?` <span class="small muted">${mark('like')} ${fmt(g.likes)}</span>`:''}`)}${row('Score',H(g.score||''))}${row('Sources',H(g.sources||''))}${row('Shared',g.at?H(labelDate(g.at)):'')}</dl></section>`;
}
function readyPage(g){
 const m=mineFor(g),a=g.auto,have=hasGuide(g);
 const notes=m?[m.sure<3?`Yours is called <b>${H(m.item.title)}</b>. Check that it’s the same ${m.sure===2?'edition':'game'}.`:'',m.other?`Yours is on ${H(m.item.attrs.platform)}, and this guide is for ${H(g.platform)}. Some things may differ${a?', and it probably can’t read your save':''}.`:''].filter(Boolean):[];
 for(const k of ['steam','retro'])if(g[k]&&!accountOn(k))notes.push(accountNote(k));
 return `<section class="panel ready-one"><div class="ready-head-row">${readyArt(g)}<div><h1>${H(g.game)}</h1><p>${[g.count&&!/\d achievements/.test(g.about||'')?`${fmt(g.count)} achievements.`:'',H(g.about||'')].filter(Boolean).join(' ')}</p>${g.verified?'':'<p><i class="fit ready-warn">Not checked yet</i></p>'}
 ${g.ready?`<div class="make-actions"><button type="button" class="button button-primary" data-shared="${g.n}">${have?'Use this one':m?'Add it to my game':'Add it'}</button><button type="button" class="button button-outline" data-remake="${g.n}">Make my own version</button></div><p class="small muted">${have?'It takes the place of the guide you have. If it’s a newer version of the same one, your ticks stay. If it’s a different guide, it starts without them.':'Not your style? With your own version you change what you don’t like, and keep the rest.'}</p>`:'<p class="small muted">There’s no file yet.</p>'}</div></div></section>
 ${notes.map(n=>`<p class="ready-note">${n}</p>`).join('')}
 ${readyFacts(g)}
 ${a?'<p class="small muted">Ticking itself is experimental, so download a backup first. It’s new and may have bugs. It’s off until you turn it on.</p>':''}`;
}
function openReady(n){shared.one=n;shared.more=false;if(state.page==='find-guide')render();else navigate('find-guide',String(n));window.scrollTo({top:0})}
function sharedRows(){
 const rows=sharedFound(),all=shared.list.length,q=shared.q.trim();
 if(!rows.length){
  const wider=filtersOn()&&all?shared.list.filter(g=>!q||howWell(g,q)).length:0;
  return `<div class="empty-state"><div class="empty-symbol">✦</div><h3>${wider?'Nothing fits all of that':all?'Nobody has shared that one yet':'No guides have been shared yet'}</h3><p>${wider?`Without your filters there ${wider===1?'is 1 guide':`are ${fmt(wider)} guides`}.`:all?'Try another word, or make your own.':'This list fills up as people share theirs. Until then, make your own.'}</p><div class="make-actions" style="justify-content:center">${wider?'<button type="button" class="button button-primary" data-ready-clear>Clear the filters</button>':''}<button type="button" class="button ${wider?'button-outline':'button-primary'}" data-shared-make>${mark('spark')} Make it with my AI</button><button type="button" class="button button-outline" data-to="build">${mark('hammer')} Build without AI</button></div></div>`;
 }
 const fresh=rows.filter(g=>!hasGuide(g)),got=rows.filter(hasGuide),part=(title,list)=>list.length?`<h2 class="ready-head">${title} <small>${fmt(list.length)}</small></h2>${sharedCards(list.slice(0,200))}${list.length>200?'<p class="small muted">Showing the first 200. Search or filter to narrow it down.</p>':''}`:'';
 return part('You haven’t got a guide for these',fresh)+part('You’ve already got one',got);
}
// Three stay out. The rest is behind Filters, and only what tells these guides apart is offered, each with how many you'd get.
const OUT=['mine','tick'],WHERE_={how:['auto','steam','retro','hand','blended'],good:['pad','nodlc','offline','fresh']};
const behind=()=>[...shared.on].filter(k=>!OUT.includes(k)).length+Object.keys(PICKS).filter(k=>shared[k]).length+(shared.sort!=='best'?1:0);
function sharedChips(){
 const none=!OUT.some(k=>shared.on.has(k)),chip=(k,name,n,on)=>`<button type="button" class="ready-chip" data-ready-on="${k}" aria-pressed="${on}" ${!n&&!on?'disabled':''}>${name} <small>${fmt(n)}</small></button>`;
 return chip('',"All",sharedFound(OUT).length,none)+OUT.map(k=>chip(k,SWITCHES[k][0],sharedFound(OUT).filter(SWITCHES[k][1]).length,shared.on.has(k))).join('');
}
function sharedPanel(){
 if(!shared.panel)return '';const list=shared.list,n=sharedFound().length;
 const boxes=keys=>keys.filter(k=>{const c=list.filter(SWITCHES[k][1]).length;return shared.on.has(k)||c&&c<list.length&&(k!=='offline'||list.some(g=>g.offline===false))}).map(k=>{const on=shared.on.has(k),c=sharedFound([k]).filter(SWITCHES[k][1]).length;return `<label class="tick"><input type="checkbox" data-ready-box="${k}" ${on?'checked':''} ${!c&&!on?'disabled':''}><span>${SWITCHES[k][0]}</span><small>${fmt(c)}</small></label>`}).join('');
 const pick=(k,name,options)=>`<div class="form-field"><label for="ready-${k}">${name}</label><select id="ready-${k}" data-ready-pick="${k}">${options}</select></div>`;
 const picks=Object.entries(PICKS).map(([k,[name,every,get]])=>{const have=new Map();for(const g of sharedFound([k])){const v=get(g);if(v)have.set(v,(have.get(v)||0)+1)}const all=[...new Set(list.map(get).filter(Boolean))].sort();return all.length>1||shared[k]?pick(k,name,`<option value="">${every}</option>${all.map(v=>`<option value="${H(v)}" ${v===shared[k]?'selected':''}>${H(v)} (${fmt(have.get(v)||0)})</option>`).join('')}`):''}).join('');
 const levels=LEVELS.filter(l=>list.some(g=>g.auto?.tested===l)),tested=shared.on.has('auto')&&levels.length>1?pick('tested','How much was tested',`<option value="">Any amount</option>${levels.slice(1).map(l=>`<option value="${l}" ${l===shared.tested?'selected':''}>${TESTED[l][0]}${l==='finished'?'':', or more'}</option>`).join('')}`):'';
 const how=boxes(WHERE_.how),good=boxes(WHERE_.good);
 return `<section class="panel ready-filters" aria-label="Filters"><div class="ready-boxes">${how?`<fieldset><legend>How it ticks</legend>${how}</fieldset>`:''}${good?`<fieldset><legend>Good for</legend>${good}</fieldset>`:''}</div><div class="make-row">${picks}${tested}${pick('sort','Order',Object.entries(SORTS).filter(([k])=>k!=='liked'||list.some(g=>g.likes)).map(([k,[name]])=>`<option value="${k}" ${k===shared.sort?'selected':''}>${name}</option>`).join(''))}</div><div class="make-actions"><button type="button" class="button button-primary" data-ready-show ${n?'':'disabled'}>Show ${fmt(n)} ${n===1?'guide':'guides'}</button><button type="button" class="button button-outline" data-ready-clear>Clear</button></div></section>`;
}
const filterWord=()=>{const n=behind();return `Filters${n?` <small>${fmt(n)}</small>`:''}`};
function sharedDraw(){
 const chips=$('#shared-chips'),el=document.activeElement,d=el?.dataset||{},key=d.readyOn!==undefined?`[data-ready-on="${d.readyOn}"]`:d.readyBox?`[data-ready-box="${d.readyBox}"]`:d.readyPick?`[data-ready-pick="${d.readyPick}"]`:'';
 if(!chips)return shared.one&&state.page==='find-guide'?render():seekDraw();
 chips.innerHTML=sharedChips();$('#shared-panel').innerHTML=sharedPanel();$('#shared-rows').innerHTML=sharedRows();const b=$('#ready-filters');b.innerHTML=filterWord();b.setAttribute('aria-expanded',String(shared.panel));if(key)$(key)?.focus();
 const n=sharedFound().length;$('#shared-say').textContent=`${fmt(n)} ${n===1?'guide':'guides'}`;
}
function findGuidePage(){
 const one=shared.one&&shared.list?.find(g=>g.n===shared.one),top=heading('Ready-made guides','Pick one and it’s yours. No AI needed.','✦ — GUIDES —');
 if(shared.list&&Date.now()-shared.asked>4000){shared.asked=Date.now();api('/guides/ready').then(r=>{if(JSON.stringify(r.accounts)!==JSON.stringify(shared.accounts)){shared.accounts=r.accounts;sharedDraw()}}).catch(()=>{})} // Steam may have been connected since
 if(!shared.list){loadShared();return `${top}<p class="guide-look"><i aria-hidden="true"></i>Fetching the list from GitHub…</p>`}
 if(one)return readyPage(one);shared.one=0;
 return `${top}${shared.error?`<div class="make-note" role="alert"><b>The list couldn’t be fetched.</b><p>${H(shared.error)}</p></div>`:''}
 ${shared.error&&!shared.list.length?'':`<div class="ready-search"><input id="shared-q" class="search-input" type="search" placeholder="Search for a game" aria-label="Search ready-made guides" value="${H(shared.q)}" autocomplete="off"><button type="button" class="button button-outline" id="ready-filters" aria-expanded="${shared.panel}" aria-controls="shared-panel">${filterWord()}</button></div><div class="ready-chips" id="shared-chips" role="group" aria-label="Show only">${sharedChips()}</div><p class="visually-hidden" id="shared-say" role="status"></p><div id="shared-panel">${sharedPanel()}</div><div id="shared-rows">${sharedRows()}</div>`}
 <p class="small muted">The list comes from ${externalLink(shared.home||'https://github.com/TomWhite95/YourMediaDashboard/issues/1','this project’s page on GitHub','subtle-link')}. <button type="button" class="subtle-link" id="shared-refresh">Look again</button></p><p class="small muted">What you search for stays on your PC. Guides are made by other people, so check anything that looks odd. They can’t see your dashboard, your files or the internet.</p>`;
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
 try{const r=await api('/build/retro/key',{method:'POST',body:JSON.stringify({key:form.key.value,user:form.user.value})});shared.accounts={...shared.accounts,retro:'on'};if(guideInfo){guideInfo.retro_key=true;guideInfo.retro=r.retro_name}if(ownInfo){ownInfo.retro=true;ownInfo.retro_name=r.retro_name}closeModal();toast('RetroAchievements connected');if(!agReturn())sharedDraw()}
 catch(err){b.disabled=false;form.querySelector('.field-error').textContent=err.message}
});

// ------------------------------------------------------------------ events
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-shared]')){const g=shared.list.find(x=>x.n===+b.dataset.shared),from=state.items.find(i=>String(i.id)===inbox.item);if(!from||g&&!sameTitle(from.title,g.game)&&!howWell(g,from.title))inbox.item=g&&mineFor(g)?String(mineFor(g).item.id):'';takeGuide(()=>api('/guides/ready/'+b.dataset.shared),'Fetching the guide…')}
 else if(b=hit('#shared-refresh'))busyButton(b,()=>loadShared(true));
 else if(hit('[data-shared-make]')){if(shared.q)Object.assign(make,{game:shared.q.trim(),steam:null,store:'',dlc:''});navigate('make')}
 else if(b=hit('[data-ready-on]')){OUT.forEach(k=>shared.on.delete(k));if(b.dataset.readyOn)shared.on.add(b.dataset.readyOn);sharedDraw()}
 else if(b=hit('[data-ready-open]'))openReady(+b.dataset.readyOpen);
 else if(hit('[data-ready-list]')){const n=shared.one;shared.one=0;render();const at=document.querySelector(`[data-ready-open="${n}"]`);at?.scrollIntoView({block:'center'});at?.focus()}
 else if(hit('[data-ready-tests]')){shared.more=!shared.more;render();$('[data-ready-tests]')?.focus()}
 else if(hit('#ready-filters')){shared.panel=!shared.panel;sharedDraw();if(shared.panel)$('#shared-panel input,#shared-panel select')?.focus()}
 else if(hit('[data-ready-show]')){shared.panel=false;sharedDraw();$('#ready-filters').focus()}
 else if(b=hit('[data-ready-connect]')){const k=b.dataset.readyConnect;k==='retro'?retroConnect():k==='paused'?navigate('settings','connections'):navigate('steam')}
 else if(hit('[data-ready-clear]')){Object.assign(shared,NO_FILTERS(),{sort:'best'});sharedDraw();(shared.panel?$('[data-ready-clear]'):$('#shared-q'))?.focus()}
 else if(b=hit('[data-find-guide]')){const form=$('#entry-form');findGuide(b.dataset.findGuide||(form?$('#edit-title').value.trim():$('#make-game')?.value.trim())||'',b.dataset.item||form?.dataset.itemId)}
});
document.addEventListener('input',e=>{if(e.target.id==='shared-q'){shared.q=e.target.value;sharedDraw()}});
document.addEventListener('change',e=>{const k=e.target.dataset?.readyBox;if(k){shared.on.has(k)?shared.on.delete(k):shared.on.add(k);if(k==='auto'&&!shared.on.has(k))shared.tested=''}else if(e.target.dataset?.readyPick)shared[e.target.dataset.readyPick]=e.target.value;else return;sharedDraw()});
