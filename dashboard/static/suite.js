/* Your Media Dashboard: profile, feature switches, friends manager and the How to use page.
   Loaded before app.js; everything here runs only after app.js has started. */
'use strict';
const feature=name=>Boolean(state.profile.features?.[name]);
const ownerOf=name=>name==='My'?'Your':name+(/s$/i.test(name)?'’':'’s');

function applyProfile(profile){
 const letterChanged=state.profile.name&&state.profile.name!==profile.name;
 state.profile=profile;
 for(const type of Object.keys(allNames)){
  if(profile.libraries.includes(type))names[type]=allNames[type];
  else delete names[type];
 }
 document.querySelectorAll('[data-library]').forEach(el=>el.classList.toggle('hidden',!profile.libraries.includes(el.dataset.library)));
 document.querySelectorAll('[data-feature]').forEach(el=>el.classList.toggle('hidden',!profile.features[el.dataset.feature]));
 const vault=$('#nav-gamevault');if(vault&&profile.ports?.gamevault)vault.href=`${location.protocol}//${location.hostname}:${profile.ports.gamevault}/`;
 if(vault&&(!profile.ports?.gamevault||!['127.0.0.1','localhost'].includes(location.hostname)))vault.classList.add('hidden');
 const kind=profile.libraries.length===1&&profile.libraries[0]==='games'?'Games':'Media',owner=ownerOf(profile.name);
 document.title=`${owner} ${kind} Dashboard`;
 document.querySelector('.logo-type b').textContent=owner.toUpperCase();
 document.querySelector('.logo-type small').textContent=kind.toUpperCase()+' DASHBOARD';
 document.querySelector('.footer span').textContent=`✦ ${owner.toUpperCase()} ${kind.toUpperCase()} DASHBOARD`;
 if(letterChanged)document.querySelectorAll('link[rel="icon"],.logo-mark img,.brand-symbol img').forEach(el=>{
  const key=el.tagName==='LINK'?'href':'src';el[key]=el.getAttribute(key).split('?')[0]+'?v='+Date.now()});
}
function pageAllowed(page){
 if(allNames[page])return Boolean(names[page]);
 if(page==='achievements')return feature('achievements');
 if(page==='friend-library')return feature('friends');
 if(page==='steam'||page==='guides'||GUIDE_PAGES.includes(page))return Boolean(names.games);
 return true;
}

