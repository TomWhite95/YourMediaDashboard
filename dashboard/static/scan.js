/* Your Media Dashboard: point the camera at a barcode, and it's in your library. The picture stays on the phone: a small reader that comes with the
   dashboard finds the digits, and only those are looked up. A box to type in makes a plug-in scanner work too. Loaded before app.js. */
'use strict';
const SCAN={kind:'',info:null,on:false,stream:null,busy:false,res:null,code:'',error:'',done:[],wait:0,last:'',lastAt:0,timer:0,status:''};
const codeKinds=()=>[...Object.keys(names)];
const codeKind=()=>{if(!names[SCAN.kind]){let k='';try{k=localStorage.getItem('scan-kind')||''}catch{}SCAN.kind=names[k]?k:codeKinds().find(isOwn)||codeKinds()[0]}return SCAN.kind};
const codeComics=()=>SCAN.info?.comics?.includes(SCAN.kind);
let codeReader=null;
function codeLoad(){
 return codeReader||=new Promise((ok,no)=>{const s=document.createElement('script');s.src='/static/zxing/reader.js';s.onerror=()=>{codeReader=null;no(Error('The barcode reader could not be loaded. Reload the page.'))};
  s.onload=()=>{try{ZXingWASM.prepareZXingModule({overrides:{locateFile:()=>'/static/zxing/reader.wasm'}});ok(ZXingWASM)}catch(x){no(x)}};document.head.append(s)});
}
const codeCan=()=>Boolean(navigator.mediaDevices?.getUserMedia);
function codeStop(){clearTimeout(SCAN.timer);SCAN.on=false;SCAN.stream?.getTracks().forEach(t=>t.stop());SCAN.stream=null}
async function codeStart(){
 SCAN.error='';
 try{
  const [zx,stream]=await Promise.all([codeLoad(),navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:1920},height:{ideal:1080}}})]);
  if(state.page!=='scan-barcode'){stream.getTracks().forEach(t=>t.stop());return}
  SCAN.stream=stream;SCAN.on=true;codeDraw();const v=$('#scan-video');v.srcObject=stream;await v.play();codeLook(zx);
 }catch(x){codeStop();SCAN.error=x.name==='NotAllowedError'?'Your browser wasn’t allowed to use the camera. Allow it for this page, then try again.':x.name==='NotFoundError'?'There’s no camera here. Type the digits, or use a plug-in scanner.':x.message||'The camera didn’t start.';codeDraw()}
}
// One look at the middle of the picture, a few times a second.
async function codeLook(zx){
 const v=$('#scan-video');if(!SCAN.on||!v?.isConnected){if(SCAN.on)codeStop();return}
 if(!SCAN.busy&&!SCAN.res&&v.videoWidth)try{
  const w=v.videoWidth,h=v.videoHeight,c=codeLook.canvas||=document.createElement('canvas'),x=c.getContext('2d',{willReadFrequently:true}),sh=Math.round(h*.6);c.width=w;c.height=sh;x.drawImage(v,0,(h-sh)/2,w,sh,0,0,w,sh);
  const got=(await zx.readBarcodes(x.getImageData(0,0,w,sh),{formats:['EAN13','EAN8','UPCA','UPCE'],eanAddOnSymbol:'Read',tryHarder:true,tryRotate:true,maxNumberOfSymbols:3})).filter(r=>r.isValid).map(r=>r.text.replace(/\D/g,'')).sort((a,b)=>b.length-a.length)[0];
  if(got)codeHit(got)
 }catch{}
 SCAN.timer=setTimeout(()=>codeLook(zx),160);
}
function codeHit(text){
 const cut=text.length>16?-5:text.length>13?-2:0,code=cut?text.slice(0,cut):text,small=cut?text.slice(cut):'',now=Date.now();if(SCAN.last===text&&now-SCAN.lastAt<4000){SCAN.lastAt=now;return}
 // A comic is known by both halves. The small one is often seen a moment later than the long one.
 if(codeComics()&&!small&&!/^97[89]/.test(code)){if(!SCAN.wait||SCAN.code!==code){SCAN.wait=now;SCAN.code=code;codeSay('Hold still. Looking for the small code next to it…');return}if(now-SCAN.wait<3000)return}
 SCAN.wait=0;SCAN.last=text;SCAN.lastAt=now;codeBeep();codeFind(text);
}
function codeBeep(){try{navigator.vibrate?.(40);const a=codeBeep.a||=new AudioContext(),o=a.createOscillator(),g=a.createGain();o.frequency.value=1180;g.gain.value=.06;o.connect(g).connect(a.destination);o.start();o.stop(a.currentTime+.09)}catch{}}
const codeSay=t=>{const s=$('#scan-say');if(s)s.textContent=t};
async function codeFind(text,who=''){
 SCAN.busy=true;SCAN.code=text;SCAN.res=null;SCAN.error='';codeSay('Looking it up…');
 try{const r=await morePost('code/look',{kind:SCAN.kind,code:text,who});if(r.note==='comic'){const c=SCAN.info?.comics?.find(k=>names[k]);SCAN.error=c?`That looks like a comic or a magazine. Choose ${names[c]} under “Put it in”, and scan it again.`:'That looks like a comic or a magazine. Make a library for your comics first, under Add a library.';SCAN.last=''}else if(r.note==='small'){SCAN.error='That’s the series. The small code next to it says which issue it is. Scan them together, or type all of the digits.';SCAN.last=''}else SCAN.res=r}catch(x){SCAN.error=x.message;SCAN.last=''}
 SCAN.busy=false;codeResult();
}
function codeResult(){
 const b=$('#scan-result');if(!b)return;const r=SCAN.res;
 codeSay(r||!SCAN.on?'':'Point it at the next barcode');
 b.innerHTML=SCAN.error?`<div class="make-note"><b>${mark('warn')} ${H(SCAN.error)}</b></div>`:!r?'':`<div class="make-note good">${r.have.length?`<p><b>✓ You have this already:</b> ${r.have.map(x=>`<button type="button" class="subtle-link" data-entry-open="${x.id}">${H(x.title)}</button>`).join(', ')}</p>`:''}
 ${r.hits.length?`<b>${r.hits.length>1?'Which one is it?':r.hits[0].known?'You matched this one before':'Is this it?'}</b>${r.by?`<p class="small muted">This comes from ${H(r.by)}.</p>`:''}<ul class="scan-hits">${r.hits.map((h,n)=>`<li>${h.thumb?`<img src="${H(h.thumb)}" alt="" referrerpolicy="no-referrer" onerror="this.remove()">`:''}<div><b>${H(h.title)}</b><span>${H(h.about)}</span></div><button type="button" class="button button-${n?'outline':'primary'}" data-scan-take="${n}">Add</button></li>`).join('')}</ul>`:r.alone?`<b>Which series is it?</b><p>Type its name, once. The number comes from the barcode, and the rest of the series is known from then on.</p>`:`<b>Nobody knows this barcode</b><p>Type what it is, once. From then on it’s known here.</p>`}
 <form id="scan-name"><label class="form-field"><span>${r.hits.length?'Not this one? Type its name':codeComics()?'Series, and the number if you like':'Its name'}</span><input name="title" maxlength="300" value="${H(r.hits.length?'':r.series?`${r.series} #`:r.called||'')}" required></label><div class="make-actions"><button class="button button-outline">Add that</button><button type="button" class="button button-outline" data-scan-skip>Skip it</button>${(r.ask||[]).map(x=>`<button type="button" class="button button-outline" data-scan-ask="${x.id}">Ask ${H(x.name)}</button>`).join('')}${r.hits[0]?.known||r.by==='your own comics'?'<button type="button" class="button button-outline" data-scan-forget>That’s wrong, forget it</button>':''}</div></form></div>`;
 b.scrollIntoView?.({block:'nearest'});
}
// Comics only, and never needed: a comics database that names the issue and brings its cover.
const codeDatabase=()=>{const {signed=[]}=SCAN.info||{},on=SCAN.info?.with,has=k=>signed.some(x=>x.id===k),small='<p class="small muted">It stays on the PC your dashboard is on, locked to your Windows account.</p>';
 const verse=`<h3>VerseDB</h3><p>A comics database with covers. Free.</p><ol class="quick-steps"><li>Make an account on ${ext('https://versedb.com/','VerseDB')}.</li><li>Make ${ext('https://versedb.com/my/apps/custom/create','a token')}, and tick “lookup:barcode”.</li><li>Paste it here.</li></ol>
 <form id="scan-versedb"><label class="form-field"><span>Your token</span><input name="token" type="password" autocomplete="off" required></label><div class="field-error" role="alert"></div><button class="button button-primary">Connect VerseDB</button></form>`;
 const metron=`<h3>Metron</h3><p>For people who have an account there. It isn’t taking new ones.</p><form id="scan-metron"><label class="form-field"><span>Name</span><input name="user" autocomplete="off" required></label><label class="form-field"><span>Password</span><input name="secret" type="password" autocomplete="off" required></label><div class="field-error" role="alert"></div><button class="button button-outline">Connect Metron</button></form>`;
 return `<details class="adv-row scan-comics" ${SCAN.more?'open':''}><summary><span><b>${on?`Comics are looked up on ${H(signed.find(x=>x.id===on)?.name||'')}`:'Nobody looks up your comics yet'}</b><small>${on?'Change or disconnect it':'Connect VerseDB, and it names the issue and brings the cover. Or name each series once yourself'}</small></span></summary><div class="adv-body">
 ${signed.length>1?`<label class="form-field"><span>Ask</span><select data-scan-from>${signed.map(x=>`<option value="${x.id}" ${x.id===on?'selected':''}>${H(x.name)}</option>`).join('')}</select></label>`:''}
 ${signed.map(x=>`<p><b>✓ ${H(x.name)} is connected.</b> <button type="button" class="subtle-link danger" data-scan-comics-off="${x.id}">Disconnect</button></p>`).join('')}${has('versedb')?'':verse}${has('metron')?'':metron}${small}</div></details>`};
