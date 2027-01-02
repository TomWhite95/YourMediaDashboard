/* Your Media Dashboard: profile, feature switches, friends manager and the How to use page.
   Loaded before app.js; everything here runs only after app.js has started. */
'use strict';
const feature=name=>Boolean(state.profile.features?.[name]);
const ownerOf=name=>name==='My'?'Your':name+(/s$/i.test(name)?'’':'’s');

function applyProfile(profile){
 const letterChanged=state.profile.name&&state.profile.name!==profile.name;
 state.profile=profile;
 if(document.readyState!=='loading')paintModeButton();
 for(const type of Object.keys(allNames)){
  if(profile.libraries.includes(type))names[type]=allNames[type];
  else delete names[type];
 }
 wearOwn();
 document.querySelectorAll('[data-library]').forEach(el=>el.classList.toggle('hidden',!el.dataset.library.split(' ').some(k=>profile.libraries.includes(k))));
 document.querySelectorAll('[data-feature]').forEach(el=>el.classList.toggle('hidden',!profile.features[el.dataset.feature]));
 const vault=$('#nav-gamevault');if(vault&&profile.ports?.gamevault)vault.href=`${location.protocol}//${location.hostname}:${profile.ports.gamevault}/`;
 if(vault&&(!profile.ports?.gamevault||!['127.0.0.1','localhost'].includes(location.hostname)))vault.classList.add('hidden');
 const kind=profile.libraries.length===1&&profile.libraries[0]==='games'?'Games':'Media',owner=ownerOf(profile.name);
 document.title=`${owner} ${kind} Dashboard`;
 document.querySelector('.logo-type b').textContent=owner.toUpperCase();
 document.querySelector('.logo-type small').textContent=kind.toUpperCase()+' DASHBOARD';
 document.querySelector('.footer span').textContent=`✦ ${owner.toUpperCase()} ${kind.toUpperCase()} DASHBOARD`;
 if(letterChanged)showIcons();iconsFollow();
}
const feedSettings=()=>`<p>Which finished things show under <b>Latest unlocks</b>, for you and your friends. Friends’ entries only show if they share that library with you.</p>${builtIn().map(k=>[k,names[k]]).map(([k,v])=>`<label class="tick"><input type="checkbox" data-feed-library="${k}" ${feedLibraries().includes(k)?'checked':''}><span>${H(v)}</span></label>`).join('')}`;
function pageAllowed(page){
 if(page==='calendar')return true;if(page==='unlocks')return feature('achievements')||feature('friends');
 if(allNames[page]||isOwn(page))return Boolean(names[page]);
 if(page==='achievements')return feature('achievements');
 if(page==='friend-library')return feature('friends');
 if(page==='episodes')return Boolean(names.shows);
 if(page==='guides'||page==='add-guide')return Boolean(names.games||names.shows);
 if(MORE[page])return MORE[page].can?.()!==false;
 if(page==='steam'||GUIDE_PAGES.includes(page))return Boolean(names.games);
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
 if(manager.phone)phone.now=manager.phone;const box=$('#friend-manager');if(box)box.innerHTML=friendManager();if(manager.phone?.friends||invite.want)inviteTick();
 if($('#friends-start')&&state.page==='friend-library')render();
}
// Which libraries a friend gets. All of them, unless you untick some.
const isPrivate=i=>i?.attrs?.private==='yes';
// One you made yourself is only shared once you tick it.
const shareWords=(s,own=[])=>{const mine=TYPES().filter(isOwn),yes=mine.filter(k=>own.includes(k));if(!s&&yes.length===mine.length)return 'Everything';return [...(!s&&yes.length?builtIn():!s?[]:builtIn().filter(k=>s.includes(k))),...yes].map(k=>names[k]).join(', ')||(s?'Nothing':'Everything, except '+mine.map(k=>names[k]).join(', '))};
const shareTicks=(s,own=[])=>`<div class="share-ticks">${builtIn().map(k=>[k,names[k]]).map(([k,v])=>`<label class="tick"><input type="checkbox" name="share" value="${k}" ${!s||s.includes(k)?'checked':''}><span>${H(v)}</span></label>`).join('')}${TYPES().filter(isOwn).map(k=>`<label class="tick"><input type="checkbox" name="share-own" value="${k}" ${own.includes(k)?'checked':''}><span>${typeMark(k)} ${H(names[k])} <i class="fit fit-off">Experimental</i></span></label>`).join('')}</div>${TYPES().some(isOwn)?'<p class="small muted">For a library you made yourself, they need version 4.0 too.</p>':''}<p class="small muted">${names.games&&feature('achievements')?'Games includes your achievements and Gamerscore. ':''}Entries you marked ${mark('lock')} private are never shown to anyone.</p>`;
const shareOf=form=>{const all=[...form.querySelectorAll('[name=share]')],on=all.filter(x=>x.checked);return on.length===all.length?null:on.map(x=>x.value)};
const ownOf=form=>[...form.querySelectorAll('[name=share-own]')].filter(x=>x.checked).map(x=>x.value);
const shareNew=()=>`<details class="share-new"><summary>What they’ll see: <b data-share-words>${H(shareWords(null))}</b></summary>${shareTicks(null)}</details>`;
document.addEventListener('change',e=>{if(!['share','share-own'].includes(e.target.name))return;const form=e.target.closest('form'),words=form?.querySelector('[data-share-words]');if(words)words.textContent=shareWords(shareOf(form),ownOf(form))});
document.addEventListener('submit',e=>{
 const form=e.target;if(!form.dataset?.friendShares)return;e.preventDefault();form.querySelector('.field-error').textContent='';
 busyButton(form.querySelector('[type=submit]'),async()=>{const r=await api(`/friends/${form.dataset.friendShares}/shares`,{method:'POST',body:JSON.stringify({shares:shareOf(form),own:ownOf(form)})});await loadFriendManager();toast(`${r.friend.name} sees: ${shareWords(r.friend.shares,r.friend.own)}`)});
});
function friendRow(f){
 const line=!f.linked&&f.invited?'Waiting for them to paste your code':f.online?'Online now':f.last_ok?'Last in touch '+agoText(f.last_ok):'Not connected yet';
 return `<div class="friend-row"><img src="${H(f.avatar)}" alt=""><div class="friend-row-text"><strong>${H(f.name)}</strong><span>${f.online?'<span class="online-dot"></span>':''}${H(line)}</span>${f.error?`<span class="friend-row-error">${H(f.error)}</span>`:''}</div>
 <div class="friend-row-actions">${f.invited&&!f.linked?`<button type="button" class="button button-secondary" data-friend-code="${f.id}">Copy code</button>`:''}${f.url?`<button type="button" class="button button-outline" data-friend-sync="${f.id}">Check now</button>`:''}${!f.invited?`<button type="button" class="button button-outline" data-friend-move="${f.id}" data-url="${H(f.url)}">New address</button>`:''}<button type="button" class="button button-danger" data-friend-remove="${f.id}" data-name="${H(f.name)}">Remove</button></div>
 <details class="friend-share"><summary>${H(f.name)} sees: <b data-share-now>${H(shareWords(f.shares,f.own))}</b> <span>Change</span></summary><form data-friend-shares="${f.id}">${shareTicks(f.shares,f.own)}<p class="small muted">They get the change the next time your dashboards talk, usually within a minute. What they already copied into their own library stays theirs.</p><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save</button></form></details></div>`;
}
// The Friends page until someone is linked.
function friendsStart(){
 const m=manager;if(!m)loadFriendManager();
 const waiting=(m?.friends||[]).filter(f=>!f.linked),part=(n,title,body)=>`<li><span class="help-num">${n}</span><div><strong>${title}</strong>${body}</div></li>`;
 return `<div id="friends-start">${heading('Get started with friends','See each other’s games, scores and collections. It takes a few minutes, once.','✦ — FRIENDS —')}
 ${waiting.length?`<section class="panel start-card"><h2>Nearly there</h2><p>You’ve made a code. Once your friend pastes it, they appear here.</p><div class="friend-rows">${waiting.map(friendRow).join('')}</div></section>`:''}
 <section class="panel start-card"><ol class="help-steps">
 ${part(1,'Your friend needs a copy too','<p>Send them the Your Media Dashboard installer. During setup, they choose <b>Yes</b> to friends. If they skipped it, it’s in their <b>Settings → You</b>, under <b>What’s switched on</b>.</p>')}
 ${part(2,'Decide who makes the code','<p>One of you makes a code, and the other pastes it. Making one takes a free sign-in, once. Pasting one takes nothing at all.</p>')}
 ${part(3,'Link up','<p>Choose your side:</p>')}</ol>
 ${!m||m.error?`<p class="small muted">${H(m?.error||'Loading…')}</p>`:`<div class="start-sides"><details ${state.friendSide==='theirs'?'open':''} data-side="theirs"><summary><b>My friend is making the code</b><span>Quickest. You only paste it.</span></summary><form id="friend-accept"><label for="friend-code-in">Paste the code they sent you</label><textarea id="friend-code-in" name="code" rows="3" required placeholder="MS1-…" spellcheck="false" autocomplete="off"></textarea>${shareNew()}<div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Connect</button></form></details>
 <details ${state.friendSide==='mine'?'open':''} data-side="mine"><summary><b>I’m making the code</b><span>One button. Free, and you don’t need a domain.</span></summary>${inviteSlot()}</details></div>`}</section>
 <section class="panel start-card"><h2>What friends see</h2><p>Your collection with covers and dates${feature('achievements')?', your achievements':''} and your guides. They can add an entry to their own library, and copy a guide unless you switch that off in <b>Settings → Friends</b>. Never your password or your files. Your notes stay private unless you allow them there too.</p><p>You choose the libraries for each friend, and any entry can be made private.</p></section></div>`;
}
function friendManager(){
 const m=manager;if(!m)return '<p class="small muted">Loading friends…</p>';
 if(m.error)return `<p class="field-error">${H(m.error)}</p>`;
 return `${lostNote()}${m.friends.length?`<div class="friend-rows">${m.friends.map(friendRow).join('')}</div>`:'<p class="small muted">No friends linked yet. One of you makes a code, the other pastes it.</p>'}
 <div class="friend-ways">
  <form class="friend-way" id="friend-accept"><h4>My friend sent me a code</h4><label for="friend-code-in">Invite code</label><textarea id="friend-code-in" name="code" rows="3" required placeholder="MS1-…" spellcheck="false" autocomplete="off"></textarea><p class="small muted">You need nothing else.</p>${shareNew()}<div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Connect</button></form>
  <div class="friend-way"><h4>I’ll send my friend a code</h4>${inviteSlot()}</div>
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
 const hours=i.type!=='books'&&Number(i.length)>0?`${fmt(Number(i.length))} ${Number(i.length)===1?'hour':'hours'}`:'',dates=[['start_date','Started'],['completed_date','Finished'],['stopped_date','Stopped']].filter(([k])=>i[k]).map(([k,word])=>`${word} ${labelDate(i[k])}`).join(' · '),same=allStatuses(i.type).includes(i.status)?i.status:statusFor(statusBase(i.status,i.status_like),i.type);
 const noGuide=!guide?'':own?.walkthrough_file?kept:!f.url?`${state.friendLibrary.friend_name} has no address of their own, so it can’t be fetched from here.`:f.copies===false?`${state.friendLibrary.friend_name} doesn’t share copies of walkthroughs.`:f.copies!==true?`${state.friendLibrary.friend_name} needs to update their dashboard to 1.11 first.`:'';
 $('#modal-root').innerHTML=`<div class="modal copy-modal" role="dialog" aria-modal="true" aria-label="Add to mine"><div class="modal-head"><div><div class="eyebrow">FROM ${who.toUpperCase()}</div><h2>${own?'Fill in':'Add'} ${H(i.title)}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div>
 <form id="friend-copy" data-id="${Number(i.id)}" data-status="${H(allStatuses(i.type).includes(same)&&!(own&&['Completed','Abandoned'].includes(statusBase(a.status)))?same:'')}">${own?'<p class="small">You have this already. Only what’s empty is filled in. Your status changes only if you pick another.</p>':''}
 <label class="tick together"><input type="checkbox" id="copy-all"><span><b>Import all</b><br><small>For something you did together: same status${hours?', hours':''}${dates?', dates':''} and the rest. Never their rating or notes.</small></span></label>
 <label for="copy-status">Status</label><select id="copy-status" name="status">${own?`<option value="" selected>Keep mine${a.status?` (${H(a.status)})`:''}</option>`:''}${allStatuses(i.type).map(s=>`<option value="${H(s)}" ${!own&&s==='Backlog'?'selected':''}>${H(s)}${s===same?` (same as ${who})`:''}</option>`).join('')}</select>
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
 you:[mark('user'),'You','Your name, password, and what’s switched on'],look:[mark('palette'),'Look','Dark mode, colours, statuses, and what your cards show'],friends:[mark('friends'),'Friends','Link up, and choose what each one sees'],phone:[mark('phone'),'Phone and other devices','Your dashboard on your phone or another computer, out of the house too'],
 connections:[mark('plug'),'Connections','Steam, artwork, and other services you use'],guides:[mark('style'),'Guides','What goes into the guides you make, and how they sound'],backups:[mark('archive'),'Backups','Save everything, import a list, sample data'],updates:[mark('update'),'Updates and uninstall','Your version, the control panel, and removing it']};
