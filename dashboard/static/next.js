/* Your Media Dashboard: "What next?". One at random, something for your mood, or a question for your AI about something new.
   How it chooses is in moods.js. Loaded before app.js; everything here runs once app.js has started. */
'use strict';
const ahead={tab:'mood',type:'',moods:[],done:false,waiting:false,seed:'',shown:[],past:[],asked:false,kind:'sure',known:'any',genres:[],wish:'',size:'usual',named:false,edited:'',friends:{},fill:null,answer:''};
const aheadType=()=>names[ahead.type]?ahead.type:(ahead.type=TYPES()[0]);
const nextVerb=t=>({games:'play',books:'read',movies:'watch',shows:'watch'})[t]||'pick';
const nextUnit=(t,n)=>t==='books'?'pages':isOwn(t)?amountUnit(t,n):n===1?'hour':'hours';
// Sample entries are only there to look at.
const nextItems=t=>totals(t).filter(i=>!state.samples?.includes(i.id)).map(i=>({id:i.id,type:MOOD_SHORT[i.type]!==undefined?i.type:'other',title:i.title,genre:String(filled(i,'genre')||''),categories:categoriesOf(i).join(', '),creator:isOwn(t)||['games','books','movies'].includes(t)?String(filled(i,'creator')||''):'',series:String(filled(i,'series')||''),year:String(filled(i,'year')||''),rating:numericGameRating(i.attrs.rating),like:statusBase(i.attrs.status),length:Number(i.attrs.length)||0,unit:nextUnit(t,Number(i.attrs.length)),pct:i.type==='games'?gameOverallPercent(i)||0:Number(i.attrs.progress_percent)||0,added:String(i.created_at||'').slice(0,10),stopped:i.attrs.stopped_date||'',finished:i.attrs.completed_date||'',started:i.attrs.start_date||'',private:isPrivate(i)}));

