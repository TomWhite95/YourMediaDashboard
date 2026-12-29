// Pop-ups and the G bar in places of their own, for each game (#53). Run: node tests/overlay_places.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import {readFileSync} from "node:fs";
const src=process.argv[2]||fileURLToPath(new URL("../overlay/src",import.meta.url)),need=createRequire(import.meta.url),p=need(src+"/places.js"),games=need(src+"/games.js");
const usual={toastCorner:"bottom-centre",friendCorner:"top-left",badgeCorner:"bottom-centre",badgePos:null,badgeDock:true};
const fresh=saved=>p.tidy({...usual,gameLinks:{},...saved}),again=c=>p.tidy(JSON.parse(JSON.stringify(c)));

// ---- nobody's corners change, and two games don't get in each other's way
let c=fresh({gameLinks:{"shadowofmordor.exe":{item:7,title:"Middle-earth: Shadow of Mordor"},"pgr2.exe":{item:9,title:"Project Gotham Racing 2"}}});
const mordor=p.gameOf(c,{exe:"C:\\Games\\ShadowOfMordor.exe",title:"Shadow of Mordor"}),pgr=p.gameOf(c,{exe:"pgr2.exe",title:"PGR2"}),other=p.gameOf(c,{exe:"celeste.exe",title:"Celeste"});
assert.deepEqual([mordor.item,mordor.title,pgr.item,other.item,other.title],[7,"Middle-earth: Shadow of Mordor",9,null,"Celeste"]);assert.equal(p.gameOf(c,{exe:"",title:"x"}),null);
for(const g of [mordor,pgr,other,null])for(const k in usual)assert.deepEqual(p.of(c,g,k),usual[k],k);
assert(p.set(c,mordor,"toastCorner","top-left"));assert(p.set(c,pgr,"toastCorner","bottom-right"));c=again(c);
assert.deepEqual([mordor,pgr,other,null].map(g=>p.of(c,g,"toastCorner")),["top-left","bottom-right","bottom-centre","bottom-centre"]);assert.equal(p.of(c,mordor,"friendCorner"),"top-left");
c.toastCorner="top-right";assert.deepEqual([mordor,pgr,other].map(g=>p.of(c,g,"toastCorner")),["top-left","bottom-right","top-right"]);                       // changing every game leaves those two
assert(p.set(c,mordor,"bar",{corner:"bottom-left",pos:{x:40.4,y:50},dock:true}));assert.deepEqual([p.of(c,mordor,"badgeCorner"),p.of(c,mordor,"badgePos"),p.of(c,mordor,"badgeDock"),p.of(c,pgr,"badgePos")],["bottom-left",{x:40,y:50},true,null]);
assert.deepEqual(p.rows(c,pgr).map(r=>[r.title,r.says,r.now]),[["Project Gotham Racing 2","Pop-ups bottom right",true],["Middle-earth: Shadow of Mordor","Pop-ups top left, G bar where you dragged it",false]]);
assert(p.set(c,pgr,"toastCorner",undefined));assert(!p.has(c,pgr,"toastCorner"));assert.equal(p.rows(c,null).length,1);p.forget(c,"i7");assert.deepEqual(c.gamePlaces,[]);
assert.equal(p.set(c,null,"toastCorner","top-left"),false);assert.equal(p.set(c,mordor,"opacity",1),false);p.set(c,mordor,"toastCorner","middle");assert.deepEqual(c.gamePlaces,[]);

// ---- by the game in your library: another program, another number, or a walkthrough that came later
p.set(c,mordor,"toastCorner","top-left");c.gameLinks={"som-v2.exe":{item:7,title:"Middle-earth: Shadow of Mordor"}};assert.equal(p.of(c,p.gameOf(c,{exe:"som-v2.exe"}),"toastCorner"),"top-left");
c.gameLinks={"som-v2.exe":{item:70,title:"Middle-earth: Shadow of Mordor"}};let g=p.gameOf(c,{exe:"som-v2.exe"});assert.equal(p.of(c,g,"toastCorner"),"top-left");p.set(c,g,"friendCorner","bottom-left");assert.equal(c.gamePlaces.length,1);assert.equal(c.gamePlaces[0].item,70);
c=fresh({gameLinks:{"a.exe":{item:1,title:"Twice"},"b.exe":{item:2,title:"Twice"}}});p.set(c,p.gameOf(c,{exe:"a.exe"}),"toastCorner","top-left");assert.equal(p.of(c,p.gameOf(c,{exe:"b.exe"}),"toastCorner"),"bottom-centre"); // the same title twice in a library is two games
c=fresh({});p.set(c,p.gameOf(c,{exe:"celeste.exe",title:"Celeste"}),"toastCorner","top-right");c.gameLinks={"celeste.exe":{item:5,title:"Celeste"}};g=p.gameOf(c,{exe:"celeste.exe"});assert.equal(p.of(c,g,"toastCorner"),"top-right");p.set(c,g,"friendCorner","top-right");assert.deepEqual(c.gamePlaces.map(x=>x.item),[5]);

// ---- emulators: the window says which game it is
c=fresh({});const link=(exe,game,title)=>games.link(c,exe,game,{title});link("pcsx2.exe",{id:11,title:"Burnout 3"},"Burnout 3 - Takedown");link("pcsx2.exe",{id:12,title:"Black"},"Black");
const in_=(title,opened)=>p.gameOf(c,{exe:"pcsx2.exe",title,opened});assert.deepEqual([in_("Burnout 3 - Takedown").item,in_("Black").item,in_("Black | FPS: 50").item,in_("PCSX2").item,in_("PCSX2",12).item,in_("Something Else").item],[11,12,12,null,12,null]);
p.set(c,in_("Black"),"toastCorner","top-left");p.set(c,in_("Something Else"),"toastCorner","top-right");c=again(c);
assert.deepEqual(["Burnout 3 - Takedown","Black","Something Else","Another Thing","PCSX2"].map(t=>p.of(c,in_(t),"toastCorner")),["bottom-centre","top-left","top-right","bottom-centre","bottom-centre"]);

// ---- odd things in the file
for(const bad of [null,5,"x",{},[null,5,{},{exe:"a.exe"},{exe:"a.exe",toastCorner:"middle"},{exe:"",toastCorner:"top-left"},{exe:"a.exe",bar:{corner:"x"}}]])assert.deepEqual(fresh({gamePlaces:bad}).gamePlaces,[]);
assert.deepEqual(fresh({gamePlaces:[{item:3,exe:"A.EXE",title:"T",toastCorner:"top-left",extra:1},{item:3,exe:"b.exe",toastCorner:"top-right"},{exe:"b.exe",bar:{corner:"top-left",dock:true,pos:{x:"1",y:2}}}]}).gamePlaces,[{item:3,exe:"a.exe",win:"",title:"T",toastCorner:"top-left"},{item:null,exe:"b.exe",win:"",title:"b.exe",bar:{corner:"top-left",pos:null,dock:false}}]);

// ---- everything that puts something on screen asks for the place of this game
const main=readFileSync(src+"/main.js","utf8");for(const k of ["toastCorner","friendCorner"])for(const line of main.split("\n").filter(l=>l.includes("cfg."+k)))assert(/usual:/.test(line),line);
console.log("places: ok");
