/* Your Media Dashboard: clubs, contests and personal challenges. The rules and the counting are in rooms.py; this draws them.
   Championships in Gamerscore (clubs.js) share the page. */
'use strict';
const rooms={data:null,error:'',open:'',edit:null,write:'',draft:null,step:''};
async function loadRooms(){
 const before=JSON.stringify(rooms.data);try{rooms.data=await api('/challenges');rooms.error=''}catch(e){rooms.error=e.message}
 if(before===JSON.stringify(rooms.data))return;roomsRefresh();
}
function roomsRefresh(){
 if(state.page==='championships'&&!rooms.edit&&!clubs.edit&&!rooms.write&&!$('#room-pick-form')?.dataset.touched&&$('#modal-root').classList.contains('hidden')){const y=scrollY;render();window.scrollTo({top:y})}
 else if(state.page==='home'){const el=$('#rooms-home');if(el)el.innerHTML=roomsHome();const b=$('#club-banner');if(b)b.innerHTML=clubBanner()+roomBanner()}
}
// Looked at again when you come back to it, because finishing something changes the score.
let roomsAt=0;
const roomsSoon=()=>{if(Date.now()-roomsAt>4000){roomsAt=Date.now();loadRooms()}};
const roomPost=async body=>{const r=await api('/challenges',{method:'POST',body:JSON.stringify(body)});rooms.data=r;return r};
const roomsIn=()=>(rooms.data?.rooms||[]).filter(r=>r.answer==='yes'),roomsAsked=()=>(rooms.data?.rooms||[]).filter(r=>!r.mine&&!r.answer);
const roomPic=(r,cls='')=>r.pic?`<img class="club-pic ${cls}" src="${H(r.pic)}" alt="">`:`<span class="club-pic ${cls}" aria-hidden="true">${H(r.icon)}</span>`;
const roomLibs=r=>r.types[0]==='own'?r.own.name:r.types.length===4?'Everything':r.types.map(t=>allNames[t]).join(', ').replace(/, ([^,]*)$/,' and $1');
const roomKind=r=>rooms.data.kinds[r.kind][0];
// What a number means here: "3 books", "12.5 hours", "740 G".
function roomThings(r,n){
 if(r.unit)return r.unit==='G'?'G':n===1?r.unit.replace(/ies$/,'y').replace(/s$/,''):r.unit;
 if(r.kind==='unlocks')return n===1?'achievement':'achievements';
 if(r.types[0]==='own')return (n===1?r.own.one||r.own.name:r.own.name).toLowerCase();
 const one={games:'game',books:'book',movies:'film',shows:'show'}[r.types[0]];return r.types.length>1?(n===1?'thing':'things'):n===1?one:one+'s';
}
const roomAmount=(r,milli)=>{const n=Math.round(milli/100)/10;return `${fmt(n)} ${roomThings(r,n)}`};
const roomKey=k=>/W/.test(k)?`Week ${+k.slice(6)}, ${k.slice(0,4)}`:/-/.test(k)?new Date(k+'-15T12:00:00').toLocaleDateString('en-GB',{month:'long',year:'numeric'}):k==='all'?'':k;
const roomWhen=r=>r.every?`Every ${r.every}${r.end?` until ${labelDate(r.end)}`:''}`:r.start&&r.end?(r.start.slice(5)==='01-01'&&r.end.slice(5)==='12-31'&&r.start.slice(0,4)===r.end.slice(0,4)?'All of '+r.start.slice(0,4):`${labelDate(r.start)} to ${labelDate(r.end)}`):r.start?`Since ${labelDate(r.start)}`:r.end?`Until ${labelDate(r.end)}`:'No end date';
const roomGoal=r=>r.mode==='club'?(r.pick==='turns'?'You take turns to pick':'The host picks'):r.goal==='most'?(r.kind==='longest'?'The longest one wins':'The most wins'):r.goal==='first'?`First to ${roomAmount(r,r.target*1000)} wins`:`${r.mode==='solo'?'Aim for':'Everyone aims for'} ${roomAmount(r,r.target*1000)}`;
const roomFace=(r,pid)=>clubFace(r.players.find(p=>p.pid===pid)||{name:'?'});
const roomName=(r,pid)=>pid===r.you?'You':r.players.find(p=>p.pid===pid)?.name||'Somebody';