// ------------------------------------------------------------------ friends
function friendPicker(friends,current){
 if(!friends||friends.length<2)return '';
 return `<div class="friend-picker" role="group" aria-label="Choose a friend">${friends.filter(f=>f.linked).map(f=>`<button type="button" class="friend-pick ${f.id===current?'selected':''}" data-friend-pick="${f.id}" aria-pressed="${f.id===current}"><img src="${H(f.avatar)}" alt="">${H(f.name)}${f.online?'<span class="online-dot" title="Online"></span>':''}</button>`).join('')}</div>`;
}
const agoText=seconds=>{const n=Math.max(0,Date.now()/1000-seconds);return n<90?'just now':n<5400?Math.round(n/60)+' minutes ago':n<129600?Math.round(n/3600)+' hours ago':Math.round(n/86400)+' days ago'};
let manager=null;
async function loadFriendManager(){
 if(!feature('friends'))return;
 try{manager=await api('/friends/manage')}catch(e){manager={error:e.message}}
 const box=$('#friend-manager');if(box)box.innerHTML=friendManager();
 if($('#friends-start')&&state.page==='friend-library')render();
}
// Which libraries a friend gets. All of them, unless you untick some.
const isPrivate=i=>i?.attrs?.private==='yes';
const shareWords=s=>!s?'Everything':Object.keys(names).filter(k=>s.includes(k)).map(k=>names[k]).join(', ')||'Nothing';
const shareTicks=s=>`<div class="share-ticks">${Object.entries(names).map(([k,v])=>`<label class="tick"><input type="checkbox" name="share" value="${k}" ${!s||s.includes(k)?'checked':''}><span>${H(v)}</span></label>`).join('')}</div><p class="small muted">${names.games&&feature('achievements')?'Games includes your achievements and Gamerscore. ':''}Entries you marked 🔒 private are never shown to anyone.</p>`;
const shareOf=form=>{const all=[...form.querySelectorAll('[name=share]')],on=all.filter(x=>x.checked);return on.length===all.length?null:on.map(x=>x.value)};
const shareNew=()=>`<details class="share-new"><summary>What they’ll see: <b data-share-words>Everything</b></summary>${shareTicks(null)}</details>`;
document.addEventListener('change',e=>{if(e.target.name!=='share')return;const form=e.target.closest('form'),words=form?.querySelector('[data-share-words]');if(words)words.textContent=shareWords(shareOf(form))});
document.addEventListener('submit',e=>{
 const form=e.target;if(!form.dataset?.friendShares)return;e.preventDefault();form.querySelector('.field-error').textContent='';
 busyButton(form.querySelector('[type=submit]'),async()=>{const r=await api(`/friends/${form.dataset.friendShares}/shares`,{method:'POST',body:JSON.stringify({shares:shareOf(form)})});await loadFriendManager();toast(`${r.friend.name} sees: ${shareWords(r.friend.shares)}`)});
});
function friendRow(f){
 const line=!f.linked&&f.invited?'Waiting for them to paste your code':f.online?'Online now':f.last_ok?'Last in touch '+agoText(f.last_ok):'Not connected yet';
 return `<div class="friend-row"><img src="${H(f.avatar)}" alt=""><div class="friend-row-text"><strong>${H(f.name)}</strong><span>${f.online?'<span class="online-dot"></span>':''}${H(line)}</span>${f.error?`<span class="friend-row-error">${H(f.error)}</span>`:''}</div>
 <div class="friend-row-actions">${f.invited&&!f.linked?`<button type="button" class="button button-secondary" data-friend-code="${f.id}">Copy code</button>`:''}${f.url?`<button type="button" class="button button-outline" data-friend-sync="${f.id}">Check now</button>`:''}${!f.invited?`<button type="button" class="button button-outline" data-friend-move="${f.id}" data-url="${H(f.url)}">New address</button>`:''}<button type="button" class="button button-danger" data-friend-remove="${f.id}" data-name="${H(f.name)}">Remove</button></div>
 <details class="friend-share"><summary>${H(f.name)} sees: <b data-share-now>${H(shareWords(f.shares))}</b> <span>Change</span></summary><form data-friend-shares="${f.id}">${shareTicks(f.shares)}<p class="small muted">They get the change the next time your dashboards talk, usually within a minute. What they already copied into their own library stays theirs.</p><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save</button></form></details></div>`;
}
// The Friends page until someone is linked.
function friendsStart(){
 const m=manager;if(!m)loadFriendManager();
 const waiting=(m?.friends||[]).filter(f=>!f.linked),part=(n,title,body)=>`<li><span class="help-num">${n}</span><div><strong>${title}</strong>${body}</div></li>`;
 return `<div id="friends-start">${heading('Get started with friends','See each other’s games, scores and collections. It takes a few minutes, once.','✦ — FRIENDS —')}
 ${waiting.length?`<section class="panel start-card"><h2>Nearly there</h2><p>You’ve made a code. Once your friend pastes it, they appear here.</p><div class="friend-rows">${waiting.map(friendRow).join('')}</div></section>`:''}
 <section class="panel start-card"><ol class="help-steps">
 ${part(1,'Your friend needs a copy too','<p>Send them the Your Media Dashboard installer. During setup, they choose <b>Yes</b> to friends. If they skipped it, it’s in their <b>Settings → You</b>, under <b>What’s switched on</b>.</p>')}
 ${part(2,'Decide who makes the code','<p>One of you makes a code, and the other pastes it. The one who makes it needs an address the other can reach over the internet. The one who pastes it needs nothing.</p>')}
 ${part(3,'Link up','<p>Choose your side:</p>')}</ol>
 ${!m||m.error?`<p class="small muted">${H(m?.error||'Loading…')}</p>`:`<div class="start-sides"><details ${state.friendSide==='theirs'?'open':''} data-side="theirs"><summary><b>My friend is making the code</b><span>Quickest. You only paste it.</span></summary><form id="friend-accept"><label for="friend-code-in">Paste the code they sent you</label><textarea id="friend-code-in" name="code" rows="3" required placeholder="MS1-…" spellcheck="false" autocomplete="off"></textarea>${shareNew()}<div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Connect</button></form></details>
 <details ${state.friendSide==='mine'?'open':''} data-side="mine"><summary><b>I’m making the code</b><span>You need an address first. This explains how.</span></summary>
  <h4>1. Get an address</h4>${addressWays()}
  <h4>2. Enter it here</h4><form id="friend-address"><label for="friend-url">My address</label><input id="friend-url" name="url" type="text" inputmode="url" value="${H(m.url)}" placeholder="https://friends.example.com" autocomplete="off" spellcheck="false"><label class="tick"><input type="checkbox" name="open_port" ${m.open_port?'checked':''}><span>I opened port ${m.port} on my router, or use a private network such as Tailscale</span></label>${m.listen_error?`<p class="field-error">${H(m.listen_error)}</p>`:''}<div class="field-error" role="alert"></div><button class="button ${m.url?'button-outline':'button-primary'}" type="submit">Save address</button>${m.url?' <span class="small">✓ Saved</span>':''}</form>
  <h4>3. Make the code</h4><form id="friend-invite"><label for="friend-name">Who is it for?</label><div class="inline-form"><input id="friend-name" name="name" maxlength="64" placeholder="Their name" autocomplete="off" ${m.url?'':'disabled'}><button class="button button-primary" type="submit" ${m.url?'':'disabled'}>Create code</button></div><p class="small muted">${m.url?'Send it to them privately. It works for one person.':'Save your address first.'}</p>${m.url?shareNew():''}<div class="field-error" role="alert"></div></form></details></div>`}</section>
 <section class="panel start-card"><h2>What friends see</h2><p>Your collection with covers and dates${feature('achievements')?', your achievements':''} and your guides. They can add an entry to their own library, and copy a guide unless you switch that off in <b>Settings → Friends</b>. Never your password or your files. Your notes stay private unless you allow them there too.</p><p>You choose the libraries for each friend, and any entry can be made private.</p></section></div>`;
}
function friendManager(){
 const m=manager;if(!m)return '<p class="small muted">Loading friends…</p>';
 if(m.error)return `<p class="field-error">${H(m.error)}</p>`;
 return `${m.friends.length?`<div class="friend-rows">${m.friends.map(friendRow).join('')}</div>`:'<p class="small muted">No friends linked yet. Only one of you needs an address: whoever has it creates the code, the other pastes it.</p>'}
 <div class="friend-ways">
  <form class="friend-way" id="friend-accept"><h4>My friend sent me a code</h4><label for="friend-code-in">Invite code</label><textarea id="friend-code-in" name="code" rows="3" required placeholder="MS1-…" spellcheck="false" autocomplete="off"></textarea><p class="small muted">You need nothing else: no domain, no open port.</p>${shareNew()}<div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Connect</button></form>
  <div class="friend-way"><h4>I’ll send my friend a code</h4>
   <form id="friend-address"><label for="friend-url">My address (where friends reach this PC)</label><input id="friend-url" name="url" type="text" inputmode="url" value="${H(m.url)}" placeholder="https://friends.example.com" autocomplete="off" spellcheck="false">
    <label class="tick"><input type="checkbox" name="open_port" ${m.open_port?'checked':''}><span>I opened port ${m.port} on my router, or use a private network such as Tailscale</span></label>
    <p class="small muted">Point your tunnel at <b>http://localhost:${m.port}</b>. That port serves friends only, never your login page. <button type="button" class="subtle-link" data-to="help">How do I get an address?</button></p>${m.listen_error?`<p class="field-error">${H(m.listen_error)}</p>`:''}<div class="field-error" role="alert"></div><button class="button button-outline" type="submit">Save address</button></form>
   <form id="friend-invite"><label for="friend-name">Who is it for?</label><div class="inline-form"><input id="friend-name" name="name" maxlength="64" placeholder="Their name" autocomplete="off" ${m.url?'':'disabled'}><button class="button button-primary" type="submit" ${m.url?'':'disabled'}>Create code</button></div>${m.url?shareNew():''}<div class="field-error" role="alert"></div></form></div>
 </div>`;
}
function showCode(code){
 $('#modal-root').innerHTML=`<div class="modal" style="max-width:560px" role="dialog" aria-modal="true" aria-label="Invite code"><div class="modal-head"><div><div class="eyebrow">FRIENDS</div><h2>Your invite code</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div><p class="small">Send this to one friend, privately. They paste it into <b>Settings → Friends</b> in their own dashboard. It works for one friend; make a new code for each person.</p><textarea id="friend-code-out" class="code-box" rows="5" readonly>${H(code)}</textarea><div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Close</button><button type="button" class="button button-primary" id="copy-code">Copy code</button></div></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('#friend-code-out').select();
 $('#copy-code').addEventListener('click',async()=>{const box=$('#friend-code-out');box.select();try{await navigator.clipboard.writeText(box.value)}catch{document.execCommand('copy')}toast('Code copied')});
}
async function busyButton(button,work){
 if(button)button.disabled=true;
 try{await work()}catch(e){const slot=button?.closest('form')?.querySelector('.field-error');if(slot)slot.textContent=e.message;else toast(e.message,true)}
 finally{if(button?.isConnected)button.disabled=false}
}
const refreshFriends=async()=>{await loadFriendManager();state.friendLibrary=null;await loadFriends();if(state.page==='friend-library')loadFriendLibrary()};

// ---- Add to mine: copy an entry from a friend's library, with a say in what comes along
function copyFromFriend(id){
 const i=state.friendLibrary?.items?.find(x=>Number(x.id)===id);if(!i)return;const who=H(state.friendLibrary.friend_name),f=state.friendLibrary.friend,own=i.mine&&state.items.find(x=>x.id===i.mine),a=own?.attrs||{};
 const tick=(name,on,label,note='',off=false)=>`<label class="tick"><input type="checkbox" name="${name}" ${on&&!off?'checked':''} ${off?'disabled':''}><span><b>${label}</b>${note?`<br><small>${H(note)}</small>`:''}</span></label>`;
 const facts=[i.creator,i.genre,i.year,i.type==='books'&&i.length?i.length+' pages':''].filter(Boolean).join(' · '),guide=i.has_walkthrough&&['games','shows'].includes(i.type),kept='You have one already. It stays.';
 const hours=i.type!=='books'&&Number(i.length)>0?`${fmt(Number(i.length))} ${Number(i.length)===1?'hour':'hours'}`:'',dates=[['start_date','Started'],['completed_date','Finished'],['stopped_date','Stopped']].filter(([k])=>i[k]).map(([k,word])=>`${word} ${labelDate(i[k])}`).join(' · '),same=allStatuses().includes(i.status)?i.status:statusBase(i.status,i.status_like);
 const noGuide=!guide?'':own?.walkthrough_file?kept:!f.url?`${state.friendLibrary.friend_name} has no address of their own, so it can’t be fetched from here.`:f.copies===false?`${state.friendLibrary.friend_name} doesn’t share copies of walkthroughs.`:f.copies!==true?`${state.friendLibrary.friend_name} needs to update their dashboard to 1.11 first.`:'';
 $('#modal-root').innerHTML=`<div class="modal copy-modal" role="dialog" aria-modal="true" aria-label="Add to mine"><div class="modal-head"><div><div class="eyebrow">FROM ${who.toUpperCase()}</div><h2>${own?'Fill in':'Add'} ${H(i.title)}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <form id="friend-copy" data-id="${Number(i.id)}" data-status="${H(allStatuses().includes(same)&&!(own&&['Completed','Abandoned'].includes(statusBase(a.status)))?same:'')}">${own?'<p class="small">You have this already. Only what’s empty is filled in. Your status changes only if you pick another.</p>':''}
 <label class="tick together"><input type="checkbox" id="copy-all"><span><b>Import all</b><br><small>For something you did together: same status${hours?', hours':''}${dates?', dates':''} and the rest. Never their rating or notes.</small></span></label>
 <label for="copy-status">Status</label><select id="copy-status" name="status">${own?`<option value="" selected>Keep mine${a.status?` (${H(a.status)})`:''}</option>`:''}${allStatuses().map(s=>`<option value="${H(s)}" ${!own&&s==='Backlog'?'selected':''}>${H(s)}${s===same?` (same as ${who})`:''}</option>`).join('')}</select>
 <p class="tick-title">Bring along</p>${facts?tick('details',true,'Details',facts):''}${i.platform?tick('platform',false,i.type==='books'?'Format':'Platform',i.platform):''}${hours?tick('hours',false,'Hours',own&&a.length?`You have ${a.length} already. That stays.`:hours,Boolean(own&&a.length)):''}${dates?tick('dates',false,'Dates',dates):''}${i.cover?tick('cover',true,'Cover',own?.cover?kept:'',Boolean(own?.cover)):''}${i.notes?tick('notes',false,'Their notes',own&&a.notes?'You have notes already. They stay.':'',Boolean(own&&a.notes)):''}${guide?tick('guide',true,i.type==='shows'?'Episode guide':'Walkthrough',noGuide||'Your own copy, starting from zero.',Boolean(noGuide)):''}
 <p class="small muted">Their rating and their ticks in the walkthrough stay theirs.</p><div class="field-error" role="alert"></div>
 <div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Cancel</button><button type="submit" class="button button-primary">${own?'Fill in':'Add to mine'}</button></div></form></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('#modal-root').querySelector('select,input:not(:disabled)')?.focus();
}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-copy-friend]');if(b)copyFromFriend(Number(b.dataset.copyFriend))});
document.addEventListener('change',e=>{
 const form=e.target.closest?.('#friend-copy');if(!form)return;const all=form.querySelector('#copy-all'),boxes=[...form.querySelectorAll('.tick input[name]:not(:disabled)')].filter(b=>b.name!=='notes'),pick=form.elements.status;
 if(e.target!==all){if(e.target.name!=='notes'&&(e.target===pick?pick.value!==form.dataset.status:!e.target.checked))all.checked=false;return}
 for(const b of boxes)b.checked=all.checked||b.defaultChecked;
 if(all.checked&&form.dataset.status)pick.value=form.dataset.status;else if(!all.checked)for(const o of pick.options)o.selected=o.defaultSelected;
});
document.addEventListener('submit',async e=>{
 if(e.target.id!=='friend-copy')return;e.preventDefault();const form=e.target,b=form.querySelector('[type=submit]'),id=Number(form.dataset.id),on=k=>Boolean(form.elements[k]?.checked&&!form.elements[k].disabled),label=b.textContent;
 b.disabled=true;b.textContent=on('guide')?'Fetching the walkthrough…':'Adding…';form.querySelector('.field-error').textContent='';
 try{const lib=state.friendLibrary,r=await api(`/friends/${lib.friend.id}/add`,{method:'POST',body:JSON.stringify({id,status:form.elements.status?.value,...Object.fromEntries(['details','platform','hours','dates','cover','notes','guide'].map(k=>[k,on(k)]))})});
  const at=state.items.findIndex(x=>x.id===r.item.id);if(at<0)state.items.unshift(r.item);else state.items[at]=r.item;const theirs=lib.items.find(x=>Number(x.id)===id);if(theirs)theirs.mine=r.item.id;
  if(form.isConnected)closeModal();render();
  toast(r.problem?`${r.already?'Filled in':'Added'}, but without the walkthrough. ${r.problem}`:r.already?`${r.item.title} is filled in`:`${r.item.title} is in your ${names[r.item.type]}${r.guide?', walkthrough included':''}`,Boolean(r.problem));
  if(r.art_wanted&&state.profile.steamgriddb)addGuideArt({id:r.item.id,name:r.item.title});
 }catch(err){if(form.isConnected){form.querySelector('.field-error').textContent=err.message;b.disabled=false;b.textContent=label}else toast(err.message,true)}
});

