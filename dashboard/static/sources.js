/* Your Media Dashboard: where details and artwork come from, for each library, in the order you like. Loaded before app.js. */
'use strict';
let sourceList=null,serviceNew=null;
const sourcesDraw=()=>{const b=$('#sources-box');if(b)b.innerHTML=sourcesBox()};
function sourcesBox(){
 const head=`<h3>${mark('list')} Where details and artwork come from</h3>`;
 if(!sourceList){setTimeout(()=>{if(!sourceList)api('/more/sources').then(r=>{sourceList=r;sourcesDraw()}).catch(()=>{})});return head+'<p class="small muted" role="status">Loading…</p>'}
 const kinds=Object.keys(sourceList).filter(k=>names[k]),changed=kinds.some(k=>['details','covers'].some(w=>sourceList[k][w].mine));
 const list=(k,w)=>{const s=sourceList[k][w],rows=[...s.on.map(id=>s.all.find(x=>x.id===id)),...s.all.filter(x=>!s.on.includes(x.id))].filter(Boolean);
  return `<div class="source-list"><b>${w==='details'?'Details from':'Covers from'}</b><ol>${rows.map((x,n)=>{const on=s.on.includes(x.id);return `<li class="${on?'':'off'}"><label><input type="checkbox" data-source-on="${k}:${w}:${x.id}" ${on?'checked':''}> <span>${H(k==='shows'&&w==='details'&&x.id==='wikipedia'?'TVmaze and Wikipedia':x.name)}${x.ready?'':`<small>Needs your key, ${x.id==='igdb'?'further down':'above'}</small>`}</span></label>${on&&s.on.length>1?`<span class="source-move"><button type="button" class="icon-button" data-source-up="${k}:${w}:${x.id}" aria-label="Move ${H(x.name)} up" ${n?'':'disabled'}>↑</button></span>`:''}</li>`}).join('')}</ol></div>`};
 return `${head}<p>The first one that has it wins, and the next fills in what’s missing. You can leave this alone. It changes what you look up from now on, not what’s in your library.</p>${kinds.map(k=>`<details class="source-kind" data-source-kind="${k}" ${state.folds?.['src-'+k]?'open':''}><summary><b>${H(names[k])}</b> <span>${sourceList[k].details.mine||sourceList[k].covers.mine?'Changed':''}</span></summary><div class="source-two">${list(k,'details')}${list(k,'covers')}</div></details>`).join('')}${changed?'<button type="button" class="subtle-link" data-source-normal>Return to normal</button>':''}
 ${serviceBox()}`;
}
// A service of your own, described in a small file. You see where it goes before it's added.
function serviceBox(){
 const n=serviceNew,mine=sourceList.mine||[];
 return `<details class="source-kind" data-source-kind="own" ${state.folds?.['src-own']||n?'open':''}><summary><b>Add a service</b> <span>${mine.length?fmt(mine.length)+' of your own':'For your own libraries'}</span></summary><p>Somebody can describe a website in a small file, so that a library of your own can look things up there. ${ext('https://github.com/TomWhite95/YourMediaDashboard/blob/main/docs/SERVICES.md','How to write one')}</p>
 ${mine.map(s=>`<div class="backup-to"><div><b>${H(s.name)}</b><span>${H(s.about)} · ${H(s.address)}</span></div><button type="button" class="subtle-link danger" data-service-drop="${H(s.id)}">Remove</button></div>`).join('')}
 ${n?`<div class="make-note"><b>Add ${H(n.card.name)}?</b><p>${H(n.card.about)}</p><p>When you look something up there, your dashboard goes to <b>${H(n.card.address)}</b>, with what you typed${n.card.key?' and the key you give it':''}.${n.card.pictures.length?` Pictures come from ${n.card.pictures.map(H).join(', ')}.`:''}</p><p class="small muted">Nobody checked this one. Only add it if you trust where you got it. It can’t see your library or your other keys.</p><div class="make-actions"><button type="button" class="button button-primary" data-service-add>Add it</button><button type="button" class="button button-outline" data-service-no>Cancel</button></div></div>`:'<label class="button button-outline" for="service-file">Choose a file</label><input id="service-file" class="visually-hidden" type="file" accept=".json,application/json">'}</details>`;
}
const sourceSet=async(k,w,ids)=>{try{sourceList=await morePost('sources/set',{kind:k,what:w,names:ids})}catch(x){toast(x.message,true)}sourcesDraw()};
document.addEventListener('toggle',e=>{const k=e.target.dataset?.sourceKind;if(k)(state.folds??={})['src-'+k]=e.target.open},true);
document.addEventListener('change',async e=>{if(e.target.id!=='service-file'||!e.target.files[0])return;const f=e.target.files[0];try{if(f.size>50000)throw Error('That file is too big to be one of these.');const file=await f.text();serviceNew={file,card:await morePost('sources/read',{file})}}catch(x){toast(x.message,true)}sourcesDraw()});
document.addEventListener('change',e=>{const at=e.target.dataset?.sourceOn;if(!at)return;const [k,w,id]=at.split(':'),on=sourceList[k][w].on;sourceSet(k,w,e.target.checked?[...on,id]:on.filter(x=>x!==id))});
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-source-up]');
 if(b){const [k,w,id]=b.dataset.sourceUp.split(':'),on=[...sourceList[k][w].on],n=on.indexOf(id);if(n>0){[on[n-1],on[n]]=[on[n],on[n-1]];sourceSet(k,w,on).then(()=>$(`[data-source-up="${k}:${w}:${id}"]`)?.focus())}}
 else if(e.target.closest?.('[data-service-no]')){serviceNew=null;sourcesDraw()}
 else if(e.target.closest?.('[data-service-add]'))morePost('sources/add',{file:serviceNew.file}).then(r=>{toast(serviceNew.card.name+' added. Choose it when you make or change a library of your own');serviceNew=null;sourceList=r;sourcesDraw()}).catch(x=>toast(x.message,true));
 else if(e.target.closest?.('[data-service-drop]')){const id=e.target.closest('[data-service-drop]').dataset.serviceDrop;if(confirm('Remove this service, and its key?'))morePost('sources/drop',{id}).then(r=>{sourceList=r;sourcesDraw()}).catch(x=>toast(x.message,true))}
 else if(e.target.closest?.('[data-source-normal]'))morePost('sources/normal').then(r=>{sourceList=r;sourcesDraw();toast('Back to normal')}).catch(x=>toast(x.message,true))});