// ------------------------------------------------------------------ the page, shared with the championships
const roomsTop=()=>heading('Challenges','Clubs, contests and personal challenges, by your own rules. For any library.','✦ — GAME ON —',rooms.edit||rooms.step?'':'<div class="heading-actions"><button type="button" class="button button-primary" data-room-new>'+mark('plus')+' New challenge</button></div>');
function challengesPage(){
 if(clubs.edit||clubs.open&&clubs.data?.clubs.some(c=>c.id===clubs.open&&c.answer==='yes'))return clubsPage();
 if(!rooms.data){loadRooms();return roomsTop()+(rooms.error?`<p class="field-error">${H(rooms.error)}</p>`:'<p class="guide-look"><i aria-hidden="true"></i>Loading…</p>')}
 if(feature('friends')&&!clubs.data)loadClubs();
 if(rooms.step==='choose')return roomsTop()+roomStart();
 if(rooms.edit)return roomsTop()+roomForm();
 const one=rooms.data.rooms.find(r=>r.id===rooms.open&&r.answer==='yes');if(one)return one.mode==='club'?roomClub(one):roomContest(one);
 const mine=roomsIn(),cups=feature('friends')?(clubs.data?.clubs||[]):[],inCups=cups.filter(c=>c.answer==='yes'),said=rooms.data.rooms.filter(r=>r.answer==='no'),no=cups.filter(c=>c.answer==='no'),live=mine.filter(r=>!r.over),past=mine.filter(r=>r.over);
 return `${roomsTop()}${roomsAsked().map(roomInvite).join('')}${invited().map(clubInvite).join('')}
 ${live.length||inCups.length?`<div class="club-cards">${live.map(roomCard).join('')}${inCups.map(clubCard).join('')}</div>`:roomsAsked().length||invited().length?'':`<section class="panel make-part"><h2>Nothing on yet</h2><p>Pick a starting point, and change whatever you like about it.</p></section>${roomStart()}`}
 ${past.length?`<details class="unw-more"><summary>Finished (${fmt(past.length)})</summary><div class="club-cards">${past.map(roomCard).join('')}</div></details>`:''}
 ${said.length||no.length?`<details class="unw-more"><summary>Turned down (${fmt(said.length+no.length)})</summary>${said.map(roomInvite).join('')}${no.map(clubInvite).join('')}</details>`:''}`;
}
function roomStatus(r){
 if(r.soon)return `Starts ${labelDate(r.start)}`;
 if(r.mode==='club'){const now=r.rounds.find(x=>x.key===r.now);return r.over?'Finished':!now?'Waiting for '+H(r.host)+'’s dashboard':now.pick?H(now.pick.title):now.by===r.you?'It’s your turn to pick':`${H(roomName(r,now.by))} ${now.by?'is picking':''}`}
 const me=r.now.board.find(p=>p.pid===r.you),top=r.now.board[0];if(!me)return 'Waiting for '+H(r.host)+'’s dashboard';
 if(r.mode==='solo')return `${fmt(Math.round(me.score/100)/10)} of ${roomAmount(r,r.target*1000)}`;
 if(r.now.board.length<2)return 'Waiting for the others to accept';
 if(!top.score)return 'Nobody has scored yet';
 return me.place===1?r.now.board.filter(p=>p.place===1).length>1?'You share first place':r.now.over?'You won!':'You’re in the lead':`You’re ${ordinal(me.place)}. ${H(top.name)} ${r.now.over?'won':'leads'}`;
}
const roomBar=(r,score)=>`<span class="room-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(100,Math.round(score/r.target/10))}" aria-label="How far you are"><i style="width:${Math.min(100,score/r.target/10)}%"></i></span>`;
const roomMine=r=>r.now?.board?.find(p=>p.pid===r.you)?.score||0;
const roomCard=r=>`<button type="button" class="club-card" data-room-open="${r.id}">${roomPic(r)}<b>${H(r.name)}</b><small>${r.mode==='club'?`Club · ${H(roomLibs(r))}`:`${r.mode==='solo'?'Just me':roomKind(r)} · ${H(roomLibs(r))}`} · ${H(roomWhen(r))}</small><span>${roomStatus(r)}</span>${r.target&&r.mode!=='club'&&!r.soon?roomBar(r,roomMine(r)):''}</button>`;
function roomInvite(r){
 const what=r.mode==='club'?'which picks you’ve finished, with your star rating and what you write about them here':r.kind==='score'||r.kind==='unlocks'?'how much you earned on each day':`the title, date and ${r.unit?'length':'day'} of what you finish in ${H(roomLibs(r))}`.replace('date and day','date'),own=r.types[0]==='own',mine=TYPES().filter(isOwn);
 return `<section class="panel club-invite">${roomPic(r,'big')}<div><div class="eyebrow">${r.changed?'THE RULES HAVE CHANGED':`${H(r.host).toUpperCase()} INVITES YOU`}</div><h2>${H(r.name)}</h2><p>${r.mode==='club'?'A club':'A contest'} for <b>${H(roomLibs(r))}</b>. ${roomGoal(r)}. ${H(roomWhen(r))}. With ${r.players.filter(p=>p.pid!==r.you).map(p=>H(p.name)).join(', ')}.</p>${r.mode==='club'&&r.rounds.find(x=>x.when==='now')?.pick?`<p>Right now it’s <b>${H(r.rounds.find(x=>x.when==='now').pick.title)}</b>.</p>`:''}${r.titles.filter(Boolean).length||r.last?`<p class="small">${r.titles[0]?`The winner is called “${H(r.titles[0])}”.`:''}${r.last?` Last place is called “${H(r.last)}”.`:''}</p>`:''}
 ${own&&r.answer!=='no'?(mine.length?`<label class="import-type">Which of your libraries is it? <select id="room-lib-${r.id}">${mine.map(t=>`<option value="${t}" ${names[t].toLowerCase()===r.own.name.toLowerCase()?'selected':''}>${typeMark(t)} ${H(names[t])}</option>`).join('')}</select></label>`:`<p><b>You need a library for ${H(r.own.name)} first.</b> <button type="button" class="subtle-link" data-to="new-library">Make one</button></p>`):''}
 <p class="small muted">If you accept, everyone in it sees your name and picture, and ${what}. That’s also the case if you don’t normally share ${r.types.length>1?'those libraries':'that library'}. Private entries stay out, and if ${H(r.host)} changes what counts, you’re asked again. You can leave at any time.</p>
 <div class="make-actions"><button type="button" class="button button-primary" data-room-yes="${r.id}" ${own&&!mine.length?'disabled':''}>Accept</button>${r.answer==='no'?'':`<button type="button" class="button button-outline" data-room-no="${r.id}">No thanks</button>`}</div></div></section>`;
}
const roomActions=r=>`<div class="club-actions"><label class="tick switch-line"><input type="checkbox" role="switch" data-room-home="${r.id}" ${r.home?'checked':''}><span>Show it on my home page</span></label>${r.mine?`<button type="button" class="button button-outline" data-room-edit="${r.id}">Change</button><button type="button" class="button button-danger" data-room-delete="${r.id}">Delete</button>`:`<button type="button" class="button button-outline" data-room-leave="${r.id}">Leave</button>`}</div>`;
const roomHead=(r,line)=>`<button type="button" class="subtle-link guides-back" data-room-close>← All challenges</button><section class="club-hero">${roomPic(r,'big')}<div><div class="eyebrow">${H(roomLibs(r)).toUpperCase()} · ${H(roomWhen(r)).toUpperCase()}</div><h1>${H(r.name)}</h1><p>${line}</p></div>${roomActions(r)}</section>${roomAbsent(r)}`;
function roomAbsent(r){const w=r.players.filter(p=>p.state==='asked'),n=r.players.filter(p=>p.state==='no');return w.length||n.length?`<p class="small muted">${w.length?`Not accepted yet: ${w.map(p=>H(p.name)).join(', ')}. `:''}${n.length?`Not taking part: ${n.map(p=>H(p.name)).join(', ')}.`:''}</p>`:''}

