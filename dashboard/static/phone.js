// "On your phone": one button on the PC, a code to scan, and the phones that are linked.
const phone={now:null,code:null,until:0,busy:'',news:'',timer:0,want:false,error:''};
const PHONE_WAITS={login:1,enable:1,approve:1};

async function phoneLook(){
 try{phoneTake(await api('/phone'))}catch(e){if(!phone.now)phone.error=e.message;phoneShow()}
}
function phoneTake(next){
 const before=phone.now?.phones;phone.now=next;phone.error='';
 const fresh=before&&next.phones.filter(p=>!before.some(b=>b.id===p.id));
 if(fresh?.length){phone.news=`${fresh[0].name} is linked`;phone.code=null;phone.want=false}
 phoneShow();
 if(next.here&&next.on&&next.address&&!phone.code&&!phone.busy&&(phone.want||!next.phones.length))phoneCode();
}
async function phoneCode(){
 phone.busy='code';
 try{phone.code=await api('/phone',{method:'POST',body:JSON.stringify({do:'code'})});phone.until=Date.now()+(phone.code.seconds-20)*1000;phone.error=''}
 catch(e){phone.error=e.message;phone.want=false}
 phone.busy='';phoneShow();
}
async function phoneDo(what,extra={}){
 if(phone.busy)return;phone.busy=what;phone.error='';if(what!=='unlink'){phone.code=null;phone.news=''}phoneShow();
 try{const next=await api('/phone',{method:'POST',body:JSON.stringify({do:what,...extra})});phone.busy='';if(what==='on')phone.want=true;phoneTake(next)}
 catch(e){phone.busy='';phone.error=e.message;phoneShow()}
}
// Looks every two seconds, only while the page is open and something can change.
function phoneTick(){
 clearInterval(phone.timer);phone.timer=setInterval(()=>{
  if(state.page!=='settings'||state.section!=='phone'){clearInterval(phone.timer);phone.code=null;phone.want=false;phone.news='';return}
  if(phone.busy||document.hidden||!phone.now?.on)return;
  if(phone.code&&Date.now()>phone.until)phone.code=null;
  phoneLook();
 },2000);
}
function phoneShow(){
 const box=$('#phone-box');if(!box)return;const html=phoneBox();
 if(box.dataset.html!==html){box.innerHTML=html;box.dataset.html=html}  // a code that stays the same must not flicker while it's being scanned
}
// Lives in Settings, under Phone. It only starts looking when that section is opened.
const phoneSection=()=>`<div id="phone-box" class="phone-box" data-html="">${phoneBox()}</div>`;
function phoneOpened(){phone.news='';phone.want=false;phone.code=null;phoneLook();phoneTick()}
const phoneDay=t=>new Date(t*1000).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
function phoneSteps(at,last='Scan the code'){
 const steps=['Sign in','Allow the address',last];
 return `<ol class="phone-steps">${steps.map((s,i)=>`<li class="${i<at?'done':i===at?'now':''}"${i===at?' aria-current="step"':''}><span>${i<at?'✓':i+1}</span>${s}</li>`).join('')}</ol>`;
}
const working=t=>`<p class="phone-wait" role="status"><span class="phone-spin" aria-hidden="true"></span>${t}</p>`;
// What Tailscale wants from the person, one thing at a time.
function linkStage(n,last){
 if(n.state==='login')return phoneSteps(0,last)+`<h2>Sign in on the page that opened</h2><p>Pick Google, Microsoft, Apple or GitHub. It makes a free Tailscale account if you don’t have one. Press <b>Connect</b> if it asks, then come back here.</p>${n.url?`<a class="button button-primary phone-go" href="${H(n.url)}" target="_blank" rel="noopener noreferrer">Open the sign-in page</a>`:working('Getting the page…')}`;
 if(n.state==='enable')return phoneSteps(1,last)+`<h2>Allow the address</h2><p>A page from Tailscale opened. Press the button on it to switch on <b>Funnel</b>, then come back here.</p>${n.url?`<a class="button button-primary phone-go" href="${H(n.url)}" target="_blank" rel="noopener noreferrer">Open the page</a>`:''}${n.text?`<p class="small muted">Tailscale says: ${H(n.text)}</p>`:''}`;
 return phoneSteps(1,last)+`<h2>Approve this PC</h2><p>Your Tailscale account wants new devices approved first. Find <b>media-…</b> in the list and approve it.</p><a class="button button-primary phone-go" href="https://login.tailscale.com/admin/machines" target="_blank" rel="noopener noreferrer">Open the list</a>`;
}
function phoneBox(){
 const n=phone.now;if(!n)return `<p class="small muted" role="status">${H(phone.error||'One moment…')}</p>`;
 const problem=phone.error?`<div class="field-error" role="alert">${H(phone.error)}</div>`:'';
 const list=n.phones.length?`<section class="panel"><h3>Linked devices</h3><ul class="phone-list">${n.phones.map(p=>`<li><span><b>${H(p.name)}</b><small>Linked ${phoneDay(p.created)}, last used ${phoneDay(p.seen)}</small></span><button type="button" class="button button-outline" data-phone-remove="${H(p.id)}" aria-label="Remove ${H(p.name)}">Remove</button></li>`).join('')}</ul><p class="small muted">Lost a phone? Press Remove and it’s out at once. Changing your dashboard password removes them all.</p></section>`:'';
 if(!n.here)return `<section class="panel phone-main"><h2>You’re in from another device</h2><p>To link a new phone, open this page on the PC where your dashboard is installed.</p>${problem}</section>${list}`;
 if(!n.can)return `<section class="panel phone-main"><h2>This copy came without it</h2><p>Run the newest <b>YourMediaDashboardSetup.exe</b> and choose <b>Just update</b>. The button appears here afterwards.</p></section>`;
 let main;
 if(!n.on)main=phone.busy?working(phone.busy==='on'?'Starting…':'One moment…'):`<div class="phone-art" aria-hidden="true">${mark('phone')}</div><button type="button" class="button button-primary phone-go" data-phone="on">Use it on another device</button>
  <p>The first time, you sign in once with Google, Microsoft, Apple or GitHub and allow the address. After that you only scan a code.</p><p class="small muted">Free. Your PC gets a private address through ${'<a href="https://tailscale.com/" target="_blank" rel="noopener noreferrer">Tailscale</a>'}, and only devices that scanned your code can open it.</p>`;
 else if(PHONE_WAITS[n.state])main=linkStage(n);
 else if(n.address&&phone.code)main=(n.phones.length?'':phoneSteps(2))+`<div class="where-tabs" role="radiogroup" aria-label="What do you want to use it on?">${[['phone','A phone or tablet'],['pc','Another computer']].map(([k,l])=>`<label><input type="radio" name="phone-kind" value="${k}" ${(phone.kind||'phone')===k?'checked':''}><span>${l}</span></label>`).join('')}</div>${phone.kind==='pc'?`<h2>Open this link on the other computer</h2><button type="button" class="button button-primary phone-go" data-phone-copy>Copy the link</button><p>Send it to yourself, and open it in that computer’s browser. From then on it stays signed in there.</p><p class="small muted">Never send it to anyone else: whoever opens it is in. Games on that computer don’t tick themselves, because saves are only read on this PC.</p>`:`<h2>Point your phone’s camera at this</h2><div class="phone-code">${phone.code.svg}</div><p>Tap the link that appears. That’s it.</p>`}${n.text?`<p class="small muted">${H(n.text)}</p>`:''}<p class="small muted">It works for one device, once, for ten minutes.${phone.kind==='pc'?'':' No camera? <button type="button" class="subtle-link" data-phone-copy>Copy the link</button> and send it to yourself, never to anyone else.'}</p>`;
 else if(n.address)main=phone.busy==='code'||!n.phones.length?working('Making your code…'):`<div class="phone-ok" aria-hidden="true">✓</div><h2>${H(phone.news||'Your phone is ready')}</h2><p>Open it from anywhere, for as long as this PC is on and awake.</p><button type="button" class="button button-primary" data-phone-another>Link another device</button>`;
 else main=(n.state==='almost'&&!n.phones.length?phoneSteps(2):'')+working(n.state==='almost'?'Getting your address ready. The first time takes a few minutes. You can leave this open.':'Connecting…')+(n.state==='problem'&&n.text?`<p class="small muted">${H(n.text)}</p>`:'');
 const tips=n.address&&n.phones.length?`<section class="panel"><h3>Make it an app</h3><p><b>iPhone:</b> tap Share, then <b>Add to Home Screen</b>.</p><p><b>Android:</b> tap the ⋮ menu, then <b>Add to Home screen</b>.</p><p class="small muted">Not opening on your phone when you’re out? Check that the PC is on and not asleep: <b>Windows Settings → System → Power</b>.</p></section>`:'';
 const off=n.on?`<section class="panel phone-off"><p><button type="button" class="button button-outline" data-phone="off">Turn it off</button> <button type="button" class="subtle-link" data-phone-forget>Forget everything and sign out of Tailscale</button></p>${n.expires?`<p class="small muted">Tailscale asks you to sign in again around ${phoneDay(n.expires)}. This page tells you when.</p>`:''}</section>`:'';
 return `<section class="panel phone-main">${main}${problem}</section>${tips}${list}${off}`;
}
// On the home page, only when a linked phone has stopped working and someone at this PC can fix it.
function phoneBanner(){const n=phone.now;return n?.here&&n.on&&n.phones.length&&PHONE_WAITS[n.state]?`<div class="panel sample-banner"><p><b>Your phone can’t reach your dashboard right now.</b> Tailscale wants you to sign in again. It takes a minute.</p><button type="button" class="button button-primary" data-to="settings" data-at="phone">Fix it</button></div>`:n?.here&&n.friends&&PHONE_WAITS[n.state]&&!invite.want?`<div class="panel sample-banner"><p><b>Your friends can’t reach you right now.</b> Tailscale wants you to sign in again. It takes a minute.</p><button type="button" class="button button-primary" data-to="settings" data-at="friends">Fix it</button></div>`:''}
async function phoneWatch(){try{phone.now=await api('/phone');$('#phone-top')?.classList.toggle('hidden',!phone.now.here||!phone.now.can);if(state.page==='home'&&phoneBanner())render()}catch{}}

