// Pausing a game while the overlay is open: off for every game, on for the ones you choose. Run: node tests/overlay_pausing.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import {readFileSync} from "node:fs";
const src=process.argv[2]||fileURLToPath(new URL("../overlay/src",import.meta.url)),p=createRequire(import.meta.url)(src+"/pausing.js");
const fresh=saved=>p.tidy({pauseGames:[],pauseNever:[],pauseNote:false,seenApps:[],gameLinks:{},...saved});

let c=fresh({});assert.equal(p.on(c,"a.exe"),false);assert.equal(c.pauseNote,false);                                          // off for everything
c=fresh({freezeGame:false,freezeExclude:["x.exe"]});assert.equal(c.pauseNote,false);assert(!("freezeExclude" in c));
c=fresh({freezeGame:true,seenApps:["a.exe","online.exe"]});assert.equal(p.on(c,"a.exe"),false);assert.equal(c.pauseNote,true);assert(!("freezeGame" in c)); // it was on for every game: off, and it says so
assert.equal(p.turn(c,"A.EXE",true),true);assert.equal(p.on(c,"a.exe"),true);assert.equal(p.on(c,"online.exe"),false);assert.equal(c.pauseNote,false);      // one by one
c=fresh(JSON.parse(JSON.stringify(c)));assert.equal(p.on(c,"a.exe"),true);assert.equal(c.pauseNote,false);                      // and it stays that way
assert.equal(p.turn(c,"a.exe",false),false);assert.equal(p.on(c,"a.exe"),false);
p.turn(c,"online.exe",true);assert.equal(p.never(c,"online.exe"),true);assert.equal(p.on(c,"online.exe"),false);assert.equal(p.turn(c,"online.exe",true),false);assert.equal(p.never(c,"online.exe"),false); // anti-cheat wins, also later
assert.equal(p.on(fresh({pauseGames:["online.exe"],pauseNever:["online.exe"]}),"online.exe"),false);
for(const bad of [null,"a.exe",{0:"a.exe"},[null,"",5]])assert.doesNotThrow(()=>fresh({pauseGames:bad,pauseNever:bad}));assert.equal(p.turn(c,"",true),false);assert.equal(p.on(c,"__proto__"),false);

c=fresh({pauseGames:["old.exe"],pauseNever:["guard.exe"],seenApps:["b.exe","chrome.exe","guard.exe"],gameLinks:{"b.exe":{item:1,title:"Paper Comets"},"now.exe":{item:2,title:"One",games:[{},{}]}}});
assert.deepEqual(p.rows(c,"now.exe",x=>x==="chrome.exe").map(r=>[r.exe,r.title,r.on,r.never,r.now]),[["now.exe","",false,false,true],["old.exe","",true,false,false],["b.exe","Paper Comets",false,false,false],["guard.exe","",false,true,false]]);
assert.deepEqual(p.rows(c,"",()=>true).map(r=>r.exe),["old.exe"]);assert.equal(p.rows(c,"chrome.exe",x=>x==="chrome.exe").some(r=>r.exe==="chrome.exe"),false);
const main=readFileSync(src+"/main.js","utf8");assert(!/cfg\.freeze/.test(main));assert(/pausing\.on\(cfg, target\.exe\) \|\| antiCheat\(target\.pid, target\.exe\)/.test(main)); // asked every time, right before pausing
console.log("pausing: ok");
