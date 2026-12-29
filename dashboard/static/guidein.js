/* Your Media Dashboard: adding a finished guide, however it arrives. */
'use strict';
let inbox={card:null,item:'',before:'',found:[],here:true,done:null,error:'',busy:''},guideTimer=0;
const toBase64=blob=>new Promise((ok,no)=>{const r=new FileReader();r.onerror=()=>no(Error('That file could not be read. Try again.'));r.onload=()=>ok(String(r.result).split(',')[1]||'');r.readAsDataURL(blob)});
async function readGuide(blob,before=''){
 if(!blob.size)throw Error('That file is empty. Download it again.');if(blob.size>14*1024*1024)throw Error('That file is too big to be a guide.');
 return api('/guides/read',{method:'POST',body:JSON.stringify({filename:blob.name||'',data:await toBase64(blob),before})});
}
function addGuideFor(id){inbox={...inbox,item:String(id),card:null,done:null,error:'',before:''};navigate('add-guide');watchGuides()}

// ---- one page for every way to get a guide
const GUIDE_PAGES=['find-guide','make','ask-ai','build','steam-guides','add-guide','episodes','maps','remake'];
const drawn=d=>`<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const GUIDE_ICONS={build:drawn('<rect x="4" y="4" width="16" height="16" rx="3.5"/><path d="M9 9h.01M15 9h.01M9 15h.01M15 15h.01"/>'),make:drawn('<path d="M12 3.5l2.1 6.4 6.4 2.1-6.4 2.1L12 20.5l-2.1-6.4L3.5 12l6.4-2.1z"/>'),'add-guide':drawn('<path d="M14 3H7.5A1.5 1.5 0 0 0 6 4.5v15A1.5 1.5 0 0 0 7.5 21h9a1.5 1.5 0 0 0 1.5-1.5V7z"/><path d="M14 3v4h4"/>'),episodes:drawn('<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 20.5h8"/>'),'steam-guides':drawn('<path d="M12 3.5l9 4.5-9 4.5L3 8z"/><path d="M3 12.5l9 4.5 9-4.5"/>')};
// It starts with the game. What was typed and what was looked for stay while you're on this page.
let seek={q:'',asked:'',item:0};
const seekTop=()=>shared.list?.length?`${fmt(shared.list.filter(g=>g.ready).length)} are ready to use. No AI needed. <button type="button" class="subtle-link" data-seek-all>See them all</button>`:shared.error?`The list of ready-made guides couldn’t be fetched. <button type="button" class="subtle-link" data-seek-again>Try again</button>`:'Fetching the list of ready-made guides…';
const seekHits=()=>{const rows=shared.list.map(g=>({g,n:howWell({game:g.game},seek.asked)})).filter(x=>x.n),top=Math.max(0,...rows.map(x=>x.n));return (top>=100?rows.filter(x=>x.n>=20):rows).sort((a,b)=>b.n-a.n||sortBest(b.g)-sortBest(a.g)||byName(a.g,b.g)).map(x=>x.g)};
const seekMake=(first=true)=>`<div class="make-actions"><button type="button" class="button ${first?'button-primary':'button-outline'}" data-seek-build>Build it without AI</button><button type="button" class="button button-outline" data-seek-make>Make it with my AI</button></div>`;
function seekBody(){
 if(!seek.asked){
  const row=(to,name,text)=>`<li><button type="button" ${to==='add-guide'?'data-guide-own':`data-to="${to}"`}><span class="guide-icon">${GUIDE_ICONS[to]}</span><span><b>${name}</b><small>${text}</small></span></button></li>`,card=(to,name,text)=>`<button type="button" class="guide-road" data-to="${to}"><span class="guide-icon">${GUIDE_ICONS[to]}</span><span><b>${name}</b><small>${text}</small></span></button>`;
  const more=[row('add-guide','Add one I already have','A file, or a page of code from your AI'),names.shows?row('episodes','Make a TV episode guide','Every episode, with dates'):'',row('steam-guides','Do all my Steam games at once','A guide for each, from its own achievements'),''].join('');
  return `<h2 class="guide-part">Or make your own</h2><div class="guide-roads">${card('build','Without AI','Get dealt a hand of dares, paste a walkthrough, or write your own.')}${card('make','With my AI','It looks the game up and builds the guide. Uses your own AI plan.')}</div><h2 class="guide-part">Something else</h2><ul class="guide-more">${more}</ul>`;
 }
 if(!shared.list)return `<p class="guide-look"><i aria-hidden="true"></i>Looking…</p>`;
 if(shared.error&&!shared.list.length)return `<section class="panel seek-none"><h2>The list couldn’t be fetched</h2><p>${H(shared.error)} You can still make your own. The game’s filled in for you.</p>${seekMake()}</section>`;
 const hits=seekHits(),q=H(seek.asked);if(!hits.length)return `<section class="panel seek-none"><h2>Nobody’s shared one for ${q} yet</h2><p>Make your own? The game’s filled in for you.</p>${seekMake()}</section>`;
 const was=shared.q;shared.q=seek.asked;const cards=sharedCards(hits.slice(0,6));shared.q=was;
 return `<h2 class="guide-part">${hits.length===1?'Somebody made one':'These are ready to use'}</h2>${cards}${hits.length>6?`<p><button type="button" class="subtle-link" data-seek-all="${q}">See all ${fmt(hits.length)}</button></p>`:''}<section class="panel seek-none"><h2>Not what you’re after?</h2><p>Make your own. The game’s filled in for you.</p>${seekMake(false)}</section>`;
}
function seekDraw(){if(state.page!=='guides'||!$('#seek-body'))return;$('#seek-top').innerHTML=seekTop();$('#seek-body').innerHTML=seekBody()}
function seekFor(q){seek.asked=q.trim();seekDraw();if(seek.asked&&shared.error&&!shared.list?.length){shared.list=null;shared.error='';seekDraw();loadShared()}}
function guidesPage(){
 if(!names.games)return `${heading('Episode guides','Tick off every episode as you watch.','✦ — GUIDES —')}<div class="guide-roads"><button type="button" class="guide-road" data-to="episodes"><span class="guide-icon">${GUIDE_ICONS.episodes}</span><span><b>Make a TV episode guide</b><small>Every episode of a show with its date and a short description. Shows how far you are, and when the next one is due. No AI needed.</small></span></button></div>`;
 if(!shared.list)loadShared();
 const also=where=>`<div class="heading-actions guides-${where}"><button type="button" class="button button-outline" data-to="maps">What ticks itself</button><button type="button" class="button button-outline" data-to="settings" data-at="guides">Settings</button></div>`;
 return `${heading('Guides','A checklist for one game or show. Tick things off as you go.','✦ — GUIDES —',also('top'))}
 <form id="seek" class="seek"><label for="seek-q">What are you playing?</label><div class="seek-row">${combo('seek-q','maxlength="150" placeholder="Type a game"',seek.q,[['Your games',totals('games').map(i=>i.title).sort((a,b)=>a.localeCompare(b))]])}<button class="button button-primary" type="submit">Find a guide</button></div><p id="seek-top" role="status">${seekTop()}</p></form>
 <div id="seek-body">${seekBody()}</div>${also('end')}`;
}
const guidesBack=()=>state.page==='ask-ai'&&ask.id?`<a class="subtle-link guides-back" href="/walkthrough/${ask.id}">← Back to the guide</a>`:state.page==='maps'&&mapShown.game?'<button type="button" class="subtle-link guides-back" data-map-list>← What ticks itself</button>':state.page==='find-guide'&&shared.one?'<button type="button" class="subtle-link guides-back" data-ready-list>← Ready-made guides</button>':'<button type="button" class="subtle-link guides-back" data-to="guides">← Guides</button>';

// ---- guides waiting in Downloads
function foundGuides(){
 if(!inbox.here)return '<p class="small muted">Saved files are found by themselves only on the PC your dashboard runs on. Here, choose the file or paste the code.</p>';
 if(!inbox.found.length)return '<p class="guide-look"><i aria-hidden="true"></i>Watching your Downloads folder and Desktop…</p>';
 return `<ul class="retro-hits guide-found">${inbox.found.map(f=>`<li><button type="button" data-guide-found="${f.id}"><b>${H(f.game||f.name)}</b><span>${H(f.folder)}, ${agoText(f.at)}</span><em>Add it →</em></button><button type="button" class="guide-skip" data-guide-skip="${f.id}" aria-label="Don’t show ${H(f.game||f.name)} again">×</button></li>`).join('')}</ul>`;
}
// Downloads and the Desktop are only looked at while "Add one I already have" is open.
async function watchGuides(){
 clearTimeout(guideTimer);if(state.page!=='add-guide')return;
 if((names.games||names.shows)&&!document.hidden&&!$('#app').classList.contains('hidden'))try{
  const r=await api('/guides/found'),was=inbox.found.map(f=>f.id).join(),here=inbox.here;inbox.here=r.here;inbox.found=r.found;
  if(was!==r.found.map(f=>f.id).join()){const box=$('#guide-waiting');if(box)box.innerHTML=foundGuides()}
  if(here!==r.here&&state.page==='add-guide'&&!inbox.card&&!inbox.busy&&!inbox.done&&!$('#guide-text')?.value)render();
 }catch{}
 clearTimeout(guideTimer);if(state.page==='add-guide')guideTimer=setTimeout(watchGuides,3000);
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!$('#app')?.classList.contains('hidden'))watchGuides()});

// ---- the page
function addGuidePage(){
 const top=heading('Add a finished guide','Any way you like. You don’t need to open the file, or know what’s in it.','✦ — GUIDES —');
 if(inbox.busy)return `${top}<section class="panel make-part"><p class="guide-look"><i aria-hidden="true"></i>${H(inbox.busy)}</p></section>`;
 if(inbox.done)return top+guideDone();if(inbox.card)return top+guideCard();
 return `${top}${inbox.error?`<div class="make-note" role="alert"><b>That didn’t work, but nothing is lost.</b><p>${H(inbox.error)}</p></div>`:''}
 ${inbox.here?`<section class="panel make-part"><h2>Saved it? It’s here</h2><div id="guide-waiting">${foundGuides()}</div><p class="small muted">Save the guide from your AI and it shows up by itself. Only web pages, text files and ZIPs from the last few days are looked at, only while your dashboard is open, and nothing leaves your PC.</p></section>`:''}
 <section class="panel make-part"><h2>Got a page of code?</h2><p>That’s the guide too. Press <b>Copy</b> on the code in your AI. If a file opened as code, click in it, press <b>Ctrl + A</b>, then <b>Ctrl + C</b>. Then:</p><div class="make-actions"><button type="button" class="button button-primary" data-guide-paste>Paste it here</button></div><label class="steam-store" for="guide-text">Or click in this box and press Ctrl + V</label><textarea id="guide-text" rows="4" spellcheck="false" autocomplete="off"></textarea></section>
 <section class="panel make-part"><h2>Or choose the file</h2><label class="drop-zone" id="guide-drop" for="guide-file"><b>Choose the file, or drop it anywhere on this page</b><span>Its name usually ends in -tracker.html. A text file or a ZIP works too.</span><input id="guide-file" class="visually-hidden" type="file"></label></section>`;
}
const guideKind=r=>r?.show?'shows':'games',guideTitle=r=>r.show?r.game.replace(/: (Season \d+|Specials)$/,''):r.game;
function guideTarget(){
 if(draftFor(guideKind(inbox.card))&&draft.wantsGuide&&!inbox.item)return 'draft';
 const r=inbox.card,preset=state.items.find(i=>String(i.id)===inbox.item),match=preset||state.items.find(i=>i.type===guideKind(r)&&sameTitle(i.title,guideTitle(r))===3);
 return match?String(match.id):'new';
}
function guideCard(){
 const r=inbox.card;
 if(!r.whole)return `<section class="panel make-part"><h2>Nearly there: the end is missing</h2><p>${r.game?`This is your guide for <b>${H(r.game)}</b>, but it`:'It'} stops halfway. AIs do that when a page is long. Nothing is wrong with what you have.</p><ol class="help-steps"><li><span class="help-num">1</span><div><strong>Ask for the rest</strong><p>In the same chat, write <b>continue</b> and send it. <button type="button" class="subtle-link" data-guide-copy="continue">Copy that word</button></p></div></li><li><span class="help-num">2</span><div><strong>Copy the new part, and paste it here</strong><p>It’s joined to what you already have.</p><div class="make-actions"><button type="button" class="button button-primary" data-guide-paste>Paste the next part</button></div><textarea id="guide-text" rows="3" spellcheck="false" aria-label="Or paste the next part in this box" placeholder="Or click here and press Ctrl + V"></textarea></div></li></ol>${inbox.error?`<p class="field-error" role="alert">${H(inbox.error)}</p>`:''}<button type="button" class="subtle-link" data-guide-again>Start again</button></section>`;
 const target=inbox.target||guideTarget(),kind=guideKind(r),thing=kind==='shows'?'show':'game',games=state.items.filter(i=>i.type===kind||String(i.id)===inbox.item).sort((a,b)=>a.title.localeCompare(b.title)),item=games.find(i=>String(i.id)===target);
 return `<section class="panel make-part"><h2>✓ Got it${r.game?`: ${H(r.game)}`:''}</h2>${r.by?`<p>Made by ${H(r.by)}.</p>`:''}${r.gaps?'<div class="make-note"><b>Your AI may have left something out.</b><p>There’s a note in the code like “rest stays the same”. You can add it and see, or ask your AI: “Give me the whole page again, with nothing left out.”</p></div>':''}${r.score||r.show?'':'<div class="make-note"><b>It doesn’t seem to keep score.</b><p>You can still add it and tick things off, but it may not earn Gamerscore.</p></div>'}
 <div class="form-field"><label for="guide-target">Which ${thing} is it for?</label><select id="guide-target">${draftFor(kind)?`<option value="draft" ${target==='draft'?'selected':''}>${H(draftTitle())}, which you’re adding</option>`:''}<option value="new" ${target==='new'?'selected':''}>${r.game?`${H(r.game)} (new, in my backlog)`:`A new ${thing}`}</option>${games.map(g=>`<option value="${g.id}" ${target===String(g.id)?'selected':''}>${H(g.title)}${seasonName(g)?', '+H(seasonName(g).toLowerCase()):''}</option>`).join('')}</select></div>
 ${target==='new'&&!r.game?`<div class="form-field"><label for="guide-name">What’s the ${thing} called?</label><input id="guide-name" maxlength="150" autocomplete="off" value="${H(inbox.name||'')}"></div>`:''}
 ${item?.walkthrough_file?'<p class="small muted">It already has a guide. This one takes its place. If it’s a newer version of the same guide, your ticks stay.</p>':''}
 <div class="field-error" id="guide-error" role="alert"></div><div class="make-actions"><button type="button" class="button button-primary" id="guide-save">Add to my dashboard</button><button type="button" class="button button-outline" data-guide-again>Cancel</button></div><p class="small muted">Only add guides from your own AI or people you trust. Guides can’t see your dashboard, your files or the internet.</p></section>`;
}
function guideDone(){
 const d=inbox.done,fix='The guide doesn’t report its score to my dashboard. Read GAMERSCORE-CONTRACT.md again, publish the full score when the page loads and on every change, test it, and give me the whole page again with nothing left out.';
 return `<section class="panel make-part"><h2>${d.state==='bad'?'Added, but something isn’t right':'✓ All done'}</h2><p>${d.state==='checking'?'<span class="guide-look"><i aria-hidden="true"></i>Trying it out…</span>':d.state==='good'?`<b>${H(d.title)}</b> has its guide, and it works${d.total?`: ${fmt(d.earned)} of ${fmt(d.total)} G so far`:''}.`:d.state==='plain'?`<b>${H(d.title)}</b> has its guide.`:`<b>${H(d.title)}</b> has its guide, but it didn’t report a score when it was opened. Your AI can fix that: send it this message, then add the new version here.`}</p>
 ${d.state==='bad'?`<div class="make-actions"><button type="button" class="button button-outline" data-guide-copy="${H(fix)}">Copy the message for my AI</button></div>`:''}<div class="make-actions"><a class="button button-primary" href="/walkthrough/${d.id}" target="_blank" rel="noopener">Open the guide ↗</a><button type="button" class="button button-outline" data-to="home">Back to my home page</button><button type="button" class="button button-outline" data-guide-again>Add another</button></div></section>`;
}

// ---- taking it in
async function takeGuide(get,saying='Having a look…'){
 const joining=inbox.card&&!inbox.card.whole?inbox.card.text:'';inbox={...inbox,busy:saying,error:'',done:null};if(state.page!=='add-guide')navigate('add-guide');else render();
 try{const r=await get(joining);inbox={...inbox,card:r,target:'',busy:''}}
 catch(e){inbox={...inbox,busy:'',error:e.message,card:joining?inbox.card:null}}
 if(state.page==='add-guide'){render();window.scrollTo({top:0})}
}
const takeText=text=>takeGuide(async before=>{
 if(!String(text).trim())throw Error('There was nothing to paste. Press Copy on the code in your AI first.');
 try{return await readGuide(new Blob([text]),before)}catch(e){if(before&&/<html\b/i.test(text))return readGuide(new Blob([text]));throw e}});
async function pasteGuide(){
 let text='';try{text=await navigator.clipboard.readText()}catch{if(state.page!=='add-guide')navigate('add-guide');const box=$('#guide-text');box?.focus();box?.scrollIntoView({block:'center'});toast('Press Ctrl + V now');return}
 takeText(text);
}
async function saveGuide(){
 const r=inbox.card,target=$('#guide-target').value,name=($('#guide-name')?.value||guideTitle(r)).trim();
 if(target==='draft'&&draftFor(guideKind(r))){
  const file=new File([Uint8Array.from(atob(r.data),c=>c.charCodeAt(0))],r.filename);if(r.id&&inbox.here)api('/guides/found/'+r.id,{method:'DELETE',body:'{}'}).catch(()=>{});
  inbox={...inbox,card:null,item:'',before:'',found:inbox.found.filter(f=>f.id!==r.id)};navigate(guideKind(r));return draftGuide(file);
 }
 let item=state.items.find(i=>String(i.id)===target);
 if(!item&&!name)throw Error(`Type the name of the ${guideKind(r)==='shows'?'show':'game'} first.`);
 if(!item){item=(await api('/items',{method:'POST',body:JSON.stringify({type:guideKind(r),title:name,attrs:{status:'Backlog'}})})).item;state.items.unshift(item);inbox.target=String(item.id)}
 const d=await api(`/items/${item.id}/walkthrough`,{method:'POST',body:JSON.stringify({filename:r.filename,data:r.data})});state.items[state.items.findIndex(i=>i.id===item.id)]=d.item;
 if(r.id&&inbox.here)api('/guides/found/'+r.id,{method:'DELETE',body:'{}'}).catch(()=>{});
 inbox={...inbox,card:null,item:'',before:'',found:inbox.found.filter(f=>f.id!==r.id),done:{id:item.id,title:item.title,state:item.type==='games'&&feature('achievements')?'checking':'plain'}};render();window.scrollTo({top:0});
 if(d.art_wanted&&state.profile.steamgriddb)addGuideArt({id:item.id,name:item.title});
 if(inbox.done.state==='checking')tryGuide(item.id);if(draft&&draft.id===item.id)draftGuide(null,{saved:true});
}
// Opens it out of sight once, to see that it runs and keeps score.
function tryGuide(id){
 const frame=document.createElement('iframe');frame.src='/walkthrough/'+id;frame.title='Trying the guide';frame.setAttribute('aria-hidden','true');frame.tabIndex=-1;frame.style.cssText='position:fixed;left:-3000px;top:0;width:1100px;height:800px;border:0;visibility:hidden';document.body.append(frame);
 const until=Date.now()+12000,look=async()=>{
  let item;try{item=(await api('/items')).items.find(i=>i.id===id)}catch{}
  const score=item?.guide_progress?.gamerscore;if(!score&&Date.now()<until)return setTimeout(look,900);
  frame.remove();if(item){const n=state.items.findIndex(i=>i.id===id);if(n>=0)state.items[n]=item}
  if(inbox.done?.id===id){inbox.done={...inbox.done,state:score?'good':'bad',earned:score?.earned||0,total:score?.total||0};if(state.page==='add-guide')render()}};
 setTimeout(look,1200);
}
// ---- from the button inside a guide that was opened by itself
function greetGuide(){
 if(location.hash!=='#add-guide'||!window.opener)return;const from=window.opener;
 const hear=e=>{if(e.source!==from||e.data?.kind!=='your-media-dashboard-guide-v1'||typeof e.data.html!=='string')return;window.removeEventListener('message',hear);window.focus();takeGuide(()=>readGuide(new Blob([e.data.html])))};
 window.addEventListener('message',hear);try{from.postMessage({kind:'your-media-dashboard-ready-v1'},'*')}catch{}
}

// ---- events
function guideInClick(e){
 const hit=s=>e.target.closest(s);let b;
 if(hit('[data-guide-own]')){inbox={...inbox,item:state.items.some(i=>i.id===seek.item&&i.title===seek.asked)?String(seek.item):'',card:null,done:null,error:'',before:''};navigate('add-guide');return true}
 if(b=hit('[data-seek-all]')){findGuide(b.dataset.seekAll||'');return true}
 if(hit('[data-seek-again]')){shared.list=null;shared.error='';seekDraw();loadShared();return true}
 if(hit('[data-seek-build]')||hit('[data-seek-make]')){
  const with_=Boolean(hit('[data-seek-make]')),mine=state.items.find(i=>i.id===seek.item&&i.title===seek.asked)||ownedGame(seek.asked);if(mine){with_?makeFor(mine.id):buildFor(mine.id);return true}
  if(with_){Object.assign(make,{game:seek.asked,platform:'',steam:null,store:'',dlc:'',scope:'base',step:1,upgrade:null,sent:false,later:false,platformMine:false});forgetGame(seek.asked);navigate('make');return true}
  if(own.rows.length&&own.game!==seek.asked&&!confirm('Start a new one? The guide you were working on here is cleared.')){navigate('build');return true}
  if(own.game!==seek.asked||!own.rows.length){own={...freshBuild(),game:seek.asked};ownDone=null;keepBuild()}navigate('build');return true;
 }
 if(b=hit('[data-guide-found]')){takeGuide(()=>api('/guides/found/'+b.dataset.guideFound));return true}
 if(b=hit('[data-guide-skip]')){const id=b.dataset.guideSkip;inbox.found=inbox.found.filter(f=>f.id!==id);api('/guides/found/'+id,{method:'DELETE',body:'{}'}).catch(()=>{});const box=$('#guide-waiting');if(box)box.innerHTML=foundGuides();else render();return true}
 if(hit('[data-guide-paste]')){pasteGuide();return true}
 if(hit('[data-guide-again]')){inbox={...inbox,card:null,done:null,error:'',before:'',target:''};render();return true}
 if(b=hit('[data-guide-copy]')){copyText(b.dataset.guideCopy).then(()=>toast('Copied. Paste it in your AI'));return true}
 if(b=hit('#guide-save')){busyButton(b,async()=>{try{await saveGuide()}catch(err){const box=$('#guide-error');if(box)box.textContent=err.message;else toast(err.message,true)}});return true}
 return false;
}
document.addEventListener('change',e=>{if(e.target.id==='guide-file'&&e.target.files[0]){const file=e.target.files[0];takeGuide(before=>readGuide(file,before))}else if(e.target.id==='guide-target'){inbox.target=e.target.value;render()}else if(e.target.id==='guide-name')inbox.name=e.target.value});
const looksLikeGuide=text=>/<(?:!doctype html|html)\b|&lt;(?:!doctype html|html)\b/i.test(text);
document.addEventListener('paste',e=>{
 if($('#app').classList.contains('hidden'))return;const box=e.target.closest?.('#guide-text'),typing=e.target.closest?.('input,textarea,[contenteditable]'),text=e.clipboardData?.getData('text/plain')||'',file=e.clipboardData?.files?.[0];
 if(box||!typing&&(looksLikeGuide(text)||state.page==='add-guide'&&(text||file))){e.preventDefault();if(text)takeText(text);else if(file)takeGuide(before=>readGuide(file,before))}
});
// Dropped anywhere: a guide is a guide. Spreadsheets and pictures keep going where they went before.
const guideDrag=e=>[...(e.dataTransfer?.items||[])].some(i=>i.kind==='file')&&!e.target.closest?.('#drop-zone,#entry-form,input[type=file]')&&!$('#app').classList.contains('hidden');
document.addEventListener('dragover',e=>{if(guideDrag(e)){e.preventDefault();$('#guide-drop')?.classList.add('over')}});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)$('#guide-drop')?.classList.remove('over')});
document.addEventListener('drop',e=>{if(!guideDrag(e))return;const file=e.dataTransfer.files?.[0];e.preventDefault();$('#guide-drop')?.classList.remove('over');if(!file)return;if(state.page!=='add-guide'&&!/\.(html?|txt|zip)$/i.test(file.name)){toast('To add a guide, drop its file here. For a spreadsheet, use Import a list.',true);return}takeGuide(before=>readGuide(file,before))});
document.addEventListener('submit',e=>{if(e.target.id!=='seek')return;e.preventDefault();seekFor($('#seek-q').value)});
document.addEventListener('input',e=>{if(e.target.id!=='seek-q')return;seek.q=e.target.value;if(!seek.q.trim()&&seek.asked){seek.asked='';seekDraw()}});
