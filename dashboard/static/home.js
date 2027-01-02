/* Your Media Dashboard: the home page. It's made of blocks: each can be switched off and moved under "Arrange this page", and what's off isn't
   looked up. The current rotation is in rotation.js. Loaded before app.js; everything here runs once app.js has started. */
'use strict';
// In the order they come in, until somebody moves them.
const BLOCKS={
 welcome:['Welcome picture',()=>true,()=>homeWelcome()],totals:['Totals',()=>true,()=>homeTotals()],rotation:['Current Rotation',()=>true,()=>homeCurrentRotation()],upnext:['Up next',()=>true,()=>upNextShelf()],
 challenges:['Your challenges',()=>true,()=>`<div id="rooms-home">${challengesHome()}</div>`],friends:['Friends',()=>feature('friends'),()=>`<div id="friends-home-slot">${friendHome()}</div>`],unlocks:['Latest unlocks',()=>feature('achievements')||feature('friends'),()=>latestHome()],
 quote:['Quote of the day',()=>true,()=>quoteCard()],memory:['Memory of the day',()=>true,()=>memoryCard()],months:['Completions by month',()=>true,()=>completionChart()],genres:['Favourite genres',()=>true,()=>homeGenres()],recent:['Recently finished',()=>true,()=>homeRecent()]};
function homeBlocks(){
 const kept=(state.profile.home||[]).filter(b=>BLOCKS[b.key]).map(b=>({...b})),all=Object.keys(BLOCKS);
 for(const key of all)if(!kept.some(b=>b.key===key)){const before=all.slice(0,all.indexOf(key)).reverse().find(k=>kept.some(b=>b.key===k));kept.splice(before?kept.findIndex(b=>b.key===before)+1:0,0,{key,off:false})}
 return kept.filter(b=>BLOCKS[b.key][1]());
}
// Entries in these categories stay off the home page. Nowhere else, and they still count in the totals and the charts.
const atHome=i=>{const away=state.profile.home_hide;return !away?.length||!categoriesOf(i).some(c=>away.some(a=>a.toLowerCase()===c.toLowerCase()))},ownAtHome=g=>g.p.id!=='self'||(i=>!i||atHome(i))(state.items.find(i=>i.id===Number(g.game.id)));
const homeHas=key=>homeBlocks().some(b=>b.key===key&&!b.off);
async function saveHome(blocks){
 const away=(state.profile.home||[]).filter(b=>BLOCKS[b.key]&&!BLOCKS[b.key][1]());
 applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({home:blocks&&[...blocks,...away]})}));
}
const arrangeButton=()=>'<button type="button" class="button button-outline home-arrange" data-home-arrange>Arrange<span class="wide"> this page</span></button>';

function home(){
 const on=homeBlocks().filter(b=>!b.off).map(b=>b.key),first=on[0]==='welcome',out=[];
 const news=`<div id="news-banner">${newsBanner()}</div><div id="backup-news">${backupBanner()}</div><div id="watched-news">${watchedBanner()}</div><div id="favour-news">${favourBanner()}</div>${phoneBanner()}<div id="club-banner">${clubBanner()}${rooms.data?roomBanner():''}</div><div id="mate-banner">${mateBanner()}</div><div id="steam-new">${steamNewBanner()}</div><div id="map-banner">${mapBanner()}</div>${sampleBanner()}${undatedBar()}`;
 // Two half blocks next to each other share a row. One by itself takes all of it.
 for(let n=0;n<on.length;n++){const half=k=>k==='genres'||k==='recent',k=on[n];if(half(k)&&half(on[n+1])){out.push(`<div class="two-col"><div>${BLOCKS[k][2]()}</div><div>${BLOCKS[on[n+1]][2]()}</div></div>`);n++}else out.push(BLOCKS[k][2]())}
 // The button to arrange it all sits next to the heading of Current Rotation. Without that one on the page, it's at the end.
 const html=first?out[0]+news+out.slice(1).join(''):news+(out.join('')||'<section class="panel seek-none"><h2>Everything is switched off</h2><p>Press <b>Arrange this page</b> to choose what you’d like to see here.</p></section>');
 return html.includes('data-home-arrange')?html:`${html}<div class="home-end">${arrangeButton()}</div>`;
}
function homeWelcome(){const games=TYPES().length===1&&names.games;return `<div class="hero hero-games">${heroMosaic()}<div class="hero-copy"><div class="eyebrow">✦ &nbsp; ${games?'PLAY / PROGRESS / ACHIEVE':'PLAY / READ / WATCH'}</div><h1>Welcome home,<br>${H(state.profile.name)}<span class="hero-accent">.</span></h1><p>${games?'Every game, every achievement, every challenge. Your gaming world, all in one place.':'Every game played, page turned and story watched. All together in one beautiful place.'}</p></div></div>`}
const homeTotals=()=>`<div class="stat-grid">${TYPES().map(t=>`<button type="button" class="stat-card stat-link" data-finished="${t}"><span class="stat-icon">${typeMark(t)}</span><span><strong>${fmt(totals(t).filter(isCompleted).length)}</strong><small>${H(doneWords(t))}</small></span></button>`).join('')}</div>`;
const homeGenres=()=>`${section('Your favourite genres','Based on completed titles')}<div class="panel"><h3>The stories you love</h3><p class="panel-caption">Most represented genres in your finished collection</p>${genreBars(state.items)}</div>`;
function homeRecent(){const recent=state.items.filter(i=>isCompleted(i)&&cardDate(i)&&atHome(i)).sort((a,b)=>cardDate(b).localeCompare(cardDate(a))).slice(0,5);return `${section('Recently finished','The latest additions to your completed list')}<div class="panel">${recent.length?`<div class="recent-list">${recent.map(drawRecent).join('')}</div>`:'<p class="small muted">Your recent entries will appear here.</p>'}</div>`}
const seeAll=(attr,label='See all →')=>`<button type="button" class="subtle-link see-all" ${attr}>${label}</button>`;

