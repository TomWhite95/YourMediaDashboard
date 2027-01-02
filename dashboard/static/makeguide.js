/* Make a guide: one question at a time. The game, its achievements, whether it ticks itself, and the AI that builds it. */
'use strict';
const officialFrom=()=>!feature('achievements')||make.upgrade?'':make.achievements==='steam'?'steam':make.achievements==='retro'?'retro':make.achievements==='blend'?make.site:'';
// Who ticks the guide: 'site' (Steam or RetroAchievements), 'hand' or 'save'. Your own version of a guide keeps its question about the save.
const tickWay=()=>make.tick||(make.achievements==='custom'?'hand':'site');
const canReadSave=()=>feature('achievements')&&(make.upgrade||(make.basis?['custom','blend'].includes(make.achievements):tickWay()==='save'));
const SITE={steam:'Steam',retro:'RetroAchievements'};
let retroPick={console:'',q:'',list:null,hits:null,error:'',busy:false,tried:'',matching:false,self:false,none:false,quiet:true},officialLists=new Map(),showOnly='',theSave=null,saveFound=null,saveAll=null,savePart='',saveChoose=false,saveError='',saveBusy='',saveOpen=false,savePaste=false,saveRuled='',pasteText='',learnText='';
const officialGame=()=>{const s=officialFrom();if(s==='steam')return make.steam?.appid?{id:make.steam.appid,name:make.steam.name||make.game,count:make.steam.count}:null;return s==='retro'?make.retro||null:null};
const listOf=g=>{const k=officialFrom()+':'+g.id;if(!officialLists.has(k))officialLists.set(k,{rows:null,left:new Set(),error:''});return officialLists.get(k)};
function forgetSave(){theSave=saveFound=saveAll=null;savePart=saveError=learnText='';saveChoose=savePaste=false;pasteText=saveRuled=''}
function forgetGame(title){make.retro=null;Object.assign(retroPick,{q:title||'',hits:null,tried:'',self:false,none:false,error:'',console:''});forgetSave()}
const scopeNames=()=>make.scope==='base'?'':make.dlc.trim();
function makeChoice(){
 const s=officialFrom(),g=officialGame(),save=canReadSave()&&make.save&&theSave?.usable?theSave.token:'',map=canReadSave()&&!make.upgrade&&make.map&&offerFor(make.game,make.platform)?{map:'1',game:make.game.trim()}:{},more={...map,scope:make.upgrade?'':make.scope,dlc:scopeNames(),save,upgrade:make.upgrade?String(make.upgrade.id):'',...(make.basis?{basis:make.basis.from,game:make.game.trim(),want:make.want.trim(),restyle:make.restyle?'1':'',scope:''}:{})};
 if(!s)return {achievements:'custom',appid:'',...more};
 const own=Boolean(make.own&&g);return {achievements:make.achievements,site:s,appid:String(g?.id||''),own,leave:own?[...listOf(g).left].join(','):'',...more};
}
const notSite=()=>tickWay()==='save'?'untick “Merge its Steam achievements in”':'choose “I tick it myself”';
const noSave=()=>make.basis||make.upgrade?'choose “I’ll tick it myself”':'go back and choose “I tick it myself”';
// What still has to be answered, for one step or for all of them.
function stepProblem(k){
 if(k==='game')return !make.game.trim()?'Type the name of the game.':make.scope==='only'&&!make.dlc.trim()?'Type the name of the expansion.':'';
 if(k==='change')return make.want.trim()?'':'Say what you’d like different, in a few words.';
 if(k==='ach'){
  const s=officialFrom(),g=officialGame();
  if(s==='steam'){if(!steam?.connected)return `Connect Steam first, or ${notSite()}.`;if(make.steam?.busy)return 'Steam is still answering. Try again in a moment.';if(!g)return `Choose the Steam game first, or ${notSite()}.`}
  if(s==='retro'){if(!guideInfo.retro_key)return `Connect RetroAchievements first, or ${notSite()}.`;if(!g)return `Find the game on RetroAchievements first, or ${notSite()}.`}
  if(s&&make.own){const l=listOf(g);if(!l.rows)return 'The list is still loading. Try again in a moment.';if(l.left.size>=l.rows.length)return `Tick at least one achievement, or ${notSite()}.`}
 }
 if(k==='save'&&canReadSave()&&make.save){if(saveBusy)return 'Still looking. Try again in a moment.';if(saveRuled)return `This game is ruled out. ${noSave().replace(/^./,c=>c.toUpperCase())}.`;if(!theSave)return `Choose your save, or ${noSave()}.`;if(theSave.needs)return `Choose the game’s program too, or ${noSave()}.`;if(!theSave.usable)return `There’s nothing in that file your AI could use yet. Tick “Give my AI my save”, or ${noSave()}.`}
 if(k==='save'&&!make.upgrade&&!make.basis&&!make.save&&!make.later&&!make.map&&!make.builder)return 'Choose one of these first.';
 if(k==='save'&&make.upgrade&&!make.save)return 'Choose “Read my save” to go on.';
 return '';
}
const makeProblem=()=>makeSteps().map(k=>stepProblem(k)).find(Boolean)||'';
const makeSteps=()=>make.upgrade?['save','ai']:make.basis?['change',...(canReadSave()?['save']:[]),'ai']:['game',...(feature('achievements')?['ach']:[]),...(canReadSave()?['save']:[]),'ai'];
const STEP={change:'What would you like instead?',game:'Which game?',ach:'What ticks it?',save:'Should it tick itself?',ai:'Build it'};
const KINDS={custom:'Custom',steam:'Steam',retro:'RetroAchievements',blend:'Blended'};
const note=(text,good)=>`<div class="make-note ${good?'good':''}">${text}</div>`;
const big=(name,value,on,title,text)=>`<label class="guide-card"><input type="radio" name="${name}" value="${value}" ${on?'checked':''}><b>${title}</b><span>${text}</span></label>`;
function stepAnswer(k){
 if(k==='change')return H(make.want.trim().slice(0,140))+(make.want.trim().length>140?'…':'');
 if(k==='game')return H([make.game,make.platform].filter(x=>x.trim()).join(', '))+({base:'',with:`, with ${H(make.dlc.trim()||'all its DLC')}`,only:`, only ${H(make.dlc.trim())}`}[make.scope]);
 if(k==='ach'){const g=officialGame(),l=make.own&&g?listOf(g):null;return ({hand:'I tick it myself',save:'My save ticks it'}[tickWay()]||(make.achievements==='blend'?SITE[make.site]:KINDS[make.achievements]))+(make.achievements==='blend'?tickWay()==='save'?', with its Steam achievements merged in':', with my own too':'')+(l?.rows?`, ${fmt(l.rows.length-l.left.size)} of ${fmt(l.rows.length)} official ones`:'')}
 if(k==='save'&&make.map&&offerFor(make.game,make.platform))return 'Yes, it’s already worked out';
 if(k==='save')return make.save&&theSave?`Yes, from ${theSave.files.length===1?H(theSave.files[0].name):`${theSave.files.length} files`}${theSave.played?', and what it learnt while you played':''}`:make.later?'Later, once there’s a save':'No, I’ll tick it myself';
 return '';
}
// The platform you gave the game already, in your library or in the entry you're filling in. What you type here yourself stays.
const sameGame=t=>String(t||'').normalize('NFD').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'');
function platformOf(title){
 const k=sameGame(title);if(!k)return '';
 if(typeof draft!=='undefined'&&draft?.type==='games'&&sameGame(draft.title)===k){const v=draft.box.querySelector('#field-platform')?.value.trim();if(v)return v}
 return ((ownedGame(title)||state.items.find(i=>i.type==='games'&&sameGame(i.title)===k&&i.attrs.platform))?.attrs.platform||'').trim();
}
function fillPlatform(changed=false){
 if(make.platformMine&&make.platform.trim())return;const known=platformOf(make.game);
 if(known||changed)make.platform=known;const box=$('#make-platform');if(box&&box.value!==make.platform)box.value=make.platform;
}
let usedDraft=null;
function makePage(){
 if(typeof draft!=='undefined'&&draft?.type==='games'&&draft.title&&usedDraft!==draft){usedDraft=draft;if(sameGame(make.game)!==sameGame(draft.title)){Object.assign(make,{game:draft.title,platform:'',platformMine:false,step:1,scope:'base',dlc:'',upgrade:null,basis:null,sent:false,later:false});forgetGame(draft.title)}}
 if(!make.upgrade&&make.step===1)fillPlatform();
 const u=(()=>{try{const id=localStorage.getItem('make-upgrade');if(id)localStorage.removeItem('make-upgrade');return id}catch{return null}})();
 if(u){const i=state.items.find(x=>String(x.id)===u.replace(/\D/g,''));if(i){Object.assign(make,{basis:null,upgrade:{id:i.id,title:i.title,again:u.endsWith('=')},game:i.title,platform:i.attrs.platform||'',scope:'base',dlc:'',step:1,save:true,sent:false});forgetGame(i.title);makeJob=makeJob?.state==='working'?makeJob:null}}
 const v=(()=>{try{const id=localStorage.getItem('make-own');if(id)localStorage.removeItem('make-own');return id}catch{return null}})();
 if(v){const i=state.items.find(x=>String(x.id)===v);if(i){Object.assign(make,{game:i.title,platform:i.attrs.platform||'',scope:'base',dlc:'',step:1,upgrade:null,basis:null,save:false,later:false,builder:false,map:true,mapFor:'',achievements:'custom',tick:'',tickFor:'',sent:false});forgetGame(i.title);mapOffer={key:'',is:null}}}
 fromBuilder();
 if(make.basis&&state.items.every(i=>`item:${i.id}`!==make.basis.from)&&make.basis.from.startsWith('item:'))make.basis=null;
 if(make.game.trim()&&!make.upgrade)offerFor(make.game,make.platform);
 const up=make.upgrade,top=up?heading(up.again?'Start again with your save':'Make it tick itself',up.again?`Your AI has another look at what ticks itself in ${up.title}. Everything else in the guide stays.`:`${up.title} ticks itself from your save from then on. Everything else in the guide stays.`,'✦ — GUIDE BUILDER —','<div class="heading-actions"><button type="button" class="button button-outline" id="make-fresh">Make a new guide instead</button></div>')
  :make.basis?heading(`Your own ${make.game}`,'Your AI gets this guide and what you’d like different, and makes you a new one.','✦ — GUIDES —',`<div class="heading-actions"><button type="button" class="button button-outline" data-basis-back>← Back</button></div>`)
  :heading('Make a guide','A few questions, and your AI builds you a checklist for your game.','✦ — GUIDE BUILDER —');
 if(!guideInfo){loadGuideInfo();return top}
 if(guideInfo.error)return top+`<p class="field-error">${H(guideInfo.error)}</p>`;
 const steps=makeSteps();make.step=Math.min(Math.max(1,make.step),steps.length);
 return `${top}
 <form id="make-form" class="make-form"><ol class="wiz">${steps.map((k,n)=>{
  const at=n+1,open=at===make.step,done=at<make.step;
  return `<li class="panel make-part wiz-step ${open?'open':done?'done':'todo'}" data-step="${k}" ${open?'aria-current="step"':''}><div class="wiz-head"><span class="wiz-n" aria-hidden="true">${done?'✓':at}</span><div><h2>${k==='save'&&(up||!make.basis)?'Your save':STEP[k]}</h2>${done?`<p>${stepAnswer(k)}</p>`:''}</div>${done?`<button type="button" class="button button-outline" data-wiz="${at}" aria-label="Change: ${STEP[k]}">Change</button>`:''}</div>
  ${open?`<div class="wiz-body">${{change:stepChange,game:stepGame,ach:stepAch,save:stepSave,ai:stepAi}[k]()}${k==='ai'?'':`<div class="field-error" id="wiz-error" role="alert"></div><div class="make-actions wiz-next"><button type="button" class="button button-primary" data-wiz="next">${k==='save'&&make.builder?'Open guide builder mode':'Next'}</button>${at>1?'<button type="button" class="button button-outline" data-wiz="back">Back</button>':''}</div>`}</div>`:''}</li>`}).join('')}</ol></form>`;
}
function goStep(n){readMake();make.step=n;render();const s=$('.wiz-step.open');if(s){s.scrollIntoView({block:'nearest',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});(s.querySelector('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),input:checked,button')||s).focus({preventScroll:true})}}
// ------------------------------------------------------------------ 0. what to change, for "Make my own version"
const stepChange=()=>`<label for="make-want">In your own words</label><textarea id="make-want" name="want" rows="4" maxlength="3000" placeholder="For example: more about exploring, no minikits, and funnier">${H(make.want)}</textarea><p class="small muted">What you don’t mention stays as it is. What you’ve ticked stays ticked.${make.basis.by?` The guide is by ${H(make.basis.by)}, and yours says so.`:''}</p>`;
// ------------------------------------------------------------------ 1. the game
function stepGame(){
 const games=totals('games').map(i=>i.title).sort((a,b)=>a.localeCompare(b));
 return `<div class="make-row"><div class="form-field"><label for="make-game">Game</label>${combo('make-game','name="game" maxlength="150" placeholder="Start typing"',make.game,[['Your games',games]])}</div>
  <div class="form-field"><label for="make-platform">Platform</label><input id="make-platform" name="platform" maxlength="60" value="${H(make.platform)}" placeholder="PC, PS5, Switch…" autocomplete="off"></div></div>
  <p class="tick-title">DLC and expansions</p><div class="where-tabs" role="radiogroup" aria-label="DLC and expansions">${[['base','Leave them out'],['with','Include them'],['only','Only an expansion']].map(([k,l])=>`<label><input type="radio" name="scope" value="${k}" ${make.scope===k?'checked':''}><span>${l}</span></label>`).join('')}</div>
  ${make.scope==='base'?'':`<div class="form-field dlc-name"><label for="make-dlc">${make.scope==='only'?'Which expansion?':'Which ones do you have?'}</label><input id="make-dlc" name="dlc" maxlength="300" value="${H(make.dlc)}" placeholder="${make.scope==='only'?'Spearhead':'Their names, or leave it blank for all of them'}" autocomplete="off"></div>`}<div id="make-ready">${readyLine()}</div>`;
}
// Somebody may have made it already. Looked up on this PC, in the list that "Find a ready-made one" shows.
function readyLine(){
 if(shared.list===null&&!shared.busy&&!shared.error)loadShared().then(()=>{const b=$('#make-ready');if(b)b.innerHTML=readyLine()});
 const g=make.game.trim()&&(shared.list||[]).find(x=>x.ready&&sameTitle(make.game,x.game)>=3);return g?`<p class="small muted">There’s a ready-made guide for this. <button type="button" class="subtle-link" data-make-ready>Have a look</button></p>`:'';
}
// ------------------------------------------------------------------ 2. the achievements
function stepAch(){
 if(!steam)loadSteam();
 const map=offerFor(make.game,make.platform),key=sameGame(make.game);
 if(make.tickFor!==key){if(make.tickAuto)make.tick='';make.tickAuto=false;make.tickFor=map||!mapOffer.busy?key:'';if(map&&!make.tick&&make.achievements==='custom'){make.tick='save';make.tickAuto=true}} // worked out already: that's the one to take
 const w=tickWay(),none=make.steam?.none||/no achievements/i.test(make.steam?.error||'');
 return `<div class="guide-cards three" role="radiogroup" aria-label="What ticks it?">${big('tickway','site',w==='site','Steam or RetroAchievements ticks it',none?'This game has none on Steam.':'The official ones. They tick themselves as you play.')}${big('tickway','hand',w==='hand','I tick it myself','Achievements made up for this game. Works for any game.')}${big('tickway','save',w==='save',`My save ticks it ${map?'<i class="fit fit-claude">Recommended</i> ':''}${EXP}`,map?`Somebody has mapped this game. ${things(map.mapped)} can tick themselves.`:'Achievements made up for this game, ticked from what it saves. For games on this PC.')}</div>
 <input type="hidden" name="achievements" value="${H(make.achievements)}">
 ${w==='site'?`<label class="tick"><input type="checkbox" name="mixown" ${make.achievements==='blend'?'checked':''}><span><b>Add my own too.</b> Your AI makes up extra ones, which you tick yourself.</span></label>`:w==='save'?`<label class="tick"><input type="checkbox" name="mixsteam" ${make.achievements==='blend'?'checked':''}><span><b>Merge its Steam achievements in.</b> Steam ticks those, and your save ticks the rest.</span></label>`:''}
 <div id="make-extra">${makeExtra()}</div>`;
}
function setTick(w,mix){
 make.tick=w;make.tickAuto=false;if(w==='save')make.site='steam';const blend=mix??false;
 make.achievements=w==='hand'?'custom':w==='save'?blend?'blend':'custom':blend?'blend':make.site;if(w!=='save')make.map=make.later=make.save=make.builder=false;else if(!make.save&&!make.later)make.mapFor='';
 if(w!=='save'&&make.waits){make.waits=false;api('/guides/save',{method:'POST',body:JSON.stringify({do:'unwait',game:make.game,scope:make.scope,dlc:scopeNames()})}).catch(()=>{})}
 render();if(officialFrom()==='steam'&&!make.steam)findSteamGame();
}
// Back from guide builder mode: its saves and reports are ready for the AI.
function fromBuilder(){
 let id='';try{id=localStorage.getItem('make-builder')||'';if(id)localStorage.removeItem('make-builder')}catch{}
 const i=id&&state.items.find(x=>String(x.id)===id);if(!i)return;
 Object.assign(make,{game:i.title,platform:i.attrs.platform||'',platformMine:false,scope:'base',dlc:'',upgrade:null,basis:null,tick:'save',builder:false,map:false,later:false,achievements:'custom',sent:false,steam:null,store:'',step:3});forgetGame(i.title);make.save=true;saveBusy='find';make.mapFor=sameGame(i.title);
 (async()=>{let to=3;try{
  const b=await api('/builder/'+id),was=b.make||{};if(b.steam){make.achievements='blend';make.site='steam'}
  if(was.upgrade&&i.walkthrough_file)make.upgrade={id:i.id,title:i.title,again:was.upgrade==='again'};
  else if(was.basis)Object.assign(make,{basis:was.basis,basisWas:was.basis.from,want:was.want||'',restyle:was.restyle===true,achievements:was.achievements==='blend'?'blend':'custom',site:was.site||'steam'});
  theSave=await api('/guides/save',{method:'POST',body:JSON.stringify({do:'builder',item:id,game:i.title})});to=make.upgrade?2:was.basis?3:b.steam?2:4;
 }catch(e){saveError=e.message}saveBusy='';make.step=Math.min(to,makeSteps().length);if(state.page==='make')render();if(make.achievements==='blend'&&!make.upgrade)findSteamGame()})();
}
async function openBuilder(){
 let i=ownedGame(make.game);
 if(!i){i=(await api('/items',{method:'POST',body:JSON.stringify({type:'games',look:true,title:make.game.trim(),attrs:{status:'In-Progress',...(make.platform.trim()?{platform:make.platform.trim()}:{})}})})).item;state.items.push(i)}
 const more=make.basis?{basis:make.basis,want:make.want.trim(),restyle:make.restyle===true,achievements:make.achievements,site:make.site}:{};
 await api('/builder/'+i.id,{method:'POST',body:JSON.stringify({do:'start',steam:make.achievements==='blend',make:more})});location.href='/builder/'+i.id;
}
// The same from anywhere: with the game filled in, or for a guide that's there already.
function builderFor(title='',platform=''){
 const i=title&&ownedGame(title);if(i?.guide_builder){location.href='/builder/'+i.id;return}
 Object.assign(make,{game:title,platform:platform||i?.attrs?.platform||'',platformMine:Boolean(platform),scope:'base',dlc:'',upgrade:null,basis:null,tick:'save',builder:true,save:false,map:false,later:false,achievements:'custom',sent:false,steam:null,store:''});
 forgetGame(title);make.mapFor=title?sameGame(title):'';make.step=title?makeSteps().indexOf('save')+1:1;navigate('make');
}
async function builderUpgrade(id,again){await api('/builder/'+id,{method:'POST',body:JSON.stringify({do:'start',make:{upgrade:again?'again':'yes'}})});location.href='/builder/'+id}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-builder-mode],[data-builder-open],[data-builder-for],[data-builder-up]');if(!b)return;const d=b.dataset;
 if('builderOpen' in d){location.href='/builder/'+d.builderOpen;return}
 if('builderUp' in d){busyButton(b,async()=>{try{await builderUpgrade(d.builderUp,make.upgrade?.again)}catch(err){toast(err.message,true)}});return}
 if($('#modal-root .modal')&&b.closest('#modal-root'))closeModal();if('builderMode' in d&&listening().length){askBuilder();return}builderFor(d.builderFor||'',d.platform||'');
});
// From the menu: go on with the last one, start another, or bin one.
const listening=()=>state.items.filter(i=>i.guide_builder).sort((a,b)=>b.guide_builder-a.guide_builder);
function askBuilder(){
 const on=listening(),last=on[0];if(!last){closeModal();builderFor();return}
 openModal(`<div class="modal type-modal builder-ask" role="dialog" aria-modal="true" aria-label="Guide builder mode"><div class="modal-head"><div><div class="eyebrow">GUIDE BUILDER</div><h2>Go on with ${H(last.title)}?</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <div class="builder-choices"><button type="button" class="button button-primary" data-builder-open="${last.id}">Continue with ${H(last.title)}</button><button type="button" class="button button-outline" data-builder-new>Start a new one</button></div>
 ${on.length>1?`<p class="tick-title">Or one of these</p><ul class="guide-more">${on.slice(1).map(i=>`<li><button type="button" data-builder-open="${i.id}"><span class="guide-icon">${GUIDE_ICONS.make}</span><span><b>${H(i.title)}</b></span></button></li>`).join('')}</ul>`:''}
 <p class="small muted">Done with one? ${on.map(i=>`<button type="button" class="subtle-link danger" data-builder-bin="${i.id}">Bin ${H(i.title)}</button>`).join(' ')}</p></div>`);
 $('.builder-choices .button')?.focus();
}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-builder-new],[data-builder-bin]');if(!b)return;
 if('builderNew' in b.dataset){closeModal();builderFor();return}
 const i=state.items.find(x=>x.id===+b.dataset.builderBin);if(!i||!confirm(`Bin what the guide builder has for ${i.title}? Your reports and its copies of your saves go. The game’s own saves and any guide you have stay.`))return;
 busyButton(b,async()=>{try{await api('/builder/'+i.id,{method:'POST',body:JSON.stringify({do:'forget'})});delete i.guide_builder;toast(`${i.title} is binned`);if(state.page==='guides')seekDraw();askBuilder()}catch(err){toast(err.message,true)}});
});
function drawExtra(){readMake();const box=$('#make-extra');if(!box)return;const at=document.activeElement?.id;box.innerHTML=makeExtra();if(at&&!$('#'+CSS.escape(at))?.matches(':focus'))$('#'+CSS.escape(at))?.focus()}
function makeExtra(){
 const s=officialFrom();
 return `${tickWay()==='site'?`<p class="tick-title">Official ones from</p><div class="where-tabs" role="radiogroup" aria-label="Official achievements from">${Object.entries(SITE).map(([k,l])=>`<label><input type="radio" name="make-site" value="${k}" ${make.site===k?'checked':''}><span>${l}</span></label>`).join('')}</div>`:''}
 ${s==='steam'?steamSource():s==='retro'?retroSource():''}${s&&officialGame()?whichOnes():''}`;
}
// ------------------------------------------------------------------ Steam
function steamSource(){
 const g=make.steam;
 if(steam&&!steam.connected)return note('<b>This one needs Steam.</b><p>Connecting is optional. This app never sees your password. <button type="button" class="subtle-link" data-to="steam">Connect Steam</button></p>');
 return `<div class="make-note ${g?.appid?'good':''}">${g?.busy?'<b>Asking Steam…</b>':g?.appid?`<b>${H(g.name||make.game)}: ${fmt(g.count)} ${g.count===1?'achievement':'achievements'} on Steam.</b>`:g?.error?`<b>${H(g.error)}</b>`:!make.game.trim()?'<b>Type the game’s name above first.</b>':'<b>That game isn’t in your Steam library.</b><p>Check the name, or paste the address of its store page below. To tick itself off, the guide needs the Steam version of the game.</p>'}
  <label class="steam-store" for="make-store">Steam store page <span class="soft">(only if the game above is wrong or missing)</span></label><input id="make-store" name="store" value="${H(make.store)}" placeholder="https://store.steampowered.com/app/620" autocomplete="off" spellcheck="false"></div>`;
}
let findRun=0;
async function findSteamGame(){
 if(officialFrom()!=='steam'||!steam?.connected||!make.game.trim()&&!make.store.trim()){make.steam=null;return}
 const run=++findRun;make.steam={busy:true};if(state.page==='make')drawExtra();
 let found;try{found=await api('/steam/game?'+new URLSearchParams({title:make.game,appid:make.store.trim()}))}catch(e){found={error:e.message}}
 if(run!==findRun)return;make.steam=found;if(state.page==='make')drawExtra();if(make.own)loadOfficial();
}
// ------------------------------------------------------------------ RetroAchievements
// For somebody who has never heard of it. The names of the settings are the emulators' own, as of December 2026.
const retroHow=open=>`<details class="retro-how" ${open?'open':''}><summary>How does this work?</summary>
 <p>RetroAchievements is a free website that adds achievements to old console games. You play in an <b>emulator</b>, a program that runs console games on your PC. It sees what you do and tells the site. Your dashboard asks the site, and ticks your guide.</p>
 <ol class="quick-steps"><li>${ext('https://retroachievements.org/createaccount.php','Make a free account')}, and confirm it from the email they send you.</li>
  <li>Get an emulator that supports it. ${ext('https://www.retroarch.com/','RetroArch')} covers most consoles. ${ext('https://docs.retroachievements.org/general/emulator-support-and-issues.html','See the others')}.</li>
  <li>Sign in <b>inside the emulator</b>. In RetroArch: <b>Settings → Achievements</b>, turn it on, and fill in your username and password.</li>
  <li>Start your game. It says at the start if it has achievements. If it doesn’t, your copy may be another version of the game. The game’s page on the site lists the ones that work.</li>
  <li>Turn off the emulator’s own pop-ups (this page shows how, once you’re connected), and play with your guide open.</li></ol>
 <p><b>Hardcore</b> means no save states or cheats. Your guide counts both, so play as you like.</p></details>`;
