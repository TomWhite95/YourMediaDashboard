/* Your Media Dashboard, EXPERIMENTAL: libraries you make yourself. The rules and the places to look are in ownlibs.py.
   Each library joins the same lists the four usual ones are in (names, fields…), so most pages work with it as they are. */
'use strict';
const OWN_RISK='<b>This is experimental, so download a backup first.</b> It’s new and may have bugs.';
const isOwn=type=>String(type).startsWith('own-');
const ownLib=type=>(state.profile.own||[]).find(l=>l.id===type);
const builtIn=()=>TYPES().filter(t=>!isOwn(t));
const OWN_CORE={status:['status','Status','status'],rating:['rating','Rating'],dates:[['completed_date','Date finished','date'],['stopped_date','Date you stopped or paused','date'],['start_date','Start date','date'],['release_date','Release date (for your calendar)','date']],notes:['notes','Notes / thoughts','textarea']};
// The words for its dates, for a library that was started from one of these.
const OWN_DATES={lego:{start_date:'Started building',completed_date:'Finished building',stopped_date:'Stopped building'}};
const dateWord=(type,key)=>isOwn(type)?OWN_DATES[ownLib(type)?.preset]?.[key]||'':'';
const OWN_LAST=['quote','review','links'],OWN_NUMBERS=['year','length','series_number'];
const OWN_COLOURS=['#e6cf9a','#b7d3d6','#d7c3ea','#f1c9a5','#c9dba4','#e3b5c6','#a9c4e4','#d9d2c0'];
function ownFields(l){
 const f=k=>[k,l.fields[k],OWN_NUMBERS.includes(k)?'number':OWN_LAST.includes(k)?'textarea':undefined],has=Object.keys(l.fields),early=has.filter(k=>['creator','genre','platform','year'].includes(k)),late=has.filter(k=>!early.includes(k)&&!OWN_LAST.includes(k)),more=k=>l.extra.filter(e=>(e.kind==='textarea')===k).map(e=>[e.key,e.label,e.kind==='text'?undefined:e.kind]);
 return [...early.map(f),OWN_CORE.status,['categories','Your categories','categories'],...late.map(f),...more(false),OWN_CORE.rating,...OWN_CORE.dates,...has.filter(k=>OWN_LAST.includes(k)).map(f),...more(true),OWN_CORE.notes].map(x=>x.slice());
}
// Called whenever the profile changes, right after the four usual libraries.
function wearOwn(){
 for(const type of Object.keys(names))if(isOwn(type)){delete names[type];delete ROW_NAMES[type]}
 for(const l of state.profile.own||[])if(!l.off){names[l.id]=l.name;singular[l.id]=l.one;emoji[l.id]=l.icon;legend[l.id]='Finish';fields[l.id]=ownFields(l);ROW_NAMES[l.id]=l.name}
 const at=$('#nav-own');if(at)at.innerHTML=TYPES().filter(isOwn).map(t=>`<button class="nav-link ${state.page===t?'active':''}" data-page="${t}"><span>${typeMark(t)}</span>${H(names[t])} <b id="nav-${t}"></b></button>`).join('');
}
const doneWords=t=>isOwn(t)?names[t]+' finished':{games:'Games completed',books:'Books read',movies:'Movies watched',shows:'Shows watched'}[t];
const peerLib=type=>isOwn(type)?(state.friendLibrary?.own||[]).find(l=>l.id===type):null;
const peerDetails=(l,i)=>ownFields(l).filter(([k,,kind])=>k!=='categories'&&k!=='notes'&&(k!=='rating'||numericGameRating(i.rating)===null)&&i[k]).map(([k,label,kind])=>[label,kind==='date'?labelDate(i[k]):k==='length'&&Number(i[k])>0?`${fmt(Number(i[k]))} ${amountUnit(l.id,Number(i[k]))}`:i[k]]);
const amountUnit=(t,n)=>{const u=(ownLib(t)||peerLib(t))?.unit||'hours';return n===1?u.replace(/ies$/,'y').replace(/s$/,''):u};
const chartColour=t=>({games:'#e8cfe3',books:'#b9dec8',movies:'#bed3f4',shows:'#f9c2bd'})[t]||OWN_COLOURS[TYPES().filter(isOwn).indexOf(t)%OWN_COLOURS.length];
const ownNote=()=>`<p class="own-tag"><i class="fit fit-off">Experimental</i> A library you made yourself. Friends see it only if you tick it for them under <button type="button" class="subtle-link" data-to-settings="friends">Settings → Friends</button>. <button type="button" class="subtle-link" data-to="new-library">What that means</button></p>`;

