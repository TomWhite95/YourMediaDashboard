'use strict';
// Whether two titles are the same game, and how well a guide fits what someone types. Nothing here touches the page: tests/titles.test.js runs it as it is.

// ------------------------------------------------------------------ is it the same game?
const sameWords=s=>String(s||'').toLowerCase().normalize('NFKD').replace(/[’']/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const ROMAN={ii:'2',iii:'3',iv:'4',v:'5',vi:'6',vii:'7',viii:'8',ix:'9',x:'10',xi:'11',xii:'12',xiii:'13',xiv:'14',xv:'15',xvi:'16'};
const EDITIONS=new Set('edition goty remastered definitive complete deluxe gold ultimate enhanced premium anniversary hd classic original collectors standard special digital directors cut'.split(' '));
const SMALL=new Set('the a an of and in to for'.split(' '));
// "LEGO® Star Wars™ III" -> lego star wars 3
const titleWords=s=>String(s||'').replace(/[™®©]/g,'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&/g,' and ').replace(/[’'`]/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim().split(' ').filter(Boolean).map(w=>ROMAN[w]||w);
const bareTitle=words=>{let w=words.join(' ').replace(/\bgame of the year\b/g,'goty').split(' ');if(w[0]==='the'&&w.length>1)w=w.slice(1);while(w.length>1&&(EDITIONS.has(w.at(-1))||/^(19|20)\d\d$/.test(w.at(-1))&&w.length>2))w.pop();return w.filter(x=>x!=='and')};
const headTail=s=>{const at=String(s||'').search(/:\s|\s[-–—]\s/);return at>0?[String(s).slice(0,at),String(s).slice(at+2)]:[String(s||''),'']};
/* 3: the same title. 2: the same game, but one names an edition. 1: very likely, as "Morrowind" is for "The Elder Scrolls III: Morrowind".
   0: something else. A number that differs is always another game. */
function sameTitle(a,b){
 const A=titleWords(a),B=titleWords(b);if(!A.length||!B.length)return 0;
 const plain=w=>(w[0]==='the'&&w.length>1?w.slice(1):w).filter(x=>x!=='and').join(' ');if(plain(A)===plain(B))return 3;
 const x=bareTitle(A),y=bareTitle(B);if(x.join(' ')===y.join(' '))return 2;
 for(const [one,other] of [[a,y],[b,x]]){
  const [head,tail]=headTail(one),h=bareTitle(titleWords(head)),t=bareTitle(titleWords(tail));if(!t.length)continue;
  if(t.join(' ')===other.join(' ')&&t.some(w=>w.length>4&&!EDITIONS.has(w)))return 1;            // only its second half
  if(h.join(' ')===other.join(' ')&&h.some(w=>/^\d+$/.test(w)))return 1;                         // "Commandos 3", without what it's called
 }
 // Every word of the short one is in the long one, in order, and both end the same: "Elder Scrolls Morrowind".
 const [short,long]=x.length<y.length?[x,y]:[y,x];let n=0;for(const w of long)if(w===short[n])n++;
 return n===short.length&&short.length>1&&short.at(-1)===long.at(-1)&&short.at(-1).length>4&&short[0].length>2&&long.includes(short[0])&&short.length*2>long.length?1:0;
}
const PLACES=[['Xbox',/xbox/i],['PlayStation',/play ?station|\bps ?[1-5p]\b|\bpsx\b|vita/i],['Nintendo',/switch|nintendo|\bwii|game ?cube|game ?boy|\bs?nes\b|\bn64\b|\b3?ds\b/i],['Sega',/sega|dreamcast|mega ?drive|genesis|saturn/i],['PC',/\bpc\b|windows|steam|\bgog\b|epic|\bmac\b|linux/i]];
const placeOf=s=>(PLACES.find(([,r])=>r.test(s||''))||['',0])[0];

// ------------------------------------------------------------------ searching: forgiving, and the best one first
function near(a,b,most){ // typing mistakes between two words: one wrong, missing, extra or swapped letter each
 if(Math.abs(a.length-b.length)>most)return false;let two=null,was=[...Array(b.length+1).keys()];
 for(let i=1;i<=a.length;i++){const now=[i];for(let j=1;j<=b.length;j++){now[j]=Math.min(was[j]+1,now[j-1]+1,was[j-1]+(a[i-1]!==b[j-1]));if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])now[j]=Math.min(now[j],two[j-2]+1)}two=was;was=now}
 return was[b.length]<=most;
}
function howWell(g,q){ // 0: not at all
 const words=titleWords(q);if(!words.length)return 1;
 const title=titleWords(g.game),rest=titleWords([g.platform,g.type,g.voice,g.by,g.about,g.auto?'automatic save':'',g.steam?'steam official':'',g.retro?'retroachievements official':'',g.blended?'blended custom':'',g.pad?'controller':''].join(' ')),joined=words.join('');let score=sameTitle(q,g.game)*40,found=0,asked=0;
 const letters=title.map(w=>/^\d+$/.test(w)?w:w[0]).join(''),main=title.filter(w=>!SMALL.has(w)).map(w=>/^\d+$/.test(w)?w:w[0]).join('');
 if(words.length===1&&joined.length>2&&(letters.startsWith(joined)||main.startsWith(joined)))return 60;       // mohaa, lsw
 if(joined.length>4&&title.join('').includes(joined))score+=30;                                             // darksouls
 for(const w of words){
  const small=SMALL.has(w);if(!small)asked++;let s=0;
  for(const t of title)s=Math.max(s,t===w?10:t.startsWith(w)&&!/^\d+$/.test(w)?7:w.length>2&&t.includes(w)?4:w.length>3&&!/^\d/.test(w)&&near(w,t,w.length>7?2:1)?3:0);
  if(!s)for(const t of rest)s=Math.max(s,t===w?2:w.length>2&&t.startsWith(w)?1:0);
  score+=small?s/10:s;if(s&&!small)found++;
 }
 return found>=asked||score>=30?score+.1:0;
}
if(typeof module!=='undefined')module.exports={sameWords,titleWords,sameTitle,placeOf,howWell};
