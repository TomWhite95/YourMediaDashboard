/* A guide that can tick itself from the game's save: the line above it, turning it on and off, and passing on what the save says. */
'use strict';
const PlaySync=(()=>{
 const $=(tag,text,act)=>{const el=document.createElement(tag);el.textContent=text;if(act){el.type='button';el.addEventListener('click',act)}return el};
 function start({id,csrf,game,broken,plain}){
  const frame=document.getElementById('guide-frame'),line=document.getElementById('play-line'),api=`/api/items/${id}/play`;
  let told=null,now=null,shown='',busy=false;
  const post=async body=>{const r=await fetch(api,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)}),d=await r.json().catch(()=>null);if(!r.ok)throw Error(d?.error||'That didn’t work. Try again.');return d};
  const when=at=>{const d=new Date(at),day=d.toDateString()===new Date().toDateString()?'':d.toLocaleDateString(undefined,{day:'numeric',month:'short'})+', ';return day+d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'})};
  const copy=async text=>{try{await navigator.clipboard.writeText(text)}catch{const t=document.createElement('textarea');t.value=text;(document.querySelector('dialog[open]')||document.body).append(t);t.select();document.execCommand('copy');t.remove()}};
  const copier=(label,text)=>{const b=$('button',label,async()=>{await copy(text);b.textContent='Copied. Paste it in your AI';setTimeout(()=>b.textContent=label,4000)});return b};
  const ONLY='Give me only the corrected map, complete, as JSON in one code block. I paste it into my dashboard, so no tracker and no other files.';
  // The owner's own dashboard takes it from here: it finds the save, and makes the pack for the AI.
  const build=learnt=>{try{localStorage.setItem('make-upgrade',id+(learnt?'!':''))}catch{}location.href='/#make'};
  const unlearn=async()=>{if(now?.waiting!=='locked'&&!confirm('Stop looking for this game’s save?'))return;try{await post({do:'unlearn'});shown='';await look()}catch(e){alert(e.message)}};
  const maps=async body=>{const r=await fetch('/api/maps',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)}),d=await r.json().catch(()=>null);if(!r.ok)throw Error(d?.error||'That didn’t work. Try again.');return d};
  // For a guide that ticks itself: the same ticking, in a guide of one's own.
  let own=null;
  function style(){
   if(own||!now?.follows||now.refused||now.ruled)return;own=document.createElement('p');own.id='play-own';own.style.cssText='padding:0 24px 4px;margin:0;font-size:12px;line-height:26px;color:#c2d6ca';
   const b=$('button','Make my own version',async()=>{b.disabled=true;try{await maps({do:'take',item:id});try{localStorage.setItem('make-own',String(id))}catch{}location.href='/#make'}catch(e){alert(e.message);b.disabled=false}});
   const t=$('b','Not your style?');own.append(t,' Keep the automatic ticking, and make your own guide. ',b);b.style.cssText='margin-left:4px;border:1px solid #fff6;border-radius:8px;background:none;color:inherit;font:600 12px system-ui;padding:3px 10px;cursor:pointer';line.after(own);
  }
  function draw(){
   const s=now;if(!s)return;const key=JSON.stringify([s.on,s.here,s.refused,s.problem,s.read,s.several,s.learning&&{...s.learning,room:0},s.waiting,s.ids?.length,s.paused,s.undo,s.better,s.newer]);if(key===shown)return;shown=key;line.hidden=false;style();
   const add=(...x)=>line.replaceChildren(...x.flatMap(y=>[y,' '])),l=s.learning,going=l&&!l.off&&s.learns!==false,about=s.here&&(l||s.on&&s.learns!==false)?[$('button',s.learns===false?'Learning is off…':going?'Learning…':l?'Learning is paused…':'Learn while I play…',lesson)]:[];
   window.AutoTick?.set('save',s.ids||[],s.on);
   if(s.waiting==='locked'&&!l)return add('Found your save, but the game locks it, so nothing can read it. This guide stays ticked by hand.',$('button','OK',unlearn));
   if(s.waiting&&!l)return add('● Waiting for your first save. Play as usual, and your dashboard finds it by itself.',$('button','Stop',unlearn));
   if(plain&&going&&l.alone&&l.plain)return add(`● Found your save: ${l.names.join(' and ')}. It can be read.`,$('button','Make this guide read it',()=>build(true)),...about);
   if(plain&&going)return add(`${l.alone?`● Found your save: ${l.names.join(' and ')}. `:'● '}Learning while you play: ${many(l.saves,'save')} and ${many(l.ticks,'tick')} noted.`+(l.blind?' This save is locked, so there’s nothing to learn from it.':l.saves>2&&l.ticks>2?'':' Tick things here soon after you do them.'),$('button','I’m done, build it',()=>build(true)),...about);
   if(broken)return add(`⚠ This guide has a map of the save, but it has a mistake: ${broken}. You can tick by hand.`,copier('Copy this for my AI',`The save map (the play-sync block) in the tracker you made has a mistake, so my dashboard ignores it: ${broken}. Please correct it by the rules you were given, and check it with code. ${ONLY}`),...(s.here?[$('button','Paste the new map',paste)]:[]),...(l?about:[]));
   if(plain&&s.ruled)return line.hidden=true;
   if(s.newer&&!s.better&&s.here&&!s.paused)return add(`✦ Somebody has worked out ${s.newer===1?'one more thing':`${s.newer} more things`} in this game’s save (experimental).`,$('button','Get them',async()=>{try{await maps({do:'get',game:s.title});shown='';await look()}catch(e){alert(e.message)}}),$('button','No thanks',async()=>{try{await maps({do:'no',item:id,shared:true});shown='';await look()}catch(e){alert(e.message)}}),...about);
   if(s.better&&s.here&&!s.paused)return add(`✦ ${s.better===1?'One more thing':`${s.better} more things`} in this guide can tick ${s.better===1?'itself':'themselves'} now. You check the matches first (experimental).`,$('button','Add them',async()=>{try{const d=await maps({do:'better',item:id});shown='';await look();const c=await post({do:'check'});if(c.matches)found({...c,skip:d.told.skip},true);else ask(false)}catch(e){alert(e.message)}}),$('button','No thanks',async()=>{try{await maps({do:'no',item:id});shown='';await look()}catch(e){alert(e.message)}}),...about);
   if(plain)return s.here?add('You tick this guide by hand.',$('button','Make it read my save (experimental)',()=>build(Boolean(l))),...about):line.hidden=true;
   if(s.refused)return add(s.refused);
   const undone=s.here&&s.undo?[$('button','Undo…',takeBack)]:[];
   if(!s.on)return s.here?add('Experimental: this guide can tick itself from your save.',$('button','Turn on',()=>ask(false)),...undone,...(l?about:[])):add(`This guide can tick itself from your save. To turn it on, open ${game.home} on the PC the game is on. After that it works at this address too.`);
   const off=s.here?[$('button','Turn off',stop)]:[],again=s.here?[$('button','Choose the game again',()=>ask(true))]:[],see=s.here?[$('button','Check the matches',matches)]:[];
   if(s.paused){const n=s.paused.many,why={update:'Its save may be written in another way now, so the matches could be wrong.',lost:`${n} things it said were done aren’t any more. A new game, another profile, or somebody else playing?`,jump:`${n} new things are done all at once. Is this your own save?`}[s.paused.why];
    return add(`⏸ Paused, because ${s.paused.text}. ${why} Nothing was ticked.`,...(s.here?[$('button','Check the matches',matches),$('button','It’s right, go on',async()=>{try{await post({do:'carry'});told=null;shown='';await look()}catch(e){alert(e.message)}}),...undone]:[]),...off)}
   if(s.problem)return add(s.problem==='missing'?'⚠ Follows your save, but the save can’t be found right now. Nothing is lost, and it keeps trying.':'⚠ Follows your save, but this save can’t be read. Nothing is lost, and it keeps trying.',...again,...off);
   add('● Follows your save (experimental): ticks itself while this page is open, a few seconds after the game saves. The ones marked ⟳ tick themselves.'+(s.read?` Last read ${when(s.read)}.`:'')+(s.several>1?` There are ${s.several} profiles, and it uses the one played last.`:''),...see,...undone,...about,...off);
  }
  // ---- learning goes on for as long as they like, also when the guide ticks itself
  const many=(n,w)=>`${n.toLocaleString()} ${w}${n===1?'':'s'}`,size=n=>n<1048576?`${Math.max(1,Math.round(n/1024))} KB`:`${(n/1048576).toFixed(n<10485760?1:0)} MB`;
  function lesson(){
   const l=now?.learning,title=$('h2','Learning while you play (experimental)');title.id='play-title';title.style.cssText='margin:0 0 8px;font-size:19px';
   const note=$('p','');note.setAttribute('role','alert');note.style.cssText='margin:0 0 12px;font-weight:600;color:light-dark(#8a3a30,#f0b6a8)';note.hidden=true;
   const parts=[title];
   if(l){const p=$('p',l.blind?'The game locks this save anew every time, so there’s nothing to learn from it.':`${now.learns===false?'Switched off for every game, in Settings under Guides. ':l.off?'Paused. ':''}${many(l.saves,'save')} and ${many(l.ticks,'tick')} noted since ${new Date(l.since).toLocaleDateString(undefined,{day:'numeric',month:'long'})}.`);p.style.cssText='margin:0 0 4px;font-weight:600';parts.push(p);
    const r=$('p',`It uses ${size(l.room)} of the ${size(l.most)} it may have for this game. When that’s full, the oldest copies go. What was noted about them stays.`);r.style.margin='0 0 10px';parts.push(r)}
   const ul=document.createElement('ul');ul.style.cssText='margin:0 0 14px;padding-left:20px';
   for(const t of ['Each time the game saves, your dashboard notes what changed. Around everything you tick, or unlock on Steam, it keeps a copy of your save from just before and just after.','You don’t have to do anything. The longer you play, the more can tick itself later. Nothing is ticked by this alone.','It only reads. It all stays on this PC and out of backups, and goes to your AI only when you make a pack for it.'])ul.append($('li',t));parts.push(ul);
   const row=document.createElement('div');row.style.cssText='display:flex;gap:10px;flex-wrap:wrap';
   const act=(label,body,main)=>{const b=$('button',label,async()=>{b.disabled=true;note.hidden=true;try{const d=await post(body);now={...now,learning:d.learning};shown='';draw();lesson()}catch(e){note.textContent=e.message;note.hidden=false;b.disabled=false}});b.style.cssText=css;if(main){b.style.background=b.style.borderColor='#3f6650';b.style.color='#fff'}return b};
   if(!l)row.append(act('Start learning',{do:'learn'},true));
   else{const better=$('button',now.follows?'Make the map better with my AI':'I’m done, build it',()=>build(true));better.style.cssText=css;if(!l.blind&&(l.saves||l.ticks))row.append(better);if(!l.blind&&now.learns!==false)row.append(act(l.off?'Go on learning':'Pause',{do:l.off?'learn':'rest'},l.off));
    const b=$('button','Forget what was learnt',async()=>{if(!confirm('Forget everything that was learnt about this game’s save? The copies and the notes are deleted from this PC. Your guide and its ticks stay.'))return;try{await post({do:'unlearn'});now={...now,learning:null};shown='';draw();box.close()}catch(e){note.textContent=e.message;note.hidden=false}});b.style.cssText=css;row.append(b);const k=$('button','What it knows so far',()=>{try{localStorage.setItem('map-game',String(id))}catch{}location.href='/#maps'});k.style.cssText=css;row.append(k)}
   const no=$('button','Close',()=>box.close());no.style.cssText=css;row.append(no);box.replaceChildren(...parts,note,row);if(!box.open)box.showModal();row.querySelector('button').focus();
  }
  // Only what changed since last time, and everything again when the guide is opened anew.
  function tell(){
   if(!now?.on||!now.read)return;const fresh=told===null,items={},dates={};for(const k in now.items)if(fresh||told.items[k]!==now.items[k]){items[k]=now.items[k];if(now.dates?.[k])dates[k]=now.dates[k]}
   if(!fresh&&!Object.keys(items).length&&told.read===now.read)return;
   told={items:{...now.items},read:now.read};frame.contentWindow.postMessage({kind:'your-media-dashboard-play-v1',items,dates,first:now.first,read:now.read},'*');
  }
  async function look(){if(busy)return;busy=true;try{const r=await fetch(api,{credentials:'same-origin'});if(r.ok){now=await r.json();draw();tell()}}catch{}finally{busy=false}}
  // ---- turning it on
  const box=document.createElement('dialog');box.setAttribute('aria-labelledby','play-title');document.body.append(box);
  box.style.cssText='width:min(520px,calc(100vw - 32px));box-sizing:border-box;border:0;border-radius:16px;padding:22px;background:light-dark(#fdf7ed,#28261f);color:light-dark(#243a2d,#ece7da);font:15px/1.5 system-ui';
  function ask(pick){
   const name=game.exe,title=$('h2','Tick this guide from your save (experimental)');title.id='play-title';title.style.cssText='margin:0 0 8px;font-size:19px';
   const list=document.createElement('ul');list.style.cssText='margin:0 0 14px;padding-left:20px';
   const inside=game.files.filter(f=>!f.includes('\\')),outside=game.files.filter(f=>f.includes('\\')),these=l=>l.join(' and ');
   for(const t of [...(name?[pick?`Next, a Windows window opens. Choose the game itself: ${name}, not a shortcut to it.`:`Your dashboard looks for the game by itself. If it can’t find it, a Windows window opens: choose ${name}, not a shortcut to it.`]:[]),`Your dashboard then reads ${[inside.length?`${these(inside)} in that game’s folder`:'',outside.length?`${these(outside)} on this PC`:''].filter(Boolean).join(', and ')}. It never changes anything, and only what’s done goes to the guide.`,
    'It ticks while the guide is open. Anything you did in the meantime is ticked the next time you open it.','Things you untick yourself stay unticked.','Experimental means it’s new and may have bugs, so check what it ticks.','Games that run with anti-cheat are ruled out.','The guide decides what is read. If somebody else made this guide, only turn this on if you trust them.'])list.append($('li',t));
   const note=$('p','');note.setAttribute('role','alert');note.style.cssText='margin:0 0 12px;font-weight:600;color:light-dark(#8a3a30,#f0b6a8)';note.hidden=true;
   const row=document.createElement('div');row.style.cssText='display:flex;gap:10px;flex-wrap:wrap';
   const label=name&&pick?'Choose the game':'Look at my save',go=$('button',label,async()=>{
    go.disabled=true;note.hidden=true;go.textContent=name&&pick?'Look for the Windows window…':'Looking…';
    try{const d=await post({do:'check',ask:Boolean(pick)});if(d.matches)return found(d,true)}catch(e){note.textContent=e.message;note.hidden=false}
    go.disabled=false;go.textContent=label;go.focus();
   }),no=$('button','Not now',()=>box.close());
   go.style.cssText=no.style.cssText=css;go.style.background=go.style.borderColor='#3f6650';go.style.color='#fff';row.append(go,no);box.replaceChildren(title,list,note,row);if(!box.open)box.showModal();go.focus();
  }
  const css='min-height:42px;padding:0 18px;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px;background:light-dark(#fff,#323026);color:inherit;font:600 14px system-ui;cursor:pointer';
  async function matches(){try{found(await post({do:'matches'}),false)}catch(e){alert(e.message)}}
  // What the save says about each match, before anything is ticked. The ones that are wrong can be left out.
  function found(d,fresh){
   const left=new Set(d.skip),rows=d.matches,name=r=>r.name||r.id.replace(/^.*?-(?=ach|obj|side|main)/,'').replace(/[-_]+/g,' '),done=rows.filter(r=>r.value),lost=rows.filter(r=>!r.there);
   const title=$('h2','Do these match your game?');title.id='play-title';title.style.cssText='margin:0 0 8px;font-size:19px';
   const text=$('p',`Your save says ${done.length} of ${rows.length} ${rows.length===1?'is':'are'} done. ${fresh?'Untick any that are wrong. Nothing is ticked in your guide until you turn it on.':'Untick any that are wrong, and they’re left alone from now on. What’s ticked in your guide already stays.'}`);text.style.margin='0 0 10px';
   const ul=document.createElement('ul');ul.tabIndex=0;ul.setAttribute('aria-label','Matches');ul.style.cssText='list-style:none;margin:0 0 12px;padding:0;max-height:min(46vh,420px);overflow:auto;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px';
   const rank=r=>r.value?0:r.there?1:2;
   for(const r of [...rows].sort((a,b)=>rank(a)-rank(b))){const li=document.createElement('li'),l=document.createElement('label'),c=document.createElement('input'),t=$('span',name(r)),w=$('span',r.value?r.value>1?`✓ Done (${r.value})`:'✓ Done':r.there?'Not yet':'Not in your save');
    li.style.cssText='border-bottom:1px solid light-dark(#e6ebe2,#45433a)';l.style.cssText='display:flex;gap:10px;align-items:center;padding:9px 12px;cursor:pointer';c.type='checkbox';c.checked=!left.has(r.id);c.style.cssText='width:18px;height:18px;flex:none';t.style.cssText='flex:1;min-width:0;overflow-wrap:anywhere';w.style.cssText=`font-size:13px;white-space:nowrap;color:${r.value?'light-dark(#2e6a45,#a8d8b8)':r.there?'light-dark(#5a6d5f,#b9b6a8)':'light-dark(#8a5a10,#f0cf9a)'}`;
    c.addEventListener('change',()=>c.checked?left.delete(r.id):left.add(r.id));l.append(c,t,w);li.append(l);ul.append(li)}
   const parts=[title,text,ul];
   if(lost.length){const p=$('p',`${lost.length===1?'One':lost.length} of them ${lost.length===1?'isn’t':'aren’t'} in your save. Some games only add things once you’ve done them. If you have done ${lost.length===1?'it':'one of them'}, the match is wrong.`);p.style.cssText='margin:0 0 10px;font-size:13px';parts.push(p)}
   const say=()=>{const wrong=rows.filter(r=>left.has(r.id));return `I checked the save map in the tracker you made${d.game?` for ${d.game}`:''} against my save.\n\n${wrong.length?`Wrong, so correct or remove them:\n${wrong.map(r=>`- ${r.id} (${name(r)}): the save says ${r.value||'not done'}`).join('\n')}\n\n`:''}${lost.length?`Not found in my save. Check the place, or keep it if the game only adds it when it's done:\n${lost.map(r=>`- ${r.id} (${name(r)})`).join('\n')}\n\n`:''}Correct the map by the rules you were given, and never guess. ${ONLY}`};
   const note=$('p','');note.setAttribute('role','alert');note.style.cssText='margin:0 0 12px;font-weight:600;color:light-dark(#8a3a30,#f0b6a8)';note.hidden=true;
   const row=document.createElement('div');row.style.cssText='display:flex;gap:10px;flex-wrap:wrap';
   const go=$('button',fresh?'Turn on':'Save',async()=>{go.disabled=true;note.hidden=true;try{await post({do:'on',skip:[...left],offline:Boolean(offline?.checked),learn:!study||study.checked});told=null;shown='';await look();box.close()}catch(e){note.textContent=e.message;note.hidden=false;go.disabled=false}}),no=$('button',fresh?'Not now':'Close',()=>box.close()),fix=$('button','Copy a report for my AI',async()=>{await copy(say());fix.textContent='Copied. Paste it in your AI'});
   go.style.cssText=no.style.cssText=fix.style.cssText=css;go.style.background=go.style.borderColor='#3f6650';go.style.color='#fff';
   let offline=null,study=null;if(fresh){if(d.warning){const l=document.createElement('label'),t=$('span','I play this in single player.');offline=document.createElement('input');offline.type='checkbox';offline.id='play-offline';offline.style.cssText='width:18px;height:18px;flex:none';l.style.cssText='display:flex;gap:10px;align-items:center;margin:0 0 12px;font-weight:600;cursor:pointer';l.append(offline,t);const dim=()=>{go.disabled=!offline.checked;go.style.opacity=go.disabled?'.5':'1'};offline.addEventListener('change',dim);dim();
    const w=$('p',`⚠ ${d.warning}`);w.style.cssText='margin:0 0 10px;padding:10px 12px;border-radius:10px;background:light-dark(#fdf1dc,#4a3d22);font-size:14px';parts.push(w,l)}
    if(now?.learns!==false){const k=document.createElement('label'),words=document.createElement('span'),b=document.createElement('b'),small=document.createElement('small');study=document.createElement('input');study.type='checkbox';study.checked=!now?.learning?.off;study.id='play-learn';study.style.cssText='width:18px;height:18px;flex:none;margin-top:2px';b.textContent='Go on learning while I play.';small.textContent='So more can tick itself later. It keeps copies of your save on this PC, up to 100 MB. You can stop at any time.';small.style.cssText='display:block;font-size:13px';words.append(b,small);k.style.cssText='display:flex;gap:10px;align-items:flex-start;margin:0 0 12px;cursor:pointer';k.append(study,words);parts.push(k)}}
   const more=document.createElement('details'),sum=document.createElement('summary'),tools=document.createElement('div');sum.textContent='Something’s wrong?';sum.style.cssText='cursor:pointer;padding:12px 0 8px;font-weight:600';tools.style.cssText='display:flex;gap:10px;flex-wrap:wrap';
   const own=(l,f)=>{const b=$('button',l,f);b.style.cssText=css;return b},how=$('p','Send your AI the report. It gives you a corrected map, and you paste that here.');how.style.cssText='margin:0 0 10px;font-size:13px';
   tools.append(fix,own('Paste the new map',paste),...(fresh&&game.exe?[own('Choose another game',()=>ask(true))]:[]),own('Start again with my save',()=>build(Boolean(now?.learnt))));more.append(sum,how,tools);
   if(fresh&&d.place){const p=$('p',`Game found in: ${d.place}`);p.style.cssText='margin:0 0 10px;font-size:13px';parts.splice(2,0,p)}
   row.append(go,no);box.replaceChildren(...parts,note,row,more);if(!box.open)box.showModal();(offline||go).focus();
  }
  // A corrected map by itself. The guide, its ticks and its artwork stay as they are.
  function paste(){
   const title=$('h2','Paste the new map');title.id='play-title';title.style.cssText='margin:0 0 8px;font-size:19px';
   const text=$('p','Paste everything your AI gave you. Only the map in this guide changes. Your ticks stay.');text.style.margin='0 0 10px';
   const t=document.createElement('textarea');t.setAttribute('aria-label','The new map');t.rows=9;t.spellcheck=false;t.style.cssText='width:100%;box-sizing:border-box;margin:0 0 12px;padding:10px;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px;background:light-dark(#fff,#323026);color:inherit;font:12px/1.5 ui-monospace,Consolas,monospace';
   const note=$('p','');note.setAttribute('role','alert');note.style.cssText='margin:0 0 12px;font-weight:600;color:light-dark(#8a3a30,#f0b6a8)';note.hidden=true;
   const row=document.createElement('div');row.style.cssText='display:flex;gap:10px;flex-wrap:wrap';
   const go=$('button','Use this map',async()=>{go.disabled=true;note.hidden=true;try{await post({do:'map',text:t.value});location.reload()}catch(e){note.textContent=e.message;note.hidden=false;go.disabled=false}}),no=$('button','Cancel',()=>box.close());
   go.style.cssText=no.style.cssText=css;go.style.background=go.style.borderColor='#3f6650';go.style.color='#fff';row.append(go,no);box.replaceChildren(title,text,t,note,row);if(!box.open)box.showModal();t.focus();
  }
  // Taking back what the save ticked. What was ticked by hand stays.
  function takeBack(){
   const u=now?.undo;if(!u)return;const title=$('h2','Undo what your save ticked');title.id='play-title';title.style.cssText='margin:0 0 8px;font-size:19px';
   const text=$('p','What you ticked by hand stays. It’s turned off afterwards, so the same things aren’t ticked straight away again. When you turn it on, untick the matches that were wrong.');text.style.margin='0 0 12px';
   const set=document.createElement('div');set.setAttribute('role','radiogroup');set.setAttribute('aria-label','What to undo');set.style.cssText='display:grid;gap:8px;margin:0 0 14px';
   const things=n=>`${n} ${n===1?'thing':'things'}`,choices=[...(u.times>1?[['last',`Only the last time: ${things(u.last.count)}, ${when(u.last.at)}`,u.last.names.join(', ')+(u.last.count>u.last.names.length?' and more':'')]]:[]),['all',`Everything your save ticked: ${things(u.all)}`,`Since ${when(u.since)}`]];
   choices.forEach(([v,l,more],n)=>{const box_=document.createElement('label'),r=document.createElement('input'),t=document.createElement('span'),s=document.createElement('small');r.type='radio';r.name='undo';r.value=v;r.checked=!n;r.style.cssText='width:18px;height:18px;flex:none';box_.style.cssText='display:flex;gap:10px;align-items:center;padding:10px 12px;border:1px solid light-dark(#cfdbd0,#5a5a4c);border-radius:10px;cursor:pointer';t.textContent=l;s.textContent=more;s.style.cssText='display:block;font-size:13px;opacity:.8;overflow-wrap:anywhere';t.append(s);box_.append(r,t);set.append(box_)});
   const note=$('p','');note.setAttribute('role','alert');note.style.cssText='margin:0 0 12px;font-weight:600;color:light-dark(#8a3a30,#f0b6a8)';note.hidden=true;const row=document.createElement('div');row.style.cssText='display:flex;gap:10px;flex-wrap:wrap';
   const go=$('button','Undo',async()=>{go.disabled=true;const last=set.querySelector('input:checked').value==='last';busy=true;
    // The guide has to be still: what it says afterwards would bring everything back.
    await new Promise(r=>setTimeout(r,900));const src=frame.src;frame.src='about:blank';try{await pending}catch{}
    try{await post({do:'undo',last});location.reload()}catch(e){frame.src=src;busy=false;note.textContent=e.message;note.hidden=false;go.disabled=false}}),no=$('button','Cancel',()=>box.close());
   go.style.cssText=no.style.cssText=css;go.style.background=go.style.borderColor='#3f6650';go.style.color='#fff';row.append(go,no);box.replaceChildren(title,text,set,note,row);if(!box.open)box.showModal();set.querySelector('input').focus();
  }
  window.addEventListener('message',async e=>{
   if(e.source!==frame.contentWindow||e.data?.kind!=='your-media-dashboard-play-did-v1'||busy&&!now?.on)return;
   try{await fetch(api+'?did',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({do:'did',before:e.data.before,after:e.data.after})});await look()}catch{}
  });
  async function stop(){try{now=await post({do:'off'});told=null;draw();frame.contentWindow.postMessage({kind:'your-media-dashboard-play-v1',items:{},first:false,read:null},'*')}catch(e){alert(e.message)}}
  frame.addEventListener('load',()=>{told=null;look()});setInterval(look,4000);look();
 }
 return {start};
})();
