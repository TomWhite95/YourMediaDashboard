/* Your Media Dashboard: championships between any number of friends. Who is in, and what everyone scored, comes from clubs.py;
   the standings are worked out here, the same way on every player's own dashboard. */
'use strict';
const clubs={data:null,error:'',open:'',period:'all',edit:null};
const CLUB_KINDS={score:['Gamerscore','Points from achievements in your guides','G'],unlocks:['Achievements unlocked','How many, whatever they’re worth',''],finished:['Things finished','Games, books, films and shows you complete','']};
const kindUnit=c=>c.kind==='score'?' G':'',clubAmount=(c,n)=>fmt(Math.round(n)/1000)+kindUnit(c);
async function loadClubs(){
 if(!feature('friends')){clubs.data=null;return}
 const before=JSON.stringify(clubs.data);try{clubs.data=await api('/championships');clubs.error=''}catch(e){clubs.error=e.message}
 if(before===JSON.stringify(clubs.data))return;
 if(state.page==='championships'&&!clubs.edit&&!rooms.edit&&!rooms.write&&$('#modal-root').classList.contains('hidden'))render();
 else if(state.page==='home'){const el=$('#friends-home-slot');if(el)el.innerHTML=friendHome();clubBannerShow()}
}
const joined=()=>(clubs.data?.clubs||[]).filter(c=>c.answer==='yes'&&c.players.some(p=>p.data));
const invited=()=>(clubs.data?.clubs||[]).filter(c=>!c.mine&&!c.answer);
const clubFace=p=>p.face?`<img src="${H(p.face)}" alt="">`:`<span class="club-letter" aria-hidden="true">${H([...p.name][0]?.toUpperCase()||'?')}</span>`;
const clubPic=(c,cls='')=>c.pic?`<img class="club-pic ${cls}" src="${H(c.pic)}" alt="">`:`<span class="club-pic ${cls}" aria-hidden="true">${mark('trophy')}</span>`;
const clubWhen=c=>c.start&&c.end?`${labelDate(c.start)} to ${labelDate(c.end)}`:c.start?`Since ${labelDate(c.start)}`:c.end?`Until ${labelDate(c.end)}`:'All time';
const clubOver=c=>Boolean(c.end&&c.end<localDate());

