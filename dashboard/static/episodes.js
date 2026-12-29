/* Your Media Dashboard: episode guides for shows. The list is fetched by episodes.py on this PC; this is the page around it. */
'use strict';
const freshEpisodes=()=>({q:'',hits:null,show:null,how:'whole',seasons:[],specials:false,fresh:true,target:'',watched:false,busy:'',error:'',done:null});
let ep=freshEpisodes(),epRun=0;

// ---- what comes next, in words. The two candidates come from the guide; which one counts depends on today.
function ordinal(n){return n+(n%10===1&&n!==11?'st':n%10===2&&n!==12?'nd':n%10===3&&n!==13?'rd':'th')}
const dueDay=value=>{const d=new Date(value+'T12:00:00');return `${d.toLocaleDateString('en-GB',{weekday:'long'})} ${ordinal(d.getDate())} ${d.toLocaleDateString('en-GB',{month:'long'})} ${d.getFullYear()}`};
const episodeOut=e=>e.out?true:!e.date?false:e.from&&Number.isFinite(Date.parse(e.from))?Date.now()>=Date.parse(e.from):localDate()>=e.date;
const ownEpisodes=i=>Boolean(i?.walkthrough_file&&Array.isArray(i.guide_progress?.next));
function nextEpisode(i){
 if(!ownEpisodes(i))return '';const p=i.guide_progress,e=p.next.find(episodeOut)||p.next[0];
 if(!e)return p.ended?'All episodes watched':'You’re up to date. No new episode announced yet';
 const name=e.n===null?'':` · S${e.s} E${e.n}`;
 if(episodeOut(e))return `${e.n===null?'A special':`S${e.s} E${e.n}`} is available`;
 return !e.date?'Next episode: date not announced yet':e.date<=localDate()?`Next episode due today${name}`:`Next episode due ${dueDay(e.date)}`;
}

// The same on a home page card, where one that's out can be ticked straight away.
function nextEpisodeLine(i){
 const p=i.guide_progress,e=p.next.find(episodeOut)||p.next[0];
 if(!e||!episodeOut(e)||!e.id)return `<p class="next-episode">${H(nextEpisode(i))}</p>`;
 return `<label class="tick next-tick" title="${H(e.title||'')}"><input type="checkbox" data-ep-tick="${i.id}" data-ep-id="${H(e.id)}"><span><b>${e.n===null?'A special':`Episode ${e.n}`}</b>${e.s&&e.n!==null&&!seasonName(i)?` of season ${e.s}`:''} is available. Mark it?</span></label>`;
}

// ---- starting
function episodesFor(id){
 const i=state.items.find(x=>x.id===id);if(!i)return;parkDraft(true)||closeModal();const maze=String(i.attrs.links||'').match(/tvmaze\.com\/shows\/(\d{1,9})/)?.[1],season=isSeason(i.attrs)&&/^\d{1,4}$/.test(String(i.attrs.series_number||'').trim())?+i.attrs.series_number:null;
 ep={...freshEpisodes(),q:i.title,target:String(id),how:season===null?'whole':'some',seasons:season===null?[]:[season],watched:isCompleted(i)};
 navigate('episodes');maze?epPick(maze):epSearch();
}
async function epSearch(){
 const q=ep.q.trim(),run=++epRun;if(!q){ep.error='Type the name of the show.';return epShow()}
 ep={...ep,busy:'Looking on TVmaze…',error:'',hits:null,show:null,done:null};epShow();
 try{
  const r=await api('/several/find',{method:'POST',body:JSON.stringify({type:'shows',line:q})});if(run!==epRun)return;
  ep.hits=r.hits;if(Array.isArray(r.wanted)&&r.wanted.length){ep.how='some';ep.seasons=r.wanted}
  if(!r.hits.length)return epShow({busy:'',error:'TVmaze has no show by that name. Check the spelling, or try fewer words.'});
  // One with exactly that name is almost always the one. The others stay a click away.
  if(sameWords(r.hits[0].title)===sameWords(r.title)||r.hits.length===1)return epPick(r.hits[0].id);epShow({busy:''});
 }catch(e){if(run===epRun)epShow({busy:'',error:e.message})}
}
async function epPick(id){
 const run=++epRun;ep={...ep,busy:'Getting the seasons…',error:'',done:null};epShow();
 try{
  const show=await api('/episodes/look',{method:'POST',body:JSON.stringify({id:String(id)})});if(run!==epRun)return;const have=show.seasons.map(s=>s.number);
  ep.show=show;ep.seasons=ep.seasons.filter(n=>have.includes(n));if(ep.how==='some'&&!ep.seasons.length)ep.how='whole';
  if(ep.target==='draft'&&!draftFor('shows'))ep.target='';
  if(!ep.target){const mine=totals('shows').filter(i=>sameWords(i.title)===sameWords(show.title));ep.target=mine.length===1?String(mine[0].id):''}
  epShow({busy:''});
 }catch(e){if(run===epRun)epShow({busy:'',error:e.message})}
}
function epShow(more={}){Object.assign(ep,more);if(state.page==='episodes'){if($('#ep-q'))ep.q=$('#ep-q').value;render()}}

