/* Your Media Dashboard. Vanilla JS, no CDNs, no third-party analytics.
   Profile, friends management and the How to use page live in suite.js. */
'use strict';
// Trimmed to the libraries chosen in Settings once the profile has loaded.
const allNames={games:'Games',books:'Books',movies:'Movies',shows:'Shows'};
const names={...allNames};
const TYPES=()=>Object.keys(names);
const singular={games:'Game',books:'Book',movies:'Movie',shows:'Show'};
const emoji={games:'🎮',books:'📖',movies:'🎬',shows:'📺'};
const legend={games:'Play',books:'Read',movies:'Watch',shows:'Watch'};
const fields={
 games:[['genre','Genre'],['platform','Platform'],['year','Release year','number'],['creator','Developer'],['status','Status','status'],['length','How long it took you (hours)','number'],['rating','Rating'],['completed_date','Completion date','date'],['stopped_date','Date you stopped or paused','date'],['start_date','Start date','date'],['ownership','Ownership (store/physical)'],['subscription','Subscription'],['cost','Money spent'],['installation_size','Installation size'],['quote','Top quote','textarea'],['links','Related links (one per line)','textarea'],['notes','Notes / thoughts','textarea']],
 books:[['creator','Author'],['genre','Genre'],['platform','Format','format'],['listening_platform','Where you listened'],['narrator','Narrator'],['length','Pages','number'],['year','Publication year','number'],['status','Status','status'],['series','Series'],['series_number','Series number'],['rating','Rating'],['completed_date','Completion date','date'],['stopped_date','Date you stopped or paused','date'],['start_date','Start date','date'],['progress_percent','Reading progress (%)','percent'],['ownership','Ownership'],['quote','Favourite quote','textarea'],['review','Brief review','textarea'],['links','Related links (one per line)','textarea'],['notes','Notes / thoughts','textarea']],
 movies:[['creator','Director'],['genre','Genre'],['platform','Viewing platform'],['length','How long it took to watch (hours)','number'],['year','Release year','number'],['status','Status','status'],['series','Series'],['series_number','Series number'],['rating','Rating'],['completed_date','Date watched','date'],['stopped_date','Date you stopped or paused','date'],['start_date','Start date','date'],['ownership','Ownership'],['quote','Favourite quote','textarea'],['review','Brief review','textarea'],['links','Related links (one per line)','textarea'],['notes','Notes / thoughts','textarea']],
 shows:[['scope','What are you adding?','scope'],['creator','Network'],['genre','Genre'],['platform','Viewing platform'],['length','How long it took to watch (hours)','number'],['year','Release year','number'],['status','Status','status'],['series_number','Season','with-scope'],['series','Franchise (if it has one)'],['rating','Rating'],['completed_date','Date watched','date'],['stopped_date','Date you stopped or paused','date'],['start_date','Start date','date'],['ownership','Ownership'],['quote','Favourite quote','textarea'],['review','Brief review','textarea'],['links','Related links (one per line)','textarea'],['episode_guide_url','Episode guide URL'],['notes','Notes / thoughts','textarea']]
};
const state={profile:{name:'',display:'',features:{},libraries:[],avatar:''},friendId:'',items:[],page:'home',view:'grid',filter:'all',q:'',sort:'added',year:new Date().getFullYear(),modal:null,csrf:null,friends:null,friendLibrary:null,friendLibraryFilter:'all',friendLibraryQuery:'',friendLibraryStatus:'all',friendLibraryGuide:'all',friendLibraryRating:'all',friendLibrarySort:'added',achievements:null,achievementTab:'overview',achievementRivalryPeriod:'monthly',achievementRivalryAnchor:null,achievementDay:'',achievementMonth:new Date().toISOString().slice(0,7),achievementYear:new Date().getFullYear(),chartYear:new Date().getFullYear(),libTab:'all'};
const $=s=>document.querySelector(s);
const H=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const txt=s=>H(s).replace(/\n/g,'<br>');
const fmt=n=>(Number(n)||0).toLocaleString('en-GB');
const isCompleted=i=>statusBase(i.attrs.status,i.attrs.status_like)==='Completed';
const status=i=>i.attrs.status||'Uncategorised';
for(const list of Object.values(fields))list.splice(list.findIndex(f=>f[0]==='status')+1,0,['categories','Your categories','categories']);
const filled=(i,key)=>i.attrs?.[key] && !['#REF!','0.0000'].includes(i.attrs[key]) ? i.attrs[key] : '';
// Imported Excel percentages may be stored as fractions (e.g. 0.42 means 42%).
// New manual values use whole percentages (e.g. 42 means 42%).
function bookProgress(raw){
 const value=String(raw??'').trim();if(value==='')return null;
 const n=Number(value);if(!Number.isFinite(n)||n<0||n>100)return null;
 const pct=n>0&&n<1?Math.round(n*100):n===1&&value.includes('.')?100:n;
 return Math.round(pct);
}

// Only show actual guide measurements. An unreported guide is not 0% complete.
function guidePercent(item,key){
 if(!item.walkthrough_file)return null;
 const value=item.guide_progress?.[key];
 return Number.isInteger(value)&&value>=0&&value<=100?value:null;
}
// 720 of 1000 G is 72%. Rounded down, as in the guides themselves: 100% only when all of it is there.
const wholePercent=(n,of)=>Math.floor(100*n/of+1e-9);
const scorePercent=s=>!s||!Number.isFinite(s.earned)||!Number.isFinite(s.total)||s.total<=0||s.earned<0||s.earned>s.total?null:wholePercent(s.earned,s.total);
const byScore=()=>state.profile.completion!=='guide'&&feature('achievements'),percentsOff=()=>state.profile.completion_off===true;
function gameOverallPercent(item){
 if(!item||item.type!=='games'||!item.walkthrough_file)return null;
 const p=item.guide_progress;if(!p||typeof p!=='object')return null;
 const validCounts=c=>c&&Number.isInteger(c.done)&&Number.isInteger(c.total)&&c.total>0&&c.done>=0&&c.done<=c.total;
 const score=p.gamerscore,direct=byScore()?scorePercent(score):null;if(direct!==null)return direct;
 // The V5.1 contract can supply a complete objective count; prefer it to a core-only metric.
 const objectives=score?.objectives;
 if(objectives&&Number.isInteger(objectives.completed)&&Number.isInteger(objectives.total)&&objectives.total>0&&objectives.completed>=0&&objectives.completed<=objectives.total)return wholePercent(objectives.completed,objectives.total);
 const counts=[p.core,p.optional].filter(validCounts);
 const validScore=score&&Number.isFinite(score.earned)&&Number.isFinite(score.total)&&score.total>0&&score.earned>=0&&score.earned<=score.total;
 if(counts.length===1&&Number.isInteger(p.optional_pct)&&!validCounts(p.optional)&&validScore)return wholePercent(score.earned,score.total);
 if(counts.length){const done=counts.reduce((n,v)=>n+v.done,0),total=counts.reduce((n,v)=>n+v.total,0);return wholePercent(done,total)}
 if(validScore)return wholePercent(score.earned,score.total);
 if(Number.isInteger(p.core_pct)&&p.core_pct>=0&&p.core_pct<=100&&!Number.isInteger(p.optional_pct))return p.core_pct;
 return null;
}
function libraryCompletion(item){
 if(item.type==='games')return gameOverallPercent(item);
 if(item.type==='books')return isCompleted(item)?100:bookProgress(item.attrs.progress_percent);
 if(item.type==='shows')return guidePercent(item,'episodes_pct')??(isCompleted(item)?100:null);
 if(item.type==='movies')return isCompleted(item)?100:null;
 return null;
}
function completionDial(value,label,extra=''){
 if(value===null)return '';
 const pct=Math.max(0,Math.min(100,Math.round(value)));
 return `<div class="completion-dial-unit" aria-label="${H(label)} ${pct}%"><div class="completion-dial ${H(extra)}" style="--pct:${pct}%"><span>${pct}%</span></div><small>${H(label)}</small></div>`;
}
function libraryMetrics(item){
 if(item.type!=='games'||percentsOff())return '';
 const pct=gameOverallPercent(item);
 return pct===null?'':`<div class="poster-metrics">${completionDial(pct,'Completion')}</div>`;
}
function libraryListMetrics(item){
 if(item.type!=='games'||percentsOff())return '';
 const pct=gameOverallPercent(item);return pct===null?'':`<div class="list-metrics">${completionDial(pct,'Completion')}</div>`;
}

// Game ratings are optional, strictly 0.5–5.0 in half-star steps.
// Older non-numeric rating fields are preserved but never treated as stars.
function numericGameRating(value){
 const text=String(value??'').trim();if(!text)return null;
 const n=Number(text);
 return Number.isFinite(n)&&n>=0.5&&n<=5&&Math.abs(n*2-Math.round(n*2))<0.00001?n:null;
}
function gameStars(value){
 const n=numericGameRating(value);if(n===null)return '';
 const width=(n/5*100).toFixed(0);
 return `<div class="game-rating-line" aria-label="Rated ${n} out of 5 stars"><span class="game-rating-stars" aria-hidden="true">★★★★★<span class="game-rating-filled" style="width:${width}%">★★★★★</span></span></div>`;
}
function gameRatingField(value){
 const current=String(value??'').trim(),normal=numericGameRating(current);
 const previous=current&&normal===null?`<option value="${H(current)}" selected>Existing value: ${H(current)}</option>`:'';
 const options=Array.from({length:10},(_,i)=>((i+1)/2)).map(n=>`<option value="${n}" ${normal===n?'selected':''}>${n.toFixed(1)} out of 5 stars</option>`).join('');
 return `<div class="form-field"><label for="field-rating">My star rating</label><select id="field-rating" name="rating"><option value="" ${!current?'selected':''}>Not rated</option>${previous}${options}</select></div>`;
}
function sortMetric(item,field){
 let raw=field==='rating'?(item.attrs?.rating??item.rating):(item.attrs?.length??item.length);
 if(field==='rating')return numericGameRating(raw);
 const n=Number(String(raw??'').trim());return Number.isFinite(n)&&n>0?n:null;
}
function sortByMetric(items,field,ascending=false){
 return items.sort((a,b)=>{const av=sortMetric(a,field),bv=sortMetric(b,field);
  if(av===null&&bv===null)return String(a.title).localeCompare(String(b.title));
  if(av===null)return 1;if(bv===null)return -1;
  return (ascending?av-bv:bv-av)||String(a.title).localeCompare(String(b.title));});
}
const PARTIAL=/^\d{4}(-\d{2}(-\d{2})?)?$/;  // a day, a month or just a year
function sortByDate(items,field,ascending=false){
 const value=i=>String(i.attrs?.[field]??i[field]??'').slice(0,10);
 return items.sort((a,b)=>{const av=value(a),bv=value(b),goodA=PARTIAL.test(av),goodB=PARTIAL.test(bv);
  if(!goodA&&!goodB)return String(a.title).localeCompare(String(b.title));
  if(!goodA)return 1;if(!goodB)return -1;
  return (ascending?av.localeCompare(bv):bv.localeCompare(av))||String(a.title).localeCompare(String(b.title));});
}

function goodreadsLink(item){
 return linkEntries(item.attrs.links).find(entry=>{
  try{const host=new URL(entry.url).hostname.toLowerCase();return host==='goodreads.com'||host.endsWith('.goodreads.com');}catch{return false}
 })?.url||null;
}
const cardDate=i=>i.attrs.completed_date || '';
const labelDate=s=>{if(!s)return '';if(/^\d{4}$/.test(s))return s;if(/^\d{4}-\d{2}$/.test(s))return new Date(s+'-15T12:00:00').toLocaleDateString('en-GB',{month:'short',year:'numeric'});let d=new Date(s+'T12:00:00');return isNaN(d)?s:d.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});};
function toast(text,bad=false){const e=document.createElement('div');e.className='toast';e.textContent=(bad?'⚠ ':'✓ ')+text;$('#toasts').append(e);setTimeout(()=>e.remove(),3300)}
async function api(path,opts={}){
 const headers={'Accept':'application/json',...(opts.body?{'Content-Type':'application/json'}:{}),...(state.csrf&&opts.method&&opts.method!=='GET'?{'X-CSRF-Token':state.csrf}:{})};
 const res=await fetch('/api'+path,{credentials:'same-origin',...opts,headers:{...headers,...opts.headers}});
 if(res.status===401){if(!/^\/(login|password)$/.test(path)){showAuth(false);throw Error('Your session could not be verified. Reload this page and try again. If it keeps happening, check that your browser accepts cookies for this address.')} }
 let data=await res.json().catch(()=>({}));if(!res.ok)throw Error(data.error||'Something went wrong');return data;
}
async function boot(){
 try{const s=await api('/status');state.csrf=s.csrf;
  if(resetCode&&!s.needs_setup)showAuth('reset');else if(s.logged_in)await showApp();else showAuth(s.needs_setup);
 }catch(e){showAuth(false);$('#auth-error').textContent=e.message}
}
// 'setup' is the first start, 'reset' is a new password from the Start menu, and anything else is signing in.
let resetCode='';
function showAuth(setup){
 const mode=setup===true?'setup':setup==='reset'?'reset':'login',fresh=mode!=='login',tagline=$('#auth-description'),pass=$('#auth-pass'),again=$('#auth-again');
 tagline.dataset.tagline??=tagline.textContent;$('#app').classList.add('hidden');$('#auth').classList.remove('hidden');$('#auth-form').dataset.mode=mode;$('#auth-error').textContent='';
 tagline.textContent={setup:'Your collection is ready. Create your personal password to begin.',reset:'Choose a new password. Everything in your dashboard stays.',login:tagline.dataset.tagline}[mode];
 $('#setup-hint').classList.toggle('hidden',!fresh);$('#setup-hint').innerHTML=mode==='setup'?'<b>At least 12 characters. Keep it somewhere safe.</b> If you forget it, you can only reset it on this PC.':'<b>At least 12 characters.</b> You’ll be signed out everywhere else, and linked phones need linking again.';
 $('#auth-label').textContent=mode==='reset'?'New password':'Password';$('#auth-twice').classList.toggle('hidden',!fresh);$('#auth-forgot').classList.toggle('hidden',fresh);$('#auth-forgot').open=false;
 $('#auth-submit').innerHTML={setup:'Create private dashboard',reset:'Save my new password',login:'Enter my dashboard'}[mode]+' <span>↗</span>';
 pass.value=again.value='';pass.autocomplete=fresh?'new-password':'current-password';pass.placeholder=fresh?'At least 12 characters':'Enter your password';again.required=fresh;for(const x of [pass,again])x.minLength=fresh?12:0;
 passShow($('#auth-form .pass-show'),false);
}
// Show or hide what's typed. One button can do two boxes.
function passShow(button,on=button.getAttribute('aria-pressed')!=='true'){button.setAttribute('aria-pressed',on);button.textContent=on?'Hide':'Show';for(const id of button.dataset.pass.split(' '))document.getElementById(id).type=on?'text':'password'}
document.addEventListener('click',e=>{const b=e.target.closest?.('.pass-show');if(b)passShow(b)});
$('#auth-form').addEventListener('submit',async ev=>{
 ev.preventDefault();$('#auth-error').textContent='';const password=$('#auth-pass').value,mode=$('#auth-form').dataset.mode;
 if(mode!=='login'&&password!==$('#auth-again').value){$('#auth-error').textContent='Those two aren’t the same. Press Show to see them.';$('#auth-again').focus();return}
 try{const d=await api({setup:'/setup',reset:'/reset',login:'/login'}[mode],{method:'POST',body:JSON.stringify(mode==='reset'?{code:resetCode,password}:{password})});state.csrf=d.csrf;const s=await api('/status');if(!s.logged_in)throw Error('Password accepted, but the login session was not recognised. Reload and try again; check your tunnel if this continues.');state.csrf=s.csrf;resetCode='';passShow($('#auth-form .pass-show'),false);$('#auth-pass').value=$('#auth-again').value='';await showApp();if(mode==='reset')toast('Your new password is saved')}
 catch(e){$('#auth-error').textContent=e.message}
});
async function showApp(){applyProfile(await api('/profile'));takeItems(await api('/items'));$('#auth').classList.add('hidden');$('#app').classList.remove('hidden');render();if(state.arrive){arriveAt(state.arrive);state.arrive=''}loadFriends();loadAchievements();watchGuides();greetGuide();if(state.page==='friend-library')loadFriendLibrary();watchFilling(true);phoneWatch();sevWatch(true);watchLots(true);freshenEpisodes();watchNews();loadClubs();loadRooms();setTimeout(askFinished,1200);}
// Pages that moved. Old links and bookmarks still arrive.
const PAGES=/^(home|games|books|movies|shows|achievements|rewind|search|help|friend-library|settings|make|ask-ai|maps|remake|import|steam|build|add-guide|find-guide|categories|several|guides|report|episodes|calendar|championships|what-next|steam-guides|new-library|own-[a-z0-9]{4,16})$/;
const MOVED={phone:['settings','phone']};
function navigate(page,at=''){if(MOVED[page])[page,at]=MOVED[page];if(!pageAllowed(page))page='home';if(page==='settings')state.section=SETTINGS[at]?at:at?state.section:'you';if(page==='maps'&&at!=='game'){Object.assign(mapShown,{game:'',d:null,error:'',asked:false})}else if(page==='maps')at='';if(page==='guides')seek={q:'',asked:''};if(page==='add-guide')inbox.done=inbox.busy?inbox.done:null;if(page==='steam-guides')lots=null;if(page==='new-library'){if(!state.keepLib)lib=null;state.keepLib=false;ownKit=null}state.page=page;state.libTab=names[page]&&tabsOf(page).includes(at)?at:'all';if(names[page])at='';state.q='';state.filter='all';state.peek=false;state.cat='';state.ach='';state.category='';importError='';if(!picks.target)stopPicking();state.sort='added';state.view='grid';state.modal=null;$('#sidebar').classList.remove('open');history.replaceState(null,'','#'+page+(names[page]&&state.libTab!=='all'?'-'+state.libTab:''));if(page!=='championships')clubs.edit=null;render();if(['home','games','achievements'].includes(page))loadFriends();if(page==='achievements')loadAchievements();if(page==='friend-library')loadFriendLibrary();if(page==='add-guide')watchGuides();window.scrollTo({top:0,behavior:'instant'});if(at)arriveAt(at);}
function arriveAt(at){if(state.page==='settings'){settingsAt(at);if(state.section==='phone')phoneOpened()}else document.getElementById(at)?.scrollIntoView({block:'start'})}
// '#settings-friends' is Settings, opened at Friends.
function fromHash(hash){const h=hash.slice(1);if(MOVED[h])return MOVED[h];const tab=h.match(/^(games|books|movies|shows)-(calendar|waiting|unwatched)$/);if(tab)return [tab[1],tab[2]];const part=h.match(/^settings-(\w+)$/)?.[1];return part&&SETTINGS[part]?['settings',part]:PAGES.test(h)?[h,'']:null}
$('#nav').addEventListener('click',e=>{const b=e.target.closest('[data-page]');if(b)navigate(b.dataset.page)});
$('#go-home').addEventListener('click',()=>{navigate('home');window.scrollTo({top:0})});
$('#mobile-menu').addEventListener('click',()=>$('#sidebar').classList.toggle('open'));
$('#global-add').addEventListener('click',()=>names[state.page]?editItem(null,state.page):chooseType());
$('#global-search').addEventListener('click',()=>{navigate('search');$('#lib-search')?.focus()});
function totals(type){return state.items.filter(i=>i.type===type)}
function heading(title,description,kicker='THE COLLECTION',action=''){return `<div class="page-heading"><div><div class="eyebrow">${kicker}</div><h1>${H(title)}</h1><p>${H(description)}</p></div>${action}</div>`}
function section(title,subtitle='',action=''){return `<div class="section-heading"><div><h2>${title}</h2>${subtitle?`<p>${H(subtitle)}</p>`:''}</div>${action}</div>`}
const seasonName=i=>i.type==='shows'&&isSeason(i.attrs)&&i.attrs.series_number?'Season '+i.attrs.series_number:'';
function itemSub(i){let a=i.attrs||{};const season=seasonName(i);return [season,a.creator||a.brand,a.genre||a.type,a.year].filter(Boolean).slice(0,season?3:2).join(' · ')||(peerLib(i.type)&&!ownLib(i.type)?'':'From your '+(names[i.type]||allNames[i.type])+' collection')}
const steamTime=i=>!!state.fromSteam?.has(i.id)&&state.profile.cards?.steam_hours!==false;  // games from Steam show their hours, finished or not
function completionFacts(i){
 const show=state.profile.cards||{},started=show.start&&i.attrs.start_date?['Started '+labelDate(i.attrs.start_date)]:[];
 if(!isCompleted(i)){  // only what was asked for in Settings, and only what is known
  const base=statusBase(i.attrs.status,i.attrs.status_like),stopped=i.attrs.stopped_date,amount=Number(i.attrs.length),read=i.type==='books'?bookProgress(i.attrs.progress_percent):null,pages=fmt(Math.round(amount));
  if(stopped&&show.abandoned&&base==='Abandoned')started.push('Abandoned '+labelDate(stopped));
  if(stopped&&show.on_hold&&base==='On Hold')started.push('On hold since '+labelDate(stopped));
  if((show.hours||steamTime(i))&&amount>0)started.push(i.type!=='books'?`${fmt(Math.round(amount*10)/10)} ${amountUnit(i.type,amount)}`:read!==null?`${fmt(Math.round(amount*read/100))} of ${pages} pages`:`${pages} pages`);
  return started;
 }
 const parts=[];
 parts.push(i.attrs.completed_date?labelDate(i.attrs.completed_date):'Date not recorded');
 const raw=Number(i.attrs.length),minutes=Number(i.attrs.total_minutes);
 const length=Number.isFinite(raw)&&raw>0?raw:(i.type!=='books'&&Number.isFinite(minutes)&&minutes>0?minutes/60:0);
 if(isOwn(i.type)&&!length)return [...parts,...started];
 const quantity=length?`${fmt(Math.round(length*10)/10)} ${i.type==='books'?'pages':isOwn(i.type)?amountUnit(i.type,length):'hours'}`:`${i.type==='books'?'Pages':'Hours'} not recorded`;
 parts.push(quantity);return [...parts,...started];
}
function completionDetail(i){const facts=completionFacts(i);return facts.length?`<div class="completion-meta"><span aria-hidden="true">◷</span> ${facts.map(H).join('<span class="completion-dot">·</span>')}</div>`:'';}

