'use strict';
const key=decodeURIComponent(location.hash.slice(1));history.replaceState(null,'','/');
const $=s=>document.querySelector(s);
// The card is recreated for every page, so old listeners never pile up. This always finds the current one.
const stageEl=()=>$('#stage');
const H=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
async function api(path,body=null){
 const r=await fetch('/api/'+path,{method:'POST',headers:{'X-Key':key,'Content-Type':'application/json'},body:JSON.stringify(body)});
 const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'Something went wrong. Close this window and open Your Media Dashboard again.');return j;
}
let glyphs={},info={},step=0,freshStart=false;
// The currencies Steam sells in. The same list as wishlist/lib/currency.ts; a test compares them.
const CURRENCIES=[['AUD','Australian dollar'],['BRL','Brazilian real'],['GBP','British pound'],['CAD','Canadian dollar'],['CLP','Chilean peso'],['CNY','Chinese yuan'],['COP','Colombian peso'],['CRC','Costa Rican colón'],['EUR','Euro'],['HKD','Hong Kong dollar'],['INR','Indian rupee'],['IDR','Indonesian rupiah'],['ILS','Israeli shekel'],['JPY','Japanese yen'],['KZT','Kazakhstani tenge'],['KWD','Kuwaiti dinar'],['MYR','Malaysian ringgit'],['MXN','Mexican peso'],['TWD','New Taiwan dollar'],['NZD','New Zealand dollar'],['NOK','Norwegian krone'],['PEN','Peruvian sol'],['PHP','Philippine peso'],['PLN','Polish złoty'],['QAR','Qatari riyal'],['SAR','Saudi riyal'],['SGD','Singapore dollar'],['ZAR','South African rand'],['KRW','South Korean won'],['CHF','Swiss franc'],['THB','Thai baht'],['AED','UAE dirham'],['UAH','Ukrainian hryvnia'],['UYU','Uruguayan peso'],['USD','US dollar'],['VND','Vietnamese dong']];
function likelyCurrency(){
 const zone=Intl.DateTimeFormat().resolvedOptions().timeZone||'',by={'Europe/London':'GBP','Europe/Warsaw':'PLN','Europe/Zurich':'CHF','Europe/Oslo':'NOK','Europe/Kyiv':'UAH','Europe/Kiev':'UAH','Asia/Tokyo':'JPY','Asia/Seoul':'KRW','America/Toronto':'CAD','America/Vancouver':'CAD','America/Sao_Paulo':'BRL','America/Mexico_City':'MXN','Asia/Kolkata':'INR','Asia/Calcutta':'INR','Asia/Singapore':'SGD','Pacific/Auckland':'NZD','Africa/Johannesburg':'ZAR'};
 return by[zone]||(zone.startsWith('Australia/')?'AUD':zone.startsWith('Europe/')?'EUR':'USD');
}
const pick={name:'',gamertag:'',avatar:'',libraries:['games','books','movies','shows'],achievements:null,friends:null,friend_url:'',open_port:false,friend_way:'theirs',overlay:null,gamevault:null,guide:{type:'creators-vision',voice:'creators-vision'},ports:{},autostart:true,shortcut:true,keys:{steamgriddb:'',tmdb:'',steamindex:''}};

