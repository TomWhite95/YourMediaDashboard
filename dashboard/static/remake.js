/* Make my own version: untick what you don't want in a finished guide, and get your own back. No AI. The work is done by remake.py on this PC. */
'use strict';
const freshRemake=()=>({from:null,d:null,error:'',out:new Set(),anyway:new Set(),add:new Set(),view:'section',open:new Set(),c:null,voice:'own',to:'',busy:false,done:null,run:0,ask:false,ag:null});
let rem=freshRemake();
// ask: with my AI, or without? A version that was made already goes straight to the ticks.
// flow: {title, item} when it comes from Add a guide. Then it goes straight on that game, and on to the dares.
const remakeFrom=(from,ask=true,flow=null)=>{rem={...freshRemake(),from,ask,ag:flow};navigate('remake');scrollTo({top:0})};
const remakeGuide=()=>rem.from?.ready?shared.list?.find(x=>x.n===+rem.from.ready):null,remakeItem=()=>rem.from?.item?state.items.find(i=>String(i.id)===rem.from.item):null;
const remakeName=()=>rem.ag?.title||remakeItem()?.title||rem.d?.title||remakeGuide()?.game||'';
function remakeAsk(){
 const no=Boolean(rem.error),by=rem.d?.by||remakeGuide()?.by||'',card=(k,off,title,text)=>`<button type="button" class="guide-card rem-way" data-rem-way="${k}" ${off?'disabled':''}><b>${title}</b><span>${text}</span></button>`;
 return `<p class="tick-title" id="rem-q">How would you like to make it?</p><div class="guide-cards two" role="group" aria-labelledby="rem-q">${card('hand',no,mark('hammer')+' Without AI',no?'This guide can’t be read that way.':'Untick what you don’t want, and keep the rest. Ready straight away.')}${card('ai',false,mark('spark')+' With my AI','Tell it what you’d like instead, and it makes you a new one. Takes a while.')}</div>
 ${by?`<p class="small muted">The guide is by ${H(by.replace(/,? with AI$/,''))}. Yours says so.</p>`:''}<div class="make-actions"><button type="button" class="button button-outline" data-rem-back>← Back</button></div>`;
}
async function loadRemake(){
 const from=rem.from;try{const d=await api('/remake?'+new URLSearchParams(from));if(rem.from!==from)return;const b=d.before||{};
  rem.d=d;rem.out=new Set(b.out||[]);rem.anyway=new Set(b.anyway||[]);rem.add=new Set(b.add||[]);rem.voice=b.voice||(d.lines?'own':'neutral');rem.view=d.views.length>1?'label':'section';
  if(from.ready){const g=shared.list?.find(x=>x.n===+from.ready),m=g&&mineFor(g);rem.to=String((m&&m.sure>=2?m.item.id:d.games.find(x=>sameTitle(x.title,d.game)>=3)?.id)||'new')}
  await countRemake(true)}catch(e){if(rem.from===from)rem.error=e.message}
 if(state.page!=='remake')return;const box=$('#rem-ask');if(!box)return render();
 const at=document.activeElement?.dataset.remWay;box.innerHTML=remakeAsk();if(at)box.querySelector(`[data-rem-way="${at}"]`)?.focus();
}
const remakeBody=()=>({...rem.from,out:[...rem.out],anyway:[...rem.anyway],add:[...rem.add],voice:rem.voice});
let remakeTimer=0;
async function countRemake(now=false){
 clearTimeout(remakeTimer);const run=++rem.run,me=rem,go=async()=>{try{const c=await api('/remake',{method:'POST',body:JSON.stringify({do:'count',...remakeBody()})});if(me===rem&&run===rem.run){rem.c=c;drawRemake()}}catch(e){toast(e.message,true)}};
 if(now)return go();remakeTimer=setTimeout(go,150);
}
// ---- the groups, in the order of the guide. What the guide left out itself comes last, unticked.
const remakeKey=r=>rem.view==='label'?rem.d.labels[r.label]||'Everything else':r.section;
function remakeGroups(){
 const map=new Map(),put=(key,box,r)=>{const id=(box?'+':'')+key;if(!map.has(id))map.set(id,{id,name:key,box,rows:[]});map.get(id).rows.push(r)};
 rem.d.rows.forEach(r=>put(remakeKey(r),false,r));rem.d.left.forEach(r=>put(remakeKey(r),true,r));return [...map.values()];
}
const isIn=(g,r)=>g.box?rem.add.has(r.id):!rem.out.has(r.id),remG=n=>`${Math.round(n*100)/100} G`;
const remakeSum=()=>{const c=rem.c;return c?c.count?`<b>${fmt(c.count)} ${c.count===1?'achievement':'achievements'}, ${remG(c.total)}</b><span>${c.auto?`${fmt(c.auto)} ${c.auto===1?'ticks itself':'tick themselves'}`:'You tick them off yourself'}</span>`:'<b>Nothing in it</b><span>Tick at least one.</span>':'<b>Counting…</b><span>&nbsp;</span>'};
function remakeGroup(g){
 const on=g.rows.filter(r=>isIn(g,r)),gone=new Set((rem.c?.gone||[]).map(x=>x.id)),worth=on.reduce((n,r)=>n+(rem.c?.points[r.id]||0),0),open=rem.open.has(g.id),sample=g.rows.find(r=>!r.secret)||g.rows[0];
 return `<li class="rem-group ${on.length?'':'out'}"><div class="rem-head"><label class="tick"><input type="checkbox" data-rem-group="${H(g.id)}" data-some="${on.length&&on.length<g.rows.length?1:''}" ${on.length===g.rows.length?'checked':''}><span><b>${H(g.name)}</b><small>For example: ${H(sample.desc||sample.title)}</small></span></label><span class="rem-n">${on.length<g.rows.length&&on.length?`${fmt(on.length)} of `:''}${fmt(g.rows.length)}</span><span class="own-g">${worth?remG(worth):'—'}</span><button type="button" class="rem-open" data-rem-open="${H(g.id)}" aria-expanded="${open}" aria-label="${open?'Close':'Open'} ${H(g.name)}">${open?'▴':'▾'}</button></div>
 ${open?`<ul class="rem-rows">${g.rows.map(r=>`<li><label class="tick"><input type="checkbox" data-rem-one="${H(r.id)}" data-box="${g.box?1:''}" ${isIn(g,r)?'checked':''}><span>${H(r.title)}${r.desc?`<small>${H(r.desc)}</small>`:''}</span></label><span class="own-g">${gone.has(r.id)?'goes too':isIn(g,r)&&rem.c?.points[r.id]?remG(rem.c.points[r.id]):'—'}</span></li>`).join('')}</ul>`:''}</li>`;
}
function remakeGone(){
 const gone=rem.c?.gone||[],kept=[...rem.anyway].map(id=>rem.d.rows.find(r=>r.id===id)).filter(r=>r&&!rem.out.has(r.id));if(!gone.length&&!kept.length)return '';
 return `<div class="make-note rem-gone">${gone.length?`<b>${gone.length===1?'One more goes':`${fmt(gone.length)} more go`} with ${gone.length===1?'it':'them'}, because ${gone.length===1?'it needs':'they need'} something you left out.</b><ul>${gone.slice(0,40).map(x=>`<li><span>${H(x.say)}<small>Needs: ${H(x.why)}</small></span><button type="button" class="subtle-link" data-rem-keep="${H(x.id)}">Keep it anyway</button></li>`).join('')}</ul>${gone.length>40?`<p>And ${fmt(gone.length-40)} more.</p>`:''}`:''}${kept.length?`<p class="small">Kept anyway: ${kept.map(r=>`${H(r.desc||r.title)} <button type="button" class="subtle-link" data-rem-drop="${H(r.id)}">Take it out</button>`).join(', ')}</p>`:''}</div>`;
}
function remakeList(){const groups=remakeGroups(),mine=groups.filter(g=>!g.box),box=groups.filter(g=>g.box);return `<ul class="rem-groups">${mine.map(remakeGroup).join('')}</ul>${remakeGone()}${box.length?`<div class="rem-also"><h2>Put these in as well?</h2><p>In the game, but not in this guide. They get a plain achievement each.</p><ul class="rem-groups">${box.map(remakeGroup).join('')}</ul></div>`:''}`}
function drawRemake(){
 if(state.page!=='remake'||!rem.d)return;const at=document.activeElement,keep=['data-rem-group','data-rem-one','data-rem-open'].find(k=>at?.hasAttribute?.(k)),v=keep&&at.getAttribute(keep),box=$('#rem-list'),sum=$('#rem-sum');if(sum)sum.innerHTML=remakeSum();if(!box)return;const tops=[...box.querySelectorAll('.rem-rows')].map(x=>x.scrollTop);
 box.innerHTML=remakeList();box.querySelectorAll('[data-some="1"]').forEach(x=>x.indeterminate=true);box.querySelectorAll('.rem-rows').forEach((x,n)=>x.scrollTop=tops[n]||0);const b=$('#rem-build');if(b)b.disabled=!rem.c?.count;if(keep)box.querySelector(`[${keep}="${CSS.escape(v)}"]`)?.focus({preventScroll:true});
}
function remakePage(){
 try{const kept=localStorage.getItem('remake');if(kept){localStorage.removeItem('remake');const id=kept.replace(/\D/g,'');rem={...freshRemake(),from:{item:id},ask:!kept.endsWith('=')}}}catch{}
 const d=rem.d,called=remakeName(),mine=Boolean(d?.back||d?.before&&Object.keys(d.before).length),back=rem.ag?'<button type="button" class="ag-back" data-ag="have">← Back</button>':rem.from&&!rem.ask&&!rem.done&&!mine?'<button type="button" class="ag-back" data-rem-ask>← Back</button>':'';
 const page=(title,text,body)=>`<div class="ag" id="rem">${back}<div class="ag-head">${called?`<div class="ag-game">${H(called)}</div>`:''}<h1 tabindex="-1">${title}</h1>${text?`<p>${text}</p>`:''}</div>${body}</div>`;
 if(!rem.from)return page('Make a guide yours','Open a guide, or find a ready-made one, and press <b>Make my own version</b> there.','<button type="button" class="ag-main" data-to="find-guide">Find a ready-made one</button>');
 if(rem.ask){if(!d&&!rem.error&&!rem.busy){rem.busy=true;loadRemake().finally(()=>rem.busy=false)}return page('Make it yours','Start from this guide, and change what you like.',`<div id="rem-ask">${remakeAsk()}</div>`)}
 const ai=text=>`<button type="button" class="ag-quiet" data-rem-ai>${text}</button>`;
 if(rem.error)return page('This one can’t be changed here','',`<p class="ag-note bad" role="alert">${H(rem.error)}</p>${rem.ag?'<button type="button" class="ag-main" data-ag="have">Back to the guide</button>':''}${ai('Make one with my AI instead')}`);
 if(!d){if(!rem.busy){rem.busy=true;loadRemake().finally(()=>rem.busy=false)}return page('Make it yours','','<p class="guide-look" role="status"><i aria-hidden="true"></i>Reading the guide…</p>')}
 if(rem.done)return page(`✓ ${H(rem.done.text)}`,rem.done.id?`${rem.done.moved?`${fmt(rem.done.moved)} you had earned already ${rem.done.moved===1?'is':'are'} still earned. `:''}${rem.done.auto?'Open it and press <b>Turn it on</b>, so it ticks itself.':''}`:'It’s in your downloads.',`${rem.done.id?`<a class="ag-main" href="/walkthrough/${rem.done.id}">Take me to my guide</a>`:''}<button type="button" class="ag-quiet" data-rem-again>Change it some more</button>`);
 const voices=[...(d.lines?[{id:'own',name:'Keep its own lines',text:'What pops up stays as its maker wrote it.'}]:[]),...d.voices];
 setTimeout(drawRemake);
 return page('Make it yours','',`<p class="rem-sum" id="rem-sum" role="status">${remakeSum()}</p>
 <section class="ag-part"><h2>In this guide</h2><p>Untick what you don’t want. It’s still 1000 G.${d.by?` The guide is by ${H(d.by)}, and yours says so.`:''}</p>${d.types.length?`<div class="steam-tools"><span class="small muted">Start from:</span>${[['','The whole guide'],...d.types.map(t=>[t.id,t.name])].map(([k,l])=>`<button type="button" class="button button-outline" data-rem-type="${k}">${H(l)}</button>`).join('')}</div>`:''}
 ${d.views.length>1?`<div class="where-tabs" role="radiogroup" aria-label="Sorted by">${d.views.map(v=>`<label><input type="radio" name="rem-view" value="${v.id}" ${rem.view===v.id?'checked':''}><span>${H(v.name)}</span></label>`).join('')}</div>`:''}<div id="rem-list">${remakeList()}</div></section>
 <section class="ag-part"><h2>How should it sound?</h2><div class="rem-says" role="radiogroup" aria-label="How should it sound?">${voices.map(v=>`<label><input type="radio" name="rem-voice" value="${H(v.id)}" ${rem.voice===v.id?'checked':''}><span><b>${H(v.name)}</b><small>${H(v.text)}</small></span></label>`).join('')}</div></section>
 ${rem.ag?'':rem.from.item?`<p>It takes the place of the guide on <b>${H(d.title)}</b>. The one it came from is kept, so you can change it again or go back. What you’ve earned stays earned.</p>`:`<label class="import-type">Save it to <select id="rem-to"><option value="new" ${rem.to==='new'?'selected':''}>A new game in my backlog</option>${d.games.map(g=>`<option value="${g.id}" ${rem.to===String(g.id)?'selected':''}>${H(g.title)}${g.guide?' (has a guide)':''}</option>`).join('')}</select></label>`}
 ${rem.ag?agHas():''}${d.reads&&!d.trusted?'<p class="ag-note">Nobody has checked this guide yet, so your version won’t read your save.</p>':''}<p class="small muted">It gets the standard layout. ${d.art?'Your artwork comes along.':state.profile.steamgriddb?'Your dashboard looks for artwork.':''}</p>
 <div class="field-error" id="rem-error" role="alert"></div><div class="ag-end"><button type="button" class="ag-main" id="rem-build" ${rem.c?.count?'':'disabled'}>${rem.from.item?'Save my version':'Add my version'}</button>${ai('Want something that isn’t here? Ask my AI')}<button type="button" class="ag-quiet" id="rem-file">Only download the file</button>${d.back?`<button type="button" class="ag-quiet" id="rem-back">${d.back==='before'?'Go back to the guide you had before':'Go back to the guide it came from'}</button>`:''}</div>`);
}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-remake]')){remakeFrom({ready:b.dataset.remake});return}
 if(state.page!=='remake')return;
 if(hit('[data-rem-back]')){if(rem.from.ready)return openReady(+rem.from.ready);location.href='/walkthrough/'+rem.from.item;return}
 if(hit('[data-rem-ask]')){rem.ask=true;return render()}
 if(hit('[data-rem-way="hand"]')){rem.ask=false;render();scrollTo({top:0});return}
 if(b=hit('[data-rem-open]')){const k=b.dataset.remOpen;rem.open.has(k)?rem.open.delete(k):rem.open.add(k);return drawRemake()}
 if(b=hit('[data-rem-keep]')){rem.anyway.add(b.dataset.remKeep);return void countRemake()}
 if(b=hit('[data-rem-drop]')){rem.anyway.delete(b.dataset.remDrop);return void countRemake()}
 if(b=hit('[data-rem-type]')){const t=rem.d.types.find(x=>x.id===b.dataset.remType);rem.anyway.clear();rem.out=new Set(t?rem.d.rows.filter(r=>!t.labels.includes(r.label)).map(r=>r.id):[]);rem.add=new Set(t?.id==='completionist'?rem.d.left.map(r=>r.id):[]);drawRemake();return void countRemake()}
 if(hit('[data-rem-again]')){rem={...freshRemake(),ask:false,from:rem.done.id?{item:String(rem.done.id)}:rem.from};return render()}
 if(b=hit('[data-rem-ai],[data-rem-way="ai"]')){const d=rem.d,from=rem.from,item=remakeItem(),g=remakeGuide(),title=rem.ag?.title||item?.title||d?.title||g?.game||'';if(from.made)return agBuild(true);return void busyButton(b,async()=>{if(d?d.reads&&d.trusted:true)await (from.item?mapPost({do:'take',item:from.item}):mapPost({do:'ready',n:+from.ready,game:title})).catch(()=>{});ownVersion(title,item?.attrs.platform||shortPlatform(g?.platform),{from:from.item?'item:'+from.item:'ready:'+from.ready,by:(d?.by||g?.by||'').replace(/,? with AI$/,'')})})}
 const fail=err=>{const x=$('#rem-error');if(x)x.textContent=err.message;else toast(err.message,true)};
 if(b=hit('#rem-file'))return void busyButton(b,async()=>{try{const r=await api('/remake',{method:'POST',body:JSON.stringify({do:'build',to:'file',...remakeBody()})}),a=document.createElement('a'),u=URL.createObjectURL(new Blob([r.html],{type:'text/html'}));a.href=u;a.download=r.file;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000);toast('It’s in your downloads')}catch(err){fail(err)}});
 const take=r=>{const n=state.items.findIndex(x=>x.id===r.item.id);n<0?state.items.unshift(r.item):state.items[n]=r.item};
 if(b=hit('#rem-back')){if(confirm('Go back to it? Your own version is taken away. What you’ve earned stays earned.'))busyButton(b,async()=>{try{const r=await api('/remake',{method:'POST',body:JSON.stringify({do:'back',...rem.from})});take(r);rem.done={id:r.item.id,text:'That guide is back.'};render()}catch(err){fail(err)}});return}
 if(b=hit('#rem-build')){
  if(rem.ag)return void busyButton(b,async()=>{try{await agKeepMine(remakeBody())}catch(err){fail(err)}});
  const to=rem.from.item?null:rem.to==='new'?'new':+rem.to,had=to&&to!=='new'&&rem.d.games.find(g=>g.id===to)?.guide;if(had&&!confirm('That game has a guide already. Put this one in its place? The old one is kept, and you can go back to it.'))return;
  busyButton(b,async()=>{try{const r=await api('/remake',{method:'POST',body:JSON.stringify({do:'build',...remakeBody(),...(to?{to}:{})})});take(r);rem.done={id:r.item.id,moved:r.moved,auto:r.auto,text:`Built: ${fmt(r.count)} achievements, ${remG(r.total)}.`};if(r.art_wanted&&state.profile.steamgriddb)addGuideArt({id:r.item.id,name:r.item.title});render();scrollTo({top:0})}catch(err){fail(err)}})}
});
document.addEventListener('change',e=>{
 const t=e.target;if(state.page!=='remake'||!rem.d)return;
 const set=(r,box,on)=>{const s=box?rem.add:rem.out;on===Boolean(box)?s.add(r.id):s.delete(r.id)};
 if(t.dataset.remGroup!==undefined){const g=remakeGroups().find(x=>x.id===t.dataset.remGroup);g.rows.forEach(r=>set(r,g.box,t.checked));drawRemake();countRemake()}
 else if(t.dataset.remOne!==undefined){set({id:t.dataset.remOne},t.dataset.box==='1',t.checked);drawRemake();countRemake()}
 else if(t.name==='rem-view'){rem.view=t.value;rem.open.clear();drawRemake()}
 else if(t.name==='rem-voice')rem.voice=t.value;
 else if(t.id==='rem-to')rem.to=t.value;
});
