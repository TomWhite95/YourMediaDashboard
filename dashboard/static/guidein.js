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
const GUIDE_PAGES=['find-guide','make','build','steam-guides','add-guide','episodes'];
function guidesPage(){
 const ways=[['find-guide','⌕','Find a ready-made one','Someone may have made it already. No AI needed: search, press Add it, and play.','Start here'],['make','✦','Make one with my AI','Claude, ChatGPT or another AI researches the game and builds it. Uses your own AI plan.',''],['build','⚒','Build one without AI','From an official achievement list, a walkthrough you paste, or your own ideas.',''],['steam-guides','⧉','Make them for all my Steam games','Choose a style once. Every Steam game in your library gets a guide from its own achievements. No AI needed.',''],['add-guide','⤓','Add one I already have','A file, or a page of code from your AI.','']];
 const tv=names.shows?`<button type="button" class="guide-road first" data-to="episodes"><span aria-hidden="true">▣</span><b>Make a TV episode guide</b><small>Every episode of a show with its date and a short description. Shows how far you are, and when the next one is due. No AI needed.</small></button>`:'';
 if(!names.games)return `${heading('Episode guides','Tick off every episode as you watch.','✦ — GUIDES —')}<div class="guide-roads">${tv}</div>`;
 return `${heading('How do you want to get a guide?','A guide is a checklist page for one game or show. Tick things off as you go.','✦ — GUIDES —')}${guideBanner()}<div class="guide-roads">${ways.map(([to,icon,name,text,tag])=>`<button type="button" class="guide-road ${tag?'first':''}" data-to="${to}"><span aria-hidden="true">${icon}</span><b>${name}${tag?` <i class="fit">${tag}</i>`:''}</b><small>${text}</small></button>`).join('')}${tv}</div><p class="small muted">To add one to a game you have, open the game and press <b>Edit entry</b>. What goes into the guides you make is set in <button type="button" class="subtle-link" data-to="settings" data-at="guides">Settings → Guides</button></p>`;
}
const guidesBack=()=>'<button type="button" class="subtle-link guides-back" data-to="guides">← All ways to get a guide</button>';

// ---- guides waiting in Downloads
function foundGuides(){
 if(!inbox.here)return '<p class="small muted">Saved files are found by themselves only on the PC your dashboard runs on. Here, choose the file or paste the code.</p>';
 if(!inbox.found.length)return '<p class="guide-look"><i aria-hidden="true"></i>Watching your Downloads folder and Desktop…</p>';
 return `<ul class="retro-hits guide-found">${inbox.found.map(f=>`<li><button type="button" data-guide-found="${f.id}"><b>${H(f.game||f.name)}</b><span>${H(f.folder)}, ${agoText(f.at)}</span><em>Add it →</em></button><button type="button" class="guide-skip" data-guide-skip="${f.id}" aria-label="Don’t show ${H(f.game||f.name)} again">×</button></li>`).join('')}</ul>`;
}
const guideBanner=()=>inbox.found.length&&(names.games||names.shows)?`<div class="sample-banner guide-banner" role="status"><div><b>A finished guide is waiting: ${H(inbox.found[0].game||inbox.found[0].name)}</b><span>Found in ${H(inbox.found[0].folder)}, saved ${agoText(inbox.found[0].at)}.${inbox.found.length>1?` And ${inbox.found.length-1} more.`:''}</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-guide-found="${inbox.found[0].id}">Add it</button><button type="button" class="subtle-link" data-guide-skip="${inbox.found[0].id}">Not this one</button></div></div>`:'';
async function watchGuides(){
 clearTimeout(guideTimer);const near=['make','add-guide'].includes(state.page),look=(near||['home','guides'].includes(state.page))&&(names.games||names.shows)&&!document.hidden&&!$('#app').classList.contains('hidden');
 if(look)try{
  const r=await api('/guides/found'),was=inbox.found.map(f=>f.id).join(),fresh=r.found.find(f=>!inbox.found.some(o=>o.id===f.id)),first=inbox.looked;inbox.here=r.here;inbox.found=r.found;inbox.looked=true;
  if(was!==r.found.map(f=>f.id).join()||!first){const box=$('#guide-waiting');if(box)box.innerHTML=foundGuides();else if(['home','guides'].includes(state.page)&&$('#modal-root').classList.contains('hidden'))render();if(fresh&&first&&near)toast(`Your guide${fresh.game?` for ${fresh.game}`:''} has arrived`)}
 }catch{}
 guideTimer=setTimeout(watchGuides,near?3000:20000);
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
 const r=inbox.card,preset=state.items.find(i=>String(i.id)===inbox.item),same=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[^\p{L}\p{N}]+/gu,' ').trim(),match=preset||state.items.find(i=>i.type===guideKind(r)&&same(i.title)===same(guideTitle(r)));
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

