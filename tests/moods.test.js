// "What next?": how it chooses, and the prompt it writes. Run: node --test tests/moods.test.js
'use strict';
const {test}=require('node:test'),assert=require('node:assert'),M=require('../dashboard/static/moods.js');
let n=0;const it=(title,genre,more={})=>({id:++n,type:'games',title,genre,categories:'',creator:'',series:'',rating:null,like:'Backlog',length:0,unit:'hours',pct:0,added:'2026-12-01',stopped:'',finished:'',started:'',year:'',...more});
const best=(items,moods,more={})=>M.moodScores(items,{moods,today:'2026-12-28',...more}).map(r=>items.find(i=>i.id===r.id).title);
test('moods pick what fits, and say why',()=>{
 const shelf=[it('Turnip Days','Farming, Simulation'),it('Crypt of Teeth','Survival horror'),it('Fast Lane','Racing'),it('Nine Clues','Logic, Detective'),it('Long March','Open-world RPG'),it('Giggle Party','Comedy, Party')];
 for(const [mood,title] of [['cosy','Turnip Days'],['scary','Crypt of Teeth'],['thrill','Fast Lane'],['laugh','Giggle Party'],['long','Long March'],['think','Nine Clues']])assert.equal(best(shelf,[mood])[0],title,mood);
 assert.match(M.moodScores(shelf,{moods:['cosy'],today:'2026-12-28'})[0].why[0],/Farming.*cosy/);assert.notEqual(best(shelf,['cosy']).at(-1),'Turnip Days');
});
test('only what is waiting',()=>{const all=['Backlog','Up Next','In-Progress','On Hold','Completed','Abandoned','Wishlist'],of=type=>best(all.map(like=>it(like,'Action',{type,like,rating:5})),['thrill','cosy']).sort();
 for(const type of ['movies','shows','books'])assert.deepEqual(of(type),['Wishlist'],type);for(const type of ['games','other'])assert.deepEqual(of(type),['Backlog','Up Next'],type);});
test('season 1 first',()=>{const s=(title,season,like)=>it(title,'Drama',{type:'shows',season,like}),pick=list=>M.waitingOnes(list).map(i=>`${i.title} ${i.season||''}`.trim());
 assert.deepEqual(pick([s('Bear Hill',3,'Wishlist'),s('Bear Hill',1,'Wishlist'),s('Bear Hill',2,'Wishlist')]),['Bear Hill 1']);assert.deepEqual(pick([s('Bear Hill',3,'Wishlist'),s('bear hill!',1,'Backlog')]),['bear hill! 1']);
 assert.deepEqual(pick([s('Bear Hill',1,'Completed'),s('Bear Hill',3,'Wishlist'),s('Bear Hill',2,'Wishlist')]),['Bear Hill 2']);assert.deepEqual(pick([s('Bear Hill',1,'In-Progress'),s('Bear Hill',2,'Wishlist')]),[]);assert.deepEqual(pick([s('Bear Hill',1,'Backlog')]),[]);
 assert.deepEqual(pick([s('Bear Hill',0,'Wishlist'),s('Other',2,'Wishlist')]),['Bear Hill','Other 2']);});
test('different, short and long',()=>{
 const done=[1,2,3,4].map(k=>it('S'+k,'Shooter',{like:'Completed',rating:4})),shelf=[...done,it('Another','Shooter'),it('Odd One','Rhythm')];assert.equal(best(shelf,['fresh'])[0],'Odd One');
 const films=[it('Epic','Drama',{type:'movies',like:'Wishlist',length:3.4}),it('Quick','Drama',{type:'movies',like:'Wishlist',length:1.3}),it('Unknown','Drama',{type:'movies',like:'Wishlist'})];assert.equal(best(films,['short'])[0],'Quick');assert.equal(best(films,['long'])[0],'Epic');});
test('your ratings count',()=>{const shelf=[it('L1','Rhythm',{like:'Completed',rating:5,creator:'Nib'}),it('L2','Rhythm',{like:'Completed',rating:4.5}),it('B1','Golf',{like:'Completed',rating:1}),it('B2','Golf',{like:'Completed',rating:1.5}),it('Golf Again','Golf'),it('Beat It','Rhythm',{creator:'Nib'})],r=M.moodScores(shelf,{today:'2026-12-28'});
 assert.equal(shelf.find(i=>i.id===r[0].id).title,'Beat It');assert.ok(r[0].why.some(w=>/Nib.*L1/.test(w)));assert.ok(r[0].why.some(w=>/rhythm 4\.8 stars/.test(w)),r[0].why.join());});
