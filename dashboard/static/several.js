// Add several at once: a list of titles, or many seasons of a show. Everything is shown first, then added in one press.
const SEV_ASK={games:'One game per line',books:'One book per line',movies:'One film per line',shows:'One show per line'};
const several={type:'',text:'',every:false,rows:[],busy:null,run:0,status:'Backlog',platform:'',categories:'',hidden:false,done:null,error:'',adding:false,sort:false};
const sevHit=r=>r.hits?.[r.pick]||null;
const sevHave=r=>sevHit(r)?.have||r.have||{whole:false,seasons:[]};
// What a line would add right now: [{title,season,year,length,id}]
function sevEntries(r){
 if(!r.on||r.loading||r.error)return [];const hit=sevHit(r),title=hit?.title||r.title,have=sevHave(r),id=hit?.id||'';if(!title)return [];
 if(several.type==='shows'&&r.how==='seasons')return [...r.chosen].filter(n=>!have.seasons.includes(n)).sort((a,b)=>a-b).map(n=>{const s=r.seasons.find(x=>x.number===n);return {title,season:n,year:s?.year||'',length:s?.hours||'',id}});
 return have.whole?[]:[{title,year:hit?.year||'',id}];
}
const sevAll=()=>{const seen=new Set();return several.rows.flatMap(sevEntries).filter(e=>{const k=e.title.toLowerCase()+'|'+(e.season??'');return seen.has(k)?false:seen.add(k)})};
function sevStart(type,title='',seasons=false){Object.assign(several,{sort:false,type,text:title,every:seasons,rows:[],busy:null,run:several.run+1,done:null,error:''});navigate('several');if(title)sevFind()}