// ------------------------------------------------------------------ contests and personal challenges
function roomPace(r){
 const p=r.pace,score=roomMine(r);if(!p)return '';if(p.done)return `<p class="room-pace good"><b>Done!</b> ${roomAmount(r,score)}, and ${roomAmount(r,r.target*1000)} was the plan.</p>`;
 if(p.days===null)return `<p class="room-pace">${roomAmount(r,p.left)} to go.</p>`;if(!p.days)return `<p class="room-pace bad">Time’s up, with ${roomAmount(r,p.left)} to go.</p>`;
 const off=Math.floor(Math.abs(p.ahead)/1000),state_=off<1?'You’re right on target.':p.ahead>0?`You’re ${roomAmount(r,off*1000)} ahead.`:`You’re ${roomAmount(r,off*1000)} behind.`,rate=r.unit?`${roomAmount(r,p.left/p.days*7)} a week`:p.each>=1.5?`one every ${fmt(Math.floor(p.each))} days`:`${fmt(Math.ceil(p.left/1000/p.days*7))} a week`;
 return `<p class="room-pace ${p.ahead<=-1000?'bad':'good'}"><b>${state_}</b> ${roomAmount(r,p.left)} to go in ${fmt(p.days)} ${p.days===1?'day':'days'}. That’s ${rate}.</p>`;
}
function roomTable(r,list,short=false){
 const top=Math.max(1,r.goal==='most'?0:r.target*1000,...list.map(p=>p.score));
 return `<ol class="club-table">${list.slice(0,short?5:99).map(p=>`<li class="${p.pid===r.you?'me':''} ${p.place===1&&p.score?'first':''}"><span class="club-place">${p.place}</span><span class="club-face">${roomFace(r,p.pid)}</span><div><b>${H(p.name)}</b>${p.title?`<em>${H(p.title)}</em>`:''}${p.reached?`<small>Got there on ${H(labelDate(p.reached))}</small>`:''}<span class="guide-progress-track"><span style="width:${Math.min(100,100*p.score/top)}%"></span></span></div><strong>${roomAmount(r,p.score)}</strong></li>`).join('')}</ol>`;
}
function roomContest(r){
 const solo=r.mode==='solo',b=r.now.board,lead=b.filter(p=>p.place===1&&(p.score||p.reached)),score=roomMine(r),won=Object.entries(r.wins).sort((a,b)=>b[1]-a[1]);
 const line=r.soon?`It starts on ${H(labelDate(r.start))}. ${roomGoal(r)}.`:solo?`${roomGoal(r)}.`:lead.length?`${lead.map(p=>H(roomName(r,p.pid))).join(' and ')} ${r.now.over?'won':lead.length>1?'share the lead':lead[0].pid===r.you?'are in the lead':'is in the lead'}${lead.length===1&&lead[0].title?`: <b>${H(lead[0].title)}</b>`:''}. ${roomGoal(r)}.`:`${roomGoal(r)}. Nobody has scored yet.`;
 return `${roomHead(r,line)}
 ${solo?`<section class="ach-panel room-solo"><div class="room-big"><strong>${fmt(Math.round(score/100)/10)}</strong><span>of ${roomAmount(r,r.target*1000)}${r.every?`, ${H(roomKey(r.now.key)||'')}`:''}</span></div>${roomBar(r,score)}${roomPace(r)}</section>`:`<section class="ach-panel"><div class="ach-panel-heading"><h3>${r.every?H(roomKey(r.now.key)):'Standings'}</h3><span>${r.every?`Ends ${H(labelDate(r.now.end))}`:`${b.length} ${b.length===1?'player':'players'}`}</span></div>${b.length?roomTable(r,b):'<p class="small muted">Waiting for the first scores.</p>'}${r.target?roomPace(r):''}</section>`}
 ${r.past.length?`<section class="ach-panel"><div class="ach-panel-heading"><h3>Earlier rounds</h3><span>${won.length&&!solo?won.map(([pid,n])=>`${H(roomName(r,pid))} ${fmt(n)}`).join(' · '):''}</span></div><ul class="room-past">${r.past.slice(0,24).map(w=>`<li><b>${H(roomKey(w.key))}</b><span>${solo?(w.board[0]?`${roomAmount(r,w.board[0].score)}${w.board[0].score>=r.target*1000?' ✓':''}`:'Nothing'):w.won.length?`${mark('trophy')} ${w.won.map(p=>H(roomName(r,p))).join(' and ')} <small>${w.board.map(p=>`${H(p.name)} ${roomAmount(r,p.score)}`).join(', ')}</small>`:'Nobody scored'}</span></li>`).join('')}</ul></section>`:''}
 <section class="ach-panel"><div class="ach-panel-heading"><h3>What counted</h3><span>${solo?'':'From everyone in it'}</span></div>${roomFeed(r)}<p class="small muted">Only what’s marked as finished${['hours','longest'].includes(r.kind)?', has a length,':''} and has a finish date counts. ${r.every==='month'||r.every==='week'?'It needs the exact day or month, not just the year.':''}</p></section>`;
}
const roomFeed=r=>r.feed.length?r.feed.slice(0,20).map(f=>`<div class="friend-feed-row club-feed-row"><span class="club-face">${roomFace(r,f.pid)}</span><div class="friend-feed-details"><strong>${H(f.title||roomAmount(r,f.amount))}</strong><span class="friend-achievement-label">${H(roomName(r,f.pid))}${f.title&&r.unit?` · ${roomAmount(r,f.amount)}`:''}</span></div><time datetime="${H(f.date)}">${H(labelDate(f.date))}</time></div>`).join(''):'<p class="small muted">Nothing yet. It starts with the first one.</p>';