// ---- the page
const epChosen=()=>ep.show?ep.show.seasons.filter(s=>ep.how==='whole'||ep.seasons.includes(s.number)):[];
function episodesPage(){
 const top=heading('Make an episode guide','Every episode on one page, with its date and a short description. Tick them off as you watch.','✦ — GUIDES —'),shows=totals('shows').map(i=>i.title);
 const s=ep.show,others=ep.hits&&(!s||ep.more)?ep.hits:null,chosen=epChosen(),count=chosen.reduce((n,x)=>n+x.episodes,0)+(s&&ep.specials?s.specials:0),later=chosen.reduce((n,x)=>n+x.episodes-x.out,0);
 const mine=totals('shows').slice().sort((a,b)=>a.title.localeCompare(b.title)),target=mine.find(i=>String(i.id)===ep.target);
 return `${top}<div id="episodes" class="make-form">
 <section class="panel make-part"><h2>1. The show</h2><form id="ep-find"><label for="ep-q">Name</label><div class="inline-form"><input id="ep-q" maxlength="150" list="ep-shows" value="${H(ep.q)}" placeholder="Start typing" autocomplete="off" required><datalist id="ep-shows">${[...new Set(shows)].sort((a,b)=>a.localeCompare(b)).map(t=>`<option value="${H(t)}">`).join('')}</datalist><button class="button button-primary" type="submit">Find it</button></div></form>
  ${ep.busy?`<p class="guide-look" role="status"><i aria-hidden="true"></i>${H(ep.busy)}</p>`:''}${ep.error?`<p class="field-error" role="alert">${H(ep.error)}</p>`:''}
  ${s&&!ep.busy?`<div class="ep-show">${s.thumb?`<img src="${H(s.thumb)}" alt="" referrerpolicy="no-referrer">`:`<span class="ep-blank" aria-hidden="true">${typeMark('shows')}</span>`}<div><b>${H(s.title)}</b><span>${[s.year,s.about,s.status].filter(Boolean).map(H).join(' · ')}</span>${ep.hits?.length>1?`<button type="button" class="subtle-link" data-ep="other">${ep.more?'Keep this one':'Not this one?'}</button>`:''}</div></div>`:''}
  ${others&&!ep.busy?`<ul class="retro-hits ep-hits">${others.map(h=>`<li><button type="button" data-ep-pick="${H(h.id)}">${h.thumb?`<img src="${H(h.thumb)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:''}<b>${H(h.title)}</b><span>${[h.year,h.about].filter(Boolean).map(H).join(' · ')}</span></button></li>`).join('')}</ul>`:''}</section>
 ${s&&!ep.busy?`<section class="panel make-part"><h2>2. What goes in</h2><div class="where-tabs" role="radiogroup" aria-label="What goes in">${[['whole','The whole show'],['some','Some seasons']].map(([k,l])=>`<label><input type="radio" name="ep-how" value="${k}" ${ep.how===k?'checked':''}><span>${l}</span></label>`).join('')}</div>
  ${ep.how==='some'?`<div class="ep-seasons">${s.seasons.map(x=>`<label class="tick"><input type="checkbox" data-ep-season="${x.number}" ${ep.seasons.includes(x.number)?'checked':''}><span><b>${x.number?'Season '+x.number:'Specials'}</b> · ${[x.year,`${fmt(x.episodes)} ${x.episodes===1?'episode':'episodes'}`].filter(Boolean).join(' · ')}</span></label>`).join('')}</div>`:`<p>${s.seasons.length===1?'One season':fmt(s.seasons.length)+' seasons'}. New ones are added when they’re announced.</p>`}
  ${s.specials?`<label class="tick"><input type="checkbox" id="ep-specials" ${ep.specials?'checked':''}><span><b>Specials too.</b> ${fmt(s.specials)} in all. They count towards your total.</span></label>`:''}
  <label class="tick"><input type="checkbox" id="ep-fresh" ${ep.fresh?'checked':''}><span><b>Keep the list up to date.</b> While you’re watching it, your dashboard asks TVmaze for new episodes and dates once a day.</span></label></section>
 <section class="panel make-part"><h2>3. Make it</h2><p><b>${fmt(count)}</b> ${count===1?'episode':'episodes'}${later?`, of which <b>${fmt(later)}</b> ${later===1?'isn’t':'aren’t'} out yet`:''}.</p><label class="import-type">Save it to <select id="ep-target">${draftFor('shows')?`<option value="draft" ${ep.target==='draft'?'selected':''}>${H(draftTitle())}, which you’re adding</option>`:''}<option value="" ${target||ep.target==='draft'?'':'selected'}>A new show in my backlog</option>${mine.map(i=>`<option value="${i.id}" ${i===target?'selected':''}>${H(i.title)}${seasonName(i)?', '+H(seasonName(i).toLowerCase()):''}</option>`).join('')}</select></label>
  <label class="tick"><input type="checkbox" id="ep-watched" ${ep.watched?'checked':''}><span><b>I’ve seen all of these.</b> Ticks everything that’s out.</span></label>
  <div class="make-actions"><button type="button" class="button button-primary" data-ep="save" ${count?'':'disabled'}>Make my episode guide</button><button type="button" class="button button-outline" data-ep="download" ${count?'':'disabled'}>↓ Download it instead</button></div><div class="field-error" id="ep-error" role="alert"></div>
  <div class="before-you-start"><b>This may contain inaccuracies.</b><p>Everything comes from ${ext('https://www.tvmaze.com/shows/'+s.id,'TVmaze')}, with some descriptions from Wikipedia. Both are written by volunteers. If a date matters to you, check it yourself.</p></div></section>`:''}
 ${ep.done?`<div class="make-note good" id="ep-done"><b>✓ ${H(ep.done.text)}</b><p>${ep.done.id?`<a class="button button-primary" href="/walkthrough/${ep.done.id}" target="_blank" rel="noopener">Open it ↗</a>`:'To use it later, open the show and choose <b>I have one</b>.'}</p></div>`:''}</div>`;
}
const epChoice=()=>({id:ep.show.id,seasons:ep.how==='whole'?'all':ep.seasons,specials:ep.specials,fresh:ep.fresh});
const draftFor=type=>draft&&!draft.id&&draft.type===type;
async function epSave(){
 if(ep.target==='draft'&&draftFor('shows')){
  if(ep.how==='some'&&!ep.seasons.length)throw Error('Tick at least one season.');const r=await api('/episodes/page',{method:'POST',body:JSON.stringify(epChoice())}),watched=ep.watched;ep=freshEpisodes();navigate('shows');
  return draftGuide(new File([r.html],r.file,{type:'text/html'}),{watched});
 }
 const item=state.items.find(i=>String(i.id)===ep.target);if(ep.how==='some'&&!ep.seasons.length)throw Error('Tick at least one season.');
 if(item?.walkthrough_file&&!confirm(`${item.title} already has an episode guide. Replace it?${ownEpisodes(item)?' If it’s for the same show, your ticks stay.':''}`))return;
 const r=await api('/episodes/save',{method:'POST',body:JSON.stringify({...epChoice(),item:item?item.id:null,watched:ep.watched})}),n=state.items.findIndex(i=>i.id===r.item.id);
 if(n<0)state.items.unshift(r.item);else state.items[n]=r.item;ep.target=String(r.item.id);ep.done={id:r.item.id,text:`${r.item.title} has its episode guide: ${fmt(r.count)} ${r.count===1?'episode':'episodes'}.`};
 epShow();$('#ep-done')?.scrollIntoView({block:'center'});if(draft&&draft.id===r.item.id)draftGuide(null,{saved:true});if(r.added)watchFilling(true);
 // Its own wallpaper if the entry has one, otherwise the first from the artwork search. Changeable inside the guide.
 if(r.art_wanted)GuideArt.auto({id:r.item.id,name:ep.show.title,type:'shows',maze:ep.show.id,wall:r.item.hero||'',csrf:state.csrf}).then(ok=>{if(ok)toast('Artwork added to the guide')}).catch(()=>{});
}
function episodesClick(e){
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-make-episodes]')){const form=$('#entry-form'),id=+b.dataset.makeEpisodes;if(id)episodesFor(id);else{const q=form?$('#edit-title').value.trim():'',a=form?Object.fromEntries(new FormData(form)):{},n=a.scope==='One season'&&/^\d{1,4}$/.test(String(a.series_number||'').trim())?+a.series_number:null;parkDraft(true)||closeModal();ep={...freshEpisodes(),q,target:draft?.wantsGuide?'draft':'',how:n===null?'whole':'some',seasons:n===null?[]:[n],watched:statusBase(a.status)==='Completed'};navigate('episodes');if(q)epSearch()}return true}
 if(b=hit('[data-renew-episodes]')){busyButton(b,async()=>{const r=await api('/episodes/fresh',{method:'POST',body:JSON.stringify({item:+b.dataset.renewEpisodes})});state.items[state.items.findIndex(i=>i.id===r.item.id)]=r.item;closeModal();render();toast(r.new?`${fmt(r.new)} new ${r.new===1?'episode':'episodes'} added`:'Nothing new. The dates are up to date')});return true}
 if(!hit('#episodes'))return false;
 if(b=hit('[data-ep-pick]')){ep.more=false;epPick(b.dataset.epPick);return true}
 if(b=hit('[data-ep]')){const act=b.dataset.ep;
  if(act==='other'){ep.more=!ep.more;epShow()}
  else busyButton(b,async()=>{$('#ep-error').textContent='';try{
   if(act==='save')return await epSave();if(ep.how==='some'&&!ep.seasons.length)throw Error('Tick at least one season.');
   const r=await api('/episodes/page',{method:'POST',body:JSON.stringify(epChoice())}),a=document.createElement('a'),u=URL.createObjectURL(new Blob([r.html],{type:'text/html'}));a.href=u;a.download=r.file;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000);ep.done={text:'It’s in your downloads.'};epShow();
  }catch(err){const box=$('#ep-error');if(box)box.textContent=err.message;else toast(err.message,true)}});
  return true}
 return false;
}
document.addEventListener('submit',e=>{if(e.target.id==='ep-find'){e.preventDefault();ep.q=$('#ep-q').value;ep.target=draftFor('shows')?'draft':'';ep.how='whole';ep.seasons=[];ep.watched=false;ep.more=false;epSearch()}});
document.addEventListener('change',e=>{
 const t=e.target;if(!t.closest?.('#episodes'))return;
 if(t.name==='ep-how'){ep.how=t.value;if(ep.how==='some'&&!ep.seasons.length)ep.seasons=ep.show.seasons.map(s=>s.number);epShow()}
 else if(t.dataset.epSeason){const n=+t.dataset.epSeason;ep.seasons=t.checked?[...ep.seasons,n].sort((a,b)=>a-b):ep.seasons.filter(x=>x!==n);epShow();$(`[data-ep-season="${n}"]`)?.focus()}
 else if(t.id==='ep-specials'){ep.specials=t.checked;epShow();$('#ep-specials')?.focus()}
 else if(t.id==='ep-fresh')ep.fresh=t.checked;
 else if(t.id==='ep-watched')ep.watched=t.checked;
 else if(t.id==='ep-target'){ep.target=t.value;const i=state.items.find(x=>String(x.id)===t.value);if(i)ep.watched=isCompleted(i);epShow();$('#ep-target')?.focus()}
});
// Once when the dashboard opens: shows on the go whose list may have grown. Which ones, and how often, is up to the PC.
async function freshenEpisodes(){
 if(!names.shows||!state.items.some(i=>ownEpisodes(i)&&statusBase(i.attrs.status)==='In-Progress'))return;
 try{const r=await api('/episodes/fresh',{method:'POST',body:'{}'});if(!r.items.length)return;for(const x of r.items){const n=state.items.findIndex(i=>i.id===x.id);if(n>=0)state.items[n]=x}if(state.page==='home'&&$('#modal-root').classList.contains('hidden'))render()}catch{}
}
