/* Your Media Dashboard: statuses and their colours, categories, editing several at once, the days Steam knows,
   and the bar that shows how far an import is. Loaded before app.js; everything here runs once app.js has started. */
'use strict';

// ------------------------------------------------------------------ statuses
const ownStatuses=()=>state.profile.statuses||[];
// The seven usual ones and your own. In a library, the waiting list has the name that fits there.
const statusFor=(name,type)=>name==='Wishlist'&&type?waitName(type):name;
// A library can come with words of its own, such as Sealed and Built for LEGO. Those take the place of the usual ones there.
const libStatuses=type=>(type&&isOwn(type)?ownLib(type)?.statuses:null)||[];
const everyStatus=()=>[...ownStatuses(),...(state.profile.own||[]).flatMap(l=>l.statuses||[])];
const allStatuses=type=>libStatuses(type).length?[...libStatuses(type).map(s=>s.name),'Wishlist']:[...STATUSES.map(s=>statusFor(s,type)),...ownStatuses().map(s=>s.name)];
const WAIT_WORDS=/^(wishlist|watchlist|reading list)$/;
const DONE_WORDS=/^(completed|finished|read|watched|played)$/,BACKLOG_WORDS=/^(backlog|not started|unplayed|unread|unwatched|owned)$/,DROPPED_WORDS=/^(dropped|abandoned|did not finish|dnf)$/;
// Which of the seven usual statuses this one counts as. hint: what a friend's dashboard says about a status of theirs.
function statusBase(value,hint=''){
 const s=normalizedStatus(value);
 return DONE_WORDS.test(s)?'Completed':activeValues.has(s)?'In-Progress':BACKLOG_WORDS.test(s)?'Backlog':WAIT_WORDS.test(s)?'Wishlist':DROPPED_WORDS.test(s)?'Abandoned':STATUSES.find(x=>normalizedStatus(x)===s)||(STATUSES.includes(hint)?hint:'')||everyStatus().find(o=>normalizedStatus(o.name)===s)?.like||'';
}
const toneOf=(name,hint='')=>{const look=state.profile.status_look||{tones:{}};return look.tones[name]||look.tones[statusBase(name,hint)]||'grey'};
function toneStyle(tone,style=state.profile.status_look?.style){const c=state.profile.tones?.[tone];const n=state.profile.night_tones?.[tone];return !c?'':style==='bold'?`background:${c[2]};color:#fff`:`background:${c[0]};color:${c[1]}`+(n?`;background:light-dark(${c[0]},${n[0]});color:light-dark(${c[1]},${n[1]})`:'')}
const statusPill=i=>`<span class="pill" style="${toneStyle(toneOf(status(i),i.attrs.status_like))}">${H(status(i))}</span>`;
const likeOptions=now=>STATUSES.map(s=>`<option ${s===now?'selected':''}>${s}</option>`).join('');
const waitWords=n=>n==='Wishlist'?[...new Set(TYPES().map(waitName))].join(' / '):n;
function statusSettings(){
 const p=state.profile,look=p.status_look,same=s=>s.style===look.style&&STATUSES.every(n=>s.tones[n]===look.tones[n]),count=name=>state.items.filter(i=>normalizedStatus(i.attrs.status)===normalizedStatus(name)).length;
 const dots=name=>`<div class="tone-dots" role="group" aria-label="Colour for ${H(name)}">${Object.keys(p.tones).map(t=>`<button type="button" data-tone="${t}" data-for="${H(name)}" aria-pressed="${toneOf(name)===t}" title="${t[0].toUpperCase()+t.slice(1)}" style="background:${p.tones[t][2]}"></button>`).join('')}</div>`;
 return `<p class="tick-title">Colours</p><div class="status-sets" role="radiogroup" aria-label="Status colours">${Object.entries(p.status_sets).map(([k,s])=>`<button type="button" class="status-set" role="radio" aria-checked="${same(s)}" data-status-set="${k}"><b>${H(s.name)}</b><span>${STATUSES.map(n=>`<i class="pill" style="${toneStyle(s.tones[n],s.style)}">${n}</i>`).join('')}</span></button>`).join('')}</div>
 <details class="status-each" ${state.statusOpen?'open':''}><summary>Choose each colour yourself</summary>${allStatuses().map(n=>`<div class="status-line"><span class="pill" style="${toneStyle(toneOf(n))}">${H(waitWords(n))}</span>${dots(n)}</div>`).join('')}<label class="tick"><input type="checkbox" id="status-bold" ${look.style==='bold'?'checked':''}><span>Strong colours with white text</span></label>${everyCategory().length?`<p class="tick-title">Your categories</p>${everyCategory().map(c=>`<div class="status-line">${categoryPill(c.name)}${categoryDots(c.name)}</div>`).join('')}`:''}</details>
 <p class="tick-title">Hide on my library pages</p><div class="hide-ticks">${allStatuses().map(n=>`<label class="tick"><input type="checkbox" data-hide-status="${H(n)}" ${hiddenStatuses().includes(n)?'checked':''}><span>${H(waitWords(n))}</span></label>`).join('')}</div><p class="small muted">Nothing is deleted. They still count in your totals, friends still see them, and choosing one in the status filter shows it.</p>
 <p class="tick-title">Your own statuses</p>${ownStatuses().length?`<ul class="own-statuses">${ownStatuses().map(s=>`<li><form data-status-form="${H(s.name)}"><input name="name" maxlength="30" value="${H(s.name)}" aria-label="Name"><label>counts as <select name="like" aria-label="Counts as">${likeOptions(s.like)}</select></label><span class="small muted">${fmt(count(s.name))} ${count(s.name)===1?'entry':'entries'}</span><button class="button button-outline" type="submit">Save</button><button type="button" class="button button-danger" data-status-remove="${H(s.name)}">Remove</button><div class="field-error" role="alert"></div></form></li>`).join('')}</ul>`:'<p class="small muted">None yet. For example “Replaying”, “100% done” or “Lent to a friend”.</p>'}
 <form data-status-form="" class="new-status-form"><input name="name" maxlength="30" placeholder="Name it" aria-label="Name of the new status" autocomplete="off"><label>counts as <select name="like" aria-label="Counts as">${likeOptions('In-Progress')}</select></label><button class="button button-primary" type="submit">Add</button><div class="field-error" role="alert"></div></form>
 <p class="small muted">“Counts as” keeps your totals, charts and home page right. A status that counts as Completed is added to what you’ve finished.</p>`;
}
async function saveStatus(body){
 const r=await api('/statuses',{method:'POST',body:JSON.stringify(body)});applyProfile(r.profile);if(r.moved)takeItems(await api('/items'));
 const box=$('#statuses');if(box)box.innerHTML=statusSettings();return r;
}
const saveStatusLook=look=>saveStatus({action:'look',look:{style:look.style,tones:{...state.profile.status_look.tones,...look.tones}}});

