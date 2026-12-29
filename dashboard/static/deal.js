/* Your Media Dashboard: "Deal me a guide". Names for a game come from its pack, Wikipedia, a page you paste or you; the dares and the dealing are in packs.py. */
'use strict';
const DARES={challenge:'Challenge',side:'Side quest',collect:'Collecting',build:'Levelling',online:'Online'};
const FACTS=[['levels','Levels, missions or chapters','La Roca\nThe Battlements\nThe Footpath','In order, one on each line'],['bosses','Bosses or rivals','Le Rauxe @2\nRed Tail @13\nOmar !','@2 means it’s in the second level. ! marks the last boss'],['collect','Things to collect','gems x9\ntreasure','How many there are, if you know'],['weapons','Weapons or tools','pistol\nsword','Without “the” or “a”'],['powers','Moves or powers','the double jump','As you’d say it: “without using the double jump”'],['enemies','Enemies','pirates\nguards','The annoying ones'],['friends','Friends','','Anyone who helps you'],['places','Places','','Towns, regions, tracks or cities']];
const dealFacts=()=>({...own.facts,title:own.facts.title||own.game,platform:own.platform});
const looked=()=>own.found!==''||FACTS.some(([k])=>own.facts[k]?.trim());
const factCount=k=>(own.facts[k]||'').split('\n').filter(x=>x.trim()).length;

