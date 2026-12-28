/* Your Media Dashboard: Steam (optional), and adding a guide from the home page. */
'use strict';
let steam=null,shelf=null,steamView={show:'new',played:false,q:'',picked:new Map(),status:'Backlog',covers:'steam',more:100,error:''},fillTimer=0;
const steamPromise=()=>`<ul class="steam-promise">
 <li><b>Your password never comes here.</b> You sign in on Steam’s own website. This app never sees, saves or shares your password or Steam Guard code.</li>
 <li><b>It only reads.</b> It asks Steam for your games, hours played and achievements. It never buys, trades, posts or changes anything.</li>
 <li><b>Nothing is given away.</b> What it reads goes straight from Steam to this PC. Friends and your AI never get your Steam ID or key.${feature('friends')?' Games you add join your collection, so friends you’ve linked see them there with their hours.':''}</li>
 <li><b>You can stop at any time.</b> Disconnecting deletes your Steam ID and key from this PC. The games you added stay.</li></ul>`;
async function loadSteam(){try{steam=await api('/steam')}catch(e){steam={error:e.message}}if(['steam','settings','make'].includes(state.page)){if(state.page==='make')readMake();render()}}
async function loadShelf(fresh=false){steamView.error='';shelf=null;try{shelf=await api('/steam/library'+(fresh?'?fresh=1':''))}catch(e){steamView.error=e.message;shelf={games:[],last:null,filling:{left:0,none:0}}}if(state.page==='steam')render();watchFilling()}

