/* Your Media Dashboard: the current rotation on the home page. Which rows there are, in what order, what each card says, and
   which titles stay out of sight. Loaded before app.js; everything here runs once app.js has started. */
'use strict';
const ROW_NAMES={games:'Active Games',shows:'Active TV',books:'Active Books',movies:'Active Movies'},ROW_ORDER=['games','shows','books','movies'];
const rowName=key=>ROW_NAMES[key]||key.slice(4),rowIcon=key=>key.startsWith('cat:')?categoryIcon(key.slice(4)):typeMark(key),rowIsCategory=key=>key.startsWith('cat:');
const freshRow=key=>({key,show:null,which:'open',hidden:[],order:[],off:false});
// What was saved, and the libraries nobody has moved yet in their usual place.
function rotationRows(){
 const kept=(state.profile.rotation||[]).map(r=>({...freshRow(r.key),...r}));
 for(const key of [...ROW_ORDER,...(state.profile.own||[]).filter(l=>l.rotation).map(l=>l.id)])if(!kept.some(r=>r.key===key)){if(isOwn(key)){kept.push(freshRow(key));continue}const before=ROW_ORDER.slice(0,ROW_ORDER.indexOf(key)).reverse().find(k=>kept.some(r=>r.key===k));kept.splice(before?kept.findIndex(r=>r.key===before)+1:0,0,freshRow(key))}
 return kept.filter(r=>rowIsCategory(r.key)||names[r.key]&&(!isOwn(r.key)||ownLib(r.key).rotation));
}
async function saveRotation(rows){
 // Rows of a library that is switched off now are kept for when it comes back.
 const away=(state.profile.rotation||[]).filter(r=>!rowIsCategory(r.key)&&!names[r.key]);
 applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({rotation:[...rows,...away]})}));
}
const changeRow=(key,change)=>saveRotation(rotationRows().map(r=>r.key===key?{...r,...change}:r));

function rowEntries(row){
 const all=rowIsCategory(row.key)?state.items.filter(i=>hasCategory(i,row.key.slice(4))&&(row.which==='all'||(row.which==='active'?statusBase(i.attrs.status)==='In-Progress':!['Completed','Abandoned'].includes(statusBase(i.attrs.status))))):activeEntries(row.key);
 const place=i=>{const n=row.order.indexOf(i.id);return n<0?1e9:n};return all.map((i,n)=>[i,n]).sort((a,b)=>place(a[0])-place(b[0])||a[1]-b[1]).map(([i])=>i);
}

// ---- what a card says. The usual things, until somebody picks their own for that row.
const ROW_FACTS={sub:['Season, maker and genre',['games','shows','books','movies']],start:['When you started',['games','shows','books','movies']],time:['Hours or pages so far',['games','shows','books','movies']],progress:['Progress bar',['games','shows','books']],next:['The next episode',['shows']],left:['Episodes left to watch',['shows']],
 platform:['Platform, format or where you watch',['games','shows','books','movies']],rating:['Your rating',['games','shows','books','movies']],categories:['Your categories',['games','shows','books','movies']],button:['The button: guide, walkthrough or reading progress',['games','shows','books']]};
const usualFacts=()=>['sub','start',...(state.profile.cards?.hours?['time']:[]),'progress','next','button'];
const rowFacts=row=>row.show||usualFacts();
const factsOn=key=>Object.entries(ROW_FACTS).filter(([,[,kinds]])=>rowIsCategory(key)||(isOwn(key)?kinds.includes('movies')&&kinds.length===4:kinds.includes(key)));

