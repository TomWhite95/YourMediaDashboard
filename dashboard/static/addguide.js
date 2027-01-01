/* Adding a guide: pick a game, pick how, and some dares if you fancy them. The design is in docs/design/add-a-guide on its branch.
   What the dashboard works out for it is in addguide.py and dares.py. */
'use strict';
const AG_FRESH=()=>({screen:'guides',q:'',item:0,title:'',platform:'',opt:null,looking:false,error:'',busy:'',d:null,often:'now',box:-1,small:'',have:null,facts:false,others:false,more:false});
let ag=AG_FRESH(),agKeep=false,agRun=0;
// The form for asking somebody to make a guide. Empty: the link isn't shown.
const REQUEST_FORM='';
// Guide builder mode, behind the third choice. Off: it's shown, and can't be pressed.
const MAPPING_ON=false;
const AG_ICON={auto:'<circle cx="12" cy="12" r="9"/><path d="M8 12.3l2.8 2.8L16.2 9.6"/>',hand:'<path d="M4 20l1-4.5L16.5 4a2 2 0 0 1 2.8 0l.7.7a2 2 0 0 1 0 2.8L8.5 19z"/><path d="M14.5 6l3.5 3.5"/>',map:'<path d="M3.5 6.5L9 4l6 2.5L20.5 4v13.5L15 20l-6-2.5L3.5 20z"/><path d="M9 4v13.5M15 6.5V20"/>',made:'<path d="M6 3.5h8.5L19 8v12.5H6z"/><path d="M14 3.5V8.5h5M9 14.2l2.2 2.2 4-4.2"/>',dice:'<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M8.8 8.8h.01M15.2 15.2h.01M15.2 8.8h.01M8.8 15.2h.01"/>',ai:'<path d="M12 3.5l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/>'};
const agSvg=k=>`<span class="ag-icon"><svg viewBox="0 0 24 24" aria-hidden="true">${AG_ICON[k]}</svg></span>`;
const agCard=(icon,title,text,{act='',cls='',tag='',more='',off=false}={})=>{const el=act||off?'button':'div';return `<${el} ${el==='button'?'type="button"':''} class="ag-card ${cls}" ${act?`data-ag="${act}"`:''} ${off?'disabled':''}>${agSvg(icon)}<span class="ag-in"><span class="ag-title"><b>${title}</b>${tag?`<i>${tag}</i>`:''}</span><span class="ag-text">${text}</span>${more}</span></${el}>`};
const agLetters=(w,h)=>`<div class="ag-letters"><svg width="${w}" height="${h}" viewBox="0 20 330 146" aria-hidden="true"><g transform="rotate(-15 74 108)"><rect class="l1 ln" x="20" y="66" width="108" height="76" rx="9"/><path class="no ln" d="M22 71 L74 110 L126 71"/></g><g transform="rotate(14 256 108)"><rect class="l2 ln" x="202" y="66" width="108" height="76" rx="9"/><path class="no ln" d="M204 71 L256 110 L308 71"/></g><rect class="l3 ln" x="93" y="42" width="144" height="102" rx="11"/><path class="no ln" d="M96 48 L165 102 L234 48"/><circle class="seal" cx="165" cy="102" r="19"/><text x="165" y="110" text-anchor="middle" font-size="23" font-weight="700">?</text></svg></div>`;
const agItem=()=>state.items.find(i=>i.id===ag.item);
const daresOn=()=>names.games;

// ------------------------------------------------------------------ what there is for a game
// Shared guides with this very name. One for another platform can't read your save, so that one is ticked by hand.
function agShared(title,platform){
 const here=placeOf(platform),all=(shared.list||[]).filter(g=>g.ready&&sameTitle(title,g.game)===3).map(g=>({g,far:Boolean(here&&placeOf(g.platform)&&here!==placeOf(g.platform))}));
 const rank=rows=>rows.sort((a,b)=>Boolean(b.g.auto)-Boolean(a.g.auto)||a.far-b.far||b.g.n-a.g.n).map(x=>x.g),best=rows=>rank(rows)[0]||null,autos=rank(all.filter(x=>!x.far&&(x.g.auto||x.g.steam&&accountOn('steam')||x.g.retro&&accountOn('retro'))));
 return {autos,auto:autos[0]||null,steam:best(all.filter(x=>!x.far&&!x.g.auto&&x.g.steam&&!accountOn('steam'))),retro:best(all.filter(x=>!x.far&&!x.g.auto&&x.g.retro&&!accountOn('retro'))),hand:rank(all.filter(x=>x.far||!canTick(x.g))),all};
}
// Somebody's guide first, then Steam, then RetroAchievements.
function agWay(){
 const s=agShared(ag.title,ag.platform),o=ag.opt||{};
 if(s.auto)return {from:'shared',n:s.auto.n};if(o.steam&&o.steam_on)return {from:'steam',id:o.steam.id};
 if(s.steam||o.steam)return {connect:'steam'};if(o.retro)return {from:'retro',id:o.retro.id};
 if(s.retro||o.console&&!o.retro_on)return {connect:'retro',sure:Boolean(s.retro)};return null;
}
function agNote(i){
 if(i.walkthrough_file)return 'It’s got a guide already';const s=agShared(i.title,i.attrs.platform);if(s.auto)return 'One’s ready that ticks itself';
 if(s.steam)return 'Ticks itself, once Steam’s connected';if(state.fromSteam?.has?.(i.id))return accountOn('steam')?'Steam may tick it for you':'Ticks itself, once Steam’s connected';
 if(s.hand.length)return 'One’s ready that you tick yourself';return shared.list?'Nobody’s shared one yet':'';
}