// ------------------------------------------------------------------ making one
let ownKit=null,lib=null;
// What a field of your own is filled in with, when you look something up. Its name says it, until you choose.
const guessFrom=label=>Object.keys(ownKit.details).find(k=>RegExp(ownKit.details[k].words,'i').test(label))||'';
function fillsFrom(e,n){
 if(lib.source==='none')return '';const auto=guessFrom(e.label),say=k=>ownKit.details[k].label;
 return `<label class="own-from"><small>Filled in from</small><select data-lib-from="${n}" aria-label="What fills in ${H(e.label||'this field')}"><option value="auto" ${e.from?'':'selected'}>${auto?`${say(auto)} (by its name)`:'Nothing, by its name'}</option>${Object.keys(ownKit.details).map(k=>`<option value="${k}" ${e.from===k?'selected':''}>${say(k)}</option>`).join('')}<option value="none" ${e.from==='none'?'selected':''}>Nothing, I’ll type it</option></select></label>`;
}
// Goes through what's in the library already, one at a time, and only fills in what's empty.
let refilling=false;
async function ownRefill(id,button){
 if(refilling){refilling=false;return}refilling=true;const list=state.items.filter(i=>i.type===id),say=button.textContent;let filled=0,n=0;
 try{for(const i of list){if(!refilling)break;button.textContent=`${fmt(++n)} of ${fmt(list.length)} · Stop`;const r=await api('/own/refill',{method:'POST',body:JSON.stringify({id,item:i.id})});if(r.filled)filled++}
  takeItems(await api('/items'));toast(filled?`${entries(filled)} filled in`:'Nothing new was found')}catch(x){toast(x.message,true)}finally{refilling=false;if(button.isConnected)button.textContent=say}
}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-own-refill]');if(b)ownRefill(b.dataset.ownRefill,b)});
const freshLib=(k='blank')=>{const p=ownKit.presets[k];return {preset:k,id:'',name:p.name,one:p.one,icon:p.icon,unit:p.unit,source:p.source,fields:{...p.fields},extra:p.extra.map(([label,kind])=>({key:'',label,kind})),rotation:true,shape:p.shape,fit:p.fit||'crop',statuses:p.statuses||[]}};
async function loadOwnKit(){try{ownKit=await api('/own')}catch(e){ownKit={error:e.message}}if(state.page==='new-library')render()}
function newLibraryPage(){
 const editing=Boolean(lib?.id),top=heading(editing?'Library settings':'Add a library',editing?`Change ${names[lib.id]||lib.name}. Hiding a field keeps what’s in it.`:'Want to track something else? Board games? Music? Comics? Make your own library.','✦ — EXPERIMENTAL —');
 if(!ownKit){if(!loadOwnKit.busy){loadOwnKit.busy=true;loadOwnKit().finally(()=>loadOwnKit.busy=false)}return `${top}<p class="small muted">Loading…</p>`}
 if(ownKit.error)return `${top}<p class="field-error">${H(ownKit.error)}</p>`;
 lib??=freshLib();const k=ownKit,own=k.libraries;
 const field=(key,v)=>`<li class="own-field"><label class="tick"><input type="checkbox" data-lib-field="${key}" ${key in lib.fields?'checked':''}><span>${key in lib.fields?'':H(v.label)}</span></label>${key in lib.fields?`<input data-lib-label="${key}" maxlength="40" value="${H(lib.fields[key])}" aria-label="Name for ${H(v.label)}">${key==='length'?`<input data-lib="unit" maxlength="16" value="${H(lib.unit)}" aria-label="Counted in" placeholder="hours, plays, tracks…" class="own-unit">`:''}`:''}</li>`;
 return `${top}<div class="own-warning" role="note"><span aria-hidden="true">${mark('warn')}</span><div><p>${OWN_RISK}</p></div></div>
 ${!editing&&own.length?`<section class="panel make-part"><h2>Your own libraries</h2>${ownLibList(own)}</section>`:''}
 ${!editing&&own.length>=k.most?`<p>You have the most there can be: ${k.most}.</p>`:`<div id="own-lib">
 ${editing?'':`<section class="panel make-part"><h2>1. What is it for?</h2><div class="where-tabs" role="radiogroup" aria-label="Start from">${Object.entries(k.presets).map(([id,p])=>`<label><input type="radio" name="lib-preset" value="${id}" ${lib.preset===id?'checked':''}><span>${p.icon} ${H(p.label)}</span></label>`).join('')}</div><p class="small muted">This only fills in the rest. Change anything you like.</p></section>`}
 <section class="panel make-part"><h2>${editing?'':'2. '}Name</h2><div class="make-row"><div class="form-field"><label for="lib-name">The library</label><input id="lib-name" data-lib="name" maxlength="30" value="${H(lib.name)}" placeholder="Board games"></div><div class="form-field"><label for="lib-one">One of them is called</label><input id="lib-one" data-lib="one" maxlength="30" value="${H(lib.one)}" placeholder="Board game"></div><div class="form-field own-icon"><label for="lib-icon">Emoji</label><input id="lib-icon" data-lib="icon" maxlength="8" value="${H(lib.icon)}"></div></div>${lib.statuses?.length?`<p class="small muted">It has statuses of its own: ${lib.statuses.map(x=>H(x.name)).join(', ')}, and Wishlist.</p>`:''}</section>
 <section class="panel make-part"><h2>${editing?'':'3. '}What to write down</h2><p>Tick what you want, and call it what you like: Director, Artist, Designer… Title, status, your categories, rating, dates, notes and a cover are always there.</p><ul class="own-fields">${Object.entries(k.fields).map(([key,v])=>field(key,v)).join('')}</ul>
 <p class="tick-title">Fields of your own</p>${lib.extra.length?`<ul class="own-fields own-extra">${lib.extra.map((e,n)=>`<li class="own-field"><input data-lib-extra="${n}" maxlength="40" value="${H(e.label)}" aria-label="Field name"><select data-lib-kind="${n}" aria-label="What goes in">${Object.entries({text:'Text',number:'Number',date:'Date',textarea:'Long text'}).map(([v,l])=>`<option value="${v}" ${e.kind===v?'selected':''}>${l}</option>`).join('')}</select>${fillsFrom(e,n)}<button type="button" class="subtle-link" data-lib-drop="${n}" aria-label="Remove ${H(e.label||'field')}">Remove</button></li>`).join('')}</ul>`:''}${lib.extra.length<10?'<button type="button" class="button button-outline" data-lib-more>'+mark('plus')+' Add a field</button>':''}${lib.id&&lib.source!=='none'?`<p class="small muted">Changed something here? Save it first. Then this looks up what’s in the library already, and fills in only what’s empty.</p><button type="button" class="button button-outline" data-own-refill="${lib.id}">Fill in what’s empty</button>`:''}</section>
 <section class="panel make-part"><h2>${editing?'':'4. '}Where to look things up</h2><p>When you add something and type its name, it’s looked up here, one question at a time.</p><div class="guide-cards own-sources" role="radiogroup" aria-label="Where to look">${k.sources.map(s=>`<label class="guide-card"><input type="radio" name="lib-source" value="${s.id}" ${lib.source===s.id?'checked':''}><b>${H(s.name)}</b><span>${H(s.text)}</span></label>`).join('')}</div>${ownKeyBox()}
 <p class="small muted">These sites belong to other people and have rules of their own. Look things up one at a time. Sites that notice too much traffic can block you.</p></section>
 <section class="panel make-part"><h2>${editing?'':'5. '}On your dashboard</h2><label class="tick"><input type="checkbox" id="lib-rotation" ${lib.rotation?'checked':''}><span><b>Add it to Current Rotation.</b> A row on your home page with what’s In-Progress.</span></label>
 ${editing?'<p class="small muted">The shape of its covers is under <button type="button" class="subtle-link" data-to-settings="look">Settings → Look</button>, Cover size and fit.</p>':`<label class="import-type">Covers <select id="lib-shape">${Object.entries(COVER_SHAPES).map(([v,[n,t]])=>`<option value="${v}" ${lib.shape===v?'selected':''}>${n} (${t.split('.')[0]})</option>`).join('')}</select></label>`}</section>
 <div class="field-error" id="lib-error" role="alert"></div><div class="make-actions">${editing?`<button type="button" class="button button-primary" data-lib-save>Save changes</button><button type="button" class="button button-outline" data-to="${lib.id}">Cancel</button>`:'<button type="button" class="button button-primary" data-lib-commit>Build my library…</button>'}</div></div>`}`;
}
function ownKeyBox(){
 const s=ownKit.sources.find(x=>x.id===lib.source);if(!s?.key)return '';
 if(s.ready&&!lib.newKey)return `<p class="small">✓ ${H(s.name)} is connected. <button type="button" class="subtle-link" data-lib-key>Use another ${s.id==='bgg'?'token':'key'}</button></p>`;
 return `<form id="lib-key" class="own-key"><p><b>${H(s.name)} needs a free ${s.id==='bgg'?'token':'key'} of your own.</b> ${s.id==='bgg'?'Register an application there, wait until they approve it, and make a token for it.':H(s.how||'Sign in there and make one.')} ${ext(s.key,'Open the page')}</p><div class="inline-form"><input type="password" name="key" autocomplete="off" spellcheck="false" required aria-label="${H(s.name)} ${s.id==='bgg'?'token':'key'}"><button class="button button-outline" type="submit">Connect</button></div><div class="field-error" role="alert"></div><p class="small muted">It’s kept on this PC and sent only to ${H(s.name)}. You can add it later too.</p></form>`;
}
const ownLibList=own=>`<ul class="own-libs">${own.map(l=>`<li><span aria-hidden="true">${H(l.icon)}</span><div><b>${H(l.name)}</b><small>${l.off?'Switched off. Nothing is deleted':entries(l.entries??totals(l.id).length)}</small></div><button type="button" class="button button-outline" data-own-edit="${l.id}">Settings</button><button type="button" class="button button-outline" data-own-off="${l.id}">${l.off?'Switch on':'Switch off'}</button><button type="button" class="button button-danger" data-own-delete="${l.id}">Delete</button></li>`).join('')}</ul>`;
const ownSettings=()=>`<p class="small muted"><i class="fit fit-off">Experimental</i> New, and may have bugs.</p>${(state.profile.own||[]).length?ownLibList(state.profile.own):'<p class="small muted">Board games, LEGO, music, comics: make a library for anything.</p>'}<button type="button" class="button button-outline" data-to="new-library">${mark('plus')} Add a library</button>`;