const retroQuiet=()=>`<details class="retro-how" ${retroPick.quiet?'open':''} id="retro-quiet"><summary>Turn off the emulator’s own pop-ups</summary><p>We recommend it. Otherwise you get two for the same thing: theirs, and then the one from your guide in Your Overlay. If you like both, leave them on.</p>
 <ul><li><b>RetroArch:</b> Settings → Achievements → <b>Visibility</b>. Turn off <b>Unlock Notifications</b> and <b>Mastery Notifications</b>, and <b>Progress Indicator</b> if you like.</li>
  <li><b>DuckStation, PCSX2:</b> Settings → <b>Achievements</b>. Untick <b>Show Achievement Notifications</b>.</li>
  <li><b>PPSSPP:</b> the RetroAchievements settings → <b>Customize</b> → Notifications. Set <b>Achievement unlocked</b> to None.</li>
  <li><b>Another one:</b> look for notifications in its achievement settings. Leave achievements themselves on.</li></ul>
 <p>Yours comes a little later than theirs: usually within a minute while your guide is open, and within about five minutes when it isn’t. To know at once, leave the emulator’s unlock <b>sound</b> on.</p></details>`;
function matchRetro(){
 const key=make.game.trim()+'|'+make.platform.trim();if(make.retro||retroPick.tried===key||retroPick.matching||!make.game.trim())return;
 retroPick.tried=key;retroPick.matching=true;retroPick.error='';
 api('/build/retro/match?'+new URLSearchParams({title:make.game,platform:make.platform})).then(r=>{if(retroPick.tried!==key||make.retro)return;if(r.console)retroPick.console=String(r.console);if(r.sure)make.retro={id:r.sure.id,name:r.sure.title,count:r.sure.count,console:r.sure.console};else{retroPick.hits=r.games.length?r.games:null;retroPick.none=!r.games.length}}).catch(e=>{retroPick.error=e.message}).finally(()=>{retroPick.matching=false;if(state.page==='make')drawExtra()});
}
function retroSource(){
 if(!guideInfo.retro_key||retroPick.again)return `<div class="make-note"><b>Connect RetroAchievements</b><p>It’s free. You do this once, and it takes a minute.</p>${retroHow(false)}<ol class="quick-steps"><li>${ext('https://retroachievements.org/createaccount.php','Make a free account')} if you don’t have one.</li><li>Open ${ext('https://retroachievements.org/settings','your settings there')}, and under <b>Keys</b>, copy the <b>web API key</b>. It lets your dashboard see what you’ve unlocked.</li><li>Fill in both here.</li></ol><div class="make-row"><div class="form-field"><label for="make-retro-user">Your username there</label><input id="make-retro-user" maxlength="30" autocomplete="off" spellcheck="false" value="${H(guideInfo.retro||'')}"></div><div class="form-field"><label for="make-retro-key">Web API key</label><input id="make-retro-key" type="password" maxlength="64" autocomplete="off" spellcheck="false"></div></div><p class="small muted">Your key stays on this PC and goes only to RetroAchievements. Never type your password for it here.</p><p class="field-error" role="alert">${H(retroPick.error)}</p><button type="button" class="button button-primary" id="make-retro-connect">Connect</button></div>`;
 const g=make.retro;if(!g)setTimeout(matchRetro);
 if(!retroPick.list&&!retroPick.busy&&!retroPick.failed){retroPick.busy=true;api('/build/retro/consoles').then(r=>{retroPick.list=r.consoles}).catch(e=>{retroPick.error=e.message;retroPick.failed=true}).finally(()=>{retroPick.busy=false;if(state.page==='make')drawExtra()})}
 const looking=!g&&(retroPick.matching||retroPick.tried!==make.game.trim()+'|'+make.platform.trim()),hits=!g&&retroPick.hits,self=retroPick.self||!g&&!looking&&!hits;
 return `<div class="make-note ${g?'good':''}">${g?`<b>✓ ${H(g.name)}${g.console?` (${H(g.console)})`:''}: ${fmt(g.count)} ${g.count===1?'achievement':'achievements'} on RetroAchievements</b>`:looking?`<b>Looking for ${H(make.game)} on RetroAchievements…</b>`:hits?.length?'<b>Which one is yours?</b>':`<b>${retroPick.none?`I couldn’t find ${H(make.game)} there by itself`:'Find the game'}</b>${retroPick.none?'<p>Choose the console and try fewer words. If it still isn’t there, nobody has made achievements for it yet. “I tick it myself” works for any game.</p>':''}`}
  ${hits?hits.length?`<ul class="retro-hits">${hits.map((x,n)=>`<li><button type="button" data-make-retro="${n}"><b>${H(x.title)}</b><span>${x.console?H(x.console)+', ':''}${fmt(x.count)} achievements</span></button></li>`).join('')}</ul>`:'<p>Nothing found. Try fewer words, or another console.</p>':''}
  ${looking?'':self?`<div class="make-row"><div class="form-field"><label for="make-retro-console">Console</label><select id="make-retro-console"><option value="">${retroPick.list?'Choose…':'Loading…'}</option>${(retroPick.list||[]).map(c=>`<option value="${c.id}" ${retroPick.console===String(c.id)?'selected':''}>${H(c.name)}</option>`).join('')}</select></div><div class="form-field"><label for="make-retro-q">Game</label><input id="make-retro-q" value="${H(retroPick.q||make.game)}" autocomplete="off"></div></div><button type="button" class="button button-outline" id="make-retro-find">Search</button>`:'<button type="button" class="subtle-link" id="make-retro-self">Not right? Search yourself</button>'}<p class="field-error" role="alert">${H(retroPick.error)}</p>
  <p class="small muted">${guideInfo.retro?`Connected as ${H(guideInfo.retro)}. What you unlock there ticks itself here.`:'<button type="button" class="subtle-link" id="make-retro-again">Add your username</button> to have them tick themselves.'}</p>${retroHow(false)}${retroQuiet()}</div>`;
}
// ------------------------------------------------------------------ which official ones
const styleTakes=()=>officialFrom()==='steam'?({completionist:'<b>Completionist</b> takes every one you can still earn, stats and upgrades included.','main-story':'<b>Main Story Only</b> takes the story ones that fit in a single playthrough. Rival paths and endings are left out.',curated:'<b>Curated</b> takes the best ones that fit in a single playthrough. Rival paths and endings are left out.'}[makeStyle().type]||'Your guide style decides which go in.'):'Your guide style decides which go in.';
function whichOnes(){
 const g=officialGame();
 return `<p class="tick-title">Which official ones go in</p><div class="guide-cards two" role="radiogroup" aria-label="Which official ones go in">${[['','Let my guide style decide',styleTakes()],['1','Create my own','See the whole list and untick the ones you don’t want.']].map(([v,t,d])=>`<label class="guide-card"><input type="radio" name="make-own" value="${v}" ${Boolean(make.own)===Boolean(v)?'checked':''}><b>${t}</b><span>${d}</span></label>`).join('')}</div>
 ${make.own?pickList(g):''}`;
}
const pickCount=l=>`<b>${fmt(l.rows.length-l.left.size)}</b> of ${fmt(l.rows.length)} go in${make.achievements==='blend'?', and your AI adds some of its own':''}.`;
function pickList(g){
 const l=listOf(g);
 if(l.error)return `<p class="field-error" role="alert">${H(l.error)}</p><button type="button" class="button button-outline" id="pick-again">Try again</button>`;
 if(!l.rows){loadOfficial();return '<p class="small muted">Loading the list…</p>'}
 const q=showOnly.toLowerCase();
 return `<div class="pick-box"><div class="pick-head"><p id="pick-count" role="status">${pickCount(l)}</p><div class="make-actions"><button type="button" class="button button-outline" data-pick-all="1">Tick all</button><button type="button" class="button button-outline" data-pick-all="">Untick all</button></div></div>
  <input id="pick-find" type="search" value="${H(showOnly)}" placeholder="Search the list" aria-label="Search the list" autocomplete="off">
  <ul class="pick-list" tabindex="0" aria-label="Official achievements">${l.rows.map(r=>`<li ${q&&!(r.name+' '+(r.description||'')).toLowerCase().includes(q)?'hidden':''}><label class="tick"><input type="checkbox" data-pick="${r.k}" ${l.left.has(r.k)?'':'checked'}><span><b>${H(r.name)}</b>${r.description?`<br>${H(r.description)}`:r.hidden?'<br><i>Hidden on Steam</i>':''}</span></label><small>${r.percent!=null?`${r.percent}% of players`:r.type==='win_condition'?'Beats the game':r.type==='progression'?'Story':r.type==='missable'?'Can be missed':''}</small></li>`).join('')}</ul>
  <p class="small muted">Everything ticked goes in, whatever your guide style says.${officialFrom()==='steam'?' Steam doesn’t mark which ones are from DLC, so untick any that don’t belong.':''} Tick all and Untick all go by what the search shows.</p></div>`;
}
async function loadOfficial(){
 const g=officialGame();if(!g)return;const l=listOf(g);if(l.rows||l.busy)return;l.busy=true;
 try{l.rows=(await api('/guides/official?'+new URLSearchParams({site:officialFrom(),id:g.id}))).rows;l.error=''}catch(e){l.error=e.message}finally{l.busy=false}
 if(state.page==='make')drawExtra();
}
// ------------------------------------------------------------------ 3. the save
const EXP='<i class="fit exp">Experimental</i>';
const ago=at=>{const d=new Date(at),same=d.toDateString()===new Date().toDateString();return same?'today, '+d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'}):d.toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})};
function stepSave(){
 const o=make.upgrade?null:offerFor(make.game,make.platform),key=sameGame(make.game);
 if(o&&make.mapFor!==key){make.mapFor=key;make.map=true;make.save=make.later=make.builder=false}else if(!o&&!mapOffer.busy)make.map=false;
 if(!make.upgrade&&!make.basis&&!o&&!make.save&&!make.later)make.builder=true;
 if(make.save&&guideInfo.here&&!theSave&&!saveFound&&!saveBusy&&!saveRuled)setTimeout(lookForSave);
 const cards=[o?big('save','map',make.map,(make.basis?'Yes, it’s already worked out':'It’s already worked out')+' <i class="fit fit-claude">Recommended</i> '+(make.basis?EXP:''),`Somebody has mapped this game. ${things(o.mapped)} can tick themselves.`):'',
  big('save','builder',make.builder,'Guide builder mode '+(o?'':'<i class="fit fit-claude">Recommended</i> ')+(make.basis?EXP:''),'It listens while you play. You say what happened, from the overlay. Works with games that save by themselves too.'),
  big('save','1',make.save,make.basis?'Read my save '+EXP:'Use the save I have',make.basis?'It ticks itself from what the game saves. For games on this PC.':'Quicker, but your AI has to guess more. Best for a save with clear names in it.'),
  guideInfo.here?big('save','later',make.later,'I haven’t played it yet'+(make.basis?' '+EXP:''),'Make the guide now. Once you play, your dashboard finds the save by itself.'):'',
  make.basis?big('save','',!make.save&&!make.later&&!make.map&&!make.builder,'I’ll tick it myself','You can still turn this on later, from the guide.'):''].filter(Boolean);
 return `${make.upgrade?'':`<div class="guide-cards ${cards.length%3?'two':'three'}" role="radiogroup" aria-label="${make.basis?'Should it tick itself?':'Your save'}">${cards.join('')}</div>`}
 ${make.upgrade&&guideInfo.here?`<div class="make-note"><b>Or let it listen while you play.</b> ${EXP}<p>Guide builder mode finds out what done looks like from what you report. Better for a save that’s hard to read.</p><div class="make-actions"><button type="button" class="button button-outline" data-builder-up="${make.upgrade.id}">Use guide builder mode</button></div></div>`:''} ${make.builder&&!make.upgrade?'<div class="make-note good"><b>How it goes</b><ol class="quick-steps"><li>Start the game, and pick this one in your overlay. It opens the guide builder.</li><li>Play. When you’ve done something you’d want a tick for, save if you can.</li><li>It notices every save and asks what happened. Say what kind of thing it was. How many and which one are extra.</li><li>When it says <b>Ready</b>, press <b>Prepare the pack for my AI</b>.</li></ol></div><p class="small muted"><b>Experimental.</b> It’s new and may have bugs, so check what the guide ticks. It only ever reads your save, and never changes it or the game. Games that run with anti-cheat are ruled out.</p>':''}${make.map&&o?`<div class="make-note good"><b>Nothing to look for.</b><p>Your AI is told what can tick itself, and designs your guide around it. It doesn’t need your save. Once the guide is in your dashboard, press <b>Turn it on</b> there. It shows you a few things your save says are done, and asks if that’s right.</p>${mapNote(o)}</div>`:''}
 ${make.later&&!make.upgrade?'<div class="make-note good"><b>Your dashboard keeps looking.</b><p>Add the finished guide to the game here, and play as usual. When your first save turns up, the guide says so, and you can make it tick itself from then on. If the game is on another PC, this doesn’t work.</p></div>':''}${make.save||make.later||make.map?'<p class="small muted"><b>Experimental.</b> It’s new and may have bugs, so check what it ticks. It only ever reads your save, and never changes it or the game. Games that run with anti-cheat are ruled out.</p>':''}${make.save?`<div class="make-note ${theSave?.usable?'good':''}" id="save-box">${saveBox()}</div>`:''}`;
}
const partFiles=()=>(saveFound||[]).filter(f=>!f.part||savePart==='*'||f.part===savePart);
async function lookForSave(){
 await saveStep({do:'find'},'find');
}
function saveBox(){
 const s=theSave,alert=`<p class="field-error" id="save-error" role="alert">${H(saveError)}</p>`,busy=saveBusy?'disabled':'';
 if(!guideInfo.here)return `<b>Do this on the PC the game is on.</b><p>Your save has to be picked there. Until then, ${noSave()}.</p>`;
 if(saveBusy==='find')return '<b>Looking for your save…</b>';
 if(saveRuled)return `<b>Not for this game</b><p>${H(saveRuled)}${make.upgrade?'':' If it has Steam achievements, choose <b>Steam or RetroAchievements ticks it</b> in the step before this one. Those come from Steam itself, so they’re fine.'}</p><div class="make-actions">${make.upgrade?`<a class="button button-primary" href="/walkthrough/${make.upgrade.id}">Back to the guide</a>`:'<button type="button" class="button button-primary" data-save="hand">I’ll tick it myself</button>'}</div>`;
 const b=(k,l,main)=>`<button type="button" class="button ${main?'button-primary':'button-outline'}" data-save="${k}" ${busy}>${saveBusy===k&&['game','choose','program'].includes(k)?'Look for the Windows window…':saveBusy===k&&['saved','look'].includes(k)?'Looking…':l}</button>`;
 const parts=saveAll?.parts?.length>1?`<p class="tick-title">There’s more than one game in that folder. Which is this guide for?</p><div class="where-tabs" role="radiogroup" aria-label="Which game">${[...saveAll.parts,{id:'*',name:'All of them'}].map(p=>`<label><input type="radio" name="save-part" value="${H(p.id)}" ${savePart===p.id?'checked':''}><span>${H(p.name)}</span></label>`).join('')}</div>`:'';
 if(s&&!saveChoose){
  if(s.needs)return `<b>One more thing: which program is the game?</b><p>${s.files.map(f=>H(f.place)).join('<br>')}</p><p>The guide finds this file from the game’s folder. Choose the game itself, not a shortcut or launcher.</p><div class="make-actions">${b('program','Choose the game',true)}${b('other','Choose another file')}</div>${alert}`;
  const plain=s.files.every(f=>!f.readable);
  if(s.files.every(f=>f.locked)&&!s.usable)return `<b>Found your save, but the game locks it</b>${parts}<ul class="save-files">${s.files.map((f,n)=>`<li><b>${H(f.place)}</b><span>Scrambled by the game, so nothing can read it. No AI can either</span>${cardPick(f,n)}</li>`).join('')}</ul><p>Your guide works fine ticked by hand.${make.upgrade?'':' If the game has Steam achievements, choose <b>Steam or RetroAchievements ticks it</b> in the step before this one, and those tick themselves.'}</p>
  <div class="make-actions">${make.upgrade?`<a class="button button-primary" href="/walkthrough/${make.upgrade.id}">Back to the guide</a>`:b('hand','I’ll tick it myself',true)}${b('other','Choose other files')}</div>${alert}`;
  return `${saveAll?.warning?`<p class="save-warn">${mark('warn')} ${H(saveAll.warning)}</p>`:''}<b>${s.usable?'✓ ':''}${s.played?'Your save, and what it learnt while you played':s.files.length>1?'Found these':'Found your save'}</b>${parts}<ul class="save-files">${s.files.map((f,n)=>`<li><b>${H(f.place)}</b><span>${f.known?`✓ I know this one: ${H(f.known)}`:f.readable?`✓ Can be read: ${fmt(f.count)} ${f.count===1?'thing':'things'} in it`:f.locked?'Scrambled by the game, so nothing can read it':'Binary, without names'}</span>${f.locked?'':`<label class="tick"><input type="checkbox" data-save-send="${n}" ${f.send?'checked':''}><span><b>Give my AI ${s.files.length>1?'this file':'my save'}.</b> ${f.readable&&!f.binary?'It gets a list of what’s in it either way. The file helps when the list isn’t enough.':'It needs the file to work this kind out.'}</span></label>`}${cardPick(f,n)}</li>`).join('')}</ul>${s.files.some(f=>f.send)?'<p class="small muted">A file goes to your AI as it is, with everything in it, such as your player name.</p>':''}${s.files.every(f=>!f.card&&saveFound?.some(x=>x.sure&&x.label===f.place&&!/memory card/.test(x.what)))?'<p class="small">✓ This is where PCGamingWiki says this game keeps its saves.</p>':''}
  ${plain&&!s.played?`<p><b>This kind is hard to read.</b> ${make.upgrade?'It works best if your dashboard learns first, while you play.':'Your AI may manage only part of it. Once your guide is ready, open it, press <b>Options</b> and choose <b>Make it tick itself</b>: your dashboard can learn while you play.'}</p>`:s.usable?'<p>Your AI works out which achievements match. You check them before anything is ticked.</p>':'<p><b>There’s nothing in this your AI could use yet.</b> Tick <b>Give my AI my save</b>, and it can try.</p>'}
  ${make.upgrade&&!s.played&&plain?`<div class="make-actions">${b('watch','Learn while I play first',plain)}</div><p class="small muted">Play as usual, and tick things in the guide by hand. Your dashboard sees what the game writes each time, so your AI can tell what’s what.</p>`:''}
  <div class="make-actions"><button type="button" class="subtle-link" data-save="other">Not right? Choose other files</button></div><details id="save-more" ${saveOpen?'open':''}><summary>Options</summary>${s.files.map(saveFile).join('')}${s.files.length<s.most?b('choose',mark('plus')+' Add another file'):''}${make.upgrade&&!s.played&&!plain?`<div class="make-actions">${b('watch','Learn while I play first')}</div><p class="small muted">For when the names in it don’t say enough. Play, and tick things in the guide by hand. Your dashboard notes what the game writes each time.</p>`:''}${showChanges(s,busy)}</details>${alert}`;
 }
 const cards=!make.upgrade&&!make.basis,files=partFiles(),all=saveAll||{}, // "I haven’t played it yet" is a choice of its own then
  just=all.how==='saved',where=(all.where||[]).map(x=>`<li>${H(x)}</li>`).join('');
 const head=files.length?just?'These changed when you saved':'Tick the files that hold your progress':all.big?'Found your save, but it’s too big':just?'Nothing was written just now':all.own?'I found the game, but no save yet':saveFound?'I couldn’t find it':'Where is your save?';
 const text=files.length?just?'Tick the ones that belong to the game. The likeliest come first.':'The likeliest ones come first.':all.big?`${H(all.big[0])} is ${fmt(Math.round(all.big[1]/1048576))} MB. The dashboard reads files of up to 32 MB.`
  :just?'Save in the game, wait for it to finish, and press it again. Some games only save at a checkpoint or when you quit.':all.own||where?cards?'Have you played it on this PC? If not, choose “I haven’t played it yet”.':'Have you played it on this PC? If not, make the guide now, and your dashboard finds the save once you play.':'Start with the first button. It works for nearly every game.';
 return `<b>${head}</b><p>${text}</p>${where&&!files.length&&!all.big?`<p class="tick-title">PCGamingWiki says it should be in</p><ul class="save-where">${where}</ul>`:''}${parts}
 ${files.length?`<ul class="pick-list save-pick" aria-label="Files that may hold your progress">${files.map(f=>`<li><label class="tick"><input type="checkbox" data-save-take="${f.n}" ${f.pick?'checked':''}><span><b>${H(f.label)}</b><br>${H(f.what)}${f.sure?'. ✓ Where PCGamingWiki says it is':''}</span></label><small>${ago(f.at)}</small></li>`).join('')}</ul><div class="make-actions">${b('use','Use the ticked ones',true)}${s?b('keep','Cancel'):''}</div>`:''}
 ${files.length?'<p class="tick-title">Not in the list?</p>':''}<ul class="save-ways">
  <li>${b('saved','I’ve just saved: find it',!files.length&&(!all.own||cards))}<span>Save in the game, then press this within a few minutes. It looks for what changed.</span></li>
  ${s||make.upgrade&&files.length||cards?'':`<li>${b('later','I haven’t played it yet',!files.length&&all.own&&!just)}<span>Your dashboard looks out for the first save.</span></li>`}
  <li>${b('paste','Paste where it is')}<span>From ${ext('https://www.pcgamingwiki.com/w/index.php?'+new URLSearchParams({search:make.game}),'PCGamingWiki')}, or a folder on this PC.</span></li>
  <li>${b('game','Choose the game')}<span>Pick its program, and its folder is searched.</span></li>
  <li>${b('choose','Choose a file')}<span>If you know which one it is.</span></li></ul>
 ${savePaste?`<div class="save-paste"><label for="save-place">Paste the line under “Save game data location”, or the page’s address</label><textarea id="save-place" rows="2" spellcheck="false" placeholder="%USERPROFILE%\\Documents\\My Games\\…">${H(pasteText)}</textarea><button type="button" class="button button-primary" data-save="look" ${busy}>Look there</button></div>`:''}${alert}
 <details><summary>What does a save look like?</summary><ul class="save-tips"><li><b>When:</b> it changed the last time you played.</li><li><b>Where:</b> in Documents, Saved Games or AppData, or in a folder called Save, Saves or Profiles inside the game’s own.</li><li><b>Name:</b> often save, slot, profile, player or autosave, with a number. It ends in .sav, .save, .dat, .json, .profile or something of the game’s own, or in nothing.</li><li><b>Size:</b> from under 1 KB to a few MB.</li><li><b>Not a save:</b> programs, pictures, logs, and files called config, settings, graphics or input.</li></ul></details>`;
}
function showChanges(s,busy){
 const told=s.lessons.length;
 return `<details id="save-learn" ${told?'open':''}><summary>Show it what changes</summary><p>Do <b>one</b> thing in the game, save, and say here what it was. ${s.files.some(f=>f.binary)&&!s.baseline&&!told?'<b>First</b>, save once without doing anything, and press <b>I did nothing</b>.':''}</p>
  <div class="inline-form"><input id="save-what" maxlength="160" value="${H(learnText)}" placeholder="Finished level 3" aria-label="What did you do?" autocomplete="off"><button type="button" class="button button-primary" data-save="learn" ${busy}>I did this, and saved</button></div><button type="button" class="subtle-link" data-save="nothing" ${busy}>I did nothing, only saved</button>
  ${told?`<ul class="save-lessons">${s.lessons.map(l=>`<li><b>${H(l.what)}</b> ${l.found?l.found>40?`${fmt(l.found)} changes, too many to tell. Do less in between`:`${fmt(l.found)} ${l.found===1?'change':'changes'}`:'nothing stood out'}</li>`).join('')}</ul>`:''}</details>`;
}
function saveFile(f,n){
 return `<section class="save-file"><div class="save-head"><b>${H(f.name)}</b>${theSave.files.length>1?`<button type="button" class="subtle-link" data-save-drop="${n}" aria-label="Take out ${H(f.name)}">Take out</button>`:''}</div><p>${H(f.format[0].toUpperCase()+f.format.slice(1))}${f.hidden?', with its names lightly hidden':''}.</p>
  ${f.newest?`<label class="tick"><input type="checkbox" data-save-newest="${n}" ${f.newest.on?'checked':''}><span>Always use the newest <b>${H(f.newest.name)}</b></span></label>`:''}
  ${f.sections?.length?`<details><summary>Which parts to use (${f.sections.filter(x=>x.on).length} of ${f.sections.length})</summary><div class="share-ticks">${f.sections.map((x,k)=>`<label class="tick"><input type="checkbox" data-save-part="${n}:${k}" ${x.on?'checked':''}><span>${H(x.name)} <small>${fmt(x.count)}</small></span></label>`).join('')}</div></details>`:''}
  ${f.readable?`<details data-save-shows="${n}"><summary>See the list your AI gets</summary><p>Account numbers, your Windows name and where the file is stay out of this list.${f.left?` ${fmt(f.left)} ${f.left===1?'thing was':'things were'} left out, for being private or one too many.`:''}</p><label class="tick"><input type="checkbox" data-save-words="${n}" ${f.words?'':'checked'}><span>Leave out all words, and keep only names, numbers and on or off</span></label><pre tabindex="0">${H(f.preview.slice(0,40000))}${f.preview.length>40000?'\n…':''}</pre></details>`:''}</section>`;
}
const cardPick=(f,n)=>f.card?`<label class="form-field"><span>Which save on this memory card?</span><select data-save-card="${n}">${f.card.saves.map(x=>`<option value="${H(x.name)}" ${x.name===f.card.name?'selected':''}>${H(x.title)}${f.card.saves.filter(y=>y.title===x.title).length>1?` (${H(x.name)})`:''}</option>`).join('')}</select></label>`:'';
async function saveStep(body,busy=''){
 learnText=$('#save-what')?.value??learnText;saveOpen=Boolean($('#save-more')?.open);const shows=[...document.querySelectorAll('[data-save-shows][open]')].map(x=>x.dataset.saveShows);saveError='';saveBusy=busy;
 const paint=()=>{const b=$('#save-box');if(!b)return;const ticks=new Map([...b.querySelectorAll('[data-save-take]')].map(x=>[x.dataset.saveTake,x.checked]));b.className='make-note '+(theSave?.usable?'good':'');b.innerHTML=saveBox();if(!['find','game','part','saved','paste'].includes(body.do))b.querySelectorAll('[data-save-take]').forEach(x=>{if(ticks.has(x.dataset.saveTake))x.checked=ticks.get(x.dataset.saveTake)});for(const n of shows){const d=b.querySelector(`[data-save-shows="${n}"]`);if(d)d.open=true}};if(busy)paint();
 let then=null;
 try{const r=await api('/guides/save',{method:'POST',body:JSON.stringify({token:theSave?.token||'',game:make.game,scope:make.scope,dlc:scopeNames(),appid:make.steam?.appid||'',...body})});
  if(r.ruled){saveRuled=r.ruled;theSave=null}
  else if(r.found){saveAll=r;saveFound=r.found;savePaste=false;savePart=r.parts.length>1?make.scope==='with'?'*':r.part:'';theSave=null;saveChoose=false;const ns=partFiles().filter(f=>f.pick).map(f=>f.n);if(ns.length)then={do:'use',ns:ns.slice(0,6)}}
  else if(r.waiting&&body.item||r.watching){saveBusy='';make.upgrade=make.basis=null;forgetSave();make.step=1;toast(r.waiting?'Your dashboard looks out for your first save':'Learning. Play as usual, and tick things off in the guide');location.href='/walkthrough/'+body.item;return}
  else if(r.token){if(body.do==='learn'){learnText='';toast(body.nothing?'Got it. What changed just now is ignored from here on':'Got it')}theSave=r;saveChoose=false}
 }catch(e){saveError=e.message}
 saveBusy='';if(then)return saveStep(then,'find');paint();if($('#save-box')&&(!document.activeElement||document.activeElement===document.body))(body.do==='learn'?$('#save-what'):$('#save-box button'))?.focus();
}
// ------------------------------------------------------------------ 4. the AI
function stepAi(){
 const s=makeStyle(),app=makeWhere()==='app',off=app&&!guideInfo.ai||makeJob?.state==='working';
 return `${make.upgrade?'':`${make.basis?`<h3>Style</h3><label class="tick"><input type="checkbox" name="restyle" ${make.restyle?'checked':''}><span><b>Give it another style.</b> Otherwise it keeps the kind and the voice it has.</span></label>`:''}<div id="make-style" ${make.basis&&!make.restyle?'hidden':''}>${make.basis?'':'<h3>Style</h3>'}<p class="tick-title">What goes in</p>${guideCards('type',guideInfo.types,s.type)}<p class="tick-title">How it sounds</p>${voicePick('voice',guideInfo.voices,s.voice)}<p class="small muted">To change your usual style, go to <button type="button" class="subtle-link" data-to="settings" data-at="guides">Settings → Guides</button>.</p></div>
  <label class="tick"><input type="checkbox" name="controller" ${make.controller?'checked':''}><span><b>Controller build.</b> Lets you tick things off with a gamepad in the overlay.</span></label>${make.own&&officialFrom()&&make.achievements!=='blend'?'':`<label class="tick"><input type="checkbox" name="online" ${make.online?'checked':''}><span><b>Include online achievements.</b> Co-op, multiplayer and anything else that needs other players.</span></label>`}${make.upgrade?'':`<label class="tick"><input type="checkbox" name="box" ${make.box?'checked':''}><span><b>Keep what’s left out in a box.</b> ${EXP} What the guide doesn’t use comes along out of sight, so <b>Make my own version</b> can add it later. Takes your AI longer.</span></label>`}`}
  <h3>Your AI</h3>${guideInfo.can_open?`<div class="where-tabs" role="radiogroup" aria-label="Where your AI is">${[['web','On the web'],['app','App on this PC']].map(([k,l])=>`<label><input type="radio" name="where" value="${k}" ${makeWhere()===k?'checked':''}><span>${l}</span></label>`).join('')}</div>`:''}
  ${app?makeApp():`<div class="ai-list" role="radiogroup" aria-label="Which AI">${guideInfo.ais.map(a=>`<label class="guide-card ai-card"><input type="radio" name="ai" value="${a.id}" ${makeKind()===a.id?'checked':''}><b>${H(a.name)} <i class="fit fit-${a.id}">${H(a.fit)}</i></b><span>${H(a.text)}</span></label>`).join('')}</div><p class="small muted">Based on each company’s help pages in December 2026, not on a finished guide from each.</p>`}
  ${makeKind()==='other'?`<label class="tick"><input type="checkbox" name="separate" ${make.separate?'checked':''}><span>My AI can’t open ZIP files</span></label>`:''}
  <h3>Go</h3><p>${app?'Your AI opens':makeUrl()?'Your AI opens in a new tab':'You get the steps'}, and you give it the ZIP and the message. Or take them yourself.</p>
  <div class="make-actions wiz-next"><button class="button button-primary" type="submit" ${off?'disabled':''}>${app?`Open ${H(guideInfo.ai?.name||'my AI')}`:makeUrl()?`Open ${H(makeAi().name)}`:'Show me the steps'}</button><button type="button" class="button button-outline" id="make-zip">↓ Download the ZIP</button><button type="button" class="button button-outline" id="make-copy">Copy the message</button>${favourButton()}${makeSteps().length>1?'<button type="button" class="button button-outline" data-wiz="back">Back</button>':''}</div>
  <p class="small muted">This uses up part of your own AI plan, and bigger games use more. AI makes mistakes, so check anything that looks odd.</p>
  <div class="field-error" role="alert"></div><div id="make-status" aria-live="polite">${makeStatus()}</div>
  <div id="make-after" ${make.sent||makeJob&&makeJob.state!=='idle'?'':'hidden'}><h3>When it’s finished</h3><p>Save the file your AI gives you, or press <b>Copy</b> if it’s a page of code. Then add it here.${make.upgrade?' If your AI gives you only a map, open your guide and press <b>Options → Something ticked wrong → Show older ones</b>. Under <b>Most of it is wrong?</b> you can paste it.':''}</p><div class="make-actions"><button type="button" class="button button-primary" id="make-add">Add the finished guide</button></div></div>`;
}
// ------------------------------------------------------------------ events
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;if(hit('[data-basis-back]')){readMake();const from=make.basis?.from||'';make.basis=null;return remakeFrom(from.startsWith('item:')?{item:from.slice(5)}:{ready:from.slice(6)},true)}if(!hit('#make-form')&&!hit('#make-fresh'))return;
 if(hit('[data-make-ready]')){readMake();findGuide(make.game);return}
 if(hit('#make-add')){readMake();const id=make.upgrade?.id||+(make.basis?.from.match(/^item:(\d+)/)?.[1]||0)||ownedGame(make.game)?.id;return id?addGuideFor(id):addGuideFor('')}
 if(hit('#make-fresh')){make.upgrade=make.basis=null;make.step=1;make.sent=false;forgetGame(make.game);render();return}
 if(b=hit('[data-wiz]')){const to=b.dataset.wiz;readMake();if(makeSteps()[make.step-1]==='game')fillPlatform();if(to==='back')goStep(make.step-1);else if(to==='next'){const no=stepProblem(makeSteps()[make.step-1]);if(no){$('#wiz-error').textContent=no;return}if(makeSteps()[make.step-1]==='save'&&make.builder&&!make.upgrade){busyButton(b,async()=>{try{await openBuilder()}catch(e){const x=$('#wiz-error');if(x)x.textContent=e.message}});return}if(makeSteps()[make.step-1]==='save'&&guideInfo.here&&!make.upgrade){busyButton(b,async()=>{const r=await api('/guides/save',{method:'POST',body:JSON.stringify({do:make.later?'wait':'unwait',game:make.game,scope:make.scope,dlc:scopeNames(),appid:make.steam?.appid||''})}).catch(()=>null);make.waits=Boolean(make.later&&r&&!r.ruled);if(r?.ruled){saveRuled=r.ruled;make.save=true;make.later=false;render();return}goStep(make.step+1)});return}goStep(make.step+1)}else goStep(+to);return}
 if(hit('#make-zip')||hit('#make-copy')){make.sent=true;$('#make-after').hidden=false}
 if(b=hit('[data-make-retro]')){const x=retroPick.hits[+b.dataset.makeRetro];make.retro={id:x.id,name:x.title,count:x.count,console:x.console||retroPick.list?.find(c=>String(c.id)===retroPick.console)?.name||''};retroPick.hits=null;retroPick.self=false;drawExtra();return}
 if(hit('#make-retro-self')){retroPick.self=true;drawExtra();$('#make-retro-console')?.focus();return}
 if(hit('#make-retro-again')){retroPick.again=true;retroPick.error='';drawExtra();$('#make-retro-user')?.focus();return}
 if(b=hit('#make-retro-connect')){const user=$('#make-retro-user').value.trim(),key=$('#make-retro-key').value.trim();retroPick.error='';if(!user){retroPick.error='Fill in your username there, so your unlocks can be found.';drawExtra();return}
  busyButton(b,async()=>{try{const r=await api('/build/retro/key',{method:'POST',body:JSON.stringify({key,user})});guideInfo.retro_key=true;guideInfo.retro=r.retro_name;retroPick.again=false;retroPick.failed=false;if(ownInfo){ownInfo.retro=true;ownInfo.retro_name=r.retro_name}toast('RetroAchievements connected')}catch(err){retroPick.error=err.message}drawExtra()});return}
 if(b=hit('#make-retro-find')){retroPick.console=$('#make-retro-console').value;retroPick.q=$('#make-retro-q').value;retroPick.error='';if(!retroPick.console||!retroPick.q.trim()){retroPick.error='Choose the console and type the game’s name.';drawExtra();return}
  busyButton(b,async()=>{try{make.retro=null;retroPick.none=false;retroPick.self=true;retroPick.hits=(await api('/build/retro/games?'+new URLSearchParams({console:retroPick.console,q:retroPick.q}))).games}catch(err){retroPick.error=err.message}drawExtra()});return}
 if(hit('#pick-again')){listOf(officialGame()).error='';drawExtra();return}
 if(b=hit('[data-pick-all]')){const l=listOf(officialGame());for(const x of document.querySelectorAll('.pick-list li:not([hidden]) [data-pick]')){x.checked=Boolean(b.dataset.pickAll);x.checked?l.left.delete(x.dataset.pick):l.left.add(x.dataset.pick)}$('#pick-count').innerHTML=pickCount(l);return}
 if(b=hit('[data-save-drop]')){saveStep({do:'drop',n:+b.dataset.saveDrop});return}
 if(b=hit('[data-save]')){const k=b.dataset.save;if(k==='other'||k==='keep'){saveChoose=k==='other';saveError='';$('#save-box').innerHTML=saveBox()}else if(k==='hand'){if(!make.basis&&!make.upgrade){forgetSave();setTick('hand');return}make.later=false;$('[name=save][value=""]').checked=true;readMake();render()}else if(k==='paste'){pasteText=$('#save-place')?.value||pasteText;savePaste=!savePaste;$('#save-box').innerHTML=saveBox();$('#save-place')?.focus()}else if(k==='look'){pasteText=$('#save-place').value;saveStep({do:'paste',text:pasteText},'look')}else if(k==='later'){if(make.upgrade)saveStep({do:'wait',item:make.upgrade.id},'later');else{make.save=false;make.later=true;$('[name=save][value=later]').checked=true;render()}}else if(k==='watch')saveStep({do:'watch',item:make.upgrade.id},'watch');else if(k==='use')saveStep({do:'use',ns:[...document.querySelectorAll('[data-save-take]:checked')].map(x=>+x.dataset.saveTake)},'use');else if(k==='nothing')saveStep({do:'learn',nothing:true},'learn');else if(k==='learn')saveStep({do:'learn',what:$('#save-what').value},'learn');else saveStep({do:k},k)}
});
document.addEventListener('change',e=>{
 const t=e.target;if(!t.closest?.('#make-form'))return;
 if(t.name==='scope'||t.name==='save'){readMake();if(t.name==='scope')forgetSave();render();return}
 if(t.name==='restyle'){make.restyle=t.checked;$('#make-style').hidden=!t.checked;return}
 if(t.name==='platform'){make.platform=t.value;make.platformMine=Boolean(t.value.trim());make.retro=null;Object.assign(retroPick,{hits:null,tried:'',self:false,none:false,console:''});return}
 if(t.name==='dlc'){make.dlc=t.value;forgetSave();return}
 if(t.name==='save-part'){savePart=t.value;const ns=partFiles().filter(f=>f.pick).map(f=>f.n).slice(0,6);if(theSave&&!saveChoose&&ns.length)saveStep({do:'use',ns},'find');else $('#save-box').innerHTML=saveBox();return}
 if(t.name==='tickway'){readMake();setTick(t.value);$('[name=tickway]:checked')?.focus();return}
 if(t.name==='mixown'||t.name==='mixsteam'){const n=t.name;readMake();setTick(tickWay(),t.checked);$(`[name=${n}]`)?.focus();return}
 if(t.name==='make-site'){make.site=t.value;if(make.achievements!=='blend'){make.achievements=t.value;const h=$('#make-form [name=achievements]');if(h)h.value=t.value}drawExtra();if(make.site==='steam'&&!make.steam)findSteamGame()}
 else if(t.name==='make-own'){readMake();make.own=Boolean(t.value);render()}
 else if(t.id==='make-retro-console')retroPick.console=t.value;
 else if(t.id==='make-retro-q')retroPick.q=t.value;
 else if(t.dataset.pick){const l=listOf(officialGame());t.checked?l.left.delete(t.dataset.pick):l.left.add(t.dataset.pick);$('#pick-count').innerHTML=pickCount(l)}
 else if(t.dataset.saveCard)saveStep({do:'card',n:+t.dataset.saveCard,save:t.value});
 else if(t.dataset.saveNewest)saveStep({do:'options',n:+t.dataset.saveNewest,newest:t.checked});
 else if(t.dataset.saveSend)saveStep({do:'options',n:+t.dataset.saveSend,send:t.checked});
 else if(t.dataset.saveWords)saveStep({do:'options',n:+t.dataset.saveWords,words:!t.checked});
 else if(t.dataset.savePart){const [n,k]=t.dataset.savePart.split(':').map(Number),all=theSave.files[n].sections;all[k].on=t.checked;saveStep({do:'options',n,skip:all.filter(y=>!y.on).map(y=>y.name)})}
});
document.addEventListener('input',e=>{if(e.target.id==='make-game'){make.game=e.target.value;const r=$('#make-ready');if(r)r.innerHTML=readyLine();if(platformOf(make.game))fillPlatform();return}if(e.target.id==='make-platform'){make.platformMine=Boolean(e.target.value.trim());make.platform=e.target.value;return}if(e.target.id!=='pick-find')return;showOnly=e.target.value;const q=showOnly.trim().toLowerCase();for(const li of document.querySelectorAll('.pick-list li'))li.hidden=Boolean(q)&&!li.textContent.toLowerCase().includes(q)});
// Enter in one of these boxes means the button next to it, not the whole form.
document.addEventListener('keydown',e=>{if(e.key!=='Enter'||e.isComposing)return;const go={'make-retro-q':'#make-retro-find','make-retro-key':'#make-retro-connect','make-retro-user':'#make-retro-connect','save-what':'[data-save="learn"]','pick-find':'','make-game':'[data-wiz=next]','make-platform':'[data-wiz=next]','make-dlc':'[data-wiz=next]'}[e.target.id];if(go===undefined)return;e.preventDefault();if(go)$(go)?.click()});