// ------------------------------------------------------------------ settings
// Eight sections, one open at a time. All of them stay on the page, so nothing half-typed is lost when another one opens.
const SETTINGS={
 you:['👤','You','Your name, password, and what’s switched on'],look:['🎨','Look','Colours, statuses, and what your cards show'],friends:['👥','Friends','Link up, and choose what each one sees'],phone:['📱','Phone','Your dashboard on your phone, out of the house too'],
 connections:['🔌','Connections','Steam, and free keys for sharper artwork'],guides:['📖','Guides','What goes into the guides you make, and how they sound'],backups:['🗄️','Backups','Save everything, import a list, sample data'],updates:['⬆️','Updates and uninstall','Your version, the control panel, and removing it']};
function settingsPage(){const p=state.profile,name=p.name==='My'?'':p.name;state.section??='you';
 const tick=(value,label,on,attr)=>`<label class="tick"><input type="checkbox" ${attr}="${value}" ${on?'checked':''}><span>${label}</span></label>`;
 const fold=(id,title,body)=>`<details class="settings-box wide-box fold" data-fold="${id}" ${state.folds?.[id]?'open':''}><summary><h3>${title}</h3></summary><div id="${id}">${body}</div></details>`;
 const inside={
 you:()=>`<div class="settings-box"><h3>👤 Your profile</h3><form id="profile-form"><div class="profile-edit"><img id="avatar-preview" src="${H(p.avatar)}" alt="Your avatar"><div><label class="button button-secondary" for="avatar-file">Choose a picture</label><input id="avatar-file" class="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp,image/gif">${p.has_avatar?' <button type="button" class="button button-outline" id="avatar-clear">Remove</button>':''}<p class="small muted">Optional. Your initial is used otherwise.</p></div></div>
  <label for="profile-name">Your name</label><input id="profile-name" name="name" maxlength="40" required value="${H(name)}"><label for="profile-tag">Gamertag (optional)</label><input id="profile-tag" name="gamertag" maxlength="40" value="${H(p.gamertag)}" placeholder="What friends see instead of your name"><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save profile</button></form></div>
  <div class="settings-box"><h3>🎛️ What’s switched on</h3><form id="feature-form"><p>Switching something off hides it. Nothing is deleted.</p>
  ${tick('achievements','<b>Achievements</b> and Gamerscore from your guides',feature('achievements'),'data-feature-tick')}${tick('friends','<b>Friends</b>: compare and browse each other’s collections',feature('friends'),'data-feature-tick')}
  <p class="tick-title">Libraries</p>${Object.entries(allNames).map(([k,v])=>tick(k,v,p.libraries.includes(k),'data-library-tick')).join('')}
  <div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save choices</button></form></div>
  <div class="settings-box wide-box" id="overlay-box"><h3>🎮 Your Overlay</h3>${feature('overlay')?`<label class="tick switch-line"><input type="checkbox" id="overlay-switch" role="switch" ${p.overlay_off?'':'checked'}><span><b>Show Your Overlay</b><br>Your guides, pop-ups and the G badge on top of games.</span></label><p class="small muted">Turning it off closes it straight away, and it stays off until you turn it back on. Its own settings are inside it, under <b>Settings</b>.</p>${p.overlay_off?'':'<button type="button" class="button button-outline" data-control="overlay">Start it now</button> <span class="small muted">if it isn’t running</span>'}`:`<p>Your guides on top of the game you’re playing. It isn’t installed yet.</p>${feature('achievements')?'':'<p class="small muted">It’s made for achievements, and isn’t much use without them.</p>'}<p class="small muted">To add it, run <b>YourMediaDashboardSetup.exe</b> again and choose <b>Yes</b> on the overlay page.</p>`}</div>
  <div class="settings-box"><h3>🔒 Change your password</h3><p>At least 12 characters. Changing it signs you out everywhere, linked phones too.</p><form id="pw-form"><label>Current password</label><input type="password" name="current" required autocomplete="current-password"><label>New password</label><input type="password" name="new" minlength="12" required autocomplete="new-password"><div class="field-error" id="pw-error"></div><button class="button button-primary" type="submit">Update password</button></form></div>
  <div class="settings-box"><h3>⏻ Sign out</h3><p>Signs you out in this browser only.</p><button class="button button-outline" id="logout">⏻ Sign out</button></div>`,
 look:()=>`<div class="settings-box wide-box" id="colours"><h3>🎨 Colours</h3>${colourSettings()}</div>
  ${fold('statuses','🏷️ Status colours, and statuses of your own',statusSettings())}${fold('card-facts','🗂️ What your cards show',cardSettings())}`,
 friends:()=>feature('friends')?`<div class="settings-box wide-box" id="friends"><h3>👥 Your friends</h3><div id="friend-manager">${friendManager()}</div></div>
  <div class="settings-box wide-box"><h3>🔒 For all of them</h3><form id="privacy-form"><label class="tick"><input type="checkbox" name="share_notes" ${p.share_notes?'checked':''}><span>Let friends read my notes on entries</span></label><label class="tick"><input type="checkbox" name="share_guides" ${p.share_guides?'checked':''}><span>Let friends copy my walkthroughs. Copies start without your ticks.</span></label><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save</button></form></div>`:`<div class="settings-box wide-box"><p>Friends are switched off. Compare scores and browse each other’s collections by switching them on under <button type="button" class="subtle-link" data-to="settings" data-at="feature-form">You</button>.</p></div>`,
 phone:()=>`<div class="wide-box">${phoneSection()}</div>`,
 connections:()=>`${names.games?`<div class="settings-box wide-box" id="steam-box"><h3>🎮 Steam <i class="fit">Optional</i></h3>${steamSettings()}</div>`:''}
  <div class="settings-box wide-box" id="art-keys"><h3>🖼️ Artwork</h3>${artKeySettings()}</div>`,
 guides:()=>`<div class="settings-box wide-box" id="guide-style"><h3>📖 Your guide style</h3>${guideSettings()}</div><div class="settings-box wide-box"><h3>Looking for a guide?</h3><p>Find one, make one, or add one you have.</p><button type="button" class="button button-primary" data-to="guides">Go to Guides</button></div>`,
 backups:()=>`<div class="settings-box"><h3>🗄️ Back up your collection</h3><p>Entries, artwork, walkthroughs and progress in one file. Keep a copy on another drive. Friend links are not included, so re-link friends after a restore.</p><button class="button button-primary" id="export-full">↓ Download full backup</button><div style="height:9px"></div><button class="button button-outline" id="export-data">↓ Export entry data only</button></div>
  <div class="settings-box"><h3>📥 Import a list</h3><p>Bring in your games, books, movies and shows from a CSV, Excel, JSON or ZIP file.</p><button class="button button-primary" data-to="import">Import a list</button></div>
  <div class="settings-box"><h3>🎬 Sample data</h3>${state.samples?.length?`<p>Your dashboard came with a few sample entries, so you can see how everything works.</p><button type="button" class="button button-primary" data-samples="remove">Remove the sample data</button>`:'<p>Want to see a full dashboard again? The samples are added next to your own entries, and one button takes them away.</p><button type="button" class="button button-outline" data-samples="add">Add the sample data</button>'}</div>`,
 updates:()=>`<div class="settings-box wide-box" id="updates"><h3>⬆️ Updates</h3>${updateSettings()}</div>
  <div class="settings-box wide-box" id="control"><h3>🧹 Change or uninstall</h3><p>Start, stop, change what’s installed, or remove everything. Uninstalling offers to save a backup first, and keeps your collection on this PC unless you tick the box to delete it.</p><div class="make-actions"><button type="button" class="button button-outline" data-control="panel">Open the control panel</button><button type="button" class="button button-danger" data-control="uninstall">Uninstall…</button></div><p class="small muted">Both open in a window on the PC where this is installed, and ask you before anything is removed.</p></div>
  <div class="settings-box wide-box"><h3>🌿 About</h3><p><b>${fmt(state.items.length)}</b> entries, saved on this computer. No analytics, no accounts, no cloud.</p><p class="small muted">Facts come from Wikipedia, Wikidata and <a href="https://www.tvmaze.com/" target="_blank" rel="noopener noreferrer">TVmaze</a>. Artwork comes from Wikipedia, TVmaze, Open Library, SteamGridDB and TMDB, and belongs to its makers.</p><p class="small muted">${TMDB_CREDIT.replace(/<img[^>]*>/,state.profile.tmdb?m=>m:'')}</p></div>`};
 return `${heading('Settings','Press a section to open it. Everything is saved on this computer.','✦ — YOUR PRIVATE SPACE —')}
 <div class="settings-sections">${Object.entries(SETTINGS).filter(([k])=>k!=='guides'||names.games).map(([k,[icon,title,text]])=>`<details class="set" name="settings-section" data-set="${k}" id="set-${k}" ${state.section===k?'open':''}><summary><span class="set-icon" aria-hidden="true">${icon}</span><span class="set-name"><b>${title}</b><small data-set-note="${k}">${text}</small></span></summary><div class="settings-grid">${inside[k]()}</div></details>`).join('')}</div>`}
