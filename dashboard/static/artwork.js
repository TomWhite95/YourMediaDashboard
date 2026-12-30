/* Artwork search. Most places need no key: Wikipedia, TVmaze and Open Library. SteamGridDB and TMDB use the person's own free key.
   All official APIs. A chosen picture is placed in the normal file box, so saving works exactly as an upload does. */
const ART_SITES={
 steamgriddb:{name:'SteamGridDB',site:'https://www.steamgriddb.com/',keys:'https://www.steamgriddb.com/profile/preferences/api',where:'steamgriddb.com → Preferences → API'},
 tmdb:{name:'TMDB',site:'https://www.themoviedb.org/',keys:'https://www.themoviedb.org/settings/api',where:'themoviedb.org → Settings → API'},
 wikipedia:{name:'Wikipedia',site:'https://en.wikipedia.org/',note:'No key needed. Wikipedia keeps most covers small, so they can look a little soft.'},
 tvmaze:{name:'TVmaze',site:'https://www.tvmaze.com/',note:'No key needed.'},
 openlibrary:{name:'Open Library',site:'https://openlibrary.org/',note:'No key needed.'},
 musicbrainz:{name:'MusicBrainz',site:'https://musicbrainz.org/',note:'No key needed. Covers come from the Cover Art Archive.'},anime:{name:'AniList',site:'https://anilist.co/',note:'No key needed.'},manga:{name:'AniList',site:'https://anilist.co/',note:'No key needed.'},
 bgg:{name:'BoardGameGeek',site:'https://boardgamegeek.com/',keys:'https://boardgamegeek.com/applications',where:'boardgamegeek.com → Applications'},
 google:{name:'Google',site:'https://www.google.com/imghp'}};
