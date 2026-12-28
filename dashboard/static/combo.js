'use strict';
// A text box with a list to choose from. Its arrow always opens the whole list, also when something is typed already. (The browser's
// own kind only shows what matches the text, so its arrow did nothing once a game was filled in.) You can still type anything.
// combo(attributes, value, [[heading, [names]], …]) makes the box. Choosing counts as typing: the page hears input and change.
const comboLists=new Map();let comboAt=0;
function combo(id,attributes,value,groups){
 groups=groups.filter(([,names])=>names.length);const box=`<input id="${id}" ${attributes} value="${H(value)}" autocomplete="off"`;
 if(!groups.length)return box+'>';
 comboLists.set(id,groups);
 return `<div class="combo">${box} role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-list"><button type="button" class="combo-open" tabindex="-1" aria-label="Show the list"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 9l7 7 7-7"/></svg></button><ul id="${id}-list" class="combo-list" role="listbox" aria-label="Choose one" hidden></ul></div>`;
}
const comboOf=e=>e.target.closest?.('.combo'),comboParts=c=>({input:c.querySelector('input'),list:c.querySelector('.combo-list')});
function comboShow(c,all){
 const {input,list}=comboParts(c),q=input.value.trim().toLowerCase(),rows=[];let n=0;
 for(const [heading,names] of comboLists.get(input.id)||[]){
  const hits=all||!q?names:names.filter(x=>x.toLowerCase().includes(q)).sort((a,b)=>b.toLowerCase().startsWith(q)-a.toLowerCase().startsWith(q));
  if(!hits.length||!all&&hits.length===1&&hits[0].toLowerCase()===q)continue;
  if((comboLists.get(input.id)||[]).length>1)rows.push(`<li class="combo-head" role="presentation">${H(heading)}</li>`);
  for(const x of hits.slice(0,all||!q?1000:60))rows.push(`<li role="option" id="${input.id}-o${n++}" aria-selected="${x.toLowerCase()===q}">${H(x)}</li>`);
 }
 list.innerHTML=rows.join('');list.hidden=!n;input.setAttribute('aria-expanded',String(Boolean(n)));comboAt=-1;input.removeAttribute('aria-activedescendant');
 if(all&&n)list.querySelector('[aria-selected=true]')?.scrollIntoView({block:'nearest'});
}
function comboHide(c){const {input,list}=comboParts(c);list.hidden=true;input.setAttribute('aria-expanded','false');input.removeAttribute('aria-activedescendant')}
function comboTake(c,row){
 const {input}=comboParts(c);input.value=row.textContent;comboHide(c);
 input.dispatchEvent(new Event('input',{bubbles:true}));if(input.isConnected)comboHide(c);input.dispatchEvent(new Event('change',{bubbles:true}));
}
document.addEventListener('mousedown',e=>{ // the text box keeps the focus while you use the list
 const c=comboOf(e);document.querySelectorAll('.combo').forEach(x=>{if(x!==c&&!comboParts(x).list.hidden)comboHide(x)});if(!c||e.target===comboParts(c).input)return;
 if(e.target.closest('.combo-open')||e.target.closest('[role=option]'))e.preventDefault();
});
document.addEventListener('click',e=>{
 const c=comboOf(e);if(!c)return;const {input,list}=comboParts(c),row=e.target.closest('[role=option]');
 if(row)return comboTake(c,row);
 if(e.target.closest('.combo-open')){if(list.hidden){input.focus();comboShow(c,true)}else comboHide(c)}
});
document.addEventListener('input',e=>{const c=e.isTrusted&&comboOf(e);if(c)comboShow(c,false)});
document.addEventListener('focusout',e=>{const c=comboOf(e);if(c&&!c.contains(e.relatedTarget))comboHide(c)});
document.addEventListener('keydown',e=>{
 const c=comboOf(e);if(!c||e.isComposing)return;const {input,list}=comboParts(c),open=!list.hidden,rows=[...list.querySelectorAll('[role=option]')];
 if(e.key==='Escape'&&open){e.stopPropagation();e.preventDefault();return comboHide(c)}
 if(e.key==='Enter'&&open&&comboAt>=0){e.stopPropagation();e.preventDefault();return comboTake(c,rows[comboAt])}
 if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;e.preventDefault();
 if(!open){comboShow(c,true);const now=[...list.querySelectorAll('[role=option]')];comboAt=now.findIndex(x=>x.getAttribute('aria-selected')==='true');if(comboAt<0)comboAt=e.key==='ArrowDown'?0:now.length-1;return mark(now)}
 comboAt=(comboAt+(e.key==='ArrowDown'?1:-1)+rows.length)%rows.length;mark(rows);
 function mark(all){all.forEach((x,i)=>x.classList.toggle('on',i===comboAt));const x=all[comboAt];if(x){input.setAttribute('aria-activedescendant',x.id);x.scrollIntoView({block:'nearest'})}}
},true);
