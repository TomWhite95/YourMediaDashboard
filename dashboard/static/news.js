/* Your Media Dashboard: a word on the home page when there is a new version, and what changed once it is installed. */
'use strict';
const news={update:null,changes:null};
const versionParts=v=>String(v||'').split('.').map(n=>parseInt(n,10)||0),laterThan=(a,b)=>{const x=versionParts(a),y=versionParts(b);for(let n=0;n<3;n++)if((x[n]||0)!==(y[n]||0))return (x[n]||0)>(y[n]||0);return false};
const putOff=()=>{try{return localStorage.getItem('update-later')||''}catch{return ''}};
// Asked at most every six hours by the PC itself; see updates.py. Nothing is asked when the tick in Settings is off.
async function watchNews(){
 try{news.changes=await api('/changes')}catch{}
 if(state.profile.tell_updates!==false)try{news.update=await api('/update')}catch{}
 newsShow();
}
const newsShow=()=>{const el=$('#news-banner');if(el)el.innerHTML=newsBanner()};
const freshChanges=()=>(news.changes?.changes||[]).filter(c=>laterThan(c.version,news.changes.since)&&!laterThan(c.version,news.changes.version));
function newsBanner(){
 const u=news.update,n=freshChanges();
 if(n.length)return `<div class="sample-banner news-banner" role="status"><div><b>You’re on version ${H(news.changes.version)} (beta) now</b><span>${H(n[0].title)}</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-news-open>See what’s new</button><button type="button" class="subtle-link" data-news-seen>Close</button></div></div>`;
 if(u?.newer&&u.ready&&state.profile.tell_updates!==false&&putOff()!==u.latest)return `<div class="sample-banner news-banner" role="status"><div><b>Version ${H(u.latest)} (beta) is out</b><span>You have ${H(u.version)}. Your collection and every choice stay.</span></div><div class="sample-actions">${u.can&&u.here?'<button type="button" class="button button-primary" data-control="update">Update now</button>':u.can?'<span class="small muted">Update it on the PC it’s installed on.</span>':''}${ext(u.page,'What’s new')}<button type="button" class="subtle-link" data-news-later="${H(u.latest)}">Later</button></div></div>`;
 return '';
}
function newsDialog(all=false){
 const list=all?news.changes?.changes||[]:freshChanges();
 openModal(`<div class="modal news-modal" role="dialog" aria-modal="true" aria-label="What’s new">${modalTop('YOUR MEDIA DASHBOARD','What’s new')}${list.map(c=>`<section><h3>${H(c.version)}${c.beta?' (beta)':''} · ${H(c.title)}</h3><p class="small muted">${H(labelDate(c.date))}</p>${c.parts.map(p=>`<h4>${H(p.name)}</h4><ul>${p.points.map(x=>`<li>${H(x)}</li>`).join('')}</ul>`).join('')}</section>`).join('')||'<p>Nothing new since last time.</p>'}<div class="modal-footer"><div>${all?'':'<button type="button" class="subtle-link" data-news-all>Older versions</button>'}</div><div class="right-actions"><button type="button" class="button button-primary" data-close="1">Close</button></div></div></div>`);
}
async function newsSeen(){if(!news.changes)return;news.changes.since=news.changes.version;newsShow();try{await api('/changes',{method:'POST',body:'{}'})}catch{}}
document.addEventListener('click',async e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(hit('[data-news-open]')){newsDialog();newsSeen()}
 else if(hit('[data-news-seen]'))newsSeen();
 else if(hit('[data-news-all]')){if(!news.changes)try{news.changes=await api('/changes')}catch(x){return toast(x.message,true)}newsDialog(true)}
 else if(b=hit('[data-news-later]')){try{localStorage.setItem('update-later',b.dataset.newsLater)}catch{}newsShow()}
});
document.addEventListener('change',async e=>{if(e.target.id!=='tell-updates')return;const on=e.target.checked;try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({tell_updates:on})}));if(on)watchNews();toast(on?'You’ll hear about new versions on your home page':'No more messages about new versions')}catch(x){e.target.checked=!on;toast(x.message,true)}});