// ------------------------------------------------------------------ 1. pick a game
const AG_ORDER=['In-Progress','Up Next','Backlog','On Hold','Completed','Wishlist','Abandoned'];
function agRows(){
 const q=ag.q.trim(),games=state.items.filter(i=>i.type==='games'),at=i=>{const n=AG_ORDER.indexOf(statusBase(i.attrs.status));return n<0?9:n};
 if(q)return games.map(i=>({i,n:howWell({game:i.title},q)})).filter(x=>x.n).sort((a,b)=>b.n-a.n||at(a.i)-at(b.i)).map(x=>x.i);
 return games.filter(i=>!i.walkthrough_file&&!i.guide_builder).sort((a,b)=>at(a)-at(b)||Boolean(agShared(b.title,b.attrs.platform).auto)-Boolean(agShared(a.title,a.attrs.platform).auto)||b.id-a.id);
}
function agList(){
 const q=ag.q.trim(),rows=agRows(),most=ag.more?300:6,exact=rows.some(i=>sameWords(i.title)===sameWords(q)),pic=(i,n)=>{const c=cover(i);return c?`<span class="ag-pic" aria-hidden="true">${c}</span>`:`<span class="ag-pic t${n%4}" aria-hidden="true">${H([...i.title.trim()][0]?.toUpperCase()||'?')}</span>`};
 return `<h2>${q?rows.length?'In your library':'Not in your library yet':rows.length?'Your games without a guide':'All your games have a guide'}</h2>${rows.slice(0,most).map((i,n)=>`<button type="button" class="ag-game-row" data-ag-game="${i.id}">${pic(i,n)}<span class="ag-what"><b>${H(i.title)}</b><small>${H(agNote(i))}</small></span></button>`).join('')}
 ${q&&!exact?`<button type="button" class="ag-game-row" data-ag-new><span class="ag-pic t3" aria-hidden="true">＋</span><span class="ag-what"><b>${H(q)}</b><small>A new one. It joins your library with its guide</small></span></button>`:''}${rows.length>most?`<button type="button" class="ag-link" data-ag="more">Show all ${fmt(rows.length)}</button>`:''}`;
}
function agGuides(){
 const row=(attr,text)=>`<button type="button" ${attr}>${text}</button>`;
 return `<div class="ag wide-gap"><div class="ag-head"><h1 tabindex="-1">Add a guide</h1><p>A checklist for your game. Pick one to start.</p></div>
 <div class="ag-find"><label for="ag-q">What are you playing?</label><input id="ag-q" type="text" maxlength="150" placeholder="Type a game" value="${H(ag.q)}" autocomplete="off" spellcheck="false"></div>
 <div class="ag-games" id="ag-list">${agList()}</div>${typeof builderNow==='function'?builderNow():''}
 <div class="ag-more">${row('data-guide-own','Add a guide I’ve already got')}${names.shows?row('data-to="episodes"','Make a TV episode guide'):''}${typeof lotsPage==='function'&&feature('achievements')?row('data-to="steam-guides"','Do all my Steam games at once'):''}${row('data-ag="all"',`See all the ready-made guides${shared.list?.length?` (${fmt(shared.list.filter(g=>g.ready).length)})`:''}`)}${row('data-to="maps"','What ticks itself')}${row('data-to="settings" data-at="guides"','Settings')}</div>
 ${shared.error&&!shared.list?.length?'<p class="ag-note">The list of ready-made guides couldn’t be fetched. <button type="button" class="subtle-link" data-ag="again">Try again</button></p>':''}</div>`;
}

