/* Ask my AI: three steps for what your dashboard can't place by itself. Sending it works as on Make a guide (tools.js, makeguide.js), so the form has the same name. */
'use strict';
let ask={id:0,d:null,error:'',other:false,got:false,rows:null,left:new Set(),done:'',busy:false};
function openAsk(id){
 const i=state.items.find(x=>x.id===+id);if(!i)return navigate('guides');
 ask={id:i.id,d:null,error:'',other:false,got:false,rows:null,left:new Set(),done:'',busy:false};
 Object.assign(make,{basis:null,upgrade:{id:i.id,title:i.title},game:i.title,platform:i.attrs.platform||'',scope:'base',dlc:'',step:2,save:true,sent:false,changing:false});forgetGame(i.title);makeJob=makeJob?.state==='working'?makeJob:null;
 navigate('ask-ai');loadAsk();
}
async function loadAsk(){
 const id=ask.id;try{if(!guideInfo)await loadGuideInfo();const r=await api('/maps/games?item='+id);if(ask.id!==id)return;ask.d=r.games[0]||null;if(!ask.d)throw Error('That game has no guide any more.');if(guideInfo?.here)await saveStep({do:'learnt',item:id})}catch(e){if(ask.id===id)ask.error=e.message}
 if(state.page==='ask-ai')render();
}
const askHead=()=>{const d=ask.d,rest=d.total-d.auto;return d.reads&&rest>0?[`Ask your AI about the last ${fmt(rest)}`,`${d.left?`You’ve ticked ${things(d.left)} in ${d.title} it can’t place by itself`:`They don’t tick themselves in ${d.title} yet`}. Your AI can have a go.`]:d.reads?[`Ask your AI about ${d.title}`,'It can look over what ticks itself, and put right what’s wrong.']:[`Ask your AI about ${d.title}`,d.left?`You’ve ticked ${things(d.left)} while your dashboard was learning. Your AI can work out where the game keeps them.`:'Your dashboard has your save. Your AI can work out where the game keeps what you’ve done.']};
function askPage(){
 if(!ask.id){let id='';try{id=localStorage.getItem('ask-ai')||'';localStorage.removeItem('ask-ai')}catch{}if(id&&state.items.some(x=>String(x.id)===id)){setTimeout(()=>openAsk(id));return ''}return heading('Ask my AI','Open a guide first. When your AI can help with it, the strip above it says so.','✦ — GUIDES —')}
 if(ask.error)return `${heading('Ask my AI','','✦ — GUIDES —')}<p class="field-error" role="alert">${H(ask.error)}</p>`;
 if(!ask.d||!guideInfo)return `${heading('Ask my AI','','✦ — GUIDES —')}<p class="guide-look"><i aria-hidden="true"></i>Looking at what it learnt…</p>`;
 const [title,text]=askHead(),top=heading(title,text,'✦ — GUIDES —');if(guideInfo.error)return `${top}<p class="field-error">${H(guideInfo.error)}</p>`;
 if(!guideInfo.here)return `${top}<section class="panel seek-none"><h2>Do this on the PC you play on</h2><p>What your AI needs is there, and it stays there until you give it.</p></section>`;
 const app=makeWhere()==='app',none=app&&!guideInfo.ai,name=app?guideInfo.ai?.name:makeAi().name,map=ask.d.reads,step=(n,on,h,p,body='')=>`<li class="${on?'on':''}"><span class="ask-n" aria-hidden="true">${ask.done&&n===3?'✓':n}</span><div><h2>${h}</h2><p>${p}</p>${body}</div></li>`,working=makeJob?.state==='working'?'disabled':'';
 const one=step(1,!ask.got,'Give this to your AI','One file, and a message to go with it.',`<div class="make-actions">${none?'':`<button class="button button-primary" type="submit" ${working}>Open ${H(name)}</button>`}<button type="button" class="button ${none?'button-primary':'button-outline'}" id="ask-other" aria-expanded="${ask.other}">${none?'Choose your AI':'Use another AI'}</button></div>${ask.other?`<div class="ask-ais">${guideInfo.can_open?`<div class="where-tabs" role="radiogroup" aria-label="Where your AI is">${[['web','On the web'],['app','App on this PC']].map(([k,l])=>`<label><input type="radio" name="where" value="${k}" ${makeWhere()===k?'checked':''}><span>${l}</span></label>`).join('')}</div>`:''}${app?makeApp():`<div class="ai-list" role="radiogroup" aria-label="Which AI">${guideInfo.ais.map(a=>`<label class="guide-card ai-card"><input type="radio" name="ai" value="${a.id}" ${makeKind()===a.id?'checked':''}><b>${H(a.name)} <i class="fit fit-${a.id}">${H(a.fit)}</i></b><span>${H(a.text)}</span></label>`).join('')}</div>`}${makeKind()==='other'?`<label class="tick"><input type="checkbox" name="separate" ${make.separate?'checked':''}><span>My AI can’t open ZIP files</span></label>`:''}</div>`:''}
  <div class="field-error" role="alert"></div><div id="make-status" aria-live="polite">${makeStatus()}</div>
  <details class="ask-more"><summary>What it gets, or take the file yourself</summary><div class="make-note ${theSave?.usable?'good':''}" id="save-box">${saveBox()}</div><div class="make-actions"><button type="button" class="button button-outline" id="make-zip">↓ Download the file</button><button type="button" class="button button-outline" id="make-copy">Copy the message</button></div></details>`);
 const two=step(2,ask.got&&!ask.rows&&!ask.done,'Save the file it gives you','Then add it here.',ask.got&&!ask.rows&&!ask.done?`<label class="drop-zone" for="ask-file"><b>Choose the file</b><span>Or paste what it gave you in the box</span><input id="ask-file" class="visually-hidden" type="file"></label><textarea id="ask-text" rows="4" spellcheck="false" autocomplete="off" aria-label="Paste what your AI gave you" placeholder="Got code instead of a file? Press Copy on it, click here, and press Ctrl + V"></textarea><p class="field-error" id="ask-error" role="alert"></p><div class="make-actions"><button type="button" class="button button-primary" id="ask-use" ${ask.busy?'disabled':''}>${ask.busy?'Looking…':'Add it'}</button></div>`:ask.done||ask.rows?'':'<div class="make-actions"><button type="button" class="button button-outline" id="ask-got">I’ve got the file</button></div>');
 const three=step(3,Boolean(ask.rows||ask.done),ask.done?'All done':'Check the new ones',ask.done?H(ask.done):ask.rows?ask.rows.length?'Untick any that look wrong.':'It has nothing new to tick. It may have put something right, though.':map?'Then they tick themselves too. Your ticks and your guide stay as they are.':'You open the guide and press <b>Turn it on</b>. Your ticks stay as they are.',ask.done?`<div class="make-actions"><a class="button button-primary" href="/walkthrough/${ask.id}">Open my guide</a></div>`:ask.rows?`${ask.rows.length?`<ul class="ask-new">${ask.rows.map(r=>`<li><label class="tick"><input type="checkbox" data-ask-one="${H(r.id)}" ${ask.left.has(r.id)?'':'checked'}><span>${H(r.name||r.id)}</span></label><small>${r.value?'Done':r.there?'Not yet':'Not in your save'}</small></li>`).join('')}</ul>`:''}<p class="field-error" id="ask-error" role="alert"></p><div class="make-actions"><button type="button" class="button button-primary" id="ask-add">${ask.rows.length?'Add them':'Use it'}</button><button type="button" class="button button-outline" id="ask-no">Not now</button></div>`:'');
 return `${top}<form id="make-form"><ol class="ask">${one}${two}${three}</ol><span id="make-after" hidden></span></form><p class="small muted">This uses some of your own AI plan. Your AI gets your dashboard’s notes and a copy of your save, and nothing else${ask.d.reads?' but the guide itself':''}. AI makes mistakes, so check what it adds. This is experimental.</p>`;
}
const askSay=text=>{const b=$('#ask-error');if(b)b.textContent=text;else toast(text,true)};
// A whole guide goes the way every finished guide goes. Only what ticks itself is looked at right here.
async function askTake(text,file){
 if(file&&(/\.(html?|zip)$/i.test(file.name)||looksLikeGuide(text))||looksLikeGuide(text)){inbox={...inbox,item:String(ask.id),card:null,done:null,error:'',before:''};return file?takeGuide(before=>readGuide(file,before)):takeText(text)}
 if(!text.trim())return askSay('Choose the file first, or paste what your AI gave you.');
 if(!ask.d.reads)return askSay('That isn’t the whole guide. Ask your AI for the complete page, as one file.');
 ask.busy=true;const b=$('#ask-use');if(b){b.disabled=true;b.textContent='Looking…'}
 try{const r=await api(`/items/${ask.id}/play`,{method:'POST',body:JSON.stringify({do:'got',text})});ask.busy=false;if(r.off)ask.done='It’s in your guide. Open it and press Turn it on.';else{ask.rows=r.matches.sort((a,b)=>(b.value>0)-(a.value>0));ask.left=new Set()}render();$('#ask-add')?.focus()}
 catch(e){ask.busy=false;if(b){b.disabled=false;b.textContent='Add it'}askSay(e.message)}
}
document.addEventListener('click',e=>{
 if(state.page!=='ask-ai')return;const hit=s=>e.target.closest?.(s);let b;
 if(hit('#ask-other')){readMake();ask.other=!ask.other;render();loadAiAppsIfNeeded();return}
 if(hit('#ask-got')){ask.got=true;render();$('#ask-text')?.focus();return}
 if(hit('#ask-use'))return void askTake($('#ask-text').value);
 if(hit('#ask-no')){ask.rows=null;render();return}
 if(b=hit('#ask-add'))busyButton(b,async()=>{try{await api(`/items/${ask.id}/play`,{method:'POST',body:JSON.stringify({do:'add',skip:[...ask.left]})});const n=ask.rows.length-ask.left.size;ask.rows=null;ask.done=n?`${n===1?'One more ticks itself':`${fmt(n)} more tick themselves`} from now on.`:'Your guide uses it from now on.';render()}catch(err){askSay(err.message)}});
});
document.addEventListener('change',e=>{const t=e.target;if(t.id==='ask-file'&&t.files[0]){const f=t.files[0];if(/\.zip$/i.test(f.name))return void askTake('',f);f.text().then(x=>askTake(x,f))}else if(t.dataset?.askOne!==undefined)t.checked?ask.left.delete(t.dataset.askOne):ask.left.add(t.dataset.askOne)});