function dealFound(){
 const has=[[factCount('levels'),own.facts.part||'level'],[factCount('bosses'),'boss'],[(own.facts.dares||'').split('\n').filter(Boolean).length,'dare of its own']].filter(([n])=>n).map(([n,w])=>`${fmt(n)} ${n===1?w:w==='boss'?'bosses':w==='dare of its own'?'dares of its own':w+'s'}`).join(', ');
 if(own.found==='pack')return `<div class="make-note good"><b>✓ There’s a pack for ${H(own.facts.title||own.game)}${has?`: ${H(has)}`:''}</b><p>Packs are written with an AI’s help and may have mistakes. Change anything that’s wrong.</p></div>`;
 if(own.found==='file')return `<div class="make-note good"><b>✓ Pack opened${has?`: ${H(has)}`:''}</b><p>Have a look through it before you deal.</p></div>`;
 if(own.found==='wikipedia')return `<div class="make-note"><b>No pack yet, but Wikipedia knows it</b><p>These were picked out of <a href="${H(own.link)}" target="_blank" rel="noopener noreferrer">its article ↗</a> by rules, so <b>check them</b>. Some will be wrong${own.count?`. It says there are ${fmt(own.count)} ${H((own.facts.part||'level')+'s')}, but not always what they’re called`:''}. A few real names make a much better guide.</p></div>`;
 if(own.found==='none')return `<div class="make-note"><b>Nothing found for that one</b><p>Choose what kind of game it is, and add any names you know. Even three make a difference.</p></div>`;
 return '';
}
function kindPills(f,kinds){
 const all=`<div class="genre-pills">${ownInfo.genres.map(g=>`<label><input type="checkbox" name="deal-kind" value="${g.id}" ${kinds.includes(g.id)?'checked':''}><span>${H(g.name)}</span></label>`).join('')}</div>`,now=ownInfo.genres.filter(g=>kinds.includes(g.id)).map(g=>g.name).join(', ');
 return (own.found==='pack'||own.found==='file')&&now?`<details class="deal-names"><summary>What kind of game it is <span class="soft">${H(now)}</span></summary>${all}</details>`:`<p class="tick-title">What kind of game is it? <span class="soft">Up to four</span></p>${all}`;
}
function dealSource(){
 const f=own.facts,kinds=f.kinds||[],search=`https://www.google.com/search?q=${encodeURIComponent(`${own.game.trim()} list of levels and bosses`)}`;
 return `<p>Type the game’s name above and press <b>Look it up</b>. Then you’re dealt a guide full of dares. Swap the ones you don’t fancy. <b>No AI needed.</b></p>
 <div class="make-actions"><button type="button" class="button ${looked()?'button-outline':'button-primary'}" id="deal-look">Look it up</button><label class="button button-outline file-button">Open a pack file<input type="file" id="deal-file" accept=".txt,text/plain" hidden></label></div>
 ${dealFound()}
 ${looked()?`${kindPills(f,kinds)}
 <details class="deal-names" ${own.found!=='pack'&&own.found!=='file'||own.showNames?'open':''}><summary>The names in it${factCount('levels')+factCount('bosses')?` <span class="soft">${fmt(FACTS.reduce((n,[k])=>n+factCount(k),0))} so far</span>`:''}</summary>
  <div class="fact-grid">${FACTS.map(([k,l,p,t])=>`<div class="form-field"><label for="fact-${k}">${l}</label><textarea id="fact-${k}" data-fact="${k}" rows="${k==='levels'||k==='bosses'?5:3}" spellcheck="false" placeholder="${H(p).replace(/\n/g,'&#10;')}">${H(f[k]||'')}</textarea><small class="muted">${t}</small></div>`).join('')}</div>
  <details class="deal-paste" ${own.paste?'open':''}><summary>Get the names from a web page</summary><ol class="help-steps"><li><span class="help-num">1</span><div><strong>Find a page</strong><p><a href="${H(search)}" target="_blank" rel="noopener noreferrer">Search the web for it ↗</a> and open one that lists the levels or bosses.</p></div></li><li><span class="help-num">2</span><div><strong>Copy all of it</strong><p>Press <b>Ctrl + A</b>, then <b>Ctrl + C</b>. No need to tidy it up.</p></div></li><li><span class="help-num">3</span><div><strong>Paste it here</strong><textarea id="deal-paste" rows="5" spellcheck="false" aria-label="Paste the page">${H(own.paste)}</textarea><button type="button" class="button button-outline" id="deal-read">Pick out the names</button></div></li></ol><p class="small muted">It stays on your PC, and only the names are kept. Do it again with another page to fill in what’s missing.</p></details>
  <p class="small muted">Good names? <button type="button" class="subtle-link" id="deal-pack">Save them as a pack</button>, then ${ext('https://github.com/TomWhite95/YourMediaDashboard/issues/new?template=share-a-pack.yml','share it')} so nobody else has to do this game again.</p></details>
 <div class="make-actions"><button type="button" class="button button-primary" id="deal-start">${own.hand.length||own.rows.some(r=>r.dare)?'Deal a fresh guide':'Deal me a guide'}</button></div>`:''}
 <div id="deal-hand">${dealHand()}</div>`;
}
// Every dare you're dealt is in the guide from the start. Its row in the list is the real one; the card shows it, and goes along with what you do there.
const dareRow=c=>own.rows.find(r=>r.dare===c.dare&&!r.sealed),dareIn=c=>Boolean(dareRow(c)?.on);
// Untouched: in the guide, as it was dealt. Those are swapped by a new hand; what you made harder or changed yourself stays.
const untouched=c=>{const r=dareRow(c);return !r||!r.on||!c.up&&r.title===c.title&&r.desc===c.desc};
function dealHand(){
 if(!own.hand.length)return '';
 const inside=own.hand.filter(dareIn).length;
 return `<div class="hand-top"><p class="tick-title">Your dares <span class="soft">${inside===own.hand.length?`All ${fmt(inside)} are`:`${fmt(inside)} of ${fmt(own.hand.length)} are`} in your guide</span></p><div class="make-actions"><button type="button" class="button button-outline" data-deal="new">Deal me a new hand</button><button type="button" class="button button-outline" data-deal="more">Deal me 8 more</button><button type="button" class="button button-outline" data-deal="seal">${mark('spark')} Add 5 sealed ones</button></div></div>
 <ul class="hand">${own.hand.map((c,n)=>{const on=dareIn(c),r=dareRow(c),name=H(r?.title||c.title);return `<li class="dare dare-${c.kind} ${c.up?'harder':''} ${on?'':'left'}"><span class="dare-kind">${on?DARES[c.kind]+(c.up||c.worth===3?' · big':c.worth===1?' · quick':''):'Not in your guide'}</span><b>${name}</b><p>${H(r?.desc||(c.up?c.hard:c.desc))}</p><div class="dare-tools">${on?`<button type="button" data-deal="swap" data-n="${n}" aria-label="Swap ${name}">Swap</button>${c.hard?`<button type="button" data-deal="hard" data-n="${n}" aria-pressed="${!!c.up}" aria-label="${c.up?'Make it easier':'Make it harder'}: ${name}">${c.up?'Easier':'Harder'}</button>`:''}<button type="button" data-deal="out" data-n="${n}" aria-label="Take out ${name}">Take out</button>`:`<button type="button" class="keep" data-deal="in" data-n="${n}" aria-label="Put in ${name}">Put it in</button><button type="button" data-deal="swap" data-n="${n}" aria-label="Swap ${name}">Swap</button>`}</div></li>`}).join('')}</ul><p class="small muted">Sealed ones stay secret, even from you. They open one by one as you play.</p>`;
}
function funMeter(){
 const c=own.check;if(!c||!c.label||!own.rows.some(r=>r.on))return '';
 const dares=own.from!=='deal'&&c.score<85,sealable=own.rows.filter(r=>r.on).length>=12&&!own.rows.some(r=>r.sealed)&&own.rows.some(r=>r.dare);
 return `<div class="fun"><div class="fun-top"><b>${H(c.label)}</b><meter min="0" max="100" low="35" high="60" optimum="100" value="${c.score}" aria-label="How fun it looks">${c.score} of 100</meter></div>${c.notes.length?`<ul>${c.notes.map(n=>`<li>${H(n)}</li>`).join('')}</ul>`:''}${dares||c.dull>3||sealable?`<div class="make-actions">${dares?'<button type="button" class="button button-outline" data-deal="tab">Deal me some dares</button>':''}${c.dull>3?'<button type="button" class="button button-outline" data-deal="spice">Turn the numbered ones into milestones</button>':''}${sealable?'<button type="button" class="button button-outline" data-deal="seal">'+mark('spark')+' Add 5 sealed ones</button>':''}</div>`:''}</div>`;
}
// The button you pressed keeps the focus, also when the points are worked out a moment later.
const redrawHand=()=>{keepBuild();const box=$('#deal-hand');if(!box)return;const at=box.contains(document.activeElement)&&document.activeElement.dataset;box.innerHTML=dealHand();if(at&&at.deal)(box.querySelector(`[data-deal="${at.deal}"]${at.n===undefined?'':`[data-n="${at.n}"]`}`)||box.querySelector(`[data-n="${at.n}"]`))?.focus({preventScroll:true})};
const asRow=c=>({id:'',title:c.title,desc:c.up?c.hard:c.desc,kind:c.kind,worth:c.up?Math.min(3,c.worth+1):c.worth,on:true,mine:true,why:'',parts:[],missable:false,hidden:false,win:false,api:'',ref:'',official:null,points:0,dare:c.dare,about:c.about||{}});
// A dare about one level goes just after it. The rest are spread along the way, and never after the end.
function placeRow(r){
 const level=r.about?.level,at=level?own.rows.findLastIndex(x=>x.about?.level===level):-1,end=own.rows.findIndex(x=>x.win&&x.on),last=end<0?own.rows.length:end;
 own.rows.splice(at>=0&&(end<0||at<end)?at+1:Math.floor(Math.random()*(last+1)),0,r);
}
const dealAsk=(what,extra={})=>ownAsk('deal',{what,facts:dealFacts(),used:own.used,seed:own.seed,...extra});
async function lookUp(){
 readOwn();const r=await ownAsk('facts');own.found=r.found||'none';own.link=r.link||'';own.count=r.count||0;own.hand=[];own.used=[];own.showNames=false;
 own.facts=r.form||{title:own.game,kinds:[]};if(r.form?.platform&&!own.platform.trim())own.platform=r.form.platform;if(r.why)toast(r.why,true);keepBuild();render();
}
async function dealStart(){
 readOwn();if(own.rows.length&&!confirm('Deal a fresh guide? The list you have now is replaced.'))return;
 own.seed=Math.floor(Math.random()*2**31);own.used=[];const r=await dealAsk('start',{n:9,count:own.count});
 Object.assign(own,{rows:r.rows,hand:r.cards,used:r.used,check:r.check,code:'',appid:0,official:false,byPoints:false,show:'in',edit:-1});r.cards.forEach(c=>placeRow(asRow(c)));ownDone=null;keepBuild();render();await recount();
 toast(r.rows.length?`${fmt(r.rows.length)} from the game itself, and ${fmt(r.cards.length)} dares. All in your guide`:`${fmt(r.cards.length)} dares, all in your guide`);$('#deal-hand')?.scrollIntoView({behavior:'smooth',block:'start'});setTimeout(matchSteam,200);
}
function dealClick(e){
 const hit=s=>e.target.closest(s);let b;
 const work=(b,run)=>{busyButton(b,async()=>{const box=$('#own-error');if(box)box.textContent='';try{await run()}catch(err){ownFail(err)}});return true};
 if(b=hit('#deal-look'))return work(b,lookUp);
 if(b=hit('#deal-start'))return work(b,dealStart);
 if(b=hit('#deal-read'))return work(b,async()=>{readOwn();own.showNames=true;const r=await ownAsk('facts/read',{facts:dealFacts(),text:own.paste});own.facts=r.form;own.paste='';if(r.count)own.count=r.count;keepBuild();render();const got=[r.levels&&`${fmt(r.levels)} level names`,r.bosses&&`${fmt(r.bosses)} ${r.bosses===1?'boss':'bosses'}`].filter(Boolean).join(' and ');toast(got?`Found ${got}. Check them`:r.same?`Nothing new, but ${fmt(r.same)} of your names were there too`:`It has ${fmt(r.count)} numbered levels, but no names`)});
 if(b=hit('#deal-pack'))return work(b,async()=>{readOwn();const r=await ownAsk('pack',{facts:dealFacts(),signed:confirm('Put your gamertag in it, so people know who made it?')}),a=document.createElement('a'),u=URL.createObjectURL(new Blob([r.text],{type:'text/plain'}));a.href=u;a.download=r.file;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000);toast('Saved to your downloads')});
 if(!(b=hit('[data-deal]')))return false;
 const act=b.dataset.deal,n=+b.dataset.n;
 if(act==='tab'){readOwn();own.from='deal';keepBuild();render();$('#own-source')?.scrollIntoView({behavior:'smooth',block:'start'});return true}
 const back=(a,k=n)=>(document.querySelector(`[data-deal="${a}"][data-n="${k}"]`)||document.querySelector(`[data-n="${k}"][data-deal]`)||document.querySelector('[data-deal="more"]'))?.focus(),done=()=>{ownDone=null;own.edit=-1;redrawHand();redrawOwn();return recount()};
 const drop=c=>{const at=own.rows.indexOf(dareRow(c));if(at>=0)own.rows.splice(at,1)},put=c=>{const r=dareRow(c);if(r){r.on=true;r.mine=true;r.why=''}else placeRow(asRow(c))};
 if(act==='hard'){const c=own.hand[n],r=dareRow(c);c.up=!c.up;if(r)Object.assign(r,{desc:c.up?c.hard:c.desc,worth:c.up?Math.min(3,c.worth+1):c.worth});done();back('hard');return true}
 if(act==='in'){put(own.hand[n]);done();back('out');return true}
 if(act==='out'){const r=dareRow(own.hand[n]);Object.assign(r,{on:false,mine:true,why:''});done();back('in');return true}
 readOwn();
 if(act==='swap')return work(b,async()=>{const r=await dealAsk('hand',{n:1});drop(own.hand[n]);own.hand[n]=r.cards[0];own.used=[...own.used,...r.used];placeRow(asRow(r.cards[0]));done();back('swap')});
 if(act==='new'||act==='more')return work(b,async()=>{const go=act==='new'?own.hand.filter(untouched):[];if(act==='new'&&!go.length)throw Error('You’ve changed all of these, so they stay. Press Deal me 8 more for new ones.');const r=await dealAsk('hand',{n:act==='new'?go.length:8});go.forEach(drop);own.hand=[...own.hand.filter(c=>!go.includes(c)),...r.cards];own.used=[...own.used,...r.used];r.cards.forEach(c=>placeRow(asRow(c)));done();toast(act==='new'?`${fmt(r.cards.length)} new ${r.cards.length===1?'dare':'dares'} in your guide${own.hand.length>r.cards.length?'. The ones you changed stay':''}`:`${fmt(r.cards.length)} more in your guide`)});
 if(act==='seal')return work(b,async()=>{const r=await dealAsk('sealed',{n:5});if(!r.rows.length)throw Error('There aren’t enough dares left in the deck for that. Choose another kind of game to get more.');own.used=[...own.used,...r.used];const end=()=>{const i=own.rows.findIndex(x=>x.win&&x.on);return i<0?own.rows.length:i};r.rows.forEach(x=>{x.id='';own.rows.splice(Math.round(end()*x.sealed/100),0,x)});ownDone=null;redrawHand();redrawOwn();await recount();toast(`${fmt(r.rows.length)} sealed achievements added. No peeking`)});
 if(act==='spice')return work(b,async()=>{const r=await ownAsk('spice',{rows:own.rows});own.rows=r.rows;own.check=r.check;redrawOwn()});
 return false;
}
document.addEventListener('change',e=>{
 const t=e.target;if(!t.closest?.('#own'))return;
 if(t.name==='deal-kind'){const on=[...document.querySelectorAll('[name="deal-kind"]:checked')].map(x=>x.value),was=(own.facts.kinds||[]).filter(k=>on.includes(k));own.facts.kinds=[...was,...on.filter(k=>!was.includes(k))];if(own.facts.kinds.length>4){t.checked=false;own.facts.kinds=own.facts.kinds.filter(k=>k!==t.value);toast('Four is the most')}keepBuild()}
 else if(t.id==='deal-file'&&t.files[0]){const file=t.files[0];t.value='';if(file.size>400000)return toast('That’s too big to be a pack.',true);file.text().then(pack=>ownAsk('facts',{pack})).then(r=>{own.facts=r.form;own.found='file';own.hand=[];own.used=[];own.count=0;own.showNames=true;if(r.form.title)own.game=r.form.title;if(r.form.platform)own.platform=r.form.platform;keepBuild();render()}).catch(ownFail)}
});