// ---- the standings
function clubTotals(c,window){
 return c.players.filter(p=>p.state==='in'&&p.data).map(p=>{const events=window?p.data.events.filter(e=>e[0]>=window.start&&e[0]<window.end):p.data.events;
  return {...p,events,score:window?events.reduce((n,e)=>n+(c.kind==='score'?e[1]:1000),0):p.data.total}}).sort((a,b)=>b.score-a.score||a.name.localeCompare(b.name)).map((p,n,all)=>({...p,place:all.findIndex(x=>x.score===p.score)+1}));
}
// The title that goes with a place. The last one gets the title for last, unless everyone is level.
function clubTitle(c,p,list){const last=c.last&&list.length>1&&p.place===Math.max(...list.map(x=>x.place))&&p.place>1;return last?c.last:c.titles[p.place-1]||''}
// Won, lost and shared periods: only finished ones, and only where somebody scored.
function clubWins(c,kind,count){
 const today=localDate(),boxes=new Map();
 for(const p of c.players)for(const [day,points] of p.data?.events||[]){if(day>=today)continue;const v=count?1:points;if(v<=0)continue;const key=achVictPeriodKey(day,kind),box=boxes.get(key)||{};box[p.pid]=(box[p.pid]||0)+v;boxes.set(key,box)}
 const wins={},out={wins,draws:0,played:0};
 for(const [key,box] of boxes){if(achVictPeriodEnd(key,kind)>today)continue;const best=Math.max(...Object.values(box)),who=Object.keys(box).filter(k=>box[k]===best);out.played++;if(who.length>1)out.draws++;else wins[who[0]]=(wins[who[0]]||0)+1}
 return out;
}
// Games that at least two of them have: whoever got the biggest part of their own guide.
function clubShared(c){
 const games=new Map(),wins={},out={wins,draws:0,played:0};
 for(const p of c.players)for(const [title,earned,possible] of p.data?.games||[]){const k=achNormalTitle(title);if(!k||!possible)continue;const row=games.get(k)||{};row[p.pid]=Math.max(row[p.pid]||0,earned/possible);games.set(k,row)}
 for(const row of games.values()){if(Object.keys(row).length<2)continue;const best=Math.max(...Object.values(row));if(best<=0)continue;const who=Object.keys(row).filter(k=>Math.abs(row[k]-best)<1e-9);out.played++;if(who.length>1)out.draws++;else wins[who[0]]=(wins[who[0]]||0)+1}
 return out;
}
function clubTable(c,list,short=false){
 const top=Math.max(1,...list.map(p=>p.score));
 return `<ol class="club-table">${list.slice(0,short?5:99).map(p=>{const title=clubTitle(c,p,list);return `<li class="${p.pid===c.you?'me':''} ${p.place===1&&p.score?'first':''}"><span class="club-place">${p.place}</span><span class="club-face">${clubFace(p)}</span><div><b>${H(p.name)}</b>${title?`<em>${H(title)}</em>`:''}${p.given?`<small title="Given by ${H(p.given.by)}">“${H(p.given.title)}”</small>`:''}<span class="guide-progress-track"><span style="width:${100*p.score/top}%"></span></span></div><strong>${clubAmount(c,p.score)}</strong>${short||p.pid===c.you?'':`<button type="button" class="subtle-link" data-club-give="${p.pid}">${p.given?'Change title':'Give a title'}</button>`}</li>`}).join('')}</ol>`;
}
function clubFeed(c,limit=12){
 const rows=c.players.flatMap(p=>(p.data?.latest||[]).map(x=>({...x,who:p}))).sort((a,b)=>b.date.localeCompare(a.date)).slice(0,50);
 const row=x=>`<div class="friend-feed-row club-feed-row"><span class="club-face">${clubFace(x.who)}</span><div class="friend-feed-details"><strong>${H(x.what||x.title)}</strong><span class="friend-achievement-label">${H(x.who.name)} · ${x.what?`${H(x.title)}${x.points?` · ${fmt(x.points/1000)} G`:''}`:FINISHED[x.type]}</span></div><time datetime="${H(x.date)}">${H(feedDate(x.date))}</time></div>`;
 return rows.length?rows.slice(0,limit).map(row).join('')+(rows.length>limit?`<details class="friend-more"><summary>Show ${fmt(rows.length-limit)} more</summary>${rows.slice(limit).map(row).join('')}</details>`:''):'<p class="small muted">Nothing yet. It starts with the first one.</p>';
}