function severalPage(){
 if(several.sort)Object.assign(several,{sort:false,rows:[],done:null,error:'',text:''});several.status||='Backlog';
 if(!names[several.type]||isOwn(several.type))several.type=builtIn()[0];
 const top=heading('Add several at once','Type or paste a list, check what was found, and add it all in one press.','✦ — ALL TOGETHER NOW —'),show=several.type==='shows';
 if(several.done)return `${top}<section class="panel make-part several-done"><div class="phone-ok" aria-hidden="true">✓</div><h2>${entries(several.done.added)} added</h2><p>${several.done.filling.left?'Covers and details are arriving now. You can carry on; the bar at the top shows how far it is.':'All set.'}${several.done.skipped?` ${fmt(several.done.skipped)} you already had.`:''}</p><div class="make-actions"><button type="button" class="button button-primary" data-to="${several.type}">See my ${names[several.type].toLowerCase()}</button><button type="button" class="button button-outline" data-sev-more>Add more</button><button type="button" class="button button-outline" data-sev-undo>Undo</button></div></section>`;
 return `${top}<section class="panel make-part"><h2>1. What are you adding?</h2><div class="where-tabs" role="radiogroup">${builtIn().map(t=>`<label><input type="radio" name="sev-type" value="${t}" ${several.type===t?'checked':''}><span>${names[t]}</span></label>`).join('')}</div>
 <label for="sev-text">${SEV_ASK[several.type]}</label><textarea id="sev-text" rows="6" maxlength="20000" spellcheck="false" placeholder="${show?'Harbour Lights\nNight Ferry 1-5\nThe Long Tide all seasons':'Lanterns of Vell\nPaper Comets\nSalt Road'}">${H(several.text)}</textarea>
 ${show?`<p class="small muted">Put seasons after the name if you like: <b>1-5</b>, <b>season 3</b>, <b>1, 4, 7</b> or <b>all seasons</b>. You can also tick them below.</p><label class="tick"><input type="checkbox" id="sev-every" ${several.every?'checked':''}><span><b>Every season separately.</b> Each season of each show becomes its own entry.</span></label>`:''}
 <div class="make-actions"><button type="button" class="button button-primary" id="sev-find">${several.rows.length?'Look again':'Find them'}</button></div></section><div id="sev-results">${sevResults()}</div>`;
}
function sevResults(){
 if(!several.rows.length)return several.error?`<p class="field-error" role="alert">${H(several.error)}</p>`:'';
 const n=sevAll().length,waiting=several.rows.filter(r=>r.loading).length;
 return `<section class="panel make-part"><h2>2. Is this right?</h2>${waiting?`<p class="phone-wait sev-wait" role="status"><span class="phone-spin" aria-hidden="true"></span>Looking up ${fmt(several.rows.length-waiting+1)} of ${fmt(several.rows.length)}…</p>`:''}<ul class="sev-rows">${several.rows.map(sevRow).join('')}</ul></section>
 <section class="panel make-part"><h2>3. The same for all of them</h2><p class="small muted">Not the same? <button type="button" class="subtle-link" data-sev-sort>Say it for each one</button>: ${H(waitName(several.type))}, ${H(sortSeen(several.type).toLowerCase())}, or not for you.</p><div class="form-grid" id="sev-shared"><div class="form-field"><label for="sev-status">Status</label><select id="sev-status">${allStatuses(several.type).map(s=>`<option ${s===several.status||statusBase(s)==='Wishlist'&&statusBase(several.status)==='Wishlist'?'selected':''}>${H(s)}</option>`).join('')}</select></div><div class="form-field"><label for="sev-platform">${several.type==='books'?'Format':several.type==='games'?'Platform':'Where you watch'} (optional)</label><input id="sev-platform" maxlength="200" value="${H(several.platform)}" placeholder="${H(HINTS.platform[several.type]||'')}"></div>${categoryField(several.categories)}${feature('friends')?`<label class="tick wide"><input type="checkbox" id="sev-private" ${several.hidden?'checked':''}><span>${mark('lock')} Private. Your friends don’t see them.</span></label>`:''}</div></section>
 <div class="sev-bar"><span>${n?`<b>${entries(n)}</b>, each with the first cover that is found`:'Nothing to add yet'}</span><button type="button" class="button button-primary" id="sev-add" ${n&&!waiting&&!several.adding?'':'disabled'}>${several.adding?'Adding…':`Add ${n?entries(n):'them'}`}</button></div>${several.error?`<p class="field-error" role="alert">${H(several.error)}</p>`:''}`;
}
function sevSeasons(r,i){
 const have=sevHave(r);
 const listed=r.seasons.length?r.seasons:[...r.chosen].sort((a,b)=>a-b).map(n=>({number:n}));
 return `<div class="where-tabs sev-how" role="radiogroup" aria-label="How to add ${H(r.title)}"><label><input type="radio" name="sev-how-${i}" data-sev-how="${i}" value="whole" ${r.how==='whole'?'checked':''}><span>The whole show</span></label><label><input type="radio" name="sev-how-${i}" data-sev-how="${i}" value="seasons" ${r.how==='seasons'?'checked':''}><span>Season by season</span></label></div>${r.how!=='seasons'?'':r.busy?'<p class="small muted">Getting the seasons…</p>':`<div class="sev-seasons">${listed.map(s=>{const got=have.seasons.includes(s.number);return `<label class="sev-season ${got?'got':''}" title="${got?'You have this one':[s.year,s.episodes?s.episodes+' episodes':'',s.hours?hoursText(s.hours):''].filter(Boolean).join(', ')}"><input type="checkbox" data-sev-season="${i}:${s.number}" ${!got&&r.chosen.has(s.number)?'checked':''} ${got?'disabled':''}><span>${s.number}${got?' ✓':''}</span></label>`}).join('')}</div>${r.seasons.length?`<p class="small"><button type="button" class="subtle-link" data-sev-every="${i}">All ${fmt(r.seasons.length)}</button> · <button type="button" class="subtle-link" data-sev-none="${i}">None</button>${have.seasons.length?` · <span class="muted">✓ you have already</span>`:''}</p>`:`<label class="sev-typed">Which seasons? <input data-sev-typed="${i}" placeholder="1-5" maxlength="60" value="${H(r.typed||'')}"></label>`}`}`;
}
function sevRow(r,i){
 if(r.loading)return `<li class="sev-row waiting"><span class="sev-thumb" aria-hidden="true"></span><div><b>${H(r.line)}</b><small>${r.started?'Looking…':'Waiting'}</small></div></li>`;
 if(r.error)return `<li class="sev-row"><span class="sev-thumb" aria-hidden="true">!</span><div><b>${H(r.line)}</b><small class="field-error">${H(r.error)}</small><button type="button" class="subtle-link" data-sev-again="${i}">Try again</button></div></li>`;
 const hit=sevHit(r),have=sevHave(r),show=several.type==='shows',thumb=hit?.thumb?`<img class="sev-thumb" src="${H(hit.thumb)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:`<span class="sev-thumb" aria-hidden="true">${typeMark(several.type)}</span>`,facts=hit?[hit.year,hit.about].filter(Boolean).join(' · '):'Not found. It’s added with just the title.';
 const others=r.hits.length>1?`<label class="sev-other">Not this one? <select data-sev-pick="${i}" aria-label="Choose another match for ${H(r.line)}">${r.hits.map((h,n)=>`<option value="${n}" ${n===r.pick?'selected':''}>${H(h.title)}${h.year?` (${H(h.year)})`:''}${h.about?`, ${H(h.about)}`:''}</option>`).join('')}<option value="-1" ${r.pick<0?'selected':''}>None of these, just the title</option></select></label>`:'';
 return `<li class="sev-row ${r.on?'':'off'}">${thumb}<div><label class="tick"><input type="checkbox" data-sev-on="${i}" ${r.on?'checked':''}><span><b>${H(hit?.title||r.title)}</b></span></label><small>${H(facts)}</small>${have.whole&&(!show||r.how==='whole')?'<small class="have-it">✓ You have it already</small>':''}${others}${show?sevSeasons(r,i):''}</div></li>`;
}
// The page is drawn again after every change, and what had the focus keeps it.
const sevShow=()=>{const box=$('#sev-results');if(!box||!['several','sort-list'].includes(state.page))return;const now=document.activeElement,at=now?.id?'#'+CSS.escape(now.id):[...now?.attributes||[]].filter(a=>/^data-(sev|sort)-/.test(a.name)).map(a=>`[${a.name}="${CSS.escape(a.value)}"]${now.type==='radio'?`[value="${now.value}"]`:''}`)[0];box.innerHTML=several.sort?sortRows():sevResults();if(at)box.querySelector(at)?.focus({preventScroll:true})};
const sevNumbers=text=>{const out=new Set();for(const [,a,b] of String(text).matchAll(/(\d{1,3})(?:\s*(?:-|–|to)\s*(\d{1,3}))?/g)){let x=+a,y=+(b||a);if(y<x)[x,y]=[y,x];for(let n=x;n<=y;n++)out.add(n)}return out};
async function sevLook(r){
 r.started=true;sevShow();
 try{
  const f=await api('/several/find',{method:'POST',body:JSON.stringify({type:several.type,line:r.line})});
  Object.assign(r,{title:f.title,hits:f.hits,pick:f.hits.length?0:-1,seasons:f.seasons,have:f.have,wanted:f.wanted,error:''});
  r.how=several.type==='shows'&&(f.wanted||several.every)?'seasons':'whole';sevChoose(r);
 }catch(e){r.error=e.message}
 r.loading=false;
}
function sevChoose(r){const all=r.seasons.map(s=>s.number);r.chosen=new Set(Array.isArray(r.wanted)?(all.length?r.wanted.filter(n=>all.includes(n)):r.wanted):all)}
async function sevFind(){
 const lines=several.text.split('\n').map(l=>l.trim()).filter(Boolean),run=++several.run;several.error='';several.done=null;
 if(!lines.length){several.rows=[];several.error='Type at least one title first.';render();return}
 several.rows=lines.slice(0,100).map(line=>({line,title:line,on:true,loading:true,hits:[],seasons:[],chosen:new Set(),pick:-1,how:'whole'}));if(lines.length>100)several.error='Only the first 100 lines are looked up. Do the rest afterwards.';
 render();$('#sev-results')?.scrollIntoView({behavior:'smooth',block:'nearest'});
 for(const r of several.rows){if(run!==several.run)return;await sevLook(r);if(run!==several.run)return;sevShow()}
}
async function sevAdd(){
 several.adding=true;several.error='';sevShow();
 try{
  several.done=await api('/several',{method:'POST',body:JSON.stringify({type:several.type,status:several.status,platform:several.platform,categories:$('#sev-shared [name=categories]')?.value||several.categories,private:several.hidden,entries:sevAll()})});
  Object.assign(several,{rows:[],text:'',every:false,hidden:false});takeItems(await api('/items'));sevJob=several.done.filling;sevWatch();
 }catch(e){several.error=e.message}
 several.adding=false;if(state.page==='several')render();
}
// ---- the covers coming in, in the bar at the top
let sevJob=null,sevTimer=0;
async function sevWatch(first=false){
 clearTimeout(sevTimer);if(first||!sevJob)try{sevJob=await api('/several/filling')}catch{}
 jobBar();if(!sevJob?.left)return;
 sevTimer=setTimeout(async()=>{
  try{const now=await api('/several/filling'),moved=now.left!==sevJob.left;sevJob=now;
   if(moved){takeItems(await api('/items'));if(listPage())renderResults();else if(!now.left&&['home','several'].includes(state.page))render()}
   if(moved&&!now.left)toast(now.none?`Done. ${entries(now.none)} without a cover`:'All covers are in')}catch{}
  sevWatch()},document.hidden?8000:2000);
}
function sevBar(){
 const f=sevJob;if(!f?.left)return '';const total=Math.max(f.total||0,f.left),pct=Math.round(100*(total-f.left)/total);
 return `<div class="job"><span><b>Covers and details</b> ${fmt(total-f.left)} of ${entries(total)}${f.stuck?' · Waiting for an answer from the internet. It tries again by itself.':''}</span><span class="job-track" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="Covers and details"><i style="width:${Math.max(pct,2)}%"></i></span><b class="job-pct">${pct}%</b></div>`;
}

document.addEventListener('input',e=>{const t=e.target;if(t.id==='sev-text')several.text=t.value;else if(t.id==='sev-platform')several.platform=t.value});
document.addEventListener('change',async e=>{
 const t=e.target,d=t.dataset||{},row=n=>several.rows[+n];
 if(t.name==='sev-type'){several.type=t.value;several.rows=[];several.run++;several.error='';render();return}
 if(t.id==='sev-every'){several.every=t.checked;for(const r of several.rows)if(!r.loading&&!r.error){r.how=t.checked?'seasons':'whole';if(t.checked){r.wanted=null;sevChoose(r)}}sevShow();return}
 if(t.id==='sev-status'){several.status=t.value;return}
 if(t.id==='sev-private'){several.hidden=t.checked;return}
 if(d.sevOn!==undefined)row(d.sevOn).on=t.checked;
 else if(d.sevHow!==undefined)row(d.sevHow).how=t.value;
 else if(d.sevSeason!==undefined){const [i,n]=d.sevSeason.split(':').map(Number);t.checked?row(i).chosen.add(n):row(i).chosen.delete(n)}
 else if(d.sevTyped!==undefined){row(d.sevTyped).typed=t.value;row(d.sevTyped).chosen=sevNumbers(t.value)}
 else if(d.sevPick!==undefined){
  const r=row(d.sevPick);r.pick=+t.value;if(several.type==='shows'){r.seasons=[];r.chosen=new Set();const hit=sevHit(r);
   if(hit){r.busy=true;sevShow();try{r.seasons=(await api('/several/seasons?id='+encodeURIComponent(hit.id))).seasons}catch(x){toast(x.message,true)}r.busy=false}sevChoose(r)}
 }else return;
 several.categories=$('#sev-shared [name=categories]')?.value??several.categories;sevShow();
});
document.addEventListener('click',async e=>{
 const hit=s=>e.target.closest?.(s);let b;const keep=()=>{several.categories=$('#sev-shared [name=categories]')?.value??several.categories};
 if(hit('#sev-find')){keep();sevFind()}
 else if(hit('#sev-add')){keep();sevAdd()}
 else if(b=hit('[data-sev-every]')){keep();const r=several.rows[+b.dataset.sevEvery];r.chosen=new Set(r.seasons.map(s=>s.number));sevShow()}
 else if(b=hit('[data-sev-none]')){keep();several.rows[+b.dataset.sevNone].chosen=new Set();sevShow()}
 else if(b=hit('[data-sev-again]')){const r=several.rows[+b.dataset.sevAgain];r.loading=true;r.error='';await sevLook(r);sevShow()}
 else if(hit('[data-sev-sort]')){several.sort=true;for(const r of several.rows)Object.assign(r,{on:true,say:isNo(several.type,sevHit(r)?.title||r.title)?'no':'',stars:0});navigate('sort-list');scrollTo({top:0})}
 else if(hit('[data-sev-more]')){several.done=null;render()}
 else if(b=hit('[data-sev-undo]'))busyButton(b,async()=>{const r=await api('/import/undo',{method:'POST',body:'{}'});several.done=null;sevJob=null;takeItems(await api('/items'));await sevWatch(true);render();toast(`${entries(r.removed)} removed${r.kept?`. ${fmt(r.kept)} you changed since stayed`:''}`)});
 else if(b=hit('[data-sev-open]')){const title=$('#edit-title')?.value.trim()||'',type=b.dataset.sevOpen;closeModal();sevStart(type,type==='shows'&&title?title:'',type==='shows'&&Boolean(title))}
});
