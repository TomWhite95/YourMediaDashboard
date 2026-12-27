/* Artwork for guides: SteamGridDB for games, TVmaze or TMDB for shows. Used by the guide viewer and by the dashboard.
   The key stays on this PC: a guide only asks for the search window and is handed the finished pictures. */
'use strict';
const GuideArt=(()=>{
 const NAMES={steamgriddb:'SteamGridDB',tvmaze:'TVmaze',tmdb:'TMDB'};
 let kind='games',source='steamgriddb';   // what the search is for, and where it looks
 const use=async type=>{kind=type==='shows'?'shows':'games';source='steamgriddb';if(kind==='games')return [];const r=await get('status?type=shows&shape=hero');source=r.source;return r.sources.filter(s=>s.configured).map(s=>s.id)};
 async function get(path){
  const r=await fetch('/api/art/'+path,{credentials:'same-origin'}),d=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(d.error||'The artwork could not be reached.');return d;
 }
 const find=name=>get('search?'+new URLSearchParams({type:kind,source,q:name})).then(r=>r.found);
 const pictures=(id,shape,page=0)=>get('images?'+new URLSearchParams({type:kind,source,shape,id,page}));
 const plain=s=>String(s).replace(/[™®©’']/g,'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/&/g,' and ').match(/[a-z0-9]+/g)?.filter(w=>w!=='the').join(' ')||'';
 const canvas=(w,h)=>Object.assign(document.createElement('canvas'),{width:Math.max(1,Math.round(w)),height:Math.max(1,Math.round(h))});
 async function load(url){
  const r=await fetch(url.startsWith('/static/')?url:'/api/art/file?'+new URLSearchParams({type:kind,source,url}),{credentials:'same-origin'});
  if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'That picture could not be downloaded.');
  const src=URL.createObjectURL(await r.blob());
  try{const image=new Image();image.src=src;await image.decode();return image}finally{setTimeout(()=>URL.revokeObjectURL(src),0)}
 }
 // Guides keep the whole wallpaper, up to 2560 across, so it can still be moved and zoomed. A logo is cut to its edges at up to 880 x 340.
 async function wallpaper(url){
  const i=await load(url),k=Math.min(1,2560/Math.max(i.naturalWidth,i.naturalHeight)),c=canvas(i.naturalWidth*k,i.naturalHeight*k),g=c.getContext('2d');
  g.imageSmoothingQuality='high';g.fillStyle='#0b0b0d';g.fillRect(0,0,c.width,c.height);g.drawImage(i,0,0,c.width,c.height);
  let q=.86,out;do out=c.toDataURL('image/jpeg',q);while(out.length>3.4e6&&(q-=.12)>.4);return out;
 }
 async function logo(url){
  const i=await load(url),k=Math.min(1,2000/Math.max(i.naturalWidth,i.naturalHeight)),c=canvas(i.naturalWidth*k,i.naturalHeight*k),g=c.getContext('2d',{willReadFrequently:true});
  g.imageSmoothingQuality='high';g.drawImage(i,0,0,c.width,c.height);
  const d=g.getImageData(0,0,c.width,c.height).data;let x0=c.width,y0=c.height,x1=-1,y1=-1;
  for(let y=0,p=3;y<c.height;y++)for(let x=0;x<c.width;x++,p+=4)if(d[p]>12){if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y}
  if(x1<0)throw Error('That logo is empty.');
  const w=x1-x0+1,h=y1-y0+1,s=Math.min(880/w,340/h),o=canvas(w*s,h*s),t=o.getContext('2d');
  t.imageSmoothingQuality='high';t.drawImage(c,x0,y0,w,h,0,0,o.width,o.height);return o.toDataURL('image/png');
 }
 async function save(id,csrf,art){
  const r=await fetch(`/api/items/${id}/guide-art`,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'X-Found-Art':Object.keys(art).join(',')},body:JSON.stringify({art:{...art,savedAt:new Date().toISOString()}})});
  if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'The artwork was not saved.');
 }
 // Adds the top wallpaper and logo to a guide that has none, but only when the name is an exact match.
 async function auto({id,name,csrf,type,maze,wall}){
  await use(type);if(maze)source='tvmaze';
  const game=maze?{id:maze}:(await find(name)).find(g=>plain(g.name)===plain(name));if(!game)return false;
  const [walls,logos]=await Promise.all(['hero','logo'].map(s=>pictures(game.id,s).then(r=>r.images,()=>[]))),art={};
  if(wall)try{art.wall=await wallpaper(wall)}catch{}
  if(!art.wall&&walls[0])try{art.wall=await wallpaper(walls[0].url)}catch(e){if(type!=='shows')throw e}
  if(logos[0])try{art.logo=await logo(logos[0].url)}catch{}
  if(!art.wall&&!art.logo)return false;
  await save(id,csrf,art);return true;
 }
 const CSS=`.ga{width:min(860px,calc(100vw - 24px));max-height:calc(100dvh - 24px);padding:0;border:0;border-radius:18px;background:light-dark(#fdf7ed,#28261f);color:light-dark(#243a2d,#ece7da);font:14px/1.5 system-ui,sans-serif;box-shadow:0 20px 70px #0008}
.ga::backdrop{background:#101a14b0}.ga [hidden]{display:none!important}.ga-in{padding:20px;display:grid;gap:14px}.ga-top{display:flex;justify-content:space-between;align-items:center;gap:12px}.ga h2{margin:0;font-size:20px}.ga h3{margin:0 0 7px;font-size:13px}
.ga button{min-height:40px;padding:0 16px;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px;background:light-dark(#fff,#323026);color:light-dark(#2e4a39,#dbe6de);font:600 13px system-ui,sans-serif;cursor:pointer}.ga button.main{background:#3f6650;border-color:#3f6650;color:#fff}.ga button:disabled{opacity:.5;cursor:default}
.ga button:focus-visible,.ga input:focus-visible{outline:3px solid #7fa58d;outline-offset:1px}
.ga-row{display:flex;gap:8px}.ga-row input{flex:1;min-width:0;padding:0 13px;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px;font:14px system-ui,sans-serif;background:light-dark(#fff,#323026);color:inherit;min-height:40px}
.ga-games{display:flex;gap:6px;overflow-x:auto;padding-bottom:4px}.ga-games:empty{display:none}.ga-games button{flex:none;min-height:32px;border-radius:30px;font-size:12px}.ga-games .on{background:#3f6650;color:#fff}
.ga-view{position:relative;aspect-ratio:10/3;border-radius:14px;overflow:hidden;background:linear-gradient(110deg,#171012,#4b342c)}.ga-view img{position:absolute;display:block}.ga-view .w{inset:0;width:100%;height:100%;object-fit:cover}.ga-view .s{position:absolute;inset:0;background:linear-gradient(90deg,#000c,#0008 32%,#0000 66%)}.ga-view .l{left:4%;top:21%;width:44%;height:57%;object-fit:contain;object-position:left center}
.ga-list{display:grid;gap:8px;max-height:188px;overflow-y:auto;padding:3px}.ga-walls{grid-template-columns:repeat(auto-fill,minmax(180px,1fr))}.ga-logos{grid-template-columns:repeat(auto-fill,minmax(120px,1fr))}
.ga-list button{padding:0;min-height:0;overflow:hidden;aspect-ratio:10/3;background:#26332b;border:0}.ga-logos button{aspect-ratio:2/1;padding:8px}.ga-list img{width:100%;height:100%;object-fit:cover;display:block}.ga-logos img{object-fit:contain}.ga-list .on{outline:3px solid #3f6650;outline-offset:0}
.ga-note{margin:0;font-size:12.5px;color:light-dark(#5f7264,#b3b8aa)}.ga-note.bad{color:light-dark(#a34e47,#f0a49c);font-weight:600}.ga a{color:light-dark(#2e5a43,#a9d3bb)}`;
 // The search window. onSaved runs after the guide has its new pictures.
 async function open({id,name,csrf,onSaved,type,maze}){
  let places=[];try{places=await use(type)}catch{}const tv=kind==='shows',noun=tv?'show':'game';if(tv&&maze&&places.length<2)source='tvmaze';
  document.getElementById('guide-art-window')?.remove();
  if(!document.getElementById('guide-art-css')){const s=document.createElement('style');s.id='guide-art-css';s.textContent=CSS;document.head.append(s)}
  const box=document.createElement('dialog');box.className='ga';box.id='guide-art-window';box.setAttribute('aria-label','Find artwork');
  box.innerHTML=`<div class="ga-in"><div class="ga-top"><h2>Find artwork</h2><button type="button" data-x>Close</button></div>
  <form class="ga-key" hidden><p class="ga-note"><b>Needs a free key, once.</b> Sign in at <a href="https://www.steamgriddb.com/profile/preferences/api" target="_blank" rel="noopener noreferrer">steamgriddb.com → Preferences → API ↗</a>, create a key and paste it here. It stays on your PC, and your AI never sees it.</p><div class="ga-row" style="margin-top:10px"><input type="password" autocomplete="off" aria-label="SteamGridDB API key" placeholder="SteamGridDB API key"><button class="main">Save key</button></div></form>
  <form class="ga-search ga-row" hidden><input type="search" maxlength="150" aria-label="Name of the ${noun}" placeholder="Name of the ${noun}"><button class="main">Search</button></form>${tv&&places.length>1?`<div class="ga-games ga-places">${places.map(s=>`<button type="button" data-place="${s}" class="${s===source?'on':''}">${NAMES[s]}</button>`).join('')}</div>`:''}
  <div class="ga-games ga-found"></div><div class="ga-view" hidden><img class="w" alt="" hidden><div class="s"></div><img class="l" alt="" hidden></div>
  <div class="ga-w" hidden><h3>Wallpaper</h3><div class="ga-list ga-walls"></div></div><div class="ga-l" hidden><h3>Logo</h3><div class="ga-list ga-logos"></div></div>
  <p class="ga-note" role="status"></p><div class="ga-row ga-done" hidden><button type="button" class="main" data-use disabled>Use these</button></div>
  <p class="ga-note">${tv?`Artwork from ${places.includes('tmdb')?'<a href="https://www.themoviedb.org/" target="_blank" rel="noopener noreferrer">TMDB ↗</a> and ':''}<a href="https://www.tvmaze.com/" target="_blank" rel="noopener noreferrer">TVmaze ↗</a>.`:'Artwork from <a href="https://www.steamgriddb.com/" target="_blank" rel="noopener noreferrer">SteamGridDB ↗</a>, made by its community.'} To use your own files instead, press Import art inside the guide.</p></div>`;
  document.body.append(box);
  const q=s=>box.querySelector(s),note=q('[role=status]'),say=(t,bad)=>{note.textContent=t;note.classList.toggle('bad',!!bad)},pick={hero:null,logo:null};let turn=0;
  q('[data-x]').onclick=()=>box.close();box.addEventListener('close',()=>box.remove());box.addEventListener('click',e=>{if(e.target===box)box.close()});
  const list=(shape,images)=>{
   const holder=q(shape==='hero'?'.ga-walls':'.ga-logos');holder.replaceChildren(...images.map((x,n)=>{
    const b=document.createElement('button'),img=document.createElement('img');b.type='button';b.setAttribute('aria-label',`${shape==='hero'?'Wallpaper':'Logo'} ${n+1}${x.author?' by '+x.author:''}`);if(x.author)b.title='By '+x.author;
    img.src=x.thumb;img.alt='';img.loading='lazy';img.referrerPolicy='no-referrer';b.append(img);
    b.onclick=()=>{pick[shape]=pick[shape]===x?null:x;for(const o of holder.children)o.classList.toggle('on',o===b&&pick[shape]===x);view()};return b}));
   q(shape==='hero'?'.ga-w':'.ga-l').hidden=!images.length;if(images.length)holder.firstChild.click();
  };
  const view=()=>{for(const [s,c] of [['hero','.w'],['logo','.l']]){const i=q('.ga-view '+c);i.hidden=!pick[s];if(pick[s]){i.referrerPolicy='no-referrer';i.src=pick[s].thumb}}q('[data-use]').disabled=!pick.hero&&!pick.logo};
  const choose=async game=>{
   const mine=++turn;for(const b of q('.ga-found').children)b.classList.toggle('on',b.dataset.id===game.id);pick.hero=pick.logo=null;view();say('Looking for pictures…');
   try{const [a,b]=await Promise.all([pictures(game.id,'hero'),pictures(game.id,'logo')]);if(mine!==turn)return;
    list('hero',a.images);list('logo',b.images);const any=a.images.length||b.images.length;q('.ga-view').hidden=q('.ga-done').hidden=!any;say(any?'Pick one of each, or press a picture again to leave it out.':NAMES[source]+' has no wallpapers or logos for this one.');
   }catch(e){if(mine===turn)say(e.message,true)}
  };
  const search=async()=>{
   const term=q('.ga-search input').value.trim(),mine=++turn;if(!term)return say('Type the name of the '+noun+'.',true);
   q('.ga-found').replaceChildren();q('.ga-view').hidden=q('.ga-done').hidden=q('.ga-w').hidden=q('.ga-l').hidden=true;say('Searching…');
   try{const found=await find(term);if(mine!==turn)return;if(!found.length)return say('Nothing found. Try a shorter name.');
    q('.ga-found').append(...found.slice(0,10).map(g=>{const b=document.createElement('button');b.type='button';b.dataset.id=g.id;b.textContent=g.name+(g.year?` (${g.year})`:'');b.onclick=()=>choose(g);return b}));
    choose(found.find(g=>plain(g.name)===plain(term))||found[0]);
   }catch(e){if(mine===turn)say(e.message,true)}
  };
  const ready=()=>{q('.ga-key').hidden=true;q('.ga-search').hidden=false;const input=q('.ga-search input');input.value=name;input.focus();search()};
  q('.ga-search').onsubmit=e=>{e.preventDefault();search()};
  q('.ga-key').onsubmit=async e=>{e.preventDefault();const b=q('.ga-key button');b.disabled=true;say('Checking the key…');
   try{const r=await fetch('/api/art/key?type=games&source=steamgriddb',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({key:q('.ga-key input').value})});if(!r.ok)throw Error((await r.json().catch(()=>({}))).error||'That key was not saved.');say('');ready()}
   catch(err){say(err.message,true)}b.disabled=false};
  q('[data-use]').onclick=async()=>{
   const b=q('[data-use]');b.disabled=true;say('Fetching the full pictures…');
   try{const art={};if(pick.hero)art.wall=await wallpaper(pick.hero.url);if(pick.logo)art.logo=await logo(pick.logo.url);await save(id,csrf,art);box.close();onSaved?.()}
   catch(e){say(e.message,true);b.disabled=false}
  };
  box.showModal();
  for(const b of box.querySelectorAll('[data-place]'))b.onclick=()=>{source=b.dataset.place;for(const o of b.parentElement.children)o.classList.toggle('on',o===b);search()};
  if(tv)return ready();
  try{const s=await get('status?type=games&shape=hero');if(s.sources.find(x=>x.id==='steamgriddb').configured)ready();else{q('.ga-key').hidden=false;q('.ga-key input').focus()}}catch(e){say(e.message,true)}
 }
 return {open,auto};
})();
