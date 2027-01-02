/* Your Media Dashboard: no AI? A linked friend who has one can make your guide. Loaded before app.js; everything runs once app.js has started. */
'use strict';
let favours=null,favourAsk=null;
const favourCan=()=>feature('friends')&&Boolean(names.games);
async function loadFavours(){if(!favourCan())return;try{favours=await api('/more/favour')}catch{return}const b=$('#favour-news');if(b)b.innerHTML=favourBanner();if(state.page==='guide-requests'&&!$('.favour-page textarea:focus'))moreAgain()}
const favourNew=()=>({asked:(favours?.theirs||[]).filter(x=>x.state==='asked'||x.state==='again'),ready:(favours?.mine||[]).filter(x=>x.state==='ready'),no:(favours?.mine||[]).filter(x=>x.state==='no')});
function favourBanner(){
 if(!favourCan()||!favours)return '';const n=favourNew(),out=[];
 for(const x of n.ready.slice(0,2))out.push(passing('favour:'+x.id+(x.turn||0),`<div class="make-note start-banner good"><b>Your guide is ready</b><p>${H(x.who)} made one for ${H(x.game)}.</p><div class="make-actions"><button type="button" class="button button-primary" data-to="guide-requests">Have a look</button></div></div>`));
 for(const x of n.asked.slice(0,2))out.push(passing('favour-ask:'+x.id+(x.turn||0),`<div class="make-note start-banner"><b>${H(x.who)} would like a guide for ${H(x.game)}</b><p>${x.state==='again'?'The one you sent needs another go.':'They don’t have an AI. You do.'}</p><div class="make-actions"><button type="button" class="button button-primary" data-to="guide-requests">Have a look</button></div></div>`));
 return out.join('');
}
const FAVOUR_STATE={asked:'Sent. Waiting for an answer.',yes:'Accepted. They’re making it.',again:'Sent back. Waiting for a better one.',ready:'Ready.',no:'They said no.',got:'You have it.'};
const favourSize=n=>n>1e6?`${(n/1e6).toFixed(1)} MB`:`${Math.max(1,Math.round(n/1000))} KB`;
MORE['guide-requests']={crumb:'Guides for friends',can:favourCan,open(){loadFavours()},
 draw(){
  const f=favours,mine=f?.mine||[],theirs=f?.theirs||[];
  const note=x=>`${x.note?`<blockquote>${txt(x.note)}</blockquote>`:''}${x.fix?`<p><b>What should change:</b></p><blockquote>${txt(x.fix)}</blockquote>`:''}`;
  const theirRow=x=>`<li class="favour"><div><b>${H(x.game)}</b><span>${H(x.who)}${x.platform?' · '+H(x.platform):''}${x.save?' · Reads their save':''}</span>${note(x)}</div>${x.state==='asked'?`<p class="small muted">It uses your own AI plan, and a big game can use a lot of it.</p><div class="make-actions"><button type="button" class="button button-primary" data-favour="yes" data-id="${x.id}">I’ll make it</button><button type="button" class="button button-outline" data-favour="no" data-id="${x.id}">No, sorry</button></div>`
   :x.state==='got'?`<p>They have it. Thank you!</p><div class="make-actions"><button type="button" class="button button-outline" data-favour="drop" data-side="theirs" data-id="${x.id}">Clear it away</button></div>`
   :`<ol class="quick-steps"><li>${x.pack?`<a class="button button-outline" href="/api/more/favour/pack?id=${x.id}" download>↓ Download the pack</a>`:'<span role="status">The pack is on its way. It comes when both PCs are on.</span>'}</li><li><button type="button" class="button button-outline" data-favour="message" data-id="${x.id}">Copy the message</button> Give your AI both.</li><li><label class="button button-${x.state==='ready'?'outline':'primary'}" for="favour-${x.id}">${x.state==='ready'?'Send a newer one':'Send the guide back'}</label><input class="visually-hidden" id="favour-${x.id}" type="file" accept=".html,.htm" data-favour-file="${x.id}"></li></ol>${x.state==='ready'?'<p role="status">Sent. They get it when both PCs are on.</p>':''}<button type="button" class="subtle-link danger" data-favour="drop" data-side="theirs" data-id="${x.id}">I can’t do it after all</button>`}</li>`;
  const myRow=x=>`<li class="favour"><div><b>${H(x.game)}</b><span>${H(x.who)} · ${H(FAVOUR_STATE[x.state]||'')}</span>${note(x)}</div>${x.state==='ready'||x.state==='got'?`<div class="make-actions">${x.guide?`<button type="button" class="button button-${x.state==='ready'?'primary':'outline'}" data-favour="add" data-id="${x.id}">Add it</button>`:''}<details class="favour-fix"><summary>Something’s wrong with it</summary><form data-favour-again="${x.id}"><label class="form-field"><span>What should change?</span><textarea name="note" rows="3" maxlength="1000" required></textarea></label><button class="button button-outline">Send it back</button></form></details></div>`:''}<button type="button" class="subtle-link danger" data-favour="drop" data-side="mine" data-id="${x.id}">${['no','got'].includes(x.state)?'Clear it away':'Take it back'}</button></li>`;
  return `${moreBack('guides','Guides')}${heading('Guides for friends','One of you has an AI, the other one doesn’t.','✦ — GUIDES —')}<div class="favour-page">${!f?'<section class="panel"><p class="small muted" role="status">Loading…</p></section>':`
  ${theirs.length?`<section class="panel"><h2>They asked you</h2><ul class="favours">${theirs.map(theirRow).join('')}</ul></section>`:''}
  <section class="panel"><h2>You asked</h2>${mine.length?`<ul class="favours">${mine.map(myRow).join('')}</ul>`:'<p>Nothing yet. In <b>Make a guide</b>, the last step has <b>Ask a friend to make it</b>.</p>'}<div class="make-actions"><button type="button" class="button button-outline" data-favour="look">Look again</button></div></section>
  <section class="panel"><h2>Who may ask you</h2><label class="tick switch-line"><input type="checkbox" role="switch" data-favour-off ${f.off?'':'checked'}><span><b>Friends may ask me for a guide</b><br>You always get to say yes or no first.</span></label>${f.off?'':f.friends.map(p=>`<label class="tick"><input type="checkbox" data-favour-block="${H(p.id)}" ${p.blocked?'':'checked'}><span>${H(p.name)}${p.can?'':' <small>(needs version 8)</small>'}</span></label>`).join('')}</section>`}</div>`;
 },
 click(hit){const b=hit('[data-favour]');if(!b)return;const id=b.dataset.id,k=b.dataset.favour,x=[...favours.mine,...favours.theirs].find(y=>y.id===id);
  busyButton(b,async()=>{
   if(k==='yes'||k==='no')favours=await morePost('favour/answer',{id,yes:k==='yes'});
   else if(k==='look')favours=await morePost('favour/look');
   else if(k==='message'){await copyText(favourMessage(x));toast('Message copied');return}
   else if(k==='drop'){if(!confirm(x.side==='mine'?'Take it back?':'Throw it away?'))return;favours=await morePost('favour/drop',{id,side:b.dataset.side})}
   else if(k==='add'){const r=await fetch('/api/more/favour/guide?id='+id,{credentials:'same-origin'});if(!r.ok)throw Error('That guide hasn’t arrived yet.');const file=new File([await r.blob()],x.game.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'-tracker.html',{type:'text/html'});favours=await morePost('favour/got',{id});navigate('add-guide');setTimeout(()=>takeGuide(before=>readGuide(file,before)),60);return}
   moreAgain();
  })},
 change(t){
  if(t.dataset.favourFile&&t.files[0]){const id=t.dataset.favourFile,f=t.files[0];toBase64(f).then(file=>morePost('favour/give',{id,file})).then(r=>{favours=r;toast('On its way');moreAgain()}).catch(x=>toast(x.message,true))}
  else if(t.dataset.favourOff!==undefined)morePost('favour/set',{off:!t.checked}).then(r=>{favours=r;moreAgain()}).catch(x=>toast(x.message,true));
  else if(t.dataset.favourBlock)morePost('favour/set',{block:t.dataset.favourBlock,on:!t.checked}).then(r=>{favours=r}).catch(x=>toast(x.message,true));
 }};
