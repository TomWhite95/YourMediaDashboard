/* FriendSync: a game, a show or a movie that you and a friend tick off together. What it says about one entry, the invitation, and the
   window where you link one, change how it works, undo what your friend ticked, or stop. */
'use strict';
const mates={data:null,busy:false,ask:null,opened:{}};
const MATE_TYPES=['games','shows','movies'];
const matesOn=()=>feature('friends')&&Boolean(mates.data?.on);
const mateLinks=()=>mates.data?.links||[],mateLive=l=>['on','asked','away'].includes(l.state);
const mateOf=id=>mateLinks().find(l=>l.item===id&&mateLive(l))||mateLinks().find(l=>l.item===id);
const mateFriends=()=>mates.data?.friends||[];
const mateThing=t=>({games:'game',shows:'show',movies:'movie'})[t];
const mateDid=(l,n,name)=>l.type==='movies'?`${H(l.name)} watched ${H(l.title)}`:l.type==='shows'?n===1?`${H(l.name)} watched ${H(name)} of ${H(l.title)}`:`${H(l.name)} watched ${fmt(n)} episodes of ${H(l.title)}`:n===1?`${H(l.name)} ticked “${H(name)}” in ${H(l.title)}`:`${H(l.name)} ticked ${fmt(n)} things in ${H(l.title)}`;
// The same, for what a friend took back.
const mateUndid=(l,n,name)=>l.type==='movies'?`${H(l.name)} hasn’t watched ${H(l.title)} after all`:n===1?`${H(l.name)} unticked “${H(name)}” in ${H(l.title)}`:`${H(l.name)} unticked ${fmt(n)} things in ${H(l.title)}`;
async function matesLoad(){
 if(mates.busy||!feature('friends'))return;mates.busy=true;
 try{const was=JSON.stringify(mates.data);mates.data=await api('/friendsync');if(JSON.stringify(mates.data)!==was)matesDraw(was===undefined||was==='null');mateSettle()}catch{}finally{mates.busy=false}
}
const matePost=async body=>{const r=await api('/friendsync',{method:'POST',body:JSON.stringify(body)});mates.data=r;matesDraw();mateSettle();return r};
function matesDraw(first){
 const box=$('#mate-banner');if(box)box.innerHTML=mateBanner();
 const at=$('#mate-box');if(at){const i=state.items.find(x=>x.id===+at.dataset.item);if(i)at.innerHTML=mateSays(i)}
 const w=$('#mate-window');if(w&&!w.contains(document.activeElement)||w&&!first&&w.dataset.link)mateFill();
 if($('#modal-root').classList.contains('hidden')&&!dragged&&(names[state.page]||['home','friend-library'].includes(state.page))&&!/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName||''))render();
}
/* A guide adds up its score by itself, and only while it's open. So after a friend ticked something it is opened out of sight for a moment. */
function mateSettle(){
 const id=(mates.data?.settle||[]).find(i=>!(Date.now()-mates.opened[i]<10*60000));if(!id||$('#mate-frame')||document.hidden||!api)return;
 mates.opened[id]=Date.now();const f=document.createElement('iframe');f.id='mate-frame';f.title='';f.tabIndex=-1;f.setAttribute('aria-hidden','true');f.inert=true;f.src=`/walkthrough/${id}?quiet=1`;document.body.append(f);
 setTimeout(async()=>{f.remove();await matesLoad();try{const d=await api('/guide-progress');for(const i of state.items)if(String(i.id)in d.progress)i.guide_progress=d.progress[String(i.id)];if($('#modal-root').classList.contains('hidden')&&!dragged)render()}catch{}mateSettle()},9000);
}
// ---- on cards, and in an entry
const matePill=i=>{const l=matesOn()?mateLinks().find(l=>l.item===i.id&&l.state==='on'):null;return l?`<span class="pill mate-pill" title="FriendSync: what ${H(l.name)} ticks is ticked for you too, and the other way round">${mark('both')} ${H(l.name)}</span>`:''};
const mateSign=i=>{const l=matesOn()?mateLinks().find(l=>l.item===i.id&&l.state==='on'):null;return l?` <span class="private-mark" title="FriendSync with ${H(l.name)}" role="img" aria-label="FriendSync with ${H(l.name)}">${mark('both')}</span>`:''};
const mateCan=i=>matesOn()&&MATE_TYPES.includes(i.type)&&!isPrivate(i)&&mateFriends().length&&!state.samples?.includes(i.id);
const mateBox=i=>matesOn()&&MATE_TYPES.includes(i.type)?`<div id="mate-box" data-item="${i.id}">${mateSays(i)}</div>`:'';
const mateButton=i=>mateCan(i)&&!(mateOf(i.id)&&mateLive(mateOf(i.id)))?`<button type="button" class="subtle-link" data-mate-open="${i.id}">${mark('both')} FriendSync</button>`:'';
const MATE_BOTH='What one of you ticks is ticked for both.';
function mateState(l,short=false){  // short: in a list that says the usual thing once, at the top
 const n=H(l.name),thing=mateThing(l.type);
 if(l.state==='asked')return `Waiting for ${n} to answer.`;
 if(l.state==='no')return `${n} said no.`;
 if(l.state==='left')return `${n} stopped it. You both keep what’s ticked.`;
 if(l.state==='stopped')return 'You stopped it. You both keep what’s ticked.';
 if(l.state==='gone')return 'It isn’t linked any more.';
 if(l.state==='away')return `Paused, because one of you can’t see the other’s entry now. It carries on once it’s shared again.`;
 if(l.type==='movies')return l.how==='ask'?`When ${n} has watched it, you’re asked if you have too.`:'When one of you has watched it, it’s marked for both.';
 if(l.fit==='other')return l.type==='shows'?`You and ${n} have guides to different shows, so nothing is ticked yet.`:`You and ${n} have different guides, so nothing is ticked yet. It has to be the very same one.`;
 if(l.fit==='none')return l.mine?`${n} has no guide for it yet. When they open this in their dashboard, they can take yours.`:l.theirs?`You have no guide for it yet, so nothing is ticked.`:`Neither of you has a guide for it yet. Add one, and it starts from there.`;
 const both=l.quiet?`What ${n} ticks is ticked for you. Yours stay with you for now.`:l.how==='ask'?`${n} ticks something, and you’re asked if you did too.`:short?'':MATE_BOTH;
 return both+(l.fit==='close'?' You have different versions of the guide, so only what’s in both counts.':'')+(l.site?` ${l.site==='Steam'?'Steam’s own achievements':'Achievements from RetroAchievements'} still have to be earned.`:'');
}
function mateSays(i){
 const l=mateOf(i.id);if(!l||!mateLive(l)&&l.state!=='no'&&!l.many&&!l.gone_many)return '';
 return `<div class="view-box mate-line"><p><b>${mark('both')} FriendSync with ${H(l.name)}</b> ${mateState(l)}${l.many&&l.type!=='movies'?` ${H(l.name)} ticked ${fmt(l.many)} for you.`:''}</p><button type="button" class="button button-outline" data-mate-open="${i.id}">${mateLive(l)?'Change':'Have a look'}</button></div>`;
}
// ---- the home page
function mateBanner(){
 if(!matesOn())return '';const a=mates.data.asked[0],q=mateLinks().find(l=>l.ask.length),took=Boolean(q)&&q.ask.every(x=>x.off),some=q?q.ask.filter(x=>x.off===took):[];
 const one=(key,title,text,buttons)=>passing(key,`<div class="sample-banner club-banner" role="status"><div><b>${title}</b><span>${text}</span></div><div class="sample-actions">${buttons}</div></div>`);
 return (a?one('mate-asked:'+a.id,`${H(a.name)} wants to FriendSync ${H(a.title)} with you`,`${a.type==='movies'?'When one of you has watched it, it’s marked for both.':a.type==='shows'?'When one of you ticks an episode, it’s ticked for both.':'When one of you ticks something in its guide, it’s ticked for both.'} Only if you accept.`,`<button type="button" class="button button-primary" data-mate-asked="${H(a.id)}">Have a look</button>`):'')
  +(q?one(`mate:${q.id}:${q.ask.map(x=>x.id??x.name).join()}`.slice(0,300),took?`${mateUndid(q,some.length,some[0].name)}. Take it off yours too?`:`${mateDid(q,some.length,some[0].name)}. Did you?`,some.length>1?some.slice(0,4).map(x=>H(x.name)).join(', ')+(some.length>4?` and ${fmt(some.length-4)} more`:''):took?'No keeps yours the way it is.':q.type==='movies'?'Yes marks it as watched.':'Yes ticks it for you too.',`${q.ask.length>1?`<button type="button" class="button button-outline" data-mate-link="${H(q.id)}">Choose</button>`:''}<button type="button" class="button button-outline" data-mate-did="no" data-id="${H(q.id)}" data-off="${took}">No</button><button type="button" class="button button-primary" data-mate-did="yes" data-id="${H(q.id)}" data-off="${took}">${some.length>1?'Yes, all of them':'Yes'}</button>`):'');
}
// Everything linked with the friend whose page is open. It folds, and stays the way you left it for each friend. What waits for you always shows.
let mateFolds={};try{const kept=JSON.parse(localStorage.getItem('mate-folds')||'{}');if(kept&&typeof kept==='object'&&!Array.isArray(kept))mateFolds=kept}catch{}
document.addEventListener('click',e=>{const at=e.target.closest?.('[data-mate-fold]>summary')?.parentElement;if(!at)return;mateFolds[at.dataset.mateFold]=!at.open;try{localStorage.setItem('mate-folds',JSON.stringify(mateFolds))}catch{}});
function mateList(fid){
 const some=mateLinks().filter(l=>l.friend===fid),asked=(mates.data?.asked||[]).filter(a=>a.friend===fid);if(!matesOn()||!some.length&&!asked.length)return '';
 const live=some.filter(mateLive),over=some.filter(l=>!mateLive(l)),ask=live.filter(l=>l.ask.length),wait=asked.length+ask.length,usual=live.filter(l=>l.state==='on'&&!mateState(l,true)).length;
 const row=l=>{const say=mateState(l,true);return `<li><span><b>${H(l.title)}</b>${say?` ${say}`:''}</span>${mateLive(l)||l.many||l.gone_many?`<button type="button" class="button button-outline" data-mate-link="${H(l.id)}" aria-label="${mateLive(l)?'Change':'Have a look at'} ${H(l.title)}">${mateLive(l)?'Change':'Have a look'}</button>`:`<button type="button" class="subtle-link" data-mate-forget="${H(l.id)}" aria-label="Remove ${H(l.title)}">Remove</button>`}</li>`};
 const fold=(key,usually,title,body)=>`<details class="deck mate-fold" data-mate-fold="${H(key)}" ${(mateFolds[key]??usually)?'open':''}><summary>${title}</summary>${body}</details>`;
 const waits=wait?`<ul class="mate-waits">${asked.map(a=>`<li><span><b>${H(a.title)}</b> ${H(a.name)} asks you to link this ${mateThing(a.type)}.</span><button type="button" class="button button-primary" data-mate-asked="${H(a.id)}" aria-label="Have a look at ${H(a.title)}">Have a look</button></li>`).join('')}${ask.map(l=>{const took=l.ask.every(x=>x.off),of=l.ask.filter(x=>x.off===took);return `<li><span><b>${H(l.title)}</b> ${took?`${mateUndid(l,of.length,of[0].name)}. Take it off yours too?`:`${mateDid(l,of.length,of[0].name)}. Did you?`}</span><button type="button" class="button button-primary" data-mate-link="${H(l.id)}" aria-label="Answer about ${H(l.title)}">Answer</button></li>`}).join('')}</ul>`:'';
 return `<section class="panel mate-panel" aria-label="FriendSync">${waits}${fold(fid,live.length<=2,`<b>${mark('both')} FriendSync</b><small>${live.length?`${fmt(live.length)} ${live.length===1?'thing':'things'}`:'Nothing linked now'}</small>${wait?`<i>${fmt(wait)} ${wait===1?'needs':'need'} an answer</i>`:''}`,
  `${usual?`<p class="small muted">${MATE_BOTH}</p>`:''}${live.length?`<ul>${live.map(row).join('')}</ul>`:''}${over.length?fold(fid+':over',false,`<small>Stopped or turned down: ${fmt(over.length)}</small>`,`<ul class="over">${over.map(row).join('')}</ul>`):''}`)}</section>`;
}
// ---- the window
const mateChoice=(name,type,how,old,fresh)=>`<fieldset class="mate-how"><legend>When ${H(name)} ${type==='games'?'ticks something':type==='shows'?'has watched an episode':'has watched it'}</legend>
 <label class="tick"><input type="radio" name="mate-how" value="tick" ${how==='ask'?'':'checked'}><span>${type==='movies'?'Mark it as watched for me too':'Tick it for me too'}</span></label><label class="tick"><input type="radio" name="mate-how" value="ask" ${how==='ask'?'checked':''}><span>Ask me first</span></label></fieldset>
 ${type==='movies'||!fresh?'':`<label class="tick"><input type="checkbox" id="mate-old" ${old?'checked':''}><span><b>Also tick what ${H(name)} has already ${type==='shows'?'watched':'done'}.</b> Leave it off to start from now.</span></label>`}`;
