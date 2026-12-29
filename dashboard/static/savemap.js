/* What's known about a game's save. While a guide is made it's only an answer to "Should it tick itself?". The page further down is for whoever wants to see it all. */
'use strict';
let mapOffer={key:'',is:null},mapShown={game:'',d:null,list:null,mine:[],show:'all',q:'',more:80,values:null,ask:'',shared:null,error:''},mapWaiting=[];
const mapKey=(title,platform)=>`${sameGame(title)}|${String(platform||'').trim().toLowerCase()}`;
const mapPost=body=>api('/maps',{method:'POST',body:JSON.stringify(body)});
// What there is for this game, or null. The first time it's asked for a game, the page is drawn again once it's known.
function offerFor(title,platform=''){
 if(!sameGame(title)||!feature('achievements'))return null;const key=mapKey(title,platform);if(mapOffer.key===key)return mapOffer.is;
 mapOffer={key,is:null,busy:true};api('/maps/offer?'+new URLSearchParams({game:title,platform})).then(r=>{if(mapOffer.key!==key)return;mapOffer={key,is:r.offer};if(!r.offer)return;if(state.page==='make'){if(makeSteps()[make.step-1]!=='game'){readMake();render()}}else if(state.page==='build'){readOwn();render()}}).catch(()=>{if(mapOffer.key===key)mapOffer={key,is:null}});
 return null;
}
const things=n=>`${fmt(n)} ${n===1?'thing':'things'}`;
const mapNote=o=>o?.note?`<p class="small muted">${H(o.note)}</p>`:'';

// ---- "Make my own version" of a guide that ticks itself
function ownVersion(title,platform=''){
 Object.assign(make,{game:title,platform,platformMine:Boolean(platform),step:1,scope:'base',dlc:'',upgrade:null,sent:false,later:false,save:false,map:true,mapFor:'',achievements:'custom'});forgetGame(title);mapOffer={key:'',is:null};offerFor(title,platform);navigate('make');
}
const notMyStyle=(attrs)=>`<div class="ready-own"><span><b>Not your style?</b> Keep the automatic ticking, and make your own guide.</span><button type="button" class="button button-outline" ${attrs}>Make my own version</button></div>`;
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-own-version]');if(!b)return;const g=shared.list?.find(x=>x.n===+b.dataset.ownVersion);if(!g)return;
 busyButton(b,async()=>{const m=mineFor(g),game=m&&m.sure>=2?m.item.title:g.game,platform=m&&m.sure>=2?m.item.attrs.platform||g.platform:g.platform;await mapPost({do:'ready',n:g.n,game});ownVersion(game,platform)});
});

// ---- after a session, only for games where the owner wants to be asked
async function loadMapWaiting(){if(!feature('achievements'))return;try{const was=JSON.stringify(mapWaiting);mapWaiting=(await api('/maps/waiting')).games;if(JSON.stringify(mapWaiting)!==was&&state.page==='home'&&$('#modal-root').classList.contains('hidden')){const box=$('#map-banner');if(box)box.innerHTML=mapBanner()}}catch{}}
const mapBanner=()=>mapWaiting.length&&names.games?`<div class="sample-banner guide-banner" role="status"><div><b>${H(mapWaiting[0].game)}: ${mapWaiting[0].many===1?'1 new thing':`${mapWaiting[0].many} new things`} happened. Know what ${mapWaiting[0].many===1?'it was':'they were'}?</b><span>Pick from a short list, or skip. It takes under a minute, and more ticks itself after that.</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-map-open="${H(mapWaiting[0].game)}">Have a look</button><button type="button" class="subtle-link" data-map-stop="${H(mapWaiting[0].game)}">Don’t ask for this game</button></div></div>`:'';
setTimeout(loadMapWaiting,4000);setInterval(()=>{if(!document.hidden&&!$('#app').classList.contains('hidden'))loadMapWaiting()},120000);

