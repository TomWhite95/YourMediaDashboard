/* Your Media Dashboard: a library page. Your things are on the first screen: one line with the numbers, your score folded away, the search,
   and everything else behind Filters. The same for every library, each with its own words. Loaded before app.js; it runs once app.js has started. */
'use strict';
const libPanel={open:false,score:false};
const lowName=t=>isOwn(t)?names[t]:names[t].toLowerCase(),lowOne=t=>isOwn(t)?singular[t]:singular[t].toLowerCase();
// The numbers, in the colours they've always had.
function libraryLine(type){
 const list=totals(type),done=list.filter(isCompleted),amount=Math.round(done.reduce((n,i)=>n+(Number(i.attrs.length)||0),0)*10)/10;
 const chip=(sign,n,word)=>`<span class="summary-chip"><i aria-hidden="true">${sign}</i><strong>${fmt(n)}</strong> ${H(word)}</span>`;
 return `<p class="library-summary">${chip('✦',list.length,list.length===1?lowOne(type):lowName(type))}${chip('✓',done.length,'finished')}${amount?chip('◷',amount,type==='books'?(amount===1?'page':'pages'):isOwn(type)?amountUnit(type,amount):amount===1?'hour':'hours'):''}</p>`;
}
// Everything that adds something is in one place, and it's the same one from the top of the page, the home page and the library.
function addRows(type){
 const row=(attr,name,text)=>`<button type="button" ${attr}><b>${name}</b><small>${text}</small></button>`;
 return `${row(`data-add="${type}"`,`One ${H(lowOne(type))}`,'Type its name, and the rest fills in')}${row(`data-sev-open="${type}"`,'Several at once',type==='shows'?'A list of names, or many seasons':'Type or paste a list of names')}${type==='games'?row('data-to="steam"','From Steam','Pick from your Steam library')+row('data-to="scan-games"','Find them on this PC','GOG, Epic, ROMs or a folder'):''}${row(`data-scan-into="${type}"`,'Scan a barcode','With your phone’s camera')}${row('data-to="import"','From a spreadsheet','Excel or CSV')}`;
}
const addMenu=type=>isOwn(type)?`<button type="button" class="button button-primary" data-add="${type}">Add ${H(lowOne(type))}</button><button type="button" class="button button-outline" data-scan-into="${type}">Scan</button>`:`<details class="add-menu"><summary class="button button-primary">Add ${H(lowName(type))}</summary><div class="add-list">${addRows(type)}</div></details>`;
// A library of your own has one way, so it isn't asked about.
function addWays(type){
 if(isOwn(type)){editItem(null,type);return}
 openModal(`<div class="modal type-modal add-ways" role="dialog" aria-modal="true" aria-labelledby="ways-title"><div class="modal-head"><div><div class="eyebrow">A NEW CHAPTER</div><h2 id="ways-title">Add ${H(lowName(type))}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><div class="add-list">${addRows(type)}</div></div>`);$('.add-ways .add-list button').focus();
}
document.addEventListener('click',e=>{const b=e.target.closest?.('.add-ways [data-add],.add-ways [data-to]');if(!b)return;e.stopImmediatePropagation();closeModal();b.dataset.add?editItem(null,b.dataset.add):navigate(b.dataset.to)},true);
// Your score and your place, in one line. Press it to see everybody.
function scoreLine(){
 if(!feature('achievements')||state.profile.score_hidden)return '';
 const g=customGamerscoreTotals(),f=state.friends,friends=feature('friends')&&f?.enabled?f.friends:[],players=[{me:true,name:'You',avatar:state.profile.avatar,earned:g.earned,possible:g.possible,scored_games:g.scoredGames},...friends.filter(p=>p.tracks_achievements)].sort((a,b)=>b.earned-a.earned||a.name.localeCompare(b.name)),at=players.findIndex(p=>p.me)+1;
 const place=players.length>1?`${ordinal(at)} of ${players.length}<span class="wide"> with your friends</span>`:g.scoredGames?`from ${fmt(g.scoredGames)} ${g.scoredGames===1?'guide':'guides'}`:'Your guides fill this up';
 return `<details class="score" ${libPanel.score?'open':''}><summary><img src="${H(state.profile.avatar)}" alt="" width="42" height="42"><i class="score-g" aria-hidden="true">G</i><b>${fmt(g.earned)} <small>G</small></b><span>${place}</span></summary><ol>${players.map((p,n)=>`<li class="${p.me?'me':''}"><i>${n+1}</i><img src="${H(p.avatar||'')}" alt="" loading="lazy"><b>${H(p.name)}</b><small>${fmt(p.scored_games)} ${p.scored_games===1?'game':'games'}<span class="wide">, ${fmt(p.possible)} G possible</span></small><strong>${fmt(p.earned)} G</strong></li>`).join('')}</ol><p class="score-foot"><button type="button" class="subtle-link" data-to="achievements">See Achievements</button>${feature('friends')&&players.length===1?`<button type="button" class="subtle-link" data-to="${f?.friends?.length?'settings':'friend-library'}">${f?.friends?.length?'Waiting for your friend’s first news':'Compare with a friend'}</button>`:''}<button type="button" class="subtle-link" data-score-show="">Don’t show this here</button></p></details>`;
}
function library(type){
 const away=['calendar','unwatched'].includes(state.libTab);
 return `<div class="lib-head"><div><div class="eyebrow">— ${isOwn(type)?'MINE':type==='games'?'PLAY':type==='books'?'READ':'WATCH'} / COLLECT —</div><h1>${H('My '+names[type])}</h1>${libraryLine(type)}</div><div class="lib-do"><button type="button" class="button button-outline" data-next-open="${type}">${mark('dice')} What should I ${nextVerb(type)}?</button>${addMenu(type)}</div></div>
 ${isOwn(type)?ownNote():''}${sampleBanner(type)}${state.libTab==='all'&&type==='games'?`<div id="friends-games-slot">${scoreLine()}</div>`:''}${libraryTabs(type)}
 ${away?libTabBody(type):`${filters(shownItems(),type)}${countRow()}<div id="library-results"></div>`}`;
}

