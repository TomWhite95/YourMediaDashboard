/* Your Media Dashboard: adding something, and changing it. Adding is a name, a pick and a status. The rest is folded, says what's in it, and is
   only asked for when the status makes it matter. The boxes themselves, what they save as, and the lookups are in app.js, artwork.js and own.js.
   Loaded before app.js; everything here runs once app.js has started. */
'use strict';
// ------------------------------------------------------------------ a small question on top of whatever is open
function askBox({title,text=[],html='',buttons}){
 return new Promise(done=>{
  const d=document.createElement('dialog'),back=document.activeElement;let said='';d.className='ask-box';d.setAttribute('aria-labelledby','ask-title');
  d.innerHTML=`<h2 id="ask-title">${H(title)}</h2>${text.map(t=>`<p>${H(t)}</p>`).join('')}${html}<div class="make-actions">${buttons.map(([label,value,look='button-outline'])=>`<button type="button" class="button ${look}" value="${value}">${H(label)}</button>`).join('')}</div>`;
  d.addEventListener('click',e=>{const b=e.target.closest('.make-actions button');if(b){said=b.value;d.close()}else if(e.target===d)d.close()});
  d.addEventListener('close',()=>{const choice=d.querySelector('input[type=radio]:checked')?.value||'';d.remove();if(back?.isConnected)back.focus();done({value:said,choice})});
  document.body.append(d);d.showModal();(d.querySelector('.button-primary')||d.querySelector('button')).focus();
 });
}
// Closing the form throws away what was changed, so it asks first.
let leaving=false;
async function leaveModal(){
 const form=$('#entry-form');if(!form?.dataset.touched){closeModal();return}if(leaving)return;leaving=true;
 const {value}=await askBox({title:'Keep what you’ve typed?',text:[form.dataset.itemId?'What you changed isn’t saved yet.':'This isn’t in your library yet.'],buttons:[['Keep editing','keep','button-primary'],['Throw it away','drop']]});
 leaving=false;if(value==='drop'&&$('#entry-form')===form)closeModal();
}

