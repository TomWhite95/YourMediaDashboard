/* Your Media Dashboard: the Back button. Back closes whatever covers the page, and only then goes to the page before.
   Every window that opens is one step in the browser's history, and closing it another way takes that step out again.
   So the browser's own Back works: a button, a key or a swipe. The dashboard uses it, and so does the page around a guide. */
'use strict';
const steps=(()=>{
 const $$=s=>document.querySelector(s),dialogs=[],places=new Map();let dropping=0,after=null,under='',seen='',at=0,moving=false,busy=false;
 const views={mine:id=>viewItem(id),friend:id=>openFriendItem(id)},view=w=>{const [who,id]=w.split(':');views[who](+id)};
 const kept=()=>history.state?.cover||0,open=()=>{const r=$$('#modal-root');return !!r&&!r.classList.contains('hidden')},live=()=>dialogs.filter(d=>d.isConnected&&d.open),menu=()=>!!$$('#sidebar.open');
 // What covers the page, from the bottom up: the menu on a phone, the entry that a window was opened from, the window, and small windows on top.
 const covers=()=>[...menu()?['menu']:[],...open()?[...under?['under']:[],'window']:[],...live()];
 // An entry stays "underneath" while something that was opened from it is showing, such as Edit.
 function look(){const id=open()?$$('#modal-root [data-seen]')?.dataset.seen||'':'';if(!open()||id)under='';else if(seen)under=seen;seen=id}
 function sync(){
  look();if(dropping||busy)return;const want=covers().length,have=kept();
  if(want<have){dropping=setTimeout(landed,700);history.go(want-have)}   // closed another way, so its step goes too
  else for(let n=have+1;n<=want;n++)history.pushState({...history.state,cover:n},'')
 }
 function landed(){clearTimeout(dropping);dropping=0;const next=after;after=null;next?.();sync()}
 const fresh=()=>Date.now()+Math.random(),soon=()=>queueMicrotask(sync);
 // Closes what's on top, the way its own ✕ or Esc does. So a form with something typed in it asks first.
 async function shut(){
  const top=covers().pop();if(!top)return;
  if(top==='menu')$$('#sidebar').classList.remove('open');
  else if(top!=='window'){if(top.dispatchEvent(new Event('cancel',{cancelable:true})))top.close()}
  else{const back=under,typed=$$('#entry-form')?.dataset.touched;if(back&&!typed){view(back);if(open())return}await leaveModal();if(back&&typed&&!open())view(back)}
 }
 // A page: a step of its own when it's another page, and the same step when only something on it changed. A window's step is used up by the page it led to.
 function to(hash,page){
  if(dropping){const was=after;after=()=>{was?.();to(hash,page)};return}
  if(!page||moving){history.replaceState(history.state,'',hash);return}
  places.set(at,scrollY);at=fresh();history[kept()?'replaceState':'pushState']({at},'',hash)
 }
 addEventListener('popstate',()=>{
  if(dropping){landed();return}
  look();const now=history.state?.at||0,want=covers().length,app=$$('#app');
  if(want>kept()){
   if(now!==at)history.pushState({at},'',here);   // a browser can skip steps nobody touched the page in. Nothing that's open may be lost by that
   busy=true;const done=()=>{busy=false;sync()};const wait=shut();if(live().length)done();wait.then(done,done);return
  }
  if(app&&!app.classList.contains('hidden')&&(now!==at||location.hash!==here)){
   const place=location.hash?fromHash(location.hash):['home',''];places.set(at,scrollY);at=now||fresh();if(!now)history.replaceState({...history.state,at},'');here=location.hash;
   if(place){moving=true;try{navigate(...place)}finally{moving=false}scrollTo({top:places.get(at)||0,behavior:'instant'})}
  }
  sync()
 });
 let here=location.hash;const note=name=>{const real=history[name];history[name]=function(...a){real.apply(history,a);here=location.hash}};note('pushState');note('replaceState');
 at=history.state?.at||fresh();if(!history.state?.at)history.replaceState({...history.state,at},'');
 if(typeof HTMLDialogElement!=='undefined'){const real=HTMLDialogElement.prototype.showModal;HTMLDialogElement.prototype.showModal=function(){real.call(this);if(!dialogs.includes(this)){dialogs.push(this);this.addEventListener('close',soon)}soon()}}
 const watch=()=>{
  for(const [s,o] of [['#modal-root',{attributes:true,attributeFilter:['class'],childList:true}],['#sidebar',{attributes:true,attributeFilter:['class']}]])if($$(s))new MutationObserver(sync).observe($$(s),o);
  if($$('#app')){history.scrollRestoration='manual';addEventListener('pagehide',()=>{history.scrollRestoration='auto'});addEventListener('pageshow',()=>{history.scrollRestoration='manual'})}
  sync()
 };
 document.readyState==='loading'?document.addEventListener('DOMContentLoaded',watch):watch();
 return {to,moving:()=>moving};
})();
