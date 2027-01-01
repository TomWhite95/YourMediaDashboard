// A dare over the game: it waits its turn, listens for its keys only while it's up, and silence takes a new one on. Run: node tests/overlay_dares.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
const src=process.argv[2]&&process.argv[1].includes("dares")?process.argv[2]:fileURLToPath(new URL("../overlay/src",import.meta.url)),need=createRequire(import.meta.url),{createDares,withPad,KEYS,PAD,WAIT,AFTER,UP}=need(src+"/dares.js"),{choices}=need(src+"/ui/darecard.js");
function rig(){
 let t=0,timers=[];const s={free:true,pops:false,good:true,log:[],said:[],next:null},D=createDares({free:()=>s.free&&!s.pops,pops:()=>s.pops,now:()=>t,show:d=>s.log.push("show "+d.title+(d.ask?"?":"")),hide:()=>s.log.push("hide"),keys:k=>s.keys=k?k.map(x=>x.key):[],check:async()=>s.good,answer:async(i,w,title)=>{s.said.push([i,w,title]);if(s.fail)throw Error("gone");return s.next||{show:"",dares:{}}}},
  {set:(f,ms)=>{const x={at:t+ms,f};timers.push(x);return x},clear:x=>{timers=timers.filter(y=>y!==x)}});
 return {s,D,async run(ms){for(const e=t+ms;t<e;){for(let n=0;n<5;n++)await 0;t+=200;for(const x of timers.filter(x=>x.at<=t)){timers=timers.filter(y=>y!==x);x.f()}D.tick()}for(let n=0;n<5;n++)await 0}};
}
const dare=(title,more={},show="new")=>({item:7,game:"Lantern Road",dare:{show,now:{title,text:"Do "+title,swap:true,...more}}});
let r=rig();r.D.add(dare("A"));await r.run(WAIT-400);assert.deepEqual(r.s.log,[]);await r.run(800);assert.deepEqual(r.s.log,["show A"]);assert.deepEqual(r.s.keys,[KEYS.yes,KEYS.swap,KEYS.no]);   // about a minute later
await r.D.press("yes");assert.deepEqual(r.s.said,[[7,"yes","A"]]);assert.deepEqual(r.s.log,["show A","hide"]);assert.deepEqual(r.s.keys,[]);await r.D.press("no");assert.equal(r.s.said.length,1);   // the keys do nothing afterwards
r=rig();r.D.add(dare("A"));r.s.pops=true;await r.run(90000);r.s.pops=false;await r.run(WAIT-400);assert.deepEqual(r.s.log,[]);await r.run(800);assert.deepEqual(r.s.log,["show A"]);   // the minute starts when its achievement has gone
r=rig();r.D.add(dare("A"));await r.run(30000);r.D.add(dare("A"));r.s.pops=true;await r.run(10000);r.s.pops=false;await r.run(WAIT-40000-400);assert.deepEqual(r.s.log,[]);await r.run(800);assert.deepEqual(r.s.log,["show A"]);   // another achievement meanwhile doesn't put it off
r=rig();r.D.add(dare("A"));await r.run(10000);r.s.free=false;await r.run(WAIT*3);assert.deepEqual(r.s.log,[]);r.s.free=true;await r.run(AFTER-400);assert.deepEqual(r.s.log,[]);await r.run(800);assert.deepEqual(r.s.log,["show A"]);   // the overlay was open: a moment after it closes
r.s.free=false;await r.run(400);assert.deepEqual(r.s.log,["show A","hide"]);assert.deepEqual(r.s.said,[]);r.s.free=true;await r.run(AFTER+600);assert.equal(r.s.log.at(-1),"show A");   // opened while it was up: it comes back, and that isn't an answer
r.s.free=false;await r.run(400);r.s.free=true;r.s.good=false;await r.run(AFTER*3);assert.equal(r.s.log.at(-1),"hide");assert.equal(r.D.next,null);   // unless it was answered somewhere else
r=rig();r.D.add(dare("A"));await r.run(WAIT+400);await r.run(UP.new+400);assert.equal(r.s.log.at(-1),"hide");assert.deepEqual(r.s.said,[[7,"ignore","A"]]);   // no answer takes it on
r=rig();r.D.add(dare("A"));await r.run(WAIT+400);r.D.ignore();await r.run(400);assert.deepEqual(r.s.said,[[7,"ignore","A"]]);r.D.ignore();assert.equal(r.s.said.length,1);   // and so does clearing the pop-ups
r=rig();r.D.add(dare("A"));await r.run(WAIT+400);r.s.next={show:"new",dares:{now:{title:"B",text:"Do B",swap:false}}};await r.D.press("swap");assert.deepEqual(r.s.log,["show A","show B"]);assert.deepEqual(r.s.keys,[KEYS.yes,KEYS.no]);await r.D.press("swap");assert.equal(r.s.said.length,1);   // once
r=rig();r.D.add(dare("A",{},"ask"));await r.run(WAIT+400);assert.deepEqual(r.s.log,["show A?"]);assert.deepEqual(r.s.keys,[KEYS.yes,KEYS.no]);await r.run(UP.ask+400);assert.equal(r.s.log.at(-1),"hide");assert.deepEqual(r.s.said,[]);   // no answer to the question: it's asked again later
r=rig();r.D.add(dare("A",{},"ask"));await r.run(WAIT+400);r.s.fail=true;await r.D.press("yes");assert.equal(r.s.log.at(-1),"hide");   // and a dashboard that's gone doesn't leave it up
assert.deepEqual(PAD,{yes:["BACK","A"],swap:["BACK","B"],no:["BACK","X"]});
// The controller: only while one is up, and then before whatever else is on those buttons.
const did=[],other=[{id:"overlay",combo:["BACK","START"],fire:()=>did.push("overlay")},{id:"dismiss",combo:["BACK","B"],fire:()=>did.push("clear")},{id:"own",combo:["A","BACK"],fire:()=>did.push("own")}],now=live=>withPad(live,200,w=>did.push(w),()=>did.push("clear"),other);
assert.equal(now(null),other);assert.deepEqual(now({swap:true}).map(x=>x.id),["dare-yes","dare-swap","dare-no","overlay"]);now({swap:true}).slice(0,3).forEach(x=>x.fire());now({swap:false})[1].fire();now({ask:true,swap:true})[1].fire();assert.deepEqual(did,["yes","swap","no","clear","clear"]);
r=rig();for(const bad of [null,{},{item:"7",dare:{show:"new",now:{title:"A",text:"a"}}},dare(""),{item:7,dare:{show:"odd",now:{title:"A",text:"a"}}}])r.D.add(bad);await r.run(WAIT*2);assert.deepEqual(r.s.log,[]);
assert.deepEqual(choices({swap:true,maybe:true}).map(x=>x[2]),["I’ll do it","Swap it, free","Not this one"]);assert.deepEqual(choices({ask:true,swap:true}).map(x=>x[0]),["yes","no"]);
console.log("Overlay dares: OK");