function settingsPage(){const p=state.profile,name=p.name==='My'?'':p.name;state.section??='you';
 const tick=(value,label,on,attr)=>`<label class="tick"><input type="checkbox" ${attr}="${value}" ${on?'checked':''}><span>${label}</span></label>`;
 const fold=(id,title,body)=>`<details class="settings-box wide-box fold" data-fold="${id}" ${state.folds?.[id]?'open':''}><summary><h3>${title}</h3></summary><div id="${id}">${body}</div></details>`;
 const inside={
 you:()=>`<div class="settings-box"><h3>${mark('user')} Your profile</h3><form id="profile-form"><div class="profile-edit"><img id="avatar-preview" src="${H(p.avatar)}" alt="Your avatar"><div><label class="button button-secondary" for="avatar-file">Choose a picture</label><input id="avatar-file" class="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp,image/gif">${p.has_avatar?' <button type="button" class="button button-outline" id="avatar-clear">Remove</button>':''}<p class="small muted">Optional. Your initial is used otherwise. A GIF keeps moving.</p><label class="tick"><input type="checkbox" id="avatar-still" ${(()=>{try{return localStorage.getItem('still-pictures')==='1'}catch{return false}})()?'checked':''}><span>Keep everybody’s moving pictures still on this device</span></label></div></div>
  <label for="profile-name">Your name</label><input id="profile-name" name="name" maxlength="40" required value="${H(name)}"><label for="profile-tag">Gamertag (optional)</label><input id="profile-tag" name="gamertag" maxlength="40" value="${H(p.gamertag)}" placeholder="What friends see instead of your name"><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save profile</button></form></div>
  <div class="settings-box"><h3>${mark('switches')} What’s switched on</h3><form id="feature-form"><p>Switching something off hides it. Nothing is deleted.</p>
  ${tick('achievements','<b>Achievements</b> and Gamerscore from your guides',feature('achievements'),'data-feature-tick')}${tick('friends','<b>Friends</b>: compare and browse each other’s collections',feature('friends'),'data-feature-tick')}
  <p class="tick-title">Libraries</p>${Object.entries(allNames).map(([k,v])=>tick(k,v,p.libraries.includes(k),'data-library-tick')).join('')}
  <div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save choices</button></form></div>
  <div class="settings-box wide-box" id="own-libraries"><h3>${mark('flask')} Your own libraries</h3>${ownSettings()}</div>
  <div class="settings-box wide-box" id="overlay-box"><h3>${mark('games')} Your Overlay</h3>${feature('overlay')?`<label class="tick switch-line"><input type="checkbox" id="overlay-switch" role="switch" ${p.overlay_off?'':'checked'}><span><b>Show Your Overlay</b><br>Your guides, pop-ups and the G badge on top of games.</span></label><p class="small muted">Turning it off closes it straight away, and it stays off until you turn it back on. Its own settings are inside it, under <b>Settings</b>.</p>${p.overlay_off?'':'<button type="button" class="button button-outline" data-control="overlay">Start it now</button> <span class="small muted">if it isn’t running</span>'}`:`<p>Your guides on top of the game you’re playing. It isn’t installed yet.</p>${feature('achievements')?'':'<p class="small muted">It’s made for achievements, and isn’t much use without them.</p>'}<p class="small muted">To add it, run <b>YourMediaDashboardSetup.exe</b> again and choose <b>Yes</b> on the overlay page.</p>`}</div>
  <div class="settings-box"><h3>${mark('lock')} Change your password</h3><p>At least 12 characters. Changing it signs you out everywhere, linked phones too. Don’t know the current one? On this PC, choose <b>Your Media Dashboard → Reset my password</b> in the Start menu.</p><form id="pw-form"><label for="pw-current">Current password</label><div class="pass"><input id="pw-current" type="password" name="current" required autocomplete="current-password"><button type="button" class="pass-show" data-pass="pw-current pw-new pw-again" aria-pressed="false">Show</button></div><label for="pw-new">New password</label><input id="pw-new" type="password" name="new" minlength="12" required autocomplete="new-password"><label for="pw-again">New password again</label><input id="pw-again" type="password" name="again" minlength="12" required autocomplete="new-password"><div class="field-error" id="pw-error"></div><button class="button button-primary" type="submit">Update password</button></form></div>
  <div class="settings-box"><h3>${mark('power')} Sign out</h3><p>Signs you out in this browser only.</p><button class="button button-outline" id="logout">${mark('power')} Sign out</button></div>`,
 look:()=>`<div class="settings-box wide-box" id="colours"><h3>${mark('palette')} Colours</h3>${colourSettings()}</div>
  ${feature('friends')?fold('feed-libraries',mark('news')+' What Latest unlocks shows',feedSettings()):''}
  ${fold('statuses',mark('label')+' Status colours, and statuses of your own',statusSettings())}${fold('cover-look',mark('image')+' Cover size and fit',coverSettings())}${fold('card-facts',mark('cards')+' What your cards show',cardSettings())}`,
 friends:()=>feature('friends')?`<div class="settings-box wide-box" id="friends"><h3>${mark('friends')} Your friends</h3><div id="friend-manager">${friendManager()}</div></div>
  <div class="settings-box wide-box"><h3>${mark('lock')} For all of them</h3><form id="privacy-form"><label class="tick"><input type="checkbox" name="share_notes" ${p.share_notes?'checked':''}><span>Let friends read my notes on entries</span></label><label class="tick"><input type="checkbox" name="share_guides" ${p.share_guides?'checked':''}><span>Let friends copy my walkthroughs. Copies start without your ticks.</span></label><div class="field-error" role="alert"></div><button class="button button-primary" type="submit">Save</button></form></div>`:`<div class="settings-box wide-box"><p>Friends are switched off. Compare scores and browse each other’s collections by switching them on under <button type="button" class="subtle-link" data-to="settings" data-at="feature-form">You</button>.</p></div>`,
 phone:()=>`<div class="wide-box">${phoneSection()}</div>`,
 connections:()=>`${names.games?`<div class="settings-box wide-box" id="steam-box"><h3>${mark('games')} Steam <i class="fit">Optional</i></h3>${steamSettings()}</div>`:''}
  <div class="settings-box wide-box" id="art-keys"><h3>${mark('image')} Artwork</h3>${artKeySettings()}</div>${names.movies||names.shows?`<div class="settings-box wide-box" id="watched-box">${watchedBox()}</div>`:''}<div class="settings-box wide-box" id="sources-box">${sourcesBox()}</div>${names.games?`<div class="settings-box wide-box" id="takes-box-settings"><h3>${mark('clock')} How long a game takes <i class="fit">Optional</i></h3>${takesSettings()}</div>`:''}`,
 guides:()=>`<div class="settings-box wide-box" id="guide-style"><h3>${mark('style')} Your guide style</h3>${guideSettings()}</div><div class="settings-box wide-box"><h3>Looking for a guide?</h3><p>Find one, make one, or add one you have.</p><button type="button" class="button button-primary" data-to="guides">Go to Guides</button></div>${names.games&&feature('achievements')?`<div class="settings-box wide-box" id="learn-box"><h3>${mark('learn')} Learning from your saves <i class="fit">Experimental</i></h3><label class="tick switch-line"><input type="checkbox" id="learn-saves" role="switch" ${p.learn_saves===false?'':'checked'}><span><b>Let guides learn while I play</b><br>Only for games where you turned on reading your save. Your dashboard notes what changes in it, so more can tick itself later. Off means nothing is noted or kept, for any game.</span></label><p class="small muted">It all stays on this PC. Nothing is ever shared by itself.</p><div id="learn-kept"></div></div>`:''}`,
 backups:()=>`<div class="settings-box wide-box" id="auto-backup">${backupBox()}</div><div class="settings-box"><h3>${mark('archive')} Back up your collection</h3><p>Entries, artwork, walkthroughs and progress in one file. Keep a copy on another drive. Friend links are not included, so re-link friends after a restore.</p><button class="button button-primary" id="export-full">↓ Download full backup</button><h3 style="margin-top:24px">${mark('file')} Export a list</h3><p>Titles, dates, ratings and notes, without artwork or walkthroughs. You can import the file into another dashboard.</p><label class="import-type">What to export <select id="export-what"><option value="all">Everything</option>${Object.keys(names).map(t=>[t,state.items.filter(i=>i.type===t).length]).map(([t,n])=>`<option value="${t}" ${n?'':'disabled'}>${t==='shows'?'TV shows':names[t]} (${fmt(n)})</option>`).join('')}</select></label><button class="button button-outline" id="export-data">↓ Export entry data only</button></div>
  <div class="settings-box"><h3>${mark('inbox')} Import a list</h3><p>Bring in your games, books, movies and shows from a CSV, Excel, JSON or ZIP file.</p><button class="button button-primary" data-to="import">Import a list</button></div>
  <div class="settings-box"><h3>${mark('movies')} Sample data</h3>${state.samples?.length?`<p>Your dashboard came with a few sample entries, so you can see how everything works.</p><button type="button" class="button button-primary" data-samples="remove">Remove the sample data</button>`:'<p>Want to see a full dashboard again? The samples are added next to your own entries, and one button takes them away.</p><button type="button" class="button button-outline" data-samples="add">Add the sample data</button>'}</div>`,
 updates:()=>`<div class="settings-box wide-box" id="updates"><h3>${mark('update')} Updates</h3>${updateSettings()}</div>
  <div class="settings-box wide-box"><h3>${mark('sparkles')} What’s new</h3><label class="tick"><input type="checkbox" id="tell-updates" ${p.tell_updates===false?'':'checked'}><span>Tell me on my home page when a new version is out</span></label><button type="button" class="button button-outline" data-news-all>See what changed in each version</button></div>
  <div class="settings-box wide-box" id="control"><h3>${mark('tool')} Change or uninstall</h3><p>Start, stop, change what’s installed, or remove everything. Uninstalling offers to save a backup first, and keeps your collection on this PC unless you tick the box to delete it.</p><div class="make-actions"><button type="button" class="button button-outline" data-control="panel">Open the control panel</button><button type="button" class="button button-danger" data-control="uninstall">Uninstall…</button></div><p class="small muted">Both open in a window on the PC where this is installed, and ask you before anything is removed.</p></div>
  <div class="settings-box wide-box"><h3>${mark('info')} About</h3><p><b>${fmt(state.items.length)}</b> entries, saved on this computer. No analytics, no accounts, no cloud.</p><p class="small muted">Facts come from Wikipedia, Wikidata and <a href="https://www.tvmaze.com/" target="_blank" rel="noopener noreferrer">TVmaze</a>. Artwork comes from Wikipedia, TVmaze, Open Library, SteamGridDB and TMDB, and belongs to its makers.</p><p class="small muted">${TMDB_CREDIT.replace(/<img[^>]*>/,state.profile.tmdb?m=>m:'')}</p></div>`};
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
const settingsHash=()=>{if(state.page==='settings')steps.to('#settings'+(state.section&&state.section!=='you'?'-'+state.section:''))};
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
 if(!u.newer)return `<p>You have version <b>${H(u.version)} (beta)</b>, the newest one.</p><button type="button" class="button button-outline" data-update-look>Check again</button>`;
 if(!u.ready)return `<p>Version <b>${H(u.latest)}</b> has just come out and is still being built. Look again in a few minutes.</p><button type="button" class="button button-outline" data-update-look>Check again</button>`;
 const news=ext(u.page,'What’s new');
 if(!u.can)return `<p>Version <b>${H(u.latest)}</b> is out. You have ${H(u.version)}. This copy wasn’t installed with the installer, so download it yourself.</p><p class="small">${news}</p>`;
 return `<p>Version <b>${H(u.latest)}</b> is out. You have ${H(u.version)}.</p>${u.here?`<button type="button" class="button button-primary" data-control="update">Update now</button><p class="small muted">Downloads it from GitHub and installs it in a window of its own. Your collection and every choice stay. This page is gone for a minute; refresh it afterwards.</p>`:'<p class="small muted">Open your dashboard on the PC where it’s installed to update it.</p>'}<p class="small">${news}</p>`;
}
async function lookForUpdate(fresh){
 try{update=await api('/update'+(fresh?'?fresh=1':''))}catch(e){update={error:e.message}}
 const box=$('#updates');if(box)box.innerHTML='<h3>'+mark('update')+' Updates</h3>'+updateSettings();const note=$('[data-set-note=updates]');if(note&&update.newer)note.innerHTML=`<b class="set-news">Version ${H(update.latest)} is out</b>`;
}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-update-look]');if(b){b.disabled=true;b.textContent='Looking…';lookForUpdate(true)}});

