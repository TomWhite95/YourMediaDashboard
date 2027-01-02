/* Your Media Dashboard: backups that make themselves, and putting one back. Loaded before app.js; everything runs once app.js has started. */
'use strict';
let backups={data:null,files:null,look:null,web:false,busy:''};
async function loadBackups(){try{backups.data=await api('/more/backup')}catch(x){backups.data={error:x.message}}backupDraw();if($('#backup-news'))$('#backup-news').innerHTML=backupBanner()}
const backupDraw=()=>{const b=$('#auto-backup');if(b&&!b.contains(document.activeElement?.matches?.('input:not([type=checkbox])')?document.activeElement:null))b.innerHTML=backupBox()};
const backupSize=n=>n>1e9?`${(n/1e9).toFixed(1)} GB`:n?`${Math.max(1,Math.round(n/1e6))} MB`:'';
const backupWhen=n=>{const m=/(\d{4})-(\d\d)-(\d\d) (\d\d)(\d\d)/.exec(n);return m?new Date(+m[1],m[2]-1,+m[3],+m[4],+m[5]).toLocaleString('en-GB',{weekday:'short',day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):n};
// A problem stays on the home page until it's solved: a backup nobody knows is missing is no backup.
const backupBanner=()=>{const d=backups.data;return d?.on&&d.failed?`<div class="make-note start-banner"><b>${mark('warn')} Your last backup didn’t work</b><p>${H(d.failed.why)}</p><div class="make-actions"><button type="button" class="button button-primary" data-backup="run">Try again</button><button type="button" class="button button-outline" data-backup="open">Backup settings</button></div></div>`:''};
function backupBox(){
 const d=backups.data,head=`<h3>${mark('archive')} Automatic backups</h3>`;
 if(!d){setTimeout(()=>backups.data||loadBackups());return head+'<p class="small muted" role="status">Loading…</p>'}
 if(d.error)return head+`<p class="field-error">${H(d.error)}</p>`;
 const said=d.last?`Last one: <b>${H(agoText(d.last.at))}</b>${d.last.size?`, ${backupSize(d.last.size)}`:''}.${d.looked>d.last.at+120?` Checked ${H(agoText(d.looked))}: nothing had changed.`:''}`:'None made yet.';
 if(!d.here)return head+`<p>${d.on?`On. ${said}`:'Off.'}</p><p class="small muted">Change this on the PC your dashboard is on.</p>`;
 const busy=backups.busy||d.doing,opt=(v,l)=>`<option value="${v}" ${d.every===v?'selected':''}>${l}</option>`;
 return `${head}<p>Your entries, artwork, guides and progress, saved by themselves. Pick another drive, a NAS, or your <b>OneDrive, Google Drive or Dropbox folder</b>, and they’re in the cloud too.</p>
 ${d.failed?`<div class="make-note"><b>${mark('warn')} The last one didn’t work</b><p>${H(d.failed.why)}</p></div>`:''}
 <div class="backup-to"><div><b>Folder</b><span>${d.folder?H(d.folder):'None chosen'}</span></div><div class="make-actions"><button type="button" class="button button-${d.folder||d.web?'outline':'primary'}" data-backup="folder">${d.folder?'Change':'Choose a folder'}</button>${d.folder?'<button type="button" class="subtle-link danger" data-backup="no-folder">Stop using it</button>':''}</div></div>
 <div class="backup-to"><div><b>Web folder</b><span>${d.web?H(d.web_at):'WebDAV: Nextcloud, and most NAS boxes'}</span></div><div class="make-actions">${d.web?'<button type="button" class="subtle-link danger" data-backup="web-off">Disconnect</button>':`<button type="button" class="button button-outline" data-backup="web">${backups.web?'Cancel':'Connect'}</button>`}</div></div>
 ${backups.web&&!d.web?`<form id="backup-web"><label class="form-field"><span>Address</span><input name="url" inputmode="url" autocomplete="off" spellcheck="false" placeholder="https://cloud.example.com/remote.php/dav/files/you/Backups" required></label><label class="form-field"><span>Name</span><input name="user" autocomplete="off" required></label><label class="form-field"><span>Password</span><input name="secret" type="password" autocomplete="off" required></label><p class="small muted">If your service has app passwords, use one. It stays on this PC, locked to your Windows account.</p><div class="field-error" role="alert"></div><button class="button button-primary">Connect</button></form>`:''}
 ${d.folder||d.web?`<label class="tick switch-line"><input type="checkbox" role="switch" data-backup-set="on" ${d.on?'checked':''}><span><b>Back up by itself</b><br>Skipped when nothing has changed. If your PC was off, it catches up.</span></label>
 ${d.on?`<div class="backup-rules"><label>How often <select data-backup-set="every">${opt('day','Every day')}${opt('week','Every week')}${opt('update','Only before an update')}</select></label><label>Keep the last <input type="number" min="1" max="30" value="${d.days}" data-backup-set="days"></label><label>and one a week, for <input type="number" min="1" max="26" value="${d.weeks}" data-backup-set="weeks"> weeks</label></div><p class="small muted">Updating from here always makes one first. Only backups it made itself are deleted.</p>`:''}
 <p role="status">${busy?H(busy):said}</p><div class="make-actions"><button type="button" class="button button-primary" data-backup="run" ${busy?'disabled':''}>Back up now</button></div>`:''}
 <details class="backup-old" ${backups.files||backups.look?'open':''}><summary><b>Put a backup back</b></summary>${backupBack(d)}</details>`;
}
function backupBack(d){
 const l=backups.look;
 if(l)return `<div class="make-note"><b>${H(backupWhen(l.name))}</b><p>${entries(l.entries)} and ${fmt(l.guides)} ${l.guides===1?'guide':'guides'}. You have ${entries(state.items.length)} now.</p><p class="small muted">It takes the place of everything you have now. What you have now is kept, so you can undo it. Your password, and links with friends, stay as they are.</p><div class="make-actions"><button type="button" class="button button-primary" data-backup="restore" ${backups.busy?'disabled':''}>${backups.busy?'Putting it back…':'Put it back'}</button><button type="button" class="button button-outline" data-backup="no-look">Cancel</button></div></div>`;
 return `${d.undo?`<div class="make-note"><b>You put a backup back ${H(agoText(d.undo))}</b><p>What you had before is still here.</p><button type="button" class="button button-outline" data-backup="undo">Undo it</button></div>`:''}
 ${!backups.files?`<div class="make-actions">${d.folder||d.web?'<button type="button" class="button button-outline" data-backup="list">Show my backups</button>':''}<button type="button" class="button button-outline" data-backup="choose">Choose a file</button></div>`
 :`${backups.files.length?`<ul class="backup-list">${backups.files.map((f,n)=>`<li><div><b>${H(backupWhen(f.name))}</b><span>${f.where==='web'?'Web folder':'Folder'}${f.size?` · ${backupSize(f.size)}`:''}</span></div><button type="button" class="button button-outline" data-backup="look" data-n="${n}">Look at it</button></li>`).join('')}</ul>`:'<p>There are none here yet.</p>'}<button type="button" class="button button-outline" data-backup="choose">Choose a file</button>`}`;
}
async function backupDo(path,body,busy=''){backups.busy=busy;backupDraw();try{return await morePost('backup/'+path,body||{})}finally{backups.busy=''}}
const BACKUP={
 open:()=>navigate('settings','auto-backup'),
 folder:async()=>{const at=await chooseFolder('Where should backups go?',backups.data.folder);if(!at)return;backups.data=await backupDo('set',{folder:at,on:true});toast('Backups go there from now on')},
 'no-folder':async()=>{backups.data=await backupDo('set',{folder:'',...(backups.data.web?{}:{on:false})});toast('Stopped. The backups there stay')},
 web:()=>{backups.web=!backups.web},
 'web-off':async()=>{backups.data=await backupDo('web-off');toast('Disconnected. The backups there stay')},
 run:async()=>{try{backups.data=await backupDo('run',{},'Making a backup…');toast('Backup made')}catch(x){await loadBackups();throw x}},
 list:async()=>{backups.files=(await api('/more/backup/list')).files},
 choose:async()=>{const r=await backupDo('choose');if(!r.closed)backups.look={where:'file',...r}},
 look:async b=>{const f=backups.files[+b.dataset.n];backups.look={...f,...await backupDo('look',f,f.where==='web'?'Fetching it…':'Looking…')}},
 'no-look':()=>{backups.look=null},
 restore:async()=>{const l=backups.look;await backupDo('restore',{where:l.where,name:l.name},'Putting it back…');backups.look=backups.files=null;toast('It’s back');setTimeout(()=>location.reload(),900)},
 undo:async()=>{await backupDo('undo',{},'Undoing…');toast('Everything is as it was');setTimeout(()=>location.reload(),900)}};
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-backup]');if(!b)return;busyButton(b,async()=>{try{await BACKUP[b.dataset.backup](b)}finally{backupDraw();if($('#backup-news'))$('#backup-news').innerHTML=backupBanner()}})});
document.addEventListener('change',e=>{const k=e.target.dataset?.backupSet;if(!k)return;const t=e.target,v=k==='on'?t.checked:k==='every'?t.value:Number(t.value);t.blur();morePost('backup/set',{[k]:v}).then(d=>{backups.data=d}).catch(x=>toast(x.message,true)).finally(backupDraw)});
document.addEventListener('submit',e=>{if(e.target.id!=='backup-web')return;e.preventDefault();const f=e.target,b=f.querySelector('button'),say=f.querySelector('.field-error');b.disabled=true;say.textContent='';
 morePost('backup/web',{url:f.elements.url.value,user:f.elements.user.value,secret:f.elements.secret.value}).then(d=>{backups.data=d;backups.web=false;toast('Connected');document.activeElement?.blur();backupDraw()}).catch(x=>{say.textContent=x.message;b.disabled=false})});
