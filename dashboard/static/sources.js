/* Your Media Dashboard: where details and artwork come from, for each library, in the order you like. Loaded before app.js. */
'use strict';
let sourceList=null;
const sourcesDraw=()=>{const b=$('#sources-box');if(b)b.innerHTML=sourcesBox()};
function sourcesBox(){
 const head=`<h3>${mark('list')} Where details and artwork come from</h3>`;
 if(!sourceList){setTimeout(()=>{if(!sourceList)api('/more/sources').then(r=>{sourceList=r;sourcesDraw()}).catch(()=>{})});return head+'<p class="small muted" role="status">Loading…</p>'}
 const kinds=Object.keys(sourceList).filter(k=>names[k]),changed=kinds.some(k=>['details','covers'].some(w=>sourceList[k][w].mine));
 const list=(k,w)=>{const s=sourceList[k][w],rows=[...s.on.map(id=>s.all.find(x=>x.id===id)),...s.all.filter(x=>!s.on.includes(x.id))].filter(Boolean);
  return `<div class="source-list"><b>${w==='details'?'Details from':'Covers from'}</b><ol>${rows.map((x,n)=>{const on=s.on.includes(x.id);return `<li class="${on?'':'off'}"><label><input type="checkbox" data-source-on="${k}:${w}:${x.id}" ${on?'checked':''}> <span>${H(k==='shows'&&w==='details'&&x.id==='wikipedia'?'TVmaze and Wikipedia':x.name)}${x.ready?'':`<small>Needs your key, ${x.id==='igdb'?'further down':'above'}</small>`}</span></label>${on&&s.on.length>1?`<span class="source-move"><button type="button" class="icon-button" data-source-up="${k}:${w}:${x.id}" aria-label="Move ${H(x.name)} up" ${n?'':'disabled'}>↑</button></span>`:''}</li>`}).join('')}</ol></div>`};
 return `${head}<p>The first one that has it wins, and the next fills in what’s missing. You can leave this alone. It changes what you look up from now on, not what’s in your library.</p>${kinds.map(k=>`<details class="source-kind" data-source-kind="${k}" ${state.folds?.['src-'+k]?'open':''}><summary><b>${H(names[k])}</b> <span>${sourceList[k].details.mine||sourceList[k].covers.mine?'Changed':''}</span></summary><div class="source-two">${list(k,'details')}${list(k,'covers')}</div></details>`).join('')}${changed?'<button type="button" class="subtle-link" data-source-normal>Return to normal</button>':''}`;
}
const sourceSet=async(k,w,ids)=>{try{sourceList=await morePost('sources/set',{kind:k,what:w,names:ids})}catch(x){toast(x.message,true)}sourcesDraw()};
document.addEventListener('toggle',e=>{const k=e.target.dataset?.sourceKind;if(k)(state.folds??={})['src-'+k]=e.target.open},true);
document.addEventListener('change',e=>{const at=e.target.dataset?.sourceOn;if(!at)return;const [k,w,id]=at.split(':'),on=sourceList[k][w].on;sourceSet(k,w,e.target.checked?[...on,id]:on.filter(x=>x!==id))});
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-source-up]');
 if(b){const [k,w,id]=b.dataset.sourceUp.split(':'),on=[...sourceList[k][w].on],n=on.indexOf(id);if(n>0){[on[n-1],on[n]]=[on[n],on[n-1]];sourceSet(k,w,on).then(()=>$(`[data-source-up="${k}:${w}:${id}"]`)?.focus())}}
 else if(e.target.closest?.('[data-source-normal]'))morePost('sources/normal').then(r=>{sourceList=r;sourcesDraw();toast('Back to normal')}).catch(x=>toast(x.message,true))});