// ---- colour scheme: shown as you pick, saved when you let go
const lookNow=()=>state.profile.theme||state.profile.creator;
const MODES=[['light',mark('sun')+' Light'],['dark',mark('moon')+' Dark'],['auto','Same as my device']];
const modeButtons=()=>`<div class="mode-pick" role="radiogroup" aria-label="Light or dark">${MODES.map(([k,n])=>`<button type="button" role="radio" aria-checked="${state.profile.mode===k}" data-mode-pick="${k}">${n}</button>`).join('')}</div>`;
// Emoji, or drawn. Each button shows its own.
const iconStyles=()=>`<div class="mode-pick" role="radiogroup" aria-label="Icons">${[['emoji','Emojis',0],['drawn','Drawn',1]].map(([k,n,at])=>`<button type="button" role="radio" aria-checked="${state.profile.icon_style===k}" data-icons-pick="${k}">${['games','trophy','books'].map(m=>markIn(m,' keep')[at]).join(' ')} ${n}</button>`).join('')}</div>`;
document.addEventListener('click',async e=>{const b=e.target.closest?.('[data-icons-pick]');if(!b)return;const was=state.profile.icon_style,wear=style=>{document.documentElement.dataset.icons=style;document.querySelectorAll('[data-icons-pick]').forEach(x=>x.setAttribute('aria-checked',String(x.dataset.iconsPick===style)))};wear(b.dataset.iconsPick);
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({icon_style:b.dataset.iconsPick})}))}catch(x){wear(was);toast(x.message,true)}});
// The boxes you tick an episode off with: square, or round.
const tickStyles=()=>`<div class="mode-pick" role="radiogroup" aria-label="Episode ticks">${[['square','Squares'],['round','Circles']].map(([k,n])=>`<button type="button" role="radio" aria-checked="${state.profile.tick_style===k}" data-ticks-pick="${k}"><i class="tick-look ${k}" aria-hidden="true"></i> ${n}</button>`).join('')}</div>`;
document.addEventListener('click',async e=>{const b=e.target.closest?.('[data-ticks-pick]');if(!b)return;const was=state.profile.tick_style,wear=style=>{document.documentElement.dataset.ticks=style;document.querySelectorAll('[data-ticks-pick]').forEach(x=>x.setAttribute('aria-checked',String(x.dataset.ticksPick===style)))};wear(b.dataset.ticksPick);
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({tick_style:b.dataset.ticksPick})}))}catch(x){wear(was);toast(x.message,true)}});
function colourSettings(){const c=lookNow(),row=(k,label)=>`<label class="colour-row"><input type="color" data-colour="${k}" value="${H(c[k])}"><span><b>${label}</b><small>${H(c[k])}</small></span></label>`;
 return `<p class="tick-title">Light or dark</p>${modeButtons()}<p class="small muted">The whole dashboard follows, and so do your guides, your wishlist and the overlay. Each guide can still be given its own look: open it, then Options, Art and colours, Colours.</p><p class="tick-title">Icons</p>${iconStyles()}<p class="small muted">In the menu, on buttons and in headings. Emojis you picked yourself stay.</p>${names.shows?`<p class="tick-title">Episode ticks</p>${tickStyles()}<p class="small muted">On your home page and under Unwatched Episodes.</p>`:''}<p class="tick-title">Colour scheme</p>${row('main','Main colour')}${row('back','Background')}<p class="small muted">Shades are adjusted so text stays easy to read, so a background always comes out light, or dark in dark mode.</p>${iconNote()}<label class="tick"><input type="checkbox" id="guide-colours" ${state.profile.guide_colours?'checked':''}><span>Use these colours in my guides too</span></label><button type="button" class="button button-outline" id="colours-reset" ${state.profile.theme?'':'disabled'}>Return to creator’s</button>`}
