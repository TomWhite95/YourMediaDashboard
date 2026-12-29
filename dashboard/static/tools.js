/* Your Media Dashboard: import from CSV or Excel, choose a guide style, and the Make a guide page. */
'use strict';

// ------------------------------------------------------------------ sample data
function takeItems(r){state.known=r.known||{};state.items=r.items.filter(i=>Boolean(names[i.type]));state.samples=r.samples||[];state.fromSteam=new Set(r.steam||[])}
function sampleBanner(type=''){
 if(!state.items.some(i=>state.samples?.includes(i.id)&&(!type||i.type===type)))return '';
 return `<div class="sample-banner" role="note"><div><b>You’re looking at sample data.</b><span>Have a look around, open a guide, tick something off. Anything you add yourself stays when you remove it.</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-samples="remove">Ready to start? Remove the sample data</button><button type="button" class="subtle-link" data-samples="keep">Keep it</button></div></div>`;
}
async function changeSamples(action){
 if(action==='remove'&&!confirm(`Remove the sample entries, with their guides, scores and anything you changed in them? Everything you added yourself stays.`))return;
 await api('/samples',{method:'POST',body:JSON.stringify({action})});await reloadItems();state.friends=null;state.achievements=null;
 if(action==='remove')navigate('home');else render();
 loadFriends();loadAchievements();toast({remove:'All clear. It’s yours now',keep:'Kept as your own entries',add:'Sample data added'}[action]);
}

// ------------------------------------------------------------------ guide styles
let guideInfo=null,aiApps=null,make={game:'',platform:'',controller:false,automatic:false,separate:false,type:'',voice:'',ai:'',where:'',online:false,achievements:'custom',steam:null,store:'',dlc:'',site:'steam',own:false,save:false,step:1,scope:'base',upgrade:null,learnt:false,later:false,pickAi:false,sent:false,styleOpen:false,handOpen:false},makeJob=null,makeTimer=0;
async function loadGuideInfo(){try{guideInfo=await api('/guides')}catch(e){guideInfo={error:e.message}}if(['make','settings','ask-ai'].includes(state.page))render()}
const guideCards=(group,list,picked)=>`<div class="guide-cards" role="radiogroup">${list.map(o=>`<label class="guide-card"><input type="radio" name="${group}" value="${o.id}" ${o.id===picked?'checked':''}><b>${H(o.name)}</b><span>${H(o.text)}</span></label>`).join('')}</div>`;
const guideName=(list,id)=>list.find(o=>o.id===id)?.name||'';
function guideSettings(){
 if(!guideInfo){loadGuideInfo();return '<p class="small muted">Loading…</p>'}
 if(guideInfo.error)return `<p class="field-error">${H(guideInfo.error)}</p>`;
 const c=state.profile.guide||guideInfo.choice;
 return `<form id="guide-form"><p>Used for every guide you make from now on. Finished guides stay as they are.</p><p class="tick-title">What goes in</p>${guideCards('type',guideInfo.types,c.type)}<p class="tick-title">How it sounds</p>${voicePick('voice',guideInfo.voices,c.voice)}<div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save guide style</button> <button type="button" class="button button-outline" data-to="guides">Make a guide</button></form>`;
}