// ---- statuses kept out of sight on the library pages. They still count, and choosing one in the filter shows it.
const hiddenStatuses=()=>state.profile.status_look?.hidden||[];
function isHidden(i){const h=hiddenStatuses();if(!h.length)return false;const s=normalizedStatus(status(i)),own=ownStatuses().find(o=>normalizedStatus(o.name)===s);return h.includes(own?own.name:statusBase(s))}
const outOfSight=i=>state.filter==='all'&&state.libTab!=='waiting'&&!state.peek&&isHidden(i);
const hideStatus=(name,on)=>saveStatus({action:'hide',name,on});
function hideOptions(statuses){const h=hiddenStatuses(),there=allStatuses().filter(s=>h.includes(s)||statuses.some(x=>x===s||statusChoice(x)===s||s==='Wishlist'&&statusBase(x)===s));return there.length?`<optgroup label="Out of sight">${there.map(s=>`<option value="@${h.includes(s)?'show':'hide'}:${H(s)}">${h.includes(s)?'Stop hiding':'Hide'} ${H(statusFor(s,names[state.page]?state.page:''))}</option>`).join('')}</optgroup>`:''}
function countLine(shown,base){
 const away=state.filter==='all'?base.filter(i=>isHidden(i)):[];const all=`Showing ${fmt(shown)} of ${fmt(base.length)} entries`;if(!away.length)return all;
 return `${all} · ${fmt(away.length)} ${state.peek?'normally hidden':'hidden'} (${H([...new Set(away.map(i=>{const s=status(i);return ownStatuses().some(o=>o.name===s)?s:statusBase(s)}))].join(', '))}) <button type="button" class="subtle-link" data-peek>${state.peek?'Hide them again':'Show them'}</button>`;
}

// ---- what else to show on your cards
const CARD_FACTS={start:['Start dates','On anything that has one.'],abandoned:['The day you abandoned something','Add it when you edit an entry with that status.'],on_hold:['Since when something is on hold','Add it when you edit an entry with that status.'],steam_hours:['Hours on games from Steam','Finished or not. On unless you untick it.'],hours:['Hours and pages so far','On everything, not just what’s completed.']};
const cardSettings=()=>`${feature('achievements')&&names.games?`<label class="import-type">Completion percentage on games <select id="pct-mode">${[['score','Same as Gamerscore'],['guide','Everything in the guide'],['off','Off']].map(([k,l])=>`<option value="${k}" ${(percentsOff()?'off':state.profile.completion)===k?'selected':''}>${l}</option>`).join('')}</select></label><p class="small muted">With Gamerscore, 720 of 1000 G is 72%. A guide without a score uses its checklist.</p>`:''}<p>Completed entries always show when you finished and how long it took. Add more:</p>${Object.entries(CARD_FACTS).map(([k,[name,note]])=>`<label class="tick"><input type="checkbox" data-card-fact="${k}" ${state.profile.cards?.[k]?'checked':''}><span><b>${name}</b><br><small>${note}</small></span></label>`).join('')}`;
document.addEventListener('change',async e=>{const k=e.target.dataset?.cardFact;if(!k)return;const on=e.target.checked;
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({cards:{...state.profile.cards,[k]:on}})}))}catch(x){e.target.checked=!on;toast(x.message,true)}
});

async function setPercents(change){applyProfile(await api('/profile',{method:'POST',body:JSON.stringify(change)}))}
document.addEventListener('change',e=>{if(e.target.id!=='pct-mode')return;const v=e.target.value;setPercents(v==='off'?{completion_off:true}:{completion:v,completion_off:false}).catch(x=>toast(x.message,true))});
document.addEventListener('click',e=>{const b=e.target.closest?.('#pct-switch');if(b)busyButton(b,async()=>{await setPercents({completion_off:!percentsOff()});const y=scrollY;render();window.scrollTo({top:y});$('#pct-switch')?.focus({preventScroll:true})})});