// ---- the page
function clubCard(c){const list=clubTotals(c),me=list.find(p=>p.pid===c.you),lead=list[0];return `<button type="button" class="club-card" data-club-open="${c.id}">${clubPic(c)}<b>${H(c.name)}</b><small>${CLUB_KINDS[c.kind][0]} · ${H(clubWhen(c))}${clubOver(c)?' · finished':''}</small><span>${!me?'Waiting for '+H(c.host)+'’s dashboard':list.length<2?'Waiting for the others to accept':me.place===1?(list.filter(p=>p.place===1).length>1?'You share first place':'You’re in the lead'):`You’re ${ordinal(me.place)}. ${H(lead.name)} leads`}</span></button>`}
const clubsTop=()=>heading('Championships','Compete with as many friends as you like, by your own rules.','✦ — MAY THE BEST ONE WIN —',clubs.edit?'':'<div class="heading-actions"><button type="button" class="button button-primary" data-club-new>'+mark('plus')+' New championship</button></div>');
function clubsPage(){
 if(!clubs.data){loadClubs();return `${clubsTop()}${clubs.error?`<p class="field-error">${H(clubs.error)}</p>`:'<p class="guide-look"><i aria-hidden="true"></i>Loading…</p>'}`}
 if(clubs.edit)return clubsTop()+clubForm();
 const all=clubs.data.clubs,one=all.find(c=>c.id===clubs.open&&c.answer==='yes');if(one)return clubView(one);
 const asked=invited(),mine=all.filter(c=>c.answer==='yes'),said=all.filter(c=>c.answer==='no');
 return `${clubsTop()}${asked.map(clubInvite).join('')}
 ${mine.length?`<div class="club-cards">${mine.map(clubCard).join('')}</div>`:asked.length?'':`<section class="panel make-part"><h2>No championships yet</h2><p>Set one up: give it a name and a picture, choose what counts and who’s in, and make up titles for first, second and last place. Everyone has to accept before it counts for them.</p><p class="small muted">The one-against-one comparison with a friend is still under <button type="button" class="subtle-link" data-to="achievements">Achievements</button>.</p>${clubs.data.friends.length?'<button type="button" class="button button-primary" data-club-new>Set one up</button>':'<p>First link a friend.</p><button type="button" class="button button-primary" data-to="friend-library">Get started with friends</button>'}</section>`}
 ${said.length?`<details class="unw-more"><summary>Turned down (${fmt(said.length)})</summary>${said.map(clubInvite).join('')}</details>`:''}`;
}
function clubInvite(c){
 return `<section class="panel club-invite">${clubPic(c,'big')}<div><div class="eyebrow">${H(c.host).toUpperCase()} INVITES YOU</div><h2>${H(c.name)}</h2><p>${CLUB_KINDS[c.kind][0]}. ${H(clubWhen(c))}. With ${c.players.filter(p=>p.pid!==c.you).map(p=>H(p.name)).join(', ')}.</p>
 ${c.titles.some(Boolean)?`<p class="small">Titles: ${c.titles.filter(Boolean).slice(0,6).map(t=>`“${H(t)}”`).join(', ')}${c.last?`, and for last place “${H(c.last)}”`:''}.</p>`:''}
 <p class="small muted">If you accept, everyone in it sees your name, picture and ${c.kind==='finished'?'what you finish, with dates':'achievements, with the game, points and date'}. That comes from what you share with ${H(c.host)} already, so private entries stay out. You can leave at any time.</p><div class="make-actions"><button type="button" class="button button-primary" data-club-yes="${c.id}">Accept</button>${c.answer==='no'?'':`<button type="button" class="button button-outline" data-club-no="${c.id}">No thanks</button>`}</div></div></section>`;
}
const CLUB_PERIODS=[['all','The whole championship'],['daily','Today'],['weekly','This week'],['monthly','This month'],['yearly','This year']];
function clubView(c){
 const window=clubs.period==='all'?null:achPeriodBounds(clubs.period,localDate()),list=clubTotals(c,window),total=clubTotals(c),lead=total.filter(p=>p.place===1&&p.score),waiting=c.players.filter(p=>p.state==='asked'),no=c.players.filter(p=>p.state==='no'),home=state.profile.feed?.who===c.id;
 const rows=[['Days won','Finished days',clubWins(c,'daily')],['Weeks won','Finished weeks, Monday to Sunday',clubWins(c,'weekly')],['Months won','Finished months',clubWins(c,'monthly')],['Years won','Finished years',clubWins(c,'yearly')],...(c.kind==='score'?[['Busiest day','Most achievements in a day',clubWins(c,'daily',true)],['Busiest month','Most achievements in a month',clubWins(c,'monthly',true)],['Same game','Biggest part of their own guide, all time',clubShared(c)]]:[])];
 return `<button type="button" class="subtle-link guides-back" data-club-close>← All challenges</button><section class="club-hero">${clubPic(c,'big')}<div><div class="eyebrow">${CLUB_KINDS[c.kind][0].toUpperCase()} · ${H(clubWhen(c)).toUpperCase()}</div><h1>${H(c.name)}</h1><p>${lead.length?`${lead.map(p=>H(p.name)).join(' and ')} ${clubOver(c)?'won':lead.length>1?'share the lead':'leads'}${lead.length===1&&clubTitle(c,lead[0],total)?`: <b>${H(clubTitle(c,lead[0],total))}</b>`:''}`:'Nobody has scored yet. Go on then.'}</p></div>
 <div class="club-actions"><label class="tick switch-line"><input type="checkbox" role="switch" id="club-home" data-club="${c.id}" ${home?'checked':''}><span>Show it on my home page</span></label>${c.mine?`<button type="button" class="button button-outline" data-club-edit="${c.id}">Change</button><button type="button" class="button button-danger" data-club-delete="${c.id}">Delete</button>`:`<button type="button" class="button button-outline" data-club-leave="${c.id}">Leave</button>`}</div></section>
 ${waiting.length||no.length?`<p class="small muted">${waiting.length?`Not accepted yet: ${waiting.map(p=>H(p.name)).join(', ')}. `:''}${no.length?`Not taking part: ${no.map(p=>H(p.name)).join(', ')}.`:''}</p>`:''}
 <section class="ach-panel"><div class="ach-panel-heading"><h3>Standings</h3><span>${total.length} ${total.length===1?'player':'players'}</span></div><div class="ach-rivalry-controls">${CLUB_PERIODS.map(([k,l])=>`<button type="button" class="ach-period-button ${clubs.period===k?'selected':''}" data-club-period="${k}" aria-pressed="${clubs.period===k}">${l}</button>`).join('')}</div>${list.length?clubTable(c,list):'<p class="small muted">Waiting for the first scores.</p>'}${window?'<p class="small muted">Only what has a date. Titles follow the period you’re looking at.</p>':''}</section>
 <section class="ach-panel ach-victory-ledger"><div class="ach-panel-heading"><h3>${mark('trophy')} Breakdown</h3><span>Everyone, side by side</span></div><div class="ach-victory-table-wrap"><table class="ach-victory-table"><thead><tr><th scope="col">Competition</th>${total.map(p=>`<th scope="col">${H(p.name)}</th>`).join('')}<th scope="col">Draws</th></tr></thead><tbody><tr><th scope="row"><strong>Total</strong><small>${H(clubWhen(c))}</small></th>${total.map(p=>`<td class="${p.place===1&&p.score?'ach-victory-leading':''}"><b>${clubAmount(c,p.score)}</b></td>`).join('')}<td></td></tr>${rows.map(([name,note,r])=>{const best=Math.max(0,...total.map(p=>r.wins[p.pid]||0));return `<tr><th scope="row"><strong>${name}</strong><small>${note} · ${fmt(r.played)} played</small></th>${total.map(p=>`<td class="${best&&(r.wins[p.pid]||0)===best?'ach-victory-leading':''}"><b>${fmt(r.wins[p.pid]||0)}</b><span>${r.wins[p.pid]===1?'win':'wins'}</span></td>`).join('')}<td><b>${fmt(r.draws)}</b></td></tr>`}).join('')}</tbody></table></div><p class="small muted ach-victory-note">Only finished days, weeks, months and years count as won.${c.kind==='finished'?'':' Everyone plays by their own guides, so points aren’t official Xbox achievements.'}</p></section>
 <section class="ach-panel"><div class="ach-panel-heading"><h3>Latest</h3><span>From everyone in it</span></div>${clubFeed(c,15)}</section>`;
}