// ------------------------------------------------------------------ make a guide
const makeStyle=()=>{const c=state.profile.guide||guideInfo.choice;return {type:make.type||c.type,voice:make.voice||c.voice}};
const ownedGame=title=>state.items.find(i=>i.type==='games'&&i.title.trim().toLowerCase()===String(title).trim().toLowerCase());
const makeWhere=()=>guideInfo.can_open?(make.where||guideInfo.where):'web';
const makeKind=()=>makeWhere()==='app'?(guideInfo.ai?.kind||'other'):(make.ai||guideInfo.kind);
const makeAi=()=>guideInfo.ais.find(a=>a.id===makeKind());
const makeUrl=()=>makeWhere()==='web'?makeAi().url:'';
const looseFiles=()=>!makeAi().zip||makeKind()==='other'&&make.separate;
function readyMade(full=false){
 const tip='<b>Tip:</b> changing an existing guide is much easier than building one from scratch. Give your AI the <b>-tracker.html</b> file and say what you want different.';
 return full?`<h2>Ready-made guides</h2><p>Someone may have made it already. No AI needed: find it, press <b>Add it</b>, and play.</p><button type="button" class="button button-outline" data-find-guide>Search ready-made guides</button><p>${tip}</p>`
  :`<p class="small ready-made"><button type="button" class="button button-outline" data-find-guide>Search ready-made guides</button><br>Guides other people have shared. ${tip}</p>`;
}
const episodeGuide=i=>`<p class="small ready-made"><button type="button" class="button button-outline" data-make-episodes="${i?.id||0}">${i?.walkthrough_file?'Make a new episode guide':'Make an episode guide'}</button><br>Lists every episode, with its date and a short description, and marks your progress as you tick them off. What you’ve typed here stays.</p>`;
function makeApp(){
 const ai=guideInfo.ai,open=!ai||make.changing,kind=ai&&makeAi();
 return `${ai?`<div class="make-ai"><span>Opens <b>${H(ai.name)}</b>${kind&&kind.id!=='other'?` <i class="fit fit-${kind.id}">${H(kind.fit)}</i><br><small>${H(kind.text)}</small>`:''}</span>${make.changing?'':'<button type="button" class="button button-outline" id="ai-change">Change</button>'}</div>`:'<p>Choose the AI app on this PC that you want to use. You only do this once.</p>'}
 ${open?`<div class="ai-list">${aiApps===null?'<p class="small muted">Looking for AI apps on this PC…</p>':aiApps.map(a=>`<button type="button" class="ai-app ${ai?.id===a.id?'selected':''}" data-ai="${H(a.id)}"><b>${H(a.name)}</b>${a.note?`<span>${H(a.note)}</span>`:''}</button>`).join('')}<button type="button" class="ai-app" id="ai-program"><b>Choose a program…</b><span>Pick your AI’s .exe file</span></button></div>`:''}
 ${ai&&makeKind()!=='claude'?`<details class="automatic" ${make.automatic?'open':''}><summary>Paste and send for me</summary><label class="tick"><input type="checkbox" name="automatic" ${make.automatic?'checked':''}><span>Press the keys for me, including Enter</span></label><p class="small muted">Off unless you tick it. Some AI companies don’t allow automated use of a personal account, and it’s your account at risk, so check their terms. Antivirus software may also object.</p></details>`:''}`;
}
function makeStatus(){
 const j=makeJob;if(!j||j.state==='idle')return '';
 const clip=guideInfo.can_open,name=H(j.app||makeAi().name),thing=looseFiles()?'files':'ZIP';
 if(j.state==='working')return `<div class="make-note"><b>${H(j.step)}…</b>${make.automatic?'<p>Leave the mouse and keyboard alone for a few seconds.</p>':''}</div>`;
 if(j.state==='done')return `<div class="make-note good"><b>Over to your AI.</b><p>${H(j.text)}</p></div>`;
 const add=clip?`Click in the message box and press <b>Ctrl + V</b>. The guide builder is on your clipboard. <button type="button" class="subtle-link" data-clip="files">Copy it again</button>`:looseFiles()?'Download the ZIP, unzip it, and attach all the files to a new chat.':'Download the ZIP and attach it to a new chat.';
 const steps=[...(j.state==='web'&&!makeUrl()?['Open your AI and start a new chat.']:[]),add,...(j.prefilled?[]:[`<button type="button" class="button button-outline" id="make-copy-2">Copy the message</button> and paste it into the same box.`]),`Wait until the ${thing} ${looseFiles()?'have':'has'} finished uploading, then press <b>Enter</b>.`];
 return `<div class="make-note good"><b>${j.state==='manual'?H(j.text):j.state==='web'&&!makeUrl()?'Three quick steps':`${name} is opening. ${j.prefilled?'Two':'Three'} quick steps:`}</b><ol class="quick-steps">${steps.map(x=>`<li>${x}</li>`).join('')}</ol></div>`;
}
function readMake(){const f=$('#make-form');if(!f)return make;for(const k of ['game','platform','dlc','achievements','store','scope'])if(f[k])make[k]=f[k].value;if(f.save){make.map=f.save.length?f.save.value==='map':false;make.save=f.save.length?f.save.value==='1':f.save.checked;make.later=f.save.length?f.save.value==='later':false}for(const [k,q] of [['styleOpen','.wiz-style'],['handOpen','.wiz-hand']])if($(q))make[k]=$(q).open;for(const k of ['controller','automatic','separate','online','box'])if(f[k])make[k]=f[k].checked;return make}
const makeBody=()=>JSON.stringify({...make,...makeStyle(),...makeChoice(),steam:null,store:'',ai:makeKind(),automatic:make.automatic,separate:looseFiles()});
const loadAiAppsIfNeeded=()=>{if(guideInfo?.can_open&&makeWhere()==='app'&&(!guideInfo.ai||make.changing))loadAiApps()};
async function loadAiApps(){if(aiApps!==null||!guideInfo?.can_open)return;try{aiApps=(await api('/guides/apps')).apps}catch{aiApps=[]}if(['make','ask-ai'].includes(state.page)){readMake();render()}}
function watchJob(){clearTimeout(makeTimer);makeTimer=setTimeout(async()=>{try{makeJob=await api('/guides/job')}catch{return watchJob()}
 const box=$('#make-status');if(box)box.innerHTML=makeStatus();if(makeJob.state==='working')watchJob();else{const b=$('#make-form [type=submit]');if(b)b.disabled=false}},600)}