// ------------------------------------------------------------------ the page
function steamPage(){
 const top=heading('Add from Steam','See your Steam games, pick the ones you want, and they join your backlog.','✦ — OPTIONAL —');
 if(!steam){loadSteam();return top}
 if(steam.error)return `${top}<p class="field-error">${H(steam.error)}</p>`;
 if(!steam.signed_in)return `${top}<section class="panel make-part"><h2>Sign in with Steam</h2><p>Entirely optional. Everything else in your dashboard works without it.</p>${steamPromise()}<div class="make-actions"><button type="button" class="button button-primary" id="steam-login">Sign in on Steam’s website</button></div><p class="small muted">Before you type anything, check that the address bar says <b>steamcommunity.com</b>.</p><div class="field-error" id="steam-error" role="alert"></div></section>`;
 if(!steam.connected)return `${top}<section class="panel make-part"><h2>One more step: a Steam key</h2><p>✓ You’re signed in. That only tells this app which account is yours. For your games and achievements, Steam wants a free key that you make yourself.</p>
  <ol class="help-steps"><li><span class="help-num">1</span><div><strong>Open Steam’s key page</strong><p>${ext('https://steamcommunity.com/dev/apikey','steamcommunity.com/dev/apikey')} Sign in there if it asks.</p></div></li><li><span class="help-num">2</span><div><strong>Make the key</strong><p>Steam asks for a <b>Domain Name</b>. That’s meant for people with a website, and you don’t need one. Type <b>localhost</b>, which just means this computer:</p><p><code class="copy-word">localhost</code> <button type="button" class="button button-outline" data-copy-word="localhost">Copy it</button></p><p>Then agree to Steam’s terms and press <b>Register</b>. Steam may ask you to approve it in its phone app. It doesn’t give keys to accounts that have never spent money on Steam.</p><details class="steam-domain"><summary>Not sure what to type?</summary><ul><li><b>I have my own domain.</b> You can type that instead. It makes no difference here.</li><li><b>Leave out</b> https://, and don’t use someone else’s website or a friend’s address.</li><li><b>Steam won’t take it.</b> Try <b>localhost.localdomain</b>.</li><li><b>There’s a key there already.</b> Steam gives each account one. If you made it, copy it. If you didn’t, press Revoke, change your Steam password and make a new one.</li></ul></details></div></li><li><span class="help-num">3</span><div><strong>Paste it here</strong><form id="steam-key"><div class="inline-form"><input type="password" name="key" aria-label="Your Steam key" required autocomplete="off" spellcheck="false" placeholder="32 letters and numbers"><button class="button button-primary" type="submit">Connect</button></div><div class="field-error" role="alert"></div></form></div></li></ol>
  <div class="before-you-start"><b>About your key</b><ul><li>It’s kept on this PC only${/Win/.test(navigator.platform)?', locked to your Windows account':''}. It is sent to Steam and nowhere else, never shown again, and left out of backups.</li><li>Treat it like a password. Don’t give it to anyone who asks, whoever they say they are.</li><li>You can cancel it on the same Steam page whenever you like.</li></ul></div>
  <button type="button" class="subtle-link" id="steam-off">Use another account, or stop here</button></section>`;
 if(!shelf){if(!loadShelf.busy){loadShelf.busy=true;loadShelf().finally(()=>loadShelf.busy=false)}return `${top}<p class="small muted">Asking Steam for your games…</p>`}
 return `${top}<div class="import-bar steam-bar"><b>${H(steam.name||'Steam')}</b> <span class="small muted">connected</span> <button type="button" class="button button-outline" id="steam-refresh">Ask Steam again</button> <button type="button" class="button button-outline" data-to-settings="steam-box">Steam settings</button></div>
 ${steamView.error?`<p class="field-error" role="alert">${H(steamView.error)}</p>`:''}
 ${shelf.last?`<section class="panel make-part steam-last"><div><b>Last time:</b> ${fmt(shelf.last.added)} added${shelf.last.filled?`, ${fmt(shelf.last.filled)} matched with your own`:''}.</div><button type="button" class="button button-outline" id="steam-undo">Undo it</button></section>`:''}
 ${state.fromSteam?.size?`<section class="panel make-part steam-last"><div><b>Want guides for them?</b> Every Steam game in your library can get one from its own achievements, in one go.</div><button type="button" class="button button-outline" data-to="steam-guides">Make guides for my Steam games</button></section>`:''}
 <div id="steam-filling">${fillingLine()}</div>
 ${shelf.games.length?`<section class="panel make-part"><h2>Nothing is added until you choose</h2><p>Tick the games you want. Entries you already have keep everything you wrote. Steam only fills in the hours.</p>${hoursHelp()}
 <div class="steam-tools"><div class="where-tabs" role="radiogroup" aria-label="Which games to show">${Object.entries(SHOWS).map(([k,[label,test]])=>`<label><input type="radio" name="steam-show" value="${k}" ${steamView.show===k?'checked':''}><span>${label} <b>${fmt(shelf.games.filter(test).length)}</b></span></label>`).join('')}</div><input type="search" id="steam-q" placeholder="Search" aria-label="Search your Steam games" value="${H(steamView.q)}"></div>
 <div id="steam-list">${steamList()}</div></section>`:steamView.error?'':'<p>Steam says this account has no games.</p>'}
 ${steamDays()}`;
}
const listed=g=>['same','linked'].includes(g.state),SHOWS={new:['All games',g=>!listed(g)],played:['Games I’ve played',g=>!listed(g)&&g.minutes>0],hour:['Over an hour',g=>!listed(g)&&g.minutes>=60],never:['Never played',g=>!listed(g)&&!g.minutes],mine:['Already in my collection',g=>g.state!=='new']};
const steamShown=()=>{const q=steamView.q.trim().toLowerCase();return shelf.games.filter(g=>SHOWS[steamView.show][1](g)&&(!q||g.name.toLowerCase().includes(q))).sort((a,b)=>b.minutes-a.minutes||a.name.localeCompare(b.name))};
// Steam leaves the time out, or sends 0, when it won't share it. Every game at once is then far likelier than nothing ever played.
const noHours=()=>shelf.games.length>4&&!shelf.games.some(g=>g.minutes>0);
const playedText=g=>g.hours?`${H(g.hours)} h`:noHours()?'No hours from Steam':'Not played';
const hoursHelp=()=>!noHours()?'':`<div class="make-note" id="steam-no-hours"><b>Steam didn’t send hours for any of your games.</b><p>You can add them anyway. Their hours fill in by themselves once Steam sends them. If you have played some, it’s one of these:</p><p>• <b>The key belongs to another account.</b> Make it while signed in to Steam as <b>${H(steam.name||'the account you use here')}</b>. To change it, disconnect in Steam settings and connect again.</p><p>• <b>Your playtime is private.</b> On ${ext('https://steamcommunity.com/my/edit/settings','Steam’s privacy page')}, untick <b>Always keep my total playtime private</b>.</p><p>Then press <b>Ask Steam again</b>.</p></div>`;
function steamAction(g){return steamView.picked.get(g.appid)||'keep'}
function steamRow(g){
 const on=steamView.picked.has(g.appid),what=steamAction(g),choose=options=>`<select data-steam-do="${g.appid}" aria-label="What to do with ${H(g.name)}">${options.map(([v,l])=>`<option value="${v}" ${what===v?'selected':''}>${l}</option>`).join('')}</select>`;
 let note='';
 if(g.state==='maybe')note=`Looks like your <b>${H(g.title)}</b>. ${choose([['keep',g.yours?'Same game. Keep my hours':'Same game. Fill in the hours'],...(g.yours&&g.hours?[['hours',`Same game. Use Steam’s ${g.hours} h`]]:[]),['add','A different game. Add it']])}`;
 else if(g.state==='match')note=g.yours&&g.hours&&g.yours!==g.hours?`You have it, with <b>${H(g.yours)} h</b>. ${choose([['keep',`Keep my ${H(g.yours)} h`],['hours',`Use Steam’s ${g.hours} h`]])}`:'You have it. '+(g.hours&&!g.yours?'Its hours are filled in. Nothing else changes.':'Nothing in it changes.');
 else if(g.state==='update')note=`Now <b>${H(g.yours||'0')} h</b> in your collection. Updates the hours.`;
 else if(listed(g))note='✓ Up to date';
 return `<li class="steam-row"><label class="tick"><input type="checkbox" data-steam-pick="${g.appid}" ${on?'checked':''} ${listed(g)?'disabled':''}><span><b>${H(g.name)}</b></span></label><span class="steam-hours">${playedText(g)}</span>${note?`<div class="steam-note">${note}</div>`:''}</li>`;
}
function steamList(){
 const rows=steamShown(),free=rows.filter(g=>!listed(g)),chosen=shelf.games.filter(g=>steamView.picked.has(g.appid)),add=chosen.filter(g=>g.state==='new'||steamAction(g)==='add').length,fill=chosen.length-add,all=free.length&&free.every(g=>steamView.picked.has(g.appid));
 return `<div class="steam-all"><button type="button" class="button button-outline" id="steam-all" ${free.length?'':'disabled'}>${all?'Untick':'Tick'} all ${fmt(free.length)} shown</button><span class="small muted">${fmt(chosen.length)} ticked</span></div>
 ${rows.length?`<ul class="steam-rows">${rows.slice(0,steamView.more).map(steamRow).join('')}</ul>${rows.length>steamView.more?`<button type="button" class="subtle-link" id="steam-more">Show more (${fmt(rows.length-steamView.more)} left)</button>`:''}`:'<p class="small muted">Nothing here.</p>'}
 <div class="steam-save"><label class="import-type">Add new ones as <select id="steam-status">${allStatuses().filter(s=>s!=='Wishlist').map(s=>`<option ${steamView.status===s?'selected':''}>${H(s)}</option>`).join('')}</select></label><label class="import-type">Covers from <select id="steam-covers"><option value="steam" ${steamView.covers==='steam'?'selected':''}>Steam, then Wikipedia</option><option value="wikipedia" ${steamView.covers==='wikipedia'?'selected':''}>Wikipedia, then Steam</option></select></label>${statusBase(steamView.status)==='Completed'?`<label class="tick"><input type="checkbox" id="steam-played" ${steamView.played?'checked':''}><span>Date finished: the day I last played</span></label>`:''}
 <button type="button" class="button button-primary" id="steam-save" ${chosen.length?'':'disabled'}>${add&&fill?`Add ${fmt(add)}, match ${fmt(fill)}`:fill?`Match ${fmt(fill)} with my own`:add?`Add ${fmt(add)} ${add===1?'game':'games'}`:'Add'}</button></div>
 <p class="small muted">You can undo it afterwards. Covers follow by themselves from Steam, so they’re always the right game. Genre, developer and year come from Wikipedia, matched by Steam’s own number for the game. Where Wikipedia doesn’t list that number, the first article with a fitting title is used, so check anything that looks odd.</p>`;
}
const redrawList=()=>{const box=$('#steam-list');if(box)box.innerHTML=steamList()};
const fillingLine=()=>{const f=shelf?.filling;return !f?'':f.left?`<p class="small muted">Your games and hours are in. Covers follow first, then genre, developer and year. The bar at the top shows how far it is, on every page. You can carry on, or close your dashboard: it continues while your PC is on.</p>`:f.old?`<div class="make-note"><b>${fmt(f.old)} ${f.old===1?'game has its cover':'games have their covers'} from the last version.</b><p>Those came from the first match on Wikipedia, so a few may be wrong. Entries you’ve edited since are left alone. <button type="button" class="subtle-link" id="steam-redo">Use Steam’s covers instead</button></p></div>`:f.none?`<p class="small muted">Nothing was found for ${fmt(f.none)} ${f.none===1?'game':'games'}. You can fill those in by hand. <button type="button" class="subtle-link" id="steam-retry">Try again</button></p>`:''};
// Runs on every page, from the moment the dashboard opens, so the progress bar is always right.
async function watchFilling(first=false){
 clearTimeout(fillTimer);if(!names.games)return;
 if(first||!filling)try{filling=await api('/steam/filling')}catch{}
 if(shelf&&filling)shelf.filling=filling;jobBar();if(!filling?.left)return;
 fillTimer=setTimeout(async()=>{
  try{const now=await api('/steam/filling'),moved=now.left!==filling.left||now.covers!==filling.covers;if(!now.covers!==!filling.covers)pace=[];if(moved)pace.push([Date.now(),now.covers||now.left]);filling=now;if(shelf)shelf.filling=now;const box=$('#steam-filling');if(box)box.innerHTML=fillingLine();
   if(moved){takeItems(await api('/items'));if(listPage())renderResults();else if(!now.left&&state.page==='home')render()}
   if(moved&&!now.left)toast('Your Steam games are ready')}catch{}
  watchFilling()},document.hidden?8000:3000);
}
// ------------------------------------------------------------------ settings and the guide builder
function steamSettings(){
 if(!steam){loadSteam();return '<p class="small muted">Loading…</p>'}
 if(steam.error)return `<p class="field-error">${H(steam.error)}</p>`;
 if(!steam.signed_in)return `<p>Bring in your Steam games with their hours, and let guides tick themselves as you unlock Steam achievements. You don’t need it: everything else works without.</p>${steamPromise()}<button type="button" class="button button-outline" data-to="steam">Have a look</button>`;
 if(!steam.connected)return '<p>You’re signed in. One step is left before your games show up.</p><button type="button" class="button button-primary" data-to="steam">Carry on</button> <button type="button" class="button button-outline" id="steam-off">Disconnect</button>';
 return `<p>Connected as <b>${H(steam.name)}</b>.</p>${feature('achievements')?`<label class="tick switch-line"><input type="checkbox" id="steam-sync" role="switch" ${steam.sync?'checked':''}><span><b>Tick guides off by themselves</b><br>Only achievements that are Steam’s own: in guides made with <b>Steam’s achievements</b>, and those with the same name in guides you <b>build without AI</b>. Everything else is ticked by hand.</span></label><p class="small muted">${steam.problem?`⚠ ${H(steam.problem)}`:steam.checked?`Last checked ${agoText(Date.parse(steam.checked)/1000)}.`:'Checks every 20 seconds while you play.'} <button type="button" class="subtle-link" id="steam-check">Check now</button></p>`:''}
 <label class="tick switch-line"><input type="checkbox" id="steam-hours" role="switch" ${steam.hours?'checked':''}><span><b>Keep hours up to date</b><br>For games you added or matched here, every 15 minutes. Hours you typed yourself stay as they are.</span></label>
 <div class="make-actions"><button type="button" class="button button-primary" data-to="steam">Add games from Steam</button><button type="button" class="button button-outline" id="steam-off">Disconnect</button></div><p class="small muted">Your key is on this PC only, and is sent only to Steam. This app never had your password. Disconnecting deletes the key and your Steam ID from here; to cancel the key itself, use ${ext('https://steamcommunity.com/dev/apikey','Steam’s key page')}.</p>`;
}
function makeAchievements(){
 if(!feature('achievements'))return `<label class="tick"><input type="checkbox" name="online" ${make.online?'checked':''}><span><b>Include online content.</b> Not every game has any.</span></label>`;
 if(!steam)loadSteam();
 const on=make.achievements==='steam',g=make.steam;
 return `<p class="tick-title">Achievements</p><div class="guide-cards two" role="radiogroup" aria-label="Achievements"><label class="guide-card"><input type="radio" name="achievements" value="custom" ${on?'':'checked'}><b>Custom achievements</b><span>Your AI designs them for this guide. <strong>You tick them off by hand.</strong> Works for any game.</span></label><label class="guide-card"><input type="radio" name="achievements" value="steam" ${on?'checked':''}><b>Copy Steam’s achievements</b><span>The official ones, put in order and given G to fit your style. <strong>They tick themselves as you play.</strong></span></label></div>
 ${!on?'<p class="small muted">A guide with custom achievements can’t tell what you do in the game, so nothing is ticked unless you tick it.</p>':steam&&!steam.connected?`<div class="make-note"><b>This one needs Steam.</b><p>Connecting is optional. This app never sees your password. <button type="button" class="subtle-link" data-to="steam">Connect Steam</button></p></div>`:`<div class="make-note ${g?.appid?'good':''}">${g?.busy?'<b>Asking Steam…</b>':g?.appid?`<b>${H(g.name||make.game)}: ${fmt(g.count)} ${g.count===1?'achievement':'achievements'} on Steam.</b><p>${{completionist:'<b>Completionist</b> takes every one you can still earn, stats and upgrades included.','main-story':'<b>Main Story Only</b> takes the story ones that fit in a single playthrough. Rival paths and endings are left out.',curated:'<b>Curated</b> takes the best ones that fit in a single playthrough. Rival paths and endings are left out.'}[makeStyle().type]||'Your guide style decides which go in.'} Only the ones in your guide are ticked.</p>`:g?.error?`<b>${H(g.error)}</b>`:!make.game.trim()?'<b>Type the game’s name above first.</b>':'<b>That game isn’t in your Steam library.</b><p>Check the name, or paste the address of its store page below. To tick itself off, the guide needs the Steam version of the game.</p>'}
  <label class="steam-store" for="make-store">Steam store page <span class="soft">(only if the game above is wrong or missing)</span></label><input id="make-store" name="store" value="${H(make.store)}" placeholder="https://store.steampowered.com/app/620" autocomplete="off" spellcheck="false"></div>
  <label class="steam-store" for="make-dlc">Which DLC do you have?</label><input id="make-dlc" name="dlc" maxlength="300" value="${H(make.dlc)}" placeholder="Its name, or: all of it" autocomplete="off"><p class="small muted">Leave it blank and achievements from DLC are left out.</p>`}
 <label class="tick"><input type="checkbox" name="online" ${make.online?'checked':''}><span><b>Include online achievements.</b> Co-op, multiplayer and anything else that needs other players. Not every game has online features; if this one doesn’t, nothing changes.</span></label>`;
}
let findRun=0;
async function findSteamGame(){
 if(make.achievements!=='steam'||!steam?.connected||!make.game.trim()&&!make.store.trim()){make.steam=null;return}
 const run=++findRun;make.steam={busy:true};if(state.page==='make'){readMake();render()}
 let found;try{found=await api('/steam/game?'+new URLSearchParams({title:make.game,appid:make.store.trim()}))}catch(e){found={error:e.message}}
 if(run!==findRun)return;make.steam=found;if(state.page==='make'){readMake();render()}
}
const makeProblem=()=>make.achievements!=='steam'||!feature('achievements')?'':!steam?.connected?'Connect Steam first, or choose Custom achievements.':make.steam?.busy?'Steam is still answering. Try again in a moment.':make.steam?.appid?'':'Choose the Steam game first, or use Custom achievements.';

