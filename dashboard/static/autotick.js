/* Marks what ticks itself in a guide. The dashboard's page (which has the frame) says which IDs those are, and the guide in the frame
   gets a small label on each. The guide itself doesn't have to know: it only needs its IDs in data-tick, data-ach or any other
   data attribute, or as the id of the row, with or without a short beginning such as i- or a: */
(()=>{
 'use strict';
 const KIND='your-media-dashboard-auto-v1',frame=document.getElementById('guide-frame');
 if(frame){
  const parts={};let last='';
  const send=()=>frame.contentWindow?.postMessage({kind:KIND,parts},'*');
  window.AutoTick={set(from,ids,on){parts[from]={ids:[...ids],on:Boolean(on)};const now=JSON.stringify(parts);if(now!==last){last=now;send()}}};
  frame.addEventListener('load',send);return;
 }
 if(parent===window)return;
 // Art: the strip above the guide has one place for it, so the guide's own button isn't needed twice. It still opens the guide's own window.
 const opener=()=>document.querySelector('[data-art-open]');let hosted=false;
 addEventListener('message',e=>{
  if(e.source!==parent)return;
  if(e.data?.kind==='your-media-dashboard-art-host-v1'){const has=Boolean(opener());if(has&&!hosted){hosted=true;const s=document.createElement('style');s.textContent='[data-art-open]:not(:is(dialog,[role=dialog],[id*="set" i],[class*="set" i]) *){display:none!important}';document.head.append(s)}parent.postMessage({kind:'your-media-dashboard-has-art-v1',has},'*')}
  if(e.data?.kind==='your-media-dashboard-open-art-v1')opener()?.click();
 });
 let marks=new Map(),soon=0;
 const known=v=>v&&v.length<150?marks.has(v)?v:marks.has(v=v.replace(/^[a-z]{1,8}[-:_]/i,''))?v:'':'';
 function idOf(e){
  if(e.dataset.tick)return known(e.dataset.tick);
  if(/^(BUTTON|A|SPAN|SMALL)$/.test(e.tagName)&&!/^(checkbox|switch|radio)$/.test(e.getAttribute('role')||'')&&!e.hasAttribute('aria-pressed')&&!e.hasAttribute('aria-checked'))return '';   // chips and links to it say enough already
  for(const a of e.attributes)if((a.name.startsWith('data-')&&a.name!=='data-for'||a.name==='id'||a.name==='value'&&e.type==='checkbox')){const id=known(a.value);if(id)return id}
  return '';
 }
 const words=e=>[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.data).join('').trim();
 const TITLE='h1,h2,h3,h4,h5,h6,b,strong,[class*="title" i],[class*="name" i],[class*="ttl" i]';
 // The words of the row this control belongs to, without taking in another row.
 function place(e){
  let row=e;const others=r=>r.querySelectorAll('[data-tick],input[type=checkbox],[role=checkbox]').length>1;
  for(let i=0;i<4&&!/[\p{L}\p{N}]{2}/u.test(row.textContent.replace(/✓|⟳.*$/g,''));i++){const up=row.parentElement;if(!up||up===document.body||others(up))break;row=up}
  if(/^(INPUT|SELECT|IMG)$/.test(row.tagName))return null;
  const ok=x=>{const b=x.closest('button,a');return x.getClientRects().length&&/\p{L}{2}/u.test(x.textContent)&&!x.closest('.md-auto,svg,[aria-hidden=true]')&&(!b||b===row||b===e||b.contains(row)||b.offsetWidth>row.offsetWidth*.5)};
  return [...row.querySelectorAll(TITLE)].find(ok)||[...row.querySelectorAll('*')].find(x=>ok(x)&&/[\p{L}]{2}/u.test(words(x))&&!/^(SELECT|OPTION|TEXTAREA|STYLE|SCRIPT)$/.test(x.tagName))||(words(row)?row:null);
 }
 function draw(){
  soon=0;const used=new Set();
  for(const e of document.body.querySelectorAll('*')){
   if(!e.attributes.length)continue;const id=idOf(e);if(!id||!e.getClientRects().length&&!e.closest('label')?.getClientRects().length)continue;
   const old=e.mdAuto;let s=old?.isConnected&&old.dataset.for===id?old:null;
   if(!s){const at=place(e);if(!at)continue;s=at.querySelector(':scope > .md-auto')||at.appendChild(document.createElement('span'));if(!s.className){s.className='md-auto';s.dataset.for=id}e.mdAuto=s}
   const m=marks.get(id),text=m.on?'⟳ Ticks itself':'⟳ Can tick itself',why=m.from==='save'?(m.on?'From your save':'Once you turn it on, at the top'):(m.on?`From ${m.from}`:`Once ${m.from} is connected`);
   if(s.textContent!==text)s.textContent=text;if(s.title!==why)s.title=why;used.add(s);
  }
  for(const s of document.querySelectorAll('.md-auto'))if(!used.has(s)&&!marks.has(s.dataset.for))s.remove();
 }
 const later=()=>{if(!soon)soon=setTimeout(draw,120)};
 addEventListener('message',e=>{
  if(e.source!==parent||e.data?.kind!==KIND||typeof e.data.parts!=='object'||!e.data.parts)return;
  marks=new Map();for(const [from,p] of Object.entries(e.data.parts))for(const id of p.ids||[])if(!marks.has(id)||p.on)marks.set(String(id),{from,on:p.on===true});
  if(!document.getElementById('md-auto-look')){
   const l=document.createElement('style');l.id='md-auto-look';l.textContent='.md-auto{display:inline-block;margin-left:.6em;padding:.12em .6em;border:1px solid currentColor;border-radius:99px;font:600 11px/1.5 system-ui,sans-serif;letter-spacing:0;text-transform:none;white-space:nowrap;vertical-align:middle;opacity:.8;text-decoration:none}';document.head.append(l);
   new MutationObserver(later).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['class','hidden','open']});
  }
  draw();
 });
})();