document.addEventListener('change',e=>{if(e.target.name==='phone-kind'){phone.kind=e.target.value;phoneShow()}});
document.addEventListener('click',async e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(hit('#phone-top'))navigate('settings','phone');
 else if(b=hit('[data-phone]'))phoneDo(b.dataset.phone);
 else if(hit('[data-phone-another]')){phone.news='';phone.want=true;phoneCode()}
 else if(hit('[data-phone-copy]')){try{await navigator.clipboard.writeText(phone.code.link);toast('Link copied. It works once, for ten minutes.')}catch{toast('Your browser didn’t allow copying.',true)}}
 else if(b=hit('[data-phone-remove]')){const p=phone.now.phones.find(x=>x.id===b.dataset.phoneRemove);if(p&&confirm(`Remove ${p.name}? It can’t open your dashboard any more.`))phoneDo('unlink',{id:p.id})}
 else if(hit('[data-phone-forget]'))forgetDialog();
 else if(b=hit('[data-phone-forget-yes]')){closeModal();phoneDo('forget').then(()=>{if($('#invite-box'))loadFriendManager()})}
 else if(hit('[data-copy-address]')){try{await navigator.clipboard.writeText(manager?.url||phone.now?.address||'');toast('Address copied')}catch{toast('Your browser didn’t allow copying.',true)}}
});