// ------------------------------------------------------------------ categories
const splitCategories=text=>{const seen=new Map();for(const c of String(text||'').split(/[,;|\n]/)){const name=c.trim().replace(/\s+/g,' ').slice(0,40);if(name&&!seen.has(name.toLowerCase()))seen.set(name.toLowerCase(),name)}return [...seen.values()]};
const categoriesOf=i=>splitCategories(i.attrs.categories);
const hasCategory=(i,name)=>categoriesOf(i).some(c=>c.toLowerCase()===name.toLowerCase());
function everyCategory(items=state.items){const all=new Map();for(const i of items)for(const c of categoriesOf(i)){const k=c.toLowerCase(),e=all.get(k)||{name:c,items:[]};e.items.push(i);all.set(k,e)}return [...all.values()].sort((a,b)=>a.name.localeCompare(b.name))}
// Grey unless you chose a colour. Always the soft kind, so the status stays the one that stands out.
const categoryTone=name=>state.profile.category_tones?.[name.toLowerCase()]||'grey';
const categoryIcon=name=>state.profile.category_icons?.[name.toLowerCase()]||mark('tag'),ownIcon=name=>state.profile.category_icons?.[name.toLowerCase()]?categoryIcon(name)+' ':'';
const ICONS='🛋️ 🤝 👨‍👩‍👧 👶 🐶 🐱 🌙 ☀️ 🌧️ ❄️ 🔥 🌈 ⭐ ❤️ 💎 🏆 🎯 🎲 🧩 🕹️ 🎮 📚 📖 🎧 🎬 📺 🍿 🎵 🎄 🎃 😂 😭 😱 😴 🤯 😈 👻 👽 🤖 🧙 🐉 ⚔️ 🏎️ ⚽ 🚀 🗺️ 🔍 🕵️ 🧠 💼 💸 🎁 📦 🔁 ⏳ 💤 ☕ 🍕 🌱 🇬🇧'.split(' ');
// The button shows what it has now; the choices fold out under it. An empty name is the category that is being made.
const iconPicker=(name,now=name?state.profile.category_icons?.[name.toLowerCase()]||'':'')=>`<details class="icon-pick" data-icon-for="${H(name)}"><summary><span class="icon-now">${now||mark('tag')}</span>${now?'Change emoji':'Choose an emoji'}</summary><div class="icon-box"><div class="icon-grid" role="group" aria-label="Emoji">${ICONS.map(x=>`<button type="button" data-icon="${x}" aria-label="${x}" aria-pressed="${x===now}">${x}</button>`).join('')}</div><div class="icon-own"><input data-icon-own maxlength="40" placeholder="Or paste any other" aria-label="Any other emoji" autocomplete="off"><button type="button" class="button button-outline" data-icon-use>Use it</button>${now?'<button type="button" class="subtle-link" data-icon="">No emoji</button>':''}</div><p class="small muted">On Windows, press <b>Windows key + .</b> in the box to see them all.</p><div class="icon-error" role="alert"></div></div></details>`;
async function pickIcon(box,icon){
 const name=box.dataset.iconFor,problem=box.querySelector('.icon-error');problem.textContent='';
 if(!name){const next=document.createElement('div');next.innerHTML=iconPicker('',icon);const made=next.firstElementChild;made.dataset.chosen=icon;box.replaceWith(made);made.querySelector('summary').focus();return}
 try{await saveStatus({action:'category',name,icon});if(box.closest('.deck-modal')){factsDialog(box.closest('.deck-modal').querySelector('[data-key]').dataset.key);if(state.page==='home')render()}else render()}catch(x){problem.textContent=x.message}
}
const categoryPill=name=>`<span class="pill category-pill" style="${toneStyle(categoryTone(name),'soft')}"><i aria-hidden="true">${categoryIcon(name)}</i><span>${H(name)}</span></span>`;
// The status with the categories next to it. On a card: the first three, and how many more there are.
function pillRow(i,all=false){
 const c=categoriesOf(i),with_=matePill(i);if(!c.length)return with_?`<div class="pill-row">${statusPill(i)}${with_}</div>`:statusPill(i);const shown=all||c.length<5?c:c.slice(0,3),more=c.slice(shown.length);
 return `<div class="pill-row">${statusPill(i)}${with_}${shown.map(n=>all?`<button type="button" class="pill-button" data-open-category="${H(n)}" title="Open ${H(n)}">${categoryPill(n)}</button>`:categoryPill(n)).join('')}${more.length?`<span class="pill category-pill" style="${toneStyle('grey','soft')}" title="${H(more.join(', '))}">+${more.length}</span>`:''}</div>`;
}
const categoryDots=name=>`<div class="tone-dots" role="group" aria-label="Colour for ${H(name)}">${Object.keys(state.profile.tones).map(t=>`<button type="button" data-category-tone="${t}" data-for="${H(name)}" aria-pressed="${categoryTone(name)===t}" title="${t[0].toUpperCase()+t.slice(1)}" style="background:${state.profile.tones[t][2]}"></button>`).join('')}</div>`;
// Games by where their achievements come from: Steam's own list, the guide's own, or nowhere.
const ACH_KINDS={any:'With achievements',steam:'Steam achievements',retro:'RetroAchievements',custom:'Custom achievements',none:'No achievements'};
const achKind=i=>i.achievement_kind||'none',isKind=(i,k)=>k==='any'?achKind(i)!=='none':achKind(i)===k,ofKind=i=>!state.ach||i.type!=='games'||isKind(i,state.ach);
const achFilter=(items,type)=>type!=='games'||!feature('achievements')?'':`<select id="ach-filter" class="filter-select" aria-label="Filter by achievements"><option value="">Achievements: all</option>${Object.entries(ACH_KINDS).map(([k,v])=>`<option value="${k}" ${state.ach===k?'selected':''}>${v} (${fmt(items.filter(i=>isKind(i,k)).length)})</option>`).join('')}</select>`;
// Each category can be the only kind you see, be out of sight, or be left alone. As many as you like, and remembered for each library.
const NO_CATEGORY='\u2014';
const catPlace=()=>names[state.page]?state.page:'search',catLook=()=>{const l=state.profile.category_look?.[catPlace()];return {show:l?.show||[],hide:l?.hide||[]}};
const inAny=(i,list)=>list.some(c=>c===NO_CATEGORY?!categoriesOf(i).length:hasCategory(i,c));
const catOn=()=>state.page==='categories'?0:catLook().show.length+catLook().hide.length;
// Searching finds what's hidden too.
function inCategory(i){if(state.page==='categories')return true;const l=catLook();return (!l.show.length||inAny(i,l.show))&&(!l.hide.length||Boolean(state.q)||state.peek||!inAny(i,l.hide))}
function categoryFilter(items){
 const l=catLook(),there=everyCategory(items).map(c=>c.name),gone=[...l.show,...l.hide].filter(c=>c!==NO_CATEGORY&&!there.some(t=>t.toLowerCase()===c.toLowerCase())),all=[...there,...gone];if(state.page==='categories'||!all.length)return '';
 const is=(c,k)=>l[k].some(x=>x.toLowerCase()===c.toLowerCase()),row=(c,label)=>`<li><span>${label}</span><span class="cat-two" role="group" aria-label="${H(c===NO_CATEGORY?'No category':c)}"><button type="button" data-cat-look="show" data-cat="${H(c)}" aria-pressed="${is(c,'show')}">Only</button><button type="button" data-cat-look="hide" data-cat="${H(c)}" aria-pressed="${is(c,'hide')}">Hide</button></span></li>`;
 return `<details class="cat-looks" ${state.catOpen?'open':''}><summary><b>Categories</b> <small>${catSay()||'Show only some, or hide some'}</small></summary><ul>${all.map(c=>row(c,`${ownIcon(c)}${H(c)}`)).join('')}${row(NO_CATEGORY,'<i>No category</i>')}</ul><p class="small muted">Nothing is deleted, and it all still counts. Searching finds what’s hidden too. This is remembered for this library.</p></details>`;
}
const catSay=()=>{const l=catLook(),n=(k,w)=>k?`${fmt(k)} ${k===1?'category':'categories'} ${w}`:'';return [l.show.length?`only ${l.show.map(c=>c===NO_CATEGORY?'no category':c).slice(0,3).join(', ')}${l.show.length>3?'…':''}`:'',n(l.hide.length,'hidden')].filter(Boolean).join(' · ')};
async function setCatLook(change){
 const place=catPlace(),l=catLook(),next=change?{show:l.show.filter(c=>c.toLowerCase()!==change.name.toLowerCase()),hide:l.hide.filter(c=>c.toLowerCase()!==change.name.toLowerCase())}:{show:[],hide:[]};
 if(change?.to)next[change.to].push(change.name);
 applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({category_look:{...state.profile.category_look,[place]:next}})}));
}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-cat-look]'),all=e.target.closest?.('[data-cat-all]');if(!b&&!all)return;
 const key=b&&[b.dataset.cat,b.dataset.catLook],again=()=>{renderResults();const p=$('.cat-looks');if(!p)return;const box=document.createElement('div');box.innerHTML=categoryFilter(shownItems());p.replaceWith(box.firstChild);if(key)[...document.querySelectorAll('[data-cat-look]')].find(x=>x.dataset.cat===key[0]&&x.dataset.catLook===key[1])?.focus({preventScroll:true})};
 setCatLook(b?{name:key[0],to:b.getAttribute('aria-pressed')==='true'?'':key[1]}:null).then(again).catch(x=>toast(x.message,true));
});
document.addEventListener('toggle',e=>{if(e.target.matches?.('.cat-looks'))state.catOpen=e.target.open},true);
function categoryField(value,label='Your categories'){
 const on=splitCategories(value),known=everyCategory().map(c=>c.name),all=[...known,...on.filter(c=>!known.some(k=>k.toLowerCase()===c.toLowerCase()))];
 return `<div class="form-field wide category-field"><label for="category-new">${label}</label><input type="hidden" name="categories" id="field-categories" value="${H(on.join(', '))}"><div class="category-chips">${all.map(c=>`<button type="button" class="category-chip" data-category-toggle="${H(c)}" aria-pressed="${on.some(x=>x.toLowerCase()===c.toLowerCase())}">${ownIcon(c)}${H(c)}</button>`).join('')}<button type="button" class="category-chip chip-more" data-category-new>New one</button></div><div class="inline-form" hidden><input id="category-new" maxlength="40" placeholder="New one, such as Cosy or Co-op" autocomplete="off"><button type="button" class="button button-outline" data-category-add>Add</button></div></div>`;
}
function setCategories(box,names){const now=splitCategories(names.join(',')),slot=box.querySelector('#field-categories');slot.value=now.join(', ');const typed=box.querySelector('#category-new').value;const next=document.createElement('div');next.innerHTML=categoryField(slot.value,box.querySelector('label').textContent);const was=box.querySelector('.inline-form').hidden,now2=next.firstElementChild;if(!was){now2.querySelector('.inline-form').hidden=false;now2.querySelector('[data-category-new]').hidden=true}box.replaceWith(now2);return typed}
function addTypedCategory(box){const input=box.querySelector('#category-new'),names=splitCategories(input.value);if(!names.length)return;setCategories(box,[...splitCategories(box.querySelector('#field-categories').value),...names]);$('#category-new')?.focus()}
function categoriesPage(){
 const all=everyCategory();
 if(state.category){
  const list=shownItems();
  return `${heading(state.category,`${fmt(list.length)} ${list.length===1?'entry':'entries'} in this category.`,`${categoryIcon(state.category)} — CATEGORY —`,`<div class="heading-actions"><button type="button" class="button button-outline" data-to="categories">All categories</button><button type="button" class="button button-outline" data-category-rename>Rename</button><button type="button" class="button button-danger" data-category-remove>Remove category</button><button type="button" class="button button-primary" data-category-fill="${H(state.category)}">${mark('plus')} Put things in it</button></div>`)}<div class="category-colour">${categoryPill(state.category)}${categoryDots(state.category)}${iconPicker(state.category)}</div>${filters(list,null)}${countRow()}<div id="library-results"></div>`;
 }
 return `${heading('My categories','Group things your own way. An entry can be in as many as you like.','◈ — YOUR OWN SHELVES —')}
 <section class="panel make-part"><h2>Make one</h2><form id="category-form"><div class="inline-form"><input name="name" maxlength="40" placeholder="Cosy, Co-op, Lent out, Read with the kids…" aria-label="Name of the category" autocomplete="off"><button class="button button-primary" type="submit">Next: choose what goes in</button></div>${iconPicker('')}<div class="field-error" role="alert"></div></form><p class="small muted">You can also add one while editing an entry. Friends don’t see your categories.</p></section>
 ${all.length?`<div class="category-shelf">${all.map(c=>`<button type="button" class="category-card" data-open-category="${H(c.name)}"><span class="category-covers">${c.items.filter(i=>i.cover).slice(0,4).map(i=>`<img src="${H(i.cover)}" alt="" loading="lazy">`).join('')||`<i>${categoryIcon(c.name)}</i>`}</span><b><i class="tone-spot" style="background:${state.profile.tones[categoryTone(c.name)][2]}"></i>${ownIcon(c.name)}${H(c.name)}</b><small>${fmt(c.items.length)} ${c.items.length===1?'entry':'entries'}</small></button>`).join('')}</div>`:''}`;
}
function openCategory(name){closeModal();navigate('categories');state.category=name;render();window.scrollTo({top:0})}
const listPage=()=>Boolean(names[state.page])&&!['calendar','unwatched'].includes(state.libTab)||state.page==='search'||state.page==='categories'&&Boolean(state.category);
const shownItems=()=>names[state.page]?totals(state.page).filter(i=>state.libTab!=='waiting'||isWaiting(i)):state.page==='search'?state.items:state.page==='categories'&&state.category?state.items.filter(i=>hasCategory(i,state.category)):[];