// The message that goes with the pack. It was written on their dashboard, and for another AI perhaps, so it says only what every AI needs.
const favourMessage=x=>`Build the guide for ${x.game}${x.platform?` (${x.platform})`:''} from the ZIP. Start with Project_Instructions.txt and follow it. It’s for a friend of mine, and everything they chose is in there.${x.note?`\n\nThey also said: ${x.note}`:''}${x.fix?`\n\nYou made this guide before, and it needs another go. What should change: ${x.fix}`:''}\n\nGive me the finished guide as one HTML file.`;
// ---- asking, at the end of Make a guide
const favourButton=()=>favourCan()?'<button type="button" class="button button-outline" data-favour-start>Ask a friend to make it</button>':'';
async function favourStart(){
 readMake();const no=makeProblem();if(no){toast(no,true);return}favours=await api('/more/favour');const all=favours.friends,can=all.filter(f=>f.can);
 if(!can.length){openModal(`<div class="modal type-modal" role="dialog" aria-modal="true" aria-labelledby="favour-t"><div class="modal-head"><h2 id="favour-t">Ask a friend to make it</h2><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><p>${all.length?`None of your friends has version 8 of the dashboard yet: ${all.map(f=>H(f.name)).join(', ')}. You can still send the ZIP and the message yourself, any way you like.`:'Link up with a friend first.'}</p><div class="modal-footer"><button type="button" class="button button-primary" data-to="friend-library">Friends</button></div></div>`);return}
 const save=Boolean(theSave&&makeChoice().save);
 openModal(`<div class="modal type-modal" role="dialog" aria-modal="true" aria-labelledby="favour-t"><div class="modal-head"><h2 id="favour-t">Ask a friend to make it</h2><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><form id="favour-form"><label class="form-field"><span>Who?</span><select name="friend">${can.map(f=>`<option value="${H(f.id)}">${H(f.name)}</option>`).join('')}</select></label><label class="form-field"><span>A note (optional)</span><textarea name="note" rows="3" maxlength="1000" placeholder="Only the main story, please"></textarea></label>
 <p><b>What they get:</b> the pack for <b>${H(make.game)}</b>, with everything you chose.${save?' <b>It has what’s in your save in it.</b> Your friend sees that, and so does the AI they use.':''} <button type="button" class="subtle-link" id="make-zip">Look inside first</button></p><p class="small muted">They say yes or no first. It uses their AI plan, not yours.</p><div class="field-error" role="alert"></div><div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Cancel</button><button class="button button-primary">Send</button></div></form></div>`);
}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-favour-start]');if(b)busyButton(b,favourStart)});
document.addEventListener('submit',e=>{const f=e.target;
 if(f.id==='favour-form'){e.preventDefault();const v=Object.fromEntries(new FormData(f));busyButton(f.querySelector('[type=submit],.button-primary'),async()=>{
  const r=await fetch('/api/guide-builder?'+new URLSearchParams({game:make.game||'',...makeStyle(),ai:'claude',controller:make.controller?'1':'',online:make.online?'1':'',box:make.box?'1':'',...makeChoice(),own:makeChoice().own?'1':''}),{credentials:'same-origin'});if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'The pack could not be made.');
  favours=await morePost('favour/ask',{...v,game:make.game,platform:make.platform||'',save:Boolean(theSave&&makeChoice().save),pack:await toBase64(await r.blob())});closeModal();toast('Asked. You hear about it here');navigate('guide-requests')})}
 else if(f.dataset?.favourAgain){e.preventDefault();busyButton(f.querySelector('button'),async()=>{favours=await morePost('favour/again',{id:f.dataset.favourAgain,note:f.elements.note.value});toast('Sent back');moreAgain()})}
});
setInterval(()=>{if(!document.hidden&&typeof state==='object'&&['home','guide-requests'].includes(state.page))loadFavours()},60000);