// ------------------------------------------------------------------ one at random, from whatever is filtered
let drawnLast=null;
const drawFrom=()=>filtered(shownItems());
function pickOne(){
 const list=drawFrom();if(!list.length){toast(state.filter!=='all'||state.q||state.cat||state.ach?'Nothing matches the filters you have on':'There’s nothing here to pick from yet',true);return}
 const rest=list.length>1?list.filter(i=>i.id!==drawnLast):list,random=new Uint32Array(1);crypto.getRandomValues(random);const i=rest[random[0]%rest.length];drawnLast=i.id;showDrawn(i,list.length);
}
function showDrawn(i,of){
 const filters=[state.filter!=='all'?state.filter==='@done'?'everything finished':state.filter:'',state.cat?.[0]==='+'?state.cat.slice(1):'',state.q?`“${state.q}”`:''].filter(Boolean);
 $('#modal-root').innerHTML=`<div class="modal drawn" role="dialog" aria-modal="true" aria-label="Picked for you"><div class="modal-head"><div><div class="eyebrow">OUT OF ${fmt(of)} ${of===1?'ENTRY':'ENTRIES'}${filters.length?' · '+H(filters.join(' + ')).toUpperCase():''}</div><h2 id="drawn-title" aria-live="polite">${H(i.title)}</h2></div><button class="close-modal" aria-label="Close" data-close="1">×</button></div>
 <div class="drawn-body">${cover(i,'drawn-cover')||`<div class="detail-empty">${typeMark(i.type)}</div>`}<div>${pillRow(i,true)}<p class="muted">${H(itemSub(i))}</p>${gameStars(i.attrs.rating)}${of===1?'<p class="small muted">It’s the only one, so it was always going to win.</p>':''}</div></div>
 <div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Close</button><div class="right-actions"><button type="button" class="button button-outline" id="draw-again" ${of===1?'disabled':''}>${mark('dice')} Draw again</button><button type="button" class="button button-primary" data-drawn-open="${i.id}">Open it</button></div></div></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');($('#draw-again:not(:disabled)')||$('[data-drawn-open]')).focus();
}
const pickOneButton=()=>`<button type="button" class="button button-outline pick-start" id="pick-one">${mark('dice')} Pick one for me</button>`;

// ------------------------------------------------------------------ the page
const NEXT_TABS=[['mood','For my mood'],['random','Surprise me'],['new','Something new']];
function nextPage(){
 const t=aheadType(),verb=nextVerb(t),what=ahead.tab==='new';
 return `<button type="button" class="subtle-link guides-back" data-to="${t}">← ${H(names[t])}</button>${heading('What next?','Can’t decide? Say what you’re in the mood for, leave it to chance, or go looking for something new.','✦ — DECISIONS, DECISIONS —')}
 <section class="panel make-part next-top"><div class="where-tabs" role="radiogroup" aria-label="What kind of help">${NEXT_TABS.map(([k,l])=>`<label><input type="radio" name="next-tab" value="${k}" ${ahead.tab===k?'checked':''}><span>${l}</span></label>`).join('')}</div>
 <div class="where-tabs" role="radiogroup" aria-label="From which library">${TYPES().map(k=>`<label><input type="radio" name="next-type" value="${k}" ${t===k?'checked':''}><span>${typeMark(k)} ${H(names[k])}</span></label>`).join('')}</div></section>
 ${what?nextNew(t):ahead.tab==='random'?nextRandom(t,verb):nextMood(t,verb)}`;
}
function nextRandom(t,verb){const n=nextItems(t).filter(i=>['Backlog','Up Next'].includes(i.like)).length,all=totals(t).length;
 return `<section class="panel make-part"><h2>Leave it to chance</h2><p>${all?`One ${H(singular[t].toLowerCase())}, completely at random. No arguing.`:`There’s nothing in ${H(names[t])} yet.`}</p><div class="make-actions"><button type="button" class="button button-primary" data-next-draw="todo" ${n?'':'disabled'}>${mark('dice')} From my backlog (${fmt(n)})</button><button type="button" class="button button-outline" data-next-draw="all" ${all?'':'disabled'}>From all ${fmt(all)}</button></div><p class="small muted">For anything more particular, set the filters on the ${H(names[t])} page and press <b>Pick one for me</b> there.</p></section>`}
function nextMood(t,verb){
 const list=nextItems(t),blank=list.filter(i=>!i.genre&&!i.categories&&!['Completed','Abandoned','Wishlist'].includes(i.like)).length;
 return `<section class="panel make-part"><h2>What do you fancy?</h2><p>Choose up to three, or none at all.</p><div class="mood-grid" role="group" aria-label="Moods">${Object.entries(MOOD_LIST).map(([k,m])=>`<button type="button" class="mood" data-mood="${k}" aria-pressed="${ahead.moods.includes(k)}"><span aria-hidden="true">${mark(m.icon)}</span><b>${m.name}</b><small>${m.about}</small></button>`).join('')}</div>
 <label class="tick"><input type="checkbox" id="next-done" ${ahead.done?'checked':''}><span>Include what I’ve finished</span></label><label class="tick"><input type="checkbox" id="next-waiting" ${ahead.waiting?'checked':''}><span>Include my ${H(waitName(t).toLowerCase())}, which I don’t have yet</span></label>
 <div class="make-actions"><button type="button" class="button button-primary" id="next-go">What should I ${verb}?</button></div>${nextFill(t,blank)}</section><div id="next-out" aria-live="polite">${ahead.asked?nextOut(t):''}</div>`;
}
function nextFill(t,blank){
 const f=ahead.fill;if(f?.type===t)return `<p class="small muted" role="status">${f.busy?`Looking up ${fmt(f.at)} of ${fmt(f.of)}…`:f.error?H(f.error):f.sent?`Found ${fmt(f.sent)}. Their genres, and anything else that was empty, arrive over the next few minutes.`:'None of those could be found by name. Edit an entry to add its genre yourself.'}</p>`;
 return blank?`<p class="small muted">${fmt(blank)} ${blank===1?'entry has':'entries have'} no genre or category, so there’s little to go on.${isOwn(t)?'':` <button type="button" class="subtle-link" id="next-fill">Look ${blank===1?'it':blank>25?'25 of them':'them'} up on ${t==='shows'?'TVmaze':'Wikipedia'}</button>`}</p>`:'';
}
function nextRank(t){return moodScores(nextItems(t),{moods:ahead.moods,done:ahead.done,waiting:ahead.waiting,today:localDate(),seed:ahead.seed})}
function nextOut(t){
 const ranked=nextRank(t),fresh=ranked.filter(r=>!ahead.past.includes(r.id)),top=fresh.slice(0,3);ahead.shown=top.map(r=>r.id);
 if(!ranked.length)return `<div class="empty-state"><div class="empty-symbol">✦</div><h3>Nothing to choose from</h3><p>Only what you haven’t finished is looked at. Tick the boxes above to include more.</p></div>`;
 if(!top.length)return `<div class="empty-state"><div class="empty-symbol">✦</div><h3>That was all of them</h3><p>You’ve turned down all ${fmt(ranked.length)}. Impressive.</p><button type="button" class="button button-primary" id="next-restart">Start again</button></div>`;
 const poor=ahead.moods.length&&!top[0].met;
 return `<section class="panel make-part"><h2>${poor?'Nothing quite fits, but there’s always…':ahead.past.length?'How about these, then?':'I’d go for…'}</h2><ol class="next-picks">${top.map((r,n)=>{const i=state.items.find(x=>x.id===r.id);return `<li class="${n?'':'first'}"><button type="button" class="next-cover" data-entry="${i.id}" aria-label="Open ${H(i.title)}">${cover(i,'next-img')||`<span class="detail-empty">${typeMark(i.type)}</span>`}</button><div><b>${H(i.title)}</b><small>${H(itemSub(i))}</small>${pillRow(i,true)}<ul>${r.why.map(w=>`<li>${H(w)}</li>`).join('')||`<li>${r.blank?'It has no genre, so this one’s a guess':'You haven’t finished it yet, and that’s reason enough'}</li>`}</ul><button type="button" class="button button-outline" data-next-take="${i.id}">${statusBase(i.attrs.status)==='Up Next'?'It’s in Up Next':'Put it in Up Next'}</button></div></li>`}).join('')}</ol><div class="make-actions"><button type="button" class="button button-outline" id="next-more">None of these. Show me others</button></div></section>`;
}
const nextShow=()=>{const box=$('#next-out');if(box)box.innerHTML=nextOut(aheadType())};
async function nextLookUp(t){
 const list=nextItems(t).filter(i=>!i.genre&&!i.categories&&!['Completed','Abandoned','Wishlist'].includes(i.like)).slice(0,25),f=ahead.fill={type:t,busy:true,at:0,of:list.length,sent:0,error:''},send=[];render();
 try{for(const i of list){f.at++;if(state.page==='what-next')render();const r=await api('/several/find',{method:'POST',body:JSON.stringify({type:t,line:i.title})}),hit=r.hits.find(h=>moodKey(h.title)===moodKey(i.title)&&(!i.year||!h.year||Math.abs(h.year-i.year)<2));if(hit?.id)send.push({id:i.id,found:String(hit.id)})}}catch(e){f.error=e.message}
 try{if(send.length){f.sent=(await api('/next/fill',{method:'POST',body:JSON.stringify({items:send})})).queued;f.error=''}}catch(e){f.error=e.message}
 f.busy=false;if(state.page==='what-next')render();
}

// ------------------------------------------------------------------ something new: a prompt for your AI
async function nextFriends(t){if(!feature('friends')||ahead.friends[t])return;ahead.friends[t]={rows:[],busy:true};try{ahead.friends[t]=await api('/next/friends?type='+t)}catch(e){ahead.friends[t]={rows:[],error:e.message}}if(state.page==='what-next'&&ahead.tab==='new')render()}
const nextGenres=t=>{const n=new Map();for(const i of nextItems(t))for(const g of new Set(moodWords(i.genre))){const k=moodKey(g);if(k)n.set(k,{name:n.get(k)?.name||g,n:(n.get(k)?.n||0)+1})}return [...n.values()].sort((a,b)=>b.n-a.n).slice(0,14).map(g=>g.name)};
const nextText=t=>newPrompt(nextItems(t).filter(i=>!i.private),{type:t,one:singular[t].toLowerCase(),many:names[t].toLowerCase(),kind:ahead.kind,known:ahead.known,genres:ahead.genres,wish:ahead.wish,size:ahead.size,friends:ahead.friends[t]?.rows||[],named:ahead.named});
const nextRadio=(group,list,now)=>`<div class="guide-cards" role="radiogroup">${list.map(([k,name,about,off])=>`<label class="guide-card ${off?'off':''}"><input type="radio" name="${group}" value="${k}" ${now===k?'checked':''} ${off?'disabled':''}><b>${name}</b><span>${about}</span></label>`).join('')}</div>`;
function nextNew(t){
 if(feature('friends')&&!ahead.friends[t]&&!isOwn(t))nextFriends(t);
 const pals=ahead.friends[t]?.rows||[],genres=nextGenres(t),ai=guideInfo?.ais?.find(a=>a.id===state.profile.guide_ai)||guideInfo?.ais?.[0],one=H(singular[t].toLowerCase());if(ahead.kind==='friends'&&!pals.length)ahead.kind='sure';const text=ahead.edited||nextText(t);
 if(!guideInfo)loadGuideInfo().then(()=>{if(state.page==='what-next'&&ahead.tab==='new'&&!guideInfo.error)render()});
 return `<section class="panel make-part"><h2>1. What kind of ${one}?</h2>${nextRadio('next-kind',[['sure','A safe bet','Something I’ll almost certainly like'],['fresh','A leap','Something totally new to me'],...(feature('friends')&&!isOwn(t)?[['friends','What my friends like',pals.length?`Based on ${fmt(pals.length)} they rated 4 stars or more`:ahead.friends[t]?.busy?'Looking…':'They haven’t rated any you don’t have',!pals.length]]:[])],ahead.kind)}
 <p class="tick-title">How well known?</p><div class="where-tabs" role="radiogroup">${[['any','Doesn’t matter'],['popular','Popular'],['niche','Hidden gems']].map(([k,l])=>`<label><input type="radio" name="next-known" value="${k}" ${ahead.known===k?'checked':''}><span>${l}</span></label>`).join('')}</div>
 ${genres.length?`<p class="tick-title">Any genre in particular?</p><div class="genre-pills">${genres.map(g=>`<label><input type="checkbox" name="next-genre" value="${H(g)}" ${ahead.genres.includes(g)?'checked':''}><span>${H(g)}</span></label>`).join('')}</div>`:''}
 <label for="next-wish">Anything else?</label><input id="next-wish" maxlength="200" value="${H(ahead.wish)}" placeholder="${{games:'Playable with one hand, nothing online',books:'Under 300 pages, set at sea',movies:'Under two hours, not too sad',shows:'One season, already finished'}[t]||'Good for two people'}" autocomplete="off"></section>
 <section class="panel make-part"><h2>2. Your prompt</h2><p>This is everything your AI will see. It holds things from your collection, so have a look, and change what you like. Private entries are left out.</p>
 <label class="import-type">How much of my collection <select id="next-size">${[['small','A little'],['usual','A good part'],['all','All of it']].map(([k,l])=>`<option value="${k}" ${ahead.size===k?'selected':''}>${l}</option>`).join('')}</select></label>${ahead.kind==='friends'?`<label class="tick"><input type="checkbox" id="next-named" ${ahead.named?'checked':''}><span>Say which friend recommends what</span></label>`:''}
 <label class="visually-hidden" for="next-prompt">The prompt</label><textarea id="next-prompt" rows="14" spellcheck="false">${H(text)}</textarea><p class="small muted"><span id="next-count">${fmt(text.length)}</span> characters.${ahead.edited?' You changed it yourself. <button type="button" class="subtle-link" id="next-reset">Write it again from my answers</button>':''}</p>
 <div class="make-actions"><button type="button" class="button button-primary" id="next-copy">Copy it</button>${ai?.url?`<a class="button button-outline" href="${H(ai.url)}" target="_blank" rel="noopener noreferrer">Open ${H(ai.name)} ↗</a>`:''}</div></section>
 ${isOwn(t)?'':`<section class="panel make-part"><h2>3. Found something?</h2><p>Paste the titles you like, one on each line. They’re looked up, and go on your ${H(waitName(t).toLowerCase())} with cover and all.</p><label class="visually-hidden" for="next-answer">Titles</label><textarea id="next-answer" rows="4" maxlength="4000">${H(ahead.answer)}</textarea><div class="make-actions"><button type="button" class="button button-outline" id="next-add">Add them</button></div></section>`}`;
}

// ------------------------------------------------------------------ events
function openNext(type='',tab='mood'){Object.assign(ahead,{type:names[type]?type:ahead.type,tab,past:[],asked:false,edited:''});navigate('what-next')}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(hit('#pick-one')){drawPool=null;pickOne()}
 else if(hit('#draw-again'))drawPool?drawAgain(drawPool):pickOne()
 else if(b=hit('[data-drawn-open]'))viewItem(+b.dataset.drawnOpen);
 else if(b=hit('[data-next-open]'))openNext(b.dataset.nextOpen);
 else if(b=hit('[data-next-draw]')){const t=aheadType(),ids=nextItems(t).filter(i=>b.dataset.nextDraw==='all'||['Backlog','Up Next'].includes(i.like)).map(i=>i.id);drawAgain({ids:b.dataset.nextDraw==='all'?totals(t).map(i=>i.id):ids,last:null})}
 else if(b=hit('[data-mood]')){const k=b.dataset.mood,on=ahead.moods.includes(k);if(!on&&ahead.moods.length>2){toast('Three moods at once is plenty',true);return}ahead.moods=on?ahead.moods.filter(m=>m!==k):[...ahead.moods,k];b.setAttribute('aria-pressed',String(!on));ahead.past=[];if(ahead.asked)nextShow()}
 else if(hit('#next-go')){ahead.asked=true;ahead.past=[];ahead.seed=String(Date.now());nextShow();$('#next-out')?.scrollIntoView({behavior:'smooth',block:'start'})}
 else if(hit('#next-more')){ahead.past.push(...ahead.shown);nextShow();$('#next-out')?.scrollIntoView({block:'start'})}
 else if(hit('#next-restart')){ahead.past=[];nextShow()}
 else if(hit('#next-fill'))nextLookUp(aheadType());
 else if(b=hit('[data-next-take]'))busyButton(b,async()=>{const id=+b.dataset.nextTake,i=state.items.find(x=>x.id===id);if(statusBase(i.attrs.status)!=='Up Next'){const r=await api('/items/'+id,{method:'PATCH',body:JSON.stringify({attrs:{status:'Up Next'}})});state.items[state.items.findIndex(x=>x.id===id)]=r.item;toast(`${i.title} is up next`)}nextShow()});
 else if(b=hit('#next-copy'))busyButton(b,async()=>{await copyText($('#next-prompt').value);toast('Copied. Paste it in your AI')});
 else if(hit('#next-reset')){ahead.edited='';render()}
 else if(hit('#next-add')){const text=$('#next-answer').value.split('\n').map(l=>l.replace(/^\s*(?:[-*•]|\d+[.)])\s*/,'').replace(/\*\*/g,'').trim()).filter(Boolean).join('\n');if(!text){toast('Paste at least one title first',true);return}const t=aheadType();ahead.answer='';several.status=waitName(t);sevStart(t,text)}
});
// The two buttons on the page itself draw from a list of their own, not from a filtered library.
let drawPool=null;
function drawAgain(pool){
 const list=pool.ids.map(id=>state.items.find(i=>i.id===id)).filter(Boolean);if(!list.length){drawPool=null;toast('There’s nothing to pick from',true);return}
 const rest=list.length>1?list.filter(i=>i.id!==pool.last):list,random=new Uint32Array(1);crypto.getRandomValues(random);const i=rest[random[0]%rest.length];drawPool={...pool,last:i.id};
 const keep=[state.filter,state.cat,state.q];[state.filter,state.cat,state.q]=['all','',''];showDrawn(i,list.length);[state.filter,state.cat,state.q]=keep;
}
document.addEventListener('change',e=>{const t=e.target,n=t.name;
 if(n==='next-tab'){ahead.tab=t.value;ahead.edited='';render();$('[name=next-tab]:checked')?.focus()}
 else if(n==='next-type'){Object.assign(ahead,{type:t.value,past:[],asked:false,edited:'',genres:[]});render();$('[name=next-type]:checked')?.focus()}
 else if(t.id==='next-done'||t.id==='next-waiting'){ahead[t.id.slice(5)]=t.checked;ahead.past=[];if(ahead.asked)nextShow()}
 else if(['next-kind','next-known','next-genre'].includes(n)||['next-size','next-named'].includes(t.id)){
  if(n==='next-kind')ahead.kind=t.value;else if(n==='next-known')ahead.known=t.value;else if(n==='next-genre')ahead.genres=[...document.querySelectorAll('[name=next-genre]:checked')].map(x=>x.value);else if(t.id==='next-size')ahead.size=t.value;else ahead.named=t.checked;
  ahead.edited='';if(n==='next-kind'){render();$('[name=next-kind]:checked')?.focus()}else nextPromptShow();
 }
});
const nextPromptShow=()=>{const box=$('#next-prompt');if(!box)return;box.value=nextText(aheadType());$('#next-count').textContent=fmt(box.value.length)};
document.addEventListener('input',e=>{
 if(e.target.id==='next-wish'){ahead.wish=e.target.value;if(!ahead.edited)nextPromptShow()}
 else if(e.target.id==='next-prompt'){ahead.edited=e.target.value;$('#next-count').textContent=fmt(e.target.value.length)}
 else if(e.target.id==='next-answer')ahead.answer=e.target.value;
});