// Opening one closes the others, also in browsers that don’t do that by themselves.
document.addEventListener('toggle',e=>{
 const d=e.target;if(d.dataset?.fold){(state.folds??={})[d.dataset.fold]=d.open;return}
 if(!d.classList?.contains('set')||!d.isConnected)return;const id=d.dataset.set;
 if(!d.open){if(state.section===id){state.section='';settingsHash()}return}
 for(const o of document.querySelectorAll('details.set[open]'))if(o!==d)o.open=false;
 const fresh=state.section!==id;state.section=id;settingsHash();if(fresh&&id==='phone')phoneOpened();
 if(fresh&&d.getBoundingClientRect().top<70)d.scrollIntoView({block:'start'});
},true);
const settingsHash=()=>{if(state.page==='settings')history.replaceState(null,'','#settings'+(state.section&&state.section!=='you'?'-'+state.section:''))};
// Settings, opened at a section or at one box inside it.
function settingsAt(at){
 const el=document.getElementById(SETTINGS[at]?'set-'+at:at),set=el?.closest('details.set');if(!set)return;
 const fold=el.closest('details.fold');if(fold)fold.open=true;if(!set.open){state.section=set.dataset.set;set.open=true}settingsHash();
 el.scrollIntoView({block:'start'});
}

// ---- updates: looked for when Settings opens, installed by the setup program
let update=null;
function updateSettings(){
 const u=update;if(!u)return '<p class="small muted" role="status">Looking for a newer version…</p>';
 if(u.error)return `<p>${H(u.error)}</p><button type="button" class="button button-outline" data-update-look>Try again</button>`;
 if(!u.newer)return `<p>You have version <b>${H(u.version)}</b>, the newest one.</p><button type="button" class="button button-outline" data-update-look>Check again</button>`;
 if(!u.ready)return `<p>Version <b>${H(u.latest)}</b> has just come out and is still being built. Look again in a few minutes.</p><button type="button" class="button button-outline" data-update-look>Check again</button>`;
 const news=ext(u.page,'What’s new');
 if(!u.can)return `<p>Version <b>${H(u.latest)}</b> is out. You have ${H(u.version)}. This copy wasn’t installed with the installer, so download it yourself.</p><p class="small">${news}</p>`;
 return `<p>Version <b>${H(u.latest)}</b> is out. You have ${H(u.version)}.</p>${u.here?`<button type="button" class="button button-primary" data-control="update">Update now</button><p class="small muted">Downloads it from GitHub and installs it in a window of its own. Your collection and every choice stay. This page is gone for a minute; refresh it afterwards.</p>`:'<p class="small muted">Open your dashboard on the PC where it’s installed to update it.</p>'}<p class="small">${news}</p>`;
}
async function lookForUpdate(fresh){
 try{update=await api('/update'+(fresh?'?fresh=1':''))}catch(e){update={error:e.message}}
 const box=$('#updates');if(box)box.innerHTML='<h3>⬆️ Updates</h3>'+updateSettings();const note=$('[data-set-note=updates]');if(note&&update.newer)note.innerHTML=`<b class="set-news">Version ${H(update.latest)} is out</b>`;
}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-update-look]');if(b){b.disabled=true;b.textContent='Looking…';lookForUpdate(true)}});