const ART_ASK={games:'Game name',movies:'Movie name',shows:'Show name',books:'Title and author'};
let artType='games';
const TMDB_CREDIT='<span class="tmdb-credit"><img src="https://www.themoviedb.org/assets/v4/logos/v2/blue_short-8e7b30f73a4020692ccca9c88bafe5dcb6f8a62a4c6bc55cd9ba82bb2cd95f6c.svg" alt="TMDB" referrerpolicy="no-referrer"> This product uses the TMDB API but is not endorsed or certified by TMDB.</span>';
function artMount(type){
 artType=type;for(const [k,s] of Object.entries(state.profile.services||{}))ART_SITES[k]??=s;
 for(const kind of type==='books'||isOwn(type)?['cover']:['cover','hero']){
  const input=$('#edit-'+kind);if(!input)continue;
  const box=document.createElement('div');box.className='art-box';
  box.innerHTML=`<button type="button" class="button button-outline art-open" aria-expanded="false"><i class="look-icon" aria-hidden="true"></i> Find ${kind==='cover'?'a cover':'a wallpaper'} online</button><div class="art-chosen hidden" role="status"></div><div class="art-panel hidden"></div>`;
  input.after(box);
  const toggle=box.querySelector('.art-open'),panel=box.querySelector('.art-panel');
  toggle.addEventListener('click',()=>{
   const opening=panel.classList.contains('hidden');
   panel.classList.toggle('hidden',!opening);toggle.setAttribute('aria-expanded',String(opening));
   if(opening&&!panel.innerHTML)artStart(box,kind);
  });
  // Choosing a file by hand replaces a picture found by searching.
  input.addEventListener('change',()=>artChosen(box,null));
 }
}
function artChosen(box,src,text=''){
 const el=box.querySelector('.art-chosen'),old=el.querySelector('img');
 if(old)URL.revokeObjectURL(old.src);
 el.classList.toggle('hidden',!src);el.innerHTML='';if(!src)return;
 const img=document.createElement('img');img.src=src;img.alt='Chosen artwork';
 const span=document.createElement('span');span.textContent=text;el.append(img,span);
}
function artOnEnter(input,run){input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();run()}})}
async function artStart(box,kind){
 const panel=box.querySelector('.art-panel');panel.innerHTML='<p class="art-note">Loading…</p>';
 try{const s=await api(`/art/status?type=${artType}&shape=${kind}`);if(!panel.isConnected)return;box.sources=kind==='hero'?[...s.sources,{id:'google',name:'Google',configured:true}]:s.sources;artOpen(box,kind,s.source)}
 catch(e){panel.innerHTML='';const p=document.createElement('p');p.className='art-note art-bad';p.textContent=e.message;panel.append(p)}
}
function artOpen(box,kind,id){box.source=id;if(id==='google'){artGoogle(box,kind);return}box.sources.find(s=>s.id===id).configured?artSearchView(box,kind):artKeyView(box,kind)}
const artTabs=box=>box.sources.length<2?'':`<div class="art-tabs" role="tablist" aria-label="Where to look">${box.sources.map(s=>`<button type="button" role="tab" aria-selected="${s.id===box.source}" data-source="${s.id}">${s.name}${s.key&&!s.configured?' <i>free key</i>':''}</button>`).join('')}</div>`;
function artTabsWork(box,kind){for(const b of box.querySelectorAll('[data-source]'))b.addEventListener('click',()=>{if(b.dataset.source!==box.source){box.term=box.querySelector('.art-query')?.value||box.term;artOpen(box,kind,b.dataset.source)}})}
function artKeyView(box,kind){
 const panel=box.querySelector('.art-panel'),site=ART_SITES[box.source];
 panel.innerHTML=`${artTabs(box)}<p class="art-note"><b>Needs a free key, once.</b> Sign in at <a href="${site.keys}" target="_blank" rel="noopener noreferrer">${site.where} ↗</a>, create a key for personal use and paste it here. It is stored only on your PC.${box.sources.some(s=>!s.key)?' Or use one of the other places, which need no key.':''}</p><div class="art-row"><input type="password" class="art-key" autocomplete="off" aria-label="${site.name} API key" placeholder="${site.name} API key"><button type="button" class="button button-primary art-save">Save key</button></div><p class="art-note art-status" role="status"></p>`;
 const input=panel.querySelector('.art-key'),btn=panel.querySelector('.art-save'),status=panel.querySelector('.art-status');
 const save=async()=>{
  if(btn.disabled)return;btn.disabled=true;status.className='art-note art-status';status.textContent=`Checking the key with ${site.name}…`;
  try{await api(`/art/key?type=${artType}&source=${box.source}`,{method:'POST',body:JSON.stringify({key:input.value})});box.sources.find(s=>s.id===box.source).configured=true;if(panel.isConnected)artSearchView(box,kind)}
  catch(e){status.textContent=e.message;status.classList.add('art-bad');btn.disabled=false}
 };
 btn.addEventListener('click',save);artOnEnter(input,save);artTabsWork(box,kind);input.focus();
}
// Google gives other programs no search results, so its own page is opened: large, wide pictures. The one you like is copied, and pasted here.
function artGoogle(box,kind){
 const panel=box.querySelector('.art-panel'),start=box.term||$('#edit-title')?.value.trim()||'';
 panel.innerHTML=`${artTabs(box)}<div class="art-row"><input type="search" class="art-query" aria-label="${ART_ASK[artType]}" placeholder="${ART_ASK[artType]}" maxlength="150"><button type="button" class="button button-primary art-go">Open Google Images ↗</button></div>
 <ol class="art-steps"><li>Click a picture there so it opens large.</li><li>Right-click it and choose <b>Copy image</b>.</li><li>Come back and press <b>Ctrl + V</b>, or the button below. Dragging it here works too.</li></ol>
 <button type="button" class="art-drop">Paste the picture</button><p class="art-note art-status" role="status"></p><p class="art-note">Pictures on Google belong to whoever made them, so keep them for yourself.</p>`;
 const query=panel.querySelector('.art-query'),drop=panel.querySelector('.art-drop'),status=panel.querySelector('.art-status'),say=(t,bad=false)=>{status.textContent=t;status.classList.toggle('art-bad',bad)};query.value=start;
 const here=()=>panel.isConnected&&box.source==='google'&&!panel.classList.contains('hidden');
 const take=async file=>{
  if(!file||!/^image\/(png|jpeg|webp|gif)$/.test(file.type)){say('That isn’t a picture. In Google, right-click the large picture and choose Copy image.',true);return}
  say('One moment…');
  try{
   const seen=await createImageBitmap(file),wide=seen.width,small=seen.width<1000;seen.close();const ready=await artFit(file,kind,'google');
   if(!here())return;artPut(box,kind,ready,`From Google, ${fmt(wide)} pixels wide${small?', so it may look soft':''}. Save the entry to keep it.`);say('')
  }catch{say('That picture could not be read. Try another one.',true)}
 };
 const go=()=>{const term=query.value.trim();if(!term){say('Enter a title to search for.',true);return}box.term=term;window.open('https://www.google.com/search?'+new URLSearchParams({udm:'2',tbs:'isz:l,iar:w',q:term+' wallpaper'}),'_blank','noopener')};
 panel.querySelector('.art-go').addEventListener('click',go);artOnEnter(query,go);artTabsWork(box,kind);
 drop.addEventListener('click',async()=>{
  try{for(const item of await navigator.clipboard.read()){const type=item.types.find(t=>t.startsWith('image/'));if(type){await take(new File([await item.getType(type)],'google',{type}));return}}take(null)}
  catch{say('Your browser won’t let a button do that here. Press Ctrl + V instead.',true)}
 });
 const pasted=e=>{if(!panel.isConnected){document.removeEventListener('paste',pasted);return}if(!here())return;const file=[...(e.clipboardData?.files||[])].find(f=>f.type.startsWith('image/'));if(file){e.preventDefault();take(file)}else if(!e.target.closest?.('input,textarea'))take(null)};
 if(box.onPaste)document.removeEventListener('paste',box.onPaste);box.onPaste=pasted;document.addEventListener('paste',pasted);
 for(const type of ['dragenter','dragover'])drop.addEventListener(type,e=>{e.preventDefault();drop.classList.add('over')});
 for(const type of ['dragleave','drop'])drop.addEventListener(type,()=>drop.classList.remove('over'));
 drop.addEventListener('drop',e=>{e.preventDefault();const file=[...e.dataTransfer.files].find(f=>f.type.startsWith('image/'));file?take(file):say('Your browser only passed on a link. Copy the picture and paste it instead.',true)});
}
// The chosen picture goes into the normal file box, as if it had been uploaded.
function artPut(box,kind,file,text,quiet){
 const input=$('#edit-'+kind),transfer=new DataTransfer();transfer.items.add(file);input.files=transfer.files;
 const remove=$('#remove-'+kind);if(remove)remove.checked=false;
 artChosen(box,URL.createObjectURL(file),text);document.dispatchEvent(new CustomEvent('picture',{detail:kind}));if(!quiet){entryTouched();box.querySelector('.art-open').click()}
}
function artSearchView(box,kind){
 const panel=box.querySelector('.art-panel'),site=ART_SITES[box.source],ask=ART_ASK[artType];
 panel.innerHTML=`${artTabs(box)}<div class="art-row"><input type="search" class="art-query" aria-label="${ask}" placeholder="${ask}" maxlength="150"><button type="button" class="button button-primary art-go">Search</button></div><div class="art-games"></div><p class="art-note art-status" role="status"></p><div class="art-grid ${kind==='hero'?'art-grid-hero':''}"></div><button type="button" class="button button-outline art-more hidden">Load more</button><p class="art-note">Artwork from <a href="${site.site}" target="_blank" rel="noopener noreferrer">${site.name} ↗</a>.${site.note?' '+site.note:''}${site.keys?' · <button type="button" class="art-link art-rekey">Change API key</button>':''}</p>${box.source==='tmdb'?`<p class="art-note">${TMDB_CREDIT}</p>`:''}`;
 const q=c=>panel.querySelector(c),query=q('.art-query'),games=q('.art-games'),status=q('.art-status'),grid=q('.art-grid'),more=q('.art-more');
 let ticket=0,game=null,page=0;
 const say=(text,bad=false)=>{status.textContent=text;status.classList.toggle('art-bad',bad)};
 const show=list=>{
  for(const item of list){
   const b=document.createElement('button'),about=item.name||(item.author?'By '+item.author:'');b.type='button';b.className='art-pick'+(kind==='cover'&&coverLook(artType)?' cv':'');if(kind==='cover'){const [w,h]=coverSize(coverLook(artType));b.style.setProperty('--cr',w/h)}b.title=about;
   const img=document.createElement('img');img.loading='lazy';img.referrerPolicy='no-referrer';img.addEventListener('error',()=>{if(isOwn(artType))b.remove()});img.src=item.thumb;img.alt=`${kind==='cover'?'Cover':'Wallpaper'} option${about?': '+about:''}`;
   b.append(img);if(item.name){const label=document.createElement('span');label.textContent=item.name;b.append(label)}
   b.addEventListener('click',()=>choose(item,b));grid.append(b);
  }
 };
 const load=async()=>{
  const mine=++ticket;more.classList.add('hidden');say('Loading artwork…');
  try{
   const season=artType==='shows'&&formScope()==='One season'?$('#field-series_number').value:'';
   const r=await api('/art/images?'+new URLSearchParams({type:artType,source:box.source,shape:kind,id:game,page,season}));if(mine!==ticket||!panel.isConnected)return;
   show(r.images);
   more.classList.toggle('hidden',!r.more);
   say(grid.children.length?(r.note?r.note+' ':'')+'Tap a picture to use it.':`No ${kind==='cover'?'covers':'wallpapers'} found for this one.`);
  }catch(e){if(mine===ticket)say(e.message,true)}
 };
 const pickGame=(id)=>{game=id;page=0;grid.innerHTML='';for(const b of games.children)b.classList.toggle('selected',b.dataset.game===id);load()};
 const search=async()=>{
  const term=query.value.trim();if(!term){say('Enter a title to search for.',true);return}
  const mine=++ticket;games.innerHTML='';grid.innerHTML='';more.classList.add('hidden');say('Searching…');
  try{
   const r=await api('/art/search?'+new URLSearchParams({type:artType,source:box.source,shape:kind,q:term}));if(mine!==ticket||!panel.isConnected)return;
   if(r.images){show(r.images);say(r.images.length?'Tap a picture to use it.':`${site.name} has no picture for that. Try another name.`);return}
   if(!r.found.length){say('Nothing found. Try a shorter name.');return}
   for(const g of r.found){const b=document.createElement('button');b.type='button';b.className='art-game';b.dataset.game=g.id;b.textContent=g.name+(g.year?` (${g.year})`:'');b.addEventListener('click',()=>pickGame(g.id));games.append(b)}
   pickGame(r.found[0].id);
  }catch(e){if(mine===ticket)say(e.message,true)}
 };
 const choose=async(item,button)=>{
  const mine=++ticket;for(const b of grid.children)b.classList.toggle('selected',b===button);say('Downloading…');
  try{
   const file=await artFile(item.url,kind,box.source);if(mine!==ticket||!panel.isConnected)return;
   say('Tap a picture to use it.');artPut(box,kind,file,`Chosen from ${site.name}${item.author?' · by '+item.author:''}. Save the entry to keep it.`);
  }catch(e){if(mine===ticket)say(e.message,true)}
 };
 q('.art-go').addEventListener('click',search);artOnEnter(query,search);
 more.addEventListener('click',()=>{page++;load()});
 q('.art-rekey')?.addEventListener('click',()=>{ticket++;artKeyView(box,kind)});
 artTabsWork(box,kind);
 query.value=box.term||[$('#edit-title')?.value.trim(),artType==='books'?$('#field-creator')?.value.trim():''].filter(Boolean).join(' ');
 if(query.value)search();else query.focus();
}
async function artFile(url,kind,source){
 const res=await fetch('/api/art/file?'+new URLSearchParams({type:artType,source,url}),{credentials:'same-origin'});
 if(!res.ok){const d=await res.json().catch(()=>({}));throw Error(d.error||'Could not download that picture.')}
 return artFit(await res.blob(),kind,source);
}
async function artFit(blob,kind,source){
 // The entry form accepts files up to 6 MB, so very large originals are reduced first.
 if(blob.size>5.5*1024*1024){
  const src=URL.createObjectURL(blob);
  try{
   const image=new Image();image.src=src;await image.decode();
   const scale=Math.min(1,(kind==='hero'?1920:1200)/image.naturalWidth),canvas=document.createElement('canvas');
   canvas.width=Math.round(image.naturalWidth*scale);canvas.height=Math.round(image.naturalHeight*scale);
   canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
   blob=await new Promise((ok,fail)=>canvas.toBlob(b=>b?ok(b):fail(Error('Could not read that picture.')),'image/jpeg',.94));
  }finally{URL.revokeObjectURL(src)}
 }
 return new File([blob],`${source}-${kind}.${blob.type.split('/')[1]||'jpg'}`,{type:blob.type});
}