async function codeTake(hit,b){
 await busyButton(b,async()=>{const r=await morePost('code/add',{kind:SCAN.kind,code:SCAN.code,hit,status:SCAN.status||allStatuses(SCAN.kind)[0]});
  state.items.unshift(r.item);SCAN.done.unshift({id:r.item.id,title:r.item.title,cover:r.item.cover,run:r.run});SCAN.res=null;codeResult();codeList();toast(`${r.item.title} is in your ${names[SCAN.kind]}`);if(!SCAN.on)$('#scan-type input')?.focus()});
}
const codeList=()=>{const b=$('#scan-done');if(b)b.innerHTML=SCAN.done.length?`<h3>Added just now (${fmt(SCAN.done.length)})</h3><ul class="scan-hits">${SCAN.done.map(x=>`<li><div><b>${H(x.title)}</b>${x.run?`<span>${H(x.run)}</span>`:''}</div><button type="button" class="subtle-link" data-entry-open="${x.id}">Open</button></li>`).join('')}</ul>`:''};
const codeDraw=()=>{if(state.page==='scan-barcode')moreAgain()};
MORE['scan-barcode']={crumb:'Scan',
 open(at){codeStop();Object.assign(SCAN,{res:null,error:'',code:'',last:'',wait:0});if(at&&names[at])SCAN.kind=at;codeKind();api('/more/code').then(r=>{SCAN.info=r;if(r.comics?.length)codeDraw()}).catch(()=>{})},
 draw(){
  const k=codeKind();if(!allStatuses(k).includes(SCAN.status))SCAN.status=allStatuses(k).find(s=>statusBase(s)==='Backlog')||allStatuses(k)[0];
  setTimeout(()=>{codeResult();codeList();const v=$('#scan-video');if(v&&SCAN.stream&&v.srcObject!==SCAN.stream){v.srcObject=SCAN.stream;v.play().catch(()=>{})}});
  return `${moreBack(k,H(names[k]))}${heading('Scan a barcode','Point your camera at it, and it’s in your library.','✦ — ADD THINGS —')}<section class="panel scan-page">
  <div class="scan-top"><label class="form-field"><span>Put it in</span><select data-scan-kind>${codeKinds().map(t=>`<option value="${H(t)}" ${t===k?'selected':''}>${H(names[t])}</option>`).join('')}</select></label><label class="form-field"><span>As</span><select data-scan-status>${allStatuses(k).map(s=>`<option ${s===SCAN.status?'selected':''}>${H(s)}</option>`).join('')}</select></label></div>
  ${SCAN.on?`<div class="scan-view"><video id="scan-video" playsinline muted></video><i aria-hidden="true"></i></div><p id="scan-say" role="status">Point it at the barcode</p><button type="button" class="button button-outline" data-scan-off>Stop the camera</button>`
  :codeCan()?'<button type="button" class="button button-primary" data-scan-on>Start the camera</button><p id="scan-say" role="status"></p>':`<p id="scan-say" role="status"></p><p class="small muted">The camera needs a secure address. Open your dashboard with your <button type="button" class="subtle-link" data-to="settings" data-at="phone">phone link</button> to use it. You can still type the digits.</p>`}
  <form id="scan-type"><label class="form-field"><span>Or type the digits</span><input name="code" inputmode="numeric" autocomplete="off" maxlength="30" placeholder="${isOwn(k)&&/lego/i.test(names[k])?'The barcode, not the set number':'5 012345 678900'}" required></label><button class="button button-outline">Look it up</button></form>
  <div id="scan-result" aria-live="polite"></div><div id="scan-done"></div>${SCAN.info?.comics?.includes(k)?codeDatabase():''}</section>`;
 },
 click(hit){let b;
  if(hit('[data-scan-on]'))codeStart();
  else if(hit('[data-scan-off]')){codeStop();codeDraw()}
  else if(b=hit('[data-scan-take]'))codeTake(SCAN.res.hits[+b.dataset.scanTake],b);
  else if(b=hit('[data-scan-comics-off]'))busyButton(b,async()=>{SCAN.more=true;SCAN.info=await morePost('code/comics-off',{who:b.dataset.scanComicsOff});codeDraw()});
  else if(b=hit('[data-scan-ask]'))codeFind(SCAN.code,b.dataset.scanAsk);
  else if(b=hit('[data-scan-forget]'))busyButton(b,async()=>{await morePost('code/forget',{kind:SCAN.kind,code:SCAN.code});toast('Forgotten. What’s in your library stays');codeFind(SCAN.code)});
  else if(hit('[data-scan-skip]')){SCAN.res=null;codeResult()}
  else if(b=hit('[data-entry-open]')){codeStop();navigate(SCAN.kind);viewItem(+b.dataset.entryOpen)}
 },
 change(t){if(t.dataset.scanFrom!==undefined){morePost('code/comics-from',{who:t.value}).then(r=>{SCAN.info=r;SCAN.more=true;codeDraw()}).catch(x=>toast(x.message,true));return}if(t.dataset.scanKind!==undefined){SCAN.kind=t.value;SCAN.res=null;SCAN.error='';try{localStorage.setItem('scan-kind',t.value)}catch{}codeDraw()}else if(t.dataset.scanStatus!==undefined)SCAN.status=t.value}};
document.addEventListener('submit',e=>{const f=e.target;
 if(f.id==='scan-type'){e.preventDefault();const v=f.elements.code.value.trim();if(v){codeFind(v);f.reset()}}
 else if(f.id==='scan-name'){e.preventDefault();const t=f.elements.title.value.trim();if(t)codeTake({title:t,attrs:{}},f.querySelector('button'))}
 else if(f.id==='scan-metron'||f.id==='scan-versedb'){e.preventDefault();busyButton(f.querySelector('button'),async()=>{const r=await morePost(f.id==='scan-metron'?'code/metron':'code/versedb',f.id==='scan-metron'?{user:f.elements.user.value,secret:f.elements.secret.value}:{token:f.elements.token.value});SCAN.info=r;SCAN.more=false;toast('Connected');SCAN.error='';codeDraw();if(SCAN.code&&!SCAN.done.length)codeFind(SCAN.code)})}
});
window.addEventListener('hashchange',()=>{if(SCAN.on&&state.page!=='scan-barcode')codeStop()});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&SCAN.on){codeStop();codeDraw()}});
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-scan-into]');if(b){closeModal();navigate('scan-barcode',b.dataset.scanInto)}});