// ---- challenges, with the championships in the same row
const canDuel=f=>Boolean(feature('achievements')&&f?.enabled&&f.friend?.tracks_achievements);
const clubAtHome=c=>!clubOver(c)&&!(state.profile.feed?.away||[]).includes(c.id);
function duelCard(f){
 const mine=f.self.earned||0,gap=mine-(f.friend.earned||0);
 return `<button type="button" class="club-card" data-duel-open><span class="club-pic" aria-hidden="true">${mark('trophy')}</span><b>You vs ${H(f.friend.name)}</b><small>Championship · every day, week, month and year</small><span>${gap?gap>0?'You’re in the lead':`${H(f.friend.name)} leads`:'You’re level'}</span></button>`;
}
function challengesHome(){
 const first=state.profile.feed?.who,cups=joined().filter(clubAtHome).sort((a,b)=>(b.id===first)-(a.id===first)),live=rooms.data?roomsIn().filter(r=>r.home&&!r.over):[],cards=[...live.map(roomCard),...cups.map(clubCard),...(canDuel(state.friends)?[duelCard(state.friends)]:[])];
 return cards.length?`${section('Your challenges','How you’re getting on',seeAll('data-to="championships"'))}<div class="club-cards room-home">${cards.slice(0,6).join('')}</div>`:'';
}

// ---- friends: pick one, and see who's ahead, what they finished last, and what they unlocked last
function friendHome(){
 const f=state.friends;if(!f?.enabled)return '';
 const them=f.friend,people=(f.friends||[]).filter(x=>x.linked),done=feedFinished(f.feed?.friend)[0],got=them.tracks_achievements?latestDatedEntry(them.achievements||[]):null,both=them.tracks_achievements&&f.self?.tracks_achievements,gap=Math.round(((them.earned||0)-(f.self?.earned||0))*1000)/1000;
 const fact=(k,v,when='')=>`<div><dt>${k}</dt><dd>${v}${when?`<small>${H(when)}</small>`:''}</dd></div>`;
 return `${section('Friends','Pick one, and see how you compare',seeAll('data-to="friend-library"',`See ${H(them.name)}’s page →`))}<div class="friend-picker" role="group" aria-label="Friends">${people.map(x=>`<button type="button" class="friend-pick ${x.id===them.id?'selected':''}" data-friend-pick="${x.id}" aria-pressed="${x.id===them.id}"><img src="${H(x.avatar)}" alt="">${H(x.name)}${x.online?'<span class="online-dot" title="Online"></span>':''}</button>`).join('')}</div>
 <dl class="panel friend-facts">${both?gap?fact(gap>0?'Ahead by':'You’re ahead by',`${fmt(Math.abs(gap))} G`):fact('Gamerscore','You’re level'):''}${fact('Last finished',done?H(done.title):'Nothing yet',done?latestDay(localDay(done.date)):'')}${them.tracks_achievements?fact('Last unlocked',got?`${H(got.achievement||got.title)}${got.points?`, ${fmt(got.points)} G`:''}`:'Nothing yet',got?[got.title,latestDay(localDay(got.date))].join(', '):''):''}</dl>`;
}
const latestHome=()=>`<div id="latest-home">${latestHomeBody()}</div>`;
function latestHomeBody(){
 const groups=latest.people?latestGroups().filter(ownAtHome).slice(0,3):null;if(groups&&!groups.length)return '';
 return `${section(latestName(),'What you’ve all been up to',seeAll('data-to="unlocks"'))}<div id="latest-rows">${groups?`<div class="latest-box">${groups.map(g=>latestRow(g,true)).join('')}</div>`:latestWait}</div>`;
}