// ---- setting one up
function clubDraft(c){return {id:c?.id||'',name:c?.name||'',pic:c?.pic||'',kind:c?.kind||(feature('achievements')?'score':'finished'),start:c?.start??localDate(),end:c?.end||'',titles:c?.titles?.length?[...c.titles]:['','',''],last:c?.last||'',members:c?.members||[]}}
function clubForm(){
 const d=clubs.edit,friends=clubs.data.friends.filter(f=>f.linked);
 return `<form id="club-form" class="make-form"><section class="panel make-part"><h2>1. What’s it called?</h2><div class="club-name">${d.pic?`<img class="club-pic big" src="${H(d.pic)}" alt="">`:'<span class="club-pic big" aria-hidden="true">'+mark('trophy')+'</span>'}<div><label for="club-name">Name</label><input id="club-name" maxlength="60" required value="${H(d.name)}" placeholder="The Grand Couch Cup" autocomplete="off"><label class="button button-outline" for="club-pic">${d.pic?'Another picture':'Add a picture'}</label><input id="club-pic" class="visually-hidden" type="file" accept="image/*">${d.pic?' <button type="button" class="subtle-link" data-club-nopic>Remove it</button>':''}</div></div></section>
 <section class="panel make-part"><h2>2. Who’s in?</h2>${friends.map(f=>`<label class="tick club-friend"><input type="checkbox" name="member" value="${f.id}" ${d.members.includes(f.id)?'checked':''} ${f.clubs||d.members.includes(f.id)?'':'disabled'}><img src="${H(f.avatar)}" alt=""><span><b>${H(f.name)}</b>${f.clubs?'':'<br><small>Needs version 3.0 of the dashboard first</small>'}</span></label>`).join('')||'<p>Link a friend first, in Settings → Friends.</p>'}<p class="small muted">They each get an invitation, and only count once they accept. They don’t need to be linked with each other: your dashboard passes the scores on, so it works while your PC is on.</p></section>
 <section class="panel make-part"><h2>3. What counts?</h2><div class="guide-cards" role="radiogroup">${Object.entries(CLUB_KINDS).map(([k,[name,text]])=>`<label class="guide-card"><input type="radio" name="kind" value="${k}" ${d.kind===k?'checked':''}><b>${name}</b><span>${text}</span></label>`).join('')}</div>
 <div class="make-row"><div class="form-field"><label for="club-start">Starts</label><input id="club-start" type="date" value="${H(d.start)}"><p class="small muted">Empty: everything from before counts too.</p></div><div class="form-field"><label for="club-end">Ends</label><input id="club-end" type="date" value="${H(d.end)}"><p class="small muted">Empty: it goes on and on.</p></div></div></section>
 <section class="panel make-part"><h2>4. The titles</h2><p>Whoever is in that place wears it. Leave any of them empty.</p><div id="club-titles">${d.titles.map((t,n)=>`<div class="club-title-row"><label for="club-title-${n}">${ordinal(n+1)} place</label><input id="club-title-${n}" data-club-title maxlength="40" value="${H(t)}" placeholder="${['Lord of the Sofa','Silver Spoon','Bronze at Best'][n]||''}" autocomplete="off"></div>`).join('')}</div>${d.titles.length<20?'<button type="button" class="subtle-link" data-club-more>'+mark('plus')+' Another place</button>':''}
 <div class="club-title-row last"><label for="club-last">Last place</label><input id="club-last" maxlength="40" value="${H(d.last)}" placeholder="Keeper of the Wooden Spoon" autocomplete="off"></div><p class="small muted">Last place always gets this one, however many of you there are. Players can also give each other a title of their own, on the standings.</p></section>
 <div class="field-error" role="alert"></div><div class="make-actions"><button type="submit" class="button button-primary">${d.id?'Save':'Send the invitations'}</button><button type="button" class="button button-outline" data-club-cancel>Cancel</button></div></form>`;
}
function readClub(){const f=$('#club-form'),d=clubs.edit;if(!f||!d)return;Object.assign(d,{name:$('#club-name').value,start:$('#club-start').value,end:$('#club-end').value,last:$('#club-last').value,titles:[...f.querySelectorAll('[data-club-title]')].map(x=>x.value),members:[...f.querySelectorAll('[name=member]:checked')].map(x=>x.value),kind:f.querySelector('[name=kind]:checked')?.value||d.kind})}
async function smallPicture(source,size){
 const image=new Image();image.src=source;await image.decode();const side=Math.min(image.naturalWidth||size,image.naturalHeight||size),canvas=document.createElement('canvas');canvas.width=canvas.height=size;
 canvas.getContext('2d').drawImage(image,((image.naturalWidth||size)-side)/2,((image.naturalHeight||size)-side)/2,side,side,0,0,size,size);const out=canvas.toDataURL('image/webp',.82);return out.startsWith('data:image/webp')?out:canvas.toDataURL('image/jpeg',.82);
}
const myFace=()=>smallPicture(state.profile.avatar,72).catch(()=>'');
const clubPost=async body=>{const r=await api('/championships',{method:'POST',body:JSON.stringify(body)});clubs.data={...clubs.data,clubs:r.clubs};return r};