// ------------------------------------------------------------------ several at once
const picks={on:false,set:new Set(),last:null,target:''};
function stopPicking(){picks.on=false;picks.set.clear();picks.last=null;picks.target='';pickBar()}
function startPicking(target=''){picks.on=true;picks.target=target;picks.set.clear();picks.last=null}
function togglePick(id,range=false){
 const shown=[...document.querySelectorAll('[data-pick]')].map(x=>+x.dataset.pick),on=!picks.set.has(id),a=shown.indexOf(picks.last),b=shown.indexOf(id);
 for(const n of range&&a>=0&&b>=0?shown.slice(Math.min(a,b),Math.max(a,b)+1):[id])on?picks.set.add(n):picks.set.delete(n);
 picks.last=id;markPicks();
}
function markPicks(){for(const card of document.querySelectorAll('[data-pick]'))card.setAttribute('aria-checked',picks.set.has(+card.dataset.pick));pickBar()}
const picked=()=>state.items.filter(i=>picks.set.has(i.id));
function pickBar(){
 const bar=$('#pick-bar'),n=picks.on?picked().length:0,show=picks.on&&listPage();bar.hidden=!show;document.body.classList.toggle('picking',show);if(!show)return;
 const shown=[...document.querySelectorAll('[data-pick]')].map(x=>+x.dataset.pick),all=shown.length&&shown.every(id=>picks.set.has(id));
 bar.innerHTML=`<b>${picks.target?`For “${H(picks.target)}”: `:''}${fmt(n)} selected</b><button type="button" class="button button-outline" data-pick-all ${shown.length?'':'disabled'}>${all?'Unselect':'Select'} all ${fmt(shown.length)} shown</button>${picks.target?`<button type="button" class="button button-primary" data-pick-put ${n?'':'disabled'}>Put in ${H(picks.target)}</button>`:`<button type="button" class="button button-primary" data-pick-edit ${n?'':'disabled'}>Edit</button><button type="button" class="button button-danger" data-pick-delete ${n?'':'disabled'}>Delete</button>`}<button type="button" class="button button-outline" data-pick-stop>${picks.target?'Cancel':'Done'}</button>`;
}
function openModal(html){$('#modal-root').innerHTML=html;$('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false')}
const modalTop=(eyebrow,title)=>`<div class="modal-head"><div><div class="eyebrow">${eyebrow}</div><h2>${title}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div>`;
const entries=n=>`${fmt(n)} ${n===1?'entry':'entries'}`;
function editPicked(){
 const list=picked(),dated=list.filter(i=>isOwn(i.type)&&/^(19|20)\d\d$/.test(i.attrs.year||'')).length,cameOut=dated?`<option value="year">The year it came out${dated<list.length?` (known for ${fmt(dated)})`:''}</option>`:'',known=k=>list.filter(i=>state.known[i.id]?.[k]).length,got=known('got'),played=known('played'),inUse=everyCategory(list),films=list.filter(i=>i.type==='movies').length,shows=list.filter(i=>i.type==='shows').length,out=(one,many)=>films||shows?`<option value="${one}">${shows?many+(films?', or the film came out':''):'The day it came out'}${films+shows<list.length?` (${fmt(films+shows)} of them)`:''}</option>`:'';
 openModal(`<div class="modal bulk-modal" role="dialog" aria-modal="true" aria-label="Edit several">${modalTop('SEVERAL AT ONCE',`Edit ${entries(list.length)}`)}<form id="bulk-form"><p class="small muted">Only what you change here is changed. You can undo it straight afterwards.</p>
 <div class="form-grid"><div class="form-field wide"><label for="bulk-status">Status</label><select id="bulk-status" name="status"><option value="">Leave as it is</option>${allStatuses(new Set(list.map(i=>i.type)).size===1?list[0].type:'').map(s=>`<option value="${H(s)}">${H(s==='Wishlist'&&new Set(list.map(i=>i.type)).size>1?'Wishlist, Watchlist or Reading List':s)}</option>`).join('')}</select></div>
 ${categoryField('','Put in these categories')}
 ${inUse.length?`<div class="form-field wide"><label>Take out of</label><div class="bulk-out">${inUse.map(c=>`<label class="tick"><input type="checkbox" name="remove" value="${H(c.name)}"><span>${H(c.name)} (${fmt(c.items.length)})</span></label>`).join('')}</div></div>`:''}
 <div class="form-field"><label for="bulk-start">Start date</label><select id="bulk-start" name="start_date"><option value="">Leave as it is</option>${got?`<option value="got">The day I got it on Steam (known for ${fmt(got)})</option>`:''}${out('first','When it first aired')}${cameOut}<option value="here">The day I added it here</option><option value="same">Same as the day finished</option><option value="day">Choose a day</option><option value="clear">I don’t know (empties it)</option></select><input type="date" name="start_date_day" aria-label="Start date: day" hidden></div>
 <div class="form-field"><label for="bulk-end">Completion date</label><select id="bulk-end" name="completed_date"><option value="">Leave as it is</option>${played?`<option value="played">The day I last played, from Steam (known for ${fmt(played)})</option>`:''}${out('last','When it finished airing')}${cameOut}<option value="day">Choose a day</option><option value="clear">I don’t know (empties it)</option></select><input type="date" name="completed_date_day" aria-label="Completion date: day" hidden><p class="small muted">Only used on finished ones.</p></div>
 <label class="tick wide" id="bulk-keep" hidden><input type="checkbox" name="keep" checked><span>Leave dates I’ve already filled in</span></label></div>
 ${feature('friends')||list.some(isPrivate)?`<div class="form-field"><label for="bulk-private">Friends</label><select id="bulk-private" name="private"><option value="">Leave as it is</option><option value="yes">Private: hide from friends</option><option value="no">Show to friends</option></select></div>`:''}
 <div class="field-error" role="alert"></div><div class="modal-footer"><div></div><div class="right-actions"><button type="button" class="button button-outline" data-close="1">Cancel</button><button type="submit" class="button button-primary">Change ${entries(list.length)}</button></div></div></form></div>`);
 $('#bulk-status').focus();
}
function deletePicked(){
 const list=picked(),guides=list.filter(i=>i.walkthrough_file).length;
 openModal(`<div class="modal" style="max-width:560px" role="dialog" aria-modal="true" aria-label="Delete entries">${modalTop('DELETE',`Delete ${entries(list.length)}?`)}<p>${list.slice(0,6).map(i=>H(i.title)).join(', ')}${list.length>6?` and ${fmt(list.length-6)} more`:''}.</p><p>${guides?`This takes ${guides===1?'a guide':fmt(guides)+' guides'} with all progress too. `:''}<b>It can’t be undone.</b> <a href="/api/backup" class="subtle-link">Download a backup first</a></p><form id="delete-form"><label for="delete-word">Type <b>DELETE</b> to go ahead</label><input id="delete-word" autocomplete="off" autocapitalize="characters" spellcheck="false"><div class="field-error" role="alert"></div><div class="modal-footer"><div></div><div class="right-actions"><button type="button" class="button button-outline" data-close="1">Keep them</button><button type="submit" class="button button-danger" disabled>Delete ${entries(list.length)}</button></div></div></form></div>`);
 $('#delete-word').focus();
}
// When shows and films came out, looked up one by one: {id: {first, last}}. A wrong match is worse than no match, so only the very same name counts.
const airedDays=new Map();
async function lookAired(list,say){
 const groups=new Map(),plain=t=>moodKey(t),today=localDate(),out={},missing=[];
 for(const i of list){const maze=i.type==='shows'&&String(i.attrs.links||'').match(/tvmaze\.com\/shows\/(\d{1,9})/)?.[1]||'',k=[i.type,maze||plain(i.title),i.type==='movies'?i.attrs.year||'':''].join('|');groups.set(k,{maze,items:[...(groups.get(k)?.items||[]),i]})}
 let n=0;for(const [k,{maze,items}] of groups){
  const i=items[0];say(++n,groups.size,i.title);let got=airedDays.get(k);
  if(!got){
   let id=maze;if(!id){const hits=(await api('/several/find',{method:'POST',body:JSON.stringify({type:i.type,line:i.title,quick:true})})).hits.filter(h=>plain(h.title)===plain(i.title)),year=Number(i.attrs.year)||0,near=hits.filter(h=>!year||!h.year||Math.abs(h.year-year)<2),same=near.filter(h=>+h.year===year);
    id=String((hits.length===1&&(i.type==='shows'||near.length)?hits:near.length===1?near:same.length===1?same:[])[0]?.id||'')}
   got=id?await api('/lookup/pick?'+new URLSearchParams({type:i.type,id,title:i.title})):{};airedDays.set(k,got)}
  for(const x of items){const season=x.type==='shows'&&isSeason(x.attrs)?got.seasons?.find(s=>s.number===Number(x.attrs.series_number))||{}:got.released||{},days={};for(const w of ['first','last'])if(season[w]&&season[w]<=today)days[w]=season[w];if(days.first||days.last)out[x.id]=days;else missing.push(x)}
 }
 return {out,missing};
}
let changedLast=null;
async function changeMany(body){
 const r=await api('/items/bulk',{method:'POST',body:JSON.stringify(body)});takeItems(await api('/items'));
 changedLast=r.changed&&!body.undo?{n:r.changed,undo:r.undo}:null;clearTimeout(changeMany.timer);changeMany.timer=setTimeout(()=>{changedLast=null;jobBar()},60000);jobBar();return r;
}