// The last step: the warning once more, a backup on offer, and the word itself.
function ownCommit(){
 if(!lib.name.trim()){$('#lib-error').textContent='Give your library a name first.';$('#lib-name').focus();return}
 openModal(`<div class="modal own-confirm" role="dialog" aria-modal="true" aria-label="Build an experimental library"><div class="modal-head"><div><div class="eyebrow">${mark('warn')} EXPERIMENTAL</div><h2>Build “${H(lib.name.trim())}”?</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <div class="own-warning"><span aria-hidden="true">${mark('warn')}</span><div><p>${OWN_RISK}</p></div></div>
 <section class="own-backup"><h3>Your backup</h3><p>One file with everything in it. If something goes wrong, it’s the way back.</p><button type="button" class="button button-outline" data-lib-backup>↓ Download full backup</button> <span class="small muted" id="lib-backed" role="status"></span></section>
 <form id="lib-confirm"><label for="lib-word">Type <b>CONFIRM</b> to build it</label><input id="lib-word" name="word" autocomplete="off" autocapitalize="characters" spellcheck="false"><div class="field-error" role="alert"></div><div class="modal-footer"><div></div><div class="right-actions"><button type="button" class="button button-outline" data-close="1">Cancel</button><button type="submit" class="button button-primary" disabled>Build it</button></div></div></form></div>`);
 $('#lib-word').focus();
}
const ownBody=()=>({name:lib.name.trim(),one:lib.one.trim()||lib.name.trim(),icon:lib.icon.trim(),unit:lib.unit.trim(),source:lib.source,preset:lib.preset,...(lib.statuses?.length?{statuses:lib.statuses}:{}),fields:lib.fields,extra:lib.extra.filter(e=>e.label.trim()),rotation:lib.rotation});
async function ownChanged(r){applyProfile(r.profile);takeItems(await api('/items'));ownKit=null}
document.addEventListener('input',e=>{
 const t=e.target;if(t.id==='lib-word'){t.form.querySelector('[type=submit]').disabled=t.value.trim()!=='CONFIRM';return}
 if(!lib||!t.closest?.('#own-lib'))return;
 if(t.dataset.lib)lib[t.dataset.lib]=t.value;else if(t.dataset.libLabel)lib.fields[t.dataset.libLabel]=t.value;else if(t.dataset.libExtra)lib.extra[+t.dataset.libExtra].label=t.value;
});
document.addEventListener('change',e=>{
 const t=e.target;if(!lib||!t.closest?.('#own-lib'))return;const again=focus=>{const y=scrollY;render();window.scrollTo({top:y});if(focus)$(focus)?.focus({preventScroll:true})};
 if(t.name==='lib-preset'){lib=freshLib(t.value);again(`[name=lib-preset][value=${t.value}]`)}
 else if(t.name==='lib-source'){lib.source=t.value;again(`[name=lib-source][value=${t.value}]`)}
 else if(t.dataset.libField){const k=t.dataset.libField;if(t.checked)lib.fields[k]=ownKit.presets[lib.preset]?.fields[k]||ownKit.fields[k].label;else delete lib.fields[k];again(`[data-lib-field=${k}]`)}
 else if(t.dataset.libKind)lib.extra[+t.dataset.libKind].kind=t.value;else if(t.dataset.libFrom){const x=lib.extra[+t.dataset.libFrom];if(t.value==='auto')delete x.from;else x.from=t.value}else if(t.id==='lib-rotation')lib.rotation=t.checked;else if(t.id==='lib-shape')lib.shape=t.value;
});
document.addEventListener('submit',e=>{
 const f=e.target;if(f.id!=='lib-confirm'&&f.id!=='lib-key')return;e.preventDefault();const say=f.querySelector('.field-error');say.textContent='';
 const b=f.querySelector('[type=submit]');b.disabled=true;
 (async()=>{
  if(f.id==='lib-key'){await api(`/art/key?type=${lib.source==='tmdb'?'movies':'games'}&source=${lib.source}`,{method:'POST',body:JSON.stringify({key:f.key.value})});lib.newKey=false;ownKit.sources.find(s=>s.id===lib.source).ready=true;state.profile[lib.source]=true;render();toast('Connected');return}
  const r=await api('/own/build',{method:'POST',body:JSON.stringify({confirm:f.word.value.trim(),library:{...ownBody(),cover:{shape:lib.shape,fit:lib.shape==='poster'?'stretch':lib.fit}}})});
  closeModal();lib=null;await ownChanged(r);navigate(r.id);toast('Your library is ready');
 })().catch(x=>{say.textContent=x.message}).finally(()=>{if(b.isConnected)b.disabled=false});
});
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(hit('[data-lib-commit]'))ownCommit();
 else if(hit('[data-lib-backup]')){window.location.href='/api/backup';$('#lib-backed').textContent='Your browser is downloading it. Wait until it’s done.'}
 else if(hit('[data-lib-key]')){lib.newKey=true;const y=scrollY;render();window.scrollTo({top:y});$('#lib-key input')?.focus({preventScroll:true})}
 else if(hit('[data-lib-more]')){lib.extra.push({key:'',label:'',kind:'text'});const y=scrollY;render();window.scrollTo({top:y});$(`[data-lib-extra="${lib.extra.length-1}"]`)?.focus({preventScroll:true})}
 else if(b=hit('[data-lib-drop]')){const x=lib.extra[+b.dataset.libDrop];if(lib.id&&x.key&&!confirm(`Remove “${x.label}”? What you wrote in it is no longer shown.`))return;lib.extra.splice(+b.dataset.libDrop,1);const y=scrollY;render();window.scrollTo({top:y})}
 else if(b=hit('[data-lib-save]'))busyButton(b,async()=>{$('#lib-error').textContent='';try{const id=lib.id,r=await api('/own/change',{method:'POST',body:JSON.stringify({id,library:ownBody()})});lib=null;await ownChanged(r);navigate(id);toast('Changes saved')}catch(x){const s=$('#lib-error');if(s)s.textContent=x.message}});
 else if(b=hit('[data-own-edit]')){const l=ownLib(b.dataset.ownEdit);if(!l)return;closeModal();lib=structuredClone(l);state.keepLib=true;navigate('new-library')}
 else if(b=hit('[data-own-off]'))busyButton(b,async()=>{const l=ownLib(b.dataset.ownOff),r=await api('/own/change',{method:'POST',body:JSON.stringify({id:l.id,library:{off:!l.off}})});await ownChanged(r);render();toast(l.off?`${l.name} is back`:`${l.name} is switched off. Nothing is deleted`)});
 else if(b=hit('[data-own-delete]')){const l=ownLib(b.dataset.ownDelete),word=prompt(`Delete “${l.name}” and everything in it? This can’t be undone without a backup.\n\nType DELETE to go ahead.`);if(word===null)return;if(word.trim()!=='DELETE'){toast('Not deleted. The word was DELETE.');return}busyButton(b,async()=>{const r=await api('/own/delete',{method:'POST',body:JSON.stringify({id:l.id,confirm:'DELETE'})});await ownChanged(r);render();toast(`${l.name} is deleted`)})}
});

