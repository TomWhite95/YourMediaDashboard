/* Your Media Dashboard: what came with version 8. A page registers itself here, with its name at the top, what it draws, and what it does when it's
   opened. Also the box for choosing a folder on this PC. Loaded before app.js; everything runs once app.js has started. */
'use strict';
const MORE={};  // {page: {crumb, can(), open(at), draw(), click(hit,e), change(t), back}}
const morePage=()=>MORE[state.page];
const morePost=(path,body={})=>api('/more/'+path,{method:'POST',body:JSON.stringify(body)});
const moreBack=(to,label)=>`<button type="button" class="subtle-link guides-back" data-to="${to}">← ${label}</button>`;
const moreAgain=()=>{const y=scrollY;render();window.scrollTo({top:y})};
document.addEventListener('click',e=>{const p=typeof state==='object'&&morePage();if(p?.click)p.click(s=>e.target.closest?.(s),e)});
for(const kind of ['change','input'])document.addEventListener(kind,e=>{const p=typeof state==='object'&&morePage();p?.[kind]?.(e.target,e)});

document.addEventListener('error',e=>{if(e.target?.matches?.('img[data-ready-cover]'))e.target.remove()},true);

// ---- choosing a folder on this PC
let folderAsk=null;
async function chooseFolder(title,at=''){
 return new Promise(ok=>{folderAsk={title,ok,at,rows:null,up:null,error:''};folderGo(at)});
}
async function folderGo(at){
 const f=folderAsk;if(!f)return;
 try{const r=await api('/more/scan/folders?'+new URLSearchParams({at}));Object.assign(f,{at:r.at,up:r.up,rows:r.folders,error:''})}catch(x){if(at&&!f.rows)return folderGo('');f.error=x.message;f.rows=f.rows||[]}
 folderDraw();
}
function folderDraw(){
 const f=folderAsk;openModal(`<div class="modal folder-modal" role="dialog" aria-modal="true" aria-labelledby="folder-title"><div class="modal-head"><h2 id="folder-title">${H(f.title)}</h2><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <form id="folder-form" class="inline-form"><input name="at" value="${H(f.at)}" placeholder="Or paste the folder here" aria-label="Folder" autocomplete="off" spellcheck="false"><button class="button button-outline">Open</button></form>${f.error?`<p class="field-error" role="alert">${H(f.error)}</p>`:''}
 <ul class="folder-list">${f.up!==null?`<li><button type="button" data-folder="${H(f.up)}">↑ Up one</button></li>`:''}${f.rows.map(r=>`<li><button type="button" data-folder="${H(r.path)}">${H(r.name)}</button></li>`).join('')||'<li class="small muted">No folders in here.</li>'}</ul>
 <div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Cancel</button><button type="button" class="button button-primary" data-folder-this ${f.at?'':'disabled'}>Use this folder</button></div></div>`);
}
document.addEventListener('click',e=>{
 if(!folderAsk)return;const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-folder]'))folderGo(b.dataset.folder);
 else if(hit('[data-folder-this]')){const f=folderAsk;folderAsk=null;closeModal();f.ok(f.at)}
 else if(hit('.folder-modal [data-close]')){const f=folderAsk;folderAsk=null;f.ok('')}
});
document.addEventListener('submit',e=>{if(e.target.id!=='folder-form')return;e.preventDefault();folderGo(e.target.at.value.trim())});