// ------------------------------------------------------------------ the bar at the top of every page
let filling=null,pace=[],fillDone=false;
function jobBar(){
 const bar=$('#job-bar');if(!bar)return;const f=filling,rows=[];
 if(f?.left){
  const total=Math.max(f.total||0,f.left),done=total-(f.covers||f.left),pct=Math.round(100*done/total),[from,to]=[pace.at(-8)||pace[0],pace.at(-1)],each=from&&to&&from[1]>to[1]?(to[0]-from[0])/(from[1]-to[1])/60000:0,left=each*(f.covers||f.left);
  fillDone=true;noteForget('steam-import');rows.push(`<div class="job"><span><b>${f.covers?'Your Steam games are in. Covers:':'Steam: genre, developer and year'}</b> ${fmt(done)} of ${fmt(total)} games${f.stuck?' · Waiting for an answer from the internet. It tries again by itself.':left?` · ${left<1.5?'about a minute':`about ${fmt(Math.round(left))} minutes`} left`:''}</span><span class="job-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="Steam import"><i style="width:${Math.max(pct,2)}%"></i></span><b class="job-pct">${pct}%</b></div>`);
 }else if(f?.total)rows.push(passing('steam-import',`<div class="job done"><span><b>✓ Your Steam import is finished.</b> ${fmt(f.total)} ${f.total===1?'game':'games'} looked up${f.none?`, ${fmt(f.none)} without a cover or details`:''}.</span><button type="button" class="button button-outline" data-finished-look>See my games</button><button type="button" class="button button-outline" data-job-close aria-label="Close this message">Close</button></div>`,async()=>{filling=await api('/steam/filling',{method:'DELETE',body:'{}'});pace=[];jobBar()}));
 rows.push(lotBar(),sevBar(),draftBar());
 if(changedLast)rows.push(`<div class="job done"><span><b>${entries(changedLast.n)} changed.</b></span><button type="button" class="button button-outline" data-change-undo>Undo</button></div>`);
 bar.innerHTML=rows.join('');
}