// ------------------------------------------------------------------ the search, and what's behind Filters
const filtersCount=()=>(state.filter!=='all')+catOn()+Boolean(state.ach)+(state.sort!=='added');
const filtersWord=()=>{const n=filtersCount();return `Filters${n?` <small>${fmt(n)}</small>`:''}`};
const SORTED=[['added','Recently added'],['alpha','Title A–Z'],['oldest','Oldest added'],['year','Release year'],['completed','Recently completed'],['started','Date started: newest first'],['started_oldest','Date started: oldest first'],['rating','Rating: highest'],['rating_asc','Rating: lowest'],['length_desc','Longest first'],['length_asc','Shortest first'],['progress_desc','Furthest along first'],['progress_asc','Least far along first']];
function filters(items,type){
 return `<div class="lib-bar"><div class="search-wrap"><input id="lib-search" class="search-input" placeholder="Search ${type?'my '+H(lowName(type)):'all libraries'}" value="${H(state.q)}" aria-label="Search ${type?'my '+H(lowName(type)):'all libraries'}" autocomplete="off"></div><button type="button" class="button button-outline" id="lib-filters" aria-expanded="${libPanel.open}" aria-controls="lib-panel">${filtersWord()}</button><div class="view-switch" role="group" aria-label="Show as"><button type="button" id="grid-toggle" aria-label="Covers" title="Covers" aria-pressed="${state.view==='grid'}" class="${state.view==='grid'?'active':''}">${mark('grid')}</button><button type="button" id="list-toggle" aria-label="A list" title="A list" aria-pressed="${state.view==='list'}" class="${state.view==='list'?'active':''}">${mark('list')}</button></div></div><div id="lib-panel">${libPanel.open?filtersPanel(items,type):''}</div>`;
}
function filtersPanel(items,type){
 const order=allStatuses(),place=s=>{const n=order.indexOf(s);return n<0?(statusBase(s)==='Wishlist'?order.indexOf('Wishlist'):99):n},statuses=[...new Set(items.map(i=>status(i)).filter(Boolean))].sort((a,b)=>place(a)-place(b)||a.localeCompare(b)),field=(label,html)=>html?`<label class="form-field"><span>${label}</span>${html}</label>`:'',n=filtered(items).length;
 const flip=(attr,label,on)=>`<button type="button" class="lib-flip" role="switch" aria-checked="${on}" ${attr}><span>${label}</span><em aria-hidden="true">${on?'On':'Off'}</em></button>`;
 return `<section class="panel lib-panel" aria-label="Filters"><div class="lib-picks">${field('Status',`<select id="status-filter" class="filter-select"><option value="all">All statuses</option>${statuses.filter(s=>statusBase(s)==='Completed').length>1||state.filter==='@done'?`<option value="@done" ${state.filter==='@done'?'selected':''}>Everything finished</option>`:''}${statuses.map(s=>`<option ${state.filter===s?'selected':''}>${H(s)}</option>`).join('')}${hideOptions(statuses)}</select>`)}${field('Achievements',achFilter(items,type))}${field('Order',`<select id="sort-filter" class="filter-select">${[...SORTED,...(type==='games'&&takes.on?[['takes_asc','Quickest to finish'],['takes_desc','Takes the longest']]:[])].map(([k,l])=>`<option value="${k}" ${state.sort===k?'selected':''}>${l}</option>`).join('')}</select>`)}</div>${categoryFilter(items)}
 ${type==='games'?`<div class="lib-flips">${flip('id="pct-switch"','How far you are, on each cover',!percentsOff())}${feature('achievements')?flip(`data-score-show="${state.profile.score_hidden?'1':''}"`,'Your score, above your games',!state.profile.score_hidden):''}</div>`:''}
 <div class="make-actions"><button type="button" class="button button-primary" data-lib-show>${showWord(n)}</button><button type="button" class="button button-outline" data-lib-clear>Clear</button><button type="button" class="button button-outline" id="pick-start">${picks.on?'Stop selecting':'Select several'}</button><span class="lib-more"><button type="button" class="subtle-link" data-to-settings="cover-look">Cover size</button>${isOwn(type||'')?`<button type="button" class="subtle-link" data-own-edit="${type}">Library settings</button>`:''}</span></div></section>`;
}
const showWord=n=>n?`Show ${fmt(n)}`:'Nothing fits';
const countRow=()=>'<p class="count-row small muted" id="result-count" role="status"></p>';
// One line for each, about as tall as a small cover.
const farAlong=i=>{if(isCompleted(i)||i.type==='games'&&percentsOff())return null;const p=libraryCompletion(i);return p>0?p:null};
function drawRow(i,pick=false){
 const pct=farAlong(i),mixed=!names[state.page],about=mixed?names[i.type]:String(filled(i,'genre')||'').split(/[,;/|]/)[0].trim(),season=seasonName(i);
 return `<article class="lib-row ${pick?'pickable':''}" ${pick?`data-pick="${i.id}" role="checkbox" aria-checked="${picks.set.has(i.id)}" tabindex="0" aria-label="${H(i.title)}"`:`data-entry="${i.id}" role="button" tabindex="0" aria-label="View ${H(i.title)}"`}><span class="lib-cover">${pick?'<i class="pick-mark" aria-hidden="true"></i>':''}${cover(i,'lib-img')||`<span aria-hidden="true">${typeMark(i.type)}</span>`}</span><strong>${H(i.title)}${season?` <small>${H(season)}</small>`:''}${isPrivate(i)?` <span class="private-mark" title="Private. Your friends don’t see it." role="img" aria-label="Private">${mark('lock')}</span>`:''}${mateSign(i)}</strong><span class="lib-about">${H(about)}</span><span class="lib-far">${pct===null?'':`${viewBar(pct,'How far you are')}<small>${pct}%</small>`}</span>${statusPill(i)}</article>`;
}
function renderResults(){
 const base=shownItems(),matches=filtered(base),list=$('#library-results');if(!list)return;
 list.innerHTML=wishBar()+(matches.length?`<div class="${state.view==='grid'?'media-grid':'lib-list'}">${matches.map(i=>state.view==='grid'?drawCard(i,false,picks.on):drawRow(i,picks.on)).join('')}</div>`:`<div class="empty-state"><div class="empty-symbol">✦</div><h3>${wishing()&&!state.q?'Your wishlist is empty':'Nothing here just yet'}</h3><p>${wishing()&&!state.q?'Add a game you’d like, and it waits here.':state.q||filtersCount()||state.filter!=='all'?'Try another search or filter, or add a new entry.':'Add your first one.'}</p><button type="button" class="button button-secondary" data-add="${names[state.page]?state.page:'games'}">${mark('plus')} Add an entry</button></div>`);
 // How many there are only matters when it isn't all of them.
 const say=$('#result-count');if(say)say.innerHTML=matches.length!==base.length||state.peek?countLine(matches.length,base)+(catOn()?` · <span class="cat-say">${H(catSay())}. <button type="button" class="subtle-link" data-cat-all>Show them all</button></span>`:''):'';
 const f=$('#lib-filters');if(f)f.innerHTML=filtersWord();const b=$('[data-lib-show]');if(b){b.textContent=showWord(matches.length);b.disabled=!matches.length}pickBar();
}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;const menu=$('.add-menu[open]');if(menu&&(!menu.contains(e.target)||hit('.add-list button')))menu.open=false;
 const panel=()=>{$('#lib-panel').innerHTML=libPanel.open?filtersPanel(shownItems(),names[state.page]?state.page:null):'';$('#lib-filters').setAttribute('aria-expanded',String(libPanel.open))};
 if(hit('#lib-filters')){libPanel.open=!libPanel.open;panel();if(libPanel.open)$('#status-filter')?.focus()}
 else if(hit('[data-lib-show]')){libPanel.open=false;panel();$('#lib-filters').focus()}
 else if(hit('[data-lib-clear]')){Object.assign(state,{filter:'all',ach:'',sort:'added'});if(catOn())setCatLook(null).then(()=>{renderResults();panel();$('[data-lib-clear]')?.focus()}).catch(x=>toast(x.message,true));renderResults();panel();$('[data-lib-clear]')?.focus()}
 else if(b=hit('[data-score-show]'))busyButton(b,async()=>{const inPanel=Boolean(hit('.lib-panel'));await setPercents({score_hidden:!b.dataset.scoreShow});const y=scrollY;render();window.scrollTo({top:y});if(inPanel)$('.lib-panel [data-score-show]')?.focus({preventScroll:true});else{$('#lib-filters')?.focus({preventScroll:true});toast('Gone from here. It’s under Filters if you want it back')}});
});
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('score'))libPanel.score=e.target.open;else if(e.target.classList?.contains('add-menu')&&e.target.open&&e.target.matches(':has(summary:focus-visible)'))e.target.querySelector('.add-list button').focus()},true);
document.addEventListener('keydown',e=>{
 const menu=e.target.closest?.('.add-menu[open]');if(!menu)return;const all=[...menu.querySelectorAll('.add-list button')],n=all.indexOf(e.target),step={ArrowDown:1,ArrowUp:-1}[e.key];
 if(e.key==='Escape'){menu.open=false;menu.querySelector('summary').focus();e.stopPropagation()}else if(step){e.preventDefault();all[(n+step+all.length)%all.length].focus()}
},true);