// ---- the page
function homeCurrentRotation(){
 const rows=rotationRows().map(row=>[row,rowEntries(row)]).filter(([row,list])=>!row.off&&list.length);
 if(!rows.length&&!everyCategory().length)return '';
 const head=section('Current Rotation','Everything you have on the go','<button type="button" class="button button-outline deck-arrange" data-deck-arrange>Arrange</button>');
 return `${head}<div id="rotation" data-sort="rows">${rows.map(([row,list])=>{
  const shown=list.filter(i=>!row.hidden.includes(i.id)),away=list.length-shown.length,name=rowName(row.key);
  return `<div class="deck-row" data-row="${H(row.key)}"><details class="deck" data-deck="${H(row.key)}" ${foldedDecks.includes(row.key)?'':'open'}><summary><span aria-hidden="true">${rowIcon(row.key)}</span><b>${H(name)}</b><i>${fmt(shown.length)}</i>${away?`<small>${fmt(away)} hidden</small>`:''}</summary>${shown.length?`<div class="rotation-grid" data-sort="cards">${shown.map(i=>currentRotationCard(i,row)).join('')}</div>`:`<p class="small muted deck-empty">All ${fmt(away)} are hidden. <button type="button" class="subtle-link" data-deck-titles="${H(row.key)}">Bring some back</button></p>`}</details>
  <div class="deck-tools"><button type="button" data-deck-titles="${H(row.key)}" title="Hide titles, or bring them back" aria-label="Hide titles in ${H(name)}, or bring them back">${mark('eye')}</button><button type="button" data-deck-facts="${H(row.key)}" title="Choose what these cards show" aria-label="Choose what the cards in ${H(name)} show">${mark('settings')}</button><button type="button" class="grip" data-grip title="Drag to move" aria-label="Move ${H(name)}. Use the arrow keys, or drag.">⠿</button></div></div>`}).join('')}</div>${rows.length?'':'<p class="small muted">Nothing on the go right now.</p>'}`;
}
function currentRotationCard(i,row=freshRow(i.type)){
 const type=i.type,on=new Set(rowFacts(row)),seen=type==='shows'&&i.walkthrough_file&&i.guide_progress?.episodes?.total>0?i.guide_progress:null;
 const pct=type==='games'?gameOverallPercent(i):type==='books'?bookProgress(i.attrs.progress_percent):Number.isInteger(seen?.episodes_pct)?seen.episodes_pct:null;
 const bar=pct===null||!on.has('progress')?'':`<span>${type==='games'?'Overall guide progress':type==='books'?'Reading progress':`${seen.episodes.done} / ${seen.episodes.total} episodes`}: <b>${pct}%</b></span><div class="guide-progress-track"><span style="width:${pct}%"></span></div>`;
 const next=type==='shows'&&ownEpisodes(i)?[on.has('next')?nextEpisodeLine(i):'',on.has('left')&&i.guide_progress.episodes.total>i.guide_progress.episodes.done?`<p class="next-episode">${fmt(i.guide_progress.episodes.total-i.guide_progress.episodes.done)} episodes to go</p>`:''].join(''):'';
 const action=!on.has('button')||type==='movies'||isOwn(type)?'':type==='books'?`<button type="button" class="rotation-walkthrough" data-book-progress="${i.id}">Update Progress ↗</button>`:walkthrough(i)?walkthroughButton(i,'rotation-walkthrough'):`<button type="button" class="rotation-walkthrough rotation-setup" data-walkthrough-edit="${i.id}">${mark('plus')} ${type==='shows'?'Episode guide':'Add walkthrough'}</button>`;
 const amount=Number(i.attrs.length),read=type==='books'?bookProgress(i.attrs.progress_percent):null;
 const facts=[on.has('start')&&i.attrs.start_date?'Started '+labelDate(i.attrs.start_date):'',(on.has('time')||!row.show&&steamTime(i))&&amount>0?(type!=='books'?`${fmt(Math.round(amount*10)/10)} ${amountUnit(type,amount)}`:read!==null?`${fmt(Math.round(amount*read/100))} of ${fmt(Math.round(amount))} pages`:`${fmt(Math.round(amount))} pages`):'',on.has('platform')&&i.attrs.platform?(type==='books'?bookFormat(i.attrs):i.attrs.platform):''].filter(Boolean);
 return `<div class="rotation-card ${i.hero?'has-wallpaper':''}"${backdrop(i)} data-entry="${i.id}" data-card="${i.id}" role="button" tabindex="0"><button type="button" class="grip card-grip" data-grip title="Drag to move" aria-label="Move ${H(i.title)}. Use the arrow keys, or drag.">⠿</button>${cover(i,'rotation-cover')||`<div class="rotation-placeholder">${typeMark(type)}</div>`}<div class="rotation-content"><span class="mini-label">CURRENT ${singular[type].toUpperCase()}</span><strong>${H(i.title)}</strong>${on.has('sub')?`<small>${H(itemSub(i))}</small>`:''}${facts.length?`<div class="completion-meta"><span aria-hidden="true">${mark('clock')}</span> ${facts.map(H).join('<span class="completion-dot">·</span>')}</div>`:''}${on.has('rating')?gameStars(i.attrs.rating):''}${on.has('categories')&&categoriesOf(i).length?`<div class="pill-row">${categoriesOf(i).slice(0,4).map(categoryPill).join('')}</div>`:''}<div class="rotation-bottom"><div class="rotation-progress-slot">${bar||next?`<div class="guide-progress">${bar}${next}</div>`:''}</div><div class="rotation-action-slot">${action}</div></div></div></div>`;
}