const mateOnly=(name,type)=>`<p class="small muted">It’s only this ${mateThing(type)}. ${H(name)} can’t change anything else of yours, and your notes, rating and dates aren’t shared by it. If one of you ${type==='movies'?'moves it back':'unticks something'}, the other’s goes too, unless they did it themselves. You can both stop at any time.</p>`;
const mateFrame=(eyebrow,title,body,foot,data='')=>{openModal(`<div class="modal mate-modal" id="mate-window" role="dialog" aria-modal="true" aria-labelledby="mate-title" ${data}><div class="modal-head"><div><div class="eyebrow">${eyebrow}</div><h2 id="mate-title">${H(title)}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><div class="mate-body">${body}<p class="field-error" id="mate-error" role="alert"></p></div><div class="modal-footer">${foot}</div></div>`);$('#mate-window').querySelector('.mate-body :is(input,select,button),.modal-footer button')?.focus()};
function mateNew(i){
 const all=mateFriends(),ready=all.filter(f=>f.ready),pick=ready[0],old=mateOf(i.id);
 mateFrame('FRIENDSYNC',i.title,`${old?`<p class="small">${mateState(old)}</p>`:''}<p>${i.type==='movies'?'Watching it together? When one of you marks it as watched, it’s marked for both.':i.type==='shows'?'Watching it together? When one of you ticks an episode, it’s ticked for both.':'Playing it together? When one of you ticks something in the guide, it’s ticked for both.'}</p>
 ${ready.length?`${all.length>1?`<label class="form-field"><span>With</span><select id="mate-friend">${all.map(f=>`<option value="${H(f.id)}" ${f.ready?'':'disabled'}>${H(f.name)}${f.ready?'':' (needs to update first)'}</option>`).join('')}</select></label>`:''}<div id="mate-choice">${mateChoice(pick.name,i.type,'tick',false,true)}</div>${i.type!=='movies'&&!i.walkthrough_file?`<p class="small">You have no guide for it yet. You can link it now, and it starts once you both have the same one.</p>`:''}${mateOnly(all.length>1?'Your friend':pick.name,i.type)}`:`<p>${all.map(f=>H(f.name)).join(' and ')} ${all.length>1?'need':'needs'} to update to 6.1.0 first.</p>`}`,
 ready.length?`<button type="button" class="button button-primary" data-mate-go="${i.id}">Ask ${H(pick.name)}</button>`:'<button type="button" class="button button-outline" data-close="1">Close</button>');
 if(ready.length&&all.length>1)$('#mate-friend').value=pick.id;
}
function mateInvited(a){
 const n=H(a.name),show=a.type==='shows',what=a.private?`It’s private in your dashboard, or ${n} doesn’t get that library. Change that first, and then accept.`:a.busy?'It’s already linked with another friend. That’s one at a time for now.':
  !a.mine?`You don’t have this ${mateThing(a.type)} yet. Accepting adds it to your library${a.type!=='movies'&&a.guide&&(a.shared||show)?`, with ${show?'its episode guide':`${n}’s guide`}`:''}.`:a.type==='movies'?'It’s in your library already.':!a.guide?`${n} has no guide for it yet. It starts once you both have the same one.`:a.fit==='none'?a.shared||show?`It’s in your library already, without a guide. Accepting adds ${show?'an episode guide':`${n}’s`}.`:`It’s in your library already, without a guide. It starts once you have the same one as ${n}.`:a.fit==='same'?'It’s in your library already, and your guides match.':a.fit==='close'?'It’s in your library already. You have different versions of the guide, so only what’s in both is ticked.':show?'You have a guide to another show for it, so nothing would be ticked yet.':`You have a different guide for it. Nothing is ticked until you both have the very same one${a.shared?`, and you can take ${n}’s after you accept`:''}.`;
 const ok=!a.private&&!a.busy;
 mateFrame(`${n.toUpperCase()} ASKS YOU`,`FriendSync ${a.title}${a.season?`, season ${a.season}`:''}?`,`<p>When one of you ${a.type==='games'?'ticks something in the guide':show?'ticks an episode':'marks it as watched'}, it’s ${a.type==='movies'?'marked':'ticked'} for both.</p><p>${what}</p>${ok?mateChoice(a.name,a.type,'tick',false,true)+mateOnly(a.name,a.type):''}`,
 `<button type="button" class="button button-outline" data-mate-answer="no" data-id="${H(a.id)}">No thanks</button>${ok?`<button type="button" class="button button-primary" data-mate-answer="yes" data-id="${H(a.id)}">${a.mine?'Accept':'Accept and add it'}</button>`:''}`);
}
function mateRows(l){
 const row=(x,ask)=>`<li><span>${H(x.name)}</span>${ask?`<button type="button" class="subtle-link" data-mate-did="no" data-id="${H(l.id)}" data-n="${x.n}" aria-label="No, ${H(x.name)}">No</button><button type="button" class="button button-outline" data-mate-did="yes" data-id="${H(l.id)}" data-n="${x.n}" aria-label="Yes, ${H(x.name)}">Yes</button>`:`<button type="button" class="subtle-link" data-mate-undo="${x.n}" data-id="${H(l.id)}" aria-label="Undo ${H(x.name)}">Undo</button>`}</li>`;
 const did=l.ask.filter(x=>!x.off),undid=l.ask.filter(x=>x.off),shown=x=>x.left?{...x,name:`${x.name}, down to ${x.left}`}:x;
 return (did.length?`<h3>Did you do ${did.length===1?'this':'these'} too?</h3><ul class="mate-rows">${did.map(x=>row(x,true)).join('')}</ul>`:'')+(undid.length?`<h3>${H(l.name)} took ${undid.length===1?'this':'these'} back. Take ${undid.length===1?'it':'them'} off yours too?</h3><ul class="mate-rows">${undid.map(x=>row(x,true)).join('')}</ul>`:'')
  +(l.many?`<h3>What ${H(l.name)} ticked for you</h3><ul class="mate-rows">${l.ticked.slice(0,60).map(x=>row(x)).join('')}</ul>${l.many>60?`<p class="small muted">And ${fmt(l.many-60)} more.</p>`:''}${l.many>1?`<button type="button" class="subtle-link" data-mate-undo="all" data-id="${H(l.id)}">Undo all of them</button>`:''}`:'')
  +(l.gone_many?`<h3>What ${H(l.name)} unticked for you</h3><ul class="mate-rows">${l.gone.slice(0,60).map(x=>row(shown(x))).join('')}</ul>${l.gone_many>60?`<p class="small muted">And ${fmt(l.gone_many-60)} more.</p>`:''}${l.gone_many>1?`<button type="button" class="subtle-link" data-mate-undo="all" data-off="true" data-id="${H(l.id)}">Put all of them back</button>`:''}`:'');
}
function mateBody(l){
 const n=H(l.name),guide=l.state==='on'&&l.type!=='movies'&&l.theirs&&(l.fit==='other'||l.fit==='none'&&!l.mine);
 return `<p>${mateState(l)}</p>${l.state==='on'&&l.waits&&['same','close'].includes(l.fit)?`<p class="small">${l.type==='shows'?`${fmt(l.waits)} ${l.waits===1?'tick waits for an episode that isn’t':'ticks wait for episodes that aren’t'} in your guide yet.`:'The latest from them comes in when the guide is next opened.'}</p>`:''}
 ${guide?l.shared?`<p><button type="button" class="button button-primary" data-mate-guide="${H(l.id)}">Use ${n}’s guide</button></p>${l.mine?'<p class="small muted">It takes the place of yours. What you ticked in yours is kept, in case you put it back.</p>':''}`:`<p class="small">Ask ${n} to send you the guide’s file, or to allow copies of their guides in their settings.</p>`:''}
 ${mateLive(l)?mateChoice(l.name,l.type,l.how,l.old,false):''}${l.state==='on'&&l.type!=='movies'?`${l.old?'':`<label class="tick"><input type="checkbox" id="mate-late"><span><b>Also tick what ${n} had already ${l.type==='shows'?'watched':'done'}.</b></span></label>`}<label class="tick"><input type="checkbox" id="mate-quiet" ${l.quiet?'checked':''}><span><b>Keep my own ticks to myself for now.</b> For when you go on without ${n}. What you tick meanwhile isn’t sent later either.</span></label>`:''}${mateRows(l)}`;
}
const mateFoot=l=>mateLive(l)?`<button type="button" class="button button-outline" data-mate-stop="${H(l.id)}">${l.state==='asked'?'Take the question back':'Stop FriendSync'}</button><button type="button" class="button button-primary" data-close="1">Done</button>`:`<button type="button" class="button button-outline" data-mate-forget="${H(l.id)}">Remove from the list</button>${l.item&&l.state!=='gone'&&state.items.some(i=>i.id===l.item&&mateCan(i))?`<button type="button" class="button button-primary" data-mate-again="${l.item}">Link it again</button>`:''}`;
const mateOpen=l=>mateFrame('FRIENDSYNC WITH '+H(l.name).toUpperCase(),l.title,`<div id="mate-inner">${mateBody(l)}</div>`,mateFoot(l),`data-link="${H(l.id)}"`);
function mateFill(){
 const w=$('#mate-window'),id=w?.dataset.link;if(!id)return;const l=mateLinks().find(l=>l.id===id);if(!l){closeModal();return}
 const top=$('.mate-body').scrollTop,inner=$('#mate-inner'),html=mateBody(l);if(inner.innerHTML!==html){const at=document.activeElement?.id;inner.innerHTML=html;if(at)document.getElementById(at)?.focus();$('.mate-body').scrollTop=top}
 const foot=w.querySelector('.modal-footer');if(!foot.contains(document.activeElement))foot.innerHTML=mateFoot(l);
}
const mateTake=async(b,body,done)=>{
 const was=b.innerHTML;b.disabled=true;if(body.do==='answer'&&body.yes||body.do==='guide')b.textContent='One moment…';
 try{const r=await matePost(body);await done?.(r)}catch(err){const e=$('#mate-error');if(e)e.textContent=err.message;else toast(err.message,true)}finally{if(b.isConnected){b.disabled=false;b.innerHTML=was}}
};
const mateShut=()=>{closeModal();matesDraw()};
const mateItems=async()=>{const r=await api('/items');takeItems(r);if($('#modal-root').classList.contains('hidden'))render()};
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-mate-open]')){const i=state.items.find(x=>x.id===+b.dataset.mateOpen),l=i&&mateOf(i.id);if(l&&(mateLive(l)||l.many||l.gone_many||l.state==='no'))mateOpen(l);else if(i)mateNew(i)}
 else if(b=hit('[data-mate-again]')){const i=state.items.find(x=>x.id===+b.dataset.mateAgain);if(i)mateNew(i)}
 else if(b=hit('[data-mate-link]')){const l=mateLinks().find(l=>l.id===b.dataset.mateLink);if(l)mateOpen(l)}
 else if(b=hit('[data-mate-asked]')){const a=mates.data.asked.find(a=>a.id===b.dataset.mateAsked);if(a)mateInvited(a)}
 else if(b=hit('[data-mate-go]')){const f=$('#mate-friend')?.value||mateFriends().find(f=>f.ready)?.id,n=mateFriends().find(x=>x.id===f)?.name;mateTake(b,{do:'ask',item:+b.dataset.mateGo,friend:f,how:$('[name=mate-how]:checked').value,old:Boolean($('#mate-old')?.checked)},()=>{mateShut();toast(`Asked ${n}. It starts once they accept`)})}
 else if(b=hit('[data-mate-answer]')){const yes=b.dataset.mateAnswer==='yes';mateTake(b,{do:'answer',id:b.dataset.id,yes,how:$('[name=mate-how]:checked')?.value||'tick',old:Boolean($('#mate-old')?.checked)},async r=>{mateShut();if(!yes){toast('Said no');return}await mateItems();const l=mateLinks().find(l=>l.id===r.id);toast('You’re linked');if(l&&l.type!=='movies'&&!['same','close'].includes(l.fit))mateOpen(l)})}
 else if(b=hit('[data-mate-stop]'))mateTake(b,{do:'stop',id:b.dataset.mateStop},()=>{mateShut();toast('Stopped. You both keep what’s ticked')});
 else if(b=hit('[data-mate-forget]'))mateTake(b,{do:'forget',id:b.dataset.mateForget},()=>{if($('#mate-window'))mateShut()});
 else if(b=hit('[data-mate-undo]'))mateTake(b,{do:'undo',id:b.dataset.id,...(b.dataset.mateUndo==='all'?{off:b.dataset.off==='true'}:{n:+b.dataset.mateUndo})},async()=>{mateFill();toast('Undone for you. Your friend keeps theirs');await mateItems()});
 else if(b=hit('[data-mate-did]'))mateTake(b,{do:'did',id:b.dataset.id,yes:b.dataset.mateDid==='yes',...(b.dataset.n?{n:+b.dataset.n}:b.dataset.off?{off:b.dataset.off==='true'}:{})},async()=>{mateFill();if(b.dataset.mateDid==='yes')await mateItems()});
 else if(b=hit('[data-mate-guide]'))mateTake(b,{do:'guide',id:b.dataset.mateGuide},async()=>{mateFill();toast('You have the same guide now');await mateItems()});
});
document.addEventListener('change',e=>{
 const w=$('#mate-window');if(!w?.contains(e.target))return;const t=e.target,id=w.dataset.link,send=body=>matePost({do:'set',id,...body}).catch(err=>{$('#mate-error').textContent=err.message});
 if(t.id==='mate-friend'){const n=mateFriends().find(f=>f.id===t.value)?.name,i=state.items.find(x=>x.id===+w.querySelector('[data-mate-go]').dataset.mateGo);w.querySelector('[data-mate-go]').textContent='Ask '+n;$('#mate-choice').innerHTML=mateChoice(n,i.type,'tick',false,true);return}
 if(!id)return;
 if(t.name==='mate-how')send({how:t.value});else if(t.id==='mate-quiet')send({quiet:t.checked});else if(t.id==='mate-late'&&t.checked)send({old:true}).then(()=>toast('They come in within a minute or so'));
});
// ---- when something is added: link it straight away
const mateField=type=>{const f=mateFriends().filter(f=>f.ready);return matesOn()&&MATE_TYPES.includes(type)&&f.length?`<div class="mate-add"><label class="tick private-tick"><input type="checkbox" id="mate-add"><span><b>${mark('both')} FriendSync${f.length===1?` with ${H(f[0].name)}`:''}.</b> When one of you ticks something in it, it’s ticked for both. ${f.length===1?H(f[0].name):'Your friend'} has to accept first.</span></label>${f.length>1?`<select id="mate-add-who" aria-label="FriendSync with" hidden>${f.map(x=>`<option value="${H(x.id)}">${H(x.name)}</option>`).join('')}</select>`:''}</div>`:''};
document.addEventListener('change',e=>{if(e.target.id==='mate-add'&&$('#mate-add-who'))$('#mate-add-who').hidden=!e.target.checked});
const mateWanted=form=>form.querySelector('#mate-add')?.checked&&!form.elements.private?.checked?form.querySelector('#mate-add-who')?.value||mateFriends().find(f=>f.ready)?.id:null;
const mateAdded=(id,friend)=>matePost({do:'ask',item:id,friend,how:'tick',old:false}).then(()=>toast(`Asked ${mateFriends().find(f=>f.id===friend)?.name}. It starts once they accept`)).catch(err=>toast(err.message,true));
setInterval(()=>{if(document.visibilityState==='visible'&&state.profile&&!$('#app').classList.contains('hidden'))matesLoad()},20000);
window.addEventListener('focus',()=>{if(state.profile&&!$('#app').classList.contains('hidden'))matesLoad()});