// ------------------------------------------------------------------ 2. three choices
const agBack=(to,text='← Back')=>`<button type="button" class="ag-back" data-ag="${to}">${text}</button>`;
const agHas=()=>agItem()?.walkthrough_file?`<p class="ag-note"><b>It has a guide already.</b> A new one takes its place. If it’s a newer version of the same guide, your ticks stay.</p>`:'';
function agRequest(){
 if(!REQUEST_FORM)return '';const u=new URL(REQUEST_FORM);u.searchParams.set('title','Request: '+ag.title);u.searchParams.set('game',ag.title);if(ag.platform)u.searchParams.set('platform',ag.platform);
 return `<a class="ag-link" href="${H(u.href)}" target="_blank" rel="noopener noreferrer">Want this game? Request it here</a><small class="ag-text">Opens GitHub. You’ll need a free account.</small>`;
}
function agChoose(){
 const w=agWay(),wait=!w&&(ag.looking||!shared.list&&!shared.error),best='Recommended';
 const auto=w?.from?agCard('auto','Automatic','Ticks your achievements for you, from Steam, RetroAchievements or a guide somebody’s made.',{act:'auto',cls:'best',tag:best})
  :w?.connect==='steam'?agCard('auto','Automatic','This one ticks itself from Steam. Connect Steam first, and it’s good to go.',{cls:'best',tag:best,more:'<button type="button" class="ag-do" data-ag="steam">Connect Steam</button>'})
  :w?.connect==='retro'&&w.sure?agCard('auto','Automatic','This one ticks itself from RetroAchievements. Connect it first, and it’s good to go.',{cls:'best',tag:best,more:'<button type="button" class="ag-do" data-ag="retro">Connect RetroAchievements</button>'})
  :wait?agCard('auto','Automatic','<span class="guide-look"><i aria-hidden="true"></i>Having a look…</span>',{cls:'off'})
  :agCard('auto','Automatic','Nobody’s made one for this game yet.',{cls:'off',more:(w?.connect==='retro'?'<button type="button" class="ag-link" data-ag="retro">On RetroAchievements? Connect it, and look again</button>':'')+agRequest()});
 return `<div class="ag">${agBack('guides')}<div class="ag-head"><div class="ag-game">${H(ag.title)}</div><h1 tabindex="-1">How do you want your guide?</h1></div>${agHas()}${ag.error?`<p class="ag-note bad" role="alert">${H(ag.error)}</p>`:''}
 <div id="ag-auto" role="status" style="display:contents">${auto}</div>${agCard('hand','Manual','For games that don’t have automatic achievements yet. Built with or without AI.',{act:'manual'})}
 ${MAPPING_ON&&feature('achievements')?agCard('map','Guide Mapping (Advanced)','Experimental. Play, and say what happened. You get a guide that ticks itself from your save.',{act:'mapping'}):agCard('map','Guide Mapping (Advanced)','This is a work in progress. It’ll be released soon!',{cls:'off',off:true})}</div>`;
}
// ------------------------------------------------------------------ the one that's ready: as it is, or changed first
const agFar=g=>Boolean(placeOf(ag.platform)&&placeOf(g.platform)&&placeOf(g.platform)!==placeOf(ag.platform)),agFarNote=g=>agFar(g)?`It’s for ${H(shortPlatform(g.platform)||placeOf(g.platform))}, so some things may differ.`:'';
const agStyle=g=>[g.type,g.voice&&g.voice!==g.type?`${g.voice} voice`:''].filter(Boolean);
function agHave(){
 const h=ag.have,s=agShared(ag.title,ag.platform),list=h.from==='shared'?h.auto?s.autos:s.hand:[],g=list.find(x=>x.n===h.n)||list[0],rest=list.filter(x=>x!==g),site=h.from==='steam'?ag.opt?.steam:ag.opt?.retro;
 if(h.from==='shared'&&!g)return h.auto?agChoose():agManual();
 const by=g&&(g.by||'').replace(/,? with AI$/,''),ticks=!h.auto?'You tick them off yourself.':!g?`They tick themselves when you unlock them${h.from==='steam'?'':' in an emulator'}.`:g.auto?`${g.auto.ticks?`${fmt(g.auto.ticks[0])} tick themselves`:'Ticks itself'} from your save. Experimental.`:g.steam?'Its Steam achievements tick themselves.':'Its RetroAchievements tick themselves.';
 const about=g?`<div class="ag-one"><b>${H(g.game)}${by?`, by ${H(by)}`:''}</b><p>${g.count?`${fmt(g.count)} achievements, 1000 G. `:''}${ticks}${h.auto?'':` ${agFarNote(g)}`}</p>${g.verified?'':'<p><i class="ag-tag warn">Not checked yet</i></p>'}${agStyle(g).length?`<p>${agStyle(g).map(x=>`<i class="ag-tag">${H(x)}</i>`).join(' ')}</p>`:''}<button type="button" class="ag-link" data-ag="facts" aria-expanded="${ag.facts}">${ag.facts?'Show less':'See everything about it'}</button>${ag.facts?readyFacts(g):''}</div>`
  :`<div class="ag-one"><b>${H(ag.title)}, from ${h.from==='steam'?'Steam':'RetroAchievements'}</b><p>${site?.count?`Its ${fmt(site.count)} ${h.from==='steam'?'Steam achievements':'RetroAchievements'}, 1000 G in all. `:''}${ticks}</p></div>`;
 const others=rest.length?ag.others?`<h2 class="ag-own">${rest.length===1?'The other one':'The others'}</h2><div class="ag-games">${rest.map(x=>`<button type="button" class="ag-game-row" data-ag-have="${x.n}"><span class="ag-what"><b>${H(x.game)}${x.by?`, by ${H(x.by.replace(/,? with AI$/,''))}`:''}</b><small>${[x.count?`${fmt(x.count)} achievements`:'',...agStyle(x),agFar(x)?shortPlatform(x.platform):''].filter(Boolean).map(H).join(', ')}</small></span></button>`).join('')}</div>`:`<button type="button" class="ag-quiet" data-ag="others">${rest.length===1?'There’s another guide for this game':`${fmt(rest.length)} more guides for this game`}</button>`:'';
 return `<div class="ag">${agBack(h.back)}<div class="ag-head"><div class="ag-game">${H(ag.title)}</div><h1 tabindex="-1">${h.auto?'Here’s one that ticks itself':'Here’s one that’s ready'}</h1></div>${agHas()}${ag.error?`<p class="ag-note bad" role="alert">${H(ag.error)}</p>`:''}
 ${about}${agCard('made','Use it as it is','Added straight away, ready to play.',{act:'use',cls:'best'})}${agCard('hand','Change it','Take achievements out, put others in, or change the voice. No AI needed.',{act:'mine'})}${others}<p class="ag-then">Dares come next, if you fancy some.</p></div>`;
}
const agShow=(have,back)=>agGo('have',{have:{...have,back},facts:false,others:false});
// ------------------------------------------------------------------ 3. manual
function agManual(){
 const made=agShared(ag.title,ag.platform).hand;
 return `<div class="ag">${agBack('choose')}<div class="ag-head"><div class="ag-game">${H(ag.title)}</div><h1 tabindex="-1">${made.length?'There’s one ready':'With AI, or without?'}</h1><p>You tick these ones off yourself.</p></div>${agHas()}${ag.error?`<p class="ag-note bad" role="alert">${H(ag.error)}</p>`:''}
 ${made.length?agCard('made','Somebody’s already made one',made.length>1?`There are ${fmt(made.length)} to pick from. No building, no AI.`:`Ready to use now. No building, no AI. ${agFarNote(made[0])}`.trim(),{act:'made',cls:'best'})+'<h2 class="ag-own">Or make your own</h2>':''}
 ${agCard('dice','Without AI','Get dealt a guide, paste in a walkthrough, or write your own.',{act:'noai'})}${agCard('ai','With AI','Your own AI looks the game up and builds it. Uses your own plan.',{act:'ai'})}
 <div class="ag-more"><button type="button" data-ag="own">Add a guide I’ve already got</button>${ag.item?'<button type="button" data-ag="link">Only have a web page? Add its address</button>':''}</div></div>`;
}
// ------------------------------------------------------------------ 4 to 6. dares
const agWord=n=>['','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten'][n]||String(n),agDares=n=>n===1?'1 dare':`${fmt(n)} dares`;
function agAsk(){
 const d=ag.d,o=d.often.find(x=>x.id===ag.often),n=o.n,total=d.objectives;
 return `<div class="ag"><div class="ag-head"><div class="ag-game">${ag.fresh?`Your ${H(ag.title)} guide’s ready`:H(ag.title)}</div><h1 tabindex="-1">Fancy some dares with that?</h1><p>Sealed, silly, and nothing to do with your score.</p></div>${agLetters(208,92)}
 <div class="ag-kind">${d.picked?'<div><b>Picked for this game</b><small>By your AI, which knows what’s in it</small></div>':`<div><b>${H(d.kind.name)}</b><small>${H(d.kind.why)}</small></div><button type="button" data-ag="change">No it isn’t</button>`}</div>
 <div class="ag-often" role="radiogroup" aria-labelledby="ag-often"><h2 id="ag-often">How often do you want ’em?</h2>${d.often.map(x=>`<button type="button" class="ag-pick" role="radio" aria-checked="${x.id===ag.often}" data-ag-often="${x.id}"><span>${H(x.name)}</span><span>${agDares(x.n)}</span></button>`).join('')}<small>${total?n===1?`${fmt(total)} objectives, so just the one, somewhere in the middle.`:`${fmt(total)} objectives, so about one every ${fmt(Math.max(1,Math.round(total/n)))}.`:'Spread out over the whole guide.'}</small></div>
 <p class="ag-note ag-cut">One can turn up during a cutscene. Just ignore it. It’s yours to do, and it waits for you in your overlay.</p>
 ${ag.error?`<p class="ag-note bad" role="alert">${H(ag.error)}</p>`:''}<div class="ag-end"><button type="button" class="ag-main" data-ag="deal">${n===1?'Go on then, deal me one':`Go on then, deal me ${fmt(n)}`}</button><button type="button" class="ag-quiet" data-ag="none">No dares, ta</button></div></div>`;
}
function agChange(){
 const d=ag.d,lost=!d.kind,small=ag.box>=0?d.boxes[ag.box].small:[];
 return `<div class="ag"><div class="ag-head"><h1 class="ag-small" tabindex="-1">${lost?'What sort of game is it?':'My mistake. What is it?'}</h1><p>${lost?'Wikipedia and Steam don’t know this one. Tap the closest, so your dares fit it.':'Tap the closest one.'}</p></div>
 <div class="ag-boxes">${d.boxes.map((b,n)=>`<button type="button" class="ag-pick" aria-pressed="${n===ag.box}" data-ag-box="${n}">${H(b.name)}</button>`).join('')}</div>
 ${ag.box<0?'':`<div><div class="ag-ask">${small.length?'Any of these? Skip it if not.':'No bother. You’ll get ones that work in anything.'}</div>${small.length?`<div class="ag-smalls">${small.map(k=>`<button type="button" class="ag-pick" aria-pressed="${k===ag.small}" data-ag-small="${H(k)}">${H(k)}</button>`).join('')}</div>`:''}</div>`}
 ${ag.error?`<p class="ag-note bad" role="alert">${H(ag.error)}</p>`:''}<div class="ag-end"><button type="button" class="ag-main" data-ag="told" ${ag.box<0?'disabled':''}>That’s the one</button>${lost?'<button type="button" class="ag-quiet" data-ag="none">No dares, ta</button>':''}</div></div>`;
}
const agOpen=cls=>`<a class="${cls}" href="/walkthrough/${ag.item}">Take me to my guide</a>`;
function agDealt(){
 const n=ag.d.dares.n-(ag.d.dares.done||0),keys=[['E','I’ll do it'],['R','Swap it, once'],['T','Not this one']];
 return `<div class="ag" style="gap:22px"><div class="ag-head" style="gap:10px"><h1 class="ag-big" tabindex="-1">${agWord(n)} ${n===1?'dare':'dares'}, sealed</h1><p style="font-size:17px;line-height:1.5">No peeking. They turn up as you finish objectives, one at a time.</p></div>${agLetters(260,115)}
 <div style="display:flex;flex-direction:column;gap:12px"><h2>In the game, it looks like this</h2><div class="dare-card"><div class="dare-say"><small>New dare</small><b>Smiley</b><p>Draw a smiley face on a wall in bullet holes.</p></div><div class="dare-keys">${keys.map(([k,t])=>`<div><kbd>Ctrl + Shift + ${k}</kbd><span>${t}</span></div>`).join('')}</div></div>
 <p class="muted" style="font-size:15px;line-height:1.5">Then it gets out of your way, and asks if you did it after the next objective. Your guide keeps count, like “4 of ${Math.max(7,0)} dares done”.${feature('overlay')?'':' Without Your Overlay, they turn up in the guide itself, with buttons.'}</p></div>${agOpen('ag-main')}</div>`;
}
const agNone=()=>`<div class="ag" style="padding-top:60px"><h1 class="ag-big" tabindex="-1">Fair enough</h1><p style="font-size:17px;line-height:1.5;margin-bottom:14px">Not a dare in sight. You can turn them on later, from your guide.</p>${agOpen('ag-main')}<button type="button" class="ag-quiet" data-ag="ask">Actually, go on then</button></div>`;
const agBusy=()=>`<div class="ag" style="padding-top:60px"><div class="ag-game">${H(ag.title)}</div><h1 class="ag-small" tabindex="-1">${H(ag.busy)}</h1><p class="guide-look" role="status"><i aria-hidden="true"></i>It only takes a moment.</p></div>`;