function makeFor(id){const i=state.items.find(x=>x.id===id);if(i)Object.assign(make,{game:i.title,platform:i.attrs.platform||'',steam:null,store:'',dlc:'',scope:'base',step:1,upgrade:null,sent:false,later:false,platformMine:false});forgetGame(i.title);if(officialFrom()==='steam')setTimeout(findSteamGame);makeJob=makeJob?.state==='working'?makeJob:null;navigate('make')}

// ------------------------------------------------------------------ import
let importError='',imp=null,impTimer=0,impRun=0,impLast;
const LIBRARY=()=>Object.entries(names);
async function loadLastImport(){try{impLast=(await api('/import/last')).last}catch{impLast=null}if(state.page==='import')render()}
function importPage(){
 const top=heading('Import a list','Bring in games, books, movies and shows from a CSV, Excel, JSON or ZIP file.','✦ — SPREADSHEET TO SHELF —');
 if(impLast===undefined){impLast=null;loadLastImport()}
 if(!imp)return `${top}<label class="panel drop-zone" id="drop-zone" for="import-file"><b>Choose a file, or drop it here</b><span>.xlsx, .csv, .json or a .zip of them, up to 25 MB</span><input id="import-file" class="visually-hidden" type="file" accept=".csv,.tsv,.txt,.xlsx,.xlsm,.json,.zip"></label><p class="field-error" id="import-error" role="alert">${H(importError)}</p>
  <section class="panel make-part"><h2>What works</h2><p>Your own spreadsheet, in any layout with one entry per row. Exports from Goodreads, StoryGraph, Letterboxd, IMDb, Trakt, Backloggd, HowLongToBeat and similar sites. A ZIP can stay zipped: every list inside is read, and the same title in two of them becomes one entry. Columns are matched for you, and you see everything before it is saved.</p></section>
  ${impLast?`<section class="panel make-part"><h2>Last import</h2><p><b>${H(impLast.file)}</b>, ${H(labelDate(impLast.at.slice(0,10)))}: ${fmt(impLast.added)} added${impLast.filled?`, ${fmt(impLast.filled)} filled in`:''}.</p><button type="button" class="button button-outline" id="import-undo">Undo this import</button><p class="small muted">Entries you have edited since then stay.</p></section>`:''}`;
 return `${top}<div class="import-bar"><b>${H(imp.file)}</b><button type="button" class="button button-outline" id="import-close">Choose another file</button></div>${imp.left_out?.length?`<p class="small muted">Not a list, so left alone: ${H(imp.left_out.slice(0,6).join(', '))}${imp.left_out.length>6?` and ${fmt(imp.left_out.length-6)} more`:''}.</p>`:''}${imp.sheets.map(importSheet).join('')}<section class="panel make-part" id="import-result">${importResult()}</section>`;
}
function importSheet(s,i){
 const typed=s.columns.some(c=>c.field==='type'),has=f=>s.columns.some(c=>c.field===f),option=(v,l,on)=>`<option value="${v}" ${on?'selected':''}>${H(l)}</option>`;
 const scale=s.scale||imp.preview?.sheets.find(x=>x.index===i)?.scale;
 return `<section class="panel make-part import-sheet"><div class="import-head"><label class="tick"><input type="checkbox" data-sheet-on="${i}" ${s.include?'checked':''}><span><b>${H(s.name)}</b> ${fmt(s.rows)} ${s.rows===1?'row':'rows'}${s.truncated?' (only the first 20,000 are read)':''}</span></label>
  ${s.include?`<label class="import-type">${typed?'If a row doesn’t say':'These are'} <select data-sheet-type="${i}" aria-label="Library">${option('',typed?'Skip it':'Choose…',!s.type)}${LIBRARY().map(([k,v])=>option(k,v,s.type===k)).join('')}</select></label>`:''}</div>
  ${!s.include?'':`<div class="import-columns">${s.columns.map((c,n)=>`<div class="import-column ${c.field?'':'unused'}"><div><b>${H(c.name)}</b><span>${H(c.sample.join(' · ')||'Empty')}</span></div><select data-column="${i}:${n}" aria-label="What ${H(c.name)} holds">${option('','Leave out',!c.field)}${Object.entries(imp.fields).map(([k,v])=>option(k,v,c.field===k)).join('')}${option('to_notes','Add to notes',c.field==='to_notes')}</select></div>`).join('')}</div>
  ${has('rating')&&scale?`<label class="import-type">Ratings are out of <select data-sheet-scale="${i}">${[5,10,100].map(n=>option(n,n,n===scale)).join('')}</select></label>`:''}`}</section>`;
}
function importResult(){
 if(imp.error)return `<h2>Before you import</h2><p class="field-error" role="alert">${H(imp.error)}</p>`;
 const p=imp.preview;if(!p)return '<p class="small muted">Working it out…</p>';
 const total=p.new+p.fill,k=p.skipped,why=[[k.existing-(imp.fill?p.fill:0),'already in your collection'],[k.duplicate-k.joined,'repeated in the file'],[k.no_title,'without a title'],[k.no_type,'where the library is unclear'],[k.library_off,'for libraries you have switched off']].filter(x=>x[0]>0);
 const dates=imp.sheets.some(s=>s.include&&s.columns.some(c=>['completed_date','start_date'].includes(c.field))),parts=Object.entries(p.counts).filter(x=>x[1]).map(([t,n])=>`${fmt(n)} ${n===1?singular[t]:allNames[t].toLowerCase()}`);
 return `<h2>${parts.length?`Ready to add ${H(parts.join(', '))}`:'Nothing new to add'}</h2>${why.length?`<p>Left out: ${why.map(([n,t])=>`${fmt(n)} ${t}`).join(', ')}.</p>`:''}${k.joined?`<p>${k.joined===1?'1 title was in two lists, and has':`${fmt(k.joined)} titles were in more than one list, and have`} been joined.</p>`:''}
 ${k.existing?`<label class="tick"><input type="checkbox" id="import-fill" ${imp.fill?'checked':''}><span>Fill in gaps on entries I already have${imp.fill?` (${fmt(p.fill)})`:''}. Nothing you wrote is replaced.</span></label>`:''}
 ${dates?`<label class="import-type">Read 03/04/2025 as <select id="import-dates"><option value="1" ${imp.dayFirst?'selected':''}>3 April</option><option value="" ${imp.dayFirst?'':'selected'}>March 4</option></select></label>`:''}
 ${p.examples.length?`<div class="import-table"><table><thead><tr><th>Title</th><th>Status</th><th>Finished</th><th>Rating</th><th>By</th><th>Hours / pages</th></tr></thead><tbody>${p.examples.slice(0,imp.more?60:8).map(e=>`<tr><td><b>${H(e.title)}</b><span>${H(singular[e.type]||e.type)}</span></td><td>${H(e.attrs.status||'')}</td><td>${H(e.attrs.completed_date?labelDate(e.attrs.completed_date):'')}</td><td>${H(e.attrs.rating||'')}</td><td>${H(e.attrs.creator||'')}</td><td>${H(e.attrs.length||'')}</td></tr>`).join('')}</tbody></table></div>${!imp.more&&p.examples.length>8?'<button type="button" class="subtle-link" id="import-more">Show more</button>':''}`:''}
 ${p.problem_count?`<details><summary>${fmt(p.problem_count)} ${p.problem_count===1?'value':'values'} to check</summary><ul class="import-problems">${p.problems.map(x=>`<li>${H(x)}</li>`).join('')}</ul></details>`:''}
 <div class="make-actions"><button type="button" class="button button-primary" id="import-save" ${total?'':'disabled'}>${p.new?`Add ${fmt(p.new)} ${p.new===1?'entry':'entries'}`:p.fill?`Fill in ${fmt(p.fill)}`:'Add'}</button></div><p class="small muted">You can undo the whole import afterwards.</p>`;
}
const importBody=()=>JSON.stringify({token:imp.token,fill:imp.fill,day_first:imp.dayFirst,sheets:imp.sheets.map(s=>({include:s.include,type:s.type,scale:s.scale||null,columns:s.columns.map(c=>c.field)}))});
function refreshImport(wait=0){
 clearTimeout(impTimer);const run=++impRun;
 impTimer=setTimeout(async()=>{
  const unclear=imp.sheets.find(s=>s.include&&!s.type&&!s.columns.some(c=>c.field==='type'));imp.error='';
  if(!imp.sheets.some(s=>s.include))imp.error='Tick at least one sheet.';else if(unclear)imp.error=`Choose what “${unclear.name}” holds: games, books, movies or shows.`;
  else try{const r=await api('/import/preview',{method:'POST',body:importBody()});if(run!==impRun)return;imp.preview=r}catch(e){if(run!==impRun)return;imp.error=e.message}
  if(state.page==='import'&&imp)render()},wait);
}
async function openImport(file){
 importError='';const slot=$('#import-error');if(slot)slot.textContent='';if(!file)return;
 const zone=$('#drop-zone b');if(zone)zone.textContent='Reading '+file.name+'…';
 try{const r=await api('/import/open',{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream','X-File-Name':encodeURIComponent(file.name)}});
  imp={...r,fill:false,more:false,preview:null,dayFirst:!/^en-US/i.test(navigator.language||''),sheets:r.sheets.map(s=>({...s,include:r.sheets.length===1||s.on&&(Boolean(s.type)||s.columns.some(c=>c.field==='type'))}))};render();refreshImport();
 }catch(e){importError=e.message;render()}
}
async function reloadItems(){takeItems(await api('/items'));impLast=undefined}

// ------------------------------------------------------------------ events
function toolsClick(e){
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-samples]')){busyButton(b,()=>changeSamples(b.dataset.samples));return true}
 if(b=hit('[data-make-guide]')){addWalkthrough(Number(b.dataset.makeGuide));return true}
 if(hit('#ai-change')){readMake();make.changing=true;render();loadAiApps();return true}
 if(b=hit('[data-ai]')){busyButton(b,async()=>{guideInfo.ai=(await api('/guides/app',{method:'POST',body:JSON.stringify({id:b.dataset.ai})})).ai;readMake();make.changing=false;render()});return true}
 if(b=hit('#ai-program')){busyButton(b,async()=>{toast('Choose your AI in the Windows window that just opened');const r=await api('/guides/program',{method:'POST',body:'{}'});if(r.ai){guideInfo.ai=r.ai;readMake();make.changing=false;render()}});return true}
 if(b=hit('[data-clip]')){busyButton(b,async()=>{await api('/guides/clipboard',{method:'POST',body:JSON.stringify({what:b.dataset.clip})});toast(b.dataset.clip==='files'?'Guide builder copied. Paste it in your AI.':'Message copied')});return true}
 if(hit('#make-zip')){readMake();const no=makeProblem();if(no){toast(no,true);return true}window.location.href='/api/guide-builder?'+new URLSearchParams({...makeStyle(),ai:makeKind(),controller:make.controller?'1':'',online:make.online?'1':'',box:make.box?'1':'',...makeChoice(),own:makeChoice().own?'1':''});return true}
 if(b=hit('#make-copy')||hit('#make-copy-2')){readMake();busyButton(b,async()=>{const m=(await api('/guides/message',{method:'POST',body:makeBody()})).message;await copyText(m);toast('Message copied')});return true}
 if(hit('#import-close')){imp=null;render();return true}
 if(hit('#import-more')){imp.more=true;render();return true}
 if(b=hit('#import-save')){busyButton(b,async()=>{const r=await api('/import/save',{method:'POST',body:importBody()});imp=null;await reloadItems();render();toast(`${fmt(r.added)} added${r.filled?`, ${fmt(r.filled)} filled in`:''}`)});return true}
 if(b=hit('#import-undo')){if(confirm('Remove everything the last import added?'))busyButton(b,async()=>{const r=await api('/import/undo',{method:'POST',body:'{}'});await reloadItems();render();toast(`${fmt(r.removed)} removed${r.kept?`. ${fmt(r.kept)} you edited stayed`:''}`)});return true}
 return false;
}
async function copyText(text){
 try{await navigator.clipboard.writeText(text)}catch{const box=document.createElement('textarea');box.value=text;document.body.append(box);box.select();document.execCommand('copy');box.remove()}
}
document.addEventListener('change',e=>{
 const t=e.target;
 if(t.id==='import-file'){openImport(t.files?.[0]);return}
 if(t.closest('#make-form')){
  readMake();if(['type','voice','ai','where'].includes(t.name)){
   make[t.name]=t.value;makeJob=makeJob?.state==='working'?makeJob:null;render();
   if(t.name==='ai'||t.name==='where')api('/profile',{method:'POST',body:JSON.stringify(t.name==='ai'?{guide_ai:t.value}:{guide_where:t.value})}).catch(()=>{});
  }else if(t.name==='separate')render();else if(t.name==='achievements'||t.name==='store'){render();if(officialFrom()==='steam')findSteamGame()}
  if(t.name==='game'){make.dlc='';if($('#make-dlc'))$('#make-dlc').value='';fillPlatform(true);forgetGame(t.value);if(officialFrom()==='steam'){make.store='';findSteamGame()}else if($('#make-extra'))drawExtra()}return}
 if(!imp||!t.closest('#content'))return;
 if(t.dataset.sheetOn!==undefined)imp.sheets[t.dataset.sheetOn].include=t.checked;
 else if(t.dataset.sheetType!==undefined)imp.sheets[t.dataset.sheetType].type=t.value||null;
 else if(t.dataset.sheetScale!==undefined)imp.sheets[t.dataset.sheetScale].scale=Number(t.value);
 else if(t.dataset.column){const [s,c]=t.dataset.column.split(':').map(Number),cols=imp.sheets[s].columns;if(t.value&&t.value!=='to_notes')cols.forEach(x=>{if(x.field===t.value)x.field=''});cols[c].field=t.value}
 else if(t.id==='import-fill')imp.fill=t.checked;else if(t.id==='import-dates')imp.dayFirst=Boolean(t.value);else return;
 render();refreshImport();
});
for(const kind of ['dragover','dragleave','drop'])document.addEventListener(kind,e=>{const zone=e.target.closest?.('#drop-zone');if(!zone)return;e.preventDefault();zone.classList.toggle('over',kind==='dragover');if(kind==='drop')openImport(e.dataTransfer.files?.[0])});
const toolsSubmit={
 'guide-form':async form=>{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({guide:{type:form.type.value,voice:form.voice.value}})}));make.type=make.voice='';toast('Guide style saved');render()},
 'make-form':async()=>{
  if(make.step<makeSteps().length){$('[data-wiz=next]')?.click();return}
  readMake();const no=makeProblem();if(no)throw Error(no);const show=()=>{$('#make-status').innerHTML=makeStatus();$('#make-status').scrollIntoView({block:'nearest',behavior:'smooth'})};
  make.sent=true;$('#make-after').hidden=false;
  if(makeWhere()==='app'){makeJob=await api('/guides/start',{method:'POST',body:makeBody()});show();watchJob();return}
  // Opened first, while the browser still counts this as your click.
  if(makeUrl())window.open(makeUrl(),'_blank','noopener');
  if(guideInfo.can_open)await api('/guides/web',{method:'POST',body:makeBody()});
  makeJob={state:'web',app:makeAi().name};show();
 }
};