// ---- on the home page
const FINISHED={games:'Completed a game',books:'Finished a book',movies:'Watched a film',shows:'Finished a show'};
const homeClub=()=>joined().find(c=>c.id===(state.clubPick??state.profile.feed?.who));
function clubHome(c){const list=clubTotals(c);return `<section class="friend-snapshot club-home"><div class="friends-title"><h3>${clubPic(c)} ${H(c.name)}</h3><span>${CLUB_KINDS[c.kind][0]} · ${H(clubWhen(c))}</span></div><div class="club-home-grid">${homeFold('standings','Standings','',`<div class="friend-snapshot-card">${clubTable(c,list,true)}</div>`)}${homeFold('everyone','Latest From Everyone','',`<div class="friend-snapshot-card">${clubFeed(c,7)}</div>`)}</div></section><div class="v7-friend-link"><button type="button" class="button button-primary" data-club-open="${c.id}">Open the championship →</button></div>`}
const clubBanner=()=>{const c=invited()[0];return c?`<div class="sample-banner club-banner" role="status"><div><b>${H(c.host)} invites you to ${H(c.name)}</b><span>A championship with ${fmt(c.players.length)} players. You only take part if you accept.</span></div><div class="sample-actions"><button type="button" class="button button-primary" data-to="championships">Have a look</button></div></div>`:''};
const clubBannerShow=()=>{const el=$('#club-banner');if(el)el.innerHTML=clubBanner()+(rooms.data?roomBanner():'')};