// ---- the page
function openMap(game){mapShown={...mapShown,game,d:null,values:null,ask:'',shared:null,show:'all',q:'',error:''};navigate('maps')}
async function loadMaps(){try{const r=await api('/maps/mine');mapShown.mine=r.maps;if(state.page==='maps')render()}catch(e){mapShown.error=e.message}}
async function loadMap(){const game=mapShown.game;if(!game)return;try{const d=await api('/maps?'+new URLSearchParams({game,look:'1'}));if(game!==mapShown.game)return;mapShown.d=d;mapShown.error='';if(d.facts.some(f=>f.argue))api('/maps/values?'+new URLSearchParams({game})).then(r=>{mapShown.values=r.values;if(state.page==='maps')drawMap()}).catch(()=>{})}catch(e){mapShown.error=e.message;mapShown.d={known:false,facts:[],news:[],mapped:0,total:0,mode:'playing'}}if(state.page==='maps')render()}
const BY_CLUE={hand:'something you ticked',steam:'a Steam unlock',retro:'a RetroAchievements unlock',row:'others like it, in the same list',name:'its name in the save',finished:'a finished save'};
const mapState=f=>f.mapped?['done','Ticks itself']:f.argue?['argue','Two answers']:f.guess.length?['guess','One clue so far']:['no','Not found yet'];
const MAP_SHOW={all:['All',()=>true],yes:['Tick themselves',f=>f.mapped],no:['Not found yet',f=>!f.mapped&&!f.argue],argue:['Two answers',f=>f.argue]};
function mapRow(f){
 const [kind,label]=mapState(f),v=mapShown.values?.[f.id],says=x=>x===null||x===undefined?'can’t say':x?'says it’s done':'says it isn’t done';
 return `<li class="own-row"><div><b>${H(f.safe&&!f.mapped?f.safe:f.name)}</b>${f.safe&&!f.mapped?` <details class="map-peek"><summary>Show its real name</summary>${H(f.name)}</details>`:''}${f.guess.length?`<p class="small muted">A guess, from ${f.guess.map(x=>BY_CLUE[x]||'a clue').join(' and ')}. One more that agrees, and it ticks itself.</p>`:''}</div><span class="own-g"><i class="fit ${kind==='done'?'fit-claude':kind==='argue'?'ready-warn':''}">${label}</i></span>
 ${f.argue?`<div class="own-meta"><p class="small">Two maps put this in different places. In your save, one ${says(v?.[0])}${f.argue>1?`, and the other ${says(v?.[1])}`:''}. ${v&&Boolean(v[0])!==Boolean(v[1])&&f.argue>1?'Have you done it?':'Neither ticks until your save tells them apart.'}</p>${v&&Boolean(v[0])!==Boolean(v[1])&&f.argue>1?`<button type="button" class="button button-outline" data-map-settle="${H(f.id)}" data-n="${v[0]?0:1}">Yes, I’ve done it</button><button type="button" class="button button-outline" data-map-settle="${H(f.id)}" data-n="${v[0]?1:0}">No, I haven’t</button>`:''}</div>`:''}
 <div class="own-meta"><span class="own-tools"><button type="button" data-map-name="${H(f.id)}">Rename</button>${f.mapped?`<button type="button" data-map-wrong="${H(f.id)}">This one’s wrong</button>`:''}</span></div></li>`;
}
function mapFacts(){
 const d=mapShown.d,q=mapShown.q.trim().toLowerCase(),rows=d.facts.filter(MAP_SHOW[mapShown.show][1]).filter(f=>!q||`${f.name} ${f.safe}`.toLowerCase().includes(q));
 return rows.length?`<ul class="own-rows">${rows.slice(0,mapShown.more).map(mapRow).join('')}</ul>${rows.length>mapShown.more?`<button type="button" class="subtle-link" data-map-more>Show more (${fmt(rows.length-mapShown.more)} left)</button>`:''}`:'<p class="small muted">Nothing here.</p>';
}
const drawMap=()=>{const b=$('#map-facts');if(b)b.innerHTML=mapFacts()};
const mapQuestion=x=>`<li class="map-new"><p><b>${x.hint?`“${H(x.hint)}”`:'Something new'}</b> <span class="small muted">${new Date(x.when*1000).toLocaleString(undefined,{weekday:'short',hour:'2-digit',minute:'2-digit'})}</span></p>${x.options.length?`<label class="import-type">What was it? <select data-map-pick="${x.n}"><option value="">Choose…</option>${x.options.map(o=>`<option value="${H(o.id)}">${H(o.name)}</option>`).join('')}<option value="+">Something else…</option></select></label>`:''}<div class="map-else" ${x.options.length?'hidden':''}><input data-map-else="${x.n}" maxlength="160" aria-label="What was it?" placeholder="What did you do?"></div><div class="make-actions"><button type="button" class="button button-primary" data-map-reply="${x.n}">Save</button><button type="button" class="button button-outline" data-map-skip="${x.n}">Skip</button></div></li>`;
function mapsPage(){
 const top=heading('What ticks itself','What your dashboard knows about each game’s save. This is called a save map: any guide for the game can use it. Experimental.','✦ — GUIDES —');
 if(!mapShown.mine.length&&!mapShown.asked){mapShown.asked=true;loadMaps()}
 const from=(()=>{try{const id=localStorage.getItem('map-game');if(id)localStorage.removeItem('map-game');return id}catch{return null}})(),told=from&&state.items.find(x=>String(x.id)===from);if(told){Object.assign(mapShown,{game:told.title,d:null,values:null,shared:null,error:''})}
 const games=[...new Set([...mapShown.mine.map(x=>x.game),...totals('games').map(i=>i.title)])];
 const pick=`<section class="panel make-part"><h2>The game</h2><form id="map-form"><div class="make-row"><div class="form-field"><label for="map-game">Game</label>${combo('map-game','maxlength="150" placeholder="Start typing"',mapShown.game,[['Mapped here',mapShown.mine.map(x=>x.game)],['Your games',games.filter(g=>!mapShown.mine.some(x=>x.game===g))]])}</div></div><div class="make-actions"><button class="button button-primary" type="submit">Show it</button></div></form></section>`;
 if(!mapShown.game)return `${top}<div class="make-form">${pick}${mapShown.mine.length?`<section class="panel make-part"><h2>On this PC</h2><ul class="retro-hits">${mapShown.mine.map(m=>`<li><button type="button" data-map-open="${H(m.game)}"><b>${H(m.game)}</b><span>${fmt(m.mapped)} of ${fmt(m.total)} tick themselves</span></button></li>`).join('')}</ul></section>`:''}</div>`;
 if(!mapShown.d){loadMap();return `${top}<div class="make-form">${pick}<p class="small muted">Looking…</p></div>`}
 const d=mapShown.d,item=ownedGame(mapShown.game),o=d.offer;
 return `${top}<div class="make-form">${pick}${mapShown.error?`<p class="field-error" role="alert">${H(mapShown.error)}</p>`:''}
 ${d.news.length?`<section class="panel make-part"><h2>${d.news.length===1?'1 new thing':`${d.news.length} new things`} happened</h2><p>Know what ${d.news.length===1?'it was':'they were'}? If you’re not sure, skip it.</p><ul class="map-news">${d.news.map(mapQuestion).join('')}</ul></section>`:''}
 <section class="panel make-part"><h2>${H(d.known?d.game:mapShown.game)}</h2>${d.known?`<p><b>${fmt(d.mapped)} of ${fmt(d.total)}</b> tick themselves.${d.by.length?` Made by ${H(d.by.join(', '))}.`:''}${d.store?` For the ${H(d.store)} version${d.build?`, ${H(d.build)}`:''}.`:''}</p>`:'<p>Nothing is known about this game’s save yet. Play with “Learn while I play” on in its guide, or start from one of these.</p>'}${mapNote(o)}
 <div class="make-actions">${o?.more?`<button type="button" class="button button-primary" data-map-do="get">Get the shared one${d.known?', and join it with yours':''}</button>`:''}${item?.walkthrough_file?'<button type="button" class="button button-outline" data-map-do="take">Take the save map from this guide</button>':''}${d.facts.some(f=>f.guess.length)?'<button type="button" class="button button-outline" data-map-do="finished">My save is from a finished game</button>':''}${d.mapped?`<button type="button" class="button button-outline" data-map-own>Make a guide with it</button>`:''}</div></section>
 <section class="panel make-part"><h2>While you play</h2><div class="guide-cards two" role="radiogroup" aria-label="While you play">${big('map-mode','playing',d.mode!=='mapping','Just playing','Never asks anything. Names come from what you tick, Steam unlocks and the save itself.')}${big('map-mode','mapping',d.mode==='mapping','Mapping','After you’ve played, it may ask what a few new things were. You can always skip.')}</div></section>
 ${d.known?`<section class="panel make-part"><h2>The checklist</h2><div class="steam-tools"><div class="where-tabs" role="radiogroup" aria-label="Show">${Object.entries(MAP_SHOW).filter(([k,[,f]])=>k!=='argue'||d.facts.some(f)).map(([k,[l,f]])=>`<label><input type="radio" name="map-show" value="${k}" ${mapShown.show===k?'checked':''}><span>${l} <b>${fmt(d.facts.filter(f).length)}</b></span></label>`).join('')}</div><input id="map-q" value="${H(mapShown.q)}" placeholder="Find one" aria-label="Find one" autocomplete="off"></div><div id="map-facts">${mapFacts()}</div></section>`:''}
 <details class="panel make-part map-more"><summary><h2>Let my AI fill it in, or add one somebody sent me</h2></summary><p>It looks the game up, adds what’s missing and gives everything a proper name. It doesn’t need your save.</p><div class="make-actions"><button type="button" class="button button-outline" data-map-ai>Copy the request for my AI</button></div><label class="steam-store" for="map-paste">Paste what it gave you, or a save map somebody sent you</label><textarea id="map-paste" rows="4" spellcheck="false" placeholder="{ &quot;format&quot;: &quot;save-map&quot;, … }"></textarea><div class="make-actions"><button type="button" class="button button-primary" data-map-paste>Add it</button><label class="button button-outline">Choose a file<input type="file" id="map-file" accept=".txt,.json" hidden></label></div></details>
 ${d.mapped?`<details class="panel make-part map-more" ${mapShown.shared?'open':''}><summary><h2>Share it</h2></summary><p>Half done is welcome. It holds names and places, and nothing from your save. Nothing is sent from here: you get a file, and add it to a page on GitHub.</p><div class="make-row"><div class="form-field"><label for="map-by">Your name, as others see it</label><input id="map-by" maxlength="60" value="${H(state.profile.gamertag||'')}" autocomplete="off"></div><div class="form-field"><label for="map-store">Store</label><input id="map-store" maxlength="60" value="${H(d.store||'')}" placeholder="Steam, GOG, Epic…" autocomplete="off"></div><div class="form-field"><label for="map-build">Exact version <span class="soft">(if you know it)</span></label><input id="map-build" maxlength="120" value="${H(d.build||'')}" autocomplete="off"></div><div class="form-field"><label for="map-tested">Tested so far</label><select id="map-tested">${[['','Not said'],['hardly','Hardly: the start of the game'],['partly','Partly: partway through'],['mostly','Mostly: the main story'],['finished','Fully: a finished game']].map(([k,l])=>`<option value="${k}" ${d.tested===k?'selected':''}>${l}</option>`).join('')}</select></div></div><div class="make-actions"><button type="button" class="button button-primary" data-map-share>Make the file</button></div>${mapShown.shared?`<div class="make-note good"><b>✓ ${H(mapShown.shared.file)} is in your downloads.</b><p>Open the page, and drag the file into the box that asks for it. ${ext(H(mapShown.shared.url),'Open the page on GitHub')}</p></div>`:''}</details>`:''}
 ${d.known?'<p><button type="button" class="subtle-link" data-map-do="drop">Delete what’s known about this game</button></p>':''}</div>`;
}
const mapDone=(r,text)=>{const t=r.told;mapShown.d={...r,offer:mapShown.d?.offer};mapShown.values=null;mapShown.asked=false;mapShown.mine=[];loadMap();toast(text||(t?[t.surer&&`${fmt(t.surer)} confirmed`,(t.placed||t.new)&&`${fmt(t.placed+t.new)} new`,t.named+(t.renamed||0)&&`${fmt(t.named+(t.renamed||0))} better names`,t.argue&&`${fmt(t.argue)} with two answers`,t.wrong&&`${fmt(t.wrong)} wrong guesses taken out`].filter(Boolean).join(', ')||'Nothing new in that one':'Saved'))};
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-map-open]'))return openMap(b.dataset.mapOpen);
 if(b=hit('[data-map-stop]')){const game=b.dataset.mapStop;busyButton(b,async()=>{await mapPost({do:'mode',game,mode:'playing'});mapWaiting=mapWaiting.filter(x=>x.game!==game);const box=$('#map-banner');if(box)box.innerHTML=mapBanner();toast('It won’t ask for this game any more')});return}
 if(state.page!=='maps')return;const game=mapShown.game,go=(body,text)=>busyButton(b,async()=>{try{mapDone(await mapPost({game,...body}),text);loadMapWaiting()}catch(err){mapShown.error=err.message;toast(err.message,true)}});
 if(b=hit('[data-map-do]')){const k=b.dataset.mapDo;if(k==='drop'&&!confirm('Delete everything that’s known about this game’s save? Guides keep their own copy, so they go on ticking themselves.'))return;return go({do:k,...(k==='take'?{item:ownedGame(game)?.id}:{})},k==='drop'?'Deleted':'')}
 if(hit('[data-map-own]'))return ownVersion(game,ownedGame(game)?.attrs.platform||mapShown.d.platform||'');
 if(hit('[data-map-more]')){mapShown.more+=200;return drawMap()}
 if(b=hit('[data-map-settle]'))return go({do:'settle',fact:b.dataset.mapSettle,n:+b.dataset.n},'Settled');
 if(b=hit('[data-map-wrong]')){if(confirm('Take its place in the save away? It won’t tick itself any more, until a better one is found.'))go({do:'wrong',fact:b.dataset.mapWrong},'Taken away');return}
 if(b=hit('[data-map-name]')){const f=mapShown.d.facts.find(x=>x.id===b.dataset.mapName),name=prompt('What is it called?',f.name);if(name?.trim())go({do:'rename',fact:f.id,name,safe:f.safe});return}
 if(b=hit('[data-map-skip]'))return go({do:'reply',n:+b.dataset.mapSkip},'Skipped');
 if(b=hit('[data-map-reply]')){const n=b.dataset.mapReply,pick=$(`[data-map-pick="${n}"]`)?.value||'',name=$(`[data-map-else="${n}"]`)?.value.trim()||'';if(!pick&&!name||pick==='+'&&!name)return toast('Choose what it was, or press Skip',true);return go({do:'reply',n:+n,...(pick&&pick!=='+'?{fact:pick}:{name})},'Thanks, noted')}
 if(b=hit('[data-map-ai]'))return busyButton(b,async()=>{const r=await api('/maps/ai?'+new URLSearchParams({game}));await copyText(r.text);toast('Copied. Paste it into your AI')});
 if(b=hit('[data-map-paste]')){const text=$('#map-paste').value;if(!text.trim())return toast('Paste it into the box first',true);return go({do:'paste',text})}
 if(b=hit('[data-map-share]'))return busyButton(b,async()=>{const r=await mapPost({do:'share',game,by:$('#map-by').value,store:$('#map-store').value,build:$('#map-build').value,tested:$('#map-tested').value}),a=document.createElement('a'),u=URL.createObjectURL(new Blob([r.text],{type:'text/plain'}));a.href=u;a.download=r.file;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000);mapShown.shared=r;await loadMap()});
});
document.addEventListener('change',e=>{
 const t=e.target;if(state.page!=='maps')return;
 if(t.name==='map-mode')mapPost({do:'mode',game:mapShown.game,mode:t.value}).then(r=>{mapShown.d={...r,offer:mapShown.d?.offer};toast(t.value==='mapping'?'It may ask you a few things after you’ve played':'It never asks')}).catch(err=>toast(err.message,true));
 else if(t.name==='map-show'){mapShown.show=t.value;mapShown.more=80;drawMap()}
 else if(t.dataset.mapPick!==undefined)t.closest('li').querySelector('.map-else').hidden=t.value!=='+';
 else if(t.id==='map-file'&&t.files[0])t.files[0].text().then(x=>{$('#map-paste').value=x;$('[data-map-paste]').click()});
});
document.addEventListener('input',e=>{if(e.target.id==='map-q'){mapShown.q=e.target.value;mapShown.more=80;drawMap()}});
document.addEventListener('submit',e=>{if(e.target.id!=='map-form')return;e.preventDefault();const g=$('#map-game').value.trim();if(g)openMap(g)});
