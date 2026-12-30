/* Your Media Dashboard: how "What next?" chooses. Plain arithmetic on what your entries say, with the reasons written down as it goes.
   Nothing here touches the page or the network, so tests/moods.test.js can run it by itself. */
'use strict';
// Words that turn up in genres and categories. Every mood looks for some, and backs away from others.
const MOOD_LIST={
 cosy:{icon:'sofa',name:'Familiar and cosy',about:'Gentle and warm',yes:/\b(co[sz]y|farm\w*|life sim\w*|social sim\w*|gardening|cooking|relax\w*|slice of life|feel[- ]?good|wholesome|famil\w*|children\w*|romance|romantic|rom[- ]?com|sitcom|fairy ?tale\w*|animat\w+|platform\w*|puzzle|musical|holiday|christmas|baking|nature)\b/i,no:/\b(horror|gore|war|slasher|souls\w*|thriller|survival|crime|dystopia\w*|tragedy)\b/i,say:'sounds cosy'},
 fresh:{icon:'compass',name:'Something different',about:'Not your usual'},
 short:{icon:'timer',name:'Something short',about:'Done in a sitting or two',yes:/\b(arcade|puzzle|short\w*|novella|visual novel|walking sim\w*|episodic|minigame\w*|party|poetry|essays?|comics?|stand[- ]?up)\b/i,no:/\b(rpg|role[- ]?playing|mmo\w*|open[- ]world|4x|grand strategy|epic)\b/i,say:'usually means a short one'},
 long:{icon:'mountain',name:'Something to sink into',about:'Weeks of it',yes:/\b(rpg|role[- ]?playing|mmo\w*|open[- ]world|4x|strategy|simulation|management|survival|sandbox|city[- ]build\w*|epic|saga|historical|high fantasy)\b/i,say:'usually keeps you busy for a while'},
 thrill:{icon:'burst',name:'Something exciting',about:'Loud, fast or tense',yes:/\b(action|shooter|racing|driving|fight\w*|hack and slash|beat ?'?em ?up|thriller|adventure|heist|spy|espionage|war|sport\w*|superhero|martial arts|disaster|battle royale)\b/i,no:/\b(co[sz]y|relax\w*|slice of life|gardening)\b/i,say:'should get your heart going'},
 scary:{icon:'ghost',name:'Something scary',about:'Lights off',yes:/\b(horror|gothic|ghost\w*|supernatural|slasher|zombie\w*|vampire\w*|occult|haunted|psychological|dark fantasy|monster\w*)\b/i,no:/\b(famil\w*|children\w*|comedy|sitcom|romance)\b/i,say:'should give you the creeps'},
 think:{icon:'learn',name:'Something to think about',about:'Puzzles, mysteries and facts',yes:/\b(puzzle|strategy|tactic\w*|myster\w*|detective|whodunn?it|documentar\w*|biograph\w*|histor\w*|science\b(?! fiction)|philosoph\w*|politic\w*|non[- ]?fiction|essays?|turn[- ]based|4x|programming|logic|crime|true crime|memoir)\b/i,say:'will make you think'},
 story:{icon:'scroll',name:'A good story',about:'Characters and plot first',yes:/\b(drama|narrative|story\w*|adventure|rpg|role[- ]?playing|interactive (?:film|fiction|drama|movie)|visual novel|fantasy|science fiction|sci[- ]?fi|literary|saga|epic|myster\w*|classic\w*|romance|historical fiction|coming[- ]of[- ]age)\b/i,no:/\b(sport\w*|racing|arcade|party|reference)\b/i,say:'tends to come with a good story'},
 laugh:{icon:'laugh',name:'A good laugh',about:'Nothing serious',yes:/\b(comed\w*|sitcom|humou?r\w*|satir\w*|parody|farce|funny|party|stand[- ]?up|rom[- ]?com|sketch show|absurd\w*)\b/i,no:/\b(tragedy|horror|war|true crime)\b/i,say:'should make you laugh'}};
// What's waiting, and nothing else: the Watchlist for films and shows, the Reading List for books. A game on the Wishlist isn't there to be played yet, so for games, and for libraries of your own, it's the backlog and what's up next.
const WAITS={movies:['Wishlist'],shows:['Wishlist'],books:['Wishlist']},waitsHere=i=>(WAITS[i.type]||['Backlog','Up Next']).includes(i.like);
// Of a show with several seasons here, only the first one that hasn't been watched: season 1 before season 3, also when only season 3 is on the Watchlist. While an earlier season is still going, the next one waits for it.
function waitingOnes(items){
 const shows=new Map(),out=[];for(const i of items)if(i.type==='shows'&&i.season){const k=moodKey(i.title);shows.set(k,[...(shows.get(k)||[]),i])}
 for(const i of items){const all=i.type==='shows'&&i.season?shows.get(moodKey(i.title)):null;if(!all){if(waitsHere(i))out.push(i);continue}if(!all.some(waitsHere))continue;const next=all.filter(x=>['Wishlist','Backlog','Up Next'].includes(x.like)).sort((a,b)=>a.season-b.season)[0];if(i===next&&!all.some(x=>x.season<i.season&&['In-Progress','On Hold'].includes(x.like)))out.push(i)}
 return out;
}
const MOOD_SHORT={games:8,books:220,movies:1.7,shows:6,other:null},MOOD_LONG={games:35,books:500,movies:2.6,shows:30,other:null};
const moodDays=(a,b)=>{const at=d=>Date.parse((String(d||'')+'-07-01').slice(0,10).replace(/^(\d{4}-\d\d)-07$/,'$1-15')+'T12:00:00Z');const n=(at(b)-at(a))/864e5;return Number.isFinite(n)?n:null};
const moodAgo=n=>n<60?`${Math.round(n/7)} weeks`:n<700?`${Math.round(n/30.4)} months`:n/365.25<1.9?'over a year':`${Math.round(n/365.25)} years`;
const moodWords=text=>String(text||'').split(/[,;/|]/).map(s=>s.trim()).filter(Boolean);
const moodKey=text=>String(text||'').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
function moodJitter(text){let h=2166136261;for(const c of String(text)){h^=c.codePointAt(0);h=Math.imul(h,16777619)}return ((h>>>0)%1000)/1000}

// What you've liked so far, from your own ratings.
function moodTaste(all){
 const genres=new Map(),makers=new Map(),series=new Map(),add=(map,name,i)=>{const k=moodKey(name);if(!k)return;const e=map.get(k)||{name:name.trim(),done:0,rated:0,sum:0,best:null};if(i.like==='Completed')e.done++;if(i.rating){e.rated++;e.sum+=i.rating;if(!e.best||i.rating>e.best.rating)e.best=i}map.set(k,e)};
 for(const i of all){for(const g of new Set(moodWords(i.genre)))add(genres,g,i);for(const m of new Set(moodWords(i.creator)))add(makers,m,i);if(i.series)add(series,i.series,i)}
 return {genres,makers,series,mean:e=>e&&e.rated?e.sum/e.rated:null};
}
// items: {id,type,title,genre,categories,creator,series,rating,like,length,unit,pct,added,stopped,finished,started}. Best first, each with its reasons.
function moodScores(items,{moods=[],today,seed=''}={}){
 const taste=moodTaste(items),out=[];
 for(const i of waitingOnes(items)){
  const cosy=moods.includes('cosy');
  let score=0,met=0;const why=[],say=(n,text,at=1)=>{score+=n;if(text&&n>0)why.push([at*n,text])};
  const text=i.genre+', '+i.categories,found=re=>re?(text.match(re)||[])[0]:'',genres=moodWords(i.genre);
  if(i.like==='Up Next')say(1.1,'You put it in Up Next',.6);
  // Your own ratings count, whatever the mood.
  const liked=genres.map(g=>taste.genres.get(moodKey(g))).filter(e=>e&&e.rated>(i.rating?2:1)).map(e=>[taste.mean(e),e]).sort((a,b)=>b[0]-a[0])[0];
  if(liked)say(Math.max(-1.2,(liked[0]-3.2)*.7),liked[0]>=3.9?`You give ${liked[1].name.toLowerCase()} ${liked[0].toFixed(1)} stars on average`:'');
  const maker=moodWords(i.creator).map(m=>taste.makers.get(moodKey(m))).find(e=>e?.best&&e.best.id!==i.id&&e.best.rating>=4);if(maker)say(1,`From ${maker.name}, who also made ${maker.best.title}. You gave that ${maker.best.rating} stars`);
  const line=i.series&&taste.series.get(moodKey(i.series));if(line?.best&&line.best.id!==i.id&&line.best.rating>=4)say(cosy?1.8:.8,`Same series as ${line.best.title}, which you liked`);
  const wait=moodDays(i.added,today);if(wait>180)say(Math.min(.6,wait/1500),`It’s been waiting for ${moodAgo(wait)}`,.5);
  for(const m of moods){const mood=MOOD_LIST[m];if(!mood)continue;let n=0;
   if(m==='fresh'){
    const known=genres.map(g=>taste.genres.get(moodKey(g))).filter(Boolean),most=Math.max(0,...known.map(e=>e.done));
    if(genres.length&&!most){n=2.4;say(n,`You’ve never finished anything in ${genres[0].toLowerCase()}`)}else if(genres.length&&most<3){n=1.2;say(n,`You’ve only finished ${most===1?'one':'two'} in ${genres[0].toLowerCase()}`)}else say(-Math.min(2.2,.35*most));
    if(i.creator&&!moodWords(i.creator).some(c=>taste.makers.get(moodKey(c))?.done))say(.4,`Nothing by ${moodWords(i.creator)[0]} on your finished pile yet`,.6);
   }else if(m==='short'||m==='long'){
    const edge=(m==='short'?MOOD_SHORT:MOOD_LONG)[i.type],size=i.length>0&&edge?`${i.length.toLocaleString('en-GB')} ${i.unit}`:'';
    if(size){const fits=m==='short'?i.length<=edge:i.length>=edge,off=m==='short'?i.length>edge*2:i.length<edge/2;if(fits){n=2.6;say(n,`${size[0].toUpperCase()+size.slice(1)} from start to finish`)}else say(off?-2.4:-.6)}
    else{const w=found(mood.yes);if(w){n=1.3;say(n,`“${w}” ${mood.say}`)}else if(found(mood.no))say(-1.6)}
   }else{
    const w=found(mood.yes);if(w){n=2.5;say(n,`“${w}” ${mood.say}`)}if(found(mood.no))say(-2.6);
   }
   if(n>0)met++;
  }
  out.push({id:i.id,score:score+.45*moodJitter(seed+i.id),met,why:why.sort((a,b)=>b[0]-a[0]).slice(0,3).map(w=>w[1]),blank:!genres.length&&!i.categories});
 }
 return out.sort((a,b)=>(moods.length?b.met-a.met:0)||b.score-a.score);
}

// ---- the prompt for finding something you haven't got
const PROMPT_THINGS={games:['video game','video games','played'],books:['book','books','read'],movies:['film','films','seen'],shows:['TV show','TV shows','seen']};
const PROMPT_SIZES={small:{best:8,worst:3,have:60},usual:{best:20,worst:6,have:250},all:{best:40,worst:12,have:1500}};
const promptLine=(i,stars=true)=>`- ${i.title}${i.year?` (${i.year})`:''}${i.creator?`, ${moodWords(i.creator).slice(0,2).join(' and ')}`:''}${i.genre?`, ${moodWords(i.genre).slice(0,3).join(', ').toLowerCase()}`:''}${stars&&i.rating?`: ${i.rating} out of 5`:''}`;
function newPrompt(items,{type='games',one='',many='',kind='sure',known='any',genres=[],wish='',size='usual',friends=[],named=false,no=[]}={}){
 const [thing,things,seen]=PROMPT_THINGS[type]||[one||'thing',many||'things','tried'],room=PROMPT_SIZES[size]||PROMPT_SIZES.usual,flat=s=>String(s||'').replace(/\s+/g,' ').trim();
 const rated=items.filter(i=>i.rating),best=rated.filter(i=>i.rating>=4).sort((a,b)=>b.rating-a.rating||String(b.finished||'').localeCompare(String(a.finished||''))).slice(0,room.best),worst=rated.filter(i=>i.rating<=2.5).sort((a,b)=>a.rating-b.rating).slice(0,room.worst);
 const liked=best.length?best:items.filter(i=>i.like==='Completed').slice(0,room.best),names=[...new Map(items.map(i=>[moodKey(i.title),flat(i.title)])).values()],have=names.slice(0,room.have);
 const wants=[{sure:`Something I’ll almost certainly love, going by what I liked below.`,fresh:`Something very different from what I usually pick, but good enough to win me over.`,friends:`Something in the spirit of what my friends recommend below, that suits me too.`}[kind],{popular:'Well known and widely liked.',niche:'Not the obvious choices: overlooked, small or half forgotten.',any:''}[known],genres.length?`Genre: ${genres.map(flat).join(' or ')}.`:'',flat(wish)].filter(Boolean);
 const mine=new Set(items.map(i=>moodKey(i.title))),not=[...new Map(no.map(x=>[moodKey(x.title),flat(x.title)+(x.year?` (${x.year})`:'')])).entries()].filter(([k])=>k&&!mine.has(k)).map(x=>x[1]).slice(-room.have),out=new Set(no.map(x=>moodKey(x.title))),pals=kind==='friends'?friends.filter(i=>!out.has(moodKey(i.title))).slice(0,room.best):[];
 return [`Suggest five ${things} I haven’t ${seen} yet.`,`What I’m after:\n${wants.map(w=>'- '+w).join('\n')}`,
  liked.length?`${best.length?'What I’ve liked most, with my own rating':`${things[0].toUpperCase()+things.slice(1)} I’ve finished`}:\n${liked.map(i=>promptLine(i)).join('\n')}`:'',worst.length?`What didn’t work for me:\n${worst.map(i=>promptLine(i)).join('\n')}`:'',
  pals.length?`What my friends rate highly:\n${pals.map(i=>promptLine(i)+(named&&i.who?`, says ${i.who}`:'')).join('\n')}`:'',
  have.length?`I already have these, so don’t suggest any of them${names.length>have.length?` (there are ${names.length-have.length} more, so expect the odd one I know)`:''}:\n${have.join('; ')}`:'',
  not.length?`I don’t fancy these, so don’t suggest them either:\n${not.join('; ')}`:'',
  `For each suggestion, give the title, the year and who made it, then one or two sentences on why it suits me, and one thing that might put me off. No spoilers. Only suggest ${things} that really exist and are out already. If you can search the web, check that. If you’re not sure about one, leave it out.`,
  `At the very end, list just the five titles, one on each line, with nothing else, so I can paste them into my dashboard.`].filter(Boolean).join('\n\n')+'\n';
}
// ---- the titles in what an AI answered: the list at the end that the prompt asks for, or else the names in its suggestions. A plain list is what it is.
function titlesIn(text){
 const lines=String(text||'').replace(/\r/g,'').split('\n').map(l=>l.trim()),clean=s=>s.replace(/\\([*_#[\]()-])/g,'$1').replace(/(^|[\s([“"])[*_`]{1,3}(?=\S)/g,'$1').replace(/(\S)[*_`]{1,3}(?=$|[\s)\]:;,.!?”"–—-])/g,'$1').replace(/^["“”‘’«»]+|["“”‘’«»]+$/g,'').replace(/\s+/g,' ').trim();
 const mark=/^(?:#{1,6}\s*)?(?:[-*•–—▪◦]\s+|\(?\d{1,3}[.)\]:]\s*|#\d{1,3}\s+)?/,talk=/[.!?:;,]$|^(?:here|these|sure|of course|okay|ok|why|note|genre|year|director|author|studio|developer|by|title|titles|list|suggestions?|recommendations?|enjoy|let me know|happy|the five|just the)\b[^()]*$/i;
 const one=raw=>{ // {title, year} of a line that names something
  const bare=raw.replace(mark,''),bold=bare.match(/^["“]?(\*\*|__)(.+?)\1/),head=/^#{1,6}\s/.test(raw),item=bare!==raw&&!head;let s=bold&&!/:$/.test(clean(bold[2]))?bold[2]+(/^\W*\(?((?:18|19|20)\d\d)/.exec(bare.slice(bold[0].length))?.[1]?` (${/((?:18|19|20)\d\d)/.exec(bare.slice(bold[0].length))[1]})`:''):bold?'':bare;s=clean(s.replace(mark,''));
  const y=s.match(/^(.+?)\s*[([]\D{0,12}((?:18|19|20)\d\d)(?:\s*[-–—]\s*(?:\d{2,4}|present|now)?)?[^)\]]*[)\]]/i);if(y)return {title:clean(y[1]),year:y[2],sure:true};
  const cut=s.match(/^(.+?)(?:\s+[-–—|]\s+|\s*:\s+(?=[a-z])|,?\s+by\s+(?=[A-Z]\S*\s+[A-Z]))(.*)$/),yy=cut?.[2].match(/\b((?:18|19|20)\d\d)\b/)?.[1]||'',t=clean(cut&&(bold||item||head||yy)?cut[1]:s).replace(/,\s*(?:18|19|20)\d\d$/,'');return {title:t,year:yy||(s.match(/,\s*((?:18|19|20)\d\d)$/)?.[1]||''),sure:Boolean(bold||head||item)}};
 const good=x=>x.title.length>0&&x.title.length<=120&&/[\p{L}\p{N}]/u.test(x.title),short=l=>l&&l.length<=90&&l.replace(mark,'').split(/\s+/).length<=14&&(!talk.test(clean(l.replace(mark,'')))||/\b(?:Dr|Mr|Mrs|Jr|Vol|No|St|Co|Inc)\.$|[A-Z]\.$|[!?]$/.test(clean(l))&&!talk.test(clean(l.replace(mark,'')).replace(/[.!?]+$/,'')))&&!/^[`~=-]{3,}$|^\|/.test(l);
 const full=lines.filter(Boolean),uniq=list=>{const seen=new Set();return list.filter(x=>good(x)&&!seen.has(moodKey(x.title))&&seen.add(moodKey(x.title))).slice(0,100)};if(!full.length)return [];
 // A plain list: every line is short.
 if(full.filter(short).length===full.length)return uniq(full.map(one));
 // The list at the end: at least two short lines, each of which was named before.
 let end=lines.length;for(;end>0;end--)if(short(lines[end-1])&&!/^#/.test(lines[end-1]))break;let start=end;while(start>0&&short(lines[start-1]))start--;if(end-start<2)while(start>0&&(short(lines[start-1])||!lines[start-1]&&start>1&&short(lines[start-2])&&end-start<60))start--;
 const tail=lines.slice(start,end).filter(l=>l&&!/^#/.test(l)),before=moodKey(lines.slice(0,start).join(' ')),last=uniq(tail.map(one)),named=last.filter(x=>before.includes(moodKey(x.title)));if(named.length>1)return (named.length===last.length||named.length>2?named:last).map(x=>({...x,year:x.year||new RegExp(x.title.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'[\\s*_"”)(\\[,]{1,6}((?:18|19|20)\\d\\d)\\b').exec(lines.slice(0,start).join('\n'))?.[1]||''}));
 // No such list: the names in bold, in a heading, or at the start of a numbered or bulleted line.
 const bold=full.filter(l=>/^["“]?(\*\*|__)/.test(l.replace(mark,''))||/^#{1,6}\s/.test(l)||/^\|/.test(l)).map(l=>one(l.replace(/^\|\s*(?:\d+\s*\|\s*)?/,'').replace(/\s*\|.*$/,''))).filter(x=>x.title&&!talk.test(x.title)),dated=bold.filter(x=>x.year);if(dated.length>1)return uniq(dated);
 const items=full.filter(l=>/^\(?\d{1,3}[.)]\s/.test(l)).map(one).filter(x=>x.title&&!talk.test(x.title)),lots=full.filter(l=>/^[-*•]\s/.test(l)).map(one).filter(x=>x.year);
 return uniq(items.length>1?items:lots.length>1?lots:bold.length?bold:full.filter(short).map(one));
}
if(typeof module!=='undefined')module.exports={titlesIn,MOOD_LIST,moodScores,waitingOnes,moodTaste,newPrompt,moodDays,moodAgo};
