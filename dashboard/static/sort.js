/* Sort your list: titles from your AI, or from anywhere, and for each one a press on Watchlist, Seen it or Not for me.
   Which titles are in what was pasted is worked out in moods.js. Looking them up and picking another match is several.js. */
'use strict';
const SORT_SEEN={movies:'Seen it',shows:'Seen it',books:'Read it',games:'Played it'},SORT_DONE={movies:'seen',shows:'seen',books:'read',games:'played'};
const sortWant=t=>waitName(t),sortSeen=t=>SORT_SEEN[t]||'Done',sortWays=t=>[['want',sortWant(t)],['seen',sortSeen(t)],['no','Not for me']];
let notForMe=null,sortText='';
async function loadNotForMe(){if(notForMe)return;notForMe={};try{notForMe=(await api('/several/no')).list}catch{notForMe=null;return}if(['what-next','sort-list'].includes(state.page))render()}
const saidNo=t=>(notForMe||{})[t]||[],isNo=(t,title)=>saidNo(t).some(x=>moodKey(x.title)===moodKey(title));
function sortStart(type,text){
 const found=titlesIn(text);if(!found.length){toast('No titles were found in that. Put one on each line',true);return}
 Object.assign(several,{type,sort:true,text:'',every:false,busy:null,done:null,error:'',status:'',platform:'',categories:'',hidden:false,rows:found.map(x=>({line:x.title,title:x.title,year:x.year,on:true,loading:true,hits:[],seasons:[],chosen:new Set(),pick:-1,how:'whole',say:'',stars:0}))});
 navigate('sort-list');scrollTo({top:0});sortLook(++several.run);
}
// Years in an answer tell two films with one name apart.
function sortPlace(r){
 const same=r.hits.map((h,n)=>[h,n]).filter(([h])=>moodKey(h.title)===moodKey(r.title)),near=r.year?same.find(([h])=>+h.year===+r.year)||same.find(([h])=>h.year&&Math.abs(h.year-r.year)<2)||r.hits.map((h,n)=>[h,n]).find(([h])=>+h.year===+r.year):null;
 const n=(near||same[0]||[0,r.hits.length?0:-1])[1],moved=n!==r.pick;r.pick=n;return moved;
}
async function sortLook(run){
 for(const r of several.rows){
  if(run!==several.run)return;if(isOwn(several.type)){Object.assign(r,{loading:false,have:{whole:totals(several.type).some(i=>moodKey(i.title)===moodKey(r.title)),seasons:[]}});continue}
  await sevLook(r);if(run!==several.run)return;if(r.error){sevShow();continue}
  if(sortPlace(r)&&several.type==='shows'&&sevHit(r)){r.busy=true;try{r.seasons=(await api('/several/seasons?id='+encodeURIComponent(sevHit(r).id))).seasons}catch{}r.busy=false;sevChoose(r)}
  if(several.type==='shows'&&sevHave(r).seasons.length)r.how='seasons';if(isNo(several.type,sevHit(r)?.title||r.title))r.say=r.say||'no';sevShow();
 }
 if(isOwn(several.type))sevShow();
}
// What you have of it already, in your own words, or '' when there's something left to choose.
function sortHave(r){
 if(r.loading||r.error)return '';const t=several.type,title=moodKey(sevHit(r)?.title||r.title),mine=totals(t).filter(i=>moodKey(i.title)===title);if(!sevEntries(r).length&&(sevHave(r).whole||mine.length)&&!(t==='shows'&&r.how==='seasons'&&r.seasons.some(s=>!sevHave(r).seasons.includes(s.number)))){
  const i=mine.sort((a,b)=>isCompleted(b)-isCompleted(a))[0],n=i&&numericGameRating(i.attrs.rating),done=i&&isCompleted(i);return i?`${done?({movies:'Seen',shows:'Seen',books:'Read',games:'Played'}[t]||'Done')+' already':`You have it: ${status(i)}`}${n?`, ${starWords(n)}`:''}`:'You have it already'}
 return '';
}
const sortChosen=k=>several.rows.filter(r=>r.say===k&&!r.loading&&!r.error&&!sortHave(r)&&(k==='no'||sevEntries(r).length));
function sortSums(){const t=several.type,want=sortChosen('want').length,seen=sortChosen('seen').length,no=sortChosen('no').length;return {want,seen,no,left:several.rows.filter(r=>!r.say&&!r.loading&&!sortHave(r)).length,say:[want&&`${fmt(want)} for your ${sortWant(t)}`,seen&&`${fmt(seen)} ${SORT_DONE[t]||'done'}`,no&&`${fmt(no)} not for you`].filter(Boolean).join(', ')}}
function sortRow(r,i){
 const t=several.type,hit=sevHit(r),show=t==='shows',title=hit?.title||r.title,thumb=hit?.thumb?`<img class="sev-thumb" src="${H(hit.thumb)}" alt="" loading="lazy" referrerpolicy="no-referrer">`:`<span class="sev-thumb" aria-hidden="true">${typeMark(t)}</span>`;
 if(r.loading)return `<li class="sort-row waiting"><span class="sev-thumb" aria-hidden="true"></span><div><b>${H(r.title)}</b><small>${r.started?'Looking…':'Waiting'}</small></div></li>`;
 const have=sortHave(r),facts=r.error||(hit?[String(hit.about||'').includes(hit.year)?'':hit.year,hit.about].filter(Boolean).join(' · '):isOwn(t)?r.year:'Not found by that name. It’s added with just the title.');
 const others=!have&&r.hits.length>1?`<label class="sev-other">Not this one? <select data-sev-pick="${i}" aria-label="Choose another match for ${H(r.line)}">${r.hits.map((h,n)=>`<option value="${n}" ${n===r.pick?'selected':''}>${H(h.title)}${h.year?` (${H(h.year)})`:''}${h.about?`, ${H(h.about)}`:''}</option>`).join('')}<option value="-1" ${r.pick<0?'selected':''}>None of these, just the title</option></select></label>`:'';
 const stars=r.say==='seen'&&!have?`<div class="sort-stars"><span class="stars" role="slider" tabindex="0" data-sort-stars="${i}" aria-label="Your rating of ${H(title)}" aria-valuemin="0" aria-valuemax="5" aria-valuenow="${r.stars}" aria-valuetext="${starWords(r.stars)}">${[1,2,3,4,5].map(k=>`<span data-sort-star="${k}" aria-hidden="true" style="--full:${starFull(r.stars,k)}%">★</span>`).join('')}</span>${r.stars?'':'<small>Rate it, if you like</small>'}</div>`:'';
 return `<li class="sort-row ${have?'had':''}">${thumb}<div><b>${H(title)}</b><small ${r.error?'class="field-error"':''}>${H(facts)}</small>${r.error?`<button type="button" class="subtle-link" data-sort-again="${i}">Try again</button>`:''}${stars}${others}${show&&!have&&r.say&&r.say!=='no'&&!r.error?sevSeasons(r,i):''}</div>
 ${have?`<span class="sort-had">✓ ${H(have)}</span>`:`<div class="category-chips sort-say" role="radiogroup" aria-label="${H(title)}">${sortWays(t).map(([k,l])=>`<button type="button" class="category-chip" role="radio" data-sort-say="${i}:${k}" aria-checked="${r.say===k}">${H(l)}</button>`).join('')}</div>`}</li>`;
}
function sortRows(){
 const rows=several.rows,waiting=rows.filter(r=>r.loading).length,s=sortSums();
 return `${waiting?`<p class="phone-wait sev-wait" role="status"><span class="phone-spin" aria-hidden="true"></span>Looking up ${fmt(rows.length-waiting+1)} of ${fmt(rows.length)}…</p>`:''}<ul class="panel sort-rows">${rows.map(sortRow).join('')}</ul>
 <div class="sev-bar sort-save"><span role="status">${s.say||'Nothing chosen yet'}${s.say&&s.left?`<small>${fmt(s.left)} without a choice ${s.left===1?'is':'are'} left out</small>`:''}</span><button type="button" class="button button-primary" id="sort-save" ${s.say&&!waiting&&!several.adding?'':'disabled'}>${several.adding?'Saving…':'Save'}</button></div>${several.error?`<p class="field-error" role="alert">${H(several.error)}</p>`:''}`;
}
function sortPage(){
 loadNotForMe();const t=several.type,back=`<button type="button" class="subtle-link guides-back" data-sort-back>← What should I ${nextVerb(aheadType())}?</button>`;
 if(!several.sort||!several.rows.length&&!several.done)return `${back}${heading('Sort your list','Paste a list, and say for each one whether it’s for later, done already, or not for you.','✦ — ONE BY ONE —')}<section class="panel make-part">${sortPaste(aheadType())}</section>`;
 const d=several.done;if(d)return `${back}<section class="panel make-part several-done"><div class="phone-ok" aria-hidden="true">✓</div><h2>Saved</h2><p>${H(d.say[0].toUpperCase()+d.say.slice(1))}.${d.filling.left?' Covers and details are arriving now.':''}</p><div class="make-actions"><button type="button" class="button button-primary" data-sort-five>Ask for five more</button><button type="button" class="button button-outline" data-to="${t}">See my ${H(lowName(t))}</button><button type="button" class="button button-outline" data-sort-more>Sort another list</button><button type="button" class="button button-outline" data-sort-undo>Undo</button></div><p class="small muted" id="sort-said" role="status">${d.asked||'“Ask for five more” copies a new prompt for your AI. It knows what you just said.'}</p></section>`;
 return `${back}${heading('Sort your list',`${fmt(several.rows.length)} ${several.rows.length===1?lowOne(t):lowName(t)} found. Say what each one is, and they’re all saved in one go.`,'✦ — ONE BY ONE —')}<div class="steam-tools sort-all"><span class="small muted">Set them all to</span>${sortWays(t).slice(0,2).map(([k,l])=>`<button type="button" class="button button-outline" data-sort-all="${k}">${H(l)}</button>`).join('')}</div><div id="sev-results">${sortRows()}</div>`;
}
const sortPaste=t=>`<label for="sort-text"><b>Paste your list here</b></label><p class="small muted">Just the titles, or the whole answer. The titles are taken out of it.</p><textarea id="sort-text" rows="5" maxlength="60000" spellcheck="false">${H(sortText)}</textarea><div class="make-actions"><button type="button" class="button button-primary" data-sort-go="${t}">Sort them</button></div>`;
// The list of what isn't for you, with a way off it.
function noList(t){const list=saidNo(t);return list.length?`<details class="no-list"><summary><b>Not for me</b> <small>${fmt(list.length)}, never suggested again</small></summary><ul>${[...list].reverse().map(x=>`<li><span>${H(x.title)}${x.year?` <small>${H(x.year)}</small>`:''}</span><button type="button" class="subtle-link" data-no-drop="${H(x.title)}" data-type="${t}" aria-label="Take ${H(x.title)} off this list">Take it off</button></li>`).join('')}</ul></details>`:''}
async function sortSave(){
 several.adding=true;several.error='';const t=several.type,say=sortSums().say,of=k=>sortChosen(k),no=of('no').map(r=>({title:sevHit(r)?.title||r.title,year:sevHit(r)?.year||r.year||''}));sevShow();
 try{
  const seen=new Set(),entriesOf=k=>of(k).flatMap(r=>sevEntries(r).map(e=>({...e,as:k,...(k==='seen'&&r.stars?{rating:r.stars}:{})}))).filter(e=>{const x=moodKey(e.title)+'|'+(e.season??'');return seen.has(x)?false:seen.add(x)});
  const r=await api('/several',{method:'POST',body:JSON.stringify({type:t,entries:[...entriesOf('want'),...entriesOf('seen')],no})});
  several.done={...r,say,no};several.rows=[];sortText='';notForMe=(await api('/several/no')).list;takeItems(await api('/items'));sevJob=r.filling;sevWatch();
 }catch(e){several.error=e.message}
 several.adding=false;if(state.page==='sort-list'){render();scrollTo({top:0})}
}
const sortSet=(i,n)=>{several.rows[i].stars=Math.max(0,Math.min(5,n));sevShow()};
document.addEventListener('input',e=>{if(e.target.id==='sort-text')sortText=e.target.value});
document.addEventListener('keydown',e=>{
 const s=e.target.dataset?.sortStars;if(s!==undefined){const now=several.rows[+s].stars,n={ArrowRight:now+.5,ArrowUp:now+.5,ArrowLeft:now-.5,ArrowDown:now-.5,Home:0,End:5}[e.key]??(/^[0-5]$/.test(e.key)?+e.key:null);if(n!==null){e.preventDefault();sortSet(+s,n)}return}
 const say=e.target.dataset?.sortSay;if(say&&['ArrowRight','ArrowLeft'].includes(e.key)){e.preventDefault();const all=[...e.target.parentElement.children];all[(all.indexOf(e.target)+(e.key==='ArrowRight'?1:2))%3].focus()}
});
document.addEventListener('click',async e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-sort-go]')){const text=$('#sort-text').value;if(!text.trim()){toast('Paste at least one title first',true);return}return sortStart(b.dataset.sortGo,text)}
 if(b=hit('[data-no-drop]'))return void busyButton(b,async()=>{notForMe=(await api('/several/no',{method:'POST',body:JSON.stringify({type:b.dataset.type,drop:[b.dataset.noDrop]})})).list;const box=b.closest('.no-list');ahead.edited='';render();if($('.no-list'))$('.no-list').open=true;toast(`${b.dataset.noDrop} can be suggested again`)});
 if(state.page!=='sort-list')return;
 if(hit('[data-sort-back]'))return openNext(several.type,'new');
 if(b=hit('[data-sort-say]')){const [i,k]=b.dataset.sortSay.split(':'),r=several.rows[+i];r.say=r.say===k?'':k;return sevShow()}
 if(b=hit('[data-sort-star]')){const i=+b.closest('[data-sort-stars]').dataset.sortStars,box=b.getBoundingClientRect(),n=+b.dataset.sortStar-(e.clientX-box.left<box.width/2?.5:0);return sortSet(i,several.rows[i].stars===n?0:n)}
 if(b=hit('[data-sort-all]')){for(const r of several.rows)if(!sortHave(r))r.say=b.dataset.sortAll;return sevShow()}
 if(b=hit('[data-sort-again]')){const r=several.rows[+b.dataset.sortAgain];r.loading=true;r.error='';await sevLook(r);if(!r.error)sortPlace(r);return sevShow()}
 if(hit('#sort-save'))return void sortSave();
 if(hit('[data-sort-more]')){several.done=null;several.rows=[];return render()}
 if(b=hit('[data-sort-five]'))return void busyButton(b,async()=>{ahead.type=several.type;ahead.edited='';await copyText(nextText(several.type));several.done.asked='Copied. Paste it in your AI, and then paste what it says under “Sort another list”.';$('#sort-said').textContent=several.done.asked;toast('Copied. Paste it in your AI')});
 if(b=hit('[data-sort-undo]'))return void busyButton(b,async()=>{const d=several.done;let r={removed:0,kept:0};if(d.added)r=await api('/import/undo',{method:'POST',body:'{}'});if(d.no.length)notForMe=(await api('/several/no',{method:'POST',body:JSON.stringify({type:several.type,drop:d.no.map(x=>x.title)})})).list;several.done=null;sevJob=null;takeItems(await api('/items'));await sevWatch(true);render();toast(r.kept?`Undone. ${fmt(r.kept)} you changed since stayed`:'Undone')});
});
