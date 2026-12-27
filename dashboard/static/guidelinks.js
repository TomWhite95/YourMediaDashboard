/* Links out of a guide. Guides can't reach the web, so a link asks this page, which shows the full address first.
   Also says when a guide tried to load something from another website. */
'use strict';
(()=>{
 document.getElementById('guide-look')?.addEventListener('click',()=>document.querySelector('iframe').contentWindow.postMessage({kind:'your-media-dashboard-look-open-v1'},'*'));
 const frame=document.querySelector('iframe'),head=document.querySelector('header');let open=false;const blocked=new Set();
 const box=document.createElement('dialog');box.setAttribute('aria-label','Open a website');
 box.style.cssText='width:min(480px,calc(100vw - 32px));box-sizing:border-box;border:0;border-radius:16px;padding:22px;background:light-dark(#fdf7ed,#28261f);color:light-dark(#243a2d,#ece7da);font:15px/1.5 system-ui,sans-serif;box-shadow:0 20px 70px #0008';
 box.innerHTML='<b style="font-size:18px">Open this website?</b><p style="margin:8px 0">This link comes from the guide. It opens in a new tab.</p><p id="guide-link" style="margin:0 0 16px;padding:10px 12px;border-radius:10px;background:light-dark(#eef1e5,#35332a);overflow-wrap:anywhere;max-height:140px;overflow:auto;font-size:13px"></p><div style="display:flex;gap:10px;justify-content:flex-end"><button type="button" data-no>Cancel</button><button type="button" data-yes>Open</button></div>';
 for(const b of box.querySelectorAll('button'))b.style.cssText='min-height:40px;padding:0 18px;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px;background:light-dark(#fff,#323026);color:light-dark(#2e4a39,#dbe6de);font:600 14px system-ui,sans-serif;cursor:pointer';
 const yes=box.querySelector('[data-yes]');yes.style.background=yes.style.borderColor='#3f6650';yes.style.color='#fff';
 let url='';box.querySelector('[data-no]').onclick=()=>box.close();yes.onclick=()=>{window.open(url,'_blank','noopener,noreferrer');box.close()};
 box.addEventListener('close',()=>{open=false;frame.focus()});document.body.append(box);
 window.addEventListener('message',e=>{
  if(e.source!==frame.contentWindow||!e.data)return;
  if(e.data.kind==='your-media-dashboard-guide-link-v1'){
   let u;try{u=new URL(String(e.data.url).slice(0,4000))}catch{return}
   if(open||!/^https?:$/.test(u.protocol))return;
   open=true;url=u.href;box.querySelector('#guide-link').textContent=url;box.showModal();box.querySelector('[data-no]').focus();
  }
  if(e.data.kind==='your-media-dashboard-guide-blocked-v1'){
   let host;try{host=new URL(String(e.data.url)).host}catch{return}
   if(!host||host===location.host||blocked.has(host)||blocked.size>4)return;blocked.add(host);
   let note=document.getElementById('guide-blocked');if(!note){note=document.createElement('small');note.id='guide-blocked';head.after(note);note.style.cssText='display:block;padding:0 24px 4px;color:#f2d9a6'}
   note.textContent=`Blocked: this guide tried to load something from ${[...blocked].join(', ')}. Guides can’t contact other websites.`;
  }
 });
})();
