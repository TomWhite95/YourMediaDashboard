// Where the pop-up switch inside a guide starts, and that it stays where somebody put it. Run: node tests/guide_popups.mjs
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const app=readFileSync(new URL("../dashboard/guidepage.py",import.meta.url),"utf8"),from=app.indexOf("(()=>{\n'use strict';\nconst memory="),code=app.slice(from,app.indexOf("</script>",from));
assert(from>0);
// One visit to a guide: what it finds stored, and what is stored afterwards.
function visit(stored,overlay,{type="games",act=()=>{}}={}){
 let sent=null;const w={addEventListener(){},parent:{postMessage(m){sent=m}},document:{addEventListener(){},getElementById:()=>null,querySelector:()=>null,querySelectorAll:()=>[],body:{}},setTimeout(f){f();return 1},clearTimeout(){},URL:{createObjectURL(){}},Blob,atob,escape,decodeURIComponent,console,
  MutationObserver:class{observe(){}},Node:{TEXT_NODE:3}};w.window=w;w.self=w;
 const b64=Buffer.from(JSON.stringify(stored)).toString("base64");
 vm.runInNewContext(code.replace("__STATE_BASE64__",b64).replace("__MEDIA_GUIDE_TYPE__",type).replaceAll("__POPUPS_ON__",String(!overlay)).replace("__STEAM_JSON__","null"),w);
 // Like a guide made here: reads its state, falls back to the dashboard's word, saves straight away.
 const raw=JSON.parse(w.localStorage.getItem("g-tracker-v1")||"null"),S=raw||{done:{},notify:w.MediaDashboardGuide.popups!==false},save=()=>w.localStorage.setItem("g-tracker-v1",JSON.stringify(S));
 save();act(S,save);assert(sent);return {on:S.notify,stored:JSON.parse(JSON.stringify(sent.storage)),S};
}
const flip=(S,save)=>{S.notify=!S.notify;save()},tick=(S,save)=>{S.done.a=1;save()};
let v=visit({},true);assert.equal(v.on,false);v=visit(v.stored,true,{act:tick});assert.equal(v.on,false);
v=visit(v.stored,false);assert.equal(v.on,true);assert.equal(v.S.done.a,1);v=visit(v.stored,true);assert.equal(v.on,false);   // the overlay comes and goes: it follows
v=visit(v.stored,true,{act:flip});assert.equal(v.on,true);for(const o of [true,false,true]){v=visit(v.stored,o);assert.equal(v.on,true)}   // switched on by hand: stays on
v=visit(v.stored,false,{act:flip});for(const o of [false,true,false]){v=visit(v.stored,o);assert.equal(v.on,false)}
assert.equal(visit({},false).on,true);
const old=on=>({"g-tracker-v1":JSON.stringify({done:{a:1},notify:on})});   // guides from before this
assert.equal(visit(old(true),true).on,false);assert.equal(visit(old(true),false).on,true);assert.equal(visit(old(false),false).on,false);assert.equal(visit(old(false),true).on,false);assert.equal(visit(old(true),true).S.done.a,1);
const plain={"g-tracker-v1":JSON.stringify({done:{a:1}}),other:"not json",list:"[true]"};v=visit(plain,true);assert.equal(v.on,undefined);assert.equal(v.stored.other,"not json");assert.equal(v.stored.list,"[true]");assert(!("media-dashboard-popups-v1" in v.stored));
assert.equal(visit(old(true),true,{type:"shows"}).on,true);
console.log("Guide pop-ups: OK");
