/* Your Media Dashboard: voices made by other people, and your own. What a voice is, and what's allowed in one, is in voices.py. */
'use strict';
const voiceShop={mine:[],moods:{},page:'list',list:null,error:'',q:'',open:'',busy:false,group:'',text:''};
// The choice of voice, wherever one is asked for, with the way to more of them.
const voicePick=(group,list,picked)=>`<div class="voice-pick" data-voice-group="${group}">${guideCards(group,list,picked)}<button type="button" class="subtle-link" data-voices="${group}">${mark('plus')} Get more voices</button></div>`;
const voiceSample=(v,n=2)=>[...(v.lines.story||[]),...(v.lines.side||[]),...(v.lines.challenge||[])].filter(l=>!l.includes('{')).slice(0,n);
const voiceFill=l=>H(l).replace(/\{(boss|level|hero|game)\}/g,(m,k)=>`<i>${{boss:'the boss',level:'the level',hero:'the hero',game:'the game'}[k]}</i>`);

async function openVoices(group=''){Object.assign(voiceShop,{group,page:'list',open:'',q:'',error:''});voicesDraw(true);try{Object.assign(voiceShop,await api('/voices'))}catch(e){voiceShop.error=e.message}voicesDraw();if(!voiceShop.list)voicesLoad()}
async function voicesLoad(fresh=false){voiceShop.busy=true;voiceShop.error='';voicesDraw();try{voiceShop.list=(await api('/voices/list'+(fresh?'?fresh=1':''))).voices}catch(e){voiceShop.error=e.message}voiceShop.busy=false;voicesDraw()}
const voicesOpen=()=>Boolean($('#voice-shop'));
function voicesDraw(first=false){
 const root=$('#modal-root');if(!first&&!voicesOpen())return;
 const at=document.activeElement?.id,v=voiceShop,one=v.open&&(v.list||[]).find(x=>x.id===v.open);
 const tabs=`<div class="where-tabs" role="radiogroup" aria-label="Voices">${[['list','Get more'],['mine',`Your voices${v.mine.length?` (${v.mine.length})`:''}`],['file','Add your own']].map(([k,l])=>`<label><input type="radio" name="voice-tab" value="${k}" ${v.page===k?'checked':''}><span>${l}</span></label>`).join('')}</div>`;
 root.innerHTML=`<div class="modal voice-shop" id="voice-shop" role="dialog" aria-modal="true" aria-label="Voices"><div class="modal-head"><div><div class="eyebrow">VOICES</div><h2>${one?H(one.name):'How should it talk?'}</h2></div><button class="close-modal" aria-label="Close" data-close="1">×</button></div>
 ${one?voiceWhole(one):tabs+(v.page==='mine'?voicesMine():v.page==='file'?voicesFile():voicesList())}</div>`;
 root.classList.remove('hidden');root.setAttribute('aria-hidden','false');if(at&&document.getElementById(at))document.getElementById(at).focus();
}
function voicesList(){
 const v=voiceShop;if(v.busy)return '<p class="guide-look"><i aria-hidden="true"></i>Fetching the list…</p>';
 if(v.error)return `<p class="field-error" role="alert">${H(v.error)}</p><button type="button" class="button button-outline" data-voices-again>Try again</button>`;
 if(!v.list)return '';
 return `<p>A voice decides what achievements are called and what pops up. Every one here has been read and checked. ${ext('https://github.com/TomWhite95/YourMediaDashboard/issues/46','Share one of yours')}</p>${v.list.length?`<label class="visually-hidden" for="voice-q">Search voices</label><input id="voice-q" class="search-input" type="search" placeholder="Search voices…" value="${H(v.q)}"><ul class="voice-list" id="voice-rows">${voiceRows()}</ul>`:'<p><b>There are none to choose from yet.</b> You can still add your own.</p>'}`;
}
function voiceRows(){
 const words=voiceShop.q.toLowerCase().split(/\s+/).filter(Boolean),rows=voiceShop.list.filter(v=>words.every(w=>`${v.name} ${v.short} ${v.by}`.toLowerCase().includes(w)));
 return rows.map(v=>`<li><div><b>${H(v.name)}</b>${v.by?`<small>by ${H(v.by)}</small>`:''}<p>${H(v.short)}</p>${voiceSample(v).map(l=>`<blockquote>${voiceFill(l)}</blockquote>`).join('')}</div><div class="voice-do"><button type="button" class="button button-outline" data-voice-open="${v.id}">Read all of it</button>${voiceButton(v)}</div></li>`).join('')||'<li><p>None of them match.</p></li>';
}
const voiceButton=v=>v.clash?'<span class="small muted">You have your own voice with this name</span>':v.have>=v.version?'<span class="voice-have">✓ Added</span>':`<button type="button" class="button button-primary" data-voice-add="${v.id}">${v.have?'Update it':'Add it'}</button>`;
function voiceWhole(v){return `<button type="button" class="subtle-link" data-voice-back>← All voices</button><p>${H(v.short)}${v.by?` <span class="muted">By ${H(v.by)}.</span>`:''}</p>${v.titles?`<p class="tick-title">How it writes titles</p><p>${H(v.titles)}</p>`:''}<p class="tick-title">How it writes pop-ups</p><p>${H(v.popups)}</p>
 ${Object.entries(voiceShop.moods).filter(([k])=>v.lines[k]).map(([k,name])=>`<p class="tick-title">${name}</p>${v.lines[k].map(l=>`<blockquote>${voiceFill(l)}</blockquote>`).join('')}`).join('')}<div class="make-actions">${voiceButton(v)}<button type="button" class="button button-outline" data-voice-back>Back</button></div>`}
