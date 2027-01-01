// The pop-up and the G bar taking turns, and moving everyone to the new layout once. Run: node tests/overlay_turns.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
const src=process.argv[2]||fileURLToPath(new URL("../overlay/src",import.meta.url));
const {NEW,OLD,moveOver,switchLayout,isNew,meets,createTurns}=createRequire(import.meta.url)(src+"/turns.js");

// ---- the layout
const seen=saved=>({...NEW,...saved,...moveOver(saved)});
for(const saved of [{url:"x",friendEnabled:true},{},null]){const c=seen(saved||{});assert(isNew(c));assert(!c.layoutNews)}   // new: nothing yet, or only what the installer wrote
for(const saved of [{opacity:.4},{badgeCorner:"bottom-left",toastSeconds:20},{setupDone:true},{last:{title:"x"}},{...OLD,badgeVisible:true,layout:1},{...OLD,badgeAutoHide:"earned",badgeVisible:true,layout:1}]){   // used before 4.1: moved over, told, and back again
 const c=seen(saved);assert(isNew(c),JSON.stringify(saved));assert.equal(c.layoutNews,true);assert.equal(c.layout,3);const back={...c,...switchLayout(c,false)};for(const k in OLD)assert.deepEqual(back[k],k in saved?saved[k]:OLD[k],k);
 assert.deepEqual(moveOver(c),{});assert.deepEqual(moveOver(back),{})}                                                     // once: going back stays that way
assert.equal(seen({...OLD,badgeVisible:false,layout:1}).badgeVisible,false);                                              // a bar that was off stays off
assert.deepEqual(moveOver({layout:3,badgeCorner:"top-left",badgeVisible:true,barCalm:true}),{});assert.deepEqual(moveOver({layout:3,barComes:true}),{barComes:false,barCalm:true});assert.deepEqual(moveOver({layout:3,barComes:true,barCalm:true}),{});                                       // chosen since 4.1: left alone
assert.deepEqual(moveOver({...NEW,badgeVisible:true,layout:1}),{layout:3,barComes:false,barCalm:true});                                               // had it already: nothing to tell
for(const k of ["opacity","keyHotkey","padCombo","pauseGames","soundVolume","toastEnabled"])assert(!(k in moveOver({badgeVisible:true,[k]:0})),k); // only the layout
const mine={...OLD,badgeVisible:false,badgeCorner:"bottom-left",badgePos:{x:4,y:5},layout:1},now={...mine,...switchLayout(mine,true)};assert(isNew(now));assert(!isNew(mine));const back={...now,...switchLayout(now,false)};for(const k in mine)if(k!=="layout")assert.deepEqual(back[k],mine[k],k);
assert(meets({x:0,y:0,width:10,height:10},{x:9,y:9,width:5,height:5}));assert(!meets({x:0,y:0,width:10,height:10},{x:10,y:0,width:5,height:5}));