// ---- events
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;const fail=x=>toast(x.message,true);
 if(hit('[data-club-start]')){clubs.edit=clubDraft();clubs.open='';navigate('championships')}
 else if(hit('[data-club-new]')){clubs.edit=clubDraft();clubs.open='';render();window.scrollTo({top:0})}
 else if(b=hit('[data-club-open]')){clubs.open=b.dataset.clubOpen;clubs.edit=null;clubs.period='all';state.page==='championships'?render():navigate('championships');window.scrollTo({top:0})}
 else if(hit('[data-club-close]')){clubs.open='';render()}
 else if(b=hit('[data-club-edit]')){clubs.edit=clubDraft(clubs.data.clubs.find(c=>c.id===b.dataset.clubEdit));render();window.scrollTo({top:0})}
 else if(hit('[data-club-cancel]')){clubs.edit=null;render()}
 else if(hit('[data-club-more]')){readClub();clubs.edit.titles.push('');render();$(`#club-title-${clubs.edit.titles.length-1}`)?.focus()}
 else if(hit('[data-club-nopic]')){readClub();clubs.edit.pic='';render()}
 else if(b=hit('[data-club-period]')){clubs.period=b.dataset.clubPeriod;render()}
 else if(b=hit('[data-club-yes]'))busyButton(b,async()=>{await clubPost({do:'answer',id:b.dataset.clubYes,yes:true,face:await myFace()});clubs.open='';render();toast('You’re in! The scores arrive within a minute or two.')});
 else if(b=hit('[data-club-no]'))busyButton(b,async()=>{await clubPost({do:'answer',id:b.dataset.clubNo,yes:false});render();toast('Turned down')});
 else if(b=hit('[data-club-leave]')){if(confirm('Leave this championship? Your scores disappear from it for everyone. You can accept again later.'))busyButton(b,async()=>{await clubPost({do:'answer',id:b.dataset.clubLeave,yes:false});clubs.open='';render()})}
 else if(b=hit('[data-club-delete]')){if(confirm('Delete this championship for everyone? Nobody’s own scores are touched.'))busyButton(b,async()=>{await clubPost({do:'delete',id:b.dataset.clubDelete});clubs.open='';render();toast('Championship deleted')})}
 else if(b=hit('[data-club-give]')){const c=clubs.data.clubs.find(x=>x.id===clubs.open),p=c?.players.find(x=>x.pid===b.dataset.clubGive);if(!p)return;const title=prompt(`A title for ${p.name} (empty takes it away):`,p.given?.title||'');if(title!==null)clubPost({do:'title',id:c.id,player:p.pid,title}).then(()=>render()).catch(fail)}
 else if(b=hit('[data-club-pick]')){state.clubPick=b.dataset.clubPick;const el=$('#friends-home-slot');if(el)el.innerHTML=friendHome()}
});
document.addEventListener('change',async e=>{
 if(e.target.id==='club-pic'&&e.target.files?.[0]){readClub();const url=URL.createObjectURL(e.target.files[0]);try{clubs.edit.pic=await smallPicture(url,160);render()}catch{toast('That picture could not be read.',true)}finally{URL.revokeObjectURL(url)}}
 else if(e.target.id==='club-home'){const on=e.target.checked;try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({feed:{...state.profile.feed,who:on?e.target.dataset.club:''}})}));delete state.clubPick;toast(on?'It’s on your home page now':'Your home page shows one friend at a time again')}catch(x){e.target.checked=!on;toast(x.message,true)}}
});
const clubSubmit={'club-form':async()=>{readClub();const d=clubs.edit,r=await clubPost({do:'save',...d,id:d.id||undefined,face:await myFace()});clubs.edit=null;clubs.open=r.id;render();window.scrollTo({top:0});toast(d.id?'Saved':'Your friends get the invitation the next time your dashboards talk')}};