// ------------------------------------------------------------------ clubs
const ROOM_STATE={done:'✓ Finished',doing:'In the middle of it',have:'Has it, hasn’t started',none:'Hasn’t added it yet'};
const roomStars=n=>n?`<span class="room-stars" aria-label="${n} out of 5 stars">${'★'.repeat(Math.floor(n))}${n%1>=.5?'½':''}</span>`:'';
function roomClub(r){
 const now=r.rounds.find(x=>x.when==='now'),next=r.rounds.find(x=>x.when==='next'),past=r.rounds.filter(x=>x.when==='over'&&x.pick);
 return `${roomHead(r,`${roomGoal(r)}. ${{me:'What others thought stays hidden until you’ve finished it yourself.',all:'What everyone thought stays hidden until you’ve all finished.',no:'Everyone can read what the others think straight away.'}[r.hide]}`)}
 ${now?roomRound(r,now):r.soon?`<p>It starts on ${H(labelDate(r.start))}.</p>`:r.over?'':`<section class="ach-panel"><p>Waiting for ${H(r.host)}’s dashboard.</p></section>`}
 ${next?`<section class="ach-panel"><div class="ach-panel-heading"><h3>Next: ${H(roomKey(next.key))}</h3></div>${next.pick?`<p><b>${H(next.pick.title)}</b>${next.pick.creator?`, ${H(next.pick.creator)}`:''}. ${H(roomName(r,next.by))} picked it.</p>`:`<p>${next.by===r.you?'You pick this one. You can do it now, or wait.':next.by?`${H(roomName(r,next.by))} picks.`:'Nobody’s turn yet.'}</p>`}${roomPicker(r,next)}</section>`:''}
 ${past.length?`<section class="ach-panel"><div class="ach-panel-heading"><h3>So far</h3><span>${fmt(past.length)} ${past.length===1?'pick':'picks'}</span></div>${past.map(x=>`<details class="room-old"><summary><b>${H(x.pick.title)}</b> <span>${H(roomKey(x.key))} · picked by ${H(roomName(r,x.by))}${x.stars?` · ${roomStars(x.stars)} ${x.stars} on average`:''}</span></summary>${roomRound(r,x,true)}</details>`).join('')}</section>`:''}`;
}
function roomRound(r,x,old=false){
 const here=r.players.filter(p=>p.in),did=p=>p.data?.rounds?.[x.key]||{state:'none',stars:0,text:''},mine=here.find(p=>p.pid===r.you),me=mine?did(mine):{state:'none'},own=x.pick&&state.items.find(i=>(r.types[0]==='own'?i.type===r.lib:i.type===x.pick.type)&&moodKey(i.title)===moodKey(x.pick.title)),type=r.types[0]==='own'?r.lib:x.pick?.type,writing=rooms.write===x.key,late=!old&&me.state!=='done';
 return `<section class="${old?'':'ach-panel '}room-round">${old?'':`<div class="ach-panel-heading"><h3>${H(roomKey(x.key))}</h3><span>${x.pick?`${fmt(x.done)} of ${fmt(here.length)} finished`:''}</span></div>`}
 ${x.pick?`<div class="room-now">${own?cover(own,'next-img')||'':''}<div><h2>${H(x.pick.title)}</h2><p>${[x.pick.creator,x.pick.year].filter(Boolean).map(H).join(' · ')}</p><p class="small muted">${H(roomName(r,x.by))} picked it${x.pick.note?`: “${H(x.pick.note)}”`:'.'}</p>${x.stars?`<p>${roomStars(x.stars)} <b>${x.stars}</b> on average</p>`:''}<div class="make-actions">${own?`<button type="button" class="button button-outline" data-room-entry="${own.id}">Open it in my library</button>`:names[type]?`<button type="button" class="button button-outline" data-room-add="${type}" data-title="${H(x.pick.title)}">Add it to my library</button>`:''}<button type="button" class="button ${late?'button-primary':'button-outline'}" data-room-write="${x.key}">${me.state==='done'?'Change what I thought':'I’ve finished it'}</button></div></div></div>
 ${writing?roomWrite(r,x,me):''}<ul class="room-people">${here.map(p=>{const d=did(p),shut=d.state==='done'&&!d.text&&!d.stars&&p.pid!==r.you&&r.hide!=='no'&&(me.state!=='done'||r.hide==='all'&&x.done<here.length);return `<li><span class="club-face">${clubFace(p)}</span><div><b>${H(roomName(r,p.pid))}</b> ${roomStars(d.stars)}<small>${ROOM_STATE[d.state]}${d.date?`, ${H(labelDate(d.date))}`:''}</small>${d.text?`<p>${txt(d.text)}</p>`:shut?`<p class="small muted">${mark('lock')} Hidden until ${r.hide==='all'?'everyone has finished':'you’ve finished it'}.</p>`:''}</div></li>`}).join('')}</ul>`:`<p>${x.by===r.you?'<b>It’s your turn to pick.</b>':x.by?`<b>${H(roomName(r,x.by))}</b> is picking.`:'Nobody’s turn yet.'}</p>`}
 ${x.when==='over'?'':roomPicker(r,x)}</section>`;
}
function roomPicker(r,x){
 const yours=x.by===r.you;if(!yours&&!r.mine)return '';const form=x.pick&&rooms.draft?.key!==x.key?'':roomPickForm(r,x);
 if(x.pick)return form||`<button type="button" class="subtle-link" data-room-repick="${x.key}">Change the pick</button>`;
 return yours?form:`<details><summary>${H(roomName(r,x.by))} not picking?</summary><div class="make-actions"><button type="button" class="button button-outline" data-room-skip="${x.key}">Skip their turn</button></div><p class="small muted">Or pick for them:</p>${form}</details>`;
}
function roomPickForm(r,x){
 const p=x.pick||{},waiting=state.items.filter(i=>(r.types[0]==='own'?i.type===r.lib:r.types.includes(i.type))&&!isCompleted(i)&&!isPrivate(i)).map(i=>i.title);
 return `<form class="room-pick" id="${x.when==='now'?'room-pick-form':'room-pick-next'}" data-room-pick="${x.key}">${r.types.length>1?`<label class="import-type">What is it? <select name="type">${r.types.map(t=>`<option value="${t}" ${p.type===t?'selected':''}>${allNames[t]}</option>`).join('')}</select></label>`:''}<div class="make-row"><div class="form-field"><label for="rp-title-${x.key}">Title</label><input id="rp-title-${x.key}" name="title" list="rp-list-${x.key}" maxlength="150" required value="${H(p.title||'')}" autocomplete="off"><datalist id="rp-list-${x.key}">${waiting.slice(0,400).map(t=>`<option value="${H(t)}">`).join('')}</datalist></div><div class="form-field"><label for="rp-by-${x.key}">${r.types.length===1?{books:'Author',movies:'Director',games:'Developer',shows:'Network'}[r.types[0]]||'By':'By'}</label><input id="rp-by-${x.key}" name="creator" maxlength="100" value="${H(p.creator||'')}" autocomplete="off"></div></div><label for="rp-note-${x.key}">Why this one?</label><input id="rp-note-${x.key}" name="note" maxlength="300" value="${H(p.note||'')}" autocomplete="off"><div class="field-error" role="alert"></div><div class="make-actions"><button type="submit" class="button button-primary">${x.pick?'Save the pick':'Pick it'}</button>${x.pick?'<button type="button" class="button button-outline" data-room-repick="">Cancel</button>':''}</div></form>`;
}
function roomWrite(r,x,me){
 const w=r.wrote[x.key]||{},own=state.items.find(i=>(r.types[0]==='own'?i.type===r.lib:i.type===x.pick.type)&&moodKey(i.title)===moodKey(x.pick.title)),review=own&&!w.text?own.attrs.review||'':'',stars_=w.stars||me.stars||numericGameRating(own?.attrs.rating)||0;
 return `<form class="room-write" data-room-wrote="${x.key}"><label class="tick"><input type="checkbox" name="done" ${w.done!==false||me.state==='done'?'checked':''}><span>I’ve finished it</span></label><label class="import-type">My rating <select name="stars"><option value="0">None</option>${Array.from({length:10},(_,n)=>(n+1)/2).map(n=>`<option value="${n}" ${stars_===n?'selected':''}>${n} ${n===1?'star':'stars'}</option>`).join('')}</select></label><label for="room-text">What did you think?</label><textarea id="room-text" name="text" rows="5" maxlength="2000">${H(w.text||review)}</textarea><p class="small muted">${review?'This is the review from your library. ':''}Everyone in the club can read it${{me:' once they’ve finished it too',all:' once you’ve all finished',no:''}[r.hide]}.</p><div class="make-actions"><button type="submit" class="button button-primary">Save</button><button type="button" class="button button-outline" data-room-write="">Cancel</button></div></form>`;
}

