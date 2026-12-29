/* Your Media Dashboard: the tabs on a library page, the calendar, and unwatched episodes. Dates are collected by app.py and
   releases.py on this PC. Loaded before app.js; everything here runs once app.js has started. */
'use strict';
const cal={all:false,data:null,busy:false,error:'',month:'',day:'',types:null},unw={data:null,error:''};
const waitName=type=>state.profile.waiting?.[type]||'Wishlist';
const isWaiting=i=>statusBase(i.attrs.status)==='Wishlist';
const TABS={waiting:type=>waitName(type),calendar:()=>'Calendar',unwatched:()=>'Unwatched Episodes'};
const tabsOf=type=>['all',...(isOwn(type)?['waiting']:type==='shows'?['calendar','unwatched','waiting']:['calendar','waiting'])];
function libraryTabs(type){
 const n=totals(type).filter(isWaiting).length;
 return `<div class="ach-tabs lib-tabs" role="tablist" aria-label="${H(names[type])}">${tabsOf(type).map(t=>`<button type="button" class="ach-tab ${state.libTab===t?'selected':''}" data-lib-tab="${t}" role="tab" aria-selected="${state.libTab===t}">${t==='all'?'Collection':H(TABS[t](type))}${t==='waiting'&&n?` <i>${fmt(n)}</i>`:''}</button>`).join('')}</div>`;
}
const calTypes=()=>state.page==='calendar'||cal.all?builtIn():[state.page];
const libTabBody=type=>state.libTab==='calendar'?`<div id="calendar">${calendarBody(calTypes())}</div>`:`<div id="unwatched">${unwatchedBody()}</div>`;
// The calendar with every library in it is on the tab of each of them. Old links to it end up there.
function calendarPlace(){const t=builtIn()[0];cal.all=true;return t?[t,'calendar']:['calendar','']}
const calendarPage=()=>`${heading('Calendar','What’s coming: new episodes, and everything on your waiting lists.','✦ — COMING UP —')}<div id="calendar">${calendarBody(builtIn())}</div>`;
const calendarOpen=()=>state.page==='calendar'||Boolean(names[state.page])&&state.libTab==='calendar';
const unwatchedOpen=()=>state.page==='shows'&&state.libTab==='unwatched';