// ---- the three windows: titles, what cards show, and the rows themselves
const rowDialog=(label,title,body,foot='')=>openModal(`<div class="modal deck-modal" role="dialog" aria-modal="true" aria-label="${H(label)}">${modalTop('CURRENT ROTATION',title)}${body}<div class="field-error" role="alert"></div><div class="modal-footer"><div>${foot}</div><div class="right-actions"><button type="button" class="button button-primary" data-close="1">Done</button></div></div></div>`);
function titlesDialog(key){
 const row=rotationRows().find(r=>r.key===key);if(!row)return;const list=rowEntries(row);
 rowDialog('Titles',H(rowName(key)),`<p>Untick a title to hide it from your home page. It stays in your library, and you can tick it again here at any time.</p><ul class="sort-list" data-sort="titles" data-key="${H(key)}">${list.map(i=>`<li data-title="${i.id}"><button type="button" class="grip" data-grip aria-label="Move ${H(i.title)}. Use the arrow keys, or drag.">⠿</button><label class="tick"><input type="checkbox" data-title-on="${i.id}" ${row.hidden.includes(i.id)?'':'checked'}><span><b>${H(i.title)}</b>${itemSub(i)?`<br><small>${H(itemSub(i))}</small>`:''}</span></label></li>`).join('')}</ul>`,list.length>1?'<button type="button" class="subtle-link" data-titles-all>Show all of them</button>':'');
}
function factsDialog(key){
 const row=rotationRows().find(r=>r.key===key);if(!row)return;const on=[...rowFacts(row),...(!row.show&&rowEntries(row).some(steamTime)?['time']:[])];
 rowDialog('What cards show',H(rowName(key)),`<p>Choose what these cards show.</p><div class="deck-facts" data-key="${H(key)}">${factsOn(key).map(([k,[label]])=>`<label class="tick"><input type="checkbox" data-row-fact="${k}" ${on.includes(k)?'checked':''}><span>${label}</span></label>`).join('')}</div>
 ${rowIsCategory(key)?`<label for="row-which">Which titles from this category</label><select id="row-which" data-key="${H(key)}"><option value="active" ${row.which==='active'?'selected':''}>Only what’s In-Progress</option><option value="open" ${row.which==='open'?'selected':''}>Everything not finished</option><option value="all" ${row.which==='all'?'selected':''}>Everything in it</option></select>${iconPicker(rowName(key))}`:''}`,row.show?`<button type="button" class="subtle-link" data-facts-usual="${H(key)}">Back to the usual</button>`:'');
}
function arrangeDialog(){
 const rows=rotationRows(),free=everyCategory().map(c=>c.name).filter(n=>!rows.some(r=>r.key.toLowerCase()==='cat:'+n.toLowerCase()));
 rowDialog('Arrange','Arrange your rotation',`<p>Drag the rows into the order you like. Untick one to leave it out.</p><ul class="sort-list" data-sort="arrange">${rows.map(r=>`<li data-row="${H(r.key)}"><button type="button" class="grip" data-grip aria-label="Move ${H(rowName(r.key))}. Use the arrow keys, or drag.">⠿</button><label class="tick"><input type="checkbox" data-row-on="${H(r.key)}" ${r.off?'':'checked'}><span><b>${rowIcon(r.key)} ${H(rowName(r.key))}</b> <small>${fmt(rowEntries(r).length)}</small></span></label>${rowIsCategory(r.key)?`<button type="button" class="subtle-link" data-row-remove="${H(r.key)}">Remove</button>`:''}</li>`).join('')}</ul>
 ${free.length?`<label for="row-add">Add one of your categories</label><div class="inline-form"><select id="row-add">${free.map(n=>`<option value="${H(n)}">${ownIcon(n)}${H(n)}</option>`).join('')}</select><button type="button" class="button button-outline" data-row-add>Add it</button></div>`:`<p class="small muted">${everyCategory().length?'All your categories are in it.':'You can put your own categories in here too. Make one under My categories first.'}</p>`}`);
}
const rowProblem=e=>{const box=$('.deck-modal .field-error');if(box)box.textContent=e.message;else toast(e.message,true)};
async function rowSaved(work,again){try{await work;if(state.page==='home')render();if(again)again()}catch(e){rowProblem(e)}}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-deck-titles]')){e.stopPropagation();titlesDialog(b.dataset.deckTitles)}
 else if(b=hit('[data-deck-facts]')){e.stopPropagation();factsDialog(b.dataset.deckFacts)}
 else if(hit('[data-deck-arrange]'))arrangeDialog();
 else if(hit('[data-row-add]')){const key='cat:'+$('#row-add').value;rowSaved(saveRotation([...rotationRows(),freshRow(key)]),arrangeDialog)}
 else if(b=hit('[data-row-remove]'))rowSaved(saveRotation(rotationRows().filter(r=>r.key!==b.dataset.rowRemove)),arrangeDialog);
 else if(b=hit('[data-facts-usual]')){const key=b.dataset.factsUsual;rowSaved(changeRow(key,{show:null}),()=>factsDialog(key))}
 else if(hit('[data-titles-all]')){const key=$('.sort-list').dataset.key;rowSaved(changeRow(key,{hidden:[]}),()=>titlesDialog(key))}
});
document.addEventListener('change',e=>{
 const t=e.target;
 if(t.dataset?.titleOn){const key=t.closest('[data-key]').dataset.key,id=+t.dataset.titleOn,row=rotationRows().find(r=>r.key===key);rowSaved(changeRow(key,{hidden:t.checked?row.hidden.filter(x=>x!==id):[...row.hidden,id]}))}
 else if(t.dataset?.rowFact)rowSaved(changeRow(t.closest('[data-key]').dataset.key,{show:[...document.querySelectorAll('[data-row-fact]:checked')].map(x=>x.dataset.rowFact)}));
 else if(t.id==='row-which')rowSaved(changeRow(t.dataset.key,{which:t.value}));
 else if(t.dataset?.rowOn)rowSaved(changeRow(t.dataset.rowOn,{off:!t.checked}));
});