// ------------------------------------------------------------------ games that are on this PC already
const scan={info:null,what:'',rows:null,picked:new Set(),busy:'',error:'',status:'Backlog',q:'',done:null};
const scanKey=r=>`${r.title.toLowerCase().replace(/[^a-z0-9]+/g,'')}|${r.platform}`;
const SCAN_WAYS={gog:['GOG','The ones installed on this PC'],epic:['Epic','The ones installed on this PC'],galaxy:['GOG Galaxy','All you own on GOG, and what Galaxy brought in from other shops'],roms:['ROMs','Choose the folder you keep them in'],folder:['Another folder','With one folder for each game in it']};
async function scanRun(what){
 let folder='';if(what==='roms'||what==='folder'){folder=await chooseFolder(what==='roms'?'Where are your ROMs?':'Which folder are your games in?',scan.info?.folders[what]||'');if(!folder)return}
 Object.assign(scan,{what,busy:what,error:'',rows:null,done:null,q:''});moreAgain();
 try{const r=await morePost('scan/look',{what,folder});scan.rows=r.rows;scan.picked=new Set(r.rows.map((x,n)=>n).filter(n=>{const x=r.rows[n];return !x.have&&!x.no&&!x.junk}));if(scan.info)scan.info.folders[what]=folder||scan.info.folders[what]}catch(x){scan.error=x.message}
 scan.busy='';moreAgain();$('#scan-list')?.scrollIntoView({block:'start'});
}
function scanList(){
 const rows=scan.rows,fresh=rows.filter(r=>!r.have&&!r.no).length,there=rows.filter(r=>r.have).length,no=rows.filter(r=>r.no&&!r.have).length,un=[...new Set(rows.filter(r=>!r.platform).map(r=>r.where))];
 if(!rows.length)return '<section class="panel make-part" id="scan-list"><h2>Nothing found</h2><p>There are no games in there that your dashboard recognises.</p></section>';
 const row=(r,n)=>`<li class="scan-row ${r.have?'have':''}"><label class="tick"><input type="checkbox" data-scan-pick="${n}" ${scan.picked.has(n)?'checked':''} ${r.have?'disabled':''} aria-label="Add ${H(r.title)}"></label><span class="scan-what"><input data-scan-title="${n}" value="${H(r.title)}" maxlength="300" aria-label="Name" ${r.have?'disabled':''}><small>${H([r.where,r.have?'You have this one':r.no?'You said no before':r.junk?'May not be a game':''].filter(Boolean).join(' · '))}</small></span><select data-scan-platform="${n}" aria-label="Platform of ${H(r.title)}" ${r.have?'disabled':''}>${[...new Set(['',r.platform,...(scan.what==='roms'?scan.info.consoles:['PC'])])].map(c=>`<option value="${H(c)}" ${c===r.platform?'selected':''}>${H(c||'Which console?')}</option>`).join('')}</select></li>`;
 return `<section class="panel make-part" id="scan-list"><h2>${fmt(rows.length)} found</h2><p>${fmt(fresh)} new${there?`, ${fmt(there)} you have already`:''}${no?`, ${fmt(no)} you said no to before`:''}. Untick what you don’t want, and put any wrong names right. Nothing is added until you press <b>Add</b>.</p>
 ${un.length?`<div class="make-note">${un.length===1?'For one folder':`For ${fmt(un.length)} folders`}, the files don’t say which console they’re for. Choose it once for each:${un.slice(0,12).map(w=>`<label class="scan-folder"><span>${H(w||'The folder itself')}</span><select data-scan-folder="${H(w)}"><option value="">Which console?</option>${scan.info.consoles.map(c=>`<option>${H(c)}</option>`).join('')}</select></label>`).join('')}</div>`:''}
 <div class="make-actions"><button type="button" class="button button-outline" data-scan-all="1">Tick all new</button><button type="button" class="button button-outline" data-scan-all="">Untick all</button></div>
 <ul class="scan-rows">${rows.map(row).join('')}</ul>
 <div class="scan-add"><label>Add them as <select id="scan-status">${allStatuses('games').map(s=>`<option ${s===scan.status?'selected':''}>${H(s)}</option>`).join('')}</select></label><button type="button" class="button button-primary" data-scan-add ${scan.picked.size?'':'disabled'}>${scan.picked.size?`Add ${entries(scan.picked.size)}`:'Nothing ticked'}</button></div></section>`;
}
MORE['scan-games']={crumb:'FIND MY GAMES',can:()=>Boolean(names.games),
 async open(){Object.assign(scan,{rows:null,error:'',done:null});try{scan.info=await api('/more/scan')}catch(x){scan.info={error:x.message}}if(state.page==='scan-games')render()},
 draw(){const i=scan.info,way=k=>{const [n,t]=SCAN_WAYS[k],off=k in (i.there||{})&&!i.there[k];return `<button type="button" class="scan-way" data-scan="${k}" ${off||scan.busy?'disabled':''}><b>${n}</b><small>${scan.busy===k?'Looking…':off?'Not found on this PC':t}</small></button>`};
  return `${moreBack('games','Games')}${heading('Find my games','The games that are on this PC already.','— GAMES —')}
  ${!i?'<section class="panel make-part"><p>One moment…</p></section>':i.error?`<section class="panel make-part"><p>${H(i.error)}</p></section>`:`<section class="panel make-part"><h2>Where should it look?</h2><p>It goes by names, so it won’t be perfect. Check the list before you add it. Only names and small info files are read. No game is opened, moved or changed, and only titles are sent anywhere, to find covers.</p><div class="scan-ways">${Object.keys(SCAN_WAYS).map(way).join('')}<button type="button" class="scan-way" data-to="steam"><b>Steam</b><small>Has a page of its own, with your hours</small></button></div>${scan.error?`<p class="field-error" role="alert">${H(scan.error)}</p>`:''}${i.last&&!scan.done&&!scan.rows?`<p><button type="button" class="subtle-link" data-scan-undo>Take the last ${entries(i.last)} out again</button></p>`:''}</section>
  ${scan.done!==null?`<section class="panel make-part"><h2>${fmt(scan.done)} added</h2><p>Covers and details are arriving now. You can carry on.</p><div class="make-actions"><button type="button" class="button button-primary" data-to="games">See my games</button><button type="button" class="button button-outline" data-scan-undo>Undo</button></div></section>`:''}${scan.rows?scanList():''}`}`},
 click(hit){let b;
  if(b=hit('[data-scan]'))scanRun(b.dataset.scan);
  else if(b=hit('[data-scan-all]')){scan.picked=new Set(b.dataset.scanAll?scan.rows.map((r,n)=>n).filter(n=>!scan.rows[n].have&&!scan.rows[n].junk):[]);moreAgain()}
  else if(b=hit('[data-scan-add]'))busyButton(b,async()=>{const r=await morePost('scan/add',{status:scan.status,rows:[...scan.picked].sort((x,y)=>x-y).map(n=>({title:scan.rows[n].title,platform:scan.rows[n].platform})),no:scan.rows.filter((x,n)=>!x.have&&!scan.picked.has(n)).map(scanKey)});takeItems(await api('/items'));sevJob=r.filling;sevWatch();Object.assign(scan,{rows:null,done:r.added});render();window.scrollTo({top:0})});
  else if(b=hit('[data-scan-undo]'))busyButton(b,async()=>{const r=await morePost('scan/undo');takeItems(await api('/items'));scan.done=null;if(scan.info)scan.info.last=0;toast(`${entries(r.gone)} taken out`);render()})},
 change(t){
  if(t.dataset.scanPick){const n=+t.dataset.scanPick;t.checked?scan.picked.add(n):scan.picked.delete(n);const b=$('[data-scan-add]');b.disabled=!scan.picked.size;b.textContent=scan.picked.size?`Add ${entries(scan.picked.size)}`:'Nothing ticked'}
  else if(t.dataset.scanPlatform)scan.rows[+t.dataset.scanPlatform].platform=t.value;
  else if('scanFolder' in t.dataset){for(const r of scan.rows)if(!r.platform&&r.where===t.dataset.scanFolder)r.platform=t.value;moreAgain()}
  else if(t.id==='scan-status')scan.status=t.value},
 input(t){if(t.dataset.scanTitle)scan.rows[+t.dataset.scanTitle].title=t.value}};