// ------------------------------------------------------------------ filling in an entry
const ownLookupBox=type=>{const s=ownLib(type)?.source;return !s||s==='none'?'':`<div class="lookup"><button type="button" class="button button-outline" id="lookup-go">Fill in from ${H(ownPlace(s))}</button><div id="lookup-list" class="art-games" hidden></div><p class="art-note" id="lookup-note" role="status"></p></div>`};
const OWN_PLACES={wikipedia:'Wikipedia',musicbrainz:'MusicBrainz',openlibrary:'Open Library',anime:'AniList',manga:'AniList',tvmaze:'TVmaze',bgg:'BoardGameGeek',tmdb:'TMDB',steamgriddb:'SteamGridDB'};
const ownPlace=s=>OWN_PLACES[s]||state.profile.services?.[s]?.name||'';
function ownLookupMount(type){
 const go=$('#lookup-go'),title=$('#edit-title'),list=$('#lookup-list'),note=$('#lookup-note'),source=ownLib(type)?.source;if(!go)return;
 if(source==='steamgriddb'){go.closest('.lookup').remove();return}  // pictures only: those are under Pictures
 const put={};let ticket=0,cover=null;const say=(text,bad=false)=>{note.textContent=text;note.classList.toggle('art-bad',bad)};
 const use=async(hit,button)=>{
  const mine=++ticket;for(const b of list.children)b.classList.toggle('selected',b===button);say('One moment…');
  try{
   let attrs=hit.attrs;if(source==='wikipedia')attrs={...attrs,...(await api('/own/facts?'+new URLSearchParams({lib:type,id:hit.id}))).attrs};if(mine!==ticket||!go.isConnected)return;
   title.value=hit.title;const did=[];
   for(const [key,label] of fields[type]){const input=$('#field-'+key);if(!input)continue;const before=put[key]!==undefined&&input.value===put[key];if(input.value&&!before||!attrs[key]&&!before)continue;input.value=attrs[key]||'';put[key]=input.value;if(input.value)did.push(label.toLowerCase())}
   // The cover it put in before goes when you pick another. One you chose yourself stays.
   const input=$('#edit-cover'),box=input?.parentElement.querySelector('.art-box'),now=input?.files[0];let art='';
   if(box&&(!now||now===cover)){
    if(cover){input.value='';artChosen(box,null);cover=null}
    if(hit.cover)try{artType=type;const file=await artFile(hit.cover,'cover',source);if(mine!==ticket||!go.isConnected)return;artPut(box,'cover',file,`From ${ownPlace(source)}. Save the entry to keep it.`,true);cover=input.files[0];art=' The cover is in place too.'}catch{art=' Its cover couldn’t be fetched.'}
   }
   say((did.length?`Filled in ${did.join(', ')}.`:'It had nothing to add to what you have.')+art+' Check it, then save.');entrySync();
  }catch(e){if(mine===ticket)say(e.message,true)}
 };
 go.addEventListener('click',async()=>{
  if(!title.value.trim()){say('Type a title first.',true);title.focus();return}
  const mine=++ticket;list.replaceChildren();list.hidden=true;say(`Asking ${ownPlace(source)}…`);go.disabled=true;
  try{
   const {found}=await api('/own/find?'+new URLSearchParams({lib:type,q:title.value}));if(mine!==ticket||!go.isConnected)return;
   if(!found.length){say('Nothing found. Check the spelling, or fill it in yourself.');return}
   for(const hit of found){const b=document.createElement('button');b.type='button';b.className='art-game lookup-hit';const name=document.createElement('b'),about=document.createElement('span');name.textContent=hit.title;about.textContent=hit.about;b.append(name,about);b.addEventListener('click',()=>use(hit,b));list.append(b)}
   list.hidden=false;say('Which one is it?');
  }catch(e){if(mine===ticket)say(e.message,true)}finally{setTimeout(()=>{go.disabled=false},1200)}
 });
 return hit=>use(hit,null);
}
