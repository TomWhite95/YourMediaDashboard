/* The strip above a guide: one line that says one thing, at most one button for it, and Options for the rest.
   It also passes on to the guide what the game's save says is done, and has the windows for turning that on and putting it right. */
'use strict';
const GuideBar=(()=>{
 const el=id=>document.getElementById(id),make=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
 const many=(n,w,ws)=>`${n.toLocaleString()} ${n===1?w:ws||w+'s'}`,size=n=>n<1048576?`${Math.max(1,Math.round(n/1024))} KB`:`${(n/1048576).toFixed(n<10485760?1:0)} MB`;
 const times=n=>n===1?'once':n===2?'twice':`${n.toLocaleString()} times`;
 const when=at=>{const d=new Date(at),now=new Date(),day=new Date(now-864e5).toDateString()===d.toDateString()?'Yesterday':d.toDateString()===now.toDateString()?'Today':d.toLocaleDateString(undefined,{day:'numeric',month:'short'});return `${day}, ${d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'})}`};
 const remember=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch{return null}};
 const PC='Do this on the PC you play on.',ONLY='Give me only the corrected map, complete, as JSON in one code block. I paste it into my dashboard, so no tracker and no other files.';
 function start(at){
  const {id,csrf,game,broken,steam,own,art}=at,frame=el('guide-frame'),strip=el('strip'),line=el('strip-line'),said=el('strip-say'),act=el('strip-act'),no=el('strip-no'),options=el('strip-options'),reads=at.reads;
  let quiet=null,heard='',now=null,told=null,busy=false,fail='',plainScore='',last='',act_=null,no_=null;
  const ask=async(url,body)=>{const r=await fetch(url,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify(body)}),d=await r.json().catch(()=>null);if(!r.ok)throw Error(d?.error||'That didn’t work. Try again.');return d};
  const post=body=>ask(`/api/items/${id}/play`,body),maps=body=>ask('/api/maps',body);
  const copy=async text=>{try{await navigator.clipboard.writeText(text)}catch{const t=document.createElement('textarea');t.value=text;(document.querySelector('dialog[open]')||document.body).append(t);t.select();document.execCommand('copy');t.remove()}};
  // Ask my AI has what was learnt already. Without that, Make a guide finds the save first.
  const build=learnt=>{if(learnt){remember('ask-ai',String(id));location.href='/#ask-ai'}else{remember('make-upgrade',id+(now?.follows?'=':''));location.href='/#make'}},ownVersion=go=>{remember('remake',id+(go===true||own.mine?'=':''));location.href='/#remake'};
  const learnt=()=>Boolean(now?.learnt),learning=()=>now?.learning&&!now.learning.off&&now.learns!==false&&!now.learning.blind;

  // ---------------------------------------------------------------- the one line. The first that's true is the most pressing.
  function state(){
   const s=now,site=steam?.site,wait=text=>({say:text,tone:'hand'});
   if(fail)return {say:`Your ticks aren’t being saved: ${fail}`,tone:'bad'};
   if(heard)return {say:heard,tone:'ok'};
   if(quiet?.on&&quiet.asks[0]){const q=quiet.asks[0];return {say:`${q.name}${q.count?`: ${q.n} more`:''}. Is that right?`,tone:'do',act:['Yes',()=>answer(q,true)],no:()=>answer(q,false),noText:'No'}}
   if(!reads)return wait(at.type==='shows'?'You tick episodes here':'You tick this one by hand');
   if(!s)return steam?.live?{say:'Ticking itself',tone:'ok'}:wait('');
   if(!s.refused&&!s.ruled){
    if(s.on&&s.new)return {say:'New save found. What is it?',tone:'do',act:['Have a look',newSave]};
    if(s.on&&s.paused)return {say:s.paused.why==='update'?'Paused: is this still right after the update?':'Paused: is this your own save?',tone:'do',act:['Have a look',paused]};
    if(s.on&&s.again==='waiting')return wait('Started again. Waiting for your next save');
    if(s.on&&s.again==='same'&&remember('again-same-'+id)!==String(at.started))return {say:'Started again, but this still looks like your old game',tone:'do',act:['Have a look',oldGame],no:()=>{remember('again-same-'+id,String(at.started));draw()}};
    if(s.on&&s.problem)return {say:s.problem==='missing'?'Can’t find your save':'Can’t read your save',tone:'do',act:['Find it',find]};
    if(s.waiting==='locked'&&!s.learning&&s.here)return {say:'The game locks its save, so tick this one by hand',tone:'do',act:['OK',async()=>{await post({do:'unlearn'});await look()}]};
    if(broken)return {say:'This guide can’t read your save yet',tone:'do',act:['Have a look',mistake]};
    if(s.follows&&!s.on)return {say:'This guide can tick itself',tone:'do',act:['Turn it on',()=>turnOn(false)]};
    if(s.better||s.newer){const n=s.better||s.newer;return {say:`${n.toLocaleString()}${s.follows?' more':''} can tick ${n===1?'itself':'themselves'} now`,tone:'do',act:['Add them',more]}}
    if(s.ready)return {say:`${s.ready.toLocaleString()} can tick themselves now`,tone:'do',act:['Add them',ready]};
    if(!s.follows&&s.here&&learning()&&s.learning.alone&&s.learning.plain)return {say:'Found your save, and it can be read',tone:'do',act:['Make it tick itself',()=>build(true)]};
   }
   if(steam&&!steam.live&&remember('strip-away-'+site)!=='1')return {say:`This guide ticks itself once ${site} is connected`,tone:'do',act:[site==='Steam'?'Connect Steam':'Connect it',connect],no:()=>{remember('strip-away-'+site,'1');draw()}};
   if(!s.refused&&!s.ruled&&s.here&&s.ask)return {say:'Your AI could work out more',tone:'do',act:['Ask my AI',()=>build(true)],no:async()=>{await post({do:'sent'});await look()}};
   if(s.on||steam?.live)return {say:'Ticking itself',tone:'ok'};
   if(s.waiting&&!s.refused&&!s.ruled)return wait('Waiting for your first save. Play as usual');
   return wait('You tick this one by hand');
  }
  const connect=()=>location.href=steam.site==='Steam'?'/#steam':'/#make';
  function draw(){
   const s=state(),key=JSON.stringify([s.say,s.tone,s.act?.[0],s.no?s.noText||1:0]);act_=s.act?.[1]||null;no_=s.no||null;window.AutoTick?.set('save',now?.ids||[],now?.on);
   if(key===last)return;last=key;const held=document.activeElement===act||document.activeElement===no;
   if(said.textContent!==s.say)said.textContent=s.say;line.dataset.tone=s.tone;act.hidden=!s.act;act.textContent=s.act?.[0]||'';no.hidden=!s.no;no.textContent=s.noText||'Not now';strip.classList.toggle('acts',Boolean(s.act));if(held&&!s.act)options.focus();
  }
  async function answer(q,yes){
   if(!yes){await ask('/api/builder/'+id,{do:'no',id:q.id});quiet.asks.shift();last='';draw();return}
   const r=await ask('/api/builder/'+id,{do:'yes',id:q.id,n:q.n});quiet.asks.shift();heard=r.grown.length?`${r.grown.length===1?`“${r.grown[0].split(' - ')[0]}” counts by itself`:`${r.grown.length} more count by themselves`} from now on`:r.proven?`Got it. ${q.name} is proven`:r.once?'Got it. I can’t be sure enough, so tick it yourself':'Got it. One more like that and it’s proven';
   last='';draw();setTimeout(()=>{heard='';last='';draw();if(r.grown.length){told=null;frame.src=frame.src}else look()},4500);
  }
  const press=(b,what)=>b.addEventListener('click',async()=>{const f=what();if(!f)return;b.disabled=true;try{await f()}catch(e){tell_(e.message)}finally{b.disabled=false}});
  press(act,()=>act_);press(no,()=>no_);const tell_=text=>typeof say==='function'?say(text,true):alert(text);

  // ---------------------------------------------------------------- the windows
  const win=make('dialog','win');win.setAttribute('aria-labelledby','win-title');document.body.append(win);
  let closing=null;win.addEventListener('close',()=>{const f=closing;closing=null;f?.();(back?.isConnected&&!back.hidden?back:options).focus()});let back=null;
  win.addEventListener('click',e=>{if(e.target===win)win.close()});
  const b=(label,fn,cls)=>{const x=make('button',cls||'',label);x.type='button';x.addEventListener('click',fn);return x};
  const p=(text,cls)=>make('p',cls||'',text);
  const list=rows=>{const ul=make('ul','win-list');ul.append(...rows);return ul};
  // title, what's in it, and the buttons at the bottom. Whatever goes wrong is said in the window itself.
  function show(title,parts,buttons,first){
   const box=make('div','win-in'),top=make('div','win-top'),h=make('h2','',title),x=b('✕',()=>win.close(),'win-x'),note=p('','win-bad'),row=make('div','win-do');h.id='win-title';h.tabIndex=-1;x.setAttribute('aria-label','Close');note.setAttribute('role','alert');note.hidden=true;top.append(h,x);
   const go=(label,fn,cls)=>{const y=b(label,async()=>{y.disabled=true;note.hidden=true;try{await fn(y)}catch(e){note.textContent=e.message;note.hidden=false}finally{y.disabled=y.dataset.off==='1'}},cls);return y};
   row.append(...buttons.map(([label,fn,cls])=>go(label,fn,cls)));box.append(top,...parts,note,row);win.replaceChildren(box);
   if(!win.open){if(opts.open){leaving=true;opts.close()}back=document.activeElement===document.body?options:document.activeElement;win.showModal()}win.scrollTop=0;(first||row.querySelector('.main')||row.querySelector('button')||h).focus();return {box,row,note,go};
  }
  const shut=()=>win.close();
  const nameOf=r=>r.name||r.id.replace(/^.*?-(?=ach|obj|side|main)/,'').replace(/[-_/]+/g,' ');
  const doneRow=(r,small,end)=>{const li=make('li'),d=make('div','win-row'),t=make('span','',nameOf(r)),ok=make('span','win-ok','✓');ok.setAttribute('aria-hidden','true');if(small)t.append(make('small','',small));d.append(ok,t,...(end?[end]:[]));li.append(d);return li};
  const tickRow=(r,left)=>{const li=make('li'),l=make('label','win-row'),c=make('input'),w=make('span','win-is'+(r.value?' done':r.there?'':' lost'),r.value?r.value>1?`Done (${r.value})`:'Done':r.there?'Not yet':'Not in your save');c.type='checkbox';c.checked=!left.has(r.id);c.addEventListener('change',()=>c.checked?left.delete(r.id):left.add(r.id));l.append(c,make('span','',nameOf(r)),w);li.append(l);return li};
  const ranked=rows=>{const n=r=>r.value?0:r.there?1:2;return [...rows].sort((a,z)=>n(a)-n(z))};
  const details=(title,...parts)=>{const d=make('details'),s=make('summary','',title);d.append(s,...parts);return d};
  const bullets=lines=>{const ul=make('ul');ul.append(...lines.map(t=>make('li','',t)));return ul};
  const careful=()=>{const t=p('It only reads your save. It never changes it. It’s experimental, so ','small'),a=make('a','','download a backup');a.href='/api/backup';t.append(a,' first. It’s new and may have bugs.');return t};
  const how=()=>{const inside=game.files.filter(f=>!f.includes('\\')),outside=game.files.filter(f=>f.includes('\\'));return details('How it works',bullets([
   ...(game.files.length?[`Your dashboard reads ${[inside.length?`${inside.join(' and ')} in the game’s folder`:'',outside.length?`${outside.join(' and ')} on this PC`:''].filter(Boolean).join(', and ')}. Only what’s done goes to the guide.`]:[]),
   'It ticks while the guide is open. Anything you did in the meantime is ticked the next time you open it.','Things you untick yourself stay unticked.','Games that run with anti-cheat are ruled out.','The guide decides what is read. If somebody else made this guide, only turn this on if you trust them.',
   ...(now?.learns!==false?['It goes on learning while you play, so more can tick itself later. It keeps copies of your save on this PC, up to 100 MB. Switch it off in Options at any time.']:[])]))};

  // ---- turning it on: a few things the save says are done, and one question
  async function turnOn(pick){
   show('Looking at your save…',[p(pick&&game.exe?`A Windows window opens on your PC. Choose the game itself: ${game.exe}, not a shortcut to it.`:'This takes a moment.')],[['Not now',shut,'link']]);
   try{
    if(now?.better){await maps({do:'better',item:id});await look()}
    const d=await post({do:'check',ask:Boolean(pick)});if(!win.open)return;if(d.matches)return right(d);throw Error('No game was chosen.')
   }catch(e){if(!win.open)return;const w=show('That didn’t work',[p(e.message)],[['Try again',()=>turnOn(false),'main'],...(game.exe&&now?.here?[['Choose the game myself',()=>turnOn(true)]]:[]),['Not now',shut,'link']])}
  }
  const learnBox=()=>{if(now?.learns===false)return null;const l=make('label','win-tick'),c=make('input'),t=make('span','','Learn while I play.');c.type='checkbox';c.id='play-learn';c.checked=!now?.learning?.off;t.append(make('small','','So more can tick itself later. It keeps copies of your save on this PC, up to 100 MB. You can stop at any time.'));l.append(c,t);return l};
  function single(d){
   if(!d.warning)return null;const w=make('p','win-warn',d.warning),l=make('label','win-tick'),c=make('input');c.type='checkbox';c.id='play-offline';l.append(c,make('span','','I play this in single player.'));return {parts:[w,l],box:c,gate(go){const set=()=>{go.dataset.off=c.checked?'':'1';go.disabled=!c.checked};c.addEventListener('change',set);set()}};
  }
  const on=async(skip,offline,learn)=>{await post({do:'on',skip:[...skip],offline,learn});told=null;last='';await look();shut();if(typeof say==='function')say('✓ It ticks itself from now on')};
  function right(d){
   const left=new Set(d.skip),done=d.matches.filter(r=>r.value&&!left.has(r.id)),one=single(d),few=done.filter(r=>r.name).concat(done.filter(r=>!r.name)).slice(0,3);
   const parts=few.length?[p('Your save says you’ve done these. If they’re right, turn it on. You can fix any others as you go.'),list(few.map(r=>doneRow(r)))]:[p('Your save says nothing in this guide is done yet. That’s right if you’ve only just started.')];
   if(d.place)parts.push(p(`Game found in: ${d.place}`,'small'));if(one)parts.push(...one.parts);
   const w=show('Does this look right?',parts,[['Yes, turn it on',()=>on(left,Boolean(one?.box.checked),true),'main'],['No, something’s off',()=>everything(d,true)]],one?.box);w.box.append(Object.assign(careful(),{style:'margin:14px 0 0'}),how());one?.gate(w.row.querySelector('.main'));
  }

  // ---- everything it reads, for when something's off
  function report(d,left){
   const wrong=d.matches.filter(r=>left.has(r.id)),lost=d.matches.filter(r=>!r.there);
   return `I checked the save map in the tracker you made${d.game?` for ${d.game}`:''} against my save.\n\n${wrong.length?`Wrong, so correct or remove them:\n${wrong.map(r=>`- ${r.id} (${nameOf(r)}): the save says ${r.value||'not done'}`).join('\n')}\n\n`:''}${lost.length?`Not found in my save. Check the place, or keep it if the game only adds it when it's done:\n${lost.map(r=>`- ${r.id} (${nameOf(r)})`).join('\n')}\n\n`:''}Correct the map by the rules you were given, and never guess. ${ONLY}`;
  }
  function everything(d,fresh){
   const left=new Set(d.skip),rows=d.matches,done=rows.filter(r=>r.value).length,lost=rows.filter(r=>!r.there).length,one=fresh?single(d):null,learn=fresh?learnBox():null,ul=list(ranked(rows).map(r=>tickRow(r,left)));ul.tabIndex=0;ul.setAttribute('aria-label','Everything it reads');
   const parts=[p(`Your save says ${done} of ${rows.length} ${rows.length===1?'is':'are'} done. ${fresh?'Untick any that are wrong. Nothing is ticked in your guide until you turn it on.':'Untick any that are wrong, and they’re left alone from now on. What’s ticked in your guide already stays.'}`),ul];
   if(lost)parts.push(p(`${lost===1?'One':lost} of them ${lost===1?'isn’t':'aren’t'} in your save. Some games only add things once you’ve done them. If you have done ${lost===1?'it':'one of them'}, it’s in the wrong place.`,'small'));
   if(one)parts.push(...one.parts);if(learn)parts.push(learn);
   const w=show('Everything it reads',parts,[[fresh?'Turn it on':'Save',()=>on(left,Boolean(one?.box.checked),!learn||el('play-learn').checked),'main'],[fresh?'Not now':'Close',shut],...(!fresh&&now?.undo?[['Undo what ticked itself',undo,'link far']]:[])],one?.box);
   const tools=make('div','win-tools'),copier=b('Copy a report for my AI',async()=>{await copy(report(d,left));copier.textContent='Copied. Paste it in your AI'});
   tools.append(copier,...(now?.here?[b('Paste what it gave me',()=>paste(()=>everything(d,fresh)))]:[]),...(game.exe&&now?.here?[b('Choose another game',()=>turnOn(true))]:[]),...(now?.here?[b('Make it again from my save',()=>build(learnt()))]:[]));
   w.box.append(details('Most of it is wrong?',p('Send your AI the report. It gives you a corrected version, and you paste that here.','small'),tools));one?.gate(w.row.querySelector('.main'));
  }
  // A corrected map by itself. The guide, its ticks and its artwork stay as they are.
  function paste(cancel){
   const t=make('textarea');t.setAttribute('aria-label','What your AI gave you');t.rows=9;t.spellcheck=false;
   show('Paste what your AI gave you',[p('Paste all of it. Only the part that reads your save changes. Your ticks stay.'),t],[['Use this',async()=>{await post({do:'map',text:t.value});location.reload()},'main'],['Cancel',cancel||shut]],t);
  }
  function mistake(){
   const text=`The save map (the play-sync block) in the tracker you made has a mistake, so my dashboard ignores it: ${broken}. Please correct it by the rules you were given, and check it with code. ${ONLY}`;
   show('This guide can’t read your save yet',[p(`The part that reads it has a mistake: ${broken}.`),p('The AI that made the guide can put it right. Until then, tick by hand.')],[['Copy this for my AI',async y=>{await copy(text);y.textContent='Copied. Paste it in your AI'},'main'],...(now?.here?[['Paste what it gave me',()=>paste(mistake)]]:[]),['Close',shut,'link']]);
  }

  // ---- something ticked wrong
  // The guide has to be still while its progress changes: what it says afterwards would bring everything back.
  async function still(work){busy=true;await new Promise(r=>setTimeout(r,900));const src=frame.src;frame.src='about:blank';try{await pending}catch{}try{return await work()}finally{told=null;frame.src=src;busy=false}}
  async function wrong(){
   const {ticks}=await post({do:'last'});if(opts.open)leaving=true;const rows=ticks.slice(0,8);
   const row=r=>{const x=b('That’s wrong',async()=>{win.querySelectorAll('.win-list button').forEach(y=>y.disabled=true);x.textContent='…';try{const d=await still(()=>post({do:'wrong',id:r.id}));li.classList.add('win-gone');li.querySelector('.win-ok').textContent='–';const s=li.querySelector('small');s.textContent=d.unticked?'Unticked. It won’t tick itself again.':'It won’t tick itself again. If it’s still ticked in the guide, untick it there.';x.remove();await look()}catch(e){x.textContent='That’s wrong';w.note.textContent=e.message;w.note.hidden=false}win.querySelectorAll('.win-list button').forEach(y=>y.disabled=false);(win.querySelector('.win-list button')||w.row.querySelector('.main')).focus()}),li=doneRow(r,when(r.at),x);x.setAttribute('aria-label',`That’s wrong: ${nameOf(r)}`);return li};
   const w=show('What ticked wrong?',rows.length?[p('Here’s what ticked itself last. Press the wrong one, and it unticks and stays that way.'),list(rows.map(row))]:[p('Nothing has ticked itself yet. When something does, it’s listed here.')],
    [['Done',shut,'main'],...(now?.on?[['Show older ones',async()=>everything(await post({do:'matches'}),false),'link']]:[]),...(now?.undo?[['Undo the last lot',()=>undo(true),'link far']]:[])]);
  }
  // Taking back what the save ticked. What was ticked by hand stays.
  function undo(justLast){
   const u=now?.undo;if(!u)return;const things=n=>many(n,'thing'),set=make('ul','win-list');set.setAttribute('role','radiogroup');set.setAttribute('aria-label','What to undo');
   [['last',`Only the last lot: ${things(u.last.count)}, ${when(u.last.at)}`,u.last.names.join(', ')+(u.last.count>u.last.names.length?' and more':'')],...(u.times>1?[['all',`Everything your save ticked: ${things(u.all)}`,`Since ${when(u.since)}`]]:[])].forEach(([v,l,small],n)=>{const li=make('li'),lab=make('label','win-row'),r=make('input'),t=make('span','',l);r.type='radio';r.name='undo';r.value=v;r.checked=justLast===true?!n:n===(u.times>1?1:0);t.append(make('small','',small));lab.append(r,t);li.append(lab);set.append(li)});
   show('Undo what ticked itself',[p('What you ticked by hand stays. It stops ticking itself afterwards, so the same things aren’t ticked straight away again.'),set],[['Undo',async()=>{await still(()=>post({do:'undo',last:set.querySelector('input:checked').value==='last'}));await look();shut()},'main'],['Cancel',shut]],set.querySelector('input:checked'));
  }

  // ---- more is ready
  async function more(){
   show('Looking…',[p('This takes a moment.')],[['Not now',shut,'link']]);const shared=!now.better;let d=null;
   try{
    if(shared){await maps({do:'get',game:now.title});await look();if(!now.better){show('Nothing new for this guide',[p('Somebody worked out more about this game, and your dashboard has it now. None of it is in this guide.')],[['OK',shut,'main']]);return}}
    if(!now.on||!now.follows)return turnOn(false);
    d=await post({do:'more'});
   }catch(e){if(win.open)show('That didn’t work',[p(e.message)],[['Close',shut,'main']]);return}
   if(!win.open)return;const left=new Set(),rows=ranked(d.matches),n=rows.length;
   show(`${n.toLocaleString()} more can tick ${n===1?'itself':'themselves'}`,[p(`${shared?'Somebody else worked these out.':'It worked these out while you played.'} Untick any that look wrong.`),list(rows.map(r=>tickRow(r,left))),...(d.also?.length?[p(`For these it also reads ${d.also.join(' and ')}. It never changes anything.`,'small')]:[])],
    [['Add them',async()=>{await post({do:'add',skip:[...left]});told=null;last='';await look();shut();frame.src=frame.src},'main'],['Not now',async()=>{await maps({do:'no',item:id});await look();shut()}]]);
  }
  // A guide without the part that reads a save. It needs a new version, and there are two ways to one.
  function ready(){
   const n=now.ready;show(`${n.toLocaleString()} can tick themselves now`,[p('Your dashboard worked out where the game keeps them. This guide can’t read a save yet, so it needs a new version. Without AI it gets a plainer look. Your AI can keep this one. What you’ve ticked stays ticked.')],
    [...(own.can?[['Make my own version, without AI',()=>ownVersion(true),'main']]:[]),...(now.here?[['Keep its look, with my AI',()=>build(true),own.can?'':'main']]:[]),['Not now',async()=>{await maps({do:'no',item:id});await look();shut()},'link']]);
  }

  // ---- paused, or the save is gone
  function paused(){
   const s=now.paused,n=s.many,why={update:'Its save may be written in another way now, so what it reads could be wrong.',lost:`${many(n,'thing')} it said ${n===1?'was':'were'} done ${n===1?'isn’t':'aren’t'} any more. A new game, another profile, or somebody else playing?`,jump:`${many(n,'new thing')} ${n===1?'is':'are'} done all at once. Is this your own save?`}[s.why];
   show(s.why==='update'?'Is this still right?':'Is this your own save?',[p(`It paused, because ${s.text}. ${why}`),p('Nothing was ticked.')],[['Yes, go on',async()=>{await post({do:'carry'});told=null;last='';await look();shut()},'main'],...(s.why==='lost'?[['I started again',again]]:[]),['Show me what it reads',async()=>everything(await post({do:'matches'}),false)],...(now.undo?[['Undo…',undo,'link']]:[]),['Turn it off',async()=>{await stop();shut()},'link']]);
  }
  // A save that wasn't there before. Nothing is ticked from it until there's an answer, and no answer is fine.
  function newSave(){
   const n=now.new,say=async(what,said)=>{await post({do:'save',what,key:n.key});if(what==='new')return reload(said);told=null;last='';await look();shut();if(said)tell2(said)},big=(label,small,fn)=>{const li=make('li'),x=make('button','win-row win-pick'),t=make('span','',label);x.type='button';t.append(make('small','',small));x.append(t);li.append(x);x.addEventListener('click',async()=>{for(const y of win.querySelectorAll('button'))y.disabled=true;try{await fn()}catch(e){box.note.textContent=e.message;box.note.hidden=false}for(const y of win.querySelectorAll('button'))y.disabled=false});return li};
   const box=show('New save found. What is it?',[p(`${n.name?n.name+', saved':'Saved'} ${when(n.at)}. ${n.done?`${many(n.done,'thing')} ${n.done===1?'is':'are'} done in it. `:''}${n.same?'It’s in the same file as yours, but it doesn’t go on from it.':'It doesn’t go on from the one you played before.'}`),
    list([big('Count it too','It’s mine as well. Both tick this guide, like a save for each faction',()=>say('count','✓ Both count from now on')),big('New playthrough','The same as Start again. What you had can be brought back, and what was learnt stays',()=>say('new','✓ Started again. Options can bring back what you had')),big('Ignore it','It’s somebody else’s. Nothing is ticked from it, or learnt from it',()=>say('ignore','✓ Left out'))]),p('Nothing is ticked from it until you say. You can also leave it for later.','small')],[['Later',shut]],null);box.box.querySelector('.win-pick').focus();
  }
  function find(){
   show(now.problem==='missing'?'Can’t find your save':'Can’t read your save',[p('Nothing is lost, and it keeps trying. If you moved the game, or play it somewhere else now, let it look again.')],[['Look again',()=>turnOn(false),'main'],...(game.exe&&now.here?[['Choose the game myself',()=>turnOn(true)]]:[]),['Turn it off',async()=>{await stop();shut()},'link']]);
  }

  // ---- starting again. What's on the page is from before, so it's closed first and loaded anew afterwards.
  const anew=body=>still(()=>ask(`/api/items/${id}/again`,body)),reload=said=>{try{sessionStorage.setItem('again-said',said)}catch{}location.reload()};
  async function again(){
   const w=Again.words(await(await fetch(`/api/items/${id}/again`,{credentials:'same-origin'})).json()),parts=w.say.map(t=>p(t));let set=null;
   if(w.choice){set=make('ul','win-list');set.setAttribute('role','radiogroup');set.setAttribute('aria-label','What about those');set.append(...w.choice.map(([v,l,small],n)=>{const li=make('li'),lab=make('label','win-row'),r=make('input'),t=make('span','',l);r.type='radio';r.name='again';r.value=v;r.checked=!n;t.append(make('small','',small));lab.append(r,t);li.append(lab);return li}));parts.splice(1,0,set)}
   if(w.how){const d=details(w.how.title,bullets(w.how.lines));if(w.how.link){const a=make('a','',w.how.link[0]+' ↗');a.href=w.how.link[1];a.target='_blank';a.rel='noopener noreferrer';d.append(a)}parts.push(d)}
   parts.push(p(w.small,'small'));
   show(w.title,parts,[[w.go,async()=>{await anew({do:'start',site:set?set.querySelector('input:checked').value:w.site});reload('✓ Started again. Options can bring back what you had')},'main'],['Cancel',shut]]);
  }
  function before(){const w=Again.back({type:at.type,before:at.before});show(w.title,w.say.map(t=>p(t)),[[w.go,async()=>{await anew({do:'back'});reload('✓ Back to what you had')},'main'],['Cancel',shut]])}
  function oldGame(){
   const n=now.held;show('Is this your new game?',[p(`Your save still says ${many(n,'thing')} from before ${n===1?'is':'are'} done, so ${n===1?'it isn’t':'they aren’t'} ticked. Anything new you do is.`),p('Still playing the old game? Then leave it. Once you start a new one, it notices by itself.'),p('Is it the new one? Some games keep what you’ve unlocked in every game. Then you can count it anyway.','small')],[['Leave it',async()=>{remember('again-same-'+id,String(at.started));last='';draw();shut()},'main'],['It’s my new game, count them',async()=>{await ask(`/api/items/${id}/again`,{do:'count'});told=null;last='';await look();shut()}]]);
  }
  try{const said=sessionStorage.getItem('again-said');if(said){sessionStorage.removeItem('again-said');setTimeout(()=>tell2(said),300)}}catch{}
  const tell2=text=>typeof say==='function'?say(text):null;

  // ---- the learning switch
  function learningOff(){
   const l=now.learning;show('It stopped learning',[p(`Keep what it learnt so far? The game saved ${times(l.saves)} and you ticked ${many(l.ticks,'thing')} since ${new Date(l.since).toLocaleDateString(undefined,{day:'numeric',month:'long'})}, and uses ${size(l.room)} of the ${size(l.most)} it may have for this game.`),p('If you keep it, it goes on from there when you switch it on again. Forgetting it deletes the copies and the notes from this PC. Your guide and its ticks stay.'+(now.here?'':' You can do that on the PC you play on.'),'small')],
    [['Keep it',shut,'main'],...(now.here?[['Forget it',async()=>{await post({do:'unlearn'});await look();shut()}]]:[])]);
  }

  // ---------------------------------------------------------------- Options
  const opts=make('dialog','opts');opts.id='opts';opts.setAttribute('aria-label','Options');document.body.append(opts);let leaving=false;
  const row=(label,small,fn,{sw,go,note}={})=>{const x=make(fn?'button':'div','opts-row'+(go?' opts-go':'')),t=make('span','',label);if(small)t.append(make('small','',small));x.append(t);if(sw!==undefined){x.setAttribute('role','switch');x.setAttribute('aria-checked',String(sw));x.append(make('em','',sw?'On':'Off'))}if(note)x.append(make('em','',note));if(fn){x.type='button';x.addEventListener('click',async()=>{x.disabled=true;try{await fn()}catch(e){tell_(e.message)}x.disabled=false;if(opts.open)fill(label)})}return x};
  const shutThen=fn=>async()=>{leaving=true;opts.close();back=options;await fn()};
  // Which saves it learns from. Closed at first, and it opens where it is. Names and the folder only show on the PC the game is on.
  let savesOpen=false,leaving_=false;
  function savesFold(){
   const s=now.saves,files=[...s.files].sort((a,b)=>a.out-b.out||b.at-a.at),on=files.filter(f=>!f.out),off=files.filter(f=>f.out),d=make('details','opts-saves'),sum=make('summary','',on.length?`${now.learning&&!now.learning.off?'Learning from':'Knows'} ${many(on.length,'save')}`:'Saves it leaves out'),ul=make('ul','opts-files');d.open=savesOpen;d.addEventListener('toggle',()=>{savesOpen=d.open});
   const line=(f,n)=>{const li=make('li',f.out?'off':''),t=make('span','',f.name||(f.out?'Another save':on.length>1?`Your save, ${n+1}`:'Your save'));t.append(make('small','',f.out?'Left out. Nothing is ticked or learnt from it':`${when(f.at)}. Saved ${times(f.times)}`));li.append(t);
    if(f===on[0])li.append(make('i','opts-latest','Latest'));if(f.out||leaving_&&on.length>1){const x=make('button','opts-leave',f.out?'Put it back':'Leave it out');x.type='button';x.setAttribute('aria-label',`${x.textContent}: ${f.name||'this save'}`);x.addEventListener('click',async()=>{x.disabled=true;try{await post({do:'leave',key:f.key,out:!f.out});leaving_=false;told=null;last='';await look()}catch(e){tell_(e.message)}if(opts.open)fill('')});li.append(x)}return li};
   ul.append(...on.slice(0,8).map(line),...off.map(line));d.append(sum,ul);if(on.length>8)d.append(p(`And ${many(on.length-8,'older one')}.`,'small'));
   const note=p('','small');if(on.length)note.append(s.folder?'In your game’s ':'Its name and folder only show on the PC you play on. ',...(s.folder?[make('b','',s.folder),' folder. ']:[]),`It only reads ${on.length===1?'it':'them'}. `);
   if(on.length>1&&!leaving_){const x=make('button','opts-link','Leave one out');x.type='button';x.addEventListener('click',()=>{leaving_=true;fill('');opts.querySelector('.opts-leave')?.focus()});note.append(x)}d.append(note);return d;
  }
  function progressLine(){
   const l=now.learning;if(now.learns===false)return 'Off for every game, in Settings under Guides';if(!l)return 'So more can tick itself later';if(l.blind)return 'The game locks this save, so there’s nothing to learn';
   if(l.off)return 'So more can tick itself later';if(!now.noted)return `Saved ${times(l.saves)}. Tick things soon after you do them`;return `${now.worked.toLocaleString()} of the ${many(now.noted,'thing')} you ticked worked out so far`;
  }
  function rows(){
   const s=now,out=[],site=steam?.site;if(reads&&s){
    const barred=s.refused||s.ruled,from=steam?.live?site:'';
    if(barred)out.push(row('Can’t tick itself',s.refused||s.ruled));
    else if(s.follows){const from_=`From your ${s.on&&s.runs>1?'saves':'save'}${from?` and ${from}`:''}${s.on&&s.read?`. Last read ${when(s.read).replace(/^Today, /,'')}`:''}${s.on&&s.several>1&&s.runs<2&&!s.saves?.files.some(f=>f.out)?`. The last played of ${s.several}`:''}`;
     out.push(row('Ticks itself',from_,s.on?stop:shutThen(()=>turnOn(false)),{sw:s.on}))}
    else{if(from)out.push(row('Ticks itself',`${steam.ticking===steam.whole?`From ${from}`:`${steam.ticking} of its ${steam.whole} achievements, from ${from}`}, ${steam.soon}`,null,{note:'On'}));
     if(!(from&&steam.ticking===steam.whole))out.push(row(from?'Make the rest tick itself':'Make it tick itself',s.here?s.waiting?'Looking out for your first save':'From your save. Experimental':PC,shutThen(()=>s.ready?ready():build(learnt())),{go:true}));if(!s.here)out.at(-1).disabled=!s.ready;
     if(s.waiting&&s.here)out.push(row('Stop looking for my save','',async()=>{await post({do:'unlearn'});await look()}))}
    if(!barred&&(s.on||s.learning)){const is=learning(),x=row('Learns while I play',progressLine(),is?async()=>{await post({do:'rest'});await look();leaving=true;opts.close();back=options;learningOff()}:async()=>{await post({do:'learn'});await look()},{sw:Boolean(is)});x.disabled=s.learns===false||Boolean(s.learning?.blind);out.push(x)}
    if(!barred&&s.saves&&(s.on||s.learning))out.push(savesFold());
    if(s.follows&&!barred)out.push(row('Something ticked wrong','',shutThen(wrong),{go:true}));
    if(steam&&!steam.live)out.push(row(`Connect ${site}`,'So its achievements tick themselves',connect,{go:true}));
   }
   if(own.can)out.push(row(own.mine?'Change my own version':'Make my own version',own.mine?'':'Change what’s in it, with or without AI',ownVersion,{go:true}));
   if(quiet?.can&&!(now?.refused||now?.ruled))out.push(row('Guide builder mode','Asks here about what your save points at, so more can tick itself. Nothing on your screen while you play. Experimental',async()=>{const r=await ask('/api/builder/'+id,{do:'quiet',on:!quiet.on});quiet={...quiet,on:r.on,asks:[]};if(r.grown?.length){told=null;frame.src=frame.src}last='';await look()},{sw:Boolean(quiet.on)}));
   if(at.type!=='shows'&&reads&&!(now?.refused||now?.ruled))out.push(row(quiet?.can?'Open the guide builder':'Open guide builder mode','Say what you did after a save, and more can tick itself. Experimental',async()=>{await ask('/api/builder/'+id,{do:'start'});location.href='/builder/'+id},{go:true}));
   if(at.episodes)out.push(row('Check for new episodes','It looks by itself once a day while you’re watching',async()=>{const r=await ask('/api/episodes/fresh',{item:id});leaving=true;opts.close();back=options;if(r.new)frame.src=frame.src;show(r.new?`${r.new.toLocaleString()} new ${r.new===1?'episode':'episodes'}`:'Nothing new',[p(r.new?'They’re in your guide. Your ticks stay.':'The list is up to date, and so are the dates.')],[['OK',shut,'main']])}));
   if(dared)out.push(row('Dares',Dares.line(),Dares.has()?shutThen(()=>Dares.open({show,p,shut})):Dares.again,{go:true}));
   out.push(row('Start again',at.type==='shows'?'Untick every episode, for another time through':'Wipe what’s ticked and begin from nothing',shutThen(again),{go:true}));
   if(at.before)out.push(row('Go back to before',`${Again.many(at.before.many,at)} ticked, from ${Again.day(at.before.at)}`,shutThen(before),{go:true}));
   if(plainScore)out.push(row('Your ticks are saved',plainScore));
   if(at.type==='games'&&!/Electron\//.test(navigator.userAgent))out.push(row('Download this guide','To keep or share. Without your artwork or your ticks',shutThen(async()=>{
    const res=await fetch(`/api/items/${id}/guide-file`,{credentials:'same-origin'}),r=await res.json().catch(()=>({}));if(!res.ok)throw Error(r.error||'That didn’t work. Try again.');
    const a=make('a'),u=URL.createObjectURL(new Blob([r.html],{type:'text/html'}));a.href=u;a.download=r.file;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000);
    say(r.pictures?`It’s in your downloads. ${r.pictures===1?'One picture is':`${r.pictures} pictures are`} part of the guide itself and still in it, so check before you share it.`:'✓ It’s in your downloads, without your artwork')})));
   out.push(row('Art and colours','',shutThen(looks),{go:true}));return out;
  }
  const stops=()=>[...opts.querySelectorAll('button:not(:disabled),summary')].filter(x=>x.getClientRects().length);
  function fill(keep){opts.replaceChildren(...rows());const all=stops();(keep&&all.find(x=>x.firstChild?.firstChild?.data===keep)||all[0])?.focus()}
  function open(){
   fill();opts.style.cssText='';if(matchMedia('(min-width:641px)').matches){const r=options.getBoundingClientRect();opts.style.top=r.bottom+8+'px';opts.style.right=Math.max(10,document.documentElement.clientWidth-r.right)+'px'}
   options.setAttribute('aria-expanded','true');leaving=false;opts.showModal();fill();
  }
  options.addEventListener('click',open);opts.addEventListener('close',()=>{options.setAttribute('aria-expanded','false');if(!leaving)options.focus();leaving=false});opts.addEventListener('click',e=>{if(e.target===opts)opts.close()});
  opts.addEventListener('keydown',e=>{const step={ArrowDown:1,ArrowUp:-1,Home:-99,End:99}[e.key];if(!step)return;e.preventDefault();const all=stops(),n=all.indexOf(document.activeElement);all[Math.abs(step)>1?step>0?all.length-1:0:(n+step+all.length)%all.length]?.focus()});
  addEventListener('resize',()=>{if(opts.open)opts.close()});

  // ---- art and colours: Find art, the guide's own Import art, and its colours
  let canImport=false;addEventListener('message',e=>{if(e.source===frame.contentWindow&&e.data?.kind==='your-media-dashboard-has-art-v1'){canImport=e.data.has===true}});
  frame.addEventListener('load',()=>frame.contentWindow?.postMessage({kind:'your-media-dashboard-art-host-v1'},'*'));
  function looks(){
   const pick=(label,small,fn)=>row(label,small,async()=>{shut();await fn()},{go:true}),box=make('div','win-list');box.append(...(art.find?[pick('Find art','A wallpaper and a logo, by the name of the game',()=>at.findArt())]:[]),...(canImport?[pick('Import art','Your own pictures, or move and fade the ones it has',()=>{frame.focus();frame.contentWindow.postMessage({kind:'your-media-dashboard-open-art-v1'},'*')})]:[]),pick('Colours','The guide’s own, your dashboard’s, or your pick',()=>el('guide-look').click()));
   show('Art and colours',[box],[['Close',shut]],box.querySelector('button'));
  }

  // ---------------------------------------------------------------- what the save says, for the guide. Only what changed, and everything when it's opened anew.
  function tell(){
   if(!now?.on||!now.read)return;const fresh=told===null,items={},dates={};for(const k in now.items)if(fresh||told.items[k]!==now.items[k]){items[k]=now.items[k];if(now.dates?.[k])dates[k]=now.dates[k]}
   if(!fresh&&!Object.keys(items).length&&told.read===now.read)return;
   told={items:{...now.items},read:now.read};frame.contentWindow.postMessage({kind:'your-media-dashboard-play-v1',items,dates,first:now.first,read:now.read},'*');
  }
  let turn=Promise.resolve(),waits=0;
  const once=async()=>{waits--;if(!reads)return draw();if(busy)return;try{const r=await fetch(`/api/items/${id}/play`,{credentials:'same-origin'});if(r.ok&&!busy){now=await r.json();if(at.type!=='shows'&&!heard&&(quiet===null||quiet.on)){const x=await fetch(`/api/builder/${id}/quiet`,{credentials:'same-origin'}).catch(()=>null);if(x?.ok)quiet=await x.json();else quiet={on:false,can:false,asks:[]}}draw();tell()}}catch{}},look=()=>{waits++;return turn=turn.then(once,once)};
  async function stop(){now={...now,...await post({do:'off'})};told=null;await look();frame.contentWindow.postMessage({kind:'your-media-dashboard-play-v1',items:{},first:false,read:null},'*')}
  addEventListener('message',async e=>{
   if(e.source!==frame.contentWindow||e.data?.kind!=='your-media-dashboard-play-did-v1'||busy&&!now?.on)return;
   try{await fetch(`/api/items/${id}/play?did`,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({do:'did',before:e.data.before,after:e.data.after})});await look()}catch{}
  });
  // Whether the guide's progress arrived. Only said when something's wrong.
  const dared=at.type==='games'&&typeof Dares!=='undefined'&&!/[?&](quiet|guide)\b/.test(location.search);if(dared)Dares.start({id,csrf,tools:{show,p,shut}});
  api={saved(score){fail='';plainScore=score||'';draw();if(dared)Dares.look()},failed(why){fail=why;draw()}};
  frame.addEventListener('load',()=>{told=null;look()});if(reads)setInterval(()=>{if(!waits)look()},4000);draw();look();
 }
 let api={saved(){},failed(){}};
 return {start,saved:s=>api.saved(s),failed:w=>api.failed(w)};
})();
