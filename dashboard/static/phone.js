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
  if(state.page!=='phone'){clearInterval(phone.timer);phone.code=null;phone.want=false;phone.news='';return}
  if(phone.busy||document.hidden||!phone.now?.on)return;
  if(phone.code&&Date.now()>phone.until)phone.code=null;
  phoneLook();
 },2000);
}
function phoneShow(){
 const box=$('#phone-box');if(!box)return;const html=phoneBox();
 if(box.dataset.html!==html){box.innerHTML=html;box.dataset.html=html}  // a code that stays the same must not flicker while it's being scanned
}
function phonePage(){
 phone.news='';phone.want=false;phone.code=null;setTimeout(()=>{phoneLook();phoneTick()});
 return `${heading('On your phone','Your whole dashboard, at home and out of the house. Nothing to install on your phone.','— TAKE IT WITH YOU —')}<div id="phone-box" class="phone-box" data-html=""><p class="small muted" role="status">One moment…</p></div>`;
}
const phoneDay=t=>new Date(t*1000).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
function phoneSteps(at){
 const steps=['Sign in','Allow the address','Scan the code'];
 return `<ol class="phone-steps">${steps.map((s,i)=>`<li class="${i<at?'done':i===at?'now':''}"${i===at?' aria-current="step"':''}><span>${i<at?'✓':i+1}</span>${s}</li>`).join('')}</ol>`;
}
function phoneBox(){
 const n=phone.now;if(!n)return `<p class="small muted" role="status">${H(phone.error||'One moment…')}</p>`;
 const problem=phone.error?`<div class="field-error" role="alert">${H(phone.error)}</div>`:'';
 const list=n.phones.length?`<section class="panel"><h3>Linked devices</h3><ul class="phone-list">${n.phones.map(p=>`<li><span><b>${H(p.name)}</b><small>Linked ${phoneDay(p.created)}, last used ${phoneDay(p.seen)}</small></span><button type="button" class="button button-outline" data-phone-remove="${H(p.id)}" aria-label="Remove ${H(p.name)}">Remove</button></li>`).join('')}</ul><p class="small muted">Lost a phone? Press Remove and it’s out at once. Changing your dashboard password removes them all.</p></section>`:'';
 if(!n.here)return `<section class="panel phone-main"><h2>You’re in from another device</h2><p>To link a new phone, open this page on the PC where your dashboard is installed.</p>${problem}</section>${list}`;
 if(!n.can)return `<section class="panel phone-main"><h2>This copy came without it</h2><p>Run the newest <b>YourMediaDashboardSetup.exe</b> and choose <b>Just update</b>. The button appears here afterwards.</p></section>`;
 let main;const working=t=>`<p class="phone-wait" role="status"><span class="phone-spin" aria-hidden="true"></span>${t}</p>`;
 if(!n.on)main=phone.busy?working(phone.busy==='on'?'Starting…':'One moment…'):`<div class="phone-art" aria-hidden="true">📱</div><button type="button" class="button button-primary phone-go" data-phone="on">Use it on my phone</button>
  <p>The first time, you sign in once with Google, Microsoft, Apple or GitHub and allow the address. After that you only scan a code.</p><p class="small muted">Free. Your PC gets a private address through ${'<a href="https://tailscale.com/" target="_blank" rel="noopener noreferrer">Tailscale</a>'}, and only devices that scanned your code can open it.</p>`;
 else if(n.state==='login')main=phoneSteps(0)+`<h2>Sign in on the page that opened</h2><p>Pick Google, Microsoft, Apple or GitHub. It makes a free Tailscale account if you don’t have one. Press <b>Connect</b> if it asks, then come back here.</p>${n.url?`<a class="button button-primary phone-go" href="${H(n.url)}" target="_blank" rel="noopener noreferrer">Open the sign-in page</a>`:working('Getting the page…')}`;
 else if(n.state==='enable')main=phoneSteps(1)+`<h2>Allow the address</h2><p>A page from Tailscale opened. Press the button on it to switch on <b>Funnel</b>, then come back here.</p>${n.url?`<a class="button button-primary phone-go" href="${H(n.url)}" target="_blank" rel="noopener noreferrer">Open the page</a>`:''}${n.text?`<p class="small muted">Tailscale says: ${H(n.text)}</p>`:''}`;
 else if(n.state==='approve')main=phoneSteps(1)+`<h2>Approve this PC</h2><p>Your Tailscale account wants new devices approved first. Find <b>${'media-…'}</b> in the list and approve it.</p><a class="button button-primary phone-go" href="https://login.tailscale.com/admin/machines" target="_blank" rel="noopener noreferrer">Open the list</a>`;
 else if(n.address&&phone.code)main=(n.phones.length?'':phoneSteps(2))+`<h2>Point your phone’s camera at this</h2><div class="phone-code">${phone.code.svg}</div><p>Tap the link that appears. That’s it.</p>${n.text?`<p class="small muted">${H(n.text)}</p>`:''}<p class="small muted">The code works for one phone, once. No camera? <button type="button" class="subtle-link" data-phone-copy>Copy the link</button> and send it to yourself, never to anyone else.</p>`;
 else if(n.address)main=phone.busy==='code'||!n.phones.length?working('Making your code…'):`<div class="phone-ok" aria-hidden="true">✓</div><h2>${H(phone.news||'Your phone is ready')}</h2><p>Open it from anywhere, for as long as this PC is on and awake.</p><button type="button" class="button button-primary" data-phone-another>Link another device</button>`;
 else main=(n.state==='almost'&&!n.phones.length?phoneSteps(2):'')+working(n.state==='almost'?'Getting your address ready. The first time takes a few minutes. You can leave this open.':'Connecting…')+(n.state==='problem'&&n.text?`<p class="small muted">${H(n.text)}</p>`:'');
 const tips=n.address&&n.phones.length?`<section class="panel"><h3>Make it an app</h3><p><b>iPhone:</b> tap Share, then <b>Add to Home Screen</b>.</p><p><b>Android:</b> tap the ⋮ menu, then <b>Add to Home screen</b>.</p><p class="small muted">Not opening on your phone when you’re out? Check that the PC is on and not asleep: <b>Windows Settings → System → Power</b>.</p></section>`:'';
 const off=n.on?`<section class="panel phone-off"><p><button type="button" class="button button-outline" data-phone="off">Turn it off</button> <button type="button" class="subtle-link" data-phone-forget>Forget everything and sign out of Tailscale</button></p>${n.expires?`<p class="small muted">Tailscale asks you to sign in again around ${phoneDay(n.expires)}. This page tells you when.</p>`:''}</section>`:'';
 return `<section class="panel phone-main">${main}${problem}</section>${tips}${list}${off}`;
}
// On the home page, only when a linked phone has stopped working and someone at this PC can fix it.
function phoneBanner(){const n=phone.now;return n?.here&&n.on&&n.phones.length&&PHONE_WAITS[n.state]?`<div class="panel sample-banner"><p><b>Your phone can’t reach your dashboard right now.</b> Tailscale wants you to sign in again. It takes a minute.</p><button type="button" class="button button-primary" data-to="phone">Fix it</button></div>`:''}
async function phoneWatch(){try{phone.now=await api('/phone');$('#phone-top')?.classList.toggle('hidden',!phone.now.here||!phone.now.can);if(state.page==='home'&&phoneBanner())render()}catch{}}

document.addEventListener('click',async e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(hit('#phone-top'))navigate('phone');
 else if(b=hit('[data-phone]'))phoneDo(b.dataset.phone);
 else if(hit('[data-phone-another]')){phone.news='';phone.want=true;phoneCode()}
 else if(hit('[data-phone-copy]')){try{await navigator.clipboard.writeText(phone.code.link);toast('Link copied. It works once, for ten minutes.')}catch{toast('Your browser didn’t allow copying.',true)}}
 else if(b=hit('[data-phone-remove]')){const p=phone.now.phones.find(x=>x.id===b.dataset.phoneRemove);if(p&&confirm(`Remove ${p.name}? It can’t open your dashboard any more.`))phoneDo('unlink',{id:p.id})}
 else if(hit('[data-phone-forget]')){if(confirm('Unlink every phone and sign this PC out of Tailscale? You get a new address next time.'))phoneDo('forget')}
});