// ---- colour scheme: shown as you pick, saved when you let go
const lookNow=()=>state.profile.theme||state.profile.creator;
function colourSettings(){const c=lookNow(),row=(k,label)=>`<label class="colour-row"><input type="color" data-colour="${k}" value="${H(c[k])}"><span><b>${label}</b><small>${H(c[k])}</small></span></label>`;
 return `<p>Pick your own. The whole dashboard follows, and it’s saved straight away.</p>${row('main','Main colour')}${row('back','Background')}<p class="small muted">Shades are adjusted so text stays easy to read, so a background always comes out light.</p><button type="button" class="button button-outline" id="colours-reset" ${state.profile.theme?'':'disabled'}>Return to creator’s</button>`}
let lookTimer=0;
function wearLook(theme){
 const tag=theme?theme.main.slice(1)+'-'+theme.back.slice(1):'creator';
 document.querySelectorAll('link[rel="stylesheet"][href*=".css?"]').forEach(old=>{
  if(old.dataset.leaving)return;const url=new URL(old.href);if(url.searchParams.get('look')===tag)return;url.searchParams.set('look',tag);
  const next=old.cloneNode();next.href=url.pathname+url.search;old.dataset.leaving='1';next.onload=next.onerror=()=>old.remove();old.after(next)});
}
const pickedLook=()=>Object.fromEntries([...document.querySelectorAll('[data-colour]')].map(x=>[x.dataset.colour,x.value]));
async function saveLook(theme){
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({theme})}));wearLook(state.profile.theme);
  document.querySelectorAll('.logo-mark img,.brand-symbol img,link[rel="icon"][type="image/svg+xml"]').forEach(el=>{const k=el.tagName==='LINK'?'href':'src';el[k]=el.getAttribute(k).split('?')[0]+'?v='+Date.now()});
  const box=$('#colours');if(box)box.innerHTML='<h3>🎨 Colours</h3>'+colourSettings()}
 catch(e){wearLook(state.profile.theme);toast(e.message,true)}
}
document.addEventListener('input',e=>{if(!e.target.dataset?.colour)return;e.target.parentElement.querySelector('small').textContent=e.target.value;clearTimeout(lookTimer);lookTimer=setTimeout(()=>wearLook(pickedLook()),90)});
document.addEventListener('change',e=>{if(e.target.dataset?.colour){clearTimeout(lookTimer);saveLook(pickedLook())}});