// ------------------------------------------------------------------ adding a guide from the home page
function addWalkthrough(id){
 const i=state.items.find(x=>x.id===id);if(!i)return;const show=i.type==='shows',title=show?'Add an episode guide':'Get a guide',have=`<button type="button" class="way" data-have-guide="${i.id}"><span aria-hidden="true">📄</span><b>I have one</b><small>A file, or code from my AI</small></button>`;
 $('#modal-root').innerHTML=`<div class="modal type-modal" role="dialog" aria-modal="true" aria-label="${title}"><div class="modal-head"><div><div class="eyebrow">${H(i.title)}</div><h2>${title}</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <div class="type-choices guide-ways">${show?`<button type="button" class="way" data-make-episodes="${i.id}"><span aria-hidden="true">✦</span><b>Make one</b><small>Every episode, with dates and descriptions. No AI needed</small></button>${have}`:`<button type="button" class="way" data-find-guide="${H(i.title)}" data-item="${i.id}"><span aria-hidden="true">⌕</span><b>Find a ready-made one</b><small>Somebody may have made it already</small></button><button type="button" class="way" data-build-guide="${i.id}"><span aria-hidden="true">✦</span><b>Make one with my AI</b><small>It researches the game, step by step</small></button><button type="button" class="way" data-build-own="${i.id}"><span aria-hidden="true">⚒</span><b>Build one without AI</b><small>Get dealt a guide, or use a list or my own ideas</small></button>${have}`}</div>
<p class="small muted">Only have a web page? <button type="button" class="subtle-link" data-guide-link="${i.id}">Add its address instead</button></p></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('.guide-ways .way').focus();
}
document.addEventListener('click',e=>{let b;if(!e.target.closest('#modal-root'))return;if(b=e.target.closest('[data-have-guide]')){closeModal();addGuideFor(+b.dataset.haveGuide)}else if(b=e.target.closest('[data-build-own]')){closeModal();buildFor(+b.dataset.buildOwn)}else if(b=e.target.closest('[data-build-guide]')){closeModal();makeFor(+b.dataset.buildGuide)}else if(b=e.target.closest('[data-guide-link]'))editItem(+b.dataset.guideLink)});
document.addEventListener('change',async e=>{
 const t=e.target;
 if(t.name==='steam-show'){steamView.show=t.value;steamView.more=100;redrawList();return}
 if(t.dataset.steamPick){const n=+t.dataset.steamPick;t.checked?steamView.picked.set(n,'keep'):steamView.picked.delete(n);redrawList();$(`[data-steam-pick="${n}"]`)?.focus();return}
 if(t.dataset.steamDo){steamView.picked.set(+t.dataset.steamDo,t.value);redrawList();return}
 if(t.id==='steam-status'){steamView.status=t.value;redrawList();$('#steam-status').focus();return}
 if(t.id==='steam-played')steamView.played=t.checked;
 if(t.id==='steam-covers')steamView.covers=t.value;
 if(t.id==='steam-hours'){try{steam=await api('/steam/sync',{method:'POST',body:JSON.stringify({hours:t.checked})});toast(steam.hours?'Hours follow Steam':'Hours stay as they are')}catch(err){t.checked=!t.checked;toast(err.message,true)}}
 if(t.id==='steam-sync'){try{steam=await api('/steam/sync',{method:'POST',body:JSON.stringify({on:t.checked})});toast(steam.sync?'Guides follow Steam again':'Guides no longer follow Steam')}catch(err){t.checked=!t.checked;toast(err.message,true)}}
});
document.addEventListener('input',e=>{if(e.target.id==='steam-q'){steamView.q=e.target.value;steamView.more=100;redrawList()}});
function steamClick(e){
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-copy-word]')){copyText(b.dataset.copyWord).then(()=>toast('Copied. Paste it in Steam’s Domain Name box'));return true}
 if(b=hit('#steam-login')){busyButton(b,async()=>{location.href=(await api('/steam/login',{method:'POST',body:'{}'})).url});return true}
 if(b=hit('#steam-off')){if(confirm('Disconnect Steam? Your key and Steam ID are deleted from this PC. Your games, hours and guides stay.'))busyButton(b,async()=>{steam=await api('/steam',{method:'DELETE',body:'{}'});shelf=null;steamView.picked.clear();render();toast('Steam disconnected')});return true}
 if(b=hit('#steam-refresh')){busyButton(b,()=>loadShelf(true));return true}
 if(b=hit('#steam-check')){busyButton(b,async()=>{await api('/steam/check',{method:'POST',body:'{}'});toast('Checking Steam');setTimeout(()=>{loadSteam();loadAchievements()},5000)});return true}
 if(b=hit('#steam-retry')){busyButton(b,async()=>{shelf.filling=await api('/steam/retry',{method:'POST',body:'{}'});render();watchFilling()});return true}
 if(b=hit('#steam-redo')){busyButton(b,async()=>{shelf.filling=await api('/steam/redo',{method:'POST',body:'{}'});render();watchFilling()});return true}
 if(hit('#steam-more')){steamView.more+=200;redrawList();return true}
 if(hit('#steam-all')){const rows=steamShown().filter(g=>!listed(g)),all=rows.every(g=>steamView.picked.has(g.appid));for(const g of rows)if(all)steamView.picked.delete(g.appid);else if(!steamView.picked.has(g.appid))steamView.picked.set(g.appid,'keep');redrawList();return true}
 if(b=hit('#steam-save')){busyButton(b,async()=>{const r=await api('/steam/import',{method:'POST',body:JSON.stringify({status:steamView.status,played:steamView.played,covers:steamView.covers,games:[...steamView.picked].map(([appid,what])=>({appid,do:what}))})});steamView.picked.clear();takeItems(await api('/items'));filling=r.filling;jobBar();await loadShelf();window.scrollTo({top:0});toast(`${fmt(r.added)} added${r.filled?`, ${fmt(r.filled)} matched with your own`:''}`)});return true}
 if(b=hit('#steam-undo')){if(confirm(`Undo the last Steam import? It takes out the ${fmt(shelf.last.added)} added${shelf.last.filled?` and puts back the hours on the ${fmt(shelf.last.filled)} it matched`:''}.`))busyButton(b,async()=>{const r=await api('/steam/undo',{method:'POST',body:'{}'});takeItems(await api('/items'));await loadShelf();toast(`${fmt(r.removed)} taken out${r.kept?`. ${fmt(r.kept)} you’ve changed since stayed`:''}`)});return true}
 return false;
}
const steamSubmit={'steam-key':async form=>{steam=await api('/steam/key',{method:'POST',body:JSON.stringify({key:form.key.value})});form.reset();shelf=null;render();toast('Steam connected')}};