let lookTimer=0;
function wearLook(theme,mode=state.profile.mode){
 document.documentElement.dataset.mode=mode;document.documentElement.style.colorScheme=mode==='auto'?'light dark':mode;
 const tag=theme?theme.main.slice(1)+'-'+theme.back.slice(1):'creator';
 document.querySelectorAll('link[rel="stylesheet"][href*=".css?"]').forEach(old=>{
  if(old.dataset.leaving)return;const url=new URL(old.href);if(url.searchParams.get('look')===tag&&(url.searchParams.get('mode')||'light')===mode)return;url.searchParams.set('look',tag);url.searchParams.set('mode',mode);
  const next=old.cloneNode();next.href=url.pathname+url.search;old.dataset.leaving='1';next.onload=next.onerror=()=>old.remove();old.after(next)});
}
const pickedLook=()=>Object.fromEntries([...document.querySelectorAll('[data-colour]')].map(x=>[x.dataset.colour,x.value]));
async function saveLook(theme){
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({theme})}));wearLook(state.profile.theme);
  const box=$('#colours');if(box)box.innerHTML='<h3>'+mark('palette')+' Colours</h3>'+colourSettings()}
 catch(e){wearLook(state.profile.theme);toast(e.message,true)}
}
document.addEventListener('input',e=>{if(!e.target.dataset?.colour)return;e.target.parentElement.querySelector('small').textContent=e.target.value;clearTimeout(lookTimer);lookTimer=setTimeout(()=>wearLook(pickedLook()),90)});
document.addEventListener('change',async e=>{const k=e.target.dataset?.feedLibrary;if(!k)return;const on=e.target.checked;
 const libraries=[...document.querySelectorAll('[data-feed-library]')].filter(x=>x.checked).map(x=>x.dataset.feedLibrary);
 try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({feed:{...state.profile.feed,libraries}})}))}catch(x){e.target.checked=!on;toast(x.message,true)}});
