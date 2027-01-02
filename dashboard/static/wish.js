/* Your Media Dashboard: the Wishlist tab in Games and Your Wishlist, kept the same. Loaded before app.js; everything runs once app.js has started. */
'use strict';
let wish=null,wishAsk=[];
async function loadWish(){if(!names.games||!state.profile.ports?.gamevault)return;try{const was=JSON.stringify(wish);wish=await api('/more/wish');if(was!==JSON.stringify(wish)&&state.page==='games')renderResults()}catch{}}
const wishing=()=>state.page==='games'&&(state.libTab==='wishlist'||state.filter!=='all'&&statusBase(state.filter)==='Wishlist');
// What it costs now and how good a deal that is, as Your Wishlist works it out.
function wishLine(i){const w=i.type==='games'&&wish?.games?.[i.id];return w?.price?`<small class="wish-line"><b>${H(w.price)}</b>${w.cut?` <s>${H(w.was)}</s> −${w.cut}%`:''}${w.deal&&w.score!==null?` · ${H(w.deal)}`:''}</small>`:''}
const wishLink=()=>wish?.port&&['127.0.0.1','localhost'].includes(location.hostname)?`<a class="button button-outline" href="http://${location.hostname}:${wish.port}/">Open Your Wishlist</a>`:'';
function wishBar(){
 if(!wishing()||!wish?.can)return '';
 if(wish.on)return wishAsk.length?`<div class="make-note wish-bar"><b>Only here, or in both?</b><ul class="was-list">${wishAsk.map((a,n)=>`<li class="was-you"><div><b>${H(a.title)}</b><span>${a.side==='wish'?'You deleted it here. It’s still in Your Wishlist.':'It’s gone from Your Wishlist. It’s still here.'}</span></div><div class="make-actions"><button type="button" class="button button-outline" data-wish-answer="${n}" data-both="1">Delete it in both</button><button type="button" class="button button-outline" data-wish-answer="${n}">Keep it ${a.side==='wish'?'there':'here'}</button></div></li>`).join('')}</ul></div>`:`<p class="small muted wish-bar">The same list as Your Wishlist${wish.there?'':', which isn’t running right now. It catches up later'}. <button type="button" class="subtle-link" data-wish-look>Look now</button> <button type="button" class="subtle-link" data-wish-off>Stop</button></p>`;
 return wish.off?`<p class="small muted wish-bar">Your Wishlist keeps its own list. <button type="button" class="subtle-link" data-wish-plan>Make them the same</button></p>`:`<div class="make-note wish-bar"><b>You have Your Wishlist too</b><p>Make this tab and Your Wishlist the same list. You see what would change first.</p><div class="make-actions"><button type="button" class="button button-primary" data-wish-plan>Have a look</button><button type="button" class="button button-outline" data-wish-off>No thanks</button></div></div>`;
}
const wishNames=(list,none)=>list.length?`<p>${list.slice(0,12).map(H).join(', ')}${list.length>12?` and ${fmt(list.length-12)} more`:''}</p>`:`<p class="small muted">${none}</p>`;
async function wishPlan(){
 const p=await api('/more/wish/plan');
 openModal(`<div class="modal type-modal" role="dialog" aria-modal="true" aria-labelledby="wish-t"><div class="modal-head"><h2 id="wish-t">Make them the same</h2><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><b>Added here (${fmt(p.here.length)})</b>${wishNames(p.here,'Nothing.')}<b>Added to Your Wishlist (${fmt(p.there.length)})</b>${wishNames(p.there,'Nothing.')}<p class="small muted">${p.same?`${entries(p.same)} on both already. `:''}Nothing is deleted. From then on, a game you add in one shows up in the other. When you change its status here, such as to Backlog, you’ve got it, so it leaves Your Wishlist too. DLC and packages stay there.</p><div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Cancel</button><button type="button" class="button button-primary" data-wish-on>Make them the same</button></div></div>`);
}
const wishTook=async(r,again)=>{wishAsk=r.ask||wishAsk;wish={...wish,...r};if(again)takeItems(await api('/items'));render()};
document.addEventListener('click',e=>{const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-wish-plan]'))busyButton(b,wishPlan);
 else if(b=hit('[data-wish-on]'))busyButton(b,async()=>{b.textContent='One moment…';const r=await morePost('wish/on');closeModal();await wishTook(r,true);toast('One list from now on')});
 else if(b=hit('[data-wish-off]'))busyButton(b,async()=>wishTook(await morePost('wish/off')));
 else if(b=hit('[data-wish-look]'))busyButton(b,async()=>{await wishTook(await morePost('wish/look'),true);toast(wish.there?'Up to date':'Your Wishlist isn’t running',!wish.there)});
 else if(b=hit('[data-wish-answer]'))busyButton(b,async()=>{const a=wishAsk[+b.dataset.wishAnswer];await wishTook(await morePost('wish/answer',{side:a.side,wish:a.wish,both:Boolean(b.dataset.both)}),true)});
});
let wishAt=0;
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&wish?.on&&Date.now()-wishAt>60000){wishAt=Date.now();morePost('wish/look').then(r=>{if(r.changed||r.ask?.length)wishTook(r,true);else wish={...wish,...r}}).catch(()=>{})}});
