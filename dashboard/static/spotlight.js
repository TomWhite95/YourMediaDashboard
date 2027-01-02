/* Your Media Dashboard: watch a month or a year back as a show. This chooses which one; static/show/ has the show itself, and is only loaded when it's
   wanted. Loaded before app.js; everything runs once app.js has started. */
'use strict';
const showDated=i=>{const d=String(i.attrs.completed_date||'').slice(0,10);return PARTIAL.test(d)?d:''};
// What the show gets to see: nothing private, no samples, and saved lines only when you say so.
function showThings(){
 return state.items.filter(i=>names[i.type]&&!isPrivate(i)&&!state.samples?.includes(i.id)).map(i=>{
  const a=i.attrs,done=isCompleted(i),season=i.type==='shows'?seasonName(i):'',minutes=Number(a.total_minutes)||0,unit=i.type==='books'?'pages':isOwn(i.type)?amountUnit(i.type,2):'hours';
  return {id:i.id,t:i.type,title:season?`${i.title}, ${season}`:i.title,by:String(filled(i,'creator')||''),genre:String(filled(i,'genre')||''),series:String(filled(i,'series')||(season?i.title:'')),len:Number(a.length)||(unit==='hours'?Math.round(minutes/6)/10:0),unit,rating:numericGameRating(a.rating)||0,year:parseInt(a.year,10)||0,start:String(a.start_date||''),date:done?showDated(i):'',done:done&&Boolean(showDated(i)),stopped:['Abandoned','On Hold'].includes(statusBase(a.status))?String(a.stopped_date||''):'',quote:showQuotes()?String(a.quote||'').trim():'',cover:i.cover||''}});
}
const showQuotes=()=>{try{return localStorage.getItem('show-quotes')==='1'}catch{return false}},showShort=()=>{try{return localStorage.getItem('show-short')==='1'}catch{return false}};
let showModules=null,showNow=null;
const showCss=()=>{if(document.getElementById('show-css'))return;const l=document.createElement('link');l.id='show-css';l.rel='stylesheet';l.href='/static/show/show.css';document.head.append(l)};
const showLoad=()=>(showCss(),showModules||=Promise.all([import('/static/show/player.js'),import('/static/show/scenes.js'),import('/static/show/story.js')]).then(([p,s,t])=>({...p,...s,...t})).catch(x=>{showModules=null;throw x}));
async function showPlay(period,b){
 await busyButton(b,async()=>{
  const S=await showLoad().catch(()=>{throw Error('The show could not be loaded. Reload the page and try again.')}),own=TYPES().filter(isOwn);if(feature('achievements')&&!state.achievements)state.achievements=await api('/achievements').catch(()=>null);
  S.KINDS.types=['games','books','movies','shows',...own].filter(t=>names[t]);own.forEach((t,n)=>{S.KINDS.noun[t]=[lowOne(t),lowName(t)];S.MEDIA[t]=['#8FD07A','#B79AE8','#F2A541','#7BD3C4'][n%4]});
  const hidden=new Set(state.items.filter(i=>isPrivate(i)||state.samples?.includes(i.id)).map(i=>i.id)),ach=feature('achievements')?(state.achievements?.achievements||[]).filter(a=>a.date&&a.date.length>12&&!hidden.has(a.id)).map(a=>({at:a.date,title:a.achievement,pts:Number(a.points)||0,game:a.title})):[];
  showNow=await S.play(showThings(),ach,period,localDate(),{short:showShort(),quotes:showQuotes(),other:()=>navigate('spotlight')});
 });
}
MORE.spotlight={crumb:'Watch it back',open(){showPeriods=null;showLoad().then(()=>{if(state.page==='spotlight')moreAgain()}).catch(()=>{})},
 draw(){
  showLoad().then(S=>{const box=$('#show-pick');if(!box||box.dataset.done)return;box.dataset.done='1';showPeriods=S.periods(showThings(),localDate());box.innerHTML=showChoices()}).catch(x=>{const box=$('#show-pick');if(box)box.innerHTML='<p>The show could not be loaded. Reload the page and try again.</p>'});
  return `${moreBack('rewind','Yearly rewind')}${heading('Watch it back','Pick a year for the full show, or a month for a quick one.','✦ — REWIND SPOTLIGHT —')}<section class="panel" id="show-pick"><p class="small muted" role="status">One moment…</p></section>
  <section class="panel"><label class="tick switch-line"><input type="checkbox" role="switch" data-show-set="short" ${showShort()?'checked':''}><span><b>Keep it short</b><br>About half as long.</span></label><label class="tick switch-line"><input type="checkbox" role="switch" data-show-set="quotes" ${showQuotes()?'checked':''}><span><b>Use lines I saved</b><br>Now and then, one of the quotes in your entries.</span></label><p class="small muted">It’s made on this page, out of what you finished. Private entries are never in it, and nothing is sent anywhere. There’s music. It respects “reduce motion”.</p></section>`;
 },
 click(hit){const b=hit('[data-show]');if(!b)return;let p=b.dataset.show;if(p==='?'){const all=showPeriods.flatMap(y=>[y.y,...y.months.filter(m=>m.n>1).map(m=>m.m)]);p=all[Math.floor(Math.random()*all.length)]}showPlay(p,b)},
 change(t){if(t.dataset.showSet)try{localStorage.setItem('show-'+t.dataset.showSet,t.checked?'1':'0')}catch{}}};
let showPeriods=null;
const MONTH_WORDS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function showChoices(){
 const p=showPeriods;if(!p.length)return '<h2>Nothing to show yet</h2><p>Finish something and give it a date, and it gets a show of its own.</p>';
 return `<div class="make-actions" style="margin:0 0 16px"><button type="button" class="button button-outline" data-show="?">${mark('dice')} Surprise me</button></div><div class="show-years">${p.slice(0,12).map(y=>`<button type="button" class="show-ticket" data-show="${y.y}"><b>${y.y}</b><span>The full show<br>${fmt(y.n)} finished${y.y===localDate().slice(0,4)?' so far':''}</span></button>`).join('')}</div>${p.slice(0,12).map((y,n)=>y.months.length?`<details ${n?'':'open'}><summary><b>Months of ${y.y}</b></summary><div class="show-months">${y.months.map(m=>`<button type="button" data-show="${m.m}"><b>${MONTH_WORDS[+m.m.slice(5)-1]}</b><span>${fmt(m.n)} finished</span></button>`).join('')}</div></details>`:'').join('')}`;
}
// On the Yearly rewind page, above the numbers.
const rewindPlay=(y,n)=>n?(showCss(),`<div class="rewind-play"><div><b>Watch ${H(y)} back</b><p>An animated show, made out of what you finished. With music.</p></div><div class="make-actions" style="margin:0"><button type="button" class="button button-primary" data-show-now="${H(y)}">▶ Play the show</button><button type="button" class="button button-outline" data-to="spotlight">Pick a month</button></div></div>`):'';
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-show-now]');if(b)showPlay(b.dataset.showNow,b)});