document.addEventListener('change',e=>{if(e.target.dataset?.colour){clearTimeout(lookTimer);saveLook(pickedLook())}});

async function saveMode(mode){applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({mode})}));wearLook(state.profile.theme);
 document.querySelectorAll('[data-mode-pick]').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.modePick===state.profile.mode)));paintModeButton()}
const darkNow=()=>state.profile?.mode==='dark'||(state.profile?.mode==='auto'&&matchMedia('(prefers-color-scheme:dark)').matches);
function paintModeButton(){const b=document.getElementById('mode-button');if(b){const d=darkNow();b.innerHTML=mark(d?'sun':'moon');b.title=d?'Light mode':'Dark mode';b.setAttribute('aria-label',b.title)}
 const m=document.querySelector('meta[name=theme-color]');if(m)m.content=darkNow()?'#1e1c18':(state.profile.theme||state.profile.creator||{back:'#fdf7ed'}).back}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-mode-pick],#mode-button');if(b)saveMode(b.dataset.modePick||(darkNow()?'light':'dark')).catch(x=>toast(x.message,true))});
document.addEventListener('change',async e=>{if(e.target.id!=='guide-colours')return;try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({guide_colours:e.target.checked})}))}catch(x){e.target.checked=!e.target.checked;toast(x.message,true)}});
matchMedia('(prefers-color-scheme:dark)').addEventListener?.('change',paintModeButton);

let pendingAvatar=null;
// A picture that moves is kept as it is: drawing it would only leave its first frame. The pages crop it to the middle.
const AVATAR_MOST=3*1024*1024;
async function moves(file){
 const b=new Uint8Array(await file.arrayBuffer()),at=n=>String.fromCharCode(...b.subarray(n,n+4));
 if(at(0)==='GIF8'){let n=0;for(let i=0;i<b.length-8&&n<2;i++)if(b[i]===0x21&&b[i+1]===0xf9&&b[i+2]===4&&b[i+7]===0)n++;return n>1}
 if(at(0)==='RIFF'&&at(8)==='WEBP')for(let i=12;i+8<b.length;){if(at(i)==='ANIM')return true;i+=8+(b[i+4]|b[i+5]<<8|b[i+6]<<16|b[i+7]<<24)+(b[i+4]&1)}
 return false;
}
const asData=file=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result);r.onerror=()=>no(Error('That picture could not be read.'));r.readAsDataURL(file)});
// Kept still for anybody who asked Windows for less movement, or who switched it off here.
const STILL='still-pictures',wantStill=()=>{try{if(localStorage.getItem(STILL)==='1')return true}catch{}return matchMedia('(prefers-reduced-motion: reduce)').matches};
document.addEventListener('load',e=>{
 const i=e.target;if(i?.tagName!=='IMG'||i.dataset.still||!/avatar/.test(i.getAttribute('src')||'')||!/^(\/|https?:|blob:|data:image\/(gif|webp))/.test(i.src)||!wantStill())return;
 try{const c=document.createElement('canvas'),s=Math.min(i.naturalWidth,i.naturalHeight,256)||1,k=s/Math.min(i.naturalWidth,i.naturalHeight);c.width=c.height=s;c.getContext('2d').drawImage(i,(s-i.naturalWidth*k)/2,(s-i.naturalHeight*k)/2,i.naturalWidth*k,i.naturalHeight*k);i.dataset.still='1';i.src=c.toDataURL('image/png')}catch{}
},true);
async function squareAvatar(file){
 if(!file.type.startsWith('image/'))throw Error('Choose a picture file.');
 if(await moves(file)){if(file.size>AVATAR_MOST)throw Error('That one is too big for a picture that moves. Try one under 3 MB.');return asData(file)}
 const url=URL.createObjectURL(file);
 try{const image=new Image();image.src=url;await image.decode();
  const canvas=document.createElement('canvas');canvas.width=canvas.height=512;const side=Math.min(image.naturalWidth,image.naturalHeight);
  canvas.getContext('2d').drawImage(image,(image.naturalWidth-side)/2,(image.naturalHeight-side)/2,side,side,0,0,512,512);
  return canvas.toDataURL('image/webp',.88).startsWith('data:image/webp')?canvas.toDataURL('image/webp',.88):canvas.toDataURL('image/png');
 }catch{throw Error('That picture could not be read.')}finally{URL.revokeObjectURL(url)}
}
document.addEventListener('change',e=>{if(e.target.id!=='avatar-still')return;try{localStorage.setItem(STILL,e.target.checked?'1':'0')}catch{}render()});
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
 if(shelfClick(e)||toolsClick(e)||steamClick(e)||lotsClick(e)||buildClick(e)||guideInClick(e))return true;
 const hit=s=>e.target.closest(s);let b;
 if(b=hit('[data-friend-pick]')){state.friendId=b.dataset.friendPick;state.friendLibrary=null;loadFriends().then(()=>{if(state.page==='friend-library')loadFriendLibrary();render()});return true}
 if(b=hit('#avatar-clear')){busyButton(b,async()=>{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({avatar_data:''})}));pendingAvatar=null;render()});return true}
 if(b=hit('[data-friend-code]')){busyButton(b,async()=>showCode((await api(`/friends/${b.dataset.friendCode}/code`)).code));return true}
 if(b=hit('[data-friend-sync]')){busyButton(b,async()=>{try{await api(`/friends/${b.dataset.friendSync}/sync`,{method:'POST',body:'{}'});toast('Up to date')}finally{await refreshFriends()}});return true}
 if(b=hit('[data-friend-move]')){const url=prompt('Your friend’s new address:',b.dataset.url);if(url)busyButton(b,async()=>{try{await api(`/friends/${b.dataset.friendMove}/address`,{method:'POST',body:JSON.stringify({url})});toast('Connected')}finally{await refreshFriends()}});return true}
 if(b=hit('[data-friend-remove]')){if(confirm(`Remove ${b.dataset.name}? They stop seeing your collection and you stop seeing theirs. You can link up again with a new code.`))busyButton(b,async()=>{await api('/friends/'+b.dataset.friendRemove,{method:'DELETE'});if(state.friendId===b.dataset.friendRemove)state.friendId='';await refreshFriends()});return true}
 if(b=hit('[data-control]')){busyButton(b,async()=>{await api('/control',{method:'POST',body:JSON.stringify({open:b.dataset.control})});toast({uninstall:'The uninstall window is opening',overlay:'Your Overlay is starting',update:'The update window is opening'}[b.dataset.control]||'The control panel is opening')});return true}
 if(b=hit('[data-side]>summary')){state.friendSide=b.parentElement.open?'':b.parentElement.dataset.side;return false}
 if(b=hit('#colours-reset')){busyButton(b,async()=>{await saveLook(null);toast('Back to the creator’s colours')});return true}
 if(b=hit('[data-jump]')){document.getElementById(b.dataset.jump)?.scrollIntoView({behavior:'smooth',block:'start'});return true}
 return false;
}
function suiteSubmit(e){
 const form=e.target,run=clubSubmit[form.id]?()=>clubSubmit[form.id](form):buildSubmit[form.id]?()=>buildSubmit[form.id](form):steamSubmit[form.id]?()=>steamSubmit[form.id](form):toolsSubmit[form.id]?()=>toolsSubmit[form.id](form):{
  'profile-form':async()=>{const f=new FormData(form),body={name:f.get('name'),gamertag:f.get('gamertag')};if(pendingAvatar)body.avatar_data=pendingAvatar;applyProfile(await api('/profile',{method:'POST',body:JSON.stringify(body)}));pendingAvatar=null;render();toast('Profile saved')},
  'feature-form':async()=>{const on=a=>[...form.querySelectorAll(`[${a}]:checked`)].map(x=>x.getAttribute(a)),libraries=on('data-library-tick'),f=on('data-feature-tick');
   if(!libraries.length)throw Error('Keep at least one library.');
   applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({libraries,features:{achievements:f.includes('achievements'),friends:f.includes('friends')}})}));
   takeItems(await api('/items'));state.friends=null;render();loadFriends();loadAchievements();toast('Choices saved')},
  'privacy-form':async()=>{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({share_notes:form.share_notes.checked,share_guides:form.share_guides.checked})}));toast('Saved')},
  'friend-accept':async()=>{const r=await api('/friends/accept',{method:'POST',body:JSON.stringify({code:form.code.value,shares:shareOf(form),own:ownOf(form)})});await refreshFriends();toast(r.friend.error?r.friend.error:`Linked with ${r.friend.name}`,Boolean(r.friend.error))},
  'friend-address':async()=>{await api('/friends/address',{method:'POST',body:JSON.stringify({url:form.url.value,open_port:form.open_port.checked})});await refreshFriends();toast('Address saved')},
  'friend-invite':async()=>{const want={name:form.name.value,shares:shareOf(form),own:ownOf(form)};if(!manager.url)return inviteStart(want);const r=await api('/friends/invite',{method:'POST',body:JSON.stringify(want)});await refreshFriends();showCode(r.code)}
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
 <article><h4>An open port</h4><p class="help-tag">Not encrypted</p><p>Forward TCP port <b>${manager?.port||8791}</b> on your router to this PC, tick the box in <b>Settings → Friends</b>, and allow it if Windows Firewall asks.</p><p>Your address: <code>http://YOUR-PUBLIC-IP:${manager?.port||8791}</code></p><p>Anyone on the route could read what you share. The other ways are safer.</p></article></div>`;