// ------------------------------------------------------------------ new on Steam
document.addEventListener('click',e=>{if(e.target.closest?.('[data-steam-every]')){steamView.only=null;render()}});
let steamNew=null;
async function loadSteamNew(){if(!names.games)return;try{const was=JSON.stringify(steamNew);steamNew=await api('/more/steam');if(JSON.stringify(steamNew)!==was){const box=$('#steam-new');if(box)box.innerHTML=steamNewBanner()}}catch{}}
function steamNewBanner(){
 const s=steamNew;if(!s||s.off||!names.games)return '';const say=list=>list.slice(0,3).map(H).join(', ')+(list.length>3?` and ${fmt(list.length-3)} more`:'');
 const one=(key,title,text,buttons)=>passing(key,`<div class="sample-banner guide-banner" role="status"><div><b>${title}</b><span>${text}</span></div><div class="sample-actions">${buttons}</div></div>`);
 return (s.added?one('steam-came:'+s.added.at,`${fmt(s.added.many)} new ${s.added.many===1?'game':'games'} from Steam ${s.added.many===1?'was':'were'} added`,say(s.added.names),'<button type="button" class="button button-outline" data-steam-new="undo">Undo</button><button type="button" class="subtle-link" data-steam-new="seen">Close</button>'):'')
  +(s.games.length?one('steam-new:'+s.games.map(g=>g.appid).join().slice(0,200),`${fmt(s.games.length)} new ${s.games.length===1?'game':'games'} on Steam`,say(s.games.map(g=>g.name)),`<button type="button" class="button button-primary" data-steam-new="add">Add ${s.games.length===1?'it':'them'} to ${H(s.status)}</button><button type="button" class="button button-outline" data-steam-new="choose">Choose</button><button type="button" class="subtle-link" data-steam-new="done">Not ${s.games.length===1?'this one':'these'}</button>`):'');
}
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-steam-new]');if(!b)return;const act=b.dataset.steamNew,ids=steamNew.games.map(g=>g.appid);
 if(act==='choose'){steamView.only=new Set(ids);navigate('steam');return}
 busyButton(b,async()=>{const r=await morePost('steam/'+act,act==='add'?{games:ids,status:steamNew.status}:{games:ids});if(act==='add'||act==='undo'){takeItems(await api('/items'));if(r.filling){filling=r.filling;jobBar();watchFilling()}}if(act==='add')toast(`${entries(r.added+r.linked)} added`);await loadSteamNew();const box=$('#steam-new');if(box)box.innerHTML=steamNewBanner();else render()});
});
document.addEventListener('change',e=>{
 const t=e.target;if(t.id==='steam-new-on')morePost('steam/set',{off:!t.checked}).then(()=>{steamNew.off=!t.checked;toast('Saved')}).catch(x=>toast(x.message,true));
 else if(t.id==='steam-new-by')morePost('steam/set',{by_itself:t.value}).then(()=>{steamNew.by_itself=t.value;toast('Saved')}).catch(x=>toast(x.message,true));
});
const steamNewSettings=()=>!steamNew?'':`<section class="panel make-part" id="steam-new-set"><h2>New games</h2><label class="tick"><input type="checkbox" id="steam-new-on" ${steamNew.off?'':'checked'}><span>Tell me on the home page when I get a new game on Steam</span></label><label class="form-field"><span>And then</span><select id="steam-new-by" class="filter-select"><option value="">Ask me first</option>${allStatuses('games').map(s=>`<option value="${H(s)}" ${s===steamNew.by_itself?'selected':''}>Add it by itself, as ${H(s)}</option>`).join('')}</select></label></section>`;