const STATUSES=['Completed','In-Progress','Up Next','Backlog','On Hold','Abandoned','Wishlist'];
const activeValues=new Set(['in progress','currently reading','currently watching','currently playing']);
// Older wordings are shown as the matching choice, and saved as it the next time the entry is edited.
const statusChoice=value=>{const s=normalizedStatus(value),own=ownStatuses().find(o=>normalizedStatus(o.name)===s);return own?own.name:activeValues.has(s)?'In-Progress':/^(dropped|abandoned|did not finish|dnf)$/.test(s)?'Abandoned':/^(not started|unplayed|unread|unwatched|owned)$/.test(s)?'Backlog':STATUSES.find(x=>normalizedStatus(x)===s)||String(value||'').trim()};
const normalizedStatus=s=>String(s||'').toLowerCase().trim().replace(/[-_]+/g,' ').replace(/\s+/g,' ');
function activeEntries(type){return totals(type).filter(i=>statusBase(i.attrs.status)==='In-Progress');}
function upNextEntries(type){return totals(type).filter(i=>statusBase(i.attrs.status)==='Up Next');}
function localDate(){const d=new Intl.DateTimeFormat('en-GB',{year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());const x=Object.fromEntries(d.filter(p=>p.type!=='literal').map(p=>[p.type,p.value]));return `${x.year}-${x.month}-${x.day}`;}
// Only validated HTTP(S) destinations become clickable. Prevent dangerous URL schemes.
function validUrl(value){try{const u=new URL(String(value||'').trim());return /^https?:$/.test(u.protocol)?u.href:null}catch{return null}}
function linkEntries(text){const entries=[];for(const line of String(text||'').split(/\n/)){const fragment=line.trim();if(!fragment)continue;
 const markdown=fragment.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/i);
 const labelled=fragment.match(/^(.+?)\s*[|]\s*(https?:\/\/\S+)$/i);
 const found=markdown?{label:markdown[1],url:markdown[2]}:labelled?{label:labelled[1],url:labelled[2]}:null;
 if(found){const u=validUrl(found.url);if(u)entries.push({label:found.label,url:u});continue}
 for(const match of fragment.matchAll(/https?:\/\/[^\s<>\"']+/gi)){const raw=match[0].replace(/[),.;]+$/,'');const url=validUrl(raw);if(url)entries.push({label:raw,url})}
 }return entries.slice(0,30)}
function externalLink(url,label,cls='external-button'){const href=validUrl(url);return href?`<a class="${cls}" href="${H(href)}" target="_blank" rel="noopener noreferrer" title="Opens in a new tab">${H(label)} ↗</a>`:''}
function guideLabel(i){return i.type==='shows'?'episode guide':'walkthrough'}
const guideLinks=i=>linkEntries(i.attrs.links).filter(x=>!/^https?:\/\/([a-z-]+\.)*wikipedia\.org\//i.test(x.url));
function walkthrough(i){
 if(!['games','shows'].includes(i.type))return null;
 if(i.walkthrough_file)return `/walkthrough/${i.id}`;
 const dedicated=validUrl(i.attrs[i.type==='shows'?'episode_guide_url':'walkthrough_url']);
 return dedicated||guideLinks(i).find(x=>/walkthrough|guide|step.by.step|episode/i.test(x.label+' '+x.url))?.url||(i.type==='games'?guideLinks(i)[0]?.url:null)||null;
}
function walkthroughButton(i,cls='rotation-walkthrough'){
 const label=i.type==='shows'?'Open episode guide':'Open walkthrough';
 if(i.walkthrough_file)return `<a class="${cls}" href="/walkthrough/${i.id}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`;
 const link=walkthrough(i);return link?externalLink(link,label,cls):'';
}
function backdrop(i){return i?.hero?` style="--wallpaper:url('${H(i.hero)}')"`:''}
function daySeed(salt=0){const n=Math.floor(Date.parse(localDate()+'T00:00:00Z')/86400000);let x=Math.imul((n+salt)^0x9e3779b9,0x85ebca6b)>>>0;return (x^(x>>>16))>>>0}
function memoryCard(){const items=state.items.filter(i=>isCompleted(i)&&i.attrs.completed_date).sort((a,b)=>a.type.localeCompare(b.type)||a.id-b.id);
 if(!items.length)return '';const complete=items.filter(i=>i.attrs.creator&&i.attrs.genre&&completionFacts(i)[1]&&!/not recorded/i.test(completionFacts(i)[1])&&(i.hero||i.cover));const decorated=items.filter(i=>i.hero||i.cover);const pool=complete.length?complete:decorated.length?decorated:items;
 let selected=daySeed(719)%pool.length;if(pool.length>1&&selected===daySeed(719-1)%pool.length)selected=(selected+1)%pool.length;const item=pool[selected];const a=item.attrs;const date=localDate(),displayDate=new Date(date+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'});
 const creatorLabel={games:'Developed by',books:'Written by',movies:'Directed by',shows:'Network / creator'}[item.type];const length=completionFacts(item)[1];
 return `<section class="memory-panel ${item.hero||item.cover?'has-wallpaper':''}"${item.hero||item.cover?` style="--wallpaper:url('${H(item.hero||item.cover)}')"`:''} aria-label="Memory of the day"><div class="memory-inner"><div class="memory-text"><div class="eyebrow">✦ MEMORY OF THE DAY <span class="memory-date">· ${H(displayDate)}</span></div><h2>${H(item.title)}</h2><span class="memory-category">${H(singular[item.type])} from your collection</span><div class="memory-facts"><span>✓ Completed ${H(labelDate(a.completed_date))}</span>${a.creator?`<span>${H(creatorLabel)} ${H(a.creator)}</span>`:''}${length&&!/not recorded/i.test(length)?`<span>◷ ${H(length)}</span>`:''}${a.genre?`<span>✧ ${H(a.genre)}</span>`:''}</div><button class="memory-open" data-entry="${item.id}">Relive this memory ↗</button></div>${cover(item,'memory-cover')||''}</div></section>`;
}
function quoteCard(){
 const quotes=state.items.filter(i=>String(i.attrs.quote||'').trim()).sort((a,b)=>a.type.localeCompare(b.type)||a.id-b.id);
 const day=localDate(), displayDate=new Date(day+'T12:00:00').toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
 if(!quotes.length)return `<section class="quote-panel"><div class="quote-head"><span class="eyebrow">✦ QUOTE OF THE DAY</span><time datetime="${day}">${H(displayDate)}</time></div><p>Add favourite quotes to your entries to see one here each day.</p></section>`;
 const dayNumber=Math.floor(Date.parse(day+'T00:00:00Z')/86400000);
 const randomIndex=n=>{const v=Math.imul((n^0x9e3779b9),0x85ebca6b)>>>0;return ((v^(v>>>16))>>>0)%quotes.length;};
 let index=randomIndex(dayNumber);if(quotes.length>1&&index===randomIndex(dayNumber-1))index=(index+1)%quotes.length;const item=quotes[index];
 return `<section class="quote-panel ${item.hero?'has-wallpaper':''}"${backdrop(item)} aria-label="Quote of the day"><div class="quote-head"><span class="eyebrow">✦ QUOTE OF THE DAY</span><time datetime="${day}">${H(displayDate)}</time></div><div class="quote-body"><span class="quote-mark" aria-hidden="true">“</span><div><blockquote>${txt(item.attrs.quote)}</blockquote><button class="quote-source" data-entry="${item.id}">From your ${H(names[item.type])} library: ${H(item.title)} ↗</button></div></div></section>`;
}
function completionChart(){
 const year=state.chartYear,types=TYPES(),months=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
 const colors=Object.fromEntries(types.map(t=>[t,chartColour(t)]));
 const counts=months.map(()=>Object.fromEntries(types.map(t=>[t,0])));
 for(const item of state.items){if(!isCompleted(item)||!types.includes(item.type))continue;const d=String(item.attrs.completed_date||'');if(!/^\d{4}-\d{2}(-\d{2})?$/.test(d)||Number(d.slice(0,4))!==year)continue;const m=Number(d.slice(5,7));if(m>=1&&m<=12)counts[m-1][item.type]++;}
 const high=Math.max(1,...counts.flatMap(m=>types.map(t=>m[t])));const ceiling=Math.max(4,Math.ceil(high/4)*4);
 const ticks=Array.from({length:5},(_,i)=>i*ceiling/4);
 const chartTop=15,chartBottom=240,plotHeight=chartBottom-chartTop,startX=52,groupWidth=82.2,barWidth=types.length>4?Math.max(4,Math.floor(68/types.length)-2):14,gap=types.length>4?2:3;
 let svg='<svg viewBox="0 0 1050 284" role="img" aria-label="Grouped bar chart of monthly completed titles, for '+year+'" xmlns="http://www.w3.org/2000/svg">';
 for(const tick of ticks){let y=chartBottom-(tick/ceiling)*plotHeight;svg+=`<line x1="45" y1="${y}" x2="1044" y2="${y}" style="stroke:var(--line)" stroke-width="1"/><text x="34" y="${y+4}" text-anchor="end" style="fill:var(--muted)" font-size="12">${tick}</text>`;}
 counts.forEach((month,m)=>{const gx=startX+m*groupWidth;types.forEach((t,j)=>{const value=month[t],h=value/ceiling*plotHeight,x=gx+j*(barWidth+gap),y=chartBottom-h;svg+=`<rect x="${x}" y="${y}" width="${barWidth}" height="${h}" rx="2" fill="${colors[t]}"><title>${months[m]} ${year}: ${value} ${names[t].toLowerCase()} completed</title></rect>`;});svg+=`<text x="${gx+32}" y="262" font-size="13" style="fill:var(--muted)" text-anchor="middle">${months[m]}</text>`;});
 svg+='</svg>';
 const years=[...new Set(state.items.filter(isCompleted).map(i=>String(i.attrs.completed_date||'').slice(0,4)).filter(y=>/^20\d\d$/.test(y)))];years.push(String(year));
 const yearOptions=[...new Set(years)].sort().reverse().map(y=>`<option value="${y}" ${+y===year?'selected':''}>${y}</option>`).join('');
 const total=counts.reduce((n,m)=>n+types.reduce((sum,t)=>sum+m[t],0),0);
 return `<section class="chart-panel"><div class="chart-heading"><div><div class="eyebrow">✦ YOUR PROGRESS</div><h2>Completions by month</h2><p>Completed titles with a completion date in ${year} · ${fmt(total)} total</p></div><label class="chart-year-label">Year <select id="chart-year" aria-label="Completion chart year">${yearOptions}</select></label></div><div class="chart-legend">${types.map(t=>`<span><i style="background:${colors[t]}"></i>${H(t==='shows'?'TV shows':names[t])}</span>`).join('')}</div><div class="chart-scroll">${svg}</div></section>`;
}
function drawCard(i,hideCompletion=false,pick=false){
 const platinum=i.type==='games'&&gameOverallPercent(i)===100;
 return `<article class="media-card ${platinum?'platinum-card':''} ${pick?'pickable':''}" ${pick?`data-pick="${i.id}" role="checkbox" aria-checked="${picks.set.has(i.id)}" tabindex="0" aria-label="${H(i.title)}"`:`data-entry="${i.id}" role="button" tabindex="0" aria-label="View ${H(i.title)}"`}><div class="media-poster${coverFrame(i.type).cls}"${coverFrame(i.type).css}>${pick?'<i class="pick-mark" aria-hidden="true"></i>':''}${cover(i)||`<div class="poster-blank">${emoji[i.type]}<span>${names[i.type].toUpperCase()}</span></div>`}${platinum?'<span class="platinum-seal">✦ PLATINUM</span>':''}${hideCompletion?'':libraryMetrics(i)}</div><div class="media-info"><strong>${H(i.title)}${isPrivate(i)?' <span class="private-mark" title="Private. Your friends don’t see it." role="img" aria-label="Private">🔒</span>':''}</strong><small>${H(itemSub(i))}</small>${pillRow(i)}${completionDetail(i)}${gameStars(i.attrs.rating)}${hideCompletion?'':libraryListMetrics(i)}</div></article>`;
}function drawRecent(i){return `<button class="recent-row" data-entry="${i.id}">${cover(i,'recent-cover')||`<div class="recent-placeholder">${emoji[i.type]}</div>`}<div class="recent-info"><strong>${H(i.title)}</strong><small>${names[i.type]} · ${H(itemSub(i))}</small></div><span class="recent-date">${H(labelDate(cardDate(i)))}</span></button>`}
// The rows of the current rotation (rotation.js) fold, and stay the way you left them.
let foldedDecks=[];try{const kept=JSON.parse(localStorage.getItem('folded-decks')||'[]');if(Array.isArray(kept))foldedDecks=kept}catch{}
document.addEventListener('toggle',e=>{const type=e.target.dataset?.deck;if(!type)return;
 foldedDecks=foldedDecks.filter(t=>t!==type);if(!e.target.open)foldedDecks.push(type);
 try{localStorage.setItem('folded-decks',JSON.stringify(foldedDecks))}catch{}
},true);
function upNextCard(i){return `<article class="rotation-card up-next-card" data-entry="${i.id}" role="button" tabindex="0" aria-label="View ${H(i.title)}"><div class="rotation-cover-wrap">${cover(i,'rotation-cover')||`<div class="rotation-placeholder">${emoji[i.type]}</div>`}</div><div class="rotation-content"><span class="mini-label">UP NEXT · ${H(names[i.type])}</span><strong>${H(i.title)}</strong><small>${H(itemSub(i))}</small><div class="rotation-bottom"><div class="rotation-progress-slot"></div><div class="rotation-action-slot"><span class="mini-tag up-next-tag">Queued</span></div></div></div></article>`}
function upNextShelf(){const picks=TYPES().flatMap(t=>upNextEntries(t));if(!picks.length)return '';return `${section('Up next','A neat queue for the titles you want to tackle soon')}<div class="rotation-grid">${picks.slice(0,8).map(upNextCard).join('')}</div>`;}
function genreBars(items){const by={};items.filter(isCompleted).forEach(i=>{let g=i.attrs.genre||'Other';by[g]=(by[g]||0)+1});return Object.entries(by).sort((a,b)=>b[1]-a[1]).slice(0,5).map(([k,n])=>`<div class="bar-row"><span title="${H(k)}">${H(k.length>21?k.slice(0,20)+'…':k)}</span><div class="bar-track"><div class="bar-fill" style="width:${Math.round(n/Math.max(...Object.values(by))*100)}%"></div></div><strong>${n}</strong></div>`).join('')||'<p class="small muted">Complete a title to start tracking your genres.</p>'}
// The collage behind the welcome: covers of everything finished, individually crossfaded.
let collageTimer=null;
// One list per library, so a few finished books show up among hundreds of games.
function finishedArt(){return TYPES().map(t=>totals(t).filter(i=>isCompleted(i)&&i.cover).map(i=>i.cover)).filter(list=>list.length)}
function heroMosaic(){const artwork=finishedArt();if(!artwork.length)return '';
 // Shuffle each library, then take one from each in turn. Keep the actual 600×900 portraits intact;
 // CSS tiles use the same 2:3 aspect ratio instead of square crops.
 const selected=[];
 const randomInt=max=>{const value=new Uint32Array(1);crypto.getRandomValues(value);return value[0]%max};
 for(const list of artwork)for(let i=list.length-1;i>0;i--){const j=randomInt(i+1);[list[i],list[j]]=[list[j],list[i]]}
 for(let n=0;selected.length<40&&artwork.some(list=>n<list.length);n++)for(const list of artwork)if(n<list.length)selected.push(list[n]);
 for(let i=selected.length-1;i>0;i--){const j=randomInt(i+1);[selected[i],selected[j]]=[selected[j],selected[i]]}
 return `<div class="hero-collage" aria-hidden="true">${Array.from({length:40},(_,n)=>{
  const src=selected[n%selected.length];return `<div class="hero-tile"><img loading="eager" decoding="async" src="${H(src)}" alt="" width="600" height="900"></div>`
 }).join('')}</div>`;
}
function stopHeroRotation(){if(collageTimer!==null){clearInterval(collageTimer);collageTimer=null}}
function startHeroRotation(){stopHeroRotation();const root=document.querySelector('.hero-collage');const lists=finishedArt();
 if(!root||lists.flat().length<2||window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 const tiles=[...root.querySelectorAll('.hero-tile')];if(!tiles.length)return;
 collageTimer=setInterval(()=>{
  if(document.hidden||!document.contains(root))return;
  const tile=tiles[Math.floor(Math.random()*tiles.length)];const old=tile.querySelector('img:last-of-type');
  if(!old||tile.classList.contains('swapping'))return;
  const shown=new Set([...root.querySelectorAll('img')].map(x=>x.getAttribute('src'))),fresh=lists.map(l=>l.filter(src=>!shown.has(src))).filter(l=>l.length),from=fresh.length?fresh:lists;
  const alternatives=from[Math.floor(Math.random()*from.length)].filter(src=>!old.src.endsWith(src));if(!alternatives.length)return;
  const img=new Image();img.alt='';img.decoding='async';img.className='hero-next';img.width=600;img.height=900;
  img.onload=()=>{if(!tile.isConnected||tile.classList.contains('swapping'))return;tile.classList.add('swapping');tile.append(img);requestAnimationFrame(()=>img.classList.add('visible'));setTimeout(()=>{if(tile.isConnected){tile.querySelectorAll('img').forEach(e=>{if(e!==img)e.remove()});img.className='';tile.classList.remove('swapping')}},1850)};
  img.onerror=()=>{};img.src=alternatives[Math.floor(Math.random()*alternatives.length)];
 },5600);
}
function home(){const items=state.items,completed=items.filter(isCompleted);const recent=completed.filter(i=>cardDate(i)).sort((a,b)=>cardDate(b).localeCompare(cardDate(a))).slice(0,5);
 return `<div class="hero hero-games">${heroMosaic()}<div class="hero-copy"><div class="eyebrow">✦ &nbsp; ${TYPES().length===1&&names.games?'PLAY / PROGRESS / ACHIEVE':'PLAY / READ / WATCH'}</div><h1>Welcome home,<br>${H(state.profile.name)}<span class="hero-accent">.</span></h1><p>${TYPES().length===1&&names.games?'Every game, every achievement, every challenge. Your gaming world, all in one place.':'Every game played, page turned and story watched. All together in one beautiful place.'}</p></div></div>
 <div id="news-banner">${newsBanner()}</div>${phoneBanner()}<div id="club-banner">${clubBanner()}${rooms.data?roomBanner():''}</div><div id="map-banner">${mapBanner()}</div>${sampleBanner()}
 <div class="stat-grid">${TYPES().map((t)=>`<button type="button" class="stat-card stat-link" data-finished="${t}"><span class="stat-icon">${emoji[t]}</span><span><strong>${fmt(totals(t).filter(isCompleted).length)}</strong><small>${H(doneWords(t))}</small></span></button>`).join('')}</div>
 ${homeCurrentRotation()}
 ${upNextShelf()}
 <div id="rooms-home">${rooms.data?roomsHome():''}</div>
 <div id="friends-home-slot">${friendHome()}</div>
 ${quoteCard()}
 ${memoryCard()}
 ${completionChart()}
 <div class="two-col"><div>${section('Your favourite genres','Based on completed titles')}<div class="panel"><h3>The stories you love</h3><p class="panel-caption">Most represented genres in your finished collection</p>${genreBars(items)}</div></div>
 <div>${section('Recently finished','The latest additions to your completed list')}<div class="panel">${recent.length?`<div class="recent-list">${recent.map(drawRecent).join('')}</div>`:'<p class="small muted">Your recent entries will appear here.</p>'}</div></div></div>
 ${section('Explore your libraries','Pick up exactly where you left off')}
 <div class="stat-grid">${TYPES().map(t=>`<button class="stat-card" data-to="${t}" style="border:0;text-align:left;cursor:pointer"><span class="stat-icon">${emoji[t]}</span><span><strong style="font-size:18px">${names[t]}</strong><small>${totals(t).length} in your library ↗</small></span></button>`).join('')}</div>`;
}
function filters(items,showType){const order=allStatuses(),place=s=>{const n=order.indexOf(s);return n<0?(statusBase(s)==='Wishlist'?order.indexOf('Wishlist'):99):n};let statuses=[...new Set(items.map(i=>status(i)).filter(Boolean))].sort((a,b)=>place(a)-place(b)||a.localeCompare(b));return `<div class="toolbar"><div class="toolbar-left"><div class="search-wrap"><input id="lib-search" class="search-input" placeholder="Search ${showType?names[showType].toLowerCase():'all libraries'}..." value="${H(state.q)}" aria-label="Search library"></div><select id="status-filter" class="filter-select" aria-label="Filter status"><option value="all">All statuses</option>${statuses.filter(s=>statusBase(s)==='Completed').length>1||state.filter==='@done'?`<option value="@done" ${state.filter==='@done'?'selected':''}>Everything finished</option>`:''}${statuses.map(s=>`<option ${state.filter===s?'selected':''}>${H(s)}</option>`).join('')}${hideOptions(statuses)}</select>${categoryFilter(items)}${achFilter(items,showType)}</div><div class="toolbar-right">${showType==='games'?`<button type="button" class="button button-outline pct-switch" id="pct-switch" aria-pressed="${!percentsOff()}" title="${percentsOff()?'Show':'Hide'} how far you are on each cover">% ${percentsOff()?'off':'on'}</button>`:''}<select id="sort-filter" class="filter-select" aria-label="Sort entries"><option value="added" ${state.sort==='added'?'selected':''}>Recently added</option><option value="alpha" ${state.sort==='alpha'?'selected':''}>Title A–Z</option><option value="oldest" ${state.sort==='oldest'?'selected':''}>Oldest added</option><option value="year" ${state.sort==='year'?'selected':''}>Release year</option><option value="completed" ${state.sort==='completed'?'selected':''}>Recently completed</option><option value="started" ${state.sort==='started'?'selected':''}>Date started: newest first</option><option value="started_oldest" ${state.sort==='started_oldest'?'selected':''}>Date started: oldest first</option><option value="rating" ${state.sort==='rating'?'selected':''}>Game rating: highest</option><option value="rating_asc" ${state.sort==='rating_asc'?'selected':''}>Game rating: lowest</option><option value="length_desc" ${state.sort==='length_desc'?'selected':''}>Time to complete / pages / length: longest</option><option value="length_asc" ${state.sort==='length_asc'?'selected':''}>Time to complete / pages / length: shortest</option><option value="progress_asc" ${state.sort==='progress_asc'?'selected':''}>Completion: low to high</option><option value="progress_desc" ${state.sort==='progress_desc'?'selected':''}>Completion: high to low</option></select><div class="view-switch"><button id="grid-toggle" aria-label="Grid view" class="${state.view==='grid'?'active':''}">▦</button><button id="list-toggle" aria-label="List view" class="${state.view==='list'?'active':''}">☷</button></div></div></div>`}
function filtered(items){let result=items.filter(i=>!outOfSight(i)&&(state.filter==='all'||(state.filter==='@done'?isCompleted(i):status(i)===state.filter))&&inCategory(i)&&ofKind(i)&&(!state.q||(i.title+' '+itemSub(i)+' '+status(i)+' '+(i.attrs.categories||'')).toLowerCase().includes(state.q.toLowerCase())));if(state.sort==='rating'||state.sort==='rating_asc')sortByMetric(result,'rating',state.sort==='rating_asc');
 else if(state.sort==='length_desc'||state.sort==='length_asc')sortByMetric(result,'length',state.sort==='length_asc');
 else if(state.sort==='started'||state.sort==='started_oldest')sortByDate(result,'start_date',state.sort==='started_oldest');
 else if(state.sort==='progress_asc'||state.sort==='progress_desc'){
  const ascending=state.sort==='progress_asc';
  result.sort((a,b)=>{const av=libraryCompletion(a),bv=libraryCompletion(b);
   if(av===null&&bv===null)return a.title.localeCompare(b.title);
   if(av===null)return 1;if(bv===null)return -1;
   return (ascending?av-bv:bv-av)||a.title.localeCompare(b.title);
  });
 }else if(state.sort==='alpha')result.sort((a,b)=>a.title.localeCompare(b.title));else if(state.sort==='oldest')result.sort((a,b)=>(a.created_at||'').localeCompare(b.created_at||'')||a.id-b.id);else if(state.sort==='year')result.sort((a,b)=>(+b.attrs.year||0)-(+a.attrs.year||0));else if(state.sort==='completed')result.sort((a,b)=>cardDate(b).localeCompare(cardDate(a))||b.id-a.id);else result.sort((a,b)=>(b.created_at||'').localeCompare(a.created_at||'')||b.id-a.id);return result;}
// Totals are earned GUIDE points across unique game entries, not an Xbox account score.
// No guide or no reported score = omitted, never presumed zero or 1000 points.
function customGamerscoreTotals(){
 let earned=0,possible=0,scoredGames=0;
 for(const item of state.items){
  if(item.type!=='games'||!item.walkthrough_file)continue;
  const score=item.guide_progress?.gamerscore;
  if(!score||!Number.isFinite(score.earned)||!Number.isFinite(score.total)||
     score.earned<0||score.total<=0||score.total>1000000||score.earned>score.total||[score.earned,score.total].some(n=>Math.abs(n*1000-Math.round(n*1000))>0.000001))continue;
  earned+=score.earned;possible+=score.total;scoredGames++;
 }
 return {earned:Math.round(earned*1000)/1000,possible:Math.round(possible*1000)/1000,scoredGames};
}

// Friends arrive as read-only snapshots from their own dashboards (see peers.py).
function playerAvatar(person){return `<img src="${H(person.avatar||'')}" alt="" loading="lazy">`}
function friendLeaderboard(){
 const f=state.friends;
 if(!feature('friends')||!feature('achievements'))return '';
 if(!f?.enabled)return `<section class="friends-board"><div class="friends-title"><h3>Friends leaderboard</h3></div><p class="small muted">${f?.friends?.length?'Waiting for your friend’s first snapshot.':'No friends linked yet.'} <button class="subtle-link" data-to="${f?.friends?.length?'settings':'friend-library'}">${f?.friends?.length?'Manage friends':'Get started'} →</button></p></section>`;
 const players=[f.self,...f.friends].filter(p=>p.tracks_achievements).sort((a,b)=>b.earned-a.earned||a.name.localeCompare(b.name));
 return `<section class="friends-board" aria-label="Friends Gamerscore leaderboard"><div class="friends-title"><h3>Friends leaderboard</h3><span>Custom guide Gamerscore</span></div><div class="friends-players">${players.map((p,i)=>`<div class="friends-player"><span class="friends-rank">${i+1}</span><div class="friends-face">${playerAvatar(p)}</div><div class="friends-player-info"><strong>${H(p.name)}</strong><small>${fmt(p.scored_games)} scored ${p.scored_games===1?'game':'games'} · ${fmt(p.earned)} / ${fmt(p.possible)} possible</small></div><div class="friends-points">${fmt(p.earned)} <span>G</span></div></div>`).join('')}</div><p class="small muted">Only earned points reported by uploaded guides count. This is not an Xbox leaderboard.</p></section>`;
}
function sharedCover(which,item){
 const url=item.cover?`/api/friends/${which==='self'?'self':state.friends?.friend?.id}/cover/${Number(item.id)}`:null;
 return url?`<img class="friend-cover" src="${url}" loading="lazy" alt="Cover art for ${H(item.title)}">`:`<span class="friend-cover friend-no-cover" aria-hidden="true">${emoji[item.type]||'🎮'}</span>`;
}
function feedDate(value){
 if(!value)return 'Date not recorded';
 const date=String(value).slice(0,10);
 if(!PARTIAL.test(date))return 'Date not recorded';
 return labelDate(date);
}

function latestDatedEntry(items){
 const list=(items||[]).filter(Boolean);
 if(!list.length)return null;
 const dated=list.filter(item=>/^\d{4}-\d{2}-\d{2}/.test(String(item.date||''))).sort((a,b)=>String(b.date).localeCompare(String(a.date)));
 return dated[0]||list[0]||null;
}
function friendQueues(person){
 const side=state.friends?.feed?.friend,picking=list=>(list||[]).filter(g=>feedLibraries().includes(g.type)).slice(0,8);
 const playing=picking(side?.doing);
 const upnext=picking(side?.next);
 if(!playing.length&&!upnext.length)return '';
 const group=(label,items)=>items.length?`<div class="friend-queue-column"><strong>${H(label)}</strong><div>${items.map(g=>`<span class="friend-queue-chip"><span aria-hidden="true">${emoji[g.type]}</span> ${H(g.title)}</span>`).join('')}</div></div>`:'';
 return `<div class="friend-queue">${group('On the go',playing)}${group('Up next',upnext)}</div>`;
}

// A part of the home page that folds, and stays the way you left it, like the rows of the rotation.
const homeFold=(key,title,sub,body)=>`<details class="deck feed-fold" data-deck="feed:${key}" ${foldedDecks.includes('feed:'+key)?'':'open'}><summary><b>${title}</b>${sub?`<small>${sub}</small>`:''}</summary>${body}</details>`;
function friendSnapshotPanel(person){
 if(!person)return '';
 const latestCompletion=feedFinished(state.friends?.feed?.friend)[0]||null;
 const latestAchievement=latestDatedEntry(person.achievements||[]);
 const gap=Math.max(0,(state.friends?.self?.earned||0)-(person.earned||0));
 const trail=Math.max(0,(person.earned||0)-(state.friends?.self?.earned||0));
 const comparison=!person.tracks_achievements||!state.friends?.self?.tracks_achievements?'':trail?`${H(person.name)} is ahead by <b>${fmt(trail)} G</b>.`:gap?`You are ahead by <b>${fmt(gap)} G</b>.`:'You are tied on Gamerscore right now.';
 return `<section class="friend-snapshot">${homeFold('snapshot',H(person.name)+' Snapshot','Read-only shared view',`<div class="friend-snapshot-grid"><article class="friend-snapshot-card friend-snapshot-player"><div class="friend-feed-summary">${playerAvatar(person)}<div><strong>${H(person.name)}</strong><span>${person.tracks_achievements?`${fmt(person.earned)} / ${fmt(person.possible)} G · ${fmt(person.scored_games)} scored ${person.scored_games===1?'game':'games'}`:'Not using achievements'}</span></div></div><p class="small muted" style="margin:12px 0 0">${comparison}</p><div class="friend-snapshot-stats"><span><b>${fmt(feedFinished(state.friends?.feed?.friend).length)}</b> finished</span><span><b>${fmt((person.achievements||[]).length)}</b> achievements shared</span></div></article><article class="friend-snapshot-card"><div class="friend-snapshot-label">Latest completion</div>${latestCompletion?`<div class="friend-snapshot-item">${sharedCover('friend',latestCompletion)}<div><strong>${H(latestCompletion.title)}</strong><span>${FINISHED[latestCompletion.type]} · ${H(feedDate(latestCompletion.date))}</span></div></div>`:'<p class="small muted">Nothing finished and shared yet.</p>'}</article><article class="friend-snapshot-card"><div class="friend-snapshot-label">Latest achievement</div>${latestAchievement?`<div class="friend-snapshot-item">${sharedCover('friend',latestAchievement)}<div><strong>${H(latestAchievement.achievement||latestAchievement.title)}</strong><span>${H(latestAchievement.title)}${latestAchievement.points?` · ${fmt(latestAchievement.points)} G`:''}</span><span>${H(feedDate(latestAchievement.date))}</span></div></div>`:'<p class="small muted">No achievements shared yet.</p>'}</article></div>${friendQueues(person)}`)}</section>`;
}

function feedList(items,kind,friendName){
 if(!items.length)return `<p class="small muted">No ${kind==='achievement'?'achievement unlocks':'dated game completions'} to show yet.</p>`;
 const entry=(item)=>`<div class="friend-feed-row">${sharedCover('friend',item)}<div class="friend-feed-details"><strong>${H(item.title)}</strong>${kind==='achievement'?`<span class="friend-achievement-label">${H(item.achievement)}${item.points?` · <b>${fmt(item.points)} G</b>`:''}</span>`:`<span>Completed by ${H(friendName)}</span>`}</div><time datetime="${H(item.date||'')}">${H(feedDate(item.date))}</time></div>`;
 const first=items.slice(0,7).map(entry).join('');
 const rest=items.length>7?`<details class="friend-more"><summary>Show all ${fmt(items.length)} ${kind==='achievement'?'achievements':'completions'}</summary>${items.slice(7).map(entry).join('')}</details>`:'';
 return first+rest;
}

const feedLibraries=()=>{const some=state.profile.feed?.libraries;return Object.keys(names).filter(k=>!Array.isArray(some)||some.includes(k))};
const feedFinished=side=>(side?.finished||[]).filter(i=>feedLibraries().includes(i.type));
function pairedActivityFeeds(f){
 if(!f?.enabled)return '';
 const sorted=(xs)=>[...(xs||[])].sort((a,b)=>String(b.date||'').localeCompare(String(a.date||'')));
 const feed=(person,which,kind)=>{
  const items=kind==='achievement'?sorted(person.achievements):feedFinished(f.feed?.[which]);
  const row=(entry)=>`<div class="friend-feed-row">${sharedCover(which,entry)}<div class="friend-feed-details"><strong>${H(kind==='achievement'?(entry.achievement||entry.title):entry.title)}</strong><span class="friend-achievement-label">${kind==='achievement'?`${H(entry.title)} · ${fmt(entry.points||0)} G`:FINISHED[entry.type]+(entry.season?', season '+H(entry.season):'')}</span></div><time datetime="${H(entry.date||'')}">${H(feedDate(entry.date))}</time></div>`;
  const slice=items.slice(0,9);
  return `<div class="v7-feed-column"><div class="v7-feed-player">${playerAvatar(person)}<div><strong>${H(person.name)}</strong><small>${fmt(items.length)} recorded ${kind==='achievement'?'unlocks':'completions'}</small></div></div>${slice.map(row).join('')||'<p class="small muted">Nothing recorded yet.</p>'}${items.length>9?`<details class="friend-more"><summary>Show ${fmt(Math.min(items.length-9,41))} more</summary>${items.slice(9,50).map(row).join('')}</details>`:''}</div>`;
 };
 return `<section class="v7-paired-feeds" aria-label="Both players' achievement and completion feeds">${!feature('achievements')?'':homeFold('achievements','Achievement Feed','The latest unlocks, side by side',`<div class="v7-feed-grid">${feed(f.self,'self','achievement')}${feed(f.friend,'friend','achievement')}</div>`)}${homeFold('completions','Completion Feed',`The ${feedLibraries().map(k=>names[k].toLowerCase()).join(', ')||'nothing'} you’ve each finished`,`<div class="v7-feed-grid">${feed(f.self,'self','completion')}${feed(f.friend,'friend','completion')}</div>`)}</section>`;
}
// The friends and the championships next to each other: pick whose news you see. DUEL is the one between you and the chosen friend.
const DUEL='Championship',duelLabel=f=>'You vs '+f.friend.name,canDuel=f=>Boolean(feature('achievements')&&f?.enabled&&f.friend?.tracks_achievements);
function homePicker(f,cups,on){
 const people=(f?.friends||[]).filter(x=>x.linked);if(!people.length&&!cups.length)return '';
 const chip=(attr,id,label)=>`<button type="button" class="friend-pick ${on===id?'selected':''}" ${attr}="${id}" aria-pressed="${on===id}">${label}</button>`;
 return `<div class="home-picks">${people.length?`<div class="friend-picker" role="group" aria-label="Friends"><span class="pick-label">Friends</span>${people.map(x=>chip('data-friend-pick',x.id,`<img src="${H(x.avatar)}" alt="">${H(x.name)}${x.online?'<span class="online-dot" title="Online"></span>':''}`)).join('')}</div>`:''}<div class="friend-picker" role="group" aria-label="Championships"><span class="pick-label">Championships</span>${canDuel(f)?chip('data-club-pick','duel',`<span class="club-pic" aria-hidden="true">🏆</span> ${H(duelLabel(f))}`):''}${cups.map(c=>chip('data-club-pick',c.id,`${clubPic(c)} ${H(c.name)}`)).join('')}<button type="button" class="friend-pick pick-new" data-club-start>＋ New</button></div></div>`;
}
function duelHome(f){
 const a=f.self,b=f.friend;
 return `${homeFold('duel',DUEL,`${H(a.name)} vs ${H(b.name)}`,achVictoryLedger(a,b,achHistoricalWinCounts(a,b),achSharedWinCounts(achCommonGames(a,b),{isLifetime:true},[],[]),achHistoricVolumeVictories(a,b)))}<div class="v7-friend-link"><button type="button" class="button button-primary" data-duel-open>Open the championship →</button><span class="small muted">Per day, week, month and year, and game by game</span></div>`;
}
function friendHome(){
 const f=state.friends,cups=joined(),cup=homeClub(),duel=!cup&&state.clubPick==='duel'&&canDuel(f);
 if(!f?.enabled&&!cups.length)return '';
 const picks=homePicker(f,cups,cup?.id||(duel?'duel':f?.friend?.id));if(cup)return `<div class="v7-friend-home">${picks}${clubHome(cup)}</div>`;if(!f?.enabled)return `<div class="v7-friend-home">${picks}</div>`;
 if(duel)return `<div class="v7-friend-home">${picks}${duelHome(f)}</div>`;
 return `<div class="v7-friend-home">${picks}${friendSnapshotPanel(f.friend)}${pairedActivityFeeds(f)}<div class="v7-friend-link"><button type="button" class="button button-primary" data-to="friend-library">Visit ${H(f.friend.name)}'s dashboard →</button><span class="small muted">Read-only: their games and guides, and everything else they share</span></div></div>`;
}

async function loadFriends(){
 if(!feature('friends')){state.friends=null;return}
 const linked=()=>!state.friends?'loading':state.friends.friends?.some(x=>x.linked)?'linked':'none',before=linked();
 try{const d=await api('/friends?friend='+encodeURIComponent(state.friendId));state.friends=d;if(d.enabled)state.friendId=d.friend.id;if(['home','games','achievements'].includes(state.page)&&!$('#app').classList.contains('hidden')){
  if(state.page==='home'){const el=$('#friends-home-slot');if(el)el.innerHTML=friendHome()}
  if(state.page==='games'){const el=$('#friends-games-slot');if(el)el.innerHTML=friendLeaderboard()}
  if(state.page==='achievements')render()
 }}catch(err){state.friends={enabled:false,friends:[],reason:err.message,failed:true}}
 // Redrawn only when it changes the page, so nothing half-typed is lost.
 if(state.page==='friend-library'&&linked()!==before&&!$('#app').classList.contains('hidden'))render();
}

function gamingIdentity(){
 const g=customGamerscoreTotals();
 return `<section class="gaming-identity" aria-label="${H(state.profile.display)} gaming profile">
   <img class="gaming-avatar" src="${H(state.profile.avatar)}" width="118" height="118" alt="" loading="eager">
   <div class="gaming-profile-text"><span class="gaming-profile-kicker">PLAYER PROFILE</span>
    <h2>${H(state.profile.display)}</h2>
    <div class="gaming-score"><span class="gaming-g-mark" aria-hidden="true">G</span><strong>${fmt(g.earned)}<span class="gaming-score-unit"> G</span></strong><span class="gaming-score-description">custom Gamerscore earned</span></div>
    <p>${g.scoredGames?`${fmt(g.earned)} / ${fmt(g.possible)} G across ${fmt(g.scoredGames)} ${g.scoredGames===1?'scored game':'scored games'}`:'No Gamerscore-enabled guide has reported its score yet.'}</p>
   </div>
 </section>`;
}
function library(type){const list=totals(type),done=list.filter(isCompleted).length;let count=list.reduce((x,i)=>x+(isCompleted(i)?Number(i.attrs.length)||0:0),0);
 return `${heading('My '+names[type],`Your personal ${isOwn(type)?names[type].toLowerCase():type==='shows'?'TV':type.slice(0,-1)} collection. Add new entries, edit existing records and follow your progress.`, '— '+(isOwn(type)?'MINE':type==='games'?'PLAY':type==='books'?'READ':'WATCH')+' / COLLECT —',`<div class="heading-actions"><button type="button" class="button button-outline" data-next-open="${type}">What should I ${nextVerb(type)}?</button>${type==='games'?'<button class="button button-outline" data-to="guides">✦ Make a guide</button>':''}${type==='games'?'<button class="button button-outline" data-to="steam">Add from Steam</button>':''}${isOwn(type)?ownHeadTools(type):`<button class="button button-outline" data-to="import">Import a list</button><button type="button" class="button button-outline" data-sev-open="${type}">Add several</button>`}<button class="button button-primary" data-add="${type}">＋ Add ${H(singular[type])}</button></div>`)}
 ${isOwn(type)?ownNote():''}
 ${sampleBanner(type)}${libraryTabs(type)}
 ${['calendar','unwatched'].includes(state.libTab)?libTabBody(type):`${state.libTab==='all'&&type==='games'&&feature('achievements')?gamingIdentity()+'<div id="friends-games-slot">'+friendLeaderboard()+'</div>':''}
 ${state.libTab!=='all'?'':`<div class="library-summary"><div class="summary-chip">✦ &nbsp; Total entries <strong>${fmt(list.length)}</strong></div><div class="summary-chip">✓ &nbsp; Completed <strong>${fmt(done)}</strong></div><div class="summary-chip">◷ &nbsp; ${type==='books'?'Pages read':isOwn(type)?H(amountUnit(type,0)[0].toUpperCase()+amountUnit(type,0).slice(1))+' in finished ones':'Hours completed'} <strong>${fmt(Math.round(count*10)/10)}</strong></div></div>`}
 ${filters(shownItems(),type)}${countRow()}<div id="library-results"></div>`}`}
function renderResults(){const base=shownItems();const matches=filtered(base);let list=$('#library-results');if(!list)return;
 list.innerHTML=matches.length?`<div class="${state.view==='grid'?'media-grid':'media-list'}">${matches.map(i=>drawCard(i,false,picks.on)).join('')}</div>`:`<div class="empty-state"><div class="empty-symbol">✦</div><h3>Nothing here just yet</h3><p>Try another search or filter, or add a new entry.</p><button class="button button-secondary" data-add="${names[state.page]?state.page:'games'}">＋ Add an entry</button></div>`;
 $('#result-count').innerHTML=countLine(matches.length,base);pickBar();
}
function searchAll(){return `${heading('Search your libraries','Find any game, book, movie or show — all in one place.','✦ — YOUR COLLECTION —')}
 ${filters(state.items,null)}${countRow()}<div id="library-results"></div>`}
function rewind(){const y=state.year;const items=state.items.filter(i=>isCompleted(i)&&String(cardDate(i)).startsWith(String(y)));
 const types=TYPES();const metric=(t)=>items.filter(i=>i.type===t);const years=[...new Set(state.items.map(i=>String(cardDate(i)).slice(0,4)).filter(y=>/^20\d\d$/.test(y)))].sort().reverse();if(!years.includes(String(y)))years.unshift(String(y));
 return `<div class="reel-header"><div class="eyebrow">✦ &nbsp; THE STORIES THAT MADE YOUR YEAR</div><div style="display:flex;justify-content:space-between;gap:13px;align-items:center"><h1>${H(y)} Rewind<span style="color:#d78173">!</span></h1><select id="rewind-year" class="rewind-year" aria-label="Select rewind year">${years.map(yy=>`<option ${String(y)===yy?'selected':''}>${H(yy)}</option>`).join('')}</select></div><p>Every victory, last page, cinematic moment and binge-worthy season.</p></div>
 <div class="rewind-stats">${types.map(t=>`<div class="rewind-stat"><span class="emoji">${emoji[t]}</span><strong>${fmt(metric(t).length)}</strong><small>${isOwn(t)?H(doneWords(t).toUpperCase()):t==='games'?'GAMES COMPLETED':t==='books'?'BOOKS READ':t==='movies'?'MOVIES WATCHED':'SEASONS WATCHED'}</small><p class="small muted">${Math.round(metric(t).reduce((n,i)=>n+(Number(i.attrs.length)||0),0)*10)/10} ${t==='books'?'pages':H(amountUnit(t,0))}</p></div>`).join('')}</div>
 <div class="two-col"><div class="panel"><h3>Your ${y} genres</h3><p class="panel-caption">Most common genres this year</p>${genreBars(items)}</div><div class="panel"><h3>Your year in numbers</h3><p class="panel-caption">Combined progress across your libraries</p><div style="font-size:45px;letter-spacing:-.05em;color:var(--green-tx,var(--green))">${fmt(items.length)}</div><p class="small muted">Finished entries in ${y}</p><div class="section-divider"></div><div class="small muted">The rewind updates automatically when you complete entries and assign completion dates.</div></div></div>
 ${section('The '+y+' collection',`${items.length} finished entries`)}<div class="media-grid">${items.slice().sort((a,b)=>cardDate(b).localeCompare(cardDate(a))).map(i=>drawCard(i,true)).join('')||'<div class="empty-state">No completed entries with dates for this year yet.</div>'}</div>`;
}
function render(){if(dragged)return;stopHeroRotation();for(const type of TYPES()){const n=$('#nav-'+type);if(n)n.textContent=totals(type).length}
 $('#breadcrumb').textContent=({home:'HOME',achievements:'ACHIEVEMENT HQ','friend-library':'FRIEND VIEW',rewind:'YEARLY REWIND',make:'MAKE A GUIDE','ask-ai':'ASK MY AI',maps:'WHAT TICKS ITSELF',remake:'MY OWN VERSION',build:'BUILD WITHOUT AI','add-guide':'ADD A FINISHED GUIDE','find-guide':'READY-MADE GUIDES',episodes:'EPISODE GUIDE',calendar:'CALENDAR',championships:'CHALLENGES','what-next':'WHAT NEXT?',categories:'MY CATEGORIES',steam:'STEAM','steam-guides':'GUIDES FOR STEAM GAMES','new-library':'ADD NEW LIBRARY',import:'IMPORT A LIST',search:'SEARCH ALL LIBRARIES',guides:'GUIDES',several:'ADD SEVERAL',settings:'SETTINGS',report:'REPORT OR SUGGEST',help:'HOW TO USE',...Object.fromEntries(Object.entries(names).map(([k,v])=>[k,v.toUpperCase()]))})[state.page]||'HOME';
 document.querySelectorAll('.nav-link').forEach(n=>n.classList.toggle('active',n.dataset.page===state.page||n.dataset.page==='guides'&&GUIDE_PAGES.includes(state.page)));
 $('#content').innerHTML=state.page==='home'?home():names[state.page]?library(state.page):state.page==='search'?searchAll():state.page==='calendar'?calendarPage():state.page==='championships'?challengesPage():state.page==='what-next'?nextPage():state.page==='achievements'?achievementHQ():state.page==='friend-library'?friendLibraryPage():state.page==='rewind'?rewind():state.page==='guides'?guidesPage():state.page==='several'?severalPage():state.page==='settings'?settingsPage():state.page==='help'?helpPage():state.page==='report'?reportPage():state.page==='steam'?steamPage():state.page==='steam-guides'?lotsPage():state.page==='new-library'?newLibraryPage():state.page==='categories'?categoriesPage():state.page==='build'?buildPage():state.page==='add-guide'?addGuidePage():state.page==='find-guide'?findGuidePage():state.page==='episodes'?episodesPage():state.page==='make'?makePage():state.page==='ask-ai'?askPage():state.page==='maps'?mapsPage():state.page==='remake'?remakePage():state.page==='import'?importPage():home();
 if(GUIDE_PAGES.includes(state.page))$('#content').insertAdjacentHTML('afterbegin',guidesBack());
 if(listPage())renderResults();else pickBar();if(state.page==='home')startHeroRotation();if(state.page==='settings'){loadFriendManager();lookForUpdate()}if(state.page==='make'||state.page==='ask-ai'&&ask.other)loadAiAppsIfNeeded();if(calendarOpen())loadCalendar();if(unwatchedOpen())loadUnwatched();if(['home','championships'].includes(state.page))roomsSoon();
}
// Event delegation keeps library forms responsive without rerendering the whole page.
$('#content').addEventListener('click',e=>{
 if(suiteClick(e))return;
 // Achievement HQ navigation and calendar interaction.
 const achTab=e.target.closest('[data-ach-tab]');if(achTab){state.achievementTab=achTab.dataset.achTab;render();return}
 const achMonth=e.target.closest('[data-ach-month]');if(achMonth){const v=state.achievementMonth.split('-').map(Number);const d=new Date(Date.UTC(v[0],v[1]-1+Number(achMonth.dataset.achMonth),1));state.achievementMonth=d.toISOString().slice(0,7);state.achievementDay='';render();return}
 const achDay=e.target.closest('[data-ach-day]');if(achDay){state.achievementDay=achDay.dataset.achDay;render();return}
 const achPeriod=e.target.closest('[data-ach-rivalry-period]');if(achPeriod){state.achievementRivalryPeriod=achPeriod.dataset.achRivalryPeriod;state.achievementRivalryAnchor=localDate();render();return}
 const achMove=e.target.closest('[data-ach-rivalry-move]');if(achMove){if(state.achievementRivalryPeriod!=='lifetime'){state.achievementRivalryAnchor=achMovePeriod(state.achievementRivalryPeriod,state.achievementRivalryAnchor||localDate(),Number(achMove.dataset.achRivalryMove));render()}return}
 const achReset=e.target.closest('[data-ach-reset]');if(achReset){openAchievementReset();return}

 const peerFilter=e.target.closest('[data-peer-filter]');if(peerFilter){state.friendLibraryFilter=peerFilter.dataset.peerFilter;state.friendLibraryStatus='all';render();return}
 const peerEntry=e.target.closest('[data-peer-entry]');if(peerEntry){openFriendItem(Number(peerEntry.dataset.peerEntry));return}
 // External walkthrough links must bypass the parent card's open-details handler.
 if(e.target.closest('a[href],[data-grip],.next-tick,.unw-tick'))return;
 const bookProgressButton=e.target.closest('[data-book-progress]');if(bookProgressButton){editBookProgress(+bookProgressButton.dataset.bookProgress);return}
 const relatedEdit=e.target.closest('[data-related-edit]');if(relatedEdit){editItem(+relatedEdit.dataset.relatedEdit);return}
 const walkEdit=e.target.closest('[data-walkthrough-edit]');
 if(walkEdit){addWalkthrough(+walkEdit.dataset.walkthroughEdit);return}
 if(episodesClick(e))return;
 const item=e.target.closest('[data-entry]');if(item){viewItem(+item.dataset.entry);return}
 const add=e.target.closest('[data-add]');if(add){editItem(null,add.dataset.add);return}
 if(e.target.closest('[data-duel-open]')){state.achievementTab='rivalry';navigate('achievements');return}
 const go=e.target.closest('[data-to]');if(go){navigate(go.dataset.to,go.dataset.at||'');return}
 if(e.target.closest('#grid-toggle')){state.view='grid';renderResults();$('#grid-toggle').classList.add('active');$('#list-toggle').classList.remove('active')}
 if(e.target.closest('#list-toggle')){state.view='list';renderResults();$('#list-toggle').classList.add('active');$('#grid-toggle').classList.remove('active')}
 if(e.target.closest('#logout'))logout();
 if(e.target.closest('#export-full'))window.location.href='/api/backup';
 if(e.target.closest('#export-data'))window.location.href='/api/export?type='+($('#export-what')?.value||'all');

});
$('#content').addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches('[data-entry]'))viewItem(+e.target.dataset.entry);if(['Enter',' '].includes(e.key)&&e.target.matches('[data-pick]')){e.preventDefault();togglePick(+e.target.dataset.pick,e.shiftKey)}});
$('#content').addEventListener('input',e=>{
 if(e.target.id==='lib-search'){state.q=e.target.value;renderResults()}
});
$('#content').addEventListener('change',e=>{
 if(e.target.id==='peer-status'){state.friendLibraryStatus=e.target.value;render()}
 if(e.target.id==='peer-guide'){state.friendLibraryGuide=e.target.value;render()}
 if(e.target.id==='peer-rating'){state.friendLibraryRating=e.target.value;render()}
 if(e.target.id==='peer-sort'){state.friendLibrarySort=e.target.value;render()}
 if(e.target.id==='status-filter'){const [,how,name]=e.target.value.match(/^@(hide|show):(.+)$/)||[];if(!name){state.filter=e.target.value;renderResults();return}state.filter='all';state.peek=false;hideStatus(name,how==='hide').then(()=>{render();toast(how==='hide'?`${name} is hidden. It still counts in your totals.`:`${name} is back`)}).catch(x=>{render();toast(x.message,true)});return}
 if(e.target.id==='category-filter'){state.cat=e.target.value;renderResults()}
 if(e.target.id==='ach-filter'){state.ach=e.target.value;renderResults()}
 if(e.target.id==='sort-filter'){state.sort=e.target.value;renderResults()}
 if(e.target.id==='rewind-year'){state.year=+e.target.value;render()}
 if(e.target.id==='chart-year'){state.chartYear=+e.target.value;render()}
});
$('#content').addEventListener('submit',async e=>{
 if(suiteSubmit(e))return;if(e.target.id!=='pw-form')return;e.preventDefault();let f=new FormData(e.target);
 if(f.get('new')!==f.get('again')){$('#pw-error').textContent='The new one isn’t the same twice. Press Show to see them.';return}
 try{await api('/password',{method:'POST',body:JSON.stringify({current:f.get('current'),new:f.get('new')})});state.csrf=null;if(location.hostname.endsWith('.ts.net')){location.reload();return}showAuth(false);toast('Password updated; please sign in again')}
 catch(err){$('#pw-error').textContent=err.message}
});
async function logout(){try{await api('/logout',{method:'POST'});state.csrf=null;state.items=[];if(location.hostname.endsWith('.ts.net')){location.reload();return}showAuth(false);toast('Signed out')}catch(err){toast(err.message,true)}}
// 2.82 reads better as 2 h 49 min.
const hoursText=v=>{const m=Math.round(Number(v)*60),h=Math.floor(m/60);return `${h?fmt(h)+' h':''}${h&&m%60?' ':''}${m%60?m%60+' min':''}`||v};
const readable={genre:'Genre',platform:'Platform / format',year:'Year',creator:'Creator',status:'Status',length:'Length',rating:'Rating / review',completed_date:'Completed',start_date:'Started',release_date:'Comes out',stopped_date:'Stopped or paused',progress:'Progress',series:'Series',brand:'Brand',unit:'Unit',nation:'Nation',type:'Type',condition:'Condition',shelf:'Shelf',ownership:'Ownership',subscription:'Subscription',quote:'Quote',notes:'Notes',review:'Review',cost:'Cost',comments:'Comments',listening_platform:'Listened on',narrator:'Narrator'};
function viewItem(id){let i=state.items.find(i=>i.id===id);if(!i)return;
 const ignore=new Set(['_source_cells','quote','notes','review','comments','links','walkthrough_url','episode_guide_url','extra_genre','extra_series','total_minutes','progress_percent','categories','private']);
 const linked=[...(validUrl(i.attrs.walkthrough_url)?[{label:'Walkthrough',url:validUrl(i.attrs.walkthrough_url)}]:[]),...(validUrl(i.attrs.episode_guide_url)?[{label:'Episode guide',url:validUrl(i.attrs.episode_guide_url)}]:[]),...linkEntries(i.attrs.links)];const uniqueLinked=linked.filter((l,n)=>linked.findIndex(z=>z.url===l.url)===n);
 if(i.type==='games'){ignore.add('overall_completion');ignore.add('progress');}
 if(i.type==='books')ignore.add('progress');
 if(i.type==='shows'){ignore.add('scope');if(!isSeason(i.attrs))ignore.add('series_number')}
 if(i.type==='books'&&bookFormat(i.attrs)!=='Audiobook'){ignore.add('narrator');ignore.add('listening_platform')}
 if(numericGameRating(i.attrs.rating)!==null)ignore.add('rating');ignore.add('dlc_completed');
 const mine=isOwn(i.type)?Object.fromEntries(fields[i.type]||[]):null,meta=Object.entries(i.attrs||{}).filter(([k,v])=>!ignore.has(k)&&!k.startsWith('_')&&(!mine||mine[k])&&v!==''&&v!=null&&v!=='0').map(([k,v])=>`<div><span>${H(mine?mine[k]:i.type==='shows'&&k==='series_number'?'Season':k==='series_number'?'Number in series':i.type!=='games'&&k==='length'?(i.type==='books'?'Pages':'Time it took'):readable[k]||k.replaceAll('_',' '))}</span><strong>${H(k.endsWith('_date')||mine&&k.startsWith('extra_')&&/^\d{4}-\d\d-\d\d$/.test(v)?labelDate(v):mine&&k==='length'&&Number(v)>0?`${fmt(Number(v))} ${amountUnit(i.type,Number(v))}`:k==='length'&&i.type!=='books'&&Number(v)>0?hoursText(v):k==='platform'&&i.type==='books'?bookFormat(i.attrs):v)}</strong></div>`).join('');
 $('#modal-root').innerHTML=`<div class="modal" role="dialog" aria-modal="true" aria-label="${H(i.title)}">${i.hero?`<div class="detail-wallpaper"${backdrop(i)}></div>`:''}<div class="detail-foreground"><div class="modal-head"><div><div class="eyebrow">${names[i.type].toUpperCase()} / COLLECTION ENTRY</div><h2>${H(i.title)}</h2></div><button class="close-modal" aria-label="Close dialog" data-close="1">×</button></div><div class="detail-layout"><div>${cover(i,'detail-img')||`<div class="detail-empty">${emoji[i.type]}</div>`}<p class="small muted">${H(i.source_sheet?`Imported from ${i.source_sheet} · row ${i.source_row}`:state.samples?.includes(i.id)?'Sample entry':'Added on the website')}</p></div><div><div style="margin-bottom:19px">${pillRow(i,true)}${isPrivate(i)?'<p class="private-line-note">🔒 Private. Your friends don’t see this entry.</p>':''}${completionDetail(i)}${gameStars(i.attrs.rating)}</div><div class="detail-attrs">${meta||'<p class="muted small">No additional details yet.</p>'}</div>${i.walkthrough_file?`<div class="detail-links"><b>${i.type==='shows'?'HTML EPISODE GUIDE':'LOCAL HTML WALKTHROUGH'}</b><div><a class="external-button" href="/walkthrough/${i.id}" target="_blank" rel="noopener noreferrer">Open ${i.type==='shows'?'episode guide':'saved walkthrough'} ↗</a>${ownEpisodes(i)?`<button type="button" class="external-button" data-renew-episodes="${i.id}">Check for new episodes</button>`:''}</div>${ownEpisodes(i)?`<p class="small"><b>${i.guide_progress.episodes.done} / ${i.guide_progress.episodes.total} episodes.</b> ${H(nextEpisode(i))}.</p>`:''}</div>`:''}${uniqueLinked.length?`<div class="detail-links"><b>${i.type==='games'?'LINKS &amp; WALKTHROUGHS':i.type==='shows'?'LINKS &amp; EPISODE GUIDES':'LINKS'}</b><div>${uniqueLinked.map(l=>externalLink(l.url,l.label)).join('')}</div></div>`:''}${['quote','review','notes','comments'].filter(k=>i.attrs[k]).map(k=>`<div class="detail-note"><b>${H(readable[k])}</b><p>${txt(i.attrs[k])}</p></div>`).join('')}</div></div><div class="modal-footer"><button class="button button-danger" data-delete="${i.id}">Delete entry</button><div class="right-actions">${feature('friends')?`<button type="button" class="button button-outline" data-private="${i.id}" title="${isPrivate(i)?'Linked friends don’t see this entry':'Linked friends can see this entry'}">${isPrivate(i)?'Show to friends':'🔒 Make private'}</button>`:''}${i.type==='games'&&!i.walkthrough_file?`<button class="button button-secondary" data-make-guide="${i.id}">Make a guide</button>`:''}${i.type==='shows'&&!i.walkthrough_file?`<button class="button button-secondary" data-make-episodes="${i.id}">Make an episode guide</button>`:''}<button class="button button-outline" data-close="1">Close</button><button class="button button-primary" data-edit="${i.id}">✎ Edit entry</button></div></div></div></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');
}
// Books come in one of these. Whatever an older entry or an import says is matched to the nearest one.
const FORMATS=['Hardback','Paperback','Kindle / e-reader','Audiobook'];
function bookFormat(a={}){
 const v=String(a.platform||'').trim();if(FORMATS.includes(v))return v;
 if(/audio|audible/i.test(v)||!v&&(a.narrator||a.listening_platform))return 'Audiobook';
 if(/kindle|e-?book|e-?reader|epub|kobo|nook|digital/i.test(v))return 'Kindle / e-reader';
 if(/hard\s?-?(back|cover|bound)/i.test(v))return 'Hardback';
 return /paper\s?-?(back)|soft\s?-?cover|mass market/i.test(v)?'Paperback':v;
}
const LISTENING=['Audible','Libby','BorrowBox','Spotify','Apple Books','Google Play Books','Kobo','Everand','LibriVox','BBC Sounds','CD'];
const isSeason=a=>a?.scope?a.scope==='One season':Boolean(String(a?.series_number||'').trim());
const HINTS={platform:{movies:'e.g. DVD, Netflix, Cinema',shows:'e.g. DVD, Netflix, BBC iPlayer',games:'e.g. PC, PS5, Switch'}};
const NOTES={length:{movies:'Wikipedia fills in the running time. Change it if yours was different.',shows:'Filled in with the running time of the episodes. Change it if yours was different.'}};
function scopeField(a){
 const season=isSeason(a);
 return `<fieldset class="form-field wide scope-field"><legend>What are you adding?</legend><div class="scope-choice"><label><input type="radio" name="scope" value="Whole show" ${season?'':'checked'}><span><b>The whole show</b>One entry for all of it</span></label><label><input type="radio" name="scope" value="One season" ${season?'checked':''}><span><b>One season</b>An entry for each season you watch</span></label>${a.status?'':'<button type="button" class="scope-several" data-sev-open="shows"><b>Several seasons</b>Tick them from a list, all in one go</button>'}</div><div class="season-row" ${season?'':'hidden'}><label for="field-series_number">Season</label><input id="field-series_number" name="series_number" type="number" min="0" max="999" step="1" value="${H(a.series_number||'')}" placeholder="e.g. 2" list="season-options"><datalist id="season-options"></datalist></div></fieldset>`;
}
// ---- a date, or as much of one as you remember
const MONTH_NAMES=['January','February','March','April','May','June','July','August','September','October','November','December'];
const dateKeys=['completed_date','start_date','stopped_date','release_date'];
for(const list of Object.values(fields))list.splice(list.findIndex(f=>f[0]==='start_date')+1,0,['release_date','Release date (for your calendar)','date']);
// The day you stopped is only asked for when that is what the status says.
const stoppedNow=()=>['Abandoned','On Hold'].includes(statusBase($('#field-status')?.value));
function stoppedSync(){const box=$('[data-date=stopped_date]');if(box)box.hidden=!stoppedNow()}
function dateField(key,label,type,value){
 const v=PARTIAL.test(value)?value:'',mode=v.length===4?'year':v.length===7?'month':'day',stopped=key==='stopped_date',screen=['movies','shows'].includes(type)&&!stopped&&key!=='release_date',start=key==='start_date';
 const modes=[['day','Exact day'],['month','Just the month'],['year','Just the year'],...(screen?[['released',type==='movies'?'The day it came out':start?'When it first aired':'When it finished airing']]:[]),...(start?[['same','Same as the day finished']]:[]),...(stopped?[['today','Today']]:[]),['none','I don’t know']];
 return `<div class="form-field date-field" data-date="${key}"><label for="${key}-mode">${H(label)}</label><div class="date-row"><select id="${key}-mode" class="date-mode">${modes.map(([k,l])=>`<option value="${k}" ${k==='today'?`data-day="${localDate()}"`:''} ${k===mode?'selected':''}>${l}</option>`).join('')}</select>
  <input class="date-day" type="date" min="1900-01-01" max="2100-12-31" value="${v.length===10?v:''}" aria-label="${H(label)}: day"><select class="date-month" aria-label="${H(label)}: month">${MONTH_NAMES.map((m,n)=>`<option value="${String(n+1).padStart(2,'0')}" ${v.slice(5,7)===String(n+1).padStart(2,'0')?'selected':''}>${m}</option>`).join('')}</select><input class="date-year" type="number" min="1900" max="2100" step="1" placeholder="Year" value="${v.slice(0,4)}" aria-label="${H(label)}: year"></div><p class="date-note small muted" role="status"></p><input type="hidden" id="field-${key}" name="${key}" value="${H(v)}"></div>`;
}
function dateRead(box){
 const q=c=>box.querySelector(c),mode=q('.date-mode').value,year=q('.date-year').value.trim(),out=q('[type=hidden]');
 q('.date-day').hidden=mode!=='day';q('.date-month').hidden=mode!=='month';q('.date-year').hidden=!['month','year'].includes(mode);
 if(!['released','same'].includes(mode))q('.date-note').textContent='';
 const known=q('.date-mode').selectedOptions[0]?.dataset.day;if(known){out.value=known;q('.date-note').textContent=labelDate(known);return}
 if(mode==='same'){const day=$('#field-completed_date').value;out.value=day;q('.date-note').textContent=day?labelDate(day):'Fill in the day finished first.';return}
 if(mode==='released')return;
 out.value=mode==='day'?q('.date-day').value:mode==='none'||!/^(19|20)\d\d$|^2100$/.test(year)?'':mode==='year'?year:year+'-'+q('.date-month').value;
}
function dateSync(){for(const box of document.querySelectorAll('.date-field'))if(box.querySelector('.date-mode').value==='same')dateRead(box)}
// "The day it came out" and "When it aired": from what Fill in fetched, or looked up now by title.
let releasedAsk=0;
async function dateReleased(box){
 const note=box.querySelector('.date-note'),out=box.querySelector('[type=hidden]'),type=$('#entry-form').dataset.type,mine=++releasedAsk;box.dataset.ask=mine;
 const place=look=>{
  const season=type==='shows'&&formScope()==='One season'?look.seasons?.find(x=>x.number===Number($('#field-series_number').value)):null;
  if(type==='shows'&&formScope()==='One season'&&!season){out.value='';note.textContent='Choose the season above first.';return}
  const day=(season||look.released||{})[box.dataset.date==='start_date'?'first':'last']||'';out.value=day;
  note.textContent=day?labelDate(day)+(look.title?` · ${look.title}`:''):'No date found. Choose the month or year instead.';dateSync();
 };
 if(lookedUp?.released){place(lookedUp);return}
 const title=$('#edit-title').value.trim();out.value='';if(!title){note.textContent='Type the title first, then choose this again.';return}
 note.textContent='Looking it up…';
 try{const {found}=await api('/lookup?'+new URLSearchParams({type,q:title}));if(!found.length)throw Error('Nothing found for that title. Choose the month or year instead.');
  const r=await api('/lookup/entry?'+new URLSearchParams({type,id:found[0].id,title:found[0].title}));if(box.dataset.ask!==String(mine)||!box.isConnected||box.querySelector('.date-mode').value!=='released')return;
  place({released:r.released,seasons:r.seasons,title:found[0].title});
 }catch(e){if(box.dataset.ask===String(mine)&&box.isConnected)note.textContent=e.message}
}
function dateMount(){
 for(const box of document.querySelectorAll('.date-field')){
  dateRead(box);
  box.querySelector('.date-mode').addEventListener('change',e=>{if(e.target.value==='released'){dateRead(box);dateReleased(box)}else{dateRead(box);dateSync()}});
  for(const c of ['.date-day','.date-month','.date-year'])box.querySelector(c).addEventListener('input',()=>{dateRead(box);dateSync()});
 }
}
const dateAgain=()=>{for(const box of document.querySelectorAll('.date-field'))if(box.querySelector('.date-mode').value==='released')dateReleased(box)};
function dateCheck(){
 for(const box of document.querySelectorAll('.date-field:not([hidden])')){const mode=box.querySelector('.date-mode').value,name=box.querySelector('label').textContent.toLowerCase(),year=box.querySelector('.date-year').value.trim(),out=box.querySelector('[type=hidden]').value;
  if(['month','year'].includes(mode)&&!out)return `Enter a year for the ${name}, or choose “I don’t know”.`;
  if(mode==='released'&&!out)return `There is no date for the ${name} yet. Choose the month or year instead, or “I don’t know”.`}
 return '';
}
function formField([key,label,kind],i){let v=filled(i||{attrs:{}},key);if(kind==='scope')return scopeField(i?.attrs||{});if(kind==='with-scope')return '';
 if(dateKeys.includes(key))return dateField(key,label,i?.type,String(v||''));
 const type=i?.type,hint=HINTS[key]?.[type]||'',note=NOTES[key]?.[type]?`<p class="small muted">${NOTES[key][type]}</p>`:'';
 if(kind==='format'){const now=bookFormat(i?.attrs);return `<div class="form-field"><label for="field-platform">${H(label)}</label><select id="field-platform" name="platform"><option value="">Choose…</option>${FORMATS.map(f=>`<option ${f===now?'selected':''}>${f}</option>`).join('')}${now&&!FORMATS.includes(now)?`<option selected>${H(now)}</option>`:''}</select></div>`}
 if(['narrator','listening_platform'].includes(key))return `<div class="form-field audio-only" ${bookFormat(i?.attrs)==='Audiobook'?'':'hidden'}><label for="field-${key}">${H(label)}</label><input id="field-${key}" name="${key}" value="${H(v)}" ${key==='narrator'?'placeholder="Who reads it"':`placeholder="e.g. Audible, Libby, Spotify" list="listening-options"`}>${key==='narrator'?'':`<datalist id="listening-options">${LISTENING.map(p=>`<option value="${p}">`).join('')}</datalist>`}</div>`;
if(key==='year'&&v==='0')v='';if(kind==='percent')v=bookProgress(v)??'';let id='field-'+key;
 if(kind==='percent')return `<div class="form-field"><label for="${id}">${H(label)}</label><input id="${id}" name="${key}" type="number" min="0" max="100" step="1" value="${H(v)}" placeholder="e.g. 42"><p class="small muted">Enter the percentage shown on your e-reader. This is updated manually and appears on Current Rotation.</p></div>`;
 if(key==='rating')return gameRatingField(v);
 if(kind==='textarea')return `<div class="form-field wide"><label for="${id}">${H(label)}</label><textarea id="${id}" name="${key}" rows="3">${H(v)}</textarea></div>`;
 if(kind==='status'){
  const now=statusChoice(v),known=allStatuses(type).includes(now);
  return `<div class="form-field"><label for="${id}">${H(label)} *</label><select id="${id}" name="${key}" required><option value="">Choose…</option>${allStatuses(type).map(s=>`<option value="${H(s)}" ${s===now?'selected':''}>${H(s)}${s==='Backlog'?` (${{books:'to read',movies:'to watch',shows:'to watch'}[type]||'to play'})`:''}</option>`).join('')}${now&&!known?`<option value="${H(now)}" selected>${H(now)}</option>`:''}</select><button type="button" class="subtle-link" data-new-status>＋ Make your own status</button><div class="new-status" hidden></div></div>`}
 if(kind==='categories')return categoryField(v);
 return `<div class="form-field ${['walkthrough_url','episode_guide_url'].includes(key)?'walkthrough-field wide':''}"><label for="${id}">${H(label)}${['walkthrough_url','episode_guide_url'].includes(key)?' (Home Page button)':''}</label><input id="${id}" name="${key}" type="${kind==='date'?'date':kind==='number'?'number':['walkthrough_url','episode_guide_url'].includes(key)?'url':'text'}" ${kind==='number'?'step="any"':''} value="${H(v)}" ${kind==='date'?'max="2100-12-31"':''} placeholder="${['walkthrough_url','episode_guide_url'].includes(key)?'https://example.com/my-guide':H(hint||label)}">${note}${['walkthrough_url','episode_guide_url'].includes(key)?'<p class="small muted">Optional online alternative. Upload the HTML/ZIP guide below for automatic progress tracking; external links cannot report progress.</p>':''}</div>`;
}
// From the home page and the menu: which kind of entry is it?
function chooseType(){
 const kinds=TYPES();if(kinds.length===1){editItem(null,kinds[0]);return}
 $('#modal-root').innerHTML=`<div class="modal type-modal" role="dialog" aria-modal="true" aria-label="Add an entry"><div class="modal-head"><div><div class="eyebrow">A NEW CHAPTER</div><h2>What are you adding?</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div><div class="type-choices">${kinds.map(t=>`<button type="button" data-new-type="${t}"><span aria-hidden="true">${emoji[t]}</span><b>${H(singular[t])}</b></button>`).join('')}</div><p class="type-more"><button type="button" class="button button-outline" data-sev-open="${kinds[0]}">Add several at once</button> <span class="small muted">A list of titles, or many seasons of a show</span></p></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('.type-choices button').focus();
}
const formScope=()=>$('[name="scope"]:checked')?.value||'';
function editItem(id,type,prefillTitle=''){let i=id?state.items.find(it=>it.id===id):null;if(i)type=i.type;
 if(!names[type])type='games';const copy=i?.attrs||{};const displayTitle=i?.title||prefillTitle;const flds=fields[type];
 $('#modal-root').innerHTML=`<div class="modal" role="dialog" aria-modal="true" aria-label="${i?'Edit':'Add'} entry"><div class="modal-head"><div><div class="eyebrow">${i?'EDITING YOUR COLLECTION':'A NEW CHAPTER'}</div><h2>${H((i?'Edit ':'Add ')+singular[type])}</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div><form id="entry-form"><div class="form-grid"><div class="form-field wide"><label for="edit-title">Title *</label><input id="edit-title" name="title" value="${H(displayTitle)}" required maxlength="300" placeholder="Enter a ${H(singular[type].toLowerCase())} name">${isOwn(type)?ownLookupBox(type):lookupBox()}</div>${flds.map(f=>formField(f,{attrs:copy,type})).join('')}<div class="form-field wide"><label for="edit-cover">Cover artwork (${coverSize(coverLook(type)).join(' × ')})</label><input id="edit-cover" name="image" type="file" accept="image/png,image/jpeg,image/webp,image/gif"><p class="small muted">${coverHint(type)}</p>${i?.cover?`${coverPicture(i.cover,'Current cover',type,'modal-cover-preview')}<label style="letter-spacing:0;margin:12px 0"><input type="checkbox" style="width:auto" id="remove-cover"> Remove current cover</label>`:''}</div><div class="form-field wide wallpaper-upload"><label for="edit-hero">Hero / wallpaper artwork (landscape)</label><input id="edit-hero" name="hero" type="file" accept="image/png,image/jpeg,image/webp,image/gif"><p class="small muted">A separate landscape image (16:9 recommended). It appears subtly behind Current Rotation, Quote of the Day and item details; also features in Memory of the Day. Other sizes are stretched to fit 1600 × 900.</p>${i?.hero?`<img class="wallpaper-preview" src="${H(i.hero)}" alt="Current wallpaper"/><label style="letter-spacing:0;margin:12px 0"><input type="checkbox" style="width:auto" id="remove-hero"> Remove wallpaper</label>`:''}</div>${['games','shows'].includes(type)?`<div class="form-field wide walkthrough-upload"><label for="edit-walkthrough">${type==='shows'?'HTML episode guide':'Offline HTML walkthrough'} (.html or .zip)</label><input id="edit-walkthrough" name="walkthrough" type="file" accept=".html,.htm,.zip,text/html,application/zip"><p class="small muted">Upload your existing HTML page, or a ZIP with its images, CSS and scripts. The button on your home page opens it.</p>${type==='games'?guideArtTick(i)+readyMade():episodeGuide(i)}${i?.walkthrough_file?`<p class="small"><b>✓ Guide attached.</b> Upload a replacement or <a target="_blank" href="/walkthrough/${i.id}" rel="noopener noreferrer">open it ↗</a>.</p><p class="small">Your progress and imported art are kept when you upload a new version.</p><label style="letter-spacing:0;margin:10px 0"><input type="checkbox" style="width:auto" id="reset-walkthrough"> Start again from zero with the new file</label><label style="letter-spacing:0;margin:10px 0"><input type="checkbox" style="width:auto" id="remove-walkthrough"> Remove existing guide</label>`:''}</div>`:''}${feature('friends')||isPrivate(i)?`<label class="tick wide private-tick"><input type="checkbox" name="private" ${isPrivate(i)?'checked':''}><span><b>🔒 Private.</b> Your linked friends don’t see this entry, its guide or its score.</span></label>`:''}</div><div class="source-data">${i?.source_sheet?`Imported from ${H(i.source_sheet)}, row ${i.source_row}.`:'This will save a new entry in your private collection.'}</div><div class="field-error" id="entry-error"></div><div class="modal-footer"><div>${i?`<button type="button" class="button button-danger" data-delete="${i.id}">Delete</button>`:''}</div><div class="right-actions"><button type="button" data-close="1" class="button button-outline">Cancel</button><button type="submit" class="button button-primary" id="entry-submit">${i?'Save changes':'Add to collection'} ↗</button></div></div></form></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('#entry-form').dataset.itemId=id||'';$('#entry-form').dataset.type=type;
 artMount(type);isOwn(type)?ownLookupMount(type):lookupMount(type);dateMount();stoppedSync();$('#field-status').addEventListener('change',stoppedSync);
 $('#field-platform')?.addEventListener('change',e=>{if(type==='books')for(const x of document.querySelectorAll('.audio-only'))x.hidden=e.target.value!=='Audiobook'});
 for(const radio of document.querySelectorAll('[name="scope"]'))radio.addEventListener('change',()=>{$('.season-row').hidden=formScope()!=='One season';lookupSeason();dateAgain();if(formScope()==='One season')$('#field-series_number').focus()});
 $('#field-series_number')?.addEventListener('change',()=>{lookupSeason();dateAgain()});
 $('#edit-title').focus();if(i)dateKnown(i);
}

// Update the active book's reading percentage directly from Current Rotation.
// Only progress_percent is patched; all other attributes, covers and notes remain unchanged.
function editBookProgress(id){
 const item=state.items.find(i=>i.id===id&&i.type==='books');
 if(!item){toast('Book not found',true);return}
 const current=bookProgress(item.attrs?.progress_percent);
 $('#modal-root').innerHTML=`<div class="modal" style="max-width:520px" role="dialog" aria-modal="true" aria-label="Update reading progress"><div class="modal-head"><div><div class="eyebrow">CURRENT ROTATION · BOOKS</div><h2>Update Progress</h2></div><button class="close-modal" data-close="1" aria-label="Close">×</button></div><form id="book-progress-form" data-item-id="${item.id}"><div class="form-grid"><div class="form-field wide"><p class="small muted" style="margin:0 0 12px">${H(item.title)}</p><label for="quick-book-percent">Reading progress (%)</label><input id="quick-book-percent" name="progress_percent" type="number" min="0" max="100" step="1" required value="${current??''}" placeholder="0–100"><p class="small muted">Enter the percentage shown on your reader. This updates your Current Rotation card immediately.</p></div></div><div class="field-error" id="quick-book-error" role="alert"></div><div class="modal-footer"><div></div><div class="right-actions"><button type="button" data-close="1" class="button button-outline">Cancel</button><button type="submit" class="button button-primary" id="quick-book-save">Save progress ↗</button></div></div></form></div>`;
 $('#modal-root').classList.remove('hidden');
 $('#modal-root').setAttribute('aria-hidden','false');
 $('#quick-book-percent').focus();
 $('#quick-book-percent').select();
}

// A half-filled entry is never lost: going off to get a guide, or a click next to the window, only puts it aside, exactly as it was.
let draft=null;
const draftTitle=()=>draft.title||(draft.id?'an entry':`a ${singular[draft.type].toLowerCase()}`);
function parkDraft(wantsGuide=false){
 const form=$('#entry-form');if(!form)return false;const id=form.dataset.itemId;
 const box=document.createDocumentFragment();box.append(...$('#modal-root').childNodes);draft={box,type:form.dataset.type,id:id?+id:0,title:form.querySelector('#edit-title').value.trim(),wantsGuide};closeModal();jobBar();return true;
}
function resumeDraft(){
 if(!draft)return;const root=$('#modal-root');root.innerHTML='';root.append(draft.box);draft=null;root.classList.remove('hidden');root.setAttribute('aria-hidden','false');jobBar();
}
// A guide that was made for it goes in with it, as if the file had been chosen by hand.
function draftGuide(file,{watched=false,saved=false}={}){
 resumeDraft();const input=$('#edit-walkthrough');if(!input)return;
 if(!saved){const files=new DataTransfer();files.items.add(file);input.files=files.files;if(watched)$('#entry-form').dataset.watched='yes'}
 const note=$('#draft-guide')||document.createElement('p');note.id='draft-guide';note.className='make-note good';note.setAttribute('role','status');note.innerHTML=saved?'<b>✓ Your guide is attached.</b>':`<b>✓ Guide ready: ${H(file.name)}</b> It’s saved with this entry when you press <b>${$('#entry-form').dataset.itemId?'Save changes':'Add to collection'}</b>.`;
 input.after(note);note.scrollIntoView({block:'center'});toast('Your guide is in. Carry on where you left off');
}
const draftBar=()=>draft?`<div class="job done draft-bar"><span><b>You were ${draft.id?'editing':'adding'} ${H(draftTitle())}.</b> Everything you filled in is still there.</span><button type="button" class="button button-primary" data-draft-back>Go back to it</button><button type="button" class="button button-outline" data-draft-drop>Throw it away</button></div>`:'';
document.addEventListener('click',e=>{if(e.target.closest?.('[data-draft-back]'))resumeDraft();else if(e.target.closest?.('[data-draft-drop]')){draft=null;jobBar()}});
for(const kind of ['input','change'])document.addEventListener(kind,e=>{const form=e.target.closest?.('#entry-form');if(form&&e.isTrusted)form.dataset.touched='yes'});
const setAside=()=>Boolean($('#entry-form')?.dataset.touched)&&parkDraft();
function closeModal(){$('#modal-root').classList.add('hidden');$('#modal-root').setAttribute('aria-hidden','true');$('#modal-root').innerHTML=''}
// Selecting text and letting go outside the window also ends in a "click" there, so the press has to start there too.
let pressedOutside=false;
$('#modal-root').addEventListener('pointerdown',e=>{pressedOutside=e.target===$('#modal-root')});
$('#modal-root').addEventListener('click',e=>{
 if(episodesClick(e))return;
 if(e.target===$('#modal-root')&&pressedOutside){setAside()||closeModal();return}
 if(e.target.closest('[data-close]')){closeModal();return}
 const kind=e.target.closest('[data-new-type]');if(kind){editItem(null,kind.dataset.newType);return}
 const ed=e.target.closest('[data-edit]');if(ed){editItem(+ed.dataset.edit);return}
 const guide=e.target.closest('[data-make-guide]');if(guide){addWalkthrough(+guide.dataset.makeGuide);return}
 const hide=e.target.closest('[data-private]');if(hide){setPrivate(+hide.dataset.private,hide);return}
 const del=e.target.closest('[data-delete]');if(del)removeItem(+del.dataset.delete);
});
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;if($('#modal-root').classList.contains('hidden')&&picks.on){stopPicking();render()}else setAside()||closeModal()});
async function setPrivate(id,button){
 const i=state.items.find(x=>x.id===id);if(!i)return;button.disabled=true;
 try{const r=await api('/items/'+id,{method:'PATCH',body:JSON.stringify({attrs:{private:isPrivate(i)?'':'yes'}})});state.items[state.items.findIndex(x=>x.id===id)]=r.item;render();viewItem(id);toast(isPrivate(r.item)?'Private. Your friends don’t see it any more.':'Your friends can see it again')}
 catch(e){button.disabled=false;toast(e.message,true)}
}
async function removeItem(id){let i=state.items.find(i=>i.id===id);if(!i)return;if(!confirm(`Delete "${i.title}" from your ${names[i.type]} library? This cannot be undone unless you have a backup.`))return;
 try{await api('/items/'+id,{method:'DELETE',body:'{}'});state.items=state.items.filter(x=>x.id!==id);closeModal();render();toast('Entry deleted')}
 catch(e){toast(e.message,true)}
}
async function readWalkthrough(file){
 if(!file||!file.size)return null;
 if(file.size>14*1024*1024)throw Error('Walkthrough upload must be under 14 MB.');
 if(!/\.(html?|zip)$/i.test(file.name)){const r=await readGuide(file);if(!r.whole)throw Error('The end of that guide is missing. Use “Add one I already have” under Guides, which can put it back together.');return {filename:r.filename,data:r.data}}
 const encoded=await new Promise((resolve,reject)=>{
  const reader=new FileReader();reader.onerror=()=>reject(Error('Could not read walkthrough file'));
  reader.onload=()=>resolve(String(reader.result||'').split(',')[1]);reader.readAsDataURL(file);
 });
 return {filename:file.name,data:encoded};
}
async function readImage(file,kind='cover'){
 if(!file||!file.size)return null;if(file.size>6*1024*1024)throw Error('Images must be less than 6 MB.');
 const url=URL.createObjectURL(file);
 try{const image=new Image();image.src=url;await image.decode();
  const canvas=document.createElement('canvas');const width=kind==='hero'?1600:600,height=kind==='hero'?900:900;canvas.width=width;canvas.height=height;const ctx=canvas.getContext('2d');
  // Artwork of another shape is stretched to fill the frame.
  ctx.imageSmoothingQuality='high';ctx.drawImage(image,0,0,width,height);
  return canvas.toDataURL('image/webp',.85);
 }finally{URL.revokeObjectURL(url)}
}
$('#modal-root').addEventListener('submit',async e=>{
 if(e.target.id==='achievement-reset-form'){await submitAchievementReset(e);return}

 if(e.target.id==='book-progress-form'){
  e.preventDefault();
  const form=e.target,id=Number(form.dataset.itemId);
  const raw=String(new FormData(form).get('progress_percent')??'').trim();
  const value=Number(raw);
  const error=$('#quick-book-error');
  if(!raw||!Number.isInteger(value)||value<0||value>100){error.textContent='Enter a whole percentage between 0 and 100.';return}
  const btn=$('#quick-book-save');btn.disabled=true;btn.textContent='Saving…';error.textContent='';
  try{
   const response=await api('/items/'+id,{method:'PATCH',body:JSON.stringify({attrs:{progress_percent:String(value)}})});
   const idx=state.items.findIndex(i=>i.id===id);
   if(idx>=0)state.items[idx]=response.item;
   closeModal();render();toast('Reading progress updated to '+value+'%');
  }catch(err){
   error.textContent=err.message;
   if(btn?.isConnected){btn.disabled=false;btn.textContent='Save progress ↗'}
  }
  return;
 }
 if(e.target.id!=='entry-form')return;e.preventDefault();let form=e.target;let f=new FormData(form),type=form.dataset.type,id=form.dataset.itemId;
 let attrs={};fields[type].forEach(([key])=>attrs[key]=String(f.get(key)||''));
 if(id&&type==='games'&&form.querySelector('[name="length"]')?.defaultValue===attrs.length)delete attrs.length; // not touched here: Steam may have added hours in the meantime
 if(form.elements.private)attrs.private=form.elements.private.checked?'yes':'';
 if(type==='shows'&&attrs.scope!=='One season')attrs.series_number='';
 if(type==='books' && attrs.progress_percent.trim()!==''){
   const n=Number(attrs.progress_percent);
   if(!Number.isInteger(n)||n<0||n>100){$('#entry-error').textContent='Reading progress must be a whole percentage from 0 to 100.';return}
 }
 const title=String(f.get('title')||'').trim();if(!title){$('#entry-error').textContent='Please enter a title';return}
 if(!attrs.status){$('#entry-error').textContent='Choose a status, such as Completed or Backlog.';$('#field-status').focus();return}
 const dateProblem=dateCheck();if(dateProblem){$('#entry-error').textContent=dateProblem;return}
 if($('#reset-walkthrough')?.checked&&f.get('walkthrough')?.size&&!confirm('Start this guide again from zero? Every tick and all of its score go back to nothing.'))return;
 try{const img=await readImage(f.get('image'));const hero=await readImage(f.get('hero'),'hero');const walkthroughUpload=['games','shows'].includes(type)?await readWalkthrough(f.get('walkthrough')):null;const body={type,title,attrs,...(img?{image_data:img}:{}),...(hero?{hero_data:hero}:{}),remove_cover:Boolean($('#remove-cover')?.checked),remove_hero:Boolean($('#remove-hero')?.checked)};
  let b=$('#entry-submit');b.disabled=true;b.textContent='Saving…';
  const d=await api('/items'+(id?'/'+id:''),{method:id?'PATCH':'POST',body:JSON.stringify(body)});
  const savedId=d.item.id;let wantsArt=null;
  if(walkthroughUpload){const watched=form.dataset.watched==='yes';const changed=await api(`/items/${savedId}/walkthrough`,{method:'POST',body:JSON.stringify({...walkthroughUpload,reset:Boolean($('#reset-walkthrough')?.checked)})});d.item=changed.item;if(changed.art_wanted&&$('#guide-art-auto')?.checked)wantsArt={id:savedId,name:title};if(watched&&type==='shows')d.item=(await api('/episodes/tick',{method:'POST',body:JSON.stringify({item:savedId,all:true})})).item}
  else if(['games','shows'].includes(type)&&id&&$('#remove-walkthrough')?.checked){const changed=await api(`/items/${savedId}/walkthrough`,{method:'DELETE',body:'{}'});d.item=changed.item}
  if(id){let at=state.items.findIndex(x=>x.id===+id);state.items[at]=d.item;}else state.items.unshift(d.item);
  closeModal();render();toast(id?'Changes saved':'New entry added');if(wantsArt)addGuideArt(wantsArt);
 }catch(err){$('#entry-error').textContent=err.message;let b=$('#entry-submit');if(b){b.disabled=false;b.textContent=id?'Save changes':'Add to collection'}}
});
{const code=location.hash.match(/^#reset-([0-9a-f]{64})$/)?.[1];if(code){resetCode=code;history.replaceState(null,'','/')}}  // it works once, so it doesn't stay in the address bar
{const to=fromHash(location.hash);if(to){state.page=to[0];if(names[to[0]])state.libTab=to[1]||'all';else state.arrive=to[1];if(to[0]==='settings')state.section=to[1]||'you'}}
window.addEventListener('hashchange',()=>{const to=fromHash(location.hash);if(to&&!$('#app').classList.contains('hidden'))navigate(...to)});
let lastQuoteDay=localDate();setInterval(()=>{const today=localDate();if(today!==lastQuoteDay){lastQuoteDay=today;if(state.page==='home'&&!$('#app').classList.contains('hidden'))render()}},60000);
boot();

// Re-read saved guide progress when the user comes back from an HTML guide tab.
window.addEventListener('focus',()=>{if(['home','games','shows'].includes(state.page)&&!$('#app').classList.contains('hidden')){
 api('/items').then(r=>{takeItems(r);if(!dragged)render();askFinished()}).catch(()=>{});
}});

// Lightweight progress polling: stays in sync with guides edited on other devices.
setInterval(()=>{
 if(!['home','games','shows'].includes(state.page)||document.visibilityState!=='visible'||$('#app').classList.contains('hidden'))return;
 api('/guide-progress').then(data=>{
  let changed=false;
  for(const item of state.items){
   if(!['games','shows'].includes(item.type))continue;
   const next=data.progress[String(item.id)]||null;
   if(JSON.stringify(item.guide_progress||null)!==JSON.stringify(next)){
    item.guide_progress=next;changed=true;
   }
  }
  if(changed){if($('#modal-root').classList.contains('hidden'))render();askFinished()}
 }).catch(()=>{});
},15000);

setInterval(()=>{if(['home','championships'].includes(state.page)&&document.visibilityState==='visible'&&!$('#app').classList.contains('hidden')){loadClubs();loadRooms()}},45000);
setInterval(()=>{if(['home','games','achievements'].includes(state.page)&&document.visibilityState==='visible'&&!$('#app').classList.contains('hidden')){loadFriends();if(state.page==='achievements')loadAchievements()}},60000);

/* V6 Achievement HQ. All statistics are derived from existing saved game/guide records. */
function achEvents(snapshot){return Array.isArray(snapshot?.achievements)?snapshot.achievements:[]}
function achGames(snapshot){return Array.isArray(snapshot?.games)?snapshot.games:[]}
function achPoints(n){return Number.isFinite(Number(n))?Number(n):0}
function achTotal(values){return Math.round(values.reduce((sum,n)=>sum+achPoints(n),0)*1000)/1000}
function achDate(value){const s=String(value||'');return /^\d{4}-\d{2}-\d{2}(?:T|$)/.test(s)?s.slice(0,10):null}
function achPrettyDate(value){const day=achDate(value);if(!day)return 'Date not recorded';const d=new Date(day+'T12:00:00');return Number.isFinite(d.getTime())?d.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):day}
function achDated(snapshot){return achEvents(snapshot).filter(a=>achDate(a.date))}
function achMonthEvents(snapshot,month){return achDated(snapshot).filter(a=>achDate(a.date).startsWith(month))}
function achUniqueDates(snapshot){return [...new Set(achDated(snapshot).map(a=>achDate(a.date)))].sort()}
function achTopGames(snapshot){return achGames(snapshot).filter(g=>g.possible!==null&&Number(g.possible)>0).sort((a,b)=>(achPoints(b.earned)-achPoints(a.earned))||a.title.localeCompare(b.title))}
function achStreak(snapshot){const dates=new Set(achUniqueDates(snapshot));let longest=0,streak=0,previous=null;for(const day of [...dates].sort()){const now=Math.floor(Date.parse(day+'T00:00:00Z')/86400000);streak=previous!==null&&now-previous===1?streak+1:1;longest=Math.max(longest,streak);previous=now;}return longest}
function achBadges(snapshot){
 const total=achPoints(snapshot?.earned),events=achEvents(snapshot),scored=achGames(snapshot).filter(g=>g.possible!==null&&g.possible>0),streak=achStreak(snapshot);
 return [
  {symbol:'100',name:'Century Club',detail:'100 recorded G',won:total>=100},
  {symbol:'1K',name:'G Collector',detail:'1,000 recorded G',won:total>=1000},
  {symbol:'✦',name:'The Finisher',detail:'100% of one scored guide',won:scored.some(g=>achPoints(g.possible)>0&&Math.abs(achPoints(g.earned)-achPoints(g.possible))<0.0001)},
  {symbol:'10',name:'The Collector',detail:'Gamerscore in ten games',won:scored.filter(g=>achPoints(g.earned)>0).length>=10},
  {symbol:'50',name:'Big Moment',detail:'One recorded award worth 50 G',won:events.some(e=>achPoints(e.points)>=50)},
  {symbol:'7',name:'On a Roll',detail:'Seven consecutive recorded unlock days',won:streak>=7}
 ];
}
function achStat(label,value,note){return `<div class="ach-stat"><span>${H(label)}</span><strong>${H(value)}</strong><small>${H(note)}</small></div>`}
function achTitleCell(game){return `${game.cover?`<img src="/api/friends/self/cover/${Number(game.id)}" loading="lazy" alt="">`:'<span class="ach-game-placeholder">🎮</span>'}<span>${H(game.title)}</span>`}
function achEventRow(e,which='self'){
 return `<div class="ach-event-row"><div class="ach-event-art">${e.cover?`<img src="/api/friends/${which==='self'?'self':state.friends?.friend?.id}/cover/${Number(e.id)}" alt="" loading="lazy">`:'<span>🏆</span>'}</div><div class="ach-event-description"><strong>${H(e.achievement)}</strong><span>${H(e.title)} · ${H(achPrettyDate(e.date))}</span></div><span class="ach-event-points">+${H(fmt(achPoints(e.points)))} G</span></div>`;
}
function achOverview(snapshot){
 const events=achEvents(snapshot),dated=achDated(snapshot),undated=events.length-dated.length;
 const games=achTopGames(snapshot),topAwards=events.slice().sort((a,b)=>achPoints(b.points)-achPoints(a.points)).slice(0,6);
 const topDay=[...new Set(dated.map(e=>achDate(e.date)))].map(day=>({day,events:dated.filter(e=>achDate(e.date)===day)})).sort((a,b)=>achTotal(b.events.map(e=>e.points))-achTotal(a.events.map(e=>e.points)))[0];
 return `<div class="ach-stats">${achStat('Custom Gamerscore',fmt(snapshot?.earned||0)+' G','Across all scored guides')}${achStat('Recorded unlocks',fmt(events.length),'Named, checked achievements')}${achStat('Scored games',fmt(snapshot?.scored_games||0),'Score-only guides also count')}${achStat('Known-date unlocks',fmt(dated.length),undated?fmt(undated)+' undated excluded from trends':'Based on stored dates')}</div>
 <div class="ach-two-col"><section class="ach-panel"><div class="ach-panel-heading"><h3>Hall of Fame</h3><span>Largest recorded awards · not rarity</span></div>${topAwards.length?topAwards.map(e=>achEventRow(e)).join(''):'<p class="small muted">No named achievements reported yet. Score-only games still contribute to your totals.</p>'}</section>
 <section class="ach-panel"><div class="ach-panel-heading"><h3>Personal records</h3><span>Recorded history only</span></div><div class="ach-record"><span>Biggest recorded unlock day</span><strong>${topDay?fmt(achTotal(topDay.events.map(a=>a.points)))+' G':'Not yet recorded'}</strong><small>${topDay?achPrettyDate(topDay.day):'No dated unlocks available'}</small></div><div class="ach-record"><span>Longest dated unlock streak</span><strong>${achStreak(snapshot)} ${achStreak(snapshot)===1?'day':'days'}</strong><small>Consecutive UTC dates with recorded unlocks</small></div><div class="ach-record"><span>Guide Gamerscore completion</span><strong>${snapshot?.possible>0?Math.round(100*snapshot.earned/snapshot.possible)+'%':'Not available'}</strong><small>Across each guide’s own scoring scale</small></div></section></div>
 <section class="ach-panel"><div class="ach-panel-heading"><h3>Trophy cabinet</h3><span>Earned automatically; no extra Gamerscore</span></div><div class="ach-badge-grid">${achBadges(snapshot).map(b=>`<div class="ach-badge ${b.won?'ach-badge-earned':'ach-badge-locked'}"><span class="ach-badge-symbol">${H(b.symbol)}</span><strong>${H(b.name)}</strong><small>${H(b.detail)}</small><span class="ach-badge-state">${b.won?'✓ Earned':'Not yet earned'}</span></div>`).join('')}</div></section>
 <section class="ach-panel"><div class="ach-panel-heading"><h3>Games by Gamerscore</h3><span>Your guide’s awards, not official Xbox scores</span></div>${games.length?`<div class="ach-game-grid">${games.slice(0,25).map(g=>`<div class="ach-game-line"><div class="ach-game-line-name">${achTitleCell({...g,which:'self'})}</div><div class="ach-game-line-score"><strong>${fmt(g.earned)} / ${fmt(g.possible)} G</strong><div class="ach-meter"><span style="width:${Math.min(100,Math.max(0,100*g.earned/g.possible))}%"></span></div></div></div>`).join('')}</div>`:'<p class="small muted">Add a guide that publishes Gamerscore to see your games here.</p>'}</section>`;
}
function achCalendar(snapshot){
 const month=state.achievementMonth||localDate().slice(0,7),parts=month.split('-').map(Number),year=parts[0],m=parts[1]-1;
 const validMonth=Number.isInteger(year)&&year>=2000&&year<=2100&&m>=0&&m<=11;
 if(!validMonth){state.achievementMonth=localDate().slice(0,7);return achCalendar(snapshot)}
 const count=new Date(Date.UTC(year,m+1,0)).getUTCDate(),offset=(new Date(Date.UTC(year,m,1)).getUTCDay()+6)%7;
 const activity=achMonthEvents(snapshot,month);const byDay={};
 for(const event of activity){const d=achDate(event.date);(byDay[d]??=[]).push(event)}
 const max=Math.max(1,...Object.values(byDay).map(a=>a.length));
 const days=Array(offset).fill('<div class="ach-calendar-space"></div>');
 for(let i=1;i<=count;i++){
  const day=month+'-'+String(i).padStart(2,'0'),n=(byDay[day]||[]).length;
  const strength=n?Math.max(1,Math.min(4,Math.ceil(n/max*4))):0;
  days.push(`<button class="ach-calendar-day ${n?'has-events level-'+strength:''} ${state.achievementDay===day?'selected':''}" data-ach-day="${day}" aria-label="${H(day)}: ${n} recorded achievements" title="${n} recorded unlocks"><span>${i}</span>${n?`<b>${n}</b>`:''}</button>`)
 }
 const selected=state.achievementDay?.startsWith(month)?state.achievementDay:Object.keys(byDay).sort().reverse()[0];
 const detail=selected?byDay[selected]||[]:[];
 const datedAll=achDated(snapshot),undated=achEvents(snapshot).length-datedAll.length;
 return `<section class="ach-panel"><div class="ach-panel-heading"><h3>Achievement calendar</h3><span>Real recorded unlock dates only</span></div><div class="ach-cal-tools"><button data-ach-month="-1" class="button button-outline" aria-label="Previous month">←</button><strong>${new Date(Date.UTC(year,m,15)).toLocaleDateString('en-GB',{month:'long',year:'numeric',timeZone:'UTC'})}</strong><button data-ach-month="1" class="button button-outline" aria-label="Next month">→</button></div><div class="ach-calendar">${['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(x=>`<span class="ach-cal-week">${x}</span>`).join('')}${days.join('')}</div><p class="small muted" style="margin-top:13px">${fmt(activity.length)} unlocks recorded this month · ${fmt(achTotal(activity.map(a=>a.points)))} G. Darker days mean more recorded unlocks.</p></section><section class="ach-panel"><div class="ach-panel-heading"><h3>${selected?'Unlocks on '+achPrettyDate(selected):'Choose a day'}</h3><span>${detail.length} recorded unlocks</span></div>${detail.length?detail.map(e=>achEventRow(e)).join(''):'<p class="small muted">No recorded achievements on this date. Choose a shaded day to inspect its unlocks.</p>'}</section>${undated?`<p class="small muted">${fmt(undated)} unlocked achievements have unknown dates. They count toward the trophy cabinet and lifetime total, but are deliberately excluded from the calendar, monthly rivalry and Rewind.</p>`:''}`;
}
function achNormalTitle(t){return String(t||'').normalize('NFKC').toLocaleLowerCase('en-GB').replace(/[^\p{L}\p{N}]+/gu,' ').trim().replace(/\s+/g,' ')}
function achCommonGames(self,friend){
 const toUnique=person=>{const map=new Map();for(const g of achGames(person)){const key=achNormalTitle(g.title);if(!key)continue;const a=map.get(key)||[];a.push(g);map.set(key,a)}return map};
 const a=toUnique(self),b=toUnique(friend),common=[];
 for(const [key,games] of a){if(games.length===1&&b.get(key)?.length===1)common.push({self:games[0],friend:b.get(key)[0]})}
 return common.sort((x,y)=>x.self.title.localeCompare(y.self.title));
}
/* V6.1 Championship: same title, independent guides, time-bounded dated unlocks. */
function achPeriodBounds(period,anchor){
 const seed=/^\d{4}-\d{2}-\d{2}$/.test(String(anchor||''))?anchor:localDate();
 let d=new Date(seed+'T12:00:00Z');
 if(!Number.isFinite(d.getTime()))d=new Date(localDate()+'T12:00:00Z');
 const start=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth(),d.getUTCDate()));
 const end=new Date(start);
 let label='';
 if(period==='lifetime')return {start:null,end:null,label:'Lifetime · all recorded history',isLifetime:true};
 if(period==='weekly'){
  const offset=(start.getUTCDay()+6)%7;
  start.setUTCDate(start.getUTCDate()-offset);
  end.setTime(start.getTime());end.setUTCDate(end.getUTCDate()+7);
  const finalDay=new Date(end);finalDay.setUTCDate(finalDay.getUTCDate()-1);
  const left=start.toLocaleDateString('en-GB',{day:'numeric',month:'short',timeZone:'UTC'});
  const right=finalDay.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  label=left+' – '+right;
 }else if(period==='monthly'){
  start.setUTCDate(1);end.setTime(start.getTime());end.setUTCMonth(end.getUTCMonth()+1);
  label=start.toLocaleDateString('en-GB',{month:'long',year:'numeric',timeZone:'UTC'});
 }else if(period==='yearly'){
  start.setUTCMonth(0,1);end.setTime(start.getTime());end.setUTCFullYear(end.getUTCFullYear()+1);
  label=String(start.getUTCFullYear());
 }else{
  end.setUTCDate(end.getUTCDate()+1);
  label=start.toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
 }
 return {start:start.toISOString().slice(0,10),end:end.toISOString().slice(0,10),label,isLifetime:false};
}
function achMovePeriod(period,anchor,steps){
 const day=new Date((/^\d{4}-\d{2}-\d{2}$/.test(String(anchor||''))?anchor:localDate())+'T12:00:00Z');
 if(period==='daily')day.setUTCDate(day.getUTCDate()+steps);
 if(period==='weekly')day.setUTCDate(day.getUTCDate()+7*steps);
 if(period==='monthly'){day.setUTCDate(1);day.setUTCMonth(day.getUTCMonth()+steps)}
 if(period==='yearly'){day.setUTCDate(1);day.setUTCMonth(0);day.setUTCFullYear(day.getUTCFullYear()+steps)}
 return day.toISOString().slice(0,10);
}
function achPeriodEvents(snapshot,window){
 if(window.isLifetime)return achEvents(snapshot);
 return achDated(snapshot).filter(event=>{const day=achDate(event.date);return day>=window.start&&day<window.end});
}
function achPeriodPlayer(snapshot,window){
 const events=achPeriodEvents(snapshot,window);
 return {events,g:window.isLifetime?achPoints(snapshot.earned):achTotal(events.map(e=>e.points)),
         games:window.isLifetime?Number(snapshot.scored_games)||0:new Set(events.map(e=>e.id)).size,
         count:events.length};
}

/* Championship Victory Ledger: derived live from existing, currently-checked achievement rows.
   Never infer unlock dates or equate different guide objective IDs. */
function achWeekMonday(day){
 const d=new Date(day+'T00:00:00Z');
 d.setUTCDate(d.getUTCDate()-(d.getUTCDay()+6)%7);
 return d.toISOString().slice(0,10);
}
function achVictPeriodKey(day,kind){
 if(kind==='daily')return day;
 if(kind==='weekly')return achWeekMonday(day);
 if(kind==='monthly')return day.slice(0,7);
 return day.slice(0,4);
}
function achVictPeriodEnd(key,kind){
 if(kind==='daily'||kind==='weekly'){
  const d=new Date(key+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+(kind==='weekly'?7:1));
  return d.toISOString().slice(0,10);
 }
 if(kind==='monthly'){
  const d=new Date(key+'-01T00:00:00Z');d.setUTCMonth(d.getUTCMonth()+1);
  return d.toISOString().slice(0,10);
 }
 return String(Number(key)+1)+'-01-01';
}
function achVictCompare(x,y){
 if(x<=0&&y<=0)return null;
 if(Math.abs(x-y)<0.00000001)return 'tie';
 return x>y?'self':'friend';
}
function achHistoricalWinCounts(self,friend,today=localDate()){
 const periods=['daily','weekly','monthly','yearly'];
 const grouped=Object.fromEntries(periods.map(p=>[p,new Map()]));
 for(const [side,person] of [[0,self],[1,friend]]){
  for(const event of achDated(person)){
   const day=achDate(event.date),points=achPoints(event.points);
   // The present day, plus future/invalid entries, can never award a finished victory.
   if(!day||day>=today||!Number.isFinite(points)||points<=0)continue;
   const milli=Math.round(points*1000);
   if(milli<=0)continue;
   for(const period of periods){
    const key=achVictPeriodKey(day,period),bucket=grouped[period];
    const tally=bucket.get(key)||[0,0];tally[side]+=milli;bucket.set(key,tally);
   }
  }
 }
 const results={};
 for(const period of periods){
  const result={self:0,friend:0,ties:0,contested:0,last:null};
  const entries=[...grouped[period]].sort(([a],[b])=>a.localeCompare(b));
  for(const [key,points] of entries){
   if(achVictPeriodEnd(key,period)>today)continue; // Do not award an unfinished period.
   const winner=achVictCompare(points[0],points[1]);
   if(!winner)continue;
   result[winner==='tie'?'ties':winner]++;
   result.contested++;
   result.last={key,winner,points};
  }
  results[period]=result;
 }
 return results;
}
function achHistoricVolumeVictories(self,friend,today=localDate()){
 const periods=['daily','weekly','monthly','yearly'];const grouped=Object.fromEntries(periods.map(p=>[p,new Map()]));
 for(const [side,person] of [[0,self],[1,friend]])for(const event of achDated(person)){
  const day=achDate(event.date);if(!day||day>=today)continue;
  for(const period of periods){const key=achVictPeriodKey(day,period),map=grouped[period],scores=map.get(key)||[0,0];scores[side]++;map.set(key,scores)}
 }
 return Object.fromEntries(periods.map(period=>{
  const value={self:0,friend:0,ties:0,contested:0};
  for(const [key,counts] of grouped[period]){
   if(achVictPeriodEnd(key,period)>today)continue;
   const winner=achVictCompare(counts[0],counts[1]);if(!winner)continue;
   value[winner==='tie'?'ties':winner]++;value.contested++;
  }
  return [period,value];
 }));
}
function achVolumeChampion(self,friend,window){
 const a=achPeriodEvents(self,window).length,b=achPeriodEvents(friend,window).length;
 const winner=achVictCompare(a,b);
 return `<section class="ach-panel v7-volume-panel"><div class="ach-panel-heading"><h3>🏅 Achievement Volume Award</h3><span>${H(window.label)} · number of named unlocks</span></div><div class="v7-volume-grid"><div><strong>${H(self.name)}</strong><b>${fmt(a)}</b><span>unlocks</span></div><div class="v7-volume-crown"><span>${winner==='self'?H(self.name):winner==='friend'?H(friend.name):winner==='tie'?'Draw':'No unlocks yet'}</span><small>${winner==='self'||winner==='friend'?'Most achievements recorded':'No award for an empty period'}</small></div><div><strong>${H(friend.name)}</strong><b>${fmt(b)}</b><span>unlocks</span></div></div><p class="small muted">This award celebrates volume, not Gamerscore. Dated periods count only recorded unlock dates; lifetime includes undated named achievements.</p></section>`;
}
function achVictEventsByGame(events){
 const totals=new Map();
 for(const event of events||[]){
  const gameId=Number(event.id),points=achPoints(event.points);
  if(!Number.isSafeInteger(gameId)||!Number.isFinite(points)||points<=0)continue;
  totals.set(gameId,(totals.get(gameId)||0)+Math.round(points*1000));
 }
 return totals;
}
function achSharedWinCounts(common,window,leftEvents,rightEvents){
 const result={self:0,friend:0,ties:0,contested:0,unscored:0,outcomes:[]};
 const left=window.isLifetime?null:achVictEventsByGame(leftEvents);
 const right=window.isLifetime?null:achVictEventsByGame(rightEvents);
 for(const pair of common){
  const a=pair.self,b=pair.friend,at=Number(a.possible),bt=Number(b.possible);
  const aValid=Number.isFinite(at)&&at>0&&a.possible!==null;
  const bValid=Number.isFinite(bt)&&bt>0&&b.possible!==null;
  if(!aValid||!bValid){result.unscored++;result.outcomes.push({winner:null,why:'unknown',leftPct:null,rightPct:null});continue}
  const ag=window.isLifetime?achPoints(a.earned):(left.get(Number(a.id))||0)/1000;
  const bg=window.isLifetime?achPoints(b.earned):(right.get(Number(b.id))||0)/1000;
  const leftPct=100*ag/at,rightPct=100*bg/bt;
  // Compare the fraction of EACH player's own 100%-scale guide, not raw scores.
  const winner=achVictCompare(ag/at,bg/bt);
  if(winner){result[winner==='tie'?'ties':winner]++;result.contested++}
  result.outcomes.push({winner,why:winner?'contested':'idle',leftPct,rightPct});
 }
 return result;
}
function achVictWinBadge(result,selfName,friendName){
 if(result.self===0&&result.friend===0)return 'No victories recorded yet';
 if(result.self===result.friend)return 'Level on wins';
 return (result.self>result.friend?selfName:friendName)+' leads';
}
function achVictoryLedger(self,friend,history,lifetimeShared,volumeHistory){
 const categories=[
  ['Daily victories','Completed days',history.daily],
  ['Weekly victories','Completed Mon–Sun weeks',history.weekly],
  ['Monthly victories','Completed months',history.monthly],
  ['Yearly victories','Completed years',history.yearly],
  ['Shared-game victories','Lifetime · percentage of own guide',lifetimeShared],
  ['Daily unlock-count wins','Most named achievements on a finished day',volumeHistory.daily],
  ['Weekly unlock-count wins','Most named achievements in a finished week',volumeHistory.weekly],
  ['Monthly unlock-count wins','Most named achievements in a finished month',volumeHistory.monthly],
  ['Yearly unlock-count wins','Most named achievements in a finished year',volumeHistory.yearly]
 ];
 const fullSelf=achPoints(self.earned),fullFriend=achPoints(friend.earned);
 const lifetimeWinner=achVictCompare(fullSelf,fullFriend);
 const crown=lifetimeWinner==='self'?self.name:lifetimeWinner==='friend'?friend.name:lifetimeWinner==='tie'?'Joint leaders':'Not decided';
 const rows=categories.map(([label,detail,r])=>{
  const winner=achVictWinBadge(r,self.name,friend.name),leftWins=r.self>r.friend,rightWins=r.friend>r.self;
  return `<tr><th scope="row"><strong>${H(label)}</strong><small>${H(detail)} · ${fmt(r.contested)} decided or drawn</small></th><td class="${leftWins?'ach-victory-leading':''}"><b>${fmt(r.self)}</b><span>${r.self===1?'win':'wins'}</span></td><td class="${rightWins?'ach-victory-leading':''}"><b>${fmt(r.friend)}</b><span>${r.friend===1?'win':'wins'}</span></td><td><b>${fmt(r.ties)}</b><span>${r.ties===1?'draw':'draws'}</span></td><td class="ach-victory-leader">${H(winner)}</td></tr>`;
 }).join('');
 return `<section class="ach-panel ach-victory-ledger" aria-label="Championship victory records"><div class="ach-panel-heading"><h3>🏆 Championship Victory Ledger</h3><span>Reconstructed from saved achievement history</span></div><div class="ach-victory-crown"><div><span>Lifetime Gamerscore crown</span><strong>${H(crown)}</strong><small>${H(self.name)} ${fmt(fullSelf)} G · ${H(friend.name)} ${fmt(fullFriend)} G</small></div><span class="ach-victory-crown-icon" aria-hidden="true">♛</span></div><div class="ach-victory-table-wrap"><table class="ach-victory-table"><thead><tr><th scope="col">Competition</th><th scope="col">${H(self.name)}</th><th scope="col">${H(friend.name)}</th><th scope="col">Ties</th><th scope="col">Leader</th></tr></thead><tbody>${rows}</tbody></table></div><p class="small muted ach-victory-note">Daily, weekly, monthly and yearly wins use only <b>finished periods</b> with dated, named unlocks and compare recorded G. The current period stays provisional. Shared-game wins compare each player’s <b>own guide completion percentage</b> for matching game titles with reported scores; different guides are not assumed equivalent. Both-zero periods/games produce no contest. Revoked or reset achievements also update these records.</p></section>`;
}
function achSharedWinsPanel(self,friend,score,window){
 const selfWins=score.self,friendWins=score.friend;
 return `<div class="ach-shared-victories" aria-label="Shared game victories for selected period"><div class="ach-shared-victories-title"><strong>${window.isLifetime?'All-time shared-game wins':'Shared-game wins in '+H(window.label)}</strong><small>By percentage of each player's own guide total</small></div><div class="ach-shared-victory-metrics"><div><span>${H(self.name)}</span><b>${fmt(selfWins)} ${selfWins===1?'win':'wins'}</b></div><div><span>${H(friend.name)}</span><b>${fmt(friendWins)} ${friendWins===1?'win':'wins'}</b></div><div><span>Draws</span><b>${fmt(score.ties)}</b></div></div><p class="small muted">${fmt(score.contested)} contested shared ${score.contested===1?'game':'games'}${score.unscored?' · '+fmt(score.unscored)+' title matches have no comparable guide score':''}. No matching achievement IDs or objective rules are assumed.</p></div>`;
}
function achSharedOutcomeLabel(result,a,b){
 if(result.why==='unknown')return 'Both guides must report a total';
 if(result.why==='idle')return 'No recorded G for either player';
 const ratio=x=>Number(x).toFixed(1)+'%';
 const score=`${ratio(result.leftPct)} vs ${ratio(result.rightPct)}`;
 if(result.winner==='tie')return 'Draw · '+score;
 return (result.winner==='self'?a.name:b.name)+' leads · '+score;
}

function achRivalry(){
 const f=state.friends;
 if(!f?.enabled)return `<section class="ach-panel"><h3>Championship</h3><p>Link a friend in Settings → Friends to unlock your private rivalry and shared-game snapshots.</p></section>`;
 if(!f.friend.tracks_achievements)return `${friendPicker(f.friends,f.friend.id)}<section class="ach-panel"><h3>Championship</h3><p>${H(f.friend.name)} has achievements switched off, so there is nothing to compare.</p></section>`;
 const period=['daily','weekly','monthly','yearly','lifetime'].includes(state.achievementRivalryPeriod)?state.achievementRivalryPeriod:'monthly';
 const window=achPeriodBounds(period,state.achievementRivalryAnchor||localDate());
 const a=f.self,b=f.friend,ar=achPeriodPlayer(a,window),br=achPeriodPlayer(b,window);
 const modes=[
  ['Gamerscore',ar.g,br.g,' G',window.isLifetime?'All earned G, including score-only guides':'Points from named unlocks with recorded dates'],
  ['Named achievements',ar.count,br.count,'','Checked achievements'+(window.isLifetime?'':' with recorded dates')],
  ['Games contributing',ar.games,br.games,'',window.isLifetime?'Games publishing Gamerscore':'Games with dated unlocks in this period']
 ];
 const common=achCommonGames(a,b);
 const historicWins=achHistoricalWinCounts(a,b);
 const volumeWins=achHistoricVolumeVictories(a,b);
 const lifetimeSharedWins=achSharedWinCounts(common,{isLifetime:true},[],[]);
 const selectedSharedWins=achSharedWinCounts(common,window,ar.events,br.events);
 const periodLabels=[['daily','Daily'],['weekly','Weekly'],['monthly','Monthly'],['yearly','Yearly'],['lifetime','Lifetime']];
 const head=`<div class="ach-rivalry-controls" aria-label="Championship period">${periodLabels.map(([key,name])=>`<button type="button" class="ach-period-button ${period===key?'selected':''}" data-ach-rivalry-period="${key}" aria-pressed="${period===key}">${name}</button>`).join('')}</div><div class="ach-period-range"><button type="button" class="button button-outline" data-ach-rivalry-move="-1" ${window.isLifetime?'disabled':''} aria-label="Previous period">←</button><strong>${H(window.label)}</strong><button type="button" class="button button-outline" data-ach-rivalry-move="1" ${window.isLifetime?'disabled':''} aria-label="Next period">→</button></div>`;
 const bars=modes.map(([label,av,bv,suffix,note])=>{
  const max=Math.max(av,bv,1);
  return `<article class="ach-rivalry-card"><h4>${H(label)}</h4><div class="ach-duel-name"><span>${H(a.name)}</span><strong>${fmt(av)}${suffix}</strong></div><div class="ach-meter"><span style="width:${100*av/max}%"></span></div><div class="ach-duel-name"><span>${H(b.name)}</span><strong>${fmt(bv)}${suffix}</strong></div><div class="ach-meter friend"><span style="width:${100*bv/max}%"></span></div><small>${H(note)}</small></article>`
 }).join('');
 const shared=common.map(({self,friend},idx)=>{
  const outcome=selectedSharedWins.outcomes[idx];
  const first=window.isLifetime?null:ar.events.filter(e=>Number(e.id)===Number(self.id));
  const second=window.isLifetime?null:br.events.filter(e=>Number(e.id)===Number(friend.id));
  const firstG=window.isLifetime?achPoints(self.earned):achTotal(first.map(e=>e.points));
  const secondG=window.isLifetime?achPoints(friend.earned):achTotal(second.map(e=>e.points));
  const scoredFirst=Number(self.possible)>0,scoredSecond=Number(friend.possible)>0;
  const max=Math.max(firstG,secondG,1);
  const renderPlayer=(person,game,g,events,isFriend)=>{
   const defined=window.isLifetime?Number(game.possible)>0:true;
   const label=window.isLifetime?(defined?`${fmt(game.earned)} / ${fmt(game.possible)} G`:'Guide score not reported'):`+${fmt(g)} G · ${events.length} ${events.length===1?'unlock':'unlocks'}`;
   const width=window.isLifetime?(defined?Math.max(0,Math.min(100,100*g/game.possible)):0):100*g/max;
   return `<div class="ach-duel-name"><span>${H(person.name)}</span><b>${H(label)}</b></div><div class="ach-meter ${isFriend?'friend':''}"><span style="width:${width}%"></span></div>`;
  };
  return `<article class="ach-common-card"><div class="ach-common-card-head"><strong>${H(self.title)}</strong><span>${H(achSharedOutcomeLabel(outcome,a,b))}</span></div>${renderPlayer(a,self,firstG,first||[],false)}${renderPlayer(b,friend,secondG,second||[],true)}<small>${window.isLifetime?'Progress is measured against each player’s own guide.':'Only dated, named unlocks inside this period are counted. Score-only progress may be missing.'} Different guides are not equivalent.</small></article>`;
 }).join('');
 const note=window.isLifetime?'Lifetime G includes score-only guides and undated achievements. Named unlocks are counted separately.':'These period figures use only achievements with a recorded unlock date. Undated and score-only progress are excluded, not treated as zero earned overall.';
 return `${friendPicker(f.friends,f.friend.id)}${achVictoryLedger(a,b,historicWins,lifetimeSharedWins,volumeWins)}${achVolumeChampion(a,b,window)}<section class="ach-panel"><div class="ach-panel-heading"><h3>Championship</h3><span>${H(a.name)} vs ${H(b.name)} · your own guide rules</span></div>${head}<div class="ach-rivalry-grid">${bars}</div><p class="small muted">${H(note)}</p></section>
 <section class="ach-panel"><div class="ach-panel-heading"><h3>Shared-game rivalries · ${H(periodLabels.find(([p])=>p===period)[1])}</h3><span>Matching game titles, not matching walkthroughs</span></div>${achSharedWinsPanel(a,b,selectedSharedWins,window)}${common.length?`<div class="ach-common-grid">${shared}</div>`:'<p class="small muted">No matching game titles yet. You can use completely different guides; a game appears here once both collections contain its title.</p>'}</section>
 <p class="small muted">No objective IDs are compared across players. Dates reflect guide-recorded unlocks, not verified gameplay time, and the custom point values may differ.</p>`;
}

function achRewind(snapshot){
 const dated=achDated(snapshot),availableYears=[...new Set(dated.map(e=>achDate(e.date).slice(0,4)))].sort().reverse(),fallback=new Date().getFullYear();
 const year=String(state.achievementYear||availableYears[0]||fallback);
 const events=dated.filter(e=>achDate(e.date).startsWith(year+'-'));
 const topGame=new Map();for(const e of events){const entry=topGame.get(e.title)||{title:e.title,value:0,count:0};entry.value+=achPoints(e.points);entry.count++;topGame.set(e.title,entry)}
 const games=[...topGame.values()].sort((a,b)=>b.value-a.value);
 const days=[...new Set(events.map(e=>achDate(e.date)))].map(day=>({day,total:achTotal(events.filter(e=>achDate(e.date)===day).map(e=>e.points))})).sort((a,b)=>b.total-a.total);
 const months=[...new Set(events.map(e=>achDate(e.date).slice(0,7)))].map(month=>({month,total:achTotal(events.filter(e=>achDate(e.date).startsWith(month)).map(e=>e.points))})).sort((a,b)=>b.total-a.total);
 const top=events.slice().sort((a,b)=>achPoints(b.points)-achPoints(a.points)).slice(0,8);
 return `<div class="ach-rewind-hero"><div class="eyebrow">YOUR ACHIEVEMENT YEAR</div><div class="ach-rewind-heading"><h2>${H(year)} Rewind<span>!</span></h2><select class="rewind-year" id="ach-year" aria-label="Select achievement year">${[...new Set([String(fallback),...availableYears])].sort().reverse().map(y=>`<option value="${H(y)}" ${year===y?'selected':''}>${H(y)}</option>`).join('')}</select></div><p>A year of recorded milestones — no guessed dates or invented play sessions.</p></div><div class="ach-stats">${achStat('Dated Gamerscore',fmt(achTotal(events.map(a=>a.points)))+' G','Recorded in '+year)}${achStat('Unlocks',fmt(events.length),'Known dates only')}${achStat('Top game',games[0]?.title||'—','By dated G in '+year)}${achStat('Best day',days[0]?fmt(days[0].total)+' G':'—',days[0]?achPrettyDate(days[0].day):'No recorded days')}</div><div class="ach-two-col"><section class="ach-panel"><h3>Best month</h3><div class="ach-big-highlight">${months[0]?fmt(months[0].total)+' G':'—'}</div><p class="small muted">${months[0]?new Date(months[0].month+'-15T12:00:00Z').toLocaleDateString('en-GB',{month:'long',year:'numeric'}):'No dated unlocks this year'}</p></section><section class="ach-panel"><h3>Standout awards</h3>${top.length?top.map(e=>achEventRow(e)).join(''):'<p class="small muted">No dated unlocks available for this year.</p>'}</section></div>`;
}
function achievementHQ(){
 const d=state.achievements;
 if(!d)return `${heading('Achievement HQ','Your personal achievement history, records and friendly competition.','✦ — YOUR GAMING RECORD —')}<div class="ach-panel">Loading your recorded achievements…</div>`;
 const tabs=[['overview','Overview'],['calendar','Calendar'],...(feature('friends')?[['rivalry','Championship']]:[]),['rewind','Achievement Rewind']];
 const tab=tabs.some(([k])=>k===state.achievementTab)?state.achievementTab:'overview';
 return `${heading('Achievement HQ','Real achievements and Gamerscore from your existing HTML guides — nothing extra to enter.','✦ — YOUR PERSONAL TROPHY ROOM —')}<div class="ach-tabs" role="tablist" aria-label="Achievement HQ views">${tabs.map(([key,label])=>`<button type="button" class="ach-tab ${tab===key?'selected':''}" data-ach-tab="${key}" role="tab" aria-selected="${tab===key}">${H(label)}</button>`).join('')}</div><div class="ach-body">${tab==='calendar'?achCalendar(d):tab==='rivalry'?achRivalry():tab==='rewind'?achRewind(d):pairedActivityFeeds(state.friends)+achOverview(d)}</div><p class="ach-disclaimer">Gamerscore is custom to each walkthrough, not official Xbox achievements. Unlock timestamps are guide-recorded dates; missing dates remain unknown. Badges award no extra G.</p><section class="ach-reset-zone"><div><strong>Reset your achievement history</strong><p>Resets your own game Gamerscore and stored guide checkmarks. Requires password and creates a local backup.</p></div><button type="button" class="button button-danger" data-ach-reset="1">Wipe my achievements</button></section>`;
}
async function loadAchievements(){try{state.achievements=await api('/achievements');if(state.page==='achievements'&&!$('#app').classList.contains('hidden'))render();}catch(error){if(state.page==='achievements'){$('#content').innerHTML=`<div class="ach-panel">Unable to load Achievement HQ: ${H(error.message)}</div>`;}}}

$('#content').addEventListener('change',e=>{if(e.target?.id==='ach-year'){const year=Number(e.target.value);if(year>=2000&&year<=2100){state.achievementYear=year;render();}}});

/* V6.1: destructive reset is explicit, password-verified and local to this dashboard. */
function openAchievementReset(){
 $('#modal-root').innerHTML=`<div class="modal" style="max-width:580px" role="dialog" aria-modal="true" aria-label="Wipe my achievements"><div class="modal-head"><div><div class="eyebrow">ACHIEVEMENT HQ · RESET</div><h2>Wipe my achievements?</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><p class="small" style="line-height:1.8"><strong>This permanently resets ALL your game achievement records and earned Gamerscore.</strong> It also clears your stored game walkthrough checkmarks and guide completion progress so they do not immediately restore your old score. Your games, uploaded HTML files, artwork, statuses, books and other libraries stay untouched. The other person's dashboard is unaffected.${steam?.connected&&steam.sync?' Achievements Steam unlocked come back at the next check, because Steam still has them.':''}</p><p class="small muted">An automatic copy of your current database is saved on this PC before the reset. Close open walkthrough tabs first, and keep a separate full backup before using this.</p><form id="achievement-reset-form"><div class="form-field"><label for="ach-reset-confirm">Type WIPE to confirm</label><input id="ach-reset-confirm" name="confirmation" autocomplete="off" spellcheck="false" required placeholder="WIPE"></div><div class="form-field"><label for="ach-reset-password">Your dashboard password</label><input id="ach-reset-password" name="password" type="password" autocomplete="current-password" required></div><p class="field-error" id="ach-reset-error" role="alert"></p><div class="modal-footer"><button type="button" class="button button-outline" data-close="1">Cancel</button><button type="submit" class="button button-danger" id="ach-reset-submit">Wipe my achievements</button></div></form></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');$('#ach-reset-confirm').focus();
}
async function submitAchievementReset(e){
 e.preventDefault();
 const form=e.target;
 const confirmation=form.querySelector('[name="confirmation"]').value.trim();
 const password=form.querySelector('[name="password"]').value;
 const error=$('#ach-reset-error');
 if(confirmation!=='WIPE'){error.textContent='Type WIPE exactly to continue.';return}
 if(!password){error.textContent='Enter your dashboard password.';return}
 const button=$('#ach-reset-submit');button.disabled=true;button.textContent='Resetting…';error.textContent='';
 try{
  await api('/achievements/reset',{method:'POST',body:JSON.stringify({confirmation,password})});
  closeModal();
  const [items,mine,friends]=await Promise.all([api('/items'),api('/achievements'),api('/friends?friend='+encodeURIComponent(state.friendId))]);
  state.items=items.items.filter(i=>Boolean(names[i.type]));
  state.achievements=mine;state.friends=friends;
  render();toast('Your achievement records and game guide progress have been reset.');
 }catch(ex){error.textContent=ex.message;if(button.isConnected){button.disabled=false;button.textContent='Wipe my achievements'}}
}

/* V7 friend collection browse: filtered, authenticated and read-only. */
function friendLibraryItems(){
 const f=state.friendLibrary;
 let items=(f?.items||[]).filter(i=>
  (state.friendLibraryFilter==='all'||i.type===state.friendLibraryFilter)&&
  (state.friendLibraryStatus==='all'||String(i.status||'Uncategorised')===state.friendLibraryStatus)&&
  (state.friendLibraryGuide==='all'||(state.friendLibraryGuide==='yes'?i.has_walkthrough:!i.has_walkthrough))&&
  (state.friendLibraryRating==='all'||(state.friendLibraryRating==='rated')===(numericGameRating(i.rating)!==null))&&
  (!state.friendLibraryQuery||(i.title+' '+(i.creator||'')+' '+(i.genre||'')+' '+(i.platform||'')+' '+(i.status||'')).toLowerCase().includes(state.friendLibraryQuery.toLowerCase()))
 );
 const sort=state.friendLibrarySort;
 if(sort==='rating')sortByMetric(items,'rating');
 else if(sort==='rating_asc')sortByMetric(items,'rating',true);
 else if(sort==='length_desc')sortByMetric(items,'length');
 else if(sort==='length_asc')sortByMetric(items,'length',true);
 else if(sort==='started')sortByDate(items,'start_date');
 else if(sort==='started_oldest')sortByDate(items,'start_date',true);
 else if(sort==='completed')sortByDate(items,'completed_date');
 else if(sort==='alpha')items.sort((a,b)=>a.title.localeCompare(b.title));
 else if(sort==='year')items.sort((a,b)=>(Number(b.year)||0)-(Number(a.year)||0)||a.title.localeCompare(b.title));
 else if(sort==='progress')items.sort((a,b)=>(b.completion_pct??-1)-(a.completion_pct??-1)||a.title.localeCompare(b.title));
 else if(sort==='oldest')items.sort((a,b)=>String(a.created_at||'').localeCompare(String(b.created_at||''))||a.id-b.id);
 else items.sort((a,b)=>String(b.created_at||'').localeCompare(String(a.created_at||''))||b.id-a.id);
 return items;
}
function friendLibraryPage(){
 const f=state.friendLibrary;
 if(!state.friends||state.friends.failed)return `${heading('Friends','','✦ — FRIENDS —')}<div class="ach-panel">${H(state.friends?.reason||'Loading…')}</div>`;
 if(!(state.friends.friends||[]).some(x=>x.linked))return friendsStart();
 if(!f)return `${heading('Friend dashboard','Read-only collection browser.','✦ — FRIEND VIEW —')}<div class="ach-panel">Loading linked collection…</div>`;
 if(!f.enabled)return `${heading('Friend dashboard','Nothing to show yet.','✦ — FRIEND VIEW —')}<div class="ach-panel">${H(f.reason||'Friends sharing is unavailable.')} <button class="button button-outline" data-to="settings" data-at="friends">Manage friends ↗</button></div>`;
 const types={all:'All',games:'Games',books:'Books',movies:'Movies',shows:'TV shows',...Object.fromEntries((f.own||[]).map(l=>[l.id,l.name]))};
 const items=friendLibraryItems();
 const available=(f.items||[]).filter(i=>state.friendLibraryFilter==='all'||i.type===state.friendLibraryFilter);
 const statuses=[...new Set(available.map(i=>String(i.status||'Uncategorised')))].sort();
 const option=(key,label,value)=>`<option value="${H(key)}" ${value===key?'selected':''}>${H(label)}</option>`;
 const sortOptions=[['added','Recently added'],['alpha','Title A–Z'],['oldest','Oldest added'],['started','Date started: newest'],['started_oldest','Date started: oldest'],['length_desc','Time to complete / pages / length: longest'],['length_asc','Time to complete / pages / length: shortest'],['rating','Star rating: highest'],['rating_asc','Star rating: lowest'],['completed','Recently completed'],['year','Release year'],['progress','Guide completion: highest']];
const card=i=>{
  // Match the native media-card template: same poster ratio, title metadata,
  // status pill, completion details and optional stars. The friend's information
  // remains read-only, and progress is only from verified uploaded guides.
  const attrs={status:i.status||'',status_like:i.status_like||'',creator:i.creator||'',genre:i.genre||'',year:i.year||'',length:i.length||'',completed_date:i.completed_date||'',rating:i.rating||''};
  const peer={type:i.type,title:i.title,attrs};
  const pct=i.type!=='games'||!i.has_walkthrough?null:(byScore()?scorePercent(i.score):null)??(Number.isInteger(i.completion_pct)&&i.completion_pct>=0&&i.completion_pct<=100?i.completion_pct:null);
  const platinum=pct===100;
  const theirs=peerLib(i.type),look=theirs?theirs.look:coverLook(i.type),frame=coverFrame(i.type,look),media=i.cover?coverPicture(`/api/friends/${state.friendLibrary.friend.id}/cover/${Number(i.id)}`,'Cover artwork for '+i.title,i.type,'',look):`<div class="poster-blank">${H(theirs?.icon||emoji[i.type]||'🎮')}<span>${H((theirs?.name||allNames[i.type]||'Collection').toUpperCase())}</span></div>`;
  const subtitle=(state.friendLibraryFilter==='all'?`${theirs?.name||allNames[i.type]||i.type} · `:'')+itemSub(peer);
  return `<button type="button" class="media-card v72-peer-card ${platinum?'platinum-card':''}" data-peer-entry="${Number(i.id)}" aria-label="View ${H(i.title)} in friend's dashboard"><div class="media-poster${frame.cls}"${frame.css}>${media}${platinum?'<span class="platinum-seal">✦ PLATINUM</span>':''}${pct===null||percentsOff()?'':`<div class="poster-metrics">${completionDial(pct,'Completion')}</div>`}</div><div class="media-info"><strong>${H(i.title)}</strong><small>${H(subtitle)}</small>${statusPill(peer)}${i.mine?'<span class="have-it">✓ In your library</span>':''}${completionDetail(peer)}${gameStars(i.rating)}</div></button>`;
 };
 return `${heading(f.friend_name+'’s dashboard','Browse the other person’s saved collection and uploaded HTML walkthroughs. You cannot change their records.','✦ — READ-ONLY COMPANION —')}${friendPicker(state.friends?.friends,f.friend.id)}<div class="v7-peer-tabs">${Object.entries(types).filter(([key])=>key==='all'||(f.items||[]).some(i=>i.type===key)).map(([key,val])=>`<button class="ach-period-button ${state.friendLibraryFilter===key?'selected':''}" data-peer-filter="${key}">${H(val)}</button>`).join('')}</div><div class="v71-friend-toolbar"><label class="v71-peer-search-label">Search<input id="peer-query" type="search" placeholder="Search ${H(f.friend_name)}’s collection…" value="${H(state.friendLibraryQuery)}" aria-label="Search friend collection"></label><label>Status<select id="peer-status">${option('all','All statuses',state.friendLibraryStatus)}${statuses.map(st=>option(st,st,state.friendLibraryStatus)).join('')}</select></label><label>Guides<select id="peer-guide">${option('all','Any guide status',state.friendLibraryGuide)}${option('yes','With walkthrough',state.friendLibraryGuide)}${option('no','Without walkthrough',state.friendLibraryGuide)}</select></label><label>Rating<select id="peer-rating">${option('all','Rated or not',state.friendLibraryRating)}${option('rated','Rated games',state.friendLibraryRating)}${option('unrated','Unrated games',state.friendLibraryRating)}</select></label><label>Sort by<select id="peer-sort">${sortOptions.map(([key,label])=>option(key,label,state.friendLibrarySort)).join('')}</select></label></div><p class="small muted">Showing ${fmt(items.length)} of ${fmt((f.items||[]).length)} entries · Cover completion requires uploaded guide progress. Everything here is read-only.</p><div class="media-grid v72-peer-grid">${items.slice(0,1200).map(card).join('')||'<div class="empty-state">No matches. Try clearing a filter.</div>'}</div>`;
}
async function loadFriendLibrary(){
 try{state.friendLibrary=await api('/friends/library?friend='+encodeURIComponent(state.friendId));if(state.page==='friend-library')render()}
 catch(err){state.friendLibrary={enabled:false,reason:err.message};if(state.page==='friend-library')render()}
}
function openFriendItem(id){
 const i=state.friendLibrary?.items?.find(x=>Number(x.id)===id);if(!i)return;
 const theirs=peerLib(i.type),details=(theirs?peerDetails(theirs,i):[['Status',i.status],['Creator',i.creator],['Genre',i.genre],['Platform',i.platform],['Year',i.year],['Started',labelDate(i.start_date)],['Length',i.length],...(numericGameRating(i.rating)===null?[['Rating',i.rating]]:[])]).filter(([,v])=>v!=null&&String(v).trim());
 $('#modal-root').innerHTML=`<div class="modal" role="dialog" aria-modal="true" aria-label="Read-only collection entry"><div class="modal-head"><div><div class="eyebrow">${H(state.friendLibrary.friend_name)} · READ ONLY</div><h2>${H(i.title)}</h2></div><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><div class="v7-peer-detail"><div>${i.cover?coverPicture(`/api/friends/${state.friendLibrary.friend.id}/cover/${Number(i.id)}`,i.title+' cover',i.type,'',theirs?theirs.look:coverLook(i.type)):`<div class="poster-blank">${H(theirs?.icon||'🎮')}</div>`}</div><div>${gameStars(i.rating)}<div class="detail-attrs">${details.map(([k,v])=>`<div><span>${H(k)}</span><strong>${H(v)}</strong></div>`).join('')}</div>${i.score?`<p><strong>${fmt(i.score.earned)} / ${fmt(i.score.total)} G</strong> · ${Math.round(100*i.score.earned/i.score.total)}% of guide Gamerscore</p>`:''}${i.notes?`<p class="small">${txt(i.notes)}</p>`:''}${i.has_walkthrough?`<p><a class="button button-primary" href="/friends-walkthrough/${state.friendLibrary.friend.id}/${Number(i.id)}" target="_blank" rel="noopener noreferrer">View their walkthrough ↗</a></p>`:i.type==='games'?'<p class="small muted">No HTML walkthrough uploaded.</p>':''}<p class="small muted">Read-only access. Nothing you do here can modify the other person’s game progress.</p></div></div><div class="modal-footer">${i.mine?'<span class="have-it">✓ In your library</span>':''}<button type="button" class="button button-outline" data-close="1">Close</button>${names[i.type]?`<button type="button" class="button button-primary" data-copy-friend="${Number(i.id)}">${i.mine?'Fill in what I’m missing':'＋ Add to mine'}</button>`:''}</div></div>`;
 $('#modal-root').classList.remove('hidden');$('#modal-root').setAttribute('aria-hidden','false');
}
$('#content').addEventListener('input',e=>{if(e.target?.id==='peer-query'){const target=e.target;state.friendLibraryQuery=target.value;const cursor=target.selectionStart;render();const next=$('#peer-query');if(next){next.focus();if(cursor!==null)next.setSelectionRange(cursor,cursor)}}});