// Signing out can't be taken back: the next address is another one. So first it says who that cuts off.
async function forgetDialog(){
 let who=[];const uses=phone.now?.friends;if(uses)try{const m=await api('/friends/manage');who=m.friends.filter(f=>f.invited&&f.linked&&!f.url&&!f.local).map(f=>f.name)}catch{}
 openModal(`<div class="modal" style="max-width:560px" role="alertdialog" aria-modal="true" aria-label="Sign out of Tailscale">${modalTop('BEFORE YOU SIGN OUT','You’ll get a new address')}<p>Signing out of Tailscale can’t be undone. If you turn this on again later, your PC gets a <b>different address</b>.</p>
 ${who.length?`<div class="make-note"><b>${who.length===1?H(who[0])+' loses':`${H(who.slice(0,-1).join(', '))} and ${H(who.at(-1))} lose`} touch with you</b><p>They used your code, so they still have the old address. They stay cut off until you send them the new one and they enter it: <b>Settings → Friends → New address</b>, next to your name. No new code needed.</p></div>`:uses?'<div class="make-note"><b>Codes you’ve sent stop working</b><p>Anyone who hasn’t pasted theirs yet needs a new one.</p></div>':''}
 <p>${phone.now?.phones?.length?`${phone.now.phones.length===1?'Your linked phone is':'Your linked phones are'} unlinked too, and ${phone.now.phones.length===1?'has':'have'} to scan a new code. `:''}Only want a break? <b>Turn it off</b> instead. That keeps your address, and everything works again when you turn it back on.</p>
 <div class="modal-footer"><div></div><div class="right-actions"><button type="button" class="button button-primary" data-close="1">Keep my address</button><button type="button" class="button button-danger" data-phone-forget-yes>Sign out anyway</button></div></div></div>`);
}
const lostNote=()=>{const who=manager?.phone?.lost||[];if(!who.length)return '';const now=manager.phone.friends&&manager.url;
 return `<div class="make-note" role="status"><b>${H(who.join(', '))} can’t reach you yet</b><p>You signed out of Tailscale, so your address changed. ${now?`Send them the new one: <code>${H(manager.url)}</code> <button type="button" class="subtle-link" data-copy-address>Copy it</button><br>They enter it in their own <b>Settings → Friends</b>, with <b>New address</b> next to your name.`:'Make a code or turn it on again below, and you’ll see the new address to send them here.'}</p></div>`};