let pendingAvatar=null;
async function squareAvatar(file){
 if(!file.type.startsWith('image/'))throw Error('Choose a picture file.');
 const url=URL.createObjectURL(file);
 try{const image=new Image();image.src=url;await image.decode();
  const canvas=document.createElement('canvas');canvas.width=canvas.height=512;const side=Math.min(image.naturalWidth,image.naturalHeight);
  canvas.getContext('2d').drawImage(image,(image.naturalWidth-side)/2,(image.naturalHeight-side)/2,side,side,0,0,512,512);
  return canvas.toDataURL('image/webp',.88).startsWith('data:image/webp')?canvas.toDataURL('image/webp',.88):canvas.toDataURL('image/png');
 }catch{throw Error('That picture could not be read.')}finally{URL.revokeObjectURL(url)}
}
document.addEventListener('change',async e=>{
 if(e.target.id!=='overlay-switch')return;const on=e.target.checked;e.target.disabled=true;
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({overlay_off:!on})}));toast(on?'Your Overlay is starting':'Your Overlay is off')}
 catch(err){e.target.checked=!on;toast(err.message,true)}finally{e.target.disabled=false}
});
document.addEventListener('change',async e=>{
 if(e.target.id!=='avatar-file'||!e.target.files?.[0])return;
 try{pendingAvatar=await squareAvatar(e.target.files[0]);$('#avatar-preview').src=pendingAvatar}catch(err){toast(err.message,true)}
});

// Both return true when they have dealt with the event.
function suiteClick(e){
 if(shelfClick(e)||toolsClick(e)||steamClick(e)||buildClick(e)||guideInClick(e))return true;
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-friend-pick]')){state.friendId=b.dataset.friendPick;state.friendLibrary=null;loadFriends().then(()=>{if(state.page==='friend-library')loadFriendLibrary();render()});return true}
 if(b=hit('#avatar-clear')){busyButton(b,async()=>{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({avatar_data:''})}));pendingAvatar=null;render()});return true}
 if(b=hit('[data-friend-code]')){busyButton(b,async()=>showCode((await api(`/friends/${b.dataset.friendCode}/code`)).code));return true}
 if(b=hit('[data-friend-sync]')){busyButton(b,async()=>{try{await api(`/friends/${b.dataset.friendSync}/sync`,{method:'POST',body:'{}'});toast('Up to date')}finally{await refreshFriends()}});return true}
 if(b=hit('[data-friend-move]')){const url=prompt('Your friend’s new address:',b.dataset.url);if(url)busyButton(b,async()=>{try{await api(`/friends/${b.dataset.friendMove}/address`,{method:'POST',body:JSON.stringify({url})});toast('Connected')}finally{await refreshFriends()}});return true}
 if(b=hit('[data-friend-remove]')){if(confirm(`Remove ${b.dataset.name}? They stop seeing your collection and you stop seeing theirs. You can link up again with a new code.`))busyButton(b,async()=>{await api('/friends/'+b.dataset.friendRemove,{method:'DELETE'});if(state.friendId===b.dataset.friendRemove)state.friendId='';await refreshFriends()});return true}
 if(b=hit('[data-control]')){busyButton(b,async()=>{await api('/control',{method:'POST',body:JSON.stringify({open:b.dataset.control})});toast({uninstall:'The uninstall window is opening',overlay:'Your Overlay is starting',update:'The update window is opening'}[b.dataset.control]||'The control panel is opening')});return true}
 if(b=hit('.start-sides summary')){state.friendSide=b.parentElement.open?'':b.parentElement.dataset.side;return false}
 if(b=hit('#colours-reset')){busyButton(b,async()=>{await saveLook(null);toast('Back to the creator’s colours')});return true}
 if(b=hit('[data-jump]')){document.getElementById(b.dataset.jump)?.scrollIntoView({behavior:'smooth',block:'start'});return true}
 return false;
}
function suiteSubmit(e){
 const form=e.target,run=buildSubmit[form.id]?()=>buildSubmit[form.id](form):steamSubmit[form.id]?()=>steamSubmit[form.id](form):toolsSubmit[form.id]?()=>toolsSubmit[form.id](form):{
  'profile-form':async()=>{const f=new FormData(form),body={name:f.get('name'),gamertag:f.get('gamertag')};if(pendingAvatar)body.avatar_data=pendingAvatar;applyProfile(await api('/profile',{method:'POST',body:JSON.stringify(body)}));pendingAvatar=null;render();toast('Profile saved')},
  'feature-form':async()=>{const on=a=>[...form.querySelectorAll(`[${a}]:checked`)].map(x=>x.getAttribute(a)),libraries=on('data-library-tick'),f=on('data-feature-tick');
   if(!libraries.length)throw Error('Keep at least one library.');
   applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({libraries,features:{achievements:f.includes('achievements'),friends:f.includes('friends')}})}));
   takeItems(await api('/items'));state.friends=null;render();loadFriends();loadAchievements();toast('Choices saved')},
  'privacy-form':async()=>{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({share_notes:form.share_notes.checked,share_guides:form.share_guides.checked})}));toast('Saved')},
  'friend-accept':async()=>{const r=await api('/friends/accept',{method:'POST',body:JSON.stringify({code:form.code.value,shares:shareOf(form)})});await refreshFriends();toast(r.friend.error?r.friend.error:`Linked with ${r.friend.name}`,Boolean(r.friend.error))},
  'friend-address':async()=>{await api('/friends/address',{method:'POST',body:JSON.stringify({url:form.url.value,open_port:form.open_port.checked})});await refreshFriends();toast('Address saved')},
  'friend-invite':async()=>{const r=await api('/friends/invite',{method:'POST',body:JSON.stringify({name:form.name.value,shares:shareOf(form)})});await refreshFriends();showCode(r.code)}
 }[form.id];
 if(!run)return false;
 e.preventDefault();form.querySelector('.field-error').textContent='';busyButton(form.querySelector('[type=submit]'),run);return true;
}