// ------------------------------------------------------------------ adding: a name, and a pick
let adding=null;
const sameThing=(a,b)=>a.trim().toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()===b.trim().toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const canLook=type=>!isOwn(type)||!['','none','steamgriddb',undefined].includes(ownLib(type)?.source);
function addOne(type,q=''){
 if(!names[type])type=TYPES()[0];adding={type,q:q.trim(),hits:null,busy:false,error:'',run:0};
 openModal(`<div class="modal add-one" role="dialog" aria-modal="true" aria-labelledby="add-title"><div class="modal-head"><div><div class="eyebrow">A NEW CHAPTER</div><h2 id="add-title">Add ${H(/^[aeiou]/i.test(singular[type])?'an':'a')} ${H(lowOne(type))}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <label class="visually-hidden" for="add-q">Name</label><input id="add-q" class="search-input" maxlength="300" value="${H(q)}" placeholder="${H({games:'Type the name of the game',books:'Type the title, or the title and author',movies:'Type the name of the film',shows:'Type the name of the show'}[type]||(isOwn(type)&&state.profile.services?.[ownLib(type)?.source]?.hint)||'Type its name')}" autocomplete="off" spellcheck="false"><div id="add-hits">${addHits()}</div></div>`);
 $('#add-q').focus();if(adding.q)addLook();
}
function addHits(){
 const a=adding,name=a.q;if(name.length<2)return isOwn(a.type)?'':`<p class="add-foot">Got a whole list? <button type="button" class="subtle-link" data-sev-open="${a.type}">Add several at once</button></p>`;
 const have=h=>h.have?.whole?'You have this':h.have?.seasons?.length?`You have ${h.have.seasons.length===1?'season':'seasons'} ${h.have.seasons.join(', ')}`:'';
 const about=h=>h.year&&!String(h.about).includes(h.year)?[h.year,h.about].filter(Boolean).join(', '):h.about||'';
 return `${a.hits?.length?`<ul class="add-list-hits">${a.hits.map((h,n)=>`<li><button type="button" data-add-pick="${n}">${h.thumb?`<img src="${H(h.thumb)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:`<span class="add-thumb" aria-hidden="true">${typeMark(a.type)}</span>`}<span><b>${H(h.title)}</b><small>${H(about(h))}</small></span>${have(h)?`<em>${H(have(h))}</em>`:''}</button></li>`).join('')}</ul>`:''}
 <p class="add-foot" role="status">${a.busy?'<span class="guide-look"><i aria-hidden="true"></i>Looking…</span> ':a.error?`${H(a.error)} ${isOwn(a.type)&&/\bkey\b|\btoken\b/.test(a.error)?`<button type="button" class="subtle-link" data-own-edit="${a.type}">Library settings</button> `:''}`:a.hits&&!a.hits.length?'Nothing found. ':a.hits?'Not there? ':''}<button type="button" class="subtle-link" data-add-typed>Add “${H(name)}” as it is</button></p>`;
}
// What you have already. Some things go by a number, because two of them can have the same name.
const addSame=(type,h,key)=>totals(type).find(i=>key&&h.attrs?.[key]&&i.attrs[key]?i.attrs[key].split('-')[0].trim()===h.attrs[key].split('-')[0]&&(!i.attrs[key].includes('-')||i.attrs[key].trim()===h.attrs[key]):sameThing(i.title,h.title));
const addDraw=()=>{const box=$('#add-hits');if(box)box.innerHTML=addHits()};
async function addLook(){
 const a=adding,run=++a.run,q=a.q;clearTimeout(a.timer);if(q.length<2||!canLook(a.type)){a.busy=false;a.hits=null;addDraw();return}
 a.busy=true;a.error='';addDraw();
 try{
  const r=isOwn(a.type)?await api('/own/find?'+new URLSearchParams({lib:a.type,q})):await api('/several/find',{method:'POST',body:JSON.stringify({type:a.type,line:q,quick:true})});if(run!==a.run||a!==adding)return;
  a.wanted=r.wanted?.length===1&&Array.isArray(r.wanted)?r.wanted[0]:null;a.hits=(r.hits||r.found).map(h=>({...h,thumb:h.thumb||'',have:h.have||{whole:Boolean(addSame(a.type,h,r.same)),seasons:[]}}));a.same=r.same;
 }catch(e){if(run!==a.run||a!==adding)return;a.hits=null;a.error=e.message}
 a.busy=false;addDraw();
}
function addPick(hit){
 const type=adding.type,title=hit?hit.title:adding.q,there=hit&&isOwn(type)?addSame(type,hit,adding.same):totals(type).find(i=>sameThing(i.title,title)&&!(type==='shows'&&isSeason(i.attrs)));
 if(type==='shows'&&hit&&adding.wanted!==null&&adding.wanted!==undefined)return entryForm(type,null,{title,hit,scope:'One season',season:adding.wanted});
 if(type==='shows')return addScope(hit,title,hit?.have||{whole:Boolean(there),seasons:[]});
 if(hit?.have?.whole&&there){viewItem(there.id);return}
 entryForm(type,null,{title,hit});
}
// A show can be one entry, or one for each season.
function addScope(hit,title,have){
 adding.hit=hit;adding.title=title;const way=(v,b,small,off='')=>`<button type="button" class="way" data-add-scope="${v}" ${off?'disabled':''}><b>${b}</b><small>${off||small}</small></button>`;
 openModal(`<div class="modal type-modal add-scope" role="dialog" aria-modal="true" aria-labelledby="scope-title"><div class="modal-head"><div><div class="eyebrow">A NEW CHAPTER</div><h2 id="scope-title">${H(title)}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><div class="type-choices">${way('Whole show','The whole show','One entry for all of it',have.whole?'You have this':'')}${way('One season','One season','An entry for each season you watch')}${way('several','Several seasons','Tick them from a list, all in one go')}</div></div>`);$('.add-scope .way:not(:disabled)').focus();
}
document.addEventListener('input',e=>{if(e.target.id!=='add-q')return;adding.q=e.target.value.trim();clearTimeout(adding.timer);adding.timer=setTimeout(addLook,450);if(!adding.hits)addDraw()});
document.addEventListener('keydown',e=>{
 const box=e.target.closest?.('.add-one');if(!box)return;const rows=[...box.querySelectorAll('[data-add-pick],[data-add-typed]')],n=rows.indexOf(e.target),step={ArrowDown:1,ArrowUp:-1}[e.key];
 if(step){e.preventDefault();(n+step<0?$('#add-q'):rows[Math.min(n+step,rows.length-1)])?.focus()}else if(e.key==='Enter'&&e.target.id==='add-q'){e.preventDefault();addLook()}
});
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-add-pick]'))addPick(adding.hits[+b.dataset.addPick]);
 else if(hit('[data-add-typed]'))addPick(null);
 else if(b=hit('[data-add-scope]')){const v=b.dataset.addScope,{hit:h,title}=adding;if(v==='several'){closeModal();sevStart('shows',title,true)}else entryForm('shows',null,{title,hit:h,scope:v})}
});

// ------------------------------------------------------------------ the form
// Where each box lives. What isn't here goes under "About it".
const ENTRY_HOME={rating:'notes',notes:'notes',review:'notes',quote:'notes',links:'notes',completed_date:'dates',stopped_date:'dates',start_date:'dates',release_date:'dates',length:'dates',progress_percent:'dates',ownership:'buying',subscription:'buying',cost:'buying',installation_size:'buying',episode_guide_url:'guide',walkthrough_url:'guide'};
const entryHome=(key,type)=>key==='length'&&type==='books'?'about':ENTRY_HOME[key]||'about';
// What a status makes worth asking, and the date that is filled in with today.
const ENTRY_ASKS={Completed:['completed_date','rating','length'],'In-Progress':['start_date','progress_percent'],'On Hold':['stopped_date'],Abandoned:['stopped_date'],Wishlist:['release_date']};
const ENTRY_TODAY={Completed:'completed_date','In-Progress':'start_date','On Hold':'stopped_date',Abandoned:'stopped_date'};
const ENTRY_LABELS={completed_date:'Finished on',start_date:'Started on',stopped_date:'Stopped on',release_date:'Release date',progress_percent:'How far you are (%)',quote:'Favourite quote',review:'Brief review',notes:'Notes',links:'Related links (one per line)',ownership:'Where from',cost:'What you paid',installation_size:'Size',subscription:'Subscription'},ENTRY_HINTS={ownership:'Shop, disc, borrowed…',cost:'19.99',subscription:'Game Pass, PS Plus…',installation_size:'20 GB'};
const STATUS_ROW=['Backlog','Up Next','In-Progress','Completed'],STATUS_SAYS={'Up Next':'Up next','In-Progress':'In progress',Completed:'Finished','On Hold':'On hold'};
const foldName=(k,type)=>({notes:'Notes',about:`About the ${type==='movies'?'film':lowOne(type)}`,dates:'Dates',buying:'Buying it',pictures:'Pictures',guide:'Guide'})[k];
function statusField(now,type){
 const all=allStatuses(type),row=libStatuses(type).length?all:STATUS_ROW,rest=all.filter(s=>!row.includes(s)),chip=(s,more)=>`<button type="button" class="category-chip" role="radio" data-set-status="${H(s)}" aria-checked="${s===now}" ${more&&s!==now?'hidden data-more-status':''}>${H(STATUS_SAYS[s]||s)}</button>`;
 return `<div class="entry-status"><p class="tick-title" id="status-label">Where are you with it?</p><div class="category-chips" role="radiogroup" aria-labelledby="status-label">${row.map(s=>chip(s)).join('')}${rest.map(s=>chip(s,true)).join('')}${now&&!all.includes(now)?chip(now):''}<button type="button" class="category-chip chip-more" data-status-more ${rest.length||!libStatuses(type).length?'':'hidden'}>More…</button></div><div class="status-own" hidden><button type="button" class="subtle-link" data-new-status>${mark('plus')} Make your own status</button><div class="new-status" hidden></div></div>
 <select id="field-status" name="status" hidden aria-hidden="true" tabindex="-1"><option value=""></option>${all.map(s=>`<option ${s===now?'selected':''}>${H(s)}</option>`).join('')}${now&&!all.includes(now)?`<option selected>${H(now)}</option>`:''}</select></div>`;
}
// Real stars: press one, or its left half for a half. Again to take it away.
function starField(value){
 const raw=String(value??'').trim(),n=numericGameRating(raw);
 return `<div class="form-field star-field"><span class="field-name" id="stars-name">Your rating</span><div class="stars" id="stars" role="slider" tabindex="0" aria-labelledby="stars-name" aria-valuemin="0" aria-valuemax="5" aria-valuenow="${n||0}" aria-valuetext="${starWords(n)}">${[1,2,3,4,5].map(k=>`<span data-star="${k}" aria-hidden="true" style="--full:${starFull(n||0,k)}%">★</span>`).join('')}</div>${raw&&n===null?`<p class="small muted star-old">It says “${H(raw)}” now. Press a star to change it.</p>`:''}<input type="hidden" id="field-rating" name="rating" value="${H(raw)}"></div>`;
}
const starFull=(n,k)=>Math.max(0,Math.min(1,n-k+1))*100,starWords=n=>n?`${Number.isInteger(n)?n:`${Math.floor(n)||''}${n>1?' and a half':'half a'}`} ${n===1||n===.5?'star':'stars'}`.trim():'No rating';
function starShow(n){for(const s of document.querySelectorAll('#stars [data-star]'))s.style.setProperty('--full',starFull(n||0,+s.dataset.star)+'%')}
function starSet(n){const box=$('#stars'),slot=$('#field-rating');n=Math.max(0,Math.min(5,n));slot.value=n?String(n):'';box.setAttribute('aria-valuenow',n);box.setAttribute('aria-valuetext',starWords(n));$('.star-old')?.remove();starShow(n);entryTouched()}
const starAt=(e,s)=>{const r=s.getBoundingClientRect();return +s.dataset.star-(e.clientX-r.left<r.width/2?.5:0)};
const starNow=()=>numericGameRating($('#field-rating')?.value)||0;

const pictureBox=(kind,i,type)=>`<div class="pic pic-${kind}" data-pic="${kind}"><span class="field-name">${kind==='cover'?'Cover':'Wallpaper'}</span><div class="pic-view"></div><div class="pic-do"><button type="button" class="button button-outline" data-pic-change="${kind}" aria-expanded="false">Change</button><button type="button" class="subtle-link" data-pic-remove="${kind}">Remove</button></div>
 <div class="pic-change" hidden><input id="edit-${kind}" class="visually-hidden" name="${kind==='cover'?'image':'hero'}" type="file" tabindex="-1" aria-hidden="true" accept="image/png,image/jpeg,image/webp,image/gif"><button type="button" class="button button-outline" data-pic-file="${kind}">Choose a file</button><p class="small muted">${kind==='cover'?coverHint(type):'It sits softly behind Current Rotation, Quote of the day and this window. Wide pictures of about 16:9 fit best. Others are stretched to 1600 × 900.'}</p></div><input type="checkbox" id="remove-${kind}" hidden></div>`;
function guideBox(i,type){
 if(!['games','shows'].includes(type))return '';const show=type==='shows',has=i?.walkthrough_file,p=i?.guide_progress,list=p?.achievements||[],of=p?.gamerscore?.objectives?.total||p?.core?.total,pct=show?guidePercent(i||{},'episodes_pct'):i?gameOverallPercent(i):null;
 const said=!has?'':show?p?.episodes?`${fmt(p.episodes.done)} of ${fmt(p.episodes.total)} episodes`:'':[of?`${fmt(of)} achievements`:'',pct===null?'Nothing ticked yet':`${pct}% done`].filter(Boolean).join(', ');
 return `<div class="guide-now" data-says="${H(said)}">${has?`<div class="guide-row"><div><b>${show?'Its episode guide':'Its guide'}</b><small>${H(said)}</small></div><a class="button button-primary" href="/walkthrough/${i.id}" target="_blank" rel="noopener">Open guide ↗</a><button type="button" class="button button-outline danger" data-guide-remove>Delete guide</button></div><div class="guide-links"><button type="button" class="subtle-link" data-entry-guide>Swap it for another</button><button type="button" class="subtle-link" data-guide-again>Start again</button></div><p class="small muted">Your ticks stay if the other one is a newer version of the same guide.</p>`
  :`<div class="guide-row"><p>${show?'Every episode with its date, to tick off as you watch.':'Find a ready-made one, make your own, or add a file.'}</p>${show?`<button type="button" class="button button-primary" data-make-episodes="${i?.id||0}">Add an episode guide</button>`:'<button type="button" class="button button-primary" data-entry-guide>Add or create a guide</button>'}</div>`}</div>
 <input id="edit-walkthrough" class="visually-hidden" name="walkthrough" type="file" tabindex="-1" aria-hidden="true" accept=".html,.htm,.zip,text/html,application/zip"><div class="guide-new" hidden>${show?'':guideArtTick(i)}</div>`;
}
// i: the entry that's being changed, or null for a new one. pick: what was found for it, and the scope of a show.
function entryForm(type,i,pick={}){
 const a=i?.attrs||(pick.scope?{scope:pick.scope,series_number:pick.season||''}:{}),title=i?.title||pick.title||'',row=fields[type],top=type==='shows'&&!i&&pick.scope==='One season';
 const html={notes:[],about:[`<div class="form-field wide" data-field="title"><label for="edit-title">Title</label><input id="edit-title" name="title" value="${H(title)}" maxlength="300">${isOwn(type)?ownLookupBox(type):lookupBox()}</div>`],dates:[],buying:[],guide:[]};let scope='';
 for(const f of row){
  const [key,label,kind]=f;if(['status','categories'].includes(kind)||kind==='with-scope')continue;
  const one=key==='rating'?starField(filled({attrs:a},key)):formField([key,key==='length'&&!isOwn(type)&&type!=='books'?'Hours it took':isOwn(type)?dateWord(type,key)||label:ENTRY_LABELS[key]||label,kind],{attrs:a,type,asks:ENTRY_HINTS[key]});if(!one)continue;const field=one.replace(/^<(div|fieldset) /,`<$1 data-field="${H(key)}" `);
  if(key==='scope'&&top)scope=field;else html[entryHome(key,type)].push(field);
 }
 const order=['notes','review','quote','links'],at=x=>order.indexOf(x.match(/data-field="(\w+)/)?.[1]);html.notes.sort((x,y)=>at(x)-at(y));const dates=['start_date','completed_date','stopped_date','release_date','length','progress_percent'];html.dates.sort((x,y)=>dates.findIndex(k=>x.includes(`data-field="${k}"`))-dates.findIndex(k=>y.includes(`data-field="${k}"`)));
 const fold=(k,body)=>`<details class="entry-fold" name="entry-fold" data-fold="${k}"><summary><b>${H(foldName(k,type))}</b><span class="fold-says"></span></summary><div class="fold-body">${body}</div></details>`,grid=k=>html[k].length?fold(k,`<div class="form-grid">${html[k].join('')}</div>`):'';
 openModal(`<div class="modal entry" role="dialog" aria-modal="true" aria-labelledby="entry-title"><form id="entry-form" novalidate data-item-id="${i?.id||''}" data-type="${type}">
 <div class="entry-scroll"><header class="entry-head"><div class="entry-cover" aria-hidden="true"></div><div class="view-name"><div class="eyebrow">${i?'EDITING YOUR COLLECTION':'A NEW CHAPTER'}</div><h2 id="entry-title"></h2><p class="entry-line"></p></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></header>
 <p class="entry-note" id="entry-note" role="status" hidden></p>${scope?`<div class="entry-scope">${scope}</div>`:''}
 ${statusField(statusChoice(filled({attrs:a},'status')),type)}<div class="entry-asks" hidden><div class="form-grid"></div></div>${categoryField(filled({attrs:a},'categories'),'Categories')}
 <div class="entry-folds">${grid('notes')}${grid('about')}${grid('dates')}${grid('buying')}${fold('pictures',`<div class="pics">${pictureBox('cover',i,type)}${type==='books'||isOwn(type)?'':pictureBox('hero',i,type)}</div>`)}${['games','shows'].includes(type)?fold('guide',guideBox(i,type)+(html.guide.length?`<div class="form-grid">${html.guide.join('')}</div>`:'')):''}</div>
 ${feature('friends')||isPrivate(i||{attrs:{}})?`<label class="tick private-tick"><input type="checkbox" name="private" ${i&&isPrivate(i)?'checked':''}><span><b>${mark('lock')} Private.</b> Your linked friends don’t see this entry, its guide or its score.</span></label>`:''}${i?'':mateField(type)}</div>
 <footer class="entry-foot"><div class="field-error" id="entry-error" role="alert"></div><button type="submit" class="button button-primary" id="entry-submit">${i?'Save':'Add it'}</button><button type="button" class="button button-outline" data-close="1">Cancel</button></footer></form></div>`);
 const form=$('#entry-form');form.fields={};for(const d of form.querySelectorAll('.entry-fold .form-grid')){const k=d.closest('.entry-fold').dataset.fold;form.fields[k]={grid:d,all:[...d.children]}}
 form.item=i;form.pics={cover:i?.cover||'',hero:i?.hero||''};
 artMount(type);isOwn(type)?form.ownUse=ownLookupMount(type):form.filled=lookupMount(type);dateMount();entryAsks();
 $('#field-platform')?.addEventListener('change',e=>{if(type==='books')for(const x of form.querySelectorAll('.audio-only'))x.hidden=e.target.value!=='Audiobook'});
 for(const radio of form.querySelectorAll('[name="scope"]'))radio.addEventListener('change',()=>{$('.season-row').hidden=formScope()!=='One season';lookupSeason();dateAgain();if(formScope()==='One season')$('#field-series_number').focus()});
 $('#field-series_number')?.addEventListener('change',()=>{lookupSeason();dateAgain()});
 entrySync();if(i)dateKnown(i);if(top&&!pick.season)$('#field-series_number').focus();else(form.querySelector('[data-set-status][aria-checked=true]')||form.querySelector('[data-set-status]')).focus();
 if(pick.hit)entryFill(type,pick.hit,form);
}
const editItem=(id,type,title='')=>{const i=id?state.items.find(x=>x.id===id):null;i?entryForm(i.type,i):addOne(type,title)};
const entryTouched=()=>{const f=$('#entry-form');if(f)f.dataset.touched='yes';entrySync()};

// ---- what was picked fills in by itself, with its cover
async function entryFill(type,hit,form){
 const note=$('#entry-note'),here=()=>$('#entry-form')===form||draft?.box.contains(form),say=t=>{note.hidden=!t;note.textContent=t};say('Filling in the details and the cover…');
 if(isOwn(type)){await form.ownUse?.(hit);say('');entrySync();return}
 const season=type==='shows'&&formScope()==='One season'?$('#field-series_number').value:'',ask=new URLSearchParams({type,id:hit.id,title:hit.title,season});
 const facts=api('/lookup/pick?'+ask).then(r=>{if(here()){lookupPut(type,{...r,title:hit.title},form.filled||{},()=>{});return true}}).catch(()=>false);
 const cover=fetch('/api/lookup/cover?'+ask,{credentials:'same-origin'}).then(async r=>{if(!r.ok)return false;const raw=await r.blob();const input=form.querySelector('#edit-cover');if(!here()||input.files.length)return false;artPut(input.parentElement.querySelector('.art-box'),'cover',new File([raw],'cover.'+(raw.type.split('/')[1]||'jpg'),{type:raw.type}),'',true,input);return true}).catch(()=>false);
 await facts;entrySync();const [did,art]=await Promise.all([facts,cover]);if(!here())return;entrySync();
 say(did&&art?'':did?'No cover was found. You can pick one under Pictures.':art?'Its details couldn’t be fetched. The cover is in.':'Its details couldn’t be fetched just now. It’s added as you typed it, and you can fill it in later.');
}

// ---- the status, and what it asks
const entryBase=()=>statusBase($('#field-status')?.value||'');
function entryAsks(){
 const form=$('#entry-form'),base=entryBase(),want=(ENTRY_ASKS[base]||[]).filter(k=>!(k==='length'&&form.dataset.type==='books')),box=form.querySelector('.entry-asks'),taken=[];
 for(const {grid,all} of Object.values(form.fields))for(const f of all)if(want.includes(f.dataset.field))taken.push(f);else grid.append(f);
 taken.sort((x,y)=>want.indexOf(x.dataset.field)-want.indexOf(y.dataset.field));box.querySelector('.form-grid').append(...taken);box.hidden=!taken.length;
 const stop=form.querySelector('[data-field=stopped_date]');if(stop)stop.hidden=!want.includes('stopped_date')&&!$('#field-stopped_date').value;
}
function entryStatus(value){
 const form=$('#entry-form'),select=$('#field-status'),was=select.value;if(![...select.options].some(o=>o.value===value))select.add(new Option(value,value));
 if(!form.querySelector(`[data-set-status="${CSS.escape(value)}"]`)){const b=document.createElement('button');b.type='button';b.className='category-chip';b.setAttribute('role','radio');b.dataset.setStatus=value;b.textContent=value;form.querySelector('[data-status-more]').before(b)}
 select.value=value;for(const b of form.querySelectorAll('[data-set-status]')){const on=b.dataset.setStatus===value;b.setAttribute('aria-checked',String(on));if(on)b.hidden=false}
 // Today is a good guess for something that happens now. A guess that nobody touched goes again with the status it was made for.
 for(const d of form.querySelectorAll('.date-field[data-guess]')){if($('#field-'+d.dataset.date).value===d.dataset.guess)entryDate(d,'');delete d.dataset.guess}
 const key=ENTRY_TODAY[statusBase(value)],d=key&&form.querySelector(`[data-date=${key}]`),saved=form.item?.attrs.status||'';
 if(d&&!$('#field-'+key).value&&value!==saved){entryDate(d,localDate());d.dataset.guess=localDate()}
 $('#entry-error').textContent='';entryAsks();if(was!==value)entryTouched();else entrySync();
}
function entryDate(box,day){box.querySelector('.date-mode').value='day';box.querySelector('.date-day').value=day;dateRead(box);dateSync();dateUnsure(box)}
// One box for a date. The month, the year and the rest are behind "Not sure of the day?".
function dateUnsure(box,open){const mode=box.querySelector('.date-mode'),show=open??mode.value!=='day';mode.hidden=!show;const b=box.querySelector('.date-unsure');if(b)b.hidden=show}

// ---- what every folded line says, and the top of the form
function entrySync(){
 const form=$('#entry-form')||draft?.box.querySelector?.('#entry-form');if(!form)return;const q=s=>form.querySelector(s),v=k=>String(q('#field-'+k)?.value||'').trim(),type=form.dataset.type,asked=new Set([...form.querySelectorAll('.entry-asks [data-field]')].map(x=>x.dataset.field)),out=k=>!asked.has(k)&&v(k);
 const title=q('#edit-title').value.trim(),kind=v('platform');q('#entry-title').textContent=title||'No title yet';const facts=[v('genre').split(/[,;/|]/)[0].trim(),v('year'),v('creator')].filter(x=>x&&x!=='0').join(', ');q('.entry-line').textContent=[facts,kind?type==='games'?`On ${kind}`:kind:''].filter(Boolean).join('. ');
 const says=(k,list,none)=>{const s=q(`[data-fold=${k}] .fold-says`);if(s){const t=list.filter(Boolean).join(', ');s.textContent=t||none;s.classList.toggle('none',!t)}},links=v('links').split('\n').filter(x=>x.trim()).length,stars=numericGameRating(v('rating'));
 says('notes',[v('notes')&&'Notes',v('review')&&'Review',v('quote')&&'Quote',links&&`${links} ${links===1?'link':'links'}`,out('rating')&&(stars?`${stars} ${stars===1?'star':'stars'}`:'A rating')],'Nothing yet');
 const known=['genre','platform','year','creator'].map(k=>k==='platform'||v(k)!=='0'?v(k):''),more=form.fields.about?.all.filter(f=>!['title','scope','genre','platform','year','creator'].includes(f.dataset.field)&&!f.hidden&&v(f.dataset.field)).length;says('about',[type==='shows'&&formScope()==='One season'&&v('series_number')&&'Season '+v('series_number'),...known,more&&`${more} more`],'Nothing yet');
 const date=(k,w)=>out(k)&&`${w} ${labelDate(v(k))}`,amount=out('length')&&type!=='books'?`${fmt(Number(v('length')))} ${isOwn(type)?amountUnit(type,Number(v('length'))):Number(v('length'))===1?'hour':'hours'}`:'';says('dates',[date('start_date',dateWord(type,'start_date')||'Started'),date('completed_date',dateWord(type,'completed_date').toLowerCase()||'finished'),date('stopped_date',dateWord(type,'stopped_date').toLowerCase()||'stopped'),date('release_date','out'),amount,out('progress_percent')&&v('progress_percent')+'%'].map((x,n,all)=>x&&all.findIndex(Boolean)===n?String(x)[0].toUpperCase()+String(x).slice(1):x),[...asked].some(k=>k.endsWith('_date')&&v(k))?'See above':'None yet');
 says('buying',['ownership','subscription','cost','installation_size'].map(v),'Nothing yet');
 const pics={};for(const k of ['cover','hero']){const box=q(`[data-pic=${k}]`);if(!box)continue;const file=q('#edit-'+k).files[0],gone=q('#remove-'+k).checked,src=file?form.pics[k+'New']||(form.pics[k+'New']=URL.createObjectURL(file)):gone?'':form.pics[k];pics[k]=src;const at=box.querySelector('.pic-view');if(at.dataset.src!==src||!at.childNodes.length){at.dataset.src=src;at.innerHTML=src?`<img src="${H(src)}" alt="${k==='cover'?'Cover':'Wallpaper'}">`:`<span>${k==='cover'?typeMark(type):'None'}</span>`}box.querySelector('[data-pic-remove]').hidden=!src;box.querySelector('[data-pic-change]').textContent=src?'Change':'Add one'}
 says('pictures',[[pics.cover&&'Cover',pics.hero&&(pics.cover?'wallpaper':'Wallpaper')].filter(Boolean).join(' and ')],'None yet');
 const small=q('.entry-cover');if(small.dataset.src!==(pics.cover||'')||!small.childNodes.length){small.dataset.src=pics.cover||'';small.innerHTML=pics.cover?`<img src="${H(pics.cover)}" alt="">`:`<span>${typeMark(type)}</span>`}
 const guide=q('#edit-walkthrough')?.files[0];says('guide',[guide?'Ready to be saved':q('.guide-now')?.dataset.says||(form.item?.walkthrough_file?'Yes':'')||(v('episode_guide_url')||v('walkthrough_url'))&&'A web page'],'None yet');const fresh=q('.guide-new');if(fresh)fresh.hidden=!guide;
}
function entryOpen(k,focus){const d=$(`[data-fold=${k}]`);if(d){for(const x of document.querySelectorAll('.entry-fold[open]'))if(x!==d)x.open=false;d.open=true;d.scrollIntoView({block:'nearest'})}if(focus)$(focus)?.focus()}
// The fold a box is in now, or none when it's among what the status asks.
function entryPlace(sel){return [$(sel)?.closest('.entry-fold')?.dataset.fold||'',sel]}
function entryProblem(text,fold,focus){$('#entry-error').textContent=text;if(fold)entryOpen(fold,focus);else if(focus)$(focus)?.focus()}

// ---- its guide
function entryGuide(){const form=$('#entry-form'),id=+form.dataset.itemId||0,title=$('#edit-title').value.trim();const platform=$('#field-platform')?.value.trim()||'';id&&!form.dataset.touched?closeModal():parkDraft(true);title||id?agPick({item:id,title,platform}):navigate('guides')}
function entryItem(item){const at=state.items.findIndex(x=>x.id===item.id);if(at>=0)state.items[at]=item;const form=$('#entry-form');if(form?.item?.id===item.id){form.item=item;const now=form.querySelector('.guide-now');const box=document.createElement('div');box.innerHTML=guideBox(item,item.type);now.replaceWith(box.querySelector('.guide-now'));entrySync()}}
async function guideAgain(id){
 const t=await api(`/items/${id}/again`),w=Again.words(t),html=`${w.choice?`<div class="ask-choice" role="radiogroup" aria-label="What about those">${w.choice.map(([v,l,s],n)=>`<label><input type="radio" name="ask-again" value="${v}" ${n?'':'checked'}><span><b>${H(l)}</b><small>${H(s)}</small></span></label>`).join('')}</div>`:''}${w.how?`<details><summary>${H(w.how.title)}</summary><ul>${w.how.lines.map(l=>`<li>${H(l)}</li>`).join('')}</ul>${w.how.link?externalLink(w.how.link[1],w.how.link[0]):''}</details>`:''}<p class="small muted">${H(w.small)}</p>`;
 const {value,choice}=await askBox({title:w.title,text:w.say,html,buttons:[[w.go,'go','button-primary'],['Cancel','no']]});if(value!=='go')return;
 const r=await api(`/items/${id}/again`,{method:'POST',body:JSON.stringify({do:'start',site:choice||w.site})});entryItem(r.item);if($('#modal-root').classList.contains('hidden'))render();toast('Started again. The guide’s Options can bring back what you had');loadFriends();
}
async function guideRemove(id){
 const {value}=await askBox({title:'Delete this guide?',text:[`Only the guide goes. ${state.items.find(x=>x.id===id)?.title||'The entry'} stays in your library. Your ticks are kept, in case you add the same guide again.`],buttons:[['Delete guide','go','button-danger'],['Keep it','no','button-primary']]});if(value!=='go')return false;
 const r=await api(`/items/${id}/walkthrough`,{method:'DELETE',body:'{}'});entryItem(r.item);toast('The guide is deleted');return true;
}

// ------------------------------------------------------------------ everything you can press in it
document.addEventListener('click',e=>{
 const form=$('#entry-form'),hit=s=>e.target.closest?.(s);let b;if(!form||!form.contains(e.target))return;
 if(b=hit('[data-set-status]'))entryStatus(b.dataset.setStatus);
 else if(b=hit('[data-status-more]')){for(const x of form.querySelectorAll('[data-more-status]'))x.hidden=false;b.hidden=true;form.querySelector('.status-own').hidden=false;form.querySelector('[data-more-status]')?.focus()}
 else if(b=hit('[data-star]')){const n=starAt(e,b);starSet(starNow()===n?0:n)}
 else if(b=hit('.date-unsure')){const box=b.closest('.date-field');dateUnsure(box,true);box.querySelector('.date-mode').focus()}
 else if(b=hit('[data-pic-change]')){const box=b.closest('.pic').querySelector('.pic-change');box.hidden=!box.hidden;b.setAttribute('aria-expanded',String(!box.hidden));if(!box.hidden)box.querySelector('button').focus()}
 else if(b=hit('[data-pic-file]'))$('#edit-'+b.dataset.picFile).click();
 else if(b=hit('[data-pic-remove]')){const k=b.dataset.picRemove;$('#edit-'+k).value='';pictureNew(form,k);$('#remove-'+k).checked=true;const art=b.closest('.pic').querySelector('.art-box');if(art)artChosen(art,null);entryTouched();b.closest('.pic').querySelector('[data-pic-change]').focus()}
 else if(hit('[data-entry-guide]'))entryGuide();
 else if(b=hit('[data-guide-again]'))busyButton(b,()=>guideAgain(+form.dataset.itemId));
 else if(b=hit('[data-guide-remove]'))busyButton(b,()=>guideRemove(+form.dataset.itemId));
 else if(hit('[data-category-toggle],[data-category-add]'))setTimeout(entryTouched);
});
const pictureNew=(form,k)=>{if(form.pics[k+'New']){URL.revokeObjectURL(form.pics[k+'New']);form.pics[k+'New']=''}};
document.addEventListener('picture',e=>{const form=$('#entry-form')||draft?.box.querySelector('#entry-form');if(form){pictureNew(form,e.detail);entrySync()}});
document.addEventListener('change',e=>{const form=e.target.closest?.('#entry-form'),k={'edit-cover':'cover','edit-hero':'hero'}[e.target.id];if(!form)return;if(k){pictureNew(form,k);const gone=form.querySelector('#remove-'+k);if(e.target.files.length)gone.checked=false}const d=e.target.closest('.date-field');if(d&&e.target.matches('.date-mode'))dateUnsure(d);entrySync()});
document.addEventListener('input',e=>{if(e.target.closest?.('#entry-form'))entrySync()});
document.addEventListener('pointermove',e=>{const s=e.pointerType==='mouse'&&e.target.closest?.('#stars [data-star]');if(s)starShow(starAt(e,s))});
document.addEventListener('pointerout',e=>{if(e.target.closest?.('#stars')&&!e.relatedTarget?.closest?.('#stars'))starShow(starNow())});
document.addEventListener('keydown',e=>{
 if(e.target.id==='stars'){const n=starNow(),to={ArrowRight:n+.5,ArrowUp:n+.5,ArrowLeft:n-.5,ArrowDown:n-.5,Home:0,End:5,Delete:0,Backspace:0}[e.key]??(/^[0-5]$/.test(e.key)?+e.key:null);if(to!==null){e.preventDefault();starSet(to)}return}
 const chips=e.target.closest?.('[role=radiogroup]');if(!chips||!e.target.matches('[data-set-status],[data-status-more]'))return;const step={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key];if(!step)return;e.preventDefault();const all=[...chips.querySelectorAll('button:not([hidden])')];all[(all.indexOf(e.target)+step+all.length)%all.length].focus();
});
// Older browsers don't close the others by themselves.
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('entry-fold')&&e.target.open)for(const x of document.querySelectorAll('.entry-fold[open]'))if(x!==e.target)x.open=false},true);

// ------------------------------------------------------------------ finished, but nobody knows when
const noDate=known=>state.items.filter(i=>isCompleted(i)&&!cardDate(i)&&(i.attrs.date_unknown==='yes')===known&&!state.samples?.includes(i.id));
const undated=()=>noDate(false);
const undatedSay=n=>`${fmt(n)} finished without a date, so ${n===1?'it isn’t':'they’re not'} in your rewind.`;
function undatedBar(stay){const n=undated().length,bar=`<div class="sample-banner undated" role="note"><div><b>${undatedSay(n)}</b><span>Add ${n===1?'it':'them'}? A month or a year will do.</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-undated>Add the dates</button><button type="button" class="subtle-link" data-undated-no>No thanks</button></div></div>`;return !n?'':stay?bar:passing('undated:'+n,bar)}
// At the very bottom of the rewind, for who changes their mind.
const undatedFoot=()=>{const n=noDate(true).length;return n?`<p class="small muted undated-foot">${fmt(n)} finished without a date ${n===1?'isn’t':'aren’t'} counted. <button type="button" class="subtle-link" data-undated="known">Add ${n===1?'the date':'dates'}</button></p>`:''};
// Kept with the entries themselves, so it's the same on every device. It can be put back from the bar that comes up, like any change to several at once.
const dateUnknown=ids=>changeMany({ids,completed_date:{how:'clear'}});
function undatedDialog(known){
 const list=noDate(known).sort((a,b)=>a.type.localeCompare(b.type)||a.title.localeCompare(b.title)).slice(0,300);
 openModal(`<div class="modal undated-modal" role="dialog" aria-modal="true" aria-labelledby="undated-title"><div class="modal-head"><div><div class="eyebrow">THE STORIES THAT MADE YOUR YEAR</div><h2 id="undated-title">When did you finish these?</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><p>Fill in what you know${known?', and leave the rest empty':'. What you leave empty is asked again later'}.</p><ul class="undated-list">${list.map(i=>{const p=state.known[i.id]?.played;return `<li data-undated-for="${i.id}">${cover(i,'lib-img')||`<span class="lib-img" aria-hidden="true">${typeMark(i.type)}</span>`}<div><b>${H(i.title)}</b><small>${H([names[i.type],seasonName(i)].filter(Boolean).join(' · '))}</small></div><input type="text" inputmode="numeric" maxlength="10" placeholder="2024 or 17/5/2024" aria-label="When you finished ${H(i.title)}">${p||!known?`<div class="undated-ways">${p?`<button type="button" class="subtle-link" data-undated-day="${H(p)}">The day I last played (${H(labelDate(p))})</button>`:''}${known?'':`<button type="button" class="subtle-link" data-undated-dunno aria-pressed="false" aria-label="I don’t know when I finished ${H(i.title)}">I don’t know</button>`}</div>`:''}</li>`}).join('')}</ul><div class="field-error" role="alert"></div><div class="make-actions"><button type="button" class="button button-primary" data-undated-save>Save</button>${known?'<button type="button" class="button button-outline" data-close="1">Cancel</button>':'<button type="button" class="button button-outline" data-undated-none>I don’t know any of these</button>'}</div></div>`);$('.undated-list input')?.focus();
}
// 2024, 5/2024, 17/5/2024 or 2024-05-17: however somebody writes it.
function looseDate(text){const t=text.trim(),p=t.split(/[-/. ]+/).map(Number);if(!t)return '';let y,m,d;if(p.some(Number.isNaN)||p.length>3)return null;if(p[0]>1000)[y,m,d]=p;else if(p.at(-1)>1000)[y,m,d]=p.reverse();else return null;if(y<1900||y>2100||m!==undefined&&!(m>=1&&m<=12)||d!==undefined&&!(d>=1&&d<=new Date(y,m,0).getDate()))return null;return [y,...[m,d].filter(x=>x!==undefined).map(x=>String(x).padStart(2,'0'))].join('-')}
document.addEventListener('click',async e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-undated]'))undatedDialog(b.dataset.undated==='known');
 else if(b=hit('[data-undated-no]'))busyButton(b,async()=>{const n=undated().length;await dateUnknown(undated().map(i=>i.id));render();toast(n===1?'It won’t be asked about again':'They won’t be asked about again')});
 else if(b=hit('[data-undated-none]'))busyButton(b,async()=>{await dateUnknown([...document.querySelectorAll('[data-undated-for]')].map(li=>+li.dataset.undatedFor));closeModal();render();toast('They won’t be asked about again')});
 else if(b=hit('[data-undated-dunno]')){const on=b.getAttribute('aria-pressed')!=='true',li=b.closest('li');b.setAttribute('aria-pressed',on);b.textContent=on?'✓ I don’t know':'I don’t know';li.classList.toggle('unknown',on);if(on)li.querySelector('input').value=''}
 else if(b=hit('[data-undated-day]')){const li=b.closest('li');li.querySelector('input').value=b.dataset.undatedDay.slice(0,10);if(li.classList.contains('unknown'))li.querySelector('[data-undated-dunno]').click(),li.querySelector('input').value=b.dataset.undatedDay.slice(0,10)}
 else if(b=hit('[data-undated-save]')){
  const slot=$('.undated-modal .field-error'),rows=[...document.querySelectorAll('[data-undated-for]')].map(li=>[+li.dataset.undatedFor,li.querySelector('input')]).filter(([,x])=>x.value.trim()),bad=rows.find(([,x])=>!looseDate(x.value));slot.textContent='';
  if(bad){slot.textContent='That isn’t a date. Write a year, such as 2024, or a day, such as 17/5/2024.';bad[1].focus();return}
  const dunno=[...document.querySelectorAll('[data-undated-for].unknown')].map(li=>+li.dataset.undatedFor).filter(id=>!rows.some(r=>r[0]===id));b.disabled=true;let done=0;try{for(const [id,x] of rows){const r=await api('/items/'+id,{method:'PATCH',body:JSON.stringify({attrs:{completed_date:looseDate(x.value)}})});state.items[state.items.findIndex(i=>i.id===id)]=r.item;done++}if(dunno.length)await dateUnknown(dunno);closeModal();render();toast(done?`${fmt(done)} ${done===1?'date':'dates'} added`:dunno.length?'They won’t be asked about again':'Nothing changed')}catch(x){slot.textContent=x.message;b.disabled=false}}
});