// ---- A code for a friend. The first time, the same steps give this PC the address that goes into it.
const invite={shown:'',want:null,timer:0,busy:false,error:''};
const INVITE_LAST='Get your code';
function inviteBox(){
 const m=manager;if(!m||m.error)return '';const n=m.phone||{},trouble=invite.error?`<div class="field-error" role="alert">${H(invite.error)}</div>`:'';
 if(n.friends&&PHONE_WAITS[n.state]||invite.want)return `<div class="phone-main invite-main">${PHONE_WAITS[n.state]?linkStage(n,INVITE_LAST):phoneSteps(n.state==='starting'?0:2,INVITE_LAST)+working(n.state==='almost'?'Getting your address ready. The first time takes a few minutes. You can leave this open.':'Connecting…')+(n.state==='problem'&&n.text?`<p class="small muted">${H(n.text)}</p>`:'')}${trouble}<p><button type="button" class="subtle-link" data-invite-stop>${m.url?'Turn it off':'Stop'}</button></p></div>`;
 const easy=n.can&&n.here,ready=Boolean(m.url),phoneToo=n.on&&n.address;
 const why=ready?'Send it to them privately. It works for one person.':easy?phoneToo?'It uses the address your phone uses. Friends only reach what you share with them.':'The first time, you sign in once with Google, Microsoft, Apple or GitHub and allow the address. Free. No domain, and nothing to change on your router.':n.can?'To make your first code, open this page on the PC where your dashboard is installed.':'This copy came without the button that sets it up. Run the newest <b>YourMediaDashboardSetup.exe</b> and choose <b>Just update</b>, or use one of the other ways below.';
 return `<form id="friend-invite"><label for="friend-name">Who is it for?</label><div class="inline-form"><input id="friend-name" name="name" maxlength="64" placeholder="Their name" autocomplete="off" ${ready||easy?'':'disabled'}><button class="button button-primary" type="submit" ${ready||easy?'':'disabled'}>Make a code</button></div><p class="small muted">${why}</p>${ready||easy?shareNew():''}<div class="field-error" role="alert">${H(invite.error)}</div></form>
 ${n.friends?`<p class="small invite-address">✓ Friends reach you through ${'<a href="https://tailscale.com/" target="_blank" rel="noopener noreferrer">Tailscale</a>'}, for as long as this PC is on and awake.${n.here?' <button type="button" class="subtle-link" data-invite-off>Turn it off</button>':''}</p>`
 :`<details class="invite-other" ${ready||easy?'':'open'}><summary>${ready?`Your address: <b>${H(m.url)}</b> <span>Change</span>`:'Use my own domain or an open port instead'}</summary>
  ${ready&&easy?`<p class="small">Rather not look after it yourself? <button type="button" class="subtle-link" data-invite-easy>Get an address through Tailscale</button>. Friends who have a code from you keep using the old address, so leave that one working.</p>`:''}
  <form id="friend-address"><label for="friend-url">My address (where friends reach this PC)</label><input id="friend-url" name="url" type="text" inputmode="url" value="${H(m.url)}" placeholder="https://friends.example.com" autocomplete="off" spellcheck="false"><label class="tick"><input type="checkbox" name="open_port" ${m.open_port?'checked':''}><span>I opened port ${m.port} on my router, or use a private network of my own</span></label>
  <p class="small muted">Point your tunnel at <b>http://localhost:${m.port}</b>. That port serves friends only, never your login page. ${ext(BASICS,'Step by step')}</p>${m.listen_error?`<p class="field-error">${H(m.listen_error)}</p>`:''}<div class="field-error" role="alert"></div><button class="button button-outline" type="submit">Save address</button></form></details>`}`;
}
const inviteSlot=()=>`<div id="invite-box">${invite.shown=inviteBox()}</div>`;
function inviteShow(){
 const box=$('#invite-box'),html=inviteBox();if(!box||invite.shown===html)return;   // what's being typed or ticked stays
 const typed=$('#friend-name')?.value;box.innerHTML=invite.shown=html;if(typed&&$('#friend-name'))$('#friend-name').value=typed;
}
async function inviteStart(want){
 invite.error='';invite.want=want;inviteShow();
 try{manager.phone=phone.now=await api('/phone',{method:'POST',body:JSON.stringify({do:'friends-on'})})}
 catch(e){invite.want=null;invite.error=e.message;inviteShow();return}
 await inviteStep();inviteTick();
}
// Once there is an address, the code follows by itself.
async function inviteStep(){
 const n=manager?.phone;
 if(invite.want&&n?.friends&&n.address&&n.state==='ready'){
  const want=invite.want;invite.want=null;
  try{
   if(want.only){await refreshFriends();toast('Friends reach you through Tailscale now')}
   else{const r=await api('/friends/invite',{method:'POST',body:JSON.stringify(want)});await refreshFriends();
    if($('#modal-root').classList.contains('hidden'))showCode(r.code);else toast('Your code is ready. It’s in Settings → Friends.')}   // never over something that is being edited
  }catch(e){invite.error=e.message}
 }
 inviteShow();
}
function inviteTick(){
 clearInterval(invite.timer);invite.timer=setInterval(async()=>{
  const n=manager?.phone;if(!invite.want&&(!$('#invite-box')||!n?.friends||n.state==='ready')){clearInterval(invite.timer);return}
  if(invite.busy||document.hidden)return;invite.busy=true;
  try{manager.phone=phone.now=await api('/phone');if(invite.want&&!manager.phone.friends)invite.want=null;await inviteStep()}catch{}
  invite.busy=false;
 },2000);
}
async function inviteOff(ask){
 if(ask&&!confirm(ask))return;invite.want=null;clearInterval(invite.timer);
 try{phone.now=await api('/phone',{method:'POST',body:JSON.stringify({do:'friends-off'})});invite.error=''}catch(e){invite.error=e.message}
 await loadFriendManager();
}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s),lose='Friends you made a code for can’t reach you until you turn it on again. Turn it off?',some=()=>manager?.friends?.some(f=>f.invited);
 if(hit('[data-invite-stop]'))inviteOff(manager?.url&&some()?lose:'');
 else if(hit('[data-invite-off]'))inviteOff(some()?lose:'Turn it off?');
 else if(hit('[data-invite-easy]'))inviteStart({only:true});
});