// ---- the order of things, with a clock of our own
function rig(o={}){
 let t=0,n=0;const jobs=new Map(),log=[],q=[],s={shared:true,kept:false,held:false,allowed:true,still:false,real:{href:"g",earned:100,total:1000,completed:5,n:0},...o};let popOn=false,barOn=!!s.kept;
 const io={next(){const i=s.held?q.findIndex(x=>x.bypass):0;return i<0||!q.length?null:q.splice(i,1)[0]},waiting:()=>q.length,held:()=>s.held,...(o.stays?{stays:()=>o.stays}:{}),shared:()=>s.shared,kept:()=>s.kept,allowed:()=>s.allowed,still:()=>s.still,left:x=>x.ends-t,told:()=>!!s.told,gap:()=>s.still?0:350,real:()=>s.real,
  pop(x){popOn=!!x;if(x)x.ends=t+(x.note?6000:8000);log.push([t,x?"pop "+x.id:"pop away"]);assert(!(s.shared&&popOn&&barOn),"both at once at "+t)},bar(on,ms){barOn=on;log.push([t,on?"bar":"bar away",ms]);assert(!(s.shared&&popOn&&barOn),"both at once at "+t)},draw(x,h){log.push([t,"score "+(x?x.earned:"-")+(h.plus?" +"+h.plus:""),h.count])}};
 if(o.away)io.away=o.away;const T=createTurns(io,{set:(f,ms)=>{jobs.set(++n,{at:t+ms,f});return n},clear:i=>jobs.delete(i)});T.start(s.kept);
 const run=ms=>{T.kick();const end=t+ms;for(;;){const j=[...jobs].filter(([,x])=>x.at<=end).sort((a,b)=>a[1].at-b[1].at)[0];if(!j)break;jobs.delete(j[0]);t=j[1].at;j[1].f();T.kick()}t=end;T.kick()};
 const earn=(id,pts,more={})=>{q.push({uid:id,id,points:pts,key:"g",...more});T.kick()},gain=(pts,done=1)=>{const b=s.real;s.real={...b,earned:b.earned+pts,completed:b.completed+done};T.score(s.real,b,pts)};
 return {T,s,q,log,run,earn,gain,test(){q.push({uid:"t",id:"test",bypass:true,test:{from:s.real,to:{...s.real,earned:s.real.earned+2}}});T.kick()},words:()=>log.map(x=>x[1]),at:w=>log.find(x=>x[1]===w)?.[0]};
}
let r=rig();r.earn("a",2);r.gain(2);r.run(20000);                                                       // one
assert.deepEqual(r.words(),["pop a","pop away","bar","score 102 +2","bar away"]);assert.equal(r.at("pop away"),8000);assert.equal(r.at("bar"),8350);assert.equal(r.at("bar away")-r.at("score 102 +2"),4900);assert.equal(r.T.step,"rest");
r=rig();r.earn("a",2);r.earn("b",5);r.earn("c",10);r.gain(17,3);r.run(40000);                            // three together
assert.deepEqual(r.words(),["pop a","pop b","pop c","pop away","bar","score 117 +17","bar away"]);assert.equal(r.at("pop b"),8000);
r=rig({kept:true});r.earn("a",2);r.gain(2);r.run(20000);                                                 // a bar that stays, in the same spot
assert.deepEqual(r.words(),["bar away","pop a","pop away","bar","score 102 +2"]);assert(r.T.barOn);assert.equal(r.at("pop a"),350);
r=rig({kept:true,shared:false});r.earn("a",2);r.gain(2);r.run(20000);                                    // and in a spot of its own: it stays and counts there
assert.deepEqual(r.words(),["pop a","score 102 +2","pop away"]);assert(r.T.barOn);
r=rig({shared:false});r.earn("a",2);r.gain(2);r.run(20000);assert.deepEqual(r.words(),["pop a","pop away","bar","score 102 +2","bar away"]);
r=rig();r.earn("a",2);r.gain(2);r.run(3000);r.s.held=true;r.earn("b",5);r.gain(5);r.run(60000);          // the overlay opens halfway: this one finishes, the rest waits
assert.deepEqual(r.words(),["pop a","pop away"]);r.s.held=false;r.run(30000);assert.deepEqual(r.words().slice(2),["pop b","pop away","bar","score 107 +7","bar away"]);
r=rig();r.earn("a",2);r.gain(2);r.run(3000);r.s.held=true;r.run(60000);assert.deepEqual(r.words(),["pop a","pop away"]);r.s.held=false;r.run(9000);assert.deepEqual(r.words().slice(2),["bar","score 102 +2","bar away"]);
r=rig();r.earn("a",2);r.gain(2);r.run(9500);r.s.held=true;r.run(9000);assert.deepEqual(r.words().slice(2),["bar","score 102 +2","bar away"]);  // open while the bar is up: it finishes
for(const kept of [false,true]){r=rig({kept});r.test();r.run(20000);const w=r.words().filter(x=>!x.startsWith("bar"));assert(w.includes("score 102 +2"));assert.equal(r.T.drawn,r.s.real);assert.equal(r.s.real.earned,100);assert.equal(r.T.barOn,kept)}   // the test leaves the real score alone
r=rig({kept:true,shared:false});r.test();r.run(20000);assert.deepEqual(r.words(),["score 100","score 102 +2","pop test","pop away","score 100"]);
r=rig();r.test();r.run(2000);r.earn("a",5);r.gain(5);r.run(40000);assert(r.words().includes("score 105 +5")&&!r.words().includes("score 102 +2"));assert.equal(r.T.drawn.earned,105);   // a real one during the test
r=rig();r.test();r.run(9500);r.earn("a",5);r.gain(5);r.run(40000);assert(r.words().includes("score 105 +5"));assert.equal(r.T.drawn.earned,105);
r=rig();r.earn("a",2);r.gain(2);r.run(11000);r.earn("b",5);r.gain(5);r.run(40000);assert.deepEqual(r.words(),["pop a","pop away","bar","score 102 +2","bar away","pop b","pop away","bar","score 107 +5","bar away"]);  // another one while the bar is up
r=rig();r.earn("a",2);r.gain(2);r.run(8400);r.earn("b",5);r.gain(5);r.run(40000);assert.deepEqual(r.words().slice(-2),["score 107 +7","bar away"]);assert(!r.words().includes("score 102 +2"));  // before it counted: the total
r=rig({still:true});r.earn("a",2);r.gain(2);r.run(20000);assert.equal(r.at("bar"),8000);assert(r.log.filter(x=>x[1].startsWith("bar")).every(x=>x[2]===0));assert.equal(r.log.find(x=>x[1]==="score 102 +2")[2],false);   // no animations
r=rig();r.gain(5);r.run(20000);assert.deepEqual(r.words(),["bar","score 105 +5","bar away"]);r=rig();r.gain(0);r.run(9000);assert.deepEqual(r.words(),["score 100"]);   // points without a pop-up, and a tick worth nothing
r=rig();r.earn("a",2,{key:"other"});r.run(20000);assert.deepEqual(r.words(),["pop a","pop away"]);      // news about a guide that isn't open: no wrong score
r=rig();r.q.push({uid:1,id:"note",note:"x"});r.T.kick();r.run(20000);assert.deepEqual(r.words(),["pop note","pop away"]);
r=rig();r.earn("a",2);r.earn("b",3);r.gain(5);r.run(1000);r.T.drop("a");r.run(1000);assert.equal(r.T.live.id,"b");r.q.length=0;r.T.drop();r.run(20000);assert(!r.T.barOn);assert.equal(r.T.drawn.earned,105);   // closed by hand
r=rig();r.earn("a",2);r.gain(2);r.run(10000);assert(r.T.barOn);r.T.hide();r.run(5000);assert(!r.T.barOn);assert.equal(r.T.step,"rest");r.earn("b",3);r.gain(3);r.run(20000);assert(r.words().includes("score 105 +3"));   // the shortcut
r=rig();r.s.kept=true;r.T.look();assert(r.T.barOn);r.earn("a",2);r.s.kept=false;r.T.look();r.gain(2);r.run(30000);assert(!r.T.barOn);
r=rig({allowed:false});r.earn("a",2);r.gain(2);r.run(20000);assert.deepEqual(r.words(),["pop a","pop away","score 102"]);   // the bar is switched off
r=rig();r.earn("a",2);const was=r.s.real;r.s.real={href:"h",earned:7,total:9};r.T.score(r.s.real,was,0);r.run(20000);assert(!r.words().some(x=>x.includes("+")));assert.equal(r.T.drawn.href,"h");   // another guide opened meanwhile
// the lip under the edge: out of the way for the pop-up, and never on screen together with it
{let lip=true;const r=rig({away(){const was=lip;lip=false;return was}});r.T;r.earn("a",2);assert.equal(r.T.step,"clear");assert(!lip);r.gain(2);r.run(20000);assert.equal(r.at("pop a"),350);assert.deepEqual(r.words(),["pop a","pop away","bar","score 102 +2","bar away"])}
r=rig({stays:10});r.earn("a",2);r.gain(2);r.run(30000);assert.equal(r.at("bar away")-r.at("score 102 +2"),10900);   // a bar that is told to stay longer
// since 7.0 the pop-up shows the score itself. Then the bar stays where it is
{const r=rig({told:true});r.earn("a",2);r.gain(2);r.run(20000);assert.deepEqual(r.words().filter(x=>x!=="score 102"),["pop a","pop away"]);assert.equal(r.T.drawn.earned,102);r.earn("b",2);r.earn("c",3);r.gain(5,2);r.run(30000);assert(!r.words().includes("bar"));assert.equal(r.T.drawn.earned,107)}
{const r=rig({told:true});r.gain(5);r.run(20000);assert(r.words().includes("bar"))}   // points without a pop-up still bring it out
{const r=rig();const x={uid:"a",id:"a",points:2,key:"g"};r.q.push(x);r.T.kick();r.run(7000);x.ends+=2500;r.run(2000);assert.equal(r.T.live,x);r.run(2000);assert(r.T.live!==x)}   // a joke that came in late: the card stays longer
console.log("Overlay taking turns: OK");
await import("./overlay_dares.mjs");   // the checks on GitHub run this file, and the dares along with it