// ------------------------------------------------------------------ artwork for uploaded guides
const guideArtTick=i=>i?.walkthrough_file?'':state.profile.steamgriddb
 ?'<label style="letter-spacing:0;margin:10px 0"><input type="checkbox" style="width:auto" id="guide-art-auto" checked> Add a wallpaper and logo from SteamGridDB</label>'
 :'<p class="small muted">Guides can arrive with their artwork already in place. Add a free SteamGridDB key in <button type="button" class="subtle-link" data-to-settings="art-keys">Settings</button> first.</p>';
async function addGuideArt({id,name}){
 try{toast(await GuideArt.auto({id,name,csrf:state.csrf})?'Artwork added to the guide':'No exact match on SteamGridDB. Open the guide and press Options, then Art and colours, then Find art.')}
 catch(e){toast('The guide is saved. Its artwork wasn’t added: '+e.message,true)}
}
function artKeySettings(){
 const row=(id,text)=>{const s=ART_SITES[id];return `<form class="key-row" data-art-key="${id}"><div><b>${s.name}</b> <i class="fit ${state.profile[id]?'':'fit-off'}">${state.profile[id]?'Connected':'Not set up'}</i><p class="small muted">${text}</p></div>${state.profile[id]?`<button type="button" class="button button-outline" data-art-forget="${id}">Remove key</button>`:`<div class="art-row"><input type="password" name="key" autocomplete="off" required aria-label="${s.name} API key" placeholder="Paste your key"><button class="button button-primary" type="submit">Save</button></div><p class="small"><a href="${s.keys}" target="_blank" rel="noopener noreferrer">Get a free key ↗</a> <span class="muted">${s.where}</span></p>`}<div class="field-error" role="alert"></div></form>`};
 return `<p>Covers from Wikipedia, TVmaze and Open Library work without any of this. These two are optional and free, and the keys stay on your PC.</p>${row('steamgriddb','Game covers and wallpapers, and artwork for your guides.')}${names.movies||names.shows?row('tmdb','Sharper posters and wallpapers for movies and shows.'):''}`;
}
document.addEventListener('submit',e=>{
 const form=e.target.closest('[data-art-key]');if(!form)return;e.preventDefault();e.stopPropagation();const id=form.dataset.artKey;form.querySelector('.field-error').textContent='';
 busyButton(form.querySelector('[type=submit]'),async()=>{await api(`/art/key?type=${id==='tmdb'?'movies':'games'}&source=${id}`,{method:'POST',body:JSON.stringify({key:form.key.value})});state.profile[id]=true;render();toast(ART_SITES[id].name+' connected')});
},true);
document.addEventListener('click',e=>{
 const away=e.target.closest('[data-to-settings]');if(away){setAside()||closeModal();navigate('settings',away.dataset.toSettings);return}
 const b=e.target.closest('[data-art-forget]');if(!b||!confirm(`Remove your ${ART_SITES[b.dataset.artForget].name} key from this PC?`))return;const id=b.dataset.artForget;
 busyButton(b,async()=>{await api(`/art/key?type=${id==='tmdb'?'movies':'games'}&source=${id}`,{method:'DELETE',body:'{}'});state.profile[id]=false;render()});
});