// ---- the letter icon, drawn the same way as the dashboard's
function letterOf(name){for(const c of name.normalize('NFKD').toUpperCase()){if(/^[A-Z0-9]$/.test(c))return c;if(/[\p{L}\p{N}]/u.test(c))break}return 'star'}
function icon(letter){const [d,w]=glyphs[letter]||glyphs.star;return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" aria-hidden="true"><rect x="2" y="2" width="60" height="60" rx="15" fill="#355645"/><rect x="11" y="17" width="25" height="35" rx="4" fill="#C2D6CA" transform="rotate(-12 23.5 34.5)"/><rect x="23" y="13" width="27" height="37" rx="4" fill="#FECDC3" transform="rotate(10 36.5 31.5)"/><rect x="20" y="17.5" width="25" height="34" rx="4" fill="#FDF7ED" stroke="#355645" stroke-width="1.4"/><path d="${d}" fill="none" stroke="#355645" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/><circle cx="51" cy="13" r="5" fill="#F7DEB6"/></svg>`}
const owner=name=>name+(/s$/i.test(name)?'’':'’s');
let shownLetter='';
function brand(sub){
 const letter=pick.name?letterOf(pick.name):'star';
 if(letter!==shownLetter){shownLetter=letter;const svg=icon(letter);
  for(const el of [$('#mark'),$('#big-mark')])if(el){el.innerHTML=svg;el.classList.remove('pop');void el.offsetWidth;el.classList.add('pop')}
  $('#favicon').href='data:image/svg+xml,'+encodeURIComponent(svg)}
 $('#owner').textContent=pick.name?owner(pick.name).toUpperCase():'YOUR';if(sub)$('#owner-sub').textContent=sub;
}
const letterPicture=name=>'data:image/svg+xml,'+encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240"><rect width="240" height="240" fill="#4d6f5c"/><circle cx="120" cy="120" r="88" fill="none" stroke="#f2deaf" stroke-width="4" opacity=".7"/><text x="120" y="158" font-family="Georgia,serif" text-anchor="middle" font-size="110" fill="#fff8e7">${H((name.trim()||'?')[0].toUpperCase())}</text></svg>`);

// ---- wizard pages
const yesNo=(name,yes,no,offReason='')=>`<div class="choices" role="radiogroup">
 <label class="choice ${offReason?'off':''}"><input type="radio" name="${name}" value="yes" ${pick[name]===true?'checked':''} ${offReason?'disabled':''}><b>Yes</b><span>${offReason||yes}</span></label>
 <label class="choice"><input type="radio" name="${name}" value="no" ${pick[name]===false||offReason?'checked':''}><b>No</b><span>${no}</span></label></div>`;
const readYesNo=name=>{const v=stageEl().querySelector(`input[name="${name}"]:checked`);if(!v)throw Error('Choose yes or no.');pick[name]=v.value==='yes'};
const LIBS={games:['Games','Play'],books:['Books','Read'],movies:['Movies','Watch'],shows:['Shows','Binge']};
// The same names and texts as dashboard/guides.py.
const GUIDE_TYPES={'creators-vision':['Creator’s Vision','The original recipe: a hand-picked selection, just as it was designed.'],'main-story':['Main Story Only','From the first scene to the credits. All 1000 G in one playthrough.'],curated:['Curated','The whole story, plus the best optional content along a loose path.'],completionist:['Completionist','Everything worth doing, plus every last collectible.'],sandbox:['Sandbox Mode','A loose path to follow, or the same things as a list. Make your own story, tick things off as you go. Cheats count.']};
const GUIDE_VOICES={'creators-vision':['Creator’s Vision','Dry, cheeky and rather British.'],neutral:['Neutral','Clear, warm and even.'],epic:['Epic','Grave, grand and very serious.'],'game-by-game':['Game by Game','Matched to the mood of each game.']};
const cards=(name,list,picked)=>`<div class="choices" role="radiogroup">${Object.entries(list).map(([k,[n,t]])=>`<label class="choice"><input type="radio" name="${name}" value="${k}" ${k===picked?'checked':''}><b>${n}</b><span>${t}</span></label>`).join('')}</div>`;
const keyField=(id,label,site,example)=>`<label class="field" for="key-${id}">${label} <span class="soft">(optional)</span></label><div class="key-line"><input type="password" id="key-${id}" value="${H(pick.keys[id])}" placeholder="${example}" autocomplete="off" spellcheck="false"><button type="button" class="btn" data-site="${site}">Get a free key</button></div>`;
function readKey(id,name,shape){const v=$('#key-'+id)?.value.trim()||'';if(v&&!shape.test(v))throw Error(`That ${name} key doesn’t look right. Copy it again, or leave it empty.`);return v}
const pages=[
 {id:'name',nav:'Your name',html:()=>`<p class="eyebrow">WELCOME</p><h1>What’s your <em>name?</em></h1><p class="lead">It goes on your dashboard, and its first letter becomes your icon.</p>
  <div class="name-row"><div><label class="field" for="name">Your name</label><input type="text" id="name" maxlength="40" value="${H(pick.name)}" placeholder="Alex" autocomplete="off" spellcheck="false"></div><span id="big-mark">${icon(pick.name?letterOf(pick.name):'star')}</span></div>`,
  ready(){const i=$('#name');i.focus();i.addEventListener('input',()=>{pick.name=i.value.trim();brand()})},
  save(){pick.name=$('#name').value.trim().replace(/\s+/g,' ');if(!pick.name)throw Error('Enter your name to carry on.')}},
 {id:'look',nav:'Picture and gamertag',html:()=>`<p class="eyebrow">OPTIONAL</p><h1>Add a face <em>and a tag.</em></h1><p class="lead">Friends see these next to your scores. Leave both empty if you like; you can change them any time.</p>
  <div class="avatar"><img id="avatar" src="${pick.avatar||letterPicture(pick.gamertag||pick.name)}" alt=""><div><button type="button" class="btn" id="choose">Choose a picture</button> <button type="button" class="btn quiet ${pick.avatar?'':'hidden'}" id="clear">Remove</button><input id="file" type="file" accept="image/png,image/jpeg,image/webp" hidden></div></div>
  <label class="field" for="tag">Gamertag</label><input type="text" id="tag" maxlength="40" value="${H(pick.gamertag)}" placeholder="Moss Fox" autocomplete="off" spellcheck="false">`,
  ready(){$('#choose').onclick=()=>$('#file').click();$('#clear').onclick=()=>{pick.avatar='';show()};
   $('#file').onchange=async e=>{try{pick.gamertag=$('#tag').value.trim();pick.avatar=await square(e.target.files[0]);show()}catch(err){fail(err)}};
   $('#tag').oninput=e=>{if(!pick.avatar)$('#avatar').src=letterPicture(e.target.value||pick.name)}},
  save(){pick.gamertag=$('#tag').value.trim()}},
 {id:'libraries',nav:'Your libraries',html:()=>`<p class="eyebrow">YOUR COLLECTION</p><h1>What will you <em>keep track of?</em></h1><p class="lead">Only what you choose appears on your dashboard.</p>
  <div class="choices">${Object.entries(LIBS).map(([k,[n,v]])=>`<label class="choice"><input type="checkbox" name="lib" value="${k}" ${pick.libraries.includes(k)?'checked':''}><b>${n}</b><span>${v}</span></label>`).join('')}</div>`,
  save(){pick.libraries=[...stage.querySelectorAll('[name=lib]:checked')].map(x=>x.value);if(!pick.libraries.length)throw Error('Choose at least one.')}},
 {id:'achievements',nav:'Achievements',html:()=>`<p class="eyebrow">ACHIEVEMENTS</p><h1>Use the <em>achievement system?</em></h1><p class="lead">You earn them by ticking things off in a guide. Every guide has its own 1000 G.</p>
  <div class="note"><b>You can make guides with or without an AI.</b><p>No AI? Get dealt a guide full of dares, or take a ready-made one and untick what you don’t want. Official achievements, a walkthrough you paste or your own list work too. The richest ones are made by an AI assistant you already use, such as Claude or ChatGPT. Your dashboard hands it the instructions, and it builds the page. It counts towards your own AI plan, and it can make mistakes. Three finished guides come with it, so you can try them first.</p></div>
  ${yesNo('achievements','Gamerscore, a trophy room, and unlock history.','No scores or trophies. You can switch this on later.')}`,save(){readYesNo('achievements')}},
 {id:'guide',nav:'Guide type',when:()=>pick.libraries.includes('games'),html:()=>`<p class="eyebrow">YOUR GUIDES</p><h1>What goes in <em>your guides?</em></h1><p class="lead">This is what your AI is asked to build when you make a guide.</p>
  ${cards('gtype',GUIDE_TYPES,pick.guide.type)}<p class="hint gap">You can change this later, or for a single guide.</p>`,save(){pick.guide.type=stageEl().querySelector('[name=gtype]:checked').value}},
 {id:'voice',nav:'Guide voice',when:()=>pick.libraries.includes('games'),html:()=>`<p class="eyebrow">YOUR GUIDES</p><h1>How should they <em>sound?</em></h1><p class="lead">The voice of the achievement names, notes and pop-ups.</p>
  ${cards('gvoice',GUIDE_VOICES,pick.guide.voice)}`,save(){pick.guide.voice=stageEl().querySelector('[name=gvoice]:checked').value}},
 {id:'friends',nav:'Friends',html:()=>`<p class="eyebrow">FRIENDS</p><h1>Connect with <em>friends?</em></h1><p class="lead">Compare progress and browse each other’s collections. You can link as many as 50 friends.</p>
  ${yesNo('friends','Each friend runs their own copy.','You can switch this on later.')}
  <div id="ways" class="${pick.friends?'':'hidden'}"><div class="stack" role="radiogroup" aria-label="How you connect">
   <label class="choice"><input type="radio" name="way" value="theirs" ${pick.friend_way==='theirs'?'checked':''}><b>Set it up in my dashboard</b><span>Paste a friend’s code, or press a button to make one. Free, and no domain needed.</span></label>
   <label class="choice"><input type="radio" name="way" value="domain" ${pick.friend_way==='domain'?'checked':''}><b>I have my own domain or tunnel</b><span>Codes you send use that address.</span></label>
   <label class="choice"><input type="radio" name="way" value="port" ${pick.friend_way==='port'?'checked':''}><b>I’ll open a port on my router</b><span>Works, but what you share is not encrypted on the way.</span></label></div>
   <div id="address" class="panel ${pick.friend_way==='theirs'?'hidden':''}"><label class="field" for="furl">Your address</label><input type="text" id="furl" value="${H(pick.friend_url)}" autocomplete="off" spellcheck="false"><p class="hint" id="address-hint"></p></div></div>`,
  ready(){const sync=()=>{const on=stageEl().querySelector('[name=friends][value=yes]').checked,way=stageEl().querySelector('[name=way]:checked').value;
    $('#ways').classList.toggle('hidden',!on);$('#address').classList.toggle('hidden',way==='theirs');
    $('#furl').placeholder=way==='port'?'http://203.0.113.7:'+pick.ports.friends:'https://friends.example.com';
    $('#address-hint').innerHTML=(way==='port'?`Forward TCP port <b>${pick.ports.friends}</b> to this PC. Allow it if Windows Firewall asks.`:`Point it at <code>http://localhost:${pick.ports.friends}</code> on this PC.`)+' You can fill this in later; your dashboard explains each step.'};
   stageEl().addEventListener('change',sync);sync()},
  save(){readYesNo('friends');pick.friend_way=stageEl().querySelector('[name=way]:checked').value;pick.open_port=pick.friends&&pick.friend_way==='port';pick.friend_url=pick.friends&&pick.friend_way!=='theirs'?$('#furl').value.trim():'';
   if(pick.friend_url){if(!/:\/\//.test(pick.friend_url))pick.friend_url=(pick.friend_way==='port'?'http://':'https://')+pick.friend_url;let u;try{u=new URL(pick.friend_url)}catch{throw Error('That address doesn’t look right. Example: https://friends.example.com')}if(!/^https?:$/.test(u.protocol))throw Error('The address must start with http:// or https://');pick.friend_url=u.origin}}},
 {id:'overlay',nav:'Your Overlay',html:()=>`<p class="eyebrow">YOUR OVERLAY</p><h1>Play with <em>your guides on top?</em></h1><p class="lead">Your guides float over the game you’re playing. Tick something off and the achievement pops up. It works with a controller.</p>
  ${pick.achievements?'':`<div class="note"><b>Not much use without achievements.</b><p>The overlay is made for them, and you’ve left them off. You could still read a guide on top of your game, but nothing would pop up.</p></div>`}
  ${yesNo('overlay','Installs it. You can switch it off in Settings at any time.','Leaves it out. You can add it later.',info.has.overlay?'':'This installer was made without Your Overlay.')}<p class="hint gap">It can also pause a single-player game while it’s open. That’s off until you switch it on in the overlay’s settings. Don’t use it with online games that have anti-cheat.</p>`,save(){readYesNo('overlay')}},
 {id:'gamevault',nav:'Your Wishlist',html:()=>`<p class="eyebrow">YOUR WISHLIST</p><h1>Track game <em>prices?</em></h1><p class="lead">A wishlist that rates Steam and GOG deals against each game’s own price history. You choose the currency.</p>
  ${yesNo('gamevault','Adds Your Wishlist to your menu, with its own password.','Leaves it out. You can add it later.',info.has.wishlist?'':'This installer was made without Your Wishlist.')}
  <div id="index" class="${pick.gamevault?'':'hidden'}"><div class="panel"><h2><label for="currency">Which currency do you pay in?</label></h2><p class="hint">Prices come straight from Steam and GOG in this currency. You can change it later in the wishlist’s settings.</p><select id="currency">${CURRENCIES.map(([c,n])=>`<option value="${c}" ${c===(pick.currency||likelyCurrency())?'selected':''}>${n} (${c})</option>`).join('')}</select><p class="hint">Not listed? Steam charges euros or US dollars there.</p></div>
   <div class="panel"><h2>It needs a Steam Index key</h2><p class="hint">Steam Index supplies the price history, which is what the scores are made from. A key is free. Without one you only get today’s prices, and you add games by their Steam page instead of by name.</p>
   ${keyField('steamindex','Steam Index API key','https://steamidx.com/settings/api','sidx_…')}</div></div>`,
  ready(){stageEl().addEventListener('change',()=>$('#index').classList.toggle('hidden',!stageEl().querySelector('[name=gamevault][value=yes]').checked))},
  save(){readYesNo('gamevault');pick.currency=pick.gamevault?$('#currency').value:'';pick.keys.steamindex=pick.gamevault?readKey('steamindex','Steam Index',/^sidx_\S{8,}$/):''}},
 {id:'keys',nav:'Sharper artwork',when:()=>['games','movies','shows'].some(l=>pick.libraries.includes(l)),html:()=>`<p class="eyebrow">OPTIONAL</p><h1>Want <em>better artwork?</em></h1><p class="lead">Covers come from Wikipedia, TVmaze and Open Library, with nothing to set up. These free keys add better ones. Leave them empty to skip; they can wait in Settings.</p>
  ${pick.libraries.includes('games')?`<div class="panel"><h2>SteamGridDB ${info.keys?.steamgriddb?'<i class="have">Already saved</i>':''}</h2><p class="hint">Proper covers and wallpapers for games. Your guides also get their artwork by themselves.</p>${keyField('steamgriddb','SteamGridDB API key','https://www.steamgriddb.com/profile/preferences/api','')}</div>`:''}
  ${pick.libraries.includes('movies')||pick.libraries.includes('shows')?`<div class="panel"><h2>TMDB ${info.keys?.tmdb?'<i class="have">Already saved</i>':''}</h2><p class="hint">Sharper posters and wallpapers for movies and shows.</p>${keyField('tmdb','TMDB API key','https://www.themoviedb.org/settings/api','')}</div>`:''}`,
  save(){const any=/^[\w.\-]{16,900}$/;pick.keys.steamgriddb=readKey('steamgriddb','SteamGridDB',any);pick.keys.tmdb=readKey('tmdb','TMDB',any)}},
 {id:'review',nav:'Install',html(){const off='Off',on='On';return `<p class="eyebrow">ALMOST THERE</p><h1>Ready to <em>${info.installed?'update.':'install.'}</em></h1><p class="lead">${info.old?'Your collection moves over from Media Suite, which this replaces.':'No administrator rights needed. It installs for you only.'}</p>
  <dl class="review"><dt>Dashboard</dt><dd>${H(owner(pick.name))} ${pick.libraries.length===1&&pick.libraries[0]==='games'?'Games':'Media'} Dashboard</dd>${pick.gamertag?`<dt>Gamertag</dt><dd>${H(pick.gamertag)}</dd>`:''}<dt>Libraries</dt><dd>${pick.libraries.map(l=>LIBS[l][0]).join(', ')}</dd><dt>Achievements</dt><dd>${pick.achievements?on:off}</dd>${pick.libraries.includes('games')?`<dt>Guides</dt><dd>${GUIDE_TYPES[pick.guide.type][0]}, ${GUIDE_VOICES[pick.guide.voice][0]} voice</dd>`:''}<dt>Friends</dt><dd>${pick.friends?on+(pick.friend_url?' · '+H(pick.friend_url):''):off}</dd><dt>Your Overlay</dt><dd>${pick.overlay?on:off}</dd><dt>Your Wishlist</dt><dd>${pick.gamevault?on+(pick.keys.steamindex||info.gamevault?'':' · no key yet'):off}</dd></dl>
  <div class="panel"><label class="tick"><input type="checkbox" id="auto" ${pick.autostart?'checked':''}><span>Start with Windows, quietly in the background</span></label><label class="tick"><input type="checkbox" id="short" ${pick.shortcut?'checked':''}><span>Put a shortcut on my desktop</span></label></div>
  <details ${pick.portNote?'open':''}><summary>Ports</summary><p class="hint">Change these only if another program needs them.${pick.portNote?' <b>'+H(pick.portNote)+'</b>':''}</p><div class="ports"><label>Dashboard<input type="number" id="p1" min="1024" max="65535" value="${pick.ports.dashboard}"></label><label>Friends<input type="number" id="p2" min="1024" max="65535" value="${pick.ports.friends}"></label><label>Your Wishlist<input type="number" id="p3" min="1024" max="65535" value="${pick.ports.gamevault}"></label></div></details>`},
  async save(){pick.autostart=$('#auto').checked;pick.shortcut=$('#short').checked;pick.ports={dashboard:+$('#p1').value,friends:+$('#p2').value,gamevault:+$('#p3').value};
   const busy=await api('ports',pick.ports),names={dashboard:'Dashboard',friends:'Friends',gamevault:'Your Wishlist'};
   const clash=Object.keys(names).find(k=>busy[k]&&(k==='dashboard'||pick[k]));if(clash){pick.portNote='';$('details').open=true;throw Error(`Another program uses port ${pick.ports[clash]} (${names[clash]}). Choose a different one.`)}
   await api('install',{...pick,overlay:Boolean(pick.overlay)})}},
];
const live=()=>pages.filter(p=>!p.when||p.when());
async function square(file){
 if(!file)throw Error('No picture chosen.');const url=URL.createObjectURL(file);
 try{const im=new Image();im.src=url;await im.decode();const c=document.createElement('canvas');c.width=c.height=512;const s=Math.min(im.naturalWidth,im.naturalHeight);
  c.getContext('2d').drawImage(im,(im.naturalWidth-s)/2,(im.naturalHeight-s)/2,s,s,0,0,512,512);const w=c.toDataURL('image/webp',.88);return w.startsWith('data:image/webp')?w:c.toDataURL('image/png')}
 catch{throw Error('That picture could not be read. Try a JPG or PNG.')}finally{URL.revokeObjectURL(url)}
}
const fail=e=>{const box=$('#error');if(box)box.textContent=e.message};
function nav(){const list=live();$('#steps').innerHTML=list.map((p,i)=>`<li class="${i===step?'now':i<step?'past':''}"><button type="button" data-step="${i}" ${i<step?'':'disabled'}><i>${i<step?'✓':i+1}</i>${p.nav}</button></li>`).join('');
 $('#steps').querySelectorAll('button:not(:disabled)').forEach(b=>b.onclick=()=>{step=+b.dataset.step;show()})}
function show(){
 const list=live();step=Math.min(step,list.length-1);const p=list[step],last=step===list.length-1;
 stageEl().replaceWith(stageEl().cloneNode(false));
 stageEl().innerHTML=`<form id="form" novalidate>${p.html()}<p class="error" id="error" role="alert"></p><div class="actions">${step?'<button type="button" class="btn quiet" id="back">Back</button>':info.installed?'<button type="button" class="btn quiet" id="cancel">Cancel</button>':''}<button class="btn main push" type="submit">${last?(info.installed?'Update':'Install'):'Continue'}</button></div></form>`;
 nav();brand(info.installed?'UPDATE':'SETUP');p.ready?.();
 if(!stageEl().contains(document.activeElement)||document.activeElement===document.body)(stageEl().querySelector('input:checked')||$('.btn.main')).focus({preventScroll:true});
 $('#back')?.addEventListener('click',()=>{step--;show()});$('#cancel')?.addEventListener('click',panel);
 $('#form').addEventListener('input',()=>{$('#error').textContent=''});
 stageEl().querySelectorAll('[data-site]').forEach(b=>b.onclick=()=>api('open',b.dataset.site).catch(fail));
 $('#form').addEventListener('submit',async e=>{e.preventDefault();const b=$('.btn.main');b.disabled=true;
  try{await p.save();if(last)working(done);else{step++;show()}}catch(err){fail(err)}finally{if(b.isConnected)b.disabled=false}});
}
function working(next,title='Setting up',onError){
 $('#steps').innerHTML='';stageEl().innerHTML=`<p class="eyebrow">ONE MOMENT</p><h1>${title}<em>…</em></h1><div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100"><span></span></div><p class="lead" id="doing">Getting ready</p><p class="error" id="error" role="alert"></p><div class="actions hidden" id="after"><button class="btn main" id="again">Go back</button></div>`;
 const timer=setInterval(async()=>{let s;try{s=await api('progress')}catch{return}
  const pct=Math.round(s.fraction*100);$('.bar span').style.width=pct+'%';$('.bar').setAttribute('aria-valuenow',pct);$('#doing').textContent=s.step;
  if(s.running)return;clearInterval(timer);
  if(s.finished){info=await api('state').catch(()=>info);next()}else{fail(Error(s.error));$('#doing').textContent='';$('h1').innerHTML='That didn’t <em>work.</em>';$('#after').classList.remove('hidden');$('#again').onclick=onError||(()=>show())}},400);
}
function done(){
 const items=[`<b>Choose your password</b><p>Your dashboard asks for one the first time. It protects your collection on this PC. Keep it safe. If you forget it, <b>Reset my password</b> in your Start menu lets you choose a new one.</p>`,...(freshStart?['<b>Have a look around</b><p>It starts with a few sample entries and guides. One button on your home page clears them when you’re ready.</p>']:[]),`<b>Bring in what you have</b><p>Import a list from Excel or CSV on any library page. Everything else is under “How to use”.</p>`];
 if(pick.achievements)items.push('<b>Try a finished guide</b><p>Open one of the sample games, press <b>Open walkthrough</b> and tick something off. When you want your own, use <b>Make a guide</b>.</p>');
 if(pick.friends)items.push('<b>Link a friend</b><p>Open <b>Friends</b> in the menu. It takes you through it.</p>');
 items.push('<b>Take it with you</b><p>Press <b>Use it on my phone</b> at the top of your dashboard and scan the code. It works out of the house too.</p>');
 if(pick.gamevault)items.push('<b>Start your wishlist</b><p>Open <b>Your Wishlist</b> in the menu and choose a password for it.</p>');
 if(pick.overlay)items.push('<b>Play a game</b><p>The first time you do, Your Overlay offers to set itself up. It takes a minute.</p>');
 stageEl().innerHTML=`<p class="eyebrow">ALL SET</p><h1>Welcome home, <em>${H(pick.name)}.</em></h1><p class="lead">Your dashboard is running at <code>http://127.0.0.1:${pick.ports.dashboard}</code></p><ol class="next">${items.map((x,i)=>`<li><i>${i+1}</i><div>${x}</div></li>`).join('')}</ol><p class="error" id="error" role="alert"></p><div class="actions"><button class="btn quiet" id="close">Close</button><button class="btn main push" id="go">Open my dashboard</button></div>`;
 brand('READY');$('#close').onclick=quit;$('#go').onclick=async()=>{try{await api('open','dashboard');quit()}catch(e){fail(e)}};$('#go').focus();
}
const quit=async note=>{await api('quit').catch(()=>{});window.close();document.body.innerHTML='<main><section class="card"><h1>All <em>done.</em></h1><p class="lead">'+(typeof note==='string'?note:'You can close this window.')+'</p></section></main>'};

// ---- control panel
function fromInfo(){
 const p=info.profile||{},f=p.features||{};
 Object.assign(pick,{name:p.name||'',gamertag:p.gamertag||'',libraries:p.libraries?.length?p.libraries:pick.libraries,ports:info.ports});
 if(GUIDE_TYPES[p.guide?.type]&&GUIDE_VOICES[p.guide?.voice])pick.guide={...p.guide};
 if(info.installed||info.had_data)Object.assign(pick,{achievements:f.achievements??null,friends:f.friends??null,overlay:info.installed?info.overlay:f.overlay??null,gamevault:f.gamevault??null,friend_url:info.friend_url||'',open_port:!!info.open_port,friend_way:info.friend_url?(info.open_port?'port':'domain'):'theirs'});
 if(info.installed)pick.autostart=info.autostart;
}
// ---- updating: one press, nothing asked again
function updateChoice(){
 $('#steps').innerHTML='';stageEl().innerHTML=`<p class="eyebrow">YOU HAVE VERSION ${H(info.version)}</p><h1>Update to <em>${H(info.new_version)}?</em></h1><p class="lead">Your collection stays as it is, either way.</p>
 <div class="stack"><button type="button" class="choice" id="quick"><b>Just update</b><span>Keeps every choice you made. It takes about a minute.</span></button><button type="button" class="choice" id="full"><b>Go through setup again</b><span>Add or remove parts, such as Your Overlay or Your Wishlist, or change your ports.</span></button></div>
 <p class="error" id="error" role="alert"></p><div class="actions"><button class="btn quiet" id="close">Not now</button><button class="btn quiet push" id="to-panel">Control panel</button></div>`;brand('UPDATE');
 $('#quick').onclick=()=>updateNow();$('#full').onclick=()=>{step=0;show()};$('#close').onclick=quit;$('#to-panel').onclick=panel;$('#quick').focus();
}
async function updateNow(){
 try{const r=await api('update');working(r.online?handedOver:updated,'Updating',()=>info.setup?updateChoice():panel());brand('UPDATE')}catch(e){fail(e)}
}
function updated(){
 stageEl().innerHTML=`<p class="eyebrow">ALL SET</p><h1>You’re on <em>${H(info.version)}.</em></h1><p class="lead">Your collection and your choices are the way you left them. If your dashboard was open, refresh the page.</p><p class="error" id="error" role="alert"></p><div class="actions"><button class="btn quiet" id="close">Close</button><button class="btn main push" id="go">Open my dashboard</button></div>`;
 brand('READY');$('#close').onclick=quit;$('#go').onclick=async()=>{try{await api('open','dashboard');quit()}catch(e){fail(e)}};$('#go').focus();
}
const handedOver=()=>quit('The update carries on in its own window. You can close this one.');
// Opened as “Update”: look, and if there is something newer, get on with it.
async function updateOnline(){
 $('#steps').innerHTML='';brand('UPDATE');stageEl().innerHTML='<p class="eyebrow">ONE MOMENT</p><h1>Looking for <em>the newest version…</em></h1>';
 let l,problem='';try{l=await api('latest')}catch(e){problem=e.message}
 if(l?.newer&&l.ready)return updateNow();
 stageEl().innerHTML=`<p class="eyebrow">VERSION ${H(info.version)}</p><h1>${problem?'That didn’t <em>work.</em>':l.newer?`Version ${H(l.latest)} is <em>nearly there.</em>`:'You’re <em>up to date.</em>'}</h1><p class="lead">${problem?H(problem):l.newer?'It has just come out and is still being built. Try again in a few minutes.':'There is nothing newer.'}</p><p class="error" id="error" role="alert"></p><div class="actions"><button class="btn quiet" id="close">Close</button>${problem||l.newer?'<button class="btn main push" id="retry">Try again</button>':'<button class="btn main push" id="go">Open my dashboard</button>'}</div>`;
 $('#close').onclick=quit;$('#retry')?.addEventListener('click',updateOnline);$('#go')?.addEventListener('click',async()=>{try{await api('open','dashboard');quit()}catch(e){fail(e)}});
}
function panel(){
 $('#steps').innerHTML='';const row=(title,sub,on,buttons)=>`<div class="row"><span class="dot ${on?'':'off'}"></span><div><b>${title}</b><span>${sub}</span></div>${buttons}</div>`;
 const update=info.setup&&info.step>0,older=info.setup&&info.step<0;
 stageEl().innerHTML=`<p class="eyebrow">CONTROL PANEL</p><h1>${info.running?'Everything’s <em>running.</em>':'Your Media Dashboard is <em>stopped.</em>'}</h1><p class="lead">Version ${H(info.version)}. Closing this window doesn’t stop anything.</p><div class="rows">
 ${row('Dashboard',`http://127.0.0.1:${info.ports.dashboard}`,info.running,`<button class="btn main" data-open="dashboard">Open</button>`)}
 ${row('On your phone','At home and out of the house',info.running,`<button class="btn" data-open="phone">Open</button>`)}
 ${info.gamevault?row('Your Wishlist',`http://127.0.0.1:${info.ports.gamevault}`,info.gamevault_running,`<button class="btn" data-open="gamevault" ${info.gamevault_running?'':'disabled'}>Open</button>`):''}
 ${info.overlay?row('Your Overlay',info.profile?.overlay_off?'Switched off in your dashboard’s Settings':'Ctrl + Shift + G',info.running&&!info.profile?.overlay_off,`<button class="btn" data-open="overlay">Start</button>`):''}</div>
 <div class="panel"><label class="tick"><input type="checkbox" id="auto" ${info.autostart?'checked':''}><span>Start with Windows</span></label>
 <p class="hint">Your data is in <code>${H(info.data_dir)}</code> <button class="btn quiet" data-open="data">Show folder</button><button class="btn quiet" data-open="logs">Show logs</button></p></div>
 <div class="panel"><h2>${update?`Update to ${H(info.new_version)}`:info.setup?'Change what’s installed':'Updates'}</h2><p class="hint" id="update-hint">${older?`This installer is older (${H(info.new_version)}) than what you have. Use the newest one instead.`:info.setup?'Your collection stays as it is.':'Looks on GitHub for a newer version, and installs it with the choices you have. To add Your Overlay or Your Wishlist, run YourMediaDashboardSetup.exe again.'}</p><div class="actions" style="margin-top:14px">${update?'<button class="btn main" id="quick">Just update</button>':''}${info.setup&&!older?`<button class="btn" id="change">${update?'Go through setup again':'Change'}</button>`:''}${info.setup?'':'<button class="btn" id="look">Check for updates</button>'}</div></div>
 <p class="error" id="error" role="alert"></p><div class="actions"><button class="btn" id="toggle">${info.running?'Stop':'Start'}</button><button class="btn quiet" id="close">Close</button><button class="btn warn push" id="remove">Uninstall</button></div>`;
 brand('CONTROL PANEL');
 stageEl().querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>api('open',b.dataset.open).then(async()=>{if(!info.running){info=await api('state');panel()}}).catch(fail));
 $('#auto').onchange=e=>api('autostart',e.target.checked).then(s=>info=s).catch(fail);
 $('#toggle').onclick=async e=>{e.target.disabled=true;e.target.textContent=info.running?'Stopping…':'Starting…';try{info=await api(info.running?'stop':'start')}catch(err){fail(err)}panel()};
 $('#close').onclick=quit;$('#remove').onclick=removePage;$('#change')?.addEventListener('click',()=>{step=0;show()});$('#quick')?.addEventListener('click',updateNow);
 $('#look')?.addEventListener('click',async e=>{const b=e.target,hint=$('#update-hint');b.disabled=true;b.textContent='Looking…';$('#error').textContent='';
  try{const l=await api('latest');if(l.newer&&l.ready){hint.textContent=`Version ${l.latest} is out. You have ${l.version}.`;const go=b.cloneNode();go.textContent='Update now';go.disabled=false;go.classList.add('main');go.onclick=updateNow;b.replaceWith(go);go.focus()}else{hint.textContent=l.newer?`Version ${l.latest} has just come out and is still being built. Try again in a few minutes.`:`You’re up to date with ${l.version}.`;b.textContent='Check again'}}
  catch(x){fail(x);b.textContent='Check again'}finally{b.disabled=false}});
}
function removePage(){
 $('#steps').innerHTML='';stageEl().innerHTML=`<p class="eyebrow">UNINSTALL</p><h1>Remove <em>Your Media Dashboard?</em></h1><p class="lead">The overlay and everything else is closed for you, then removed. By default your collection stays on this PC, ready if you install again.</p>
 <div class="panel" id="keepsake"><h2>Save a backup first?</h2><p class="hint">One file in your Downloads folder with your entries, artwork, guides, scores${info.gamevault?' and wishlist':''}, and how to put it back.</p><div class="actions" style="margin-top:12px"><button type="button" class="btn" id="backup">Save a backup</button></div></div>
 <div class="panel"><label class="tick"><input type="checkbox" id="wipe"><span><b>Also delete my collection.</b> Entries, artwork, guides, scores, friend links and your wishlist. This can’t be undone.</span></label></div><p class="error" id="error" role="alert"></p>
 <div class="actions"><button class="btn quiet" id="keep">Cancel</button><button class="btn warn push" id="yes">Uninstall</button></div>`;brand('UNINSTALL');
 $('#wipe').onchange=e=>{$('#yes').textContent=e.target.checked?'Uninstall and delete everything':'Uninstall'};
 $('#backup').onclick=async e=>{const b=e.target;b.disabled=true;b.textContent='Saving…';$('#yes').disabled=true;$('#error').textContent='';
  try{const r=await api('backup');$('#keepsake').innerHTML=`<h2>✓ Backup saved</h2><p class="hint">${H(r.path)}</p><div class="actions" style="margin-top:12px"><button type="button" class="btn" id="show-backup">Show it</button></div>`;$('#show-backup').onclick=()=>api('open','backup').catch(fail)}
  catch(err){fail(err);b.disabled=false;b.textContent='Try again'}finally{$('#yes').disabled=false}};
 $('#keep').onclick=()=>info.mode==='uninstall'?quit():panel();
 $('#yes').onclick=async()=>{const wipe=$('#wipe').checked;try{await api('uninstall',wipe);working(()=>{stageEl().innerHTML=`<p class="eyebrow">DONE</p><h1>Your Media Dashboard is <em>gone.</em></h1><p class="lead">${wipe?'Your collection was deleted too.':`Your collection is still in <code>${H(info.data_dir)}</code>`}</p><div class="actions"><button class="btn main push" id="close">Close</button></div>`;$('#close').onclick=quit},'Removing',removePage)}catch(e){fail(e)}};
}
(async()=>{
 try{glyphs=await (await fetch('glyphs.json')).json();info=await api('state');freshStart=!info.had_data;fromInfo();
  if(!info.installed&&!info.setup){stageEl().innerHTML='<h1>Not installed <em>yet.</em></h1><p class="lead">Run YourMediaDashboardSetup.exe to install Your Media Dashboard.</p>';brand('SETUP');return}
  if(info.mode==='uninstall'&&info.installed)removePage();else if(info.mode==='update'&&info.installed)info.setup?(info.step>=0?updateNow():panel()):updateOnline();else if(info.installed)info.setup&&info.step>0?updateChoice():panel();else show();
 }catch(e){stageEl().innerHTML=`<h1>Something’s <em>wrong.</em></h1><p class="lead">${H(e.message)}</p>`}
 setInterval(()=>api('progress').catch(()=>{}),20000);
})();