function voicesMine(){
 const v=voiceShop;return v.mine.length?`<ul class="voice-list">${v.mine.map(m=>`<li><div><b>${H(m.name)}</b><small>${m.from==='file'?'Your own':`by ${H(m.by||'somebody')}`}</small><p>${H(m.short)}</p>${m.gaps.length?`<p class="small muted">Neutral fills in for: ${m.gaps.map(g=>H(v.moods[g].toLowerCase())).join(', ')}.</p>`:''}</div><div class="voice-do"><a class="button button-outline" href="/api/voices/file?id=${m.id}">Save as a file</a><button type="button" class="button button-danger" data-voice-drop="${m.id}">Remove</button></div></li>`).join('')}</ul><p class="small muted">Guides you’ve already made with a voice stay as they are when you remove it.</p>`:'<p>You haven’t added any yet. Creator’s Vision, Neutral, Epic and Game by Game are always there.</p>';
}
function voicesFile(){return `<p>Write a voice of your own, or add one that somebody gave you. It stays on this PC, and nobody else sees it.</p><p>${ext('https://github.com/TomWhite95/YourMediaDashboard/blob/main/docs/MAKING-A-VOICE.md','How to write one')}</p><form id="voice-form"><label class="button button-outline" for="voice-file">Choose a file</label><input id="voice-file" class="visually-hidden" type="file" accept=".txt,text/plain"><label for="voice-text">Or type or paste it here</label><textarea id="voice-text" rows="12" maxlength="60000" spellcheck="true" placeholder="${H('name: Tired Teacher\nshort: Kind, patient, and out of coffee.\npopups: A teacher marking homework late at night. Gentle praise, small sighs.\n\n== story\nFull marks for turning up.\nSee me after {level}.\nBetter. Much better.')}">${H(voiceShop.text)}</textarea><div class="field-error" role="alert"></div><div class="make-actions"><button type="submit" class="button button-primary">Add this voice</button></div></form>`}

// Every place that has already asked which voices there are gets the new list, and only the cards are drawn again.
function voicesChanged(r,pick=''){
 voiceShop.mine=r.mine;voiceShop.moods=r.moods;const plain=r.voices.filter(v=>v.id!=='game-by-game');
 if(guideInfo&&!guideInfo.error)guideInfo.voices=r.voices;if(ownInfo&&!ownInfo.error)ownInfo.voices=plain;if(lots)lots.voices=plain;
 if(voiceShop.list)for(const v of voiceShop.list){const m=r.mine.find(x=>x.id===v.id);v.have=m?.from==='list'?m.version:0;v.clash=m?.from==='file'}
 for(const box of document.querySelectorAll('.voice-pick')){
  const group=box.dataset.voiceGroup,list=group==='voice'?r.voices:plain,now=box.querySelector('input:checked')?.value,next=pick&&group===voiceShop.group?pick:list.some(v=>v.id===now)?now:'neutral';
  box.outerHTML=voicePick(group,list,next);if(next!==now)document.querySelector(`[name="${group}"][value="${CSS.escape(next)}"]`)?.dispatchEvent(new Event('change',{bubbles:true}));
 }
}
async function voiceDo(body){const r=await api('/voices',{method:'POST',body:JSON.stringify(body)});voicesChanged(r,body.do==='remove'?'':r.id);if(r.guide)state.profile.guide=r.guide;return r}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-voices]'))openVoices(b.dataset.voices);
 else if(hit('[data-voices-again]'))voicesLoad(true);
 else if(b=hit('[data-voice-open]')){voiceShop.open=b.dataset.voiceOpen;voicesDraw();$('#voice-shop').scrollTop=0;$('#modal-root').scrollTop=0}
 else if(hit('[data-voice-back]')){voiceShop.open='';voicesDraw()}
 else if(b=hit('[data-voice-add]'))busyButton(b,async()=>{const r=await voiceDo({do:'add',id:b.dataset.voiceAdd});voicesDraw();toast(`${r.voices.find(v=>v.id===r.id).name} is ready to use`)});
 else if(b=hit('[data-voice-drop]')){const m=voiceShop.mine.find(x=>x.id===b.dataset.voiceDrop);if(confirm(`Remove ${m.name}?${m.from==='file'?' It’s only on this PC, so save it as a file first if you want to keep it.':' You can add it again later.'}`))busyButton(b,async()=>{await voiceDo({do:'remove',id:m.id});voicesDraw()})}
});
document.addEventListener('change',async e=>{
 if(e.target.name==='voice-tab'){voiceShop.page=e.target.value;voicesDraw();$('[name=voice-tab]:checked')?.focus()}
 else if(e.target.id==='voice-file'&&e.target.files?.[0]){const f=e.target.files[0];if(f.size>60000){toast('That file is too big to be a voice.',true);return}voiceShop.text=await f.text();voicesDraw();$('#voice-form button[type=submit]').focus()}
});
document.addEventListener('input',e=>{if(e.target.id==='voice-q'){voiceShop.q=e.target.value;$('#voice-rows').innerHTML=voiceRows()}else if(e.target.id==='voice-text')voiceShop.text=e.target.value});
document.addEventListener('submit',e=>{if(e.target.id!=='voice-form')return;e.preventDefault();const form=e.target,say=form.querySelector('.field-error');say.textContent='';busyButton(form.querySelector('[type=submit]'),async()=>{try{await voiceDo({do:'file',text:$('#voice-text').value});voiceShop.text='';voiceShop.page='mine';voicesDraw();toast('Added. It’s next to the other voices now')}catch(x){say.textContent=x.message}})});