// ------------------------------------------------------------------ fill in from Wikipedia
const lookupBox=()=>'<div class="lookup"><button type="button" class="button button-outline" id="lookup-go">Fill in from Wikipedia</button><div id="lookup-list" class="art-games" hidden></div><p class="art-note" id="lookup-note" role="status"></p></div>';
let lookedUp=null;  // the show last fetched: its seasons, and which fields it filled in
// A season and the whole show have different years and lengths, so switching between them swaps what was filled in.
function lookupSeason(){
 const look=lookedUp;if(!look?.seasons?.length)return;
 const number=$('#field-series_number'),season=formScope()==='One season'?look.seasons.find(s=>String(s.number)===String(Number(number.value))):null;
 if(formScope()==='One season'&&!season)return;
 const values=season?{year:season.year,length:season.hours}:look.whole;
 for(const key of ['year','length']){const input=$('#field-'+key);if(!input.value||input.value===look.filled[key]){input.value=values[key]||'';look.filled[key]=input.value}}
 look.say(season?`Season ${season.number}: ${season.episodes} ${season.episodes===1?'episode':'episodes'}${season.hours?', '+hoursText(season.hours):''}, ${season.year}. Check them, then save.`:'Back to the whole show. Check the year and length, then save.');
}
// Puts what was found in the boxes. filled: what an earlier search put there, which may be replaced; the person's own words never are.
function lookupPut(type,r,filled,say){
 const labels=[];$('#edit-title').value=r.title;
 for(const [key] of fields[type]){
  const input=$('#field-'+key);if(!input)continue;
  const mineBefore=filled[key]!==undefined&&input.value===filled[key];
  if(input.value&&!mineBefore)continue;
  const value=r.attrs[key]||'';if(!value&&!mineBefore)continue;
  input.value=value;filled[key]=input.value;
  if(input.value)labels.push(fields[type].find(f=>f[0]===key)[1].replace(/ \(.*/,'').toLowerCase());
 }
 if(type==='movies'){lookedUp={released:r.released,title:r.title};dateAgain()}
 if(type==='shows'){
  lookedUp={released:r.released,title:r.title,seasons:r.seasons,whole:{year:r.attrs.year,length:r.attrs.length},filled,say};
  $('#season-options').replaceChildren(...r.seasons.map(x=>{const o=document.createElement('option');o.value=x.number;o.label=`Season ${x.number} · ${x.year} · ${x.episodes} episodes`;return o}));
  dateAgain();
  if(r.seasons.length){const max=r.seasons.at(-1).number;$('#field-series_number').placeholder=`1 to ${max}`}
  if(formScope()==='One season'&&$('#field-series_number').value&&r.seasons.length){lookupSeason();return}
 }
 const platform=$('#field-platform');
 if(platform&&r.platforms.length){$('#platform-options')?.remove();const options=document.createElement('datalist');options.id='platform-options';for(const p of r.platforms){const o=document.createElement('option');o.value=p;options.append(o)}platform.after(options);platform.setAttribute('list','platform-options')}
 say(labels.length?`Filled in ${labels.join(', ')}. Check them, then save.${platform&&r.platforms.length?' Pick your platform from its list.':''}`:'Wikipedia had nothing to add to what you have.');
 entrySync();
}
function lookupMount(type){
 const go=$('#lookup-go'),title=$('#edit-title'),list=$('#lookup-list'),note=$('#lookup-note');if(!go)return;
 const filled={};let ticket=0;lookedUp=null;  // what this search put in, so a second choice can replace it but never the person's own words
 const say=(text,bad=false)=>{note.textContent=text;note.classList.toggle('art-bad',bad)};
 const use=async(hit,button)=>{
  const mine=++ticket;for(const b of list.children)b.classList.toggle('selected',b===button);say('Fetching the details…');
  try{
   const r=await api('/lookup/entry?'+new URLSearchParams({type,id:hit.id,title:hit.title}));if(mine!==ticket||!go.isConnected)return;
   lookupPut(type,r,filled,say);
  }catch(e){if(mine===ticket)say(e.message,true)}
 };
 const search=async()=>{
  if(!title.value.trim()){say('Type a title first.',true);title.focus();return}
  const mine=++ticket;list.replaceChildren();list.hidden=true;say('Searching Wikipedia…');
  try{
   const {found}=await api('/lookup?'+new URLSearchParams({type,q:title.value}));if(mine!==ticket||!go.isConnected)return;
   if(!found.length){say('Nothing found. Check the spelling, or fill it in yourself.');return}
   for(const hit of found){const b=document.createElement('button');b.type='button';b.className='art-game lookup-hit';const name=document.createElement('b'),about=document.createElement('span');name.textContent=hit.title;about.textContent=hit.about;b.append(name,about);b.addEventListener('click',()=>use(hit,b));list.append(b)}
   list.hidden=false;say('Which one is it?');
  }catch(e){if(mine===ticket)say(e.message,true)}
 };
 go.addEventListener('click',search);return filled;
}