// ---- calendar
const monthOf=d=>d.slice(0,7),thisMonth=()=>monthOf(localDate()),addDays=(d,n)=>{const x=new Date(d+'T12:00:00Z');x.setUTCDate(x.getUTCDate()+n);return x.toISOString().slice(0,10)};
const moveMonth=(m,n)=>{const [y,x]=m.split('-').map(Number);return new Date(Date.UTC(y,x-1+n,1)).toISOString().slice(0,7)};
const monthName=m=>new Date(m+'-15T12:00:00Z').toLocaleDateString('en-GB',{month:'long',year:'numeric',timeZone:'UTC'});
const dayName=d=>{const n=Math.round((Date.parse(d)-Date.parse(localDate()))/864e5);return n===0?'Today':n===1?'Tomorrow':n===-1?'Yesterday':n>1&&n<7?new Date(d+'T12:00:00').toLocaleDateString('en-GB',{weekday:'long'}):new Date(d+'T12:00:00').toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short',...(d.slice(0,4)===localDate().slice(0,4)?{}:{year:'numeric'})})};
async function loadCalendar(){
 try{cal.data=await api('/calendar');cal.error=''}catch(e){cal.error=e.message}
 clearTimeout(loadCalendar.timer);if(calendarOpen()){calShow();if(cal.data?.left||cal.busy)loadCalendar.timer=setTimeout(loadCalendar,4000)}cal.busy=false;
}
function calShow(){const box=$('#calendar');if(box&&!box.querySelector('select:focus'))box.innerHTML=calendarBody(calTypes())}
// Several episodes of one show on the same day are one line: a whole season often arrives at once.
function calEvents(types){
 const out=new Map();
 for(const e of cal.data?.events||[]){
  if(!types.includes(e.type))continue;const key=e.item+'|'+e.date+'|'+(e.kind==='episode'?e.s:e.what),old=out.get(key);
  if(old)old.more.push(e);else out.set(key,{...e,more:[]});
 }
 return [...out.values()].map(e=>{
  const all=[e,...e.more];if(e.kind!=='episode')return {...e,label:e.what==='Out'?'Comes out':e.what};
  const n=all.map(x=>x.n).filter(x=>x!==null),place=n.length>1?`S${e.s} E${Math.min(...n)}–${Math.max(...n)}`:n.length?`S${e.s} E${n[0]}`:'Special';
  return {...e,seen:all.every(x=>x.seen),label:all.some(x=>x.first)?`Season ${e.s} starts${n.length>1?` (${n.length} episodes)`:''}`:place+(all.length===1&&e.what&&e.what!==`Episode ${e.n}`?` · ${e.what}`:''),place};
 });
}
const coming=e=>e.date>localDate()?e.label:e.kind==='episode'?e.label:e.label==='Comes out'?(e.date===localDate()?'Out today':'Out now'):e.label;
function calRow(e){
 const i=state.items.find(x=>x.id===e.item);
 return `<div class="cal-row ${e.seen?'seen':''}" data-entry="${e.item}" role="button" tabindex="0">${i&&cover(i,'recent-cover')||`<span class="recent-placeholder" aria-hidden="true">${typeMark(e.type)}</span>`}<div><b>${H(e.title)}${i&&seasonName(i)&&e.kind!=='episode'?`, ${H(seasonName(i).toLowerCase())}`:''}</b><small>${H(coming(e))}${e.own?' · your own date':''}</small></div>${e.seen?'<span class="pill cal-seen">Watched</span>':`<span class="cal-kind" aria-hidden="true">${typeMark(e.type)}</span>`}</div>`;
}
function calendarBody(all){
 if(!cal.data){return cal.error?`<p class="field-error">${H(cal.error)}</p>`:'<p class="guide-look"><i aria-hidden="true"></i>Getting your dates…</p>'}
 cal.month||=thisMonth();const today=localDate(),types=all.length>1&&cal.types?all.filter(t=>cal.types.has(t)):all,events=calEvents(types),by={};
 for(const e of events)if(e.date.length===10)(by[e.date]??=[]).push(e);
 const [y,m]=cal.month.split('-').map(Number),count=new Date(Date.UTC(y,m,0)).getUTCDate(),offset=(new Date(Date.UTC(y,m-1,1)).getUTCDay()+6)%7,days=Array(offset).fill('<span class="cal-space"></span>');
 for(let d=1;d<=count;d++){const day=`${cal.month}-${String(d).padStart(2,'0')}`,list=by[day]||[];
  days.push(`<button type="button" class="cal-day ${day===today?'today':''} ${day===cal.day?'selected':''} ${list.length?'has':''}" data-cal-day="${day}" aria-pressed="${day===cal.day}" aria-label="${H(new Date(day+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'long'}))}: ${list.length?H(list.map(e=>`${e.title}, ${coming(e)}`).join('; ')):'nothing'}"><b>${d}</b>${list.slice(0,3).map(e=>`<i class="cal-chip ${e.type} ${e.seen?'seen':''}"><span>${H(e.title)}</span>${e.place?` <em>${H(e.place)}</em>`:''}</i>`).join('')}${list.length>3?`<small>+${list.length-3} more</small>`:''}</button>`)}
 const until=addDays(today,120),next=events.filter(e=>e.date.length===10&&e.date>=today&&e.date<=until&&!e.seen),groups=[...new Set(next.map(e=>e.date))].slice(0,30);
 const later=events.filter(e=>e.date.length===10&&e.date>until&&!e.seen),vague=events.filter(e=>e.date.length<10&&e.date>=today.slice(0,e.date.length));
 const known=new Set((cal.data.events||[]).map(e=>e.item)),none=state.items.filter(i=>types.includes(i.type)&&isWaiting(i)&&!known.has(i.id)&&!isPast(i)),picked=cal.day&&monthOf(cal.day)===cal.month?by[cal.day]||[]:null;
 const which=names[state.page]&&builtIn().length>1?`<div class="where-tabs" role="radiogroup" aria-label="Which dates">${[['',`Only ${H(names[state.page].toLowerCase())}`],['all','Everything']].map(([k,l])=>`<label><input type="radio" name="cal-all" value="${k}" ${Boolean(k)===cal.all?'checked':''}><span>${l}</span></label>`).join('')}</div>`:'';
 return `${which}${all.length>1?`<div class="cal-types" role="group" aria-label="Show">${all.map(t=>`<button type="button" class="ach-period-button ${types.includes(t)?'selected':''}" data-cal-type="${t}" aria-pressed="${types.includes(t)}">${typeMark(t)} ${H(names[t])}</button>`).join('')}</div>`:''}
 <div class="cal-layout"><section class="panel cal-panel"><div class="ach-cal-tools"><button type="button" data-cal-move="-1" class="button button-outline" aria-label="Previous month">←</button><strong>${H(monthName(cal.month))}</strong><button type="button" data-cal-move="1" class="button button-outline" aria-label="Next month">→</button>${cal.month===thisMonth()?'':'<button type="button" class="subtle-link" data-cal-move="0">Today</button>'}</div>
 <div class="cal-grid">${['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(x=>`<span class="cal-week">${x}</span>`).join('')}${days.join('')}</div>
 ${picked?`<div class="cal-picked"><h3>${H(dayName(cal.day))}</h3>${picked.map(calRow).join('')||'<p class="small muted">Nothing on this day.</p>'}</div>`:''}</section>
 <section class="panel cal-next"><h3>Coming up</h3>${groups.map(d=>`<h4>${H(dayName(d))}</h4>${next.filter(e=>e.date===d).map(calRow).join('')}`).join('')||`<p class="small muted">Nothing in the next few months.</p>`}
 ${later.length?`<details><summary>Later (${fmt(later.length)})</summary>${later.slice(0,80).map(e=>`<h4>${H(dayName(e.date))}</h4>${calRow(e)}`).join('')}</details>`:''}
 ${vague.length?`<h4>No exact day yet</h4>${vague.map(e=>calRow({...e,label:`${e.date.length===4?'Some time in '+e.date:labelDate(e.date)}`})).join('')}`:''}
 ${none.length?`<details><summary>No date found (${fmt(none.length)})</summary><p class="small muted">Know when it’s out? Open it, press <b>Edit entry</b> and fill in the release date.</p>${none.slice(0,80).map(i=>`<div class="cal-row" data-entry="${i.id}" role="button" tabindex="0">${cover(i,'recent-cover')||`<span class="recent-placeholder" aria-hidden="true">${typeMark(i.type)}</span>`}<div><b>${H(i.title)}</b><small>${H(status(i))}</small></div></div>`).join('')}</details>`:''}</section></div>
 ${calendarFoot()}`;
}
// Something from years ago without a date isn't "coming".
const isPast=i=>/^\d{4}$/.test(String(i.attrs.year||''))&&+i.attrs.year<new Date().getFullYear();
function calendarFoot(){
 const d=cal.data,own=state.profile.calendar||{},option=(v,l,on)=>`<option value="${v}" ${on?'selected':''}>${H(l)}</option>`;
 return `<section class="panel cal-foot"><p class="small">${d.left?`Looking up ${fmt(d.left)} ${d.left===1?'date':'dates'}…${d.stuck?' The website is busy, so it tries again in ten minutes.':''}`:d.checked?`Checked ${H(agoText(d.checked))}.`:'Not checked yet.'} <button type="button" class="subtle-link" data-cal-check ${d.left&&!d.stuck?'disabled':''}>Check now</button></p>
 <p class="small muted">In here: the episodes in your episode guides, and anything you’ve marked <b>${[...new Set(TYPES().map(waitName))].map(H).join('</b>, <b>')}</b> or <b>Up Next</b>. Dates come from TVmaze, Wikidata and TMDB, and can be wrong or change. A release date you fill in yourself always counts.</p>
 <div class="cal-settings"><label>Look for new dates <select id="cal-every">${option('half','twice a day',own.every==='half')}${option('day','once a day',own.every==='day')}${option('week','once a week',own.every==='week')}${option('off','only when I press Check now',own.every==='off')}</select></label><label>Release dates for <select id="cal-country">${option('','wherever it’s out first',!own.country)}${Object.entries(state.profile.countries||{}).sort((a,b)=>a[1].localeCompare(b[1])).map(([k,v])=>option(k,v,own.country===k)).join('')}</select></label></div>${names.movies&&!state.profile.tmdb?'<p class="small muted">For better film dates per country, add a free TMDB key in <button type="button" class="subtle-link" data-to="settings" data-at="art-keys">Settings → Connections</button>.</p>':''}</section>`;
}

// ---- unwatched episodes: one line per show, never the whole list
async function loadUnwatched(){try{unw.data=(await api('/episodes/unwatched',{method:'POST',body:'{}'})).shows;unw.error=''}catch(e){unw.error=e.message}const box=$('#unwatched');if(box)box.innerHTML=unwatchedBody()}
function unwatchedBody(){
 if(!unw.data)return unw.error?`<p class="field-error">${H(unw.error)}</p>`:'<p class="guide-look"><i aria-hidden="true"></i>Looking through your guides…</p>';
 const row=s=>{const i=state.items.find(x=>x.id===s.item),e=s.next;if(!i)return '';
  return `<li class="unw-row"><button type="button" class="unw-show" data-entry="${i.id}">${cover(i,'recent-cover')||`<span class="recent-placeholder" aria-hidden="true">${typeMark('shows')}</span>`}<span><b>${H(i.title)}</b><small>${fmt(s.done)} of ${fmt(s.total)} watched</small></span></button><div class="unw-next"><b>${e.n===null?'Special':`S${e.s} E${e.n}`}${e.title&&e.title!==`Episode ${e.n}`?` · ${H(e.title)}`:''}</b><small>${[e.date?labelDate(e.date):'',e.min?e.min+' min':''].filter(Boolean).join(' · ')}${s.left>1?`${e.date||e.min?' · ':''}${fmt(s.left-1)} more after this`:''}</small></div><label class="tick unw-tick"><input type="checkbox" data-ep-tick="${i.id}" data-ep-id="${H(e.id)}"><span>Watched</span></label><a class="subtle-link" href="/walkthrough/${i.id}" target="_blank" rel="noopener">Open guide ↗</a></li>`};
 const now=unw.data.filter(s=>s.status==='In-Progress'),rest=unw.data.filter(s=>s.status!=='In-Progress'),bare=activeEntries('shows').filter(i=>!ownEpisodes(i));
 return `<p class="small muted">The next episode of each show. Tick it, and the one after it takes its place.</p>${now.length?`<ul class="unw">${now.map(row).join('')}</ul>`:`<div class="empty-state"><div class="empty-symbol">✦</div><h3>You’re all caught up</h3><p>No unwatched episodes in the shows you’re watching.</p></div>`}
 ${rest.length?`<details class="unw-more" ${now.length?'':'open'}><summary>Shows you’re not in the middle of (${fmt(rest.length)})</summary><ul class="unw">${rest.map(row).join('')}</ul></details>`:''}
 ${bare.length?`<section class="panel make-part"><h3>No episode guide yet</h3><p class="small muted">With one, these show up here too.</p>${bare.map(i=>`<p><b>${H(i.title)}</b> <button type="button" class="button button-outline" data-make-episodes="${i.id}">Make an episode guide</button></p>`).join('')}</section>`:''}`;
}

// ---- marking an episode from outside its guide, and finishing a show
const swapItem=item=>{const n=state.items.findIndex(i=>i.id===item.id);if(n>=0)state.items[n]=item;else state.items.unshift(item)};
function undoToast(text,act){const e=document.createElement('div');e.className='toast with-undo';e.innerHTML=`<span>✓ ${H(text)}</span><button type="button">Undo</button>`;e.querySelector('button').onclick=()=>{e.remove();act()};$('#toasts').append(e);setTimeout(()=>e.remove(),9000)}
async function markEpisode(id,episode='',on=true){
 const r=await api('/episodes/tick',{method:'POST',body:JSON.stringify({item:id,...(episode?{id:episode}:{}),on})});swapItem(r.item);cal.data=null;
 if(unwatchedOpen())await loadUnwatched();else if(['home','shows','calendar'].includes(state.page)&&$('#modal-root').classList.contains('hidden'))render();
 const e=r.episode,name=`${e.n===null?'Special':`S${e.s} E${e.n}`} of ${r.item.title}`;
 if(on){undoToast(`${name} watched`,()=>markEpisode(id,e.id,false).catch(x=>toast(x.message,true)));askFinished(id)}else toast(`${name} is unwatched again`);
}
const finishAsked=()=>{try{return JSON.parse(localStorage.getItem('finish-asked')||'{}')||{}}catch{return {}}};
const allTicked=i=>ownEpisodes(i)&&i.guide_progress.episodes.total>0&&i.guide_progress.episodes.done===i.guide_progress.episodes.total;
// just: the show that was ticked a moment ago. Without it, only shows that are really over are asked about.
function askFinished(just=0){
 if(!$('#modal-root').classList.contains('hidden')||$('#app').classList.contains('hidden')||dragged)return;const asked=finishAsked();
 const i=state.items.find(x=>x.type==='shows'&&allTicked(x)&&!['Completed','Abandoned'].includes(statusBase(x.attrs.status))&&asked[x.id]!==x.guide_progress.episodes.total&&(x.id===just||x.guide_progress.finished));if(!i)return;
 const over=i.guide_progress.finished;
 openModal(`<div class="modal finish-modal" role="dialog" aria-modal="true" aria-label="Finished?" data-finish="${i.id}">${modalTop('ALL EPISODES WATCHED',H(i.title))}<div class="finish-body">${cover(i,'detail-img')}<div><p><b>${over?'Looks like you’ve finished this one. Mark it as complete?':'You’re up to date. No new episode has been announced.'}</b></p><p class="small muted">${over?'Its status becomes Completed, with today as the day you finished.':'More may come. If you leave it, new episodes show up by themselves. You can also mark it as complete now.'}</p></div></div><div class="modal-footer"><div></div><div class="right-actions"><button type="button" class="button ${over?'button-outline':'button-primary'}" data-finish-later>${over?'Not yet':'Keep it going'}</button><button type="button" class="button ${over?'button-primary':'button-outline'}" data-finish-yes>Mark as complete</button></div></div></div>`);
 // However it is closed, it isn't asked again until there are more episodes.
 asked[i.id]=i.guide_progress.episodes.total;try{localStorage.setItem('finish-asked',JSON.stringify(asked))}catch{}
}

// ---- events
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);let b;
 if(b=hit('[data-lib-tab]')){libraryAt(b.dataset.libTab)}
 else if(b=hit('[data-cal-move]')){const n=+b.dataset.calMove;cal.month=n?moveMonth(cal.month,n):thisMonth();cal.day='';calShow()}
 else if(b=hit('[data-cal-day]')){cal.day=cal.day===b.dataset.calDay?'':b.dataset.calDay;calShow();$(`[data-cal-day="${b.dataset.calDay}"]`)?.focus()}
 else if(b=hit('[data-cal-type]')){const all=builtIn();cal.types??=new Set(all);const t=b.dataset.calType;cal.types.has(t)?cal.types.delete(t):cal.types.add(t);if(!cal.types.size)cal.types=null;calShow()}
 else if(b=hit('[data-cal-check]')){b.disabled=true;api('/calendar',{method:'POST',body:'{}'}).then(()=>{toast('Looking for new dates');cal.busy=true;setTimeout(loadCalendar,1500)}).catch(x=>toast(x.message,true))}
 else if(hit('[data-finish-later]'))closeModal();
 else if(b=hit('[data-finish-yes]')){const id=+hit('[data-finish]').dataset.finish;busyButton(b,async()=>{swapItem((await api('/episodes/complete',{method:'POST',body:JSON.stringify({item:id})})).item);closeModal();render();toast('Marked as complete')})}
});
document.addEventListener('change',async e=>{
 const t=e.target;
 if(t.name==='cal-all'){cal.all=Boolean(t.value);calShow();$('[name=cal-all]:checked')?.focus()}
 else if(t.dataset?.epTick){t.disabled=true;try{await markEpisode(+t.dataset.epTick,t.dataset.epId||'')}catch(x){t.checked=false;t.disabled=false;toast(x.message,true)}}
 else if(t.id==='cal-every'||t.id==='cal-country'){try{applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({calendar:{every:$('#cal-every').value,country:$('#cal-country').value}})}));t.blur();toast('Saved');cal.busy=true;setTimeout(loadCalendar,1200)}catch(x){toast(x.message,true)}}
});
function libraryAt(tab){state.libTab=tab;state.filter='all';state.q='';stopPicking();history.replaceState(null,'','#'+state.page+(tab==='all'?'':'-'+tab));render()}