// ------------------------------------------------------------------ the days Steam knows
function steamDays(){
 const linked=Object.values(state.known),got=linked.filter(k=>k.got).length,played=linked.filter(k=>k.played).length;
 const start=state.items.filter(i=>state.known[i.id]?.got&&!i.attrs.start_date),end=state.items.filter(i=>state.known[i.id]?.played&&isCompleted(i)&&!i.attrs.completed_date);
 return `<section class="panel make-part" id="steam-days"><h2>Dates from Steam</h2><p>For games linked to Steam. You’ll also find these days next to the dates when you edit a game.</p>
 <p><b>The day you last played:</b> known for ${fmt(played)} ${played===1?'entry':'entries'}. ${end.length?`<button type="button" class="button button-outline" data-steam-dates="completed_date">Use it as the completion date on ${fmt(end.length)} finished ${end.length===1?'game':'games'} without one</button>`:''}</p>
 <p><b>The day you got it:</b> ${got?`known for ${fmt(got)} ${got===1?'entry':'entries'}. `:'Steam doesn’t hand this to apps, but shows it to you on a page of its own. '}${start.length?`<button type="button" class="button button-outline" data-steam-dates="start_date">Use it as the start date on ${fmt(start.length)} ${start.length===1?'game':'games'} without one</button>`:''}</p>
 <details ${got?'':'open'}><summary>${got?'Add newer games':'Bring those days in'}</summary><ol class="quick-steps"><li>Open ${ext('https://store.steampowered.com/account/licenses/','your Steam licences page')} and sign in there if it asks.</li><li>Press <b>Ctrl + A</b>, then <b>Ctrl + C</b>.</li><li>Click in this box and press <b>Ctrl + V</b>.</li></ol><form id="licence-form"><textarea name="text" rows="3" aria-label="The text of your Steam licences page" spellcheck="false" autocomplete="off"></textarea><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Read the dates</button></form><p class="small muted">Only names and dates are read, here on your PC. The rest isn’t kept. Games from a bundle may be listed under the bundle’s name, and then get no date.</p></details></section>`;
}
async function dateKnown(item){
 let d;try{d=await api(`/items/${item.id}/dates`)}catch{return}
 const form=$('#entry-form');if(!form||form.dataset.itemId!==String(item.id))return;
 const add=(key,rows)=>{const select=$(`#${key}-mode`);if(!select)return;for(const [mode,label,day] of rows)if(day){const o=document.createElement('option');o.value=mode;o.dataset.day=day;o.textContent=`${label} (${labelDate(day)})`;select.insertBefore(o,select.querySelector('[value=none]'))}};
 add('start_date',[['got','The day I got it on Steam',d.got],['first','My first Steam achievement',d.first],['here','The day I added it here',d.here]]);
 for(const key of ['completed_date','stopped_date'])add(key,[['played','The day I last played, from Steam',d.played]]);
 if(d.steam&&!d.got)$('[data-date=start_date]')?.insertAdjacentHTML('beforeend','<p class="small muted">Want the day you got it on Steam here too? See <b>Add from Steam</b>, under <b>Dates from Steam</b>.</p>');
}