// ---- dragging, with a mouse, a finger or the arrow keys. Everything in a [data-sort] moves by its [data-grip].
let dragged=null;
const sortItem=el=>{const box=el?.closest?.('[data-sort]');let n=el;while(n&&n.parentElement!==box)n=n.parentElement;return box&&n?[box,n]:[null,null]};
async function sortDone(box){
 const ids=[...box.children].map(c=>+(c.dataset.card||c.dataset.title)),keys=[...box.children].map(c=>c.dataset.row),what=box.dataset.sort;
 try{
  if(what==='cards'||what==='titles'){const key=what==='titles'?box.dataset.key:box.closest('[data-row]').dataset.row,row=rotationRows().find(r=>r.key===key);
   // Hidden titles keep their place after the ones they stood behind.
   const rest=rowEntries(row).map(i=>i.id).filter(id=>!ids.includes(id));await changeRow(key,{order:[...ids,...rest]})}
  else{const rows=rotationRows(),order=[...keys.map(k=>rows.find(r=>r.key===k)).filter(Boolean)];for(const r of rows)if(!order.includes(r))order.splice(Math.min(rows.indexOf(r),order.length),0,r);await saveRotation(order)}
  if(what==='titles'||what==='arrange'){if(state.page==='home')render()}
 }catch(e){rowProblem(e);if(state.page==='home')render()}
}
document.addEventListener('pointerdown',e=>{
 const grip=e.target.closest?.('[data-grip]');if(!grip||e.button)return;const [box,item]=sortItem(grip);if(!item)return;
 e.preventDefault();e.stopPropagation();dragged={box,item,moved:false,id:e.pointerId};grip.setPointerCapture?.(e.pointerId);item.classList.add('dragging');document.body.classList.add('sorting');
},true);
document.addEventListener('pointermove',e=>{
 if(!dragged||e.pointerId!==dragged.id)return;e.preventDefault();const {box,item}=dragged;
 if(e.clientY<70)window.scrollBy(0,-14);else if(e.clientY>innerHeight-70)window.scrollBy(0,14);
 const over=document.elementsFromPoint(e.clientX,e.clientY).map(x=>sortItem(x)).find(([b,n])=>b===box&&n!==item)?.[1];if(!over)return;
 const all=[...box.children],r=over.getBoundingClientRect(),me=item.getBoundingClientRect(),after=all.indexOf(over)>all.indexOf(item),side=Math.abs(r.top-me.top)<r.height/2;
 // Only past the middle, so two rows of a different height don't keep swapping.
 if(side?(after?e.clientX>r.left+r.width/2:e.clientX<r.right-r.width/2):(after?e.clientY>r.top+Math.min(r.height/2,60):e.clientY<r.bottom-Math.min(r.height/2,60))){over[after?'after':'before'](item);dragged.moved=true}
},{passive:false});
const dropped=e=>{if(!dragged||e.pointerId!==dragged.id)return;const d=dragged;dragged=null;d.item.classList.remove('dragging');document.body.classList.remove('sorting');if(d.moved)sortDone(d.box)};
document.addEventListener('pointerup',dropped);document.addEventListener('pointercancel',dropped);
document.addEventListener('click',e=>{if(e.target.closest?.('[data-grip]')){e.preventDefault();e.stopPropagation()}},true);
document.addEventListener('keydown',e=>{
 const grip=e.target.closest?.('[data-grip]'),step={ArrowUp:-1,ArrowLeft:-1,ArrowDown:1,ArrowRight:1}[e.key];if(!grip||!step)return;
 const [box,item]=sortItem(grip),other=step<0?item?.previousElementSibling:item?.nextElementSibling;e.preventDefault();e.stopPropagation();if(!other)return;
 other[step<0?'before':'after'](item);grip.focus();sortDone(box);
},true);