// ------------------------------------------------------------------ making one
const STARTS={'book-club':'books','film-club':'movies','game-club':'games',sofa:'sofa',reading:'books',biggest:'mountain',race:'finish',mine:'flag',blank:'spark'};
function roomStart(){
 const pals=rooms.data.friends.length,cup=feature('achievements')||feature('friends');
 const card=(id,icon,name,text,needs)=>`<button type="button" class="room-start" data-room-from="${id}" ${needs&&!pals?'disabled':''}><span aria-hidden="true">${icon}</span><b>${H(name)}</b><small>${H(text)}</small></button>`;
 return `<section class="panel make-part"><h2>What will it be?</h2>${pals?'':`<p>Clubs and contests need at least one linked friend. <button type="button" class="subtle-link" ${feature('friends')?'data-to="friend-library"':'data-to-settings="you"'}>Get started with friends</button></p>`}<div class="room-starts">${rooms.data.starters.map(s=>card(s.id,mark(STARTS[s.id])||H(s.icon),s.name,s.text,s.room.mode!=='solo'&&s.id!=='blank')).join('')}${cup?card('cup',mark('trophy'),'Gamerscore championship','The big one, with days, weeks and months won, and titles for every place.',true):''}</div>${rooms.step?'<div class="make-actions"><button type="button" class="button button-outline" data-room-cancel>Cancel</button></div>':''}</section>`;
}
function roomSpan(span,today=localDate()){const y=today.slice(0,4),m=today.slice(0,7);return span==='year'?{start:y+'-01-01',end:y+'-12-31'}:span==='month'?{start:m+'-01',end:`${m}-${String(new Date(+y,+m.slice(5),0).getDate()).padStart(2,'0')}`}:span==='next'?{start:+y+1+'-01-01',end:+y+1+'-12-31'}:{start:today,end:''}}
function roomNew(id){
 const s=rooms.data.starters.find(x=>x.id===id),room=s.room,mine=TYPES(),want=room.types.filter(t=>names[t]),every=room.every||'';
 // In December, a challenge for "this year" is nearly over before it starts.
 const span=room.span==='year'&&localDate().slice(5)>='12-01'?'next':every?'repeat':room.span||'open',at=every?{start:every==='week'?localDate():localDate().slice(0,7)+'-01',end:''}:roomSpan(span);
 return {id:'',mode:room.mode==='contest'&&!rooms.data.friends.length?'solo':room.mode,name:id==='blank'?'':s.name==='A challenge for me'?'':s.name,icon:s.icon,pic:'',types:want.length?want:id==='blank'?[]:[mine[0]],kind:room.kind||'finished',goal:room.goal||'most',target:room.target||'',every,span,...at,titles:[...(room.titles||[]),'','',''].slice(0,3),last:room.last||'',pick:room.pick||'turns',hide:room.hide||'me',members:[]};
}
function roomDraft(r){const year=/^\d{4}-01-01$/.test(r.start)&&r.end===r.start.slice(0,4)+'-12-31';return {id:r.id,mode:r.mode,name:r.name,icon:r.icon,pic:r.pic,types:r.types[0]==='own'?[r.lib]:[...r.types],kind:r.kind,goal:r.goal,target:r.target||'',every:r.every,span:r.every?'repeat':year?(r.start.slice(0,4)===localDate().slice(0,4)?'year':'dates'):!r.end?'open':'dates',start:r.start,end:r.end,titles:[...r.titles,'','',''].slice(0,Math.max(3,r.titles.length)),last:r.last,pick:r.pick,hide:r.hide,members:r.members}}
function roomForm(){
 const d=rooms.edit,k=rooms.data.kinds,club=d.mode==='club',solo=d.mode==='solo',own=d.types.length===1&&isOwn(d.types[0]),y=+localDate().slice(0,4);let n=0;const step=()=>++n+'. ';
 const kinds=Object.entries(k).filter(([key])=>!(['score','unlocks'].includes(key)&&(!feature('achievements')||d.types.length!==1||d.types[0]!=='games'))&&!(['hours','longest'].includes(key)&&d.types.length>1&&d.types.includes('books')));
 const cards=(name,list,now,cls='')=>`<div class="guide-cards ${cls}" role="radiogroup">${list.map(([v,l,t])=>`<label class="guide-card"><input type="radio" name="${name}" value="${v}" ${now===v?'checked':''}><b>${l}</b><span>${t}</span></label>`).join('')}</div>`;
 const pills=(name,list,now)=>`<div class="where-tabs" role="radiogroup">${list.map(([v,l])=>`<label><input type="radio" name="${name}" value="${v}" ${now===v?'checked':''}><span>${l}</span></label>`).join('')}</div>`;
 const unit=roomThings({unit:{score:'G',hours:own?ownLib(d.types[0])?.unit||'hours':d.types[0]==='books'?'pages':'hours'}[d.kind==='longest'?'hours':d.kind]||'',kind:d.kind,types:own?['own']:d.types,own:own?{name:names[d.types[0]],one:singular[d.types[0]]}:null},2);
 const unitOf=k=>own?ownLib(d.types[0])?.unit||'hours':d.types[0]==='books'?'pages':'hours';
 return `<form id="room-form" class="make-form">
 ${d.id?'':`<section class="panel make-part"><h2>${step()}Who’s it for?</h2>${cards('mode',[['solo','Just me','A challenge of your own'],...(rooms.data.friends.length?[['contest','A contest','You against your friends'],['club','A club','All of you, the same thing at the same time']]:[])],d.mode)}</section>`}
 <section class="panel make-part"><h2>${step()}What’s it called?</h2><div class="club-name">${d.pic?`<img class="club-pic big" src="${H(d.pic)}" alt="">`:`<span class="club-pic big" aria-hidden="true">${H(d.icon)}</span>`}<div><label for="room-name">Name</label><input id="room-name" maxlength="60" required value="${H(d.name)}" placeholder="${club?'The Slow Readers':solo?'10 books this year':'The Grand Couch Cup'}" autocomplete="off"><label for="room-icon">Emoji</label><input id="room-icon" maxlength="8" value="${H(d.icon)}" class="own-unit" autocomplete="off"><label class="button button-outline" for="room-pic">${d.pic?'Another picture':'Or a picture'}</label><input id="room-pic" class="visually-hidden" type="file" accept="image/*">${d.pic?' <button type="button" class="subtle-link" data-room-nopic>Remove it</button>':''}</div></div></section>
 ${solo?'':`<section class="panel make-part"><h2>${step()}Who’s in?</h2>${rooms.data.friends.map(f=>`<label class="tick club-friend"><input type="checkbox" name="member" value="${f.id}" ${d.members.includes(f.id)?'checked':''} ${f.ready||d.members.includes(f.id)?'':'disabled'}><span><b>${H(f.name)}</b>${f.ready?'':'<br><small>Needs version 5.0 of the dashboard first</small>'}</span></label>`).join('')}<p class="small muted">They each get an invitation. Your dashboard passes everything on, so it works while your PC is on.</p></section>`}
 <section class="panel make-part"><h2>${step()}Which library?</h2><div class="genre-pills">${TYPES().map(t=>`<label><input type="checkbox" name="room-type" value="${t}" ${d.types.includes(t)?'checked':''}><span>${typeMark(t)} ${H(names[t])}</span></label>`).join('')}</div>${own&&!solo?`<p class="small muted">Everyone chooses which library of their own counts as ${H(names[d.types[0]])}.</p>`:''}</section>
 ${club?`<section class="panel make-part"><h2>${step()}How does it work?</h2><p class="tick-title">Something new every</p>${pills('every',[['week','Week'],['month','Month']],d.every||'month')}<p class="tick-title">Who picks?</p>${pills('pick',[['turns','We take turns'],['host','Always me']],d.pick)}<p class="tick-title">When can you read what the others thought?</p>${cards('hide',[['me','Once you’ve finished it','No spoilers, and nobody has to wait'],['all','Once everybody has','All at the same time'],['no','Straight away','Spoilers and all']],d.hide,'three')}
 <div class="make-row"><div class="form-field"><label for="room-start">Starts</label><input id="room-start" type="date" required value="${H(d.start)}"></div><div class="form-field"><label for="room-end">Ends</label><input id="room-end" type="date" value="${H(d.end)}"><p class="small muted">Empty: it goes on and on.</p></div></div></section>`
 :`<section class="panel make-part"><h2>${step()}What counts?</h2>${cards('kind',kinds.map(([key,v])=>[key,key==='hours'?unitOf(key)[0].toUpperCase()+unitOf(key).slice(1):v[0],key==='hours'?`All the ${unitOf(key)} of what you complete`:v[1]]),d.kind)}
 ${solo?'':`<p class="tick-title">Who wins?</p>${cards('goal',[['most',d.kind==='longest'?'The longest':'The most','By the end'],['first','First to a number','Then it’s over'],['aim','Everyone aims for a number','The most still leads']],d.goal,'three')}`}
 ${solo||d.goal!=='most'?`<label for="room-target">How many ${H(unit)}?</label><input id="room-target" type="number" min="1" max="1000000" step="1" inputmode="numeric" required value="${H(d.target)}" class="own-unit">`:''}</section>
 <section class="panel make-part"><h2>${step()}How long?</h2>${pills('span',[['month','This month'],['year',`This year`],['next',String(y+1)],['dates','My own dates'],['repeat','It repeats'],['open','No end']],d.span)}
 ${d.span==='repeat'?`<p class="tick-title">A new round every</p>${pills('every',[['week','Week'],['month','Month'],['year','Year']],d.every||'month')}`:''}${['dates','repeat','open'].includes(d.span)?`<div class="make-row"><div class="form-field"><label for="room-start">Starts</label><input id="room-start" type="date" ${d.span==='open'?'':'required'} value="${H(d.start)}">${d.span==='open'?'<p class="small muted">Empty: everything from before counts too.</p>':''}</div>${d.span==='open'?'':`<div class="form-field"><label for="room-end">Ends</label><input id="room-end" type="date" ${d.span==='dates'?'required':''} value="${H(d.end)}">${d.span==='repeat'?'<p class="small muted">Empty: it goes on and on.</p>':''}</div>`}</div>`:''}</section>
 ${solo?'':`<section class="panel make-part"><h2>${step()}The titles</h2><p>Whoever is in that place wears it. Leave any of them empty.</p>${d.titles.map((t,i)=>`<div class="club-title-row"><label for="room-title-${i}">${ordinal(i+1)} place</label><input id="room-title-${i}" data-room-title maxlength="40" value="${H(t)}" autocomplete="off"></div>`).join('')}<div class="club-title-row last"><label for="room-last">Last place</label><input id="room-last" maxlength="40" value="${H(d.last)}" autocomplete="off"></div></section>`}`}
 ${d.id&&d.members.length?'<p class="small muted">If you change the libraries or what counts, everyone has to accept again.</p>':''}<div class="field-error" role="alert"></div><div class="make-actions"><button type="submit" class="button button-primary">${d.id?'Save':solo?'Start':'Send the invitations'}</button><button type="button" class="button button-outline" data-room-cancel>Cancel</button></div></form>`;
}
function readRoom(){
 const f=$('#room-form'),d=rooms.edit;if(!f||!d)return;const at=(id,k)=>{const el=$('#'+id);if(el)d[k]=el.value},one=k=>{const el=f.querySelector(`[name=${k}]:checked`);if(el)d[k]=el.value};
 at('room-name','name');at('room-icon','icon');at('room-target','target');at('room-start','start');at('room-end','end');at('room-last','last');['mode','every','pick','hide','kind','goal','span'].forEach(one);
 d.types=[...f.querySelectorAll('[name=room-type]:checked')].map(x=>x.value);if($('[name=member]'))d.members=[...f.querySelectorAll('[name=member]:checked')].map(x=>x.value);const t=[...f.querySelectorAll('[data-room-title]')];if(t.length)d.titles=t.map(x=>x.value);
}
function roomBody(d){
 const repeat=d.mode==='club'||d.span==='repeat',at=['month','year','next'].includes(d.span)&&d.mode!=='club'?roomSpan(d.span):{start:d.start,end:d.span==='open'&&d.mode!=='club'?'':d.end};
 return {do:'save',id:d.id||undefined,mode:d.mode,name:d.name,icon:d.icon,pic:d.pic,types:d.types,kind:d.kind,goal:d.goal,target:Math.round(Number(d.target))||0,every:repeat?d.every||'month':'',...at,titles:d.titles,last:d.last,pick:d.pick,hide:d.hide,members:d.mode==='solo'?[]:d.members};
}