// ------------------------------------------------------------------ how to use
const ext=(href,label)=>`<a href="${href}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`;
// The port on this PC, also when the page is opened through an address of its own.
const ownPort=()=>['127.0.0.1','localhost'].includes(location.hostname)&&location.port||manager?.dashboard_port||8790;
const BASICS='https://github.com/TomWhite95/YourMediaDashboard/blob/main/docs/YOUR-OWN-ADDRESS.md';
const addressWays=()=>`<p class="small">Never done this before? ${ext(BASICS,'The basics, step by step')}</p><div class="help-cards">
 <article><h4>Your own domain</h4><p class="help-tag">Best if you have one</p><p>Add your domain to Cloudflare (free) and ${ext('https://developers.cloudflare.com/tunnel/get-started/','create a tunnel')} on this PC. Add a published application such as <b>friends.example.com</b> with the service URL <b>http://localhost:<span data-port>${manager?.port||8791}</span></b>. Don’t put a login page in front of that hostname.</p><p>Your address: <code>https://friends.example.com</code></p></article>
 <article><h4>No domain</h4><p class="help-tag">Free</p><p>Install Tailscale, open Terminal as administrator and run:</p><code>tailscale funnel --bg ${manager?.port||8791}</code><p>It prints an address ending in <b>.ts.net</b>. Your friend needs nothing installed. ${ext('https://tailscale.com/docs/features/tailscale-funnel','About Funnel')}</p></article>
 <article><h4>An open port</h4><p class="help-tag">Not encrypted</p><p>Forward TCP port <b>${manager?.port||8791}</b> on your router to this PC, tick the box in <b>Settings → Friends</b>, and allow it if Windows Firewall asks.</p><p>Your address: <code>http://YOUR-PUBLIC-IP:${manager?.port||8791}</code></p><p>Anyone on the route could read what you share. The other two ways are safer.</p></article></div>`;