// ------------------------------------------------------------------ the page
function guidesPage(){
 if(!names.games)return `${heading('Episode guides','Tick off every episode as you watch.','✦ — GUIDES —')}<div class="guide-roads"><button type="button" class="guide-road" data-to="episodes"><span class="guide-icon">${GUIDE_ICONS.episodes}</span><span><b>Make a TV episode guide</b><small>Every episode of a show with its date and a short description. Shows how far you are, and when the next one is due. No AI needed.</small></span></button></div>`;
 if(!shared.list&&!shared.error)loadShared();let id='';try{id=localStorage.getItem('dares-for')||'';if(id)localStorage.removeItem('dares-for')}catch{}
 if(id&&state.items.some(i=>i.id===+id)){setTimeout(()=>agAfter(+id,false));Object.assign(ag,{screen:'busy',busy:'Shuffling the dares…',item:+id,title:state.items.find(i=>i.id===+id).title})}
 return {guides:agGuides,choose:agChoose,have:agHave,manual:agManual,ask:agAsk,change:agChange,dealt:agDealt,none:agNone,busy:agBusy}[ag.screen]();
}
// From the menu it starts at the beginning. Whoever fills it in first says so.
function agReset(here){
 if(agKeep){agKeep=false;return}
 if(steps.moving()&&(ag.screen!=='guides'||ag.q)){if(!here&&ag.screen!=='busy')return;agRun++;ag=ag.screen==='manual'||ag.screen==='have'?{...ag,screen:ag.screen==='have'?ag.have.back:'choose',error:''}:{...AG_FRESH(),q:ag.q};return}   // the browser's own Back: one page back, or to how it was left
 agRun++;ag=AG_FRESH();
}
function agGo(screen,more={}){
 const was=ag.screen;Object.assign(ag,{screen,error:''},more);if(state.page!=='guides'){agKeep=true;navigate('guides')}else{if(was==='guides'&&screen!=='guides'||was==='choose'&&screen==='manual'||screen==='have'&&['choose','manual'].includes(was))steps.to('#guides',true);render()}
 window.scrollTo({top:0,behavior:'instant'});$('.ag h1')?.focus({preventScroll:true});
}
function seekDraw(){if(state.page!=='guides')return;const at=document.activeElement?.id;if(ag.screen==='guides'){const list=$('#ag-list');if(list)list.innerHTML=agList()}else if(['choose','manual','have'].includes(ag.screen)){render()}if(at)document.getElementById(at)?.focus()}
function agPick({item=0,title='',platform=''}){
 const i=state.items.find(x=>x.id===item)||ownedGame(title);agRun++;const q=ag.q;ag={...AG_FRESH(),q,item:i?.id||0,title:(i?.title||title).trim(),platform:i?.attrs.platform||platform};agGo('choose');agLook();
}
async function agLook(){
 const run=agRun;ag.looking=true;if(!agShared(ag.title,ag.platform).auto)render();
 try{const r=await api('/guide-add?'+new URLSearchParams({title:ag.title,platform:ag.platform}));if(run===agRun)ag.opt=r}catch{}
 if(run!==agRun)return;ag.looking=false;if(state.page==='guides'&&ag.screen==='choose'){const had=document.activeElement?.dataset?.ag;render();if(had)$(`[data-ag="${had}"]`)?.focus()}
}
// ---- putting a guide on the game
const agDraft=()=>!ag.item&&typeof draftFor==='function'&&draftFor('games')&&sameWords(draft.title)===sameWords(ag.title);
const agIntoDraft=file=>{ag=AG_FRESH();navigate('games');draftGuide(file);const form=$('#entry-form');if(form)form.dataset.dares='yes'};
// The game in the library. A new one is only added once its guide is there.
async function agHome(){let item=agItem();if(!item){item=(await api('/items',{method:'POST',body:JSON.stringify({type:'games',look:true,title:ag.title,attrs:{status:'Backlog',platform:ag.platform}})})).item;state.items.unshift(item);ag.item=item.id}return item}
async function agPut(get){
 const run=agRun,from=ag.screen;agGo('busy',{busy:'Adding your guide…'});
 try{
  const r=await get();if(run!==agRun)return;
  if(agDraft()){const file=new File([Uint8Array.from(atob(r.data),c=>c.charCodeAt(0))],r.filename);return agIntoDraft(file)}   // the entry isn't saved yet, so the guide goes in with it
  const item=await agHome(),d=await api(`/items/${item.id}/walkthrough`,{method:'POST',body:JSON.stringify({filename:r.filename,data:r.data})});state.items[state.items.findIndex(i=>i.id===item.id)]=d.item;
  if(d.art_wanted&&state.profile.steamgriddb)addGuideArt({id:item.id,name:item.title});
  if(draft&&draft.id===item.id)return draftGuide(null,{saved:true});if(r.ticks)api('/steam/check',{method:'POST',body:'{}'}).catch(()=>{});
  if(run!==agRun)return;if(state.page!=='guides'){toast(`${item.title} has its guide`);return}await agAfter(item.id,true);
 }catch(e){if(run===agRun)agGo(from,{error:e.message})}
}
const agMade=(h,more={})=>api('/guide-add',{method:'POST',body:JSON.stringify({from:h.from,id:h.id,title:ag.title,...more})});
const agUse=()=>{const h=ag.have;return agPut(h.from==='shared'?()=>api('/guides/ready/'+h.n):async()=>({...await agMade(h),ticks:h.from==='steam'}))};
// Change it first: the same page as Make my own version, with the way back to here. What comes out goes straight on this game.
async function agMine(){
 const h=ag.have,run=agRun,from=h.from==='shared'?{ready:String(h.n)}:{made:(await agMade(h,{keep:true})).token};if(run===agRun&&state.page==='guides')remakeFrom(from,false,{title:ag.title,item:ag.item});
}
async function agKeepMine(body){
 const run=agRun,h=ag.have;
 if(agDraft()){const r=await api('/remake',{method:'POST',body:JSON.stringify({do:'build',...body,to:'file'})});return agIntoDraft(new File([r.html],r.file,{type:'text/html'}))}
 const item=await agHome(),r=await api('/remake',{method:'POST',body:JSON.stringify({do:'build',...body,to:item.id})});state.items[state.items.findIndex(i=>i.id===item.id)]=r.item;
 if(r.art_wanted&&state.profile.steamgriddb)addGuideArt({id:item.id,name:item.title});
 if(draft&&draft.id===item.id)return draftGuide(null,{saved:true});if(h?.from==='steam')api('/steam/check',{method:'POST',body:'{}'}).catch(()=>{});
 if(run!==agRun||state.page!=='remake'){toast(`${item.title} has its guide`);return}if(!await agAfter(item.id,true))location.href='/walkthrough/'+item.id;
}
// Opens the guide out of sight once, so that it says how many objectives it has.
function agTry(id){
 return new Promise(done=>{
  const f=document.createElement('iframe');f.src='/walkthrough/'+id;f.title='Trying the guide';f.setAttribute('aria-hidden','true');f.tabIndex=-1;f.style.cssText='position:fixed;left:-3000px;top:0;width:1100px;height:800px;border:0;visibility:hidden';document.body.append(f);
  const until=Date.now()+9000,look=async()=>{let d=null;try{d=await api(`/items/${id}/dares?look=0`)}catch{}if(!d?.objectives&&Date.now()<until)return setTimeout(look,500);f.remove();done()};setTimeout(look,700);
 });
}
/* On to the dares. fresh: the guide was just added. False when it has dares already, so the page that asked can carry on. */
async function agAfter(id,fresh){
 const i=state.items.find(x=>x.id===id);if(!i||i.type!=='games')return false;const run=++agRun;if(ag.item!==id||ag.screen!=='busy')ag={...AG_FRESH(),item:id,title:i.title,platform:i.attrs.platform||''};Object.assign(ag,{fresh,busy:fresh?'Adding your guide…':'Shuffling the dares…'});
 if(fresh){try{const had=await api(`/items/${id}/dares?look=0`);if(had.dares){if(state.page==='guides')location.href='/walkthrough/'+id;return false}}catch{return false}}
 if(ag.screen!=='busy'||state.page!=='guides')agGo('busy');
 if(fresh||!i.guide_progress)await agTry(id);if(run!==agRun)return true;
 try{const d=await api(`/items/${id}/dares`);if(run!==agRun)return true;api('/items').then(r=>{const now=r.items.find(x=>x.id===id),n=state.items.findIndex(x=>x.id===id);if(now&&n>=0)state.items[n]=now}).catch(()=>{});
  ag.d=d;ag.box=d.box;ag.small=d.kind?.small||'';if(d.dares?.often)ag.often=d.dares.often;agGo(d.picked||d.kind?'ask':'change')}
 catch(e){if(run===agRun)location.href='/walkthrough/'+id}
 return true;
}
async function agDares_(body,then){ag.error='';try{const r=await api(`/items/${ag.item}/dares`,{method:'POST',body:JSON.stringify(body)});then(r)}catch(e){ag.error=e.message;render();$('.ag-note.bad')?.scrollIntoView({block:'center'})}}
// Come back to this game once Steam or RetroAchievements is connected.
const agRemember=()=>{try{localStorage.setItem('add-guide-back',JSON.stringify({item:ag.item,title:ag.title,platform:ag.platform,at:Date.now()}))}catch{}};
function agReturn(){
 let back=null;try{back=JSON.parse(localStorage.getItem('add-guide-back')||'null');localStorage.removeItem('add-guide-back')}catch{}
 if(!back||Date.now()-back.at>3600e3)return false;api('/guides/ready').then(r=>{shared.accounts=r.accounts||{};shared.list=r.guides;seekDraw()}).catch(()=>{});agPick(back);return true;
}
function agBuild(ai){
 const i=agItem();if(i){ai?makeFor(i.id):buildFor(i.id);return}
 if(ai){Object.assign(make,{game:ag.title,platform:ag.platform,steam:null,store:'',dlc:'',scope:'base',step:1,upgrade:null,basis:null,sent:false,later:false,platformMine:false});forgetGame(ag.title);navigate('make');return}
 if(own.rows.length&&own.game!==ag.title&&!confirm('Start a new one? The guide you were working on here is cleared.')){ownSet=true;navigate('build');return}
 if(own.game!==ag.title||!own.rows.length)newBuild({game:ag.title,platform:ag.platform});ownSet=true;navigate('build');
}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;if(!hit('.ag'))return;
 if(b=hit('[data-ag-game]'))agPick({item:+b.dataset.agGame});
 else if(hit('[data-ag-new]'))agPick({title:ag.q});
 else if(b=hit('[data-ag-have]')){ag.have.n=+b.dataset.agHave;agGo('have',{facts:false,others:false})}
 else if(b=hit('[data-ag-often]')){ag.often=b.dataset.agOften;render();$(`[data-ag-often="${ag.often}"]`)?.focus()}
 else if(b=hit('[data-ag-box]')){ag.box=+b.dataset.agBox;ag.small='';render();$(`[data-ag-box="${ag.box}"]`)?.focus()}
 else if(b=hit('[data-ag-small]')){const k=b.dataset.agSmall;ag.small=ag.small===k?'':k;render();[...document.querySelectorAll('[data-ag-small]')].find(x=>x.dataset.agSmall===k)?.focus()}
 else if(b=hit('[data-ag]'))switch(b.dataset.ag){
  case 'guides':agRun++;ag={...AG_FRESH(),q:ag.q};agGo('guides');break;case 'choose':agGo('choose');break;case 'manual':agGo('manual');break;case 'more':ag.more=true;seekDraw();break;case 'all':findGuide('');break;case 'again':shared.list=null;shared.error='';loadShared();render();break;
  case 'auto':{const w=agWay();if(w?.from)agShow({...w,auto:true},'choose');break}case 'have':agGo('have');break;case 'use':busyButton(b,agUse);break;
  case 'mine':ag.error='';busyButton(b,()=>agMine().catch(e=>{ag.error=e.message;render();$('.ag-note.bad')?.scrollIntoView({block:'center'})}));break;
  case 'facts':ag.facts=!ag.facts;shared.more=false;render();$('[data-ag=facts]')?.focus();break;case 'others':ag.others=true;render();$('[data-ag-have]')?.focus();break;
case 'steam':agRemember();navigate('steam');break;case 'retro':agRemember();retroConnect();break;case 'mapping':builderFor(ag.title,ag.platform);break;
  case 'made':{const s=agShared(ag.title,ag.platform).hand;if(s.length)agShow({from:'shared',n:s[0].n},'manual');break}
  case 'noai':agBuild(false);break;case 'ai':agBuild(true);break;case 'own':inbox={...inbox,item:ag.item?String(ag.item):'',card:null,done:null,error:'',before:''};navigate('add-guide');break;
  case 'link':{const id=ag.item;navigate('games');editItem(id);entryOpen($('#field-walkthrough_url')?.closest('.entry-fold')?.dataset.fold||'notes',$('#field-walkthrough_url')?'#field-walkthrough_url':'#field-links');break}
  case 'change':agGo('change');break;case 'told':busyButton(b,()=>agDares_({do:'kind',box:ag.box,small:ag.small},r=>{ag.d=r;agGo('ask')}));break;
  case 'deal':busyButton(b,()=>agDares_({do:'deal',often:ag.often},r=>{ag.d={...ag.d,...r};agGo('dealt')}));break;case 'none':agDares_({do:'off'},()=>agGo('none'));break;case 'ask':agGo(ag.d.picked||ag.d.kind?'ask':'change');break;
 }
});
document.addEventListener('input',e=>{if(e.target.id!=='ag-q')return;ag.q=e.target.value;ag.more=false;const list=$('#ag-list');if(list)list.innerHTML=agList()});
document.addEventListener('keydown',e=>{
 if(e.target.id==='ag-q'&&e.key==='Enter'){e.preventDefault();const q=ag.q.trim(),rows=agRows(),same=rows.find(i=>sameWords(i.title)===sameWords(q));if(q)same?agPick({item:same.id}):agPick({title:q})}
 else if(['ArrowDown','ArrowUp'].includes(e.key)&&e.target.closest?.('.ag-find,.ag-games')){const all=[$('#ag-q'),...document.querySelectorAll('.ag-games button')],n=all.indexOf(document.activeElement)+(e.key==='ArrowDown'?1:-1);if(all[n]){e.preventDefault();all[n].focus()}}
});
// What the window of a game says while it has no guide.
function agBox(i){
 const s=agShared(i.title,i.attrs.platform),say=s.auto?'There’s one that ticks itself for this game.':s.hand.length?'Somebody’s already made one for this game.':'A checklist for this game, to tick off as you go.';
 return `<div class="view-noguide"><div><b>No guide yet</b><p>${say}</p></div><button type="button" class="ag-main" data-guide-for="${i.id}">Add a guide</button></div>`;
}