function helpPage(){
 const step=(n,title,body)=>`<li><span class="help-num">${n}</span><div><strong>${title}</strong><p>${body}</p></div></li>`;
 const parts=[['help-start','First steps'],['help-home','Your home page'],...(names.games?[['help-guides','Guides'],['help-steam','Steam']]:[]),...(names.shows?[['help-episodes','Episode guides']]:[]),...(feature('friends')?[['help-friends','Connect a friend']]:[]),['help-next','What next?'],['help-clubs','Challenges'],...(feature('overlay')?[['help-overlay','Your Overlay']]:[]),...(feature('gamevault')?[['help-vault','Your Wishlist']]:[]),['help-away','Use it away from home'],['help-safe','Keep it safe']];
 return `${heading('How to use','Everything in one place. Start at the top, or jump to what you need.','✦ — A QUICK TOUR —')}
 <div class="help-jumps">${parts.map(([id,label])=>`<button type="button" class="ach-period-button" data-jump="${id}">${label}</button>`).join('')}</div>
 <section class="panel help-part" id="help-start"><h2>First steps</h2><ol class="help-steps">
 ${step(1,'Add something','Press <b>'+mark('plus')+' Add entry</b>, type its name and pick it from the list. The details and the cover fill in by themselves, without any setup. Then say where you are with it. Something that isn’t in the list can be added just as you typed it. A free SteamGridDB or TMDB key gives you sharper ones; add them in <b>Settings → Connections</b>. Already have a spreadsheet? On a library page, choose <b>From a spreadsheet</b> under <b>Add games</b>.')}
 ${step(2,'Set the status','Whatever is <b>In-Progress</b> appears on your home page. <b>Up Next</b> is your queue. <b>Backlog</b> is what you have but haven’t started, and your waiting list is what you’d like to get to one day: <b>Wishlist</b> for games, <b>Watchlist</b> for films and shows, <b>Reading List</b> for books. Those show up on your <button type="button" class="subtle-link" data-to="calendar">Calendar</button> when they have a release date. <b>Completed</b> with a date feeds your charts and yearly rewind. The rest, and one of your own, are under <b>More…</b>. Colours are in <b>Settings → Look</b>.')}
 ${step(3,'Got a whole list?','On a library page, press <b>Add games</b> (or books, movies, shows) and choose <b>Several at once</b>. Type or paste the titles, one per line. For a long show, tick the seasons you want, or all of them. Each one gets the first cover that is found, and you can change any of them later.')}
 ${step(4,'Sort it your way','Add <b>categories</b> while editing, such as Cosy or Lent out, and they show next to the status. <b>My categories</b> has a page for each, where you can give it a colour. To change or delete lots at once, press <b>Filters</b> on a library page, then <b>Select several</b>.')}
 ${step(5,'Look back','<b>Yearly rewind</b> gathers everything you finished in a year. <b>Memory of the day</b> on your home page brings back something you completed.')}</ol></section>
 <section class="panel help-part" id="help-home"><h2>Your home page</h2><p><b>Current Rotation</b> is everything you have on the go. Pick a library above the cards.</p><ol class="help-steps">${step(1,'Make it yours','Press <b>Arrange this page</b>. Every part has a switch, and you drag them into the order you like. What’s off isn’t looked up either.')}${step(2,'Hide a title','Under <b>Arrange this page</b>, press <b>Which ones</b> next to Current Rotation, then <b>Titles</b>. Untick what you don’t want to see. Its status doesn’t change.')}${step(3,'Choose what the cards show','In the same place, press <b>Cards</b>: start dates, hours or pages, progress, your rating and more. You can add one of your own categories there too.')}</ol></section>
 ${names.games?`<section class="panel help-part" id="help-guides"><h2>Get a guide for a game</h2><p>Open <button type="button" class="subtle-link" data-to="guides">Guides</button>, pick a game, and choose. <b>Automatic</b> gets you one that ticks itself. <b>Manual</b> has the ones you tick yourself: one somebody made, or one you make with or without AI. When there’s one ready, <b>Use it as it is</b>, or press <b>Change it</b> to take achievements out, put others in or change the voice. Then it asks if you fancy some dares: small, silly things to do while you play. They never touch your score, and any guide can have them: press <b>Add or change dares</b> in the game’s own window.</p><h3>Make one with your AI</h3><p>The guide builder is a set of instructions for an AI assistant. It researches a game and builds you a checklist page${feature('achievements')?' with its own 1000 G of achievements':''}. It runs on your own AI plan and counts towards its limits; bigger games use more. AI makes mistakes, so expect to correct a few things.</p>
 <p><button type="button" class="button button-primary" data-to="make">Make a guide</button></p><ol class="help-steps">
 ${step(1,'Name the game','Open <b>Make a guide</b>, type the game and your platform, and choose your AI. The page says how they differ. Claude is the best fit. Someone may have made it already: look in <button type="button" class="subtle-link" data-to="find-guide">Find a guide</button> first.')}
 ${step(2,'Hand it over','Press the <b>Open</b> button. Paste the guide builder into a new chat, then the message, and press Enter. The page shows each step.')}
 ${step(3,'Save the result','A big game can take several chats; your AI gives you a line to paste into the next one. At the end, download the file that ends in <b>-tracker.html</b>, or press <b>Copy</b> on the code.')}
 ${step(4,'Add it to your dashboard','Save the file, then open <button type="button" class="subtle-link" data-to="add-guide">Guides → Add a guide I’ve already got</button>. It finds the file by itself. If you got a page of code instead, copy it and paste it there. You never need to open the file.')}
 ${step(5,'Give it artwork','With a SteamGridDB key in <b>Settings → Connections</b>, this happens when you upload the guide. To choose the pictures yourself, open the guide and press <b>Options → Art and colours</b>. There’s <b>Find art</b>, and <b>Import art</b> for your own files. There you can also drag the logo, move and blur the wallpaper, and put a spotlight on the character. <b>Colours</b> gives a guide dark mode or colours of its own.')}
 ${step(6,'Play',`Press <b>Open guide</b> and tick things off. Progress saves by itself${feature('achievements')?' and your Gamerscore updates':''}. Always open it from here, not from the file on your disk.`)}
 ${step(7,'Start again','Playing it a second time? In the guide, press <b>Options → Start again</b>. It wipes what’s ticked. If the guide reads your save, start a new game: your dashboard waits for your next save and carries on by itself. For Steam and RetroAchievements, it says what you need to reset there. Changed your mind? <b>Go back to before</b> is in the same place.')}</ol>${feature('achievements')?`<h3>Guide builder mode <i class="fit exp">Experimental</i></h3><p>For a guide that ticks itself from your save. Download a backup first. It’s new and may have bugs.</p><ol class="help-steps">${step(1,'Start it','Press <b>Guide builder mode</b> under <button type="button" class="subtle-link" data-to="guides">Guides</button>, or choose <b>My save ticks it</b> when you make a guide. Then start the game and pick it in your overlay.')}${step(2,'Add a catalogue','A list of everything in the game, from your AI or your own. It becomes your checklist. Then say if it’s a <b>New game</b> or you’re <b>Carrying on</b>. You can also just play, without a list.')}${step(3,'Tick what you did','After each save, tick it or count it up. What your save points at is at the top. Add anything that’s missing yourself.')}${step(4,'Build it','<b>What can tick so far</b> shows what’s proven. Press <b>Build my guide</b> when you like, and it goes back to normal once you turn the guide on.')}</ol>`:''}
 ${feature('achievements')?`<p class="small muted"><b>Who does the ticking?</b> With <b>custom achievements</b>, you do: tick each thing off by hand. With <b>Steam’s achievements</b>, they tick themselves as you unlock them, but only the ones in your guide, and only once Steam is connected.</p>`:''}
 <p class="small muted"><b>No AI?</b> <button type="button" class="subtle-link" data-to="build">Build without AI</button> makes a simpler guide on your own PC: from an official achievement list, a walkthrough you paste, or ones you write.</p>
 <p class="small muted"><b>Rather make up your own story?</b> Choose <b>Sandbox Mode</b>. It gives you ideas as a loose path or a plain list, in any order, and cheats count.</p>
 <p class="small muted">What goes into your guides and how they sound is set in <button type="button" class="subtle-link" data-to="settings" data-at="guides">Settings → Guides</button>.</p>
 <p class="small muted">You can upload a newer version of a guide at any time. Your progress and artwork stay. Changing a guide you have is easier than starting a new one: give the file to your AI and say what you want different.</p></section>`:''}
 ${names.games?`<section class="panel help-part" id="help-steam"><h2>Steam <i class="fit">Optional</i></h2><p>Bring in your Steam games with the hours you’ve played, and let guides tick themselves. You pick each game, nothing you wrote is replaced, and one button undoes it.</p><p><b>No website? No problem.</b> Steam’s key form asks for a domain name. Type <b>localhost</b>, which just means this computer.</p>${steamPromise()}<p><button type="button" class="button button-outline" data-to="steam">Add from Steam</button></p></section>`:''}
 ${names.shows?`<section class="panel help-part" id="help-episodes"><h2>Episode guides for shows</h2><p>One page with every episode, its date and a short description. No AI needed.</p><ol class="help-steps">${step(1,'Make one','Press <b>'+mark('plus')+' Episode guide</b> on a show you’re watching, or open any show in your library and press <b>Add an episode guide</b>. The show is looked up for you.')}${step(2,'Tick as you watch','Joining in halfway? Tick the one you’re on, and it offers to tick the ones before it.')}${step(3,'See what’s next','Your home page shows how far you are. When the next one is out, tick it there and it’s marked in the guide too. <b>Shows</b> also has a <b>Calendar</b> with every date, and <b>Unwatched Episodes</b> with the next one of each show. New episodes are looked for once a day; change that under the calendar.')}</ol><p class="small muted"><b>It may contain inaccuracies.</b> The facts come from TVmaze, with some descriptions from Wikipedia, both written by volunteers. If a date matters to you, check it yourself.</p><p><button type="button" class="button button-outline" data-to="episodes">Make an episode guide</button></p></section>`:''}
 ${feature('friends')?`<section class="panel help-part" id="help-friends"><h2>Connect a friend</h2><p>You both run your own copy. One of you makes a code, and the other pastes it. You can link as many as 50 friends, one code each.</p>
 <ol class="help-steps">${step(1,'Make a code','On your PC, open <button type="button" class="subtle-link" data-to="settings" data-at="friends">Settings → Friends</button>, type your friend’s name and press <b>Make a code</b>.')}${step(2,'Sign in and allow it, once','The first time, Tailscale opens in your browser. Sign in with Google, Microsoft, Apple or GitHub, then allow the address. If you use your dashboard on your phone, that’s done already.')}${step(3,'Send the code','To that friend, privately. They paste it into their own <b>Settings → Friends</b>. They need nothing else.')}</ol>
 <p>Friends only reach what you share with them, and every request is signed. Your dashboard itself stays closed.</p>
 <details class="help-more"><summary>Use your own domain or an open port instead</summary>${addressWays()}</details>
 <h3>What friends see</h3><p>Your games${names.books?', other libraries':''}, covers, completion dates${feature('achievements')?', achievements':''} and your walkthroughs. Never your password or files. Notes stay private unless you allow them in <b>Settings → Friends</b>.</p><h3>Tick something off together</h3><p>Open a game, show or movie and press <b>${mark('both')} FriendSync</b>. Once your friend accepts, what one of you ticks is ticked for both. Only in that one thing. Unticking goes along too, but nobody can take away what the other did themselves. You can be asked first, undo what they ticked, and stop at any time. For games you both need the very same guide, and your friend can take yours.</p><h3>Choose what each friend sees</h3><p>Under <b>Settings → Friends</b>, press <b>Change</b> next to a friend and untick the libraries you’d rather keep to yourself. To hide one thing from everyone, open it and press <b>Make private</b>, or use <b>Filters → Select several</b> for a lot at once. It also leaves your shared Gamerscore.</p><h3>Add to mine</h3><p>See something you like? Open it on your friend’s dashboard and press <b>${mark('plus')} Add to mine</b>. You choose what comes along: details, cover, notes if they share them, and a copy of the walkthrough that starts from zero. Did you play or watch it together? <b>Import all</b> brings the same status, hours and dates too, never their rating. If you have it already, only what’s empty is filled in. You can stop friends copying your walkthroughs in <b>Settings → Friends</b>.</p><p class="small muted">If only one of you has an address, that person can’t open the other’s walkthroughs. Everything else works both ways.</p></section>`:''}
 <section class="panel help-part" id="help-next"><h2>What next?</h2><p>Can’t decide? <button type="button" class="subtle-link" data-to="what-next">Open What next?</button> and say what you’re in the mood for. It suggests something from your Watchlist, your Reading List, or for games your backlog, and says why. It can also pick at random, or write a prompt that asks your AI for something new. Paste its answer there, and say for each title whether it’s for later, done already, or not for you.</p></section>
 <section class="panel help-part" id="help-clubs"><h2>Challenges</h2><p>Clubs, contests and personal challenges, for any library.</p><ol class="help-steps">${step(1,'Start one','Open <button type="button" class="subtle-link" data-to="championships">Challenges</button> and press <b>New challenge</b>. Pick a starting point, and change what you like: the library, what counts, how long, and the titles.')}${step(2,'Everyone accepts','A challenge for yourself starts straight away. Friends get an invitation, and only count once they accept. They need version 5.0 or newer, or 3.0 for a Gamerscore championship.')}${step(3,'Finish things','Mark something as finished, with its date, and it counts by itself.')}</ol><p class="small muted">Everything goes through the PC of whoever started it. While that’s off, everyone sees the last standings.</p></section>
 ${feature('overlay')?`<section class="panel help-part" id="help-overlay"><h2>Your Overlay</h2><ol class="help-steps">
 ${step(1,'Set it up','The first time you play a game, Your Overlay offers to set itself up. To do it sooner, press <b>Ctrl + Shift + G</b>. It opens your dashboard by itself, with no password to type.')}
 ${step(2,'Run your game in borderless or windowed mode','True exclusive full screen hides every overlay.')}
 ${step(3,'Tell it which game it is','When a new full-screen program starts, it asks which walkthrough goes with it, and opens that one by itself from then on. Not a game? Say so once, and it never asks there again. Browsers, Netflix and other video apps are left alone from the start. Change any of it in the overlay’s own <b>Settings</b>. Is a pop-up in the way in one game? Open those settings while you play it, and choose <b>Only in</b> that game above a position.')}
 ${step(4,'Play','<b>Ctrl + Shift + G</b> (or View + Menu on a controller) shows and hides the overlay. <b>Ctrl + Shift + X</b> dismisses pop-ups. <b>Ctrl + Shift + B</b> brings out the G bar or puts it away. Unlocks'+(feature('friends')?', yours and your friends’,':'')+' pop up over the game.')}</ol>
 <p class="small muted">The overlay can pause a game while it is open, so your controller doesn’t reach it. That is off for every game, until you turn it on for one in the overlay’s settings. Only do that for single-player games. Games found to have anti-cheat are never paused. While you have the overlay, a guide’s own pop-ups start switched off, so nothing shows twice. The switch is in the guide’s settings. To turn the whole overlay off, use the switch in <button type="button" class="subtle-link" data-to="settings" data-at="overlay-box">Settings → You</button>.</p>${names.games&&feature('achievements')?`<h3>No double pop-ups</h3>${steamQuiet()}${retroQuiet()}`:''}</section>`:''}
 ${feature('gamevault')?`<section class="panel help-part" id="help-vault"><h2>Your Wishlist</h2><p>A wishlist that scores each deal against the game’s own price history. Open it from the menu on the left; it has its own password. You choose the currency for its prices when you first open it, out of 36, and can change it with the button at the top. <b>Back to dashboard</b> at the top brings you back here.</p><ol class="help-steps">${step(1,'Connect price history',`Create a key at ${ext('https://steamidx.com/','Steam Index')} and paste it into its Settings. Without a key you still get current Steam and GOG prices.`)}${step(2,'Add games','Search by title, or paste a Steam store address.')}${step(3,'Spend today','Give it a budget and it picks the best-value basket.')}</ol></section>`:''}
 <section class="panel help-part" id="help-away"><h2>Use it away from home</h2><p><b>To begin with, only the PC it’s installed on can open your dashboard.</b> You can change that, whether or not you link up with friends. Your PC has to be on and awake.</p>
 <ol class="help-steps">${step(1,'Press the button','On this PC, press <b>'+mark('phone')+' Use it on another device</b> at the top, or open <button type="button" class="subtle-link" data-to="settings" data-at="phone">Settings → Phone</button>.')}${step(2,'Sign in and allow it, once','Tailscale opens in your browser. Sign in with Google, Microsoft, Apple or GitHub, then allow the address.')}${step(3,'Scan the code','Point your phone’s camera at it and tap the link. Nothing to install on your phone, and no password to type.')}</ol>
 <p>Only devices that scanned your code get in. Anyone else sees a page saying their device isn’t linked, and nothing about you. Remove a phone on the same page.</p>
 <h3>Other ways</h3><div class="help-cards"><article><h4>Nothing public at all</h4><p class="help-tag">Free, with an app on your phone</p><p>Install Tailscale on this PC and on your phone, with the same account. On this PC, open Terminal as administrator and run:</p><code>tailscale serve --bg --https=8443 ${ownPort()}</code><p>Open the address it prints on your phone, with <b>:8443</b> at the end. Only your own devices can. Type <b>serve</b>, not funnel, which would show your login page to everyone.</p></article>
 <article><h4>From any browser</h4><p class="help-tag">With your own domain</p><p>Make a second hostname in your Cloudflare tunnel, such as <b>dashboard.example.com</b>, for <b>http://localhost:${ownPort()}</b>. First put Cloudflare Access in front of it, for your own email address only. Keep it separate from your friends address.</p></article></div>
 <p class="small muted">Only on the PC itself: finding guides in your Downloads, opening your AI app, Your Overlay and uninstalling. ${ext(BASICS+'#your-dashboard-on-your-phone','Step by step')}</p></section>
 <section class="panel help-part" id="help-safe"><h2>Keep it safe</h2><p>Download a full backup from <b>Settings → Backups</b> now and then, and always before you update or move PC. In your Start menu, the <b>Your Media Dashboard</b> folder has everything: your dashboard, Your Overlay, Your Wishlist, <b>Update</b>, and a <b>Control panel</b> that starts, stops and uninstalls. If you closed something, start it again from there.</p></section>`;
}
// ---- what guides learnt from saves: one switch for every game, and a way to throw it all out
async function learnKept(){
 const box=$('#learn-kept');if(!box||box.dataset.asked)return;box.dataset.asked='1';
 try{const k=await api('/guides/learning');if(k.games)box.innerHTML=`<p>It has notes for ${k.games} ${k.games===1?'game':'games'}, ${Math.max(1,Math.round(k.room/1048576))} MB in all.</p><button type="button" class="button button-outline" id="learn-forget">Forget all of it</button>`}catch{}
}
new MutationObserver(learnKept).observe(document.documentElement,{childList:true,subtree:true});
document.addEventListener('change',async e=>{if(e.target.id!=='learn-saves')return;const on=e.target.checked;try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({learn_saves:on})}));toast(on?'Guides learn while you play':'Learning is off for every game')}catch(x){e.target.checked=!on;toast(x.message,true)}});
document.addEventListener('click',async e=>{if(!e.target.closest('#learn-forget')||!confirm('Forget everything that was learnt about your saves, for every game? The copies and the notes are deleted from this PC. Your guides and ticks stay.'))return;try{await api('/guides/learning',{method:'POST',body:JSON.stringify({forget:true})});$('#learn-kept').innerHTML='<p>Nothing is kept.</p>';toast('Forgotten')}catch(x){toast(x.message,true)}});