// ------------------------------------------------------------------ events
function shelfClick(e){
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-pick]')){togglePick(+b.dataset.pick,e.shiftKey);return true}
 if(hit('#pick-start')){picks.on?stopPicking():startPicking();render();return true}
 if(b=hit('[data-finished]')){const type=b.dataset.finished,own=new Set(totals(type).filter(isCompleted).map(status));navigate(type);state.filter=own.size===1?[...own][0]:own.size?'@done':'all';render();window.scrollTo({top:0});return true}
 if(hit('[data-peek]')){state.peek=!state.peek;renderResults();return true}
 if(b=hit('[data-status-set]')){const s=state.profile.status_sets[b.dataset.statusSet];busyButton(b,()=>saveStatusLook(s));return true}
 if(b=hit('[data-tone]')){state.statusOpen=true;busyButton(b,()=>saveStatusLook({style:state.profile.status_look.style,tones:{[b.dataset.for]:b.dataset.tone}}));return true}
 if(b=hit('[data-category-tone]')){if($('#statuses'))state.statusOpen=true;busyButton(b,async()=>{await saveStatus({action:'category',name:b.dataset.for,tone:b.dataset.categoryTone});if(state.page==='categories')render()});return true}
 if(b=hit('[data-status-remove]')){const s=ownStatuses().find(x=>x.name===b.dataset.statusRemove);if(s&&confirm(`Remove “${s.name}”? Entries that have it become ${s.like}.`))busyButton(b,async()=>{const r=await saveStatus({action:'remove',old:s.name});toast(r.moved?`Removed. ${entries(r.moved)} now ${s.like}`:'Removed')});return true}
 if(hit('.status-each summary')){state.statusOpen=!hit('details').open;return false}
 if(b=hit('[data-category-fill]')){const name=b.dataset.categoryFill;startPicking(name);navigate('search');return true}
 if(hit('[data-category-rename]')){const from=state.category,to=splitCategories(prompt('New name:',from)||'')[0];if(to&&to!==from){const ids=shownItems().map(i=>i.id);changeMany({ids,remove:[from],add:[to]}).then(()=>saveStatus({action:'category',name:to,old:from})).then(()=>{state.category=to;render()}).catch(x=>toast(x.message,true))}return true}
 if(hit('[data-category-remove]')){const from=state.category,ids=shownItems().map(i=>i.id);if(confirm(`Remove the category “${from}”? The ${entries(ids.length)} in it stay in your collection.`))changeMany({ids,remove:[from]}).then(()=>saveStatus({action:'category',old:from})).then(()=>{navigate('categories');toast('Category removed')}).catch(x=>toast(x.message,true));return true}
 if(b=hit('[data-steam-dates]')){const key=b.dataset.steamDates,how=key==='start_date'?'got':'played',ids=state.items.filter(i=>state.known[i.id]?.[how]&&!i.attrs[key]&&(how==='got'||isCompleted(i))).map(i=>i.id);busyButton(b,async()=>{await changeMany({ids,[key]:{how}});render()});return true}
 return false;
}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-open-category]'))openCategory(b.dataset.openCategory);
 else if(b=hit('[data-icon]'))pickIcon(b.closest('.icon-pick'),b.dataset.icon);
 else if(b=hit('[data-icon-use]')){const box=b.closest('.icon-pick'),v=box.querySelector('[data-icon-own]').value.trim();if(v)pickIcon(box,v)}
 else if(b=hit('[data-category-toggle]')){const box=b.closest('.category-field'),on=splitCategories(box.querySelector('#field-categories').value),name=b.dataset.categoryToggle,is=on.some(c=>c.toLowerCase()===name.toLowerCase());setCategories(box,is?on.filter(c=>c.toLowerCase()!==name.toLowerCase()):[...on,name]);[...document.querySelectorAll('[data-category-toggle]')].find(x=>x.dataset.categoryToggle===name)?.focus()}
 else if(b=hit('[data-category-new]')){const box=b.closest('.category-field');box.querySelector('.inline-form').hidden=false;b.hidden=true;box.querySelector('#category-new').focus()}
 else if(b=hit('[data-category-add]'))addTypedCategory(b.closest('.category-field'));
 else if(hit('[data-pick-stop]')){const target=picks.target;stopPicking();target?openCategory(target):render()}
 else if(hit('[data-pick-all]')){const shown=[...document.querySelectorAll('[data-pick]')].map(x=>+x.dataset.pick),all=shown.every(id=>picks.set.has(id));for(const id of shown)all?picks.set.delete(id):picks.set.add(id);markPicks()}
 else if(hit('[data-pick-edit]'))editPicked();
 else if(hit('[data-pick-delete]'))deletePicked();
 else if(b=hit('[data-pick-put]')){const name=picks.target;busyButton(b,async()=>{await changeMany({ids:picked().map(i=>i.id),add:[name]});stopPicking();openCategory(name)})}
 else if(b=hit('[data-change-undo]'))busyButton(b,async()=>{const r=await changeMany({undo:changedLast.undo});if(state.category&&!shownItems().length)state.category='';render();toast(`${entries(r.changed)} put back`)});
 else if(b=hit('[data-job-close]')||hit('[data-finished-look]')){const go=!b.matches('[data-job-close]');busyButton(b,async()=>{filling=await api('/steam/filling',{method:'DELETE',body:'{}'});pace=[];jobBar();if(go)navigate('games')})}
 else if(b=hit('[data-new-status]')){const box=b.nextElementSibling;box.hidden=!box.hidden;box.innerHTML=box.hidden?'':`<input id="new-status-name" maxlength="30" placeholder="Name it, such as Replaying" aria-label="Name of the new status" autocomplete="off"><label>counts as <select id="new-status-like" aria-label="Counts as">${likeOptions('In-Progress')}</select></label><button type="button" class="button button-outline" data-add-status>Add</button><div class="field-error" role="alert"></div>`;$('#new-status-name')?.focus()}
 else if(b=hit('[data-add-status]')){const name=$('#new-status-name').value,slot=b.parentElement.querySelector('.field-error');b.disabled=true;
  saveStatus({action:'add',name,like:$('#new-status-like').value}).then(()=>{const s=ownStatuses().at(-1).name;b.parentElement.hidden=true;entryStatus(s);$(`[data-set-status="${CSS.escape(s)}"]`)?.focus()}).catch(x=>{slot.textContent=x.message;b.disabled=false})}
});
document.addEventListener('change',e=>{const n=e.target.dataset?.hideStatus;if(n)hideStatus(n,e.target.checked).catch(x=>{e.target.checked=!e.target.checked;toast(x.message,true)})});
document.addEventListener('input',e=>{if(e.target.id==='delete-word')e.target.form.querySelector('[type=submit]').disabled=e.target.value.trim()!=='DELETE'});
document.addEventListener('keydown',e=>{
 if(e.key!=='Enter')return;
 if(e.target.dataset?.iconOwn!==undefined){e.preventDefault();e.target.closest('.icon-pick').querySelector('[data-icon-use]').click()}
 if(e.target.id==='category-new'){e.preventDefault();addTypedCategory(e.target.closest('.category-field'))}
 if(e.target.id==='new-status-name'){e.preventDefault();$('[data-add-status]').click()}
});
document.addEventListener('change',e=>{
 const t=e.target;
 if(t.id==='status-bold'){state.statusOpen=true;saveStatusLook({style:t.checked?'bold':'soft',tones:{}}).catch(x=>toast(x.message,true))}
 if(t.closest('#bulk-form'))$('#bulk-form>.field-error').textContent='';
 if(t.id==='bulk-start'||t.id==='bulk-end'){t.nextElementSibling.hidden=t.value!=='day';$('#bulk-keep').hidden=![$('#bulk-start'),$('#bulk-end')].some(s=>s.value&&s.value!=='clear');delete $('#bulk-form').dataset.told}
});
document.addEventListener('submit',e=>{
 const form=e.target,button=form.querySelector('[type=submit]'),slot=form.querySelector('.field-error');
 const work={
  'bulk-form':async()=>{
   if($('#category-new')?.value.trim())addTypedCategory(form.querySelector('.category-field'));
   const f=new FormData(form),body={ids:picked().map(i=>i.id),status:f.get('status'),add:splitCategories(f.get('categories')),remove:f.getAll('remove'),keep:f.get('keep')==='on',...(f.get('private')?{private:f.get('private')}:{})};
   for(const k of ['start_date','completed_date'])if(f.get(k)){body[k]={how:f.get(k),day:f.get(k+'_day')};if(f.get(k)==='day'&&!f.get(k+'_day'))throw Error('Choose the day first.')}
   if(!body.status&&!body.add.length&&!body.remove.length&&!body.start_date&&!body.completed_date&&!body.private)throw Error('Nothing to change yet. Choose something above.');
   const wants=[body.start_date?.how==='first'&&'first',body.completed_date?.how==='last'&&'last'].filter(Boolean);
   if(wants.length){
    const list=picked().filter(i=>['movies','shows'].includes(i.type)),was=button.textContent;
    try{const {out,missing}=await lookAired(list,(n,of,title)=>{if(button.isConnected)button.textContent=`Looking up ${n} of ${of}…`});if(!form.isConnected)return;body.aired=out;
     if(missing.length&&form.dataset.told!==String(missing.length)){form.dataset.told=missing.length;button.textContent=was;throw Error(`No date was found for ${missing.slice(0,5).map(i=>i.title+(seasonName(i)?`, ${seasonName(i).toLowerCase()}`:'')).join('; ')}${missing.length>5?` and ${fmt(missing.length-5)} more`:''}. ${Object.keys(out).length?`Press the button again to change the rest. ${missing.length===1?'That one keeps the date it has':'Those keep the dates they have'}.`:'Choose something else for the date.'}`)}
     if(!Object.keys(out).length&&!body.status&&!body.add.length&&!body.remove.length&&!body.private&&!['start_date','completed_date'].some(k=>body[k]&&!['first','last'].includes(body[k].how)))throw Error('There’s nothing to change: no dates were found. Choose something else for the date.');
    }finally{if(button.isConnected)button.textContent=was}
   }
   const r=await changeMany(body);closeModal();stopPicking();render();if(!r.changed)toast('They were like that already');
  },
  'delete-form':async()=>{const r=await api('/items/bulk',{method:'POST',body:JSON.stringify({action:'delete',confirm:$('#delete-word').value.trim(),ids:picked().map(i=>i.id)})});takeItems(await api('/items'));closeModal();stopPicking();render();toast(`${entries(r.deleted.length)} deleted`)},
  'category-form':async()=>{const name=splitCategories(form.name.value)[0];if(!name)throw Error('Give it a name first.');if(everyCategory().some(c=>c.name.toLowerCase()===name.toLowerCase())){openCategory(name);return}const icon=form.querySelector('.icon-pick').dataset.chosen;if(icon)await saveStatus({action:'category',name,icon});startPicking(name);navigate('search')},
  'licence-form':async()=>{const r=await api('/steam/licences',{method:'POST',body:JSON.stringify({text:form.text.value})});state.known=r.known;render();toast(`Found the day for ${fmt(r.found)} of ${fmt(r.games)} games`)}
 }[form.id]||(form.dataset.statusForm!==undefined?async()=>{const old=form.dataset.statusForm,r=await saveStatus({action:old?'change':'add',old,name:form.name.value,like:form.like.value});toast(old?'Saved'+(r.moved?`, ${entries(r.moved)} renamed`:''):'Status added')}:null);
 if(!work)return;e.preventDefault();if(slot)slot.textContent='';button.disabled=true;
 work().catch(x=>{if(slot?.isConnected)slot.textContent=x.message;else toast(x.message,true)}).finally(()=>{if(button.isConnected)button.disabled=form.id==='delete-form'});
});