// ------------------------------------------------------------------ on the home page
function roomsHome(){
 const list=roomsIn().filter(r=>r.home&&!r.over);if(!list.length)return '';
 return `${section('Your challenges','How you’re getting on','<button type="button" class="subtle-link" data-to="championships">All of them →</button>')}<div class="club-cards room-home">${list.slice(0,6).map(roomCard).join('')}</div>`;
}
const roomBanner=()=>{const r=roomsAsked()[0];return r?`<div class="sample-banner club-banner" role="status"><div><b>${r.changed?`${H(r.name)} has new rules`:`${H(r.host)} invites you to ${H(r.name)}`}</b><span>${r.mode==='club'?'A club':'A contest'} for ${H(roomLibs(r))}. You only take part if you accept.</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-to="championships">Have a look</button></div></div>`:''};

// ------------------------------------------------------------------ events
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;const top=()=>window.scrollTo({top:0});
 if(hit('[data-room-new]')){rooms.step='choose';rooms.open='';render();top()}
 else if(b=hit('[data-room-from]')){const id=b.dataset.roomFrom;rooms.step='';if(id==='cup'){clubs.edit=clubDraft();clubs.open=''}else rooms.edit=roomNew(id);render();top()}
 else if(hit('[data-room-cancel]')){rooms.edit=null;rooms.step='';render();top()}
 else if(b=hit('[data-room-open]')){rooms.open=b.dataset.roomOpen;rooms.edit=null;rooms.step=rooms.write='';rooms.draft=null;clubs.open='';clubs.edit=null;state.page==='championships'?render():navigate('championships');top()}
 else if(hit('[data-room-close]')){rooms.open=rooms.write='';render();top()}
 else if(b=hit('[data-room-edit]')){rooms.edit=roomDraft(rooms.data.rooms.find(r=>r.id===b.dataset.roomEdit));render();top()}
 else if(hit('[data-room-nopic]')){readRoom();rooms.edit.pic='';render()}
 else if(b=hit('[data-room-yes]'))busyButton(b,async()=>{const id=b.dataset.roomYes;await roomPost({do:'answer',id,yes:true,face:await myFace(),lib:$('#room-lib-'+id)?.value||''});rooms.open=id;render();top();toast('You’re in! The rest arrives within a minute or two.')});
 else if(b=hit('[data-room-no]'))busyButton(b,async()=>{await roomPost({do:'answer',id:b.dataset.roomNo,yes:false});render();toast('Turned down')});
 else if(b=hit('[data-room-leave]')){if(confirm('Leave this one? What you did disappears from it for everyone. You can accept again later.'))busyButton(b,async()=>{await roomPost({do:'answer',id:b.dataset.roomLeave,yes:false});rooms.open='';render()})}
 else if(b=hit('[data-room-delete]')){const r=rooms.data.rooms.find(x=>x.id===b.dataset.roomDelete);if(confirm(r.mode==='solo'?`Delete “${r.name}”? Your library isn’t touched.`:`Delete “${r.name}” for everyone? Nobody’s library is touched.${r.mode==='club'?' What everyone wrote in it goes too.':''}`))busyButton(b,async()=>{await roomPost({do:'delete',id:r.id});rooms.open='';render();toast('Deleted')})}
 else if(b=hit('[data-room-write]')){rooms.write=b.dataset.roomWrite;render();$('#room-text')?.focus()}
 else if(b=hit('[data-room-repick]')){rooms.draft=b.dataset.roomRepick?{key:b.dataset.roomRepick}:null;render()}
 else if(b=hit('[data-room-skip]'))busyButton(b,async()=>{await roomPost({do:'skip',id:rooms.open,key:b.dataset.roomSkip});render()});
 else if(b=hit('[data-room-entry]'))viewItem(+b.dataset.roomEntry);
 else if(b=hit('[data-room-add]'))editItem(null,b.dataset.roomAdd,b.dataset.title);
});
document.addEventListener('change',async e=>{const t=e.target;
 if(t.dataset?.roomHome){try{await roomPost({do:'home',id:t.dataset.roomHome,on:t.checked});toast(t.checked?'It’s on your home page now':'Taken off your home page')}catch(x){t.checked=!t.checked;toast(x.message,true)}return}
 if(!rooms.edit||!t.closest?.('#room-form'))return;
 if(t.id==='room-pic'&&t.files?.[0]){readRoom();const url=URL.createObjectURL(t.files[0]);try{rooms.edit.pic=await smallPicture(url,160);render()}catch{toast('That picture could not be read.',true)}finally{URL.revokeObjectURL(url)}return}
 if(['mode','kind','goal','span','room-type'].includes(t.name)){
  const v=t.value,name=t.name;readRoom();const d=rooms.edit;
  if(name==='room-type'&&t.checked)d.types=isOwn(v)?[v]:d.types.filter(x=>!isOwn(x));  // one you made yourself is counted by itself
  if(d.types.length!==1||d.types[0]!=='games'){if(['score','unlocks'].includes(d.kind))d.kind='finished'}if(d.types.includes('books')&&d.types.length>1&&['hours','longest'].includes(d.kind))d.kind='finished';
  if(name==='span'&&v==='repeat'){d.every=d.every||'month';d.start=d.start||localDate();d.end=''}if(name==='span'&&v==='dates'&&!d.end)Object.assign(d,{start:localDate()});if(name==='mode'&&v==='club'){d.every=d.every&&d.every!=='year'?d.every:'month';d.start=localDate().slice(0,7)+'-01';d.end=''}if(name==='mode'&&v!=='club'&&d.every)d.span='repeat';
  render();document.querySelector(`#room-form [name="${name}"][value="${CSS.escape(v)}"]`)?.focus();
 }
});
document.addEventListener('input',e=>{const f=e.target.closest?.('[data-room-pick]');if(f)f.dataset.touched='1'});
document.addEventListener('submit',e=>{const f=e.target;if(f.id!=='room-form'&&!f.dataset?.roomPick&&!f.dataset?.roomWrote)return;e.preventDefault();const say=f.querySelector('.field-error');if(say)say.textContent='';
 busyButton(f.querySelector('[type=submit]'),async()=>{try{
  if(f.id==='room-form'){readRoom();const d=rooms.edit,r=await roomPost({...roomBody(d),face:d.mode==='solo'?'':await myFace()});rooms.edit=null;rooms.open=r.id;render();window.scrollTo({top:0});toast(d.id?'Saved':d.mode==='solo'?'Off you go':'Your friends get the invitation the next time your dashboards talk')}
  else if(f.dataset.roomPick){await roomPost({do:'pick',id:rooms.open,key:f.dataset.roomPick,pick:{type:f.type?.value,title:f.title.value,creator:f.creator.value,note:f.note.value}});rooms.draft=null;render();toast('Picked')}
  else{await roomPost({do:'write',id:rooms.open,key:f.dataset.roomWrote,done:f.done.checked,stars:Number(f.stars.value),text:f.text.value});rooms.write='';render();toast('Saved')}
 }catch(x){if(say)say.textContent=x.message;else toast(x.message,true)}});
});