// ------------------------------------------------------------------ Arrange this page
function homeAway(){
 const away=state.profile.home_hide||[],all=everyCategory(),gone=away.filter(a=>!all.some(c=>c.name.toLowerCase()===a.toLowerCase())),n=state.items.filter(i=>!atHome(i)).length;
 if(!all.length&&!gone.length)return '<p class="small muted home-away-none">Want to keep some things off this page? Put them in a category under <b>My categories</b>, and you can hide that here.</p>';
 return `<details class="home-away" ${away.length?'open':''}><summary><b>Hide by category</b> <small id="home-away-n">${homeAwaySay(n,away.length)}</small></summary><div class="bulk-out" role="group" aria-label="Hide by category">${[...all.map(c=>[c.name,c.items.length]),...gone.map(g=>[g,0])].map(([name,many])=>`<label class="tick"><input type="checkbox" data-home-away="${H(name)}" ${away.some(a=>a.toLowerCase()===name.toLowerCase())?'checked':''}><span>${ownIcon(name)}${H(name)} (${fmt(many)})</span></label>`).join('')}</div><p class="small muted">What’s in the ones you tick isn’t shown on your home page. It stays in your libraries, and still counts in the totals and charts. If you gave a category a row of its own in Current Rotation, that row stays.</p></details>`;
}
const homeAwaySay=(n,many)=>many?`${entries(n)} hidden`:'Nothing is hidden';
function homeDialog(){
 openModal(`<div class="modal deck-modal home-modal" role="dialog" aria-modal="true" aria-labelledby="home-title"><div class="modal-head"><h2 id="home-title">Arrange your home page</h2><button type="button" class="close-modal" data-close="1" aria-label="Close">×</button></div><p>Drag to move. Switch off what you don’t want.</p>
 <ul class="sort-list flips" data-sort="home">${homeBlocks().map(b=>`<li data-block="${b.key}" class="${b.off?'off':''}"><button type="button" class="grip" data-grip aria-label="Move ${H(BLOCKS[b.key][0])}. Use the arrow keys, or drag.">⠿</button><label for="flip-${b.key}"><b>${H(b.key==='unlocks'?latestName():BLOCKS[b.key][0])}</b></label>${b.key==='rotation'?'<button type="button" class="subtle-link" data-deck-arrange>Which ones</button>':''}<input type="checkbox" role="switch" class="flip" id="flip-${b.key}" data-block-on="${b.key}" ${b.off?'':'checked'}></li>`).join('')}</ul>${homeAway()}
 <div class="field-error" role="alert"></div><div class="make-actions"><button type="button" class="button button-primary" data-close="1">Done</button><button type="button" class="subtle-link" data-home-usual>Put everything back</button></div></div>`);
}
document.addEventListener('click',e=>{
 const hit=s=>e.target.closest?.(s);
 if(hit('[data-home-arrange]')){homeDialog();$('.home-modal .flip')?.focus()}
 else if(hit('[data-home-usual]'))rowSaved(saveHome(null),()=>{homeDialog();$('[data-home-usual]')?.focus()});
 else if(hit('#to-top')){window.scrollTo({top:0,behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'});$('#content').querySelector('h1,button,a')?.focus?.({preventScroll:true})}
});
document.addEventListener('change',e=>{if(e.target.dataset?.homeAway===undefined)return;const list=[...document.querySelectorAll('[data-home-away]:checked')].map(x=>x.dataset.homeAway);
 rowSaved(api('/profile',{method:'POST',body:JSON.stringify({home_hide:list})}).then(applyProfile),()=>{const s=$('#home-away-n');if(s)s.textContent=homeAwaySay(state.items.filter(i=>!atHome(i)).length,list.length)})});
document.addEventListener('change',e=>{const key=e.target.dataset?.blockOn;if(!key)return;const on=e.target.checked;e.target.closest('li').classList.toggle('off',!on);rowSaved(saveHome(homeBlocks().map(b=>b.key===key?{...b,off:!on}:b)).then(()=>{if(on&&(key==='unlocks'||key==='friends'))loadFriends()}))});
// A way back up, on any page that's longer than a screen.
let topTimer=0;
const topShows=()=>{topTimer=0;const b=document.getElementById('to-top');if(b)b.hidden=!(scrollY>innerHeight&&!document.getElementById('app').classList.contains('hidden')&&!document.body.classList.contains('picking'))};
addEventListener('scroll',()=>{topTimer||=requestAnimationFrame(topShows)},{passive:true});addEventListener('resize',topShows);