test('nothing filled in still works, and nothing at all too',()=>{const r=M.moodScores([it('Blank','')],{moods:['cosy','scary'],today:'2026-12-28'});assert.equal(r.length,1);assert.equal(r[0].met,0);assert.equal(r[0].blank,true);assert.deepEqual(M.moodScores([],{today:'2026-12-28'}),[]);});
test('the prompt',()=>{
 const mine=[it('Loved','Rhythm',{like:'Completed',rating:5,year:'2019',creator:'Nib'}),it('Hated','Golf',{rating:1}),it('Loved','Rhythm'),...Array.from({length:400},(_,k)=>it('Game '+k,''))],p=M.newPrompt(mine,{type:'games',kind:'sure',known:'niche',genres:['Rhythm'],wish:'one hand\nonly',size:'usual'});
 assert.match(p,/^Suggest five video games I haven’t played yet\./);assert.match(p,/- Loved \(2019\), Nib, rhythm: 5 out of 5/);assert.match(p,/didn’t work for me:\n- Hated/);assert.match(p,/- one hand only/);assert.match(p,/Genre: Rhythm\./);assert.equal(p.split('\n').find(l=>l.startsWith('Loved; ')).split('; ').length,250);assert.match(p,/there are 152 more/);
 const pals=[{title:'Theirs',rating:5,genre:'',creator:'',year:'',who:'Bo'}];assert.ok(!M.newPrompt(mine,{kind:'friends',friends:pals}).includes('Bo'));assert.ok(M.newPrompt(mine,{kind:'friends',friends:pals,named:true}).includes('says Bo'));assert.ok(!M.newPrompt(mine,{kind:'sure',friends:pals}).includes('Theirs'));
 assert.match(M.newPrompt([],{type:'own-abcd',one:'board game',many:'board games'}),/^Suggest five board games I haven’t tried yet/);
});
test('titles in what an AI answers',()=>{const s=x=>M.titlesIn(x).map(y=>y.title+(y.year?'|'+y.year:''));
 const answer='Sure! Here are five films you might enjoy.\n\n**1. The Long Harbour (2019), directed by Ada Finch**\nIt suits you because you liked Red Winter. A slow start might put you off.\n\n**2. Night Buses** (2021), by Bo Lark\nVery funny.\n\n**3. Paper Comets (2016)**\nGreat.\n\nThe Long Harbour\nNight Buses\nPaper Comets';
 assert.deepEqual(s(answer),['The Long Harbour|2019','Night Buses|2021','Paper Comets|2016']);assert.deepEqual(s('Lanterns of Vell\nPaper Comets (2019)\n\n- Salt Road\n4. The Long Harbour'),['Lanterns of Vell','Paper Comets|2019','Salt Road','The Long Harbour']);
 assert.deepEqual(s('Here are my picks:\n\n1. **The Long Harbour** (2019) – Ada Finch\n   - Why it suits you: quiet and sad.\n2. **Night Buses** (2021) – Bo Lark\n   - Might put you off: loud.\n\nLet me know if you want more!'),['The Long Harbour|2019','Night Buses|2021']);
 assert.deepEqual(s('### 1. The Long Harbour (2019) by Ada Finch\n**Why it suits you:** calm.\n\n### 2. S.T.A.L.K.E.R.: Shadow Walk (2007)\n**Why it suits you:** calm.\n\nEnjoy!'),['The Long Harbour|2019','S.T.A.L.K.E.R.: Shadow Walk|2007']);
 assert.deepEqual(s('1. Stand by Me\n2. 300\n3. 1917 (2019)\n4. Who Framed Roger Rabbit?\n5. M*A*S*H\n6. 2001: A Space Odyssey'),['Stand by Me','300','1917|2019','Who Framed Roger Rabbit?','M*A*S*H','2001: A Space Odyssey']);assert.deepEqual(s(''),[]);
 let x=7;for(let n=0;n<500;n++){let t='';for(let k=0;k<60;k++){x=x*1103515245+12345&0x7fffffff;t+='*#-_1.) (2019)\n|:“”aB[]\\'[x%27]}M.titlesIn(t)}});
test('what is not for you goes in the prompt',()=>{const p=M.newPrompt([it('Loved','Rhythm',{rating:5})],{type:'movies',no:[{title:'A Quiet Kiln',year:'2008'},{title:'Loved'}],kind:'friends',friends:[{title:'A quiet kiln',rating:5,genre:'',creator:'',year:''},{title:'Theirs',rating:5,genre:'',creator:'',year:''}]});
 assert.match(p,/don’t fancy these, so don’t suggest them either:\nA Quiet Kiln \(2008\)\n/);assert.ok(!/either:[^]*Loved/.test(p));assert.equal(p.match(/quiet kiln/gi).length,1);assert.ok(!M.newPrompt([],{}).includes('don’t fancy'));});
