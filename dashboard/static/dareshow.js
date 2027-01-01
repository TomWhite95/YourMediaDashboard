'use strict';
/* Dares on the page around a guide, for playing with the guide open in a browser or on a phone. Your Overlay has its own, in the game. */
const Dares=(()=>{
 let at=null,state=null,card=null,hidden='',busy=false,timer=0;const url=()=>`/api/items/${at.id}/dares`;
 const ask=async body=>{const r=await fetch(url(),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':at.csrf},body:JSON.stringify(body)}),d=await r.json().catch(()=>null);if(!r.ok)throw Error(d?.error||'That didn’t work. Try again.');state=d.dares;return d};
 const key=n=>n?`${n.title}|${n.ask?'ask':n.taken?'taken':'new'}`:'';
 const place=()=>document.getElementById('dare-place')||(()=>{const x=document.createElement('div'),s=document.createElement('style');s.textContent=DareCard.CSS+'#dare-place{position:fixed;z-index:8;right:22px;bottom:18px;width:min(400px,calc(100vw - 28px))}@media(max-width:640px){#dare-place{right:14px;bottom:calc(14px + env(safe-area-inset-bottom))}}';document.head.append(s);x.id='dare-place';document.body.append(x);return x})();
 function clear(){card?.remove();card=null}
 function draw(){
  const n=state?.on?state.now:null,k=key(n);if(!n||n.taken&&!n.ask||k===hidden){clear();return}
  if(card?.dataset.k===k)return;if(document.querySelector('.pop')){clearTimeout(timer);timer=setTimeout(draw,700);return}   // an achievement goes first
  clear();card=DareCard.make(n,{press:answer,shut(){hidden=k;clear();document.getElementById('guide-frame')?.focus()}});card.dataset.k=k;place().append(card);
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)card.animate([{transform:'translateY(calc(100% + 60px))'},{transform:'none'}],{duration:500,easing:'cubic-bezier(.2,.9,.25,1)'});
 }
 async function answer(what,b){if(busy)return;busy=true;card?.querySelectorAll('button').forEach(x=>x.disabled=true);try{const n=state.now;await ask({do:'press',what,title:n.title});if(what==='yes'&&typeof say==='function')say(n.ask?`✓ ${state.done} of ${state.n} dares done`:'Go on then. It asks again after your next objective')}catch(e){if(typeof say==='function')say(e.message,true);card?.querySelectorAll('button').forEach(x=>x.disabled=false)}busy=false;draw()}
 async function look(){if(!at||busy)return;try{const r=await fetch(url()+'?look=0',{credentials:'same-origin'});if(r.ok&&!busy){state=(await r.json()).dares;draw()}}catch{}}
 const again=()=>{try{localStorage.setItem('dares-for',String(at.id))}catch{}location.href='/#guides'};
 // The line in Options, and its window. tools: what the strip lends (row, show, p, shut, shutThen).
 const line=()=>!state?'Small, silly things to do while you play. No points':!state.on?'Switched off':`${state.done} of ${state.n} ${state.n===1?'dare':'dares'} done`;
 function open({show,p,shut}){
  const n=state.on?state.now:null,box=document.createElement('div');if(n){const t=document.createElement('b');t.textContent=n.title;t.style.fontSize='18px';box.append(t,p(n.text))}
  const press=what=>async()=>{await ask({do:'press',what,title:n.title});hidden='';clear();state.on&&state.now&&what==='swap'?open({show,p,shut}):(shut(),draw())};
  show('Dares',[p(state.on?`${state.done} of ${state.n} done${state.left-(n?1:0)>0?`, and ${state.left-(n?1:0)} still sealed`:''}. They turn up as you finish objectives. They never touch your score.`:`They’re switched off. ${state.done} of ${state.n} done so far.`),...(n?[box]:[])],
   state.on?[...(n?n.taken?[['Done it',async()=>{await ask({do:'press',what:'yes',title:n.title});shut();draw()},'main'],['Drop it',press('no')]]:[['I’ll do it',press('yes'),'main'],...(n.swap?[[n.maybe?'Swap it, free':'Swap it, once',press('swap')]]:[]),['Not this one',press('no')]]:[['OK',shut,'main']]),['Change them',again,'link'],['Turn them off',async()=>{await ask({do:'off'});clear();shut()},'link far']]
    :[['Turn them on',async()=>{await ask({do:'on'});shut();draw()},'main'],['Close',shut,'link']]);
 }
 function start(where){at=where;look();setInterval(()=>{if(!document.hidden&&state?.on)look()},15000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)look()})}
 return {start,look,line,has:()=>Boolean(state),open,again};
})();
