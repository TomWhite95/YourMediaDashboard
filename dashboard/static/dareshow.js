'use strict';
/* Dares on the page around a guide, for playing with the guide open in a browser or on a phone. Your Overlay shows the card over the game itself, so in there this
   only has the line under the strip: the dare you took on, or one that's waiting. */
const Dares=(()=>{
 let at=null,state=null,card=null,hidden='',busy=false,timer=0,due=0,strip=null,lineNow='';const inOverlay=Boolean(window.__GSO_PAD__),got=dares=>{state=dares;due=Date.now()+1000*(dares?.now?.wait||0)};const url=()=>`/api/items/${at.id}/dares`;
 const ask=async body=>{const r=await fetch(url(),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':at.csrf},body:JSON.stringify(body)}),d=await r.json().catch(()=>null);if(!r.ok)throw Error(d?.error||'That didn’t work. Try again.');got(d.dares);return d};
 const key=n=>n?`${n.title}|${n.ask?`ask${n.turn}`:n.taken?'taken':'new'}`:'';
 const place=()=>document.getElementById('dare-place')||(()=>{const x=document.createElement('div'),s=document.createElement('style');s.textContent=DareCard.CSS+'#dare-place{position:fixed;z-index:8;right:22px;bottom:18px;width:min(360px,calc(100vw - 28px))}@media(max-width:640px){#dare-place{right:14px;bottom:calc(14px + env(safe-area-inset-bottom))}}';document.head.append(s);x.id='dare-place';document.body.append(x);return x})();
 function clear(){card?.remove();card=null}
 // The quiet one: what you said yes to, or didn't answer. It's there until it's done or dropped.
 function drawLine(n){
  const k=n?`${n.title}|${n.taken}|${n.swap}`:'';if(k===lineNow)return;lineNow=k;strip?.remove();strip=null;if(!n)return;
  strip=document.createElement('section');strip.id='dare-line';strip.setAttribute('aria-label','Your dare');const p=document.createElement('p'),b=document.createElement('b'),row=document.createElement('div');b.textContent=`${n.taken?'Your dare':'New Dare'}: ${n.title}`;p.append(b,n.text);
  for(const [what,label] of [['yes',n.taken?'Done it':'I’ll do it'],...(n.swap?[['swap','Swap it']]:[]),['no',n.taken?'Drop it':'Not this one']]){const x=document.createElement('button');x.type='button';x.textContent=label;if(what==='yes')x.className='main';x.addEventListener('click',()=>answer(what,x));row.append(x)}
  strip.append(p,row);document.getElementById('strip')?.after(strip);
 }
 // How many are done, next to what the guide says about itself. Pressing it shows them all.
 function count(){
  let b=document.getElementById('dare-count');if(!state?.on||!state.n){b?.remove();return}
  if(!b){b=document.createElement('button');b.type='button';b.id='dare-count';b.setAttribute('aria-haspopup','dialog');b.addEventListener('click',()=>at.tools&&open(at.tools));document.querySelector('#strip .strip-what')?.append(b)}
  const say_=`${state.done} of ${state.n} ${state.n===1?'dare':'dares'} done`;if(b.textContent!==say_)b.textContent=say_;
 }
 // Every one that isn't sealed any more: done, turned down, and the one that's theirs to do.
 function list(now){
  const ul=document.createElement('ul');ul.className='win-list';
  const row=(sign,title,text,says,cls)=>{const li=document.createElement('li'),d=document.createElement('div'),ok=document.createElement('span'),what=document.createElement('span'),b=document.createElement('b'),s=document.createElement('small'),is=document.createElement('span');
   d.className='win-row'+(cls?` ${cls}`:'');ok.className='win-ok';ok.textContent=sign;ok.setAttribute('aria-hidden','true');b.textContent=title;s.textContent=text;what.append(b,...(text?[s]:[]));is.className='win-is'+(says==='Done'?' done':'');is.textContent=says;d.append(ok,what,is);li.append(d);ul.append(li)};
  if(now)row('!',now.title,now.text,now.taken?'Yours to do':'New');for(const x of [...(state.past||[])].reverse())row(x.done?'✓':'–',x.title,x.text,x.done?'Done':'Turned down',x.done?'':'win-gone');
  const shut_=state.left-(now?1:0);if(shut_>0)row('?',`${shut_} still sealed`,'','','win-gone');return ul;
 }
 function draw(){
  const n=state?.on?state.now:null,k=key(n),left=due-Date.now();clearTimeout(timer);if(n&&left>0)timer=setTimeout(draw,Math.min(left+50,60000));
  count();const show=!inOverlay&&n&&left<=0&&(!n.taken||n.ask)&&k!==hidden;drawLine(n&&!show&&(n.taken||left<=0)?n:null);
  if(!show){clear();return}
  if(card?.dataset.k===k)return;if(document.querySelector('.pop')){timer=setTimeout(draw,700);return}   // an achievement goes first
  clear();card=DareCard.make(n,{press:answer,shut(){hidden=k;clear();document.getElementById('guide-frame')?.focus();if(n.ask)draw();else ignore(n)}});card.dataset.k=k;place().append(card);
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)card.animate([{transform:'translateY(calc(100% + 60px))'},{transform:'none'}],{duration:500,easing:'cubic-bezier(.2,.9,.25,1)'});
 }
 // Closing a new one takes it on. Closing the question only puts it off.
 async function ignore(n){if(busy)return;busy=true;try{await ask({do:'press',what:'ignore',title:n.title});if(typeof say==='function')say('It’s yours to do. It waits at the top of your guide')}catch{}busy=false;draw()}
 async function answer(what,b){if(busy)return;busy=true;const all=()=>document.querySelectorAll('#dare-place button,#dare-line button');all().forEach(x=>x.disabled=true);try{const n=state.now;await ask({do:'press',what,title:n.title,as:n.taken?'taken':'new'});if(what==='yes'&&typeof say==='function')say(n.taken?`✓ ${state.done} of ${state.n} dares done`:'Go on then. It asks again after your next objective')}catch(e){if(typeof say==='function')say(e.message,true);all().forEach(x=>x.disabled=false)}busy=false;draw()}
 async function look(){if(!at||busy)return;try{const r=await fetch(url()+'?look=0',{credentials:'same-origin'});if(r.ok&&!busy){got((await r.json()).dares);draw()}}catch{}}
 const again=()=>{try{localStorage.setItem('dares-for',String(at.id))}catch{}location.href='/#guides'};
 // The line in Options, and its window. tools: what the strip lends (row, show, p, shut, shutThen).
 const line=()=>!state?'Small, silly things to do while you play. No points':!state.on?'Switched off':`${state.done} of ${state.n} ${state.n===1?'dare':'dares'} done`;
 function open({show,p,shut}){
  const n=state.on&&(state.now?.taken||due<=Date.now())?state.now:null;
  const press=what=>async()=>{await ask({do:'press',what,title:n.title,as:n.taken?'taken':'new'});hidden='';clear();state.on&&state.now&&what==='swap'?open({show,p,shut}):(shut(),draw())};
  show('Dares',[p(state.on?`${state.done} of ${state.n} done. They turn up as you finish objectives, and never touch your score.`:`They’re switched off. ${state.done} of ${state.n} done so far.`),list(n)],
   state.on?[...(n?n.taken?[['Done it',async()=>{await ask({do:'press',what:'yes',title:n.title});shut();draw()},'main'],...(n.swap?[[n.maybe?'Swap it, free':'Swap it, once',press('swap')]]:[]),['Drop it',press('no')]]:[['I’ll do it',press('yes'),'main'],...(n.swap?[[n.maybe?'Swap it, free':'Swap it, once',press('swap')]]:[]),['Not this one',press('no')]]:[['OK',shut,'main']]),['Change them',again,'link'],['Turn them off',async()=>{await ask({do:'off'});shut();draw()},'link far']]
    :[['Turn them on',async()=>{await ask({do:'on'});shut();draw()},'main'],['Close',shut,'link']]);
 }
 function start(where){at=where;look();setInterval(()=>{if(!document.hidden&&state?.on)look()},15000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)look()})}
 return {start,look,line,has:()=>Boolean(state),open,again};
})();