function helpPage(){
 const step=(n,title,body)=>`<li><span class="help-num">${n}</span><div><strong>${title}</strong><p>${body}</p></div></li>`;
 const parts=[['help-start','First steps'],...(names.games?[['help-guides','Guides'],['help-steam','Steam']]:[]),...(feature('friends')?[['help-friends','Connect a friend']]:[]),...(feature('overlay')?[['help-overlay','Your Overlay']]:[]),...(feature('gamevault')?[['help-vault','Your Wishlist']]:[]),['help-away','Use it away from home'],['help-safe','Keep it safe'],['help-report','Report or suggest']];
 return `${heading('How to use','Everything in one place. Start at the top, or jump to what you need.','✦ — A QUICK TOUR —')}
 <div class="help-jumps">${parts.map(([id,label])=>`<button type="button" class="ach-period-button" data-jump="${id}">${label}</button>`).join('')}</div>
 <section class="panel help-part" id="help-start"><h2>First steps</h2><ol class="help-steps">
 ${step(1,'Add something','Press <b>＋ Add entry</b>, type a title and press <b>Fill in from Wikipedia</b> to get the maker, genre, year and more. Then press <b>Find a cover</b>. It works without any setup. A free SteamGridDB or TMDB key gives you sharper ones; add them in <b>Settings → Connections</b>. Already have a spreadsheet? Use <b>Import a list</b> on any library page.')}
 ${step(2,'Set the status','Whatever is <b>In-Progress</b> appears on your home page. <b>Up Next</b> is your queue. <b>Backlog</b> is what you have but haven’t started, and <b>Wishlist</b> is what you’d like to get. <b>Completed</b> with a date feeds your charts and yearly rewind. Colours, and statuses of your own, are in <b>Settings → Look</b>.')}
 ${step(3,'Got a whole list?','Press <b>Add several</b> on a library page and type or paste the titles, one per line. For a long show, tick the seasons you want, or all of them. Each one gets the first cover that is found, and you can change any of them later.')}
 ${step(4,'Sort it your way','Add <b>categories</b> while editing, such as Cosy or Lent out, and they show next to the status. <b>My categories</b> has a page for each, where you can give it a colour. To change or delete lots at once, press <b>Edit multiple</b> on a library page.')}
 ${step(5,'Look back','<b>Yearly rewind</b> gathers everything you finished in a year. <b>Memory of the day</b> on your home page brings back something you completed.')}</ol></section>
 ${names.games?`<section class="panel help-part" id="help-guides"><h2>Get a guide for a game</h2><p>Open <button type="button" class="subtle-link" data-to="guides">Guides</button> and choose: find one someone has shared, make one with your AI, build one without AI, or add one you have. Look for a finished one first.</p><h3>Make one with your AI</h3><p>The guide builder is a set of instructions for an AI assistant. It researches a game and builds you a checklist page${feature('achievements')?' with its own 1000 G of achievements':''}. It runs on your own AI plan and counts towards its limits; bigger games use more. AI makes mistakes, so expect to correct a few things.</p>
 <p><button type="button" class="button button-primary" data-to="make">Make a guide</button></p><ol class="help-steps">
 ${step(1,'Name the game','Open <b>Make a guide</b>, type the game and your platform, and choose your AI. The page says how they differ. Claude is the best fit. Someone may have made it already: look in <button type="button" class="subtle-link" data-to="find-guide">Find a guide</button> first.')}
 ${step(2,'Hand it over','Press the <b>Open</b> button. Paste the guide builder into a new chat, then the message, and press Enter. The page shows each step.')}
 ${step(3,'Save the result','A big game can take several chats; your AI gives you a line to paste into the next one. At the end, download the file that ends in <b>-tracker.html</b>, or press <b>Copy</b> on the code.')}
 ${step(4,'Add it to your dashboard','Save the file, and your dashboard finds it by itself: look for <b>A finished guide is waiting</b> on your home page. If you got a page of code instead, copy it and paste it on <button type="button" class="subtle-link" data-to="add-guide">Add a finished guide</button>. You never need to open the file.')}
 ${step(5,'Give it artwork','With a SteamGridDB key in <b>Settings → Connections</b>, this happens when you upload the guide. To choose the pictures yourself, open the guide and press <b>Find art</b>, or <b>Import art</b> for your own files. Your dashboard keeps them.')}
 ${step(6,'Play',`Press <b>Open walkthrough</b> and tick things off. Progress saves by itself${feature('achievements')?' and your Gamerscore updates':''}. Always open it from here, not from the file on your disk.`)}</ol>
 ${feature('achievements')?`<p class="small muted"><b>Who does the ticking?</b> With <b>custom achievements</b>, you do: tick each thing off by hand. With <b>Steam’s achievements</b>, they tick themselves as you unlock them, but only the ones in your guide, and only once Steam is connected.</p>`:''}
 <p class="small muted"><b>No AI?</b> <button type="button" class="subtle-link" data-to="build">Build without AI</button> makes a simpler guide on your own PC: from an official achievement list, a walkthrough you paste, or ones you write.</p>
 <p class="small muted"><b>Rather make up your own story?</b> Choose <b>Sandbox Mode</b>. It gives you ideas as a loose path or a plain list, in any order, and cheats count.</p>
 <p class="small muted">What goes into your guides and how they sound is set in <button type="button" class="subtle-link" data-to="settings" data-at="guides">Settings → Guides</button>.</p>
 <p class="small muted">You can upload a newer version of a guide at any time. Your progress and artwork stay. Changing a guide you have is easier than starting a new one: give the file to your AI and say what you want different.</p></section>`:''}
 ${names.games?`<section class="panel help-part" id="help-steam"><h2>Steam <i class="fit">Optional</i></h2><p>Bring in your Steam games with the hours you’ve played, and let guides tick themselves. You pick each game, nothing you wrote is replaced, and one button undoes it.</p><p><b>No website? No problem.</b> Steam’s key form asks for a domain name. Type <b>localhost</b>, which just means this computer.</p>${steamPromise()}<p><button type="button" class="button button-outline" data-to="steam">Add from Steam</button></p></section>`:''}
 ${feature('friends')?`<section class="panel help-part" id="help-friends"><h2>Connect a friend</h2><p>You both run your own copy. <b>Only one of you needs an address</b> the other can reach. That person creates a code in <b>Settings → Friends</b>, and the other pastes it. You can link as many as 50 friends, one code each.</p>
 <h3>Three ways to get an address</h3>${addressWays()}
 <h3>What friends see</h3><p>Your games${names.books?', other libraries':''}, covers, completion dates${feature('achievements')?', achievements':''} and your walkthroughs. Never your password or files. Notes stay private unless you allow them in <b>Settings → Friends</b>.</p><h3>Choose what each friend sees</h3><p>Under <b>Settings → Friends</b>, press <b>Change</b> next to a friend and untick the libraries you’d rather keep to yourself. To hide one thing from everyone, open it and press <b>🔒 Make private</b>, or use <b>Edit multiple</b> for a lot at once. It also leaves your shared Gamerscore.</p><h3>Add to mine</h3><p>See something you like? Open it on your friend’s dashboard and press <b>＋ Add to mine</b>. You choose what comes along: details, cover, notes if they share them, and a copy of the walkthrough that starts from zero. Did you play or watch it together? <b>Import all</b> brings the same status, hours and dates too, never their rating. If you have it already, only what’s empty is filled in. You can stop friends copying your walkthroughs in <b>Settings → Friends</b>.</p><p class="small muted">If only one of you has an address, that person can’t open the other’s walkthroughs. Everything else works both ways.</p></section>`:''}
 ${feature('overlay')?`<section class="panel help-part" id="help-overlay"><h2>Your Overlay</h2><ol class="help-steps">
 ${step(1,'Set it up','The first time you play a game, Your Overlay offers to set itself up. To do it sooner, press <b>Ctrl + Shift + G</b>. It opens your dashboard by itself, with no password to type.')}
 ${step(2,'Run your game in borderless or windowed mode','True exclusive full screen hides every overlay.')}
 ${step(3,'Play','<b>Ctrl + Shift + G</b> (or View + Menu on a controller) shows and hides the overlay. <b>Ctrl + Shift + X</b> dismisses pop-ups. <b>Ctrl + Shift + B</b> hides the G badge. Unlocks'+(feature('friends')?', yours and your friends’,':'')+' pop up over the game.')}</ol>
 <p class="small muted">The overlay can pause a game while it is open, so your controller doesn’t reach it. That is off to begin with. Switch it on in the overlay’s settings for single-player games, never for online games or anything with anti-cheat. To turn the whole overlay off, use the switch in <button type="button" class="subtle-link" data-to="settings" data-at="overlay-box">Settings → You</button>.</p></section>`:''}
 ${feature('gamevault')?`<section class="panel help-part" id="help-vault"><h2>Your Wishlist</h2><p>A wishlist that scores each deal against the game’s own price history. Open it from the menu on the left; it has its own password. It shows prices in pounds (GBP). <b>Back to dashboard</b> at the top brings you back here.</p><ol class="help-steps">${step(1,'Connect price history',`Create a key at ${ext('https://steamidx.com/','Steam Index')} and paste it into its Settings. Without a key you still get current Steam and GOG prices.`)}${step(2,'Add games','Search by title, or paste a Steam store address.')}${step(3,'Spend today','Give it a budget and it picks the best-value basket.')}</ol></section>`:''}
 <section class="panel help-part" id="help-away"><h2>Use it away from home</h2><p><b>To begin with, only the PC it’s installed on can open your dashboard.</b> You can change that, whether or not you link up with friends. Your PC has to be on and awake.</p>
 <ol class="help-steps">${step(1,'Press the button','On this PC, press <b>📱 Use it on my phone</b> at the top, or open <button type="button" class="subtle-link" data-to="settings" data-at="phone">Settings → Phone</button>.')}${step(2,'Sign in and allow it, once','Tailscale opens in your browser. Sign in with Google, Microsoft, Apple or GitHub, then allow the address.')}${step(3,'Scan the code','Point your phone’s camera at it and tap the link. Nothing to install on your phone, and no password to type.')}</ol>
 <p>Only devices that scanned your code get in. Anyone else sees a page saying their device isn’t linked, and nothing about you. Remove a phone on the same page.</p>
 <h3>Other ways</h3><div class="help-cards"><article><h4>Nothing public at all</h4><p class="help-tag">Free, with an app on your phone</p><p>Install Tailscale on this PC and on your phone, with the same account. On this PC, open Terminal as administrator and run:</p><code>tailscale serve --bg --https=8443 ${ownPort()}</code><p>Open the address it prints on your phone, with <b>:8443</b> at the end. Only your own devices can. Type <b>serve</b>, not funnel, which would show your login page to everyone.</p></article>
 <article><h4>From any browser</h4><p class="help-tag">With your own domain</p><p>Make a second hostname in your Cloudflare tunnel, such as <b>dashboard.example.com</b>, for <b>http://localhost:${ownPort()}</b>. First put Cloudflare Access in front of it, for your own email address only. Keep it separate from your friends address.</p></article></div>
 <p class="small muted">Only on the PC itself: finding guides in your Downloads, opening your AI app, Your Overlay and uninstalling. ${ext(BASICS+'#your-dashboard-on-your-phone','Step by step')}</p></section>
 <section class="panel help-part" id="help-safe"><h2>Keep it safe</h2><p>Download a full backup from <b>Settings → Backups</b> now and then, and always before you update or move PC. In your Start menu, the <b>Your Media Dashboard</b> folder has everything: your dashboard, Your Overlay, Your Wishlist, <b>Update</b>, and a <b>Control panel</b> that starts, stops and uninstalls. If you closed something, start it again from there.</p></section>
 <section class="panel help-part" id="help-report"><h2>Report a bug or suggest something</h2><div id="report-box">${reportBox()}</div></section>`;
}