// ---- guides other people have shared, from the project's page on GitHub
let shared={list:null,error:'',home:'',q:'',type:'',mine:false,busy:false};
const sameWords=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[’']/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
async function loadShared(fresh=false){
 if(shared.busy)return;shared.busy=true;
 try{const r=await api('/guides/ready'+(fresh?'?fresh=1':''));shared={...shared,list:r.guides,home:r.home,error:'',busy:false};if(fresh)toast('Up to date')}catch(e){shared={...shared,list:shared.list||[],error:e.message,busy:false}}
 if(state.page==='find-guide')render();
}
function findGuide(title='',id=''){parkDraft(true)||closeModal();shared.q=title;shared.type='';shared.mine=false;inbox={...inbox,item:id?String(id):'',card:null,done:null,error:'',before:''};navigate('find-guide');$('#shared-q')?.focus()}
const ownedFor=g=>state.items.find(i=>i.type==='games'&&sameWords(i.title)===sameWords(g.game));
function sharedRows(){
 const words=sameWords(shared.q).split(' ').filter(Boolean),rows=shared.list.filter(g=>(!shared.type||g.type===shared.type)&&(!shared.mine||ownedFor(g))&&words.every(w=>sameWords([g.game,g.platform,g.type,g.voice,g.by,g.about].join(' ')).includes(w)));
 if(!rows.length)return `<div class="empty-state"><div class="empty-symbol">✦</div><h3>${shared.list.length?'Nobody has shared that one yet':'No guides have been shared yet'}</h3><p>${shared.list.length?'Try fewer words, or make your own.':'This list fills up as people share theirs. Until then, make your own.'}</p><div class="make-actions" style="justify-content:center"><button type="button" class="button button-primary" data-shared-make>✦ Make it with my AI</button><button type="button" class="button button-outline" data-to="build">⚒ Build without AI</button></div></div>`;
 return `<p class="small muted">${fmt(rows.length)} of ${fmt(shared.list.length)} ${shared.list.length===1?'guide':'guides'}</p><ul class="shared-guides">${rows.slice(0,200).map(g=>{const own=ownedFor(g);return `<li><div><b>${H(g.game)}</b>${own?` <i class="fit fit-claude">${own.walkthrough_file?'You have a guide for it':'In your collection'}</i>`:''}<p>${[g.type,g.platform,g.voice&&g.voice+' voice',g.score].filter(Boolean).map(H).join(' · ')}</p>${g.about?`<p>${H(g.about)}</p>`:''}<p class="small muted">${g.by?`Made by ${H(g.by)}`:''}${g.at?`${g.by?', ':''}${H(labelDate(g.at))}`:''}${g.needs?` · Needs DLC or online play: ${H(g.needs)}`:''}</p>${g.sources?`<p class="small muted">Sources: ${H(g.sources)}</p>`:''}</div><div class="shared-actions">${g.ready?`<button type="button" class="button button-primary" data-shared="${g.n}">Add it</button>`:'<span class="small muted">No file yet</span>'}${externalLink(g.url,'On GitHub','subtle-link')}</div></li>`}).join('')}</ul>${rows.length>200?'<p class="small muted">Showing the first 200. Search to narrow it down.</p>':''}`;
}
function findGuidePage(){
 const top=heading('Ready-made guides','Finished guides that other people have shared. No AI needed.','✦ — GUIDES —',shared.list?'<div class="heading-actions"><button type="button" class="button button-outline" id="shared-refresh">Look again</button></div>':'');
 if(!shared.list){loadShared();return `${top}<p class="guide-look"><i aria-hidden="true"></i>Fetching the list from GitHub…</p>`}
 const types=[...new Set(shared.list.map(g=>g.type).filter(Boolean))].sort();
 return `${top}${shared.error?`<div class="make-note" role="alert"><b>The list couldn’t be fetched.</b><p>${H(shared.error)}</p></div>`:''}
 ${shared.error&&!shared.list.length?'':`<div class="toolbar"><div class="toolbar-left"><div class="search-wrap"><input id="shared-q" class="search-input" type="search" placeholder="Game, maker or platform…" aria-label="Search ready-made guides" value="${H(shared.q)}"></div>${types.length?`<select id="shared-type" class="filter-select" aria-label="Guide type"><option value="">Every type</option>${types.map(t=>`<option ${t===shared.type?'selected':''}>${H(t)}</option>`).join('')}</select>`:''}${shared.list.length?`<label class="tick"><input type="checkbox" id="shared-mine" ${shared.mine?'checked':''}><span>Only games I have</span></label>`:''}</div></div><div id="shared-rows">${sharedRows()}</div>`}
 <p class="small muted">The list comes from ${externalLink(shared.home||'https://github.com/TomWhite95/YourMediaDashboard/issues/1','this project’s page on GitHub','subtle-link')}. What you search for stays on your PC. Guides are made by other people, so check anything that looks odd. They can’t see your dashboard, your files or the internet.</p>`;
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
 if(b=hit('[data-guide-found]')){takeGuide(()=>api('/guides/found/'+b.dataset.guideFound));return true}
 if(b=hit('[data-shared]')){const g=shared.list.find(x=>x.n===+b.dataset.shared),from=state.items.find(i=>String(i.id)===inbox.item),a=sameWords(from?.title).split(' '),z=sameWords(g?.game).split(' ');if(from&&a.filter(w=>z.includes(w)).length<Math.min(a.length,z.length)/2)inbox.item='';takeGuide(()=>api('/guides/ready/'+b.dataset.shared),'Fetching the guide…');return true}
 if(b=hit('#shared-refresh')){busyButton(b,()=>loadShared(true));return true}
 if(hit('[data-shared-make]')){if(shared.q)Object.assign(make,{game:shared.q.trim(),steam:null,store:'',dlc:''});navigate('make');return true}
 if(b=hit('[data-guide-skip]')){const id=b.dataset.guideSkip;inbox.found=inbox.found.filter(f=>f.id!==id);api('/guides/found/'+id,{method:'DELETE',body:'{}'}).catch(()=>{});const box=$('#guide-waiting');if(box)box.innerHTML=foundGuides();else render();return true}
 if(hit('[data-guide-paste]')){pasteGuide();return true}
 if(hit('[data-guide-again]')){inbox={...inbox,card:null,done:null,error:'',before:'',target:''};render();return true}
 if(b=hit('[data-guide-copy]')){copyText(b.dataset.guideCopy).then(()=>toast('Copied. Paste it in your AI'));return true}
 if(b=hit('#guide-save')){busyButton(b,async()=>{try{await saveGuide()}catch(err){const box=$('#guide-error');if(box)box.textContent=err.message;else toast(err.message,true)}});return true}
 return false;
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-find-guide]');if(!b)return;const form=$('#entry-form');findGuide(b.dataset.findGuide||(form?$('#edit-title').value.trim():$('#make-game')?.value.trim())||'',b.dataset.item||form?.dataset.itemId)});
document.addEventListener('input',e=>{if(e.target.id==='shared-q'){shared.q=e.target.value;$('#shared-rows').innerHTML=sharedRows()}});
document.addEventListener('change',e=>{if(e.target.id==='shared-type')shared.type=e.target.value;else if(e.target.id==='shared-mine')shared.mine=e.target.checked;else return;$('#shared-rows').innerHTML=sharedRows()});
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
