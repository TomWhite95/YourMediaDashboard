// Which walkthrough goes with which program. Run: node tests/overlay_games.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
const {choices,guess,decide,tidy,inGame,stillNews}=createRequire(import.meta.url)("../overlay/src/games.js");
const game=(id,title,more={})=>({id,title,type:"games",walkthrough_file:true,attrs:{},...more});
const list=choices([game(1,"Tidewrack"),game(2,"Middle-earth: Shadow of Mordor",{attrs:{status:"In-Progress"}}),game(3,"Paper Comets",{walkthrough_file:false}),game(4,"Harbour Lights",{type:"shows"}),game(5,"Paper Comets 2"),null]);
assert.deepEqual(list.map(g=>g.id),[2,5,1]);assert.deepEqual(choices("x"),[]);
const is=(f,id)=>assert.equal(guess(f,list)?.id??null,id,JSON.stringify(f));
is({exe:"ShadowOfMordor.exe",title:""},2);is({exe:"game.exe",title:"Middle-earth™: Shadow of Mordor"},2);is({exe:"Tidewrack-Win64-Shipping.exe",title:""},1);is({exe:"tidewrack_dx12.exe"},1);
is({exe:"game.exe",title:""},null);is({exe:"launcher.exe",title:"Launcher"},null);is({exe:"unknown.exe",title:"Something Else"},null);is({},null);is(null,null);
assert.equal(guess({exe:"papercomets.exe"},[{id:1,title:"Paper Comets 2"},{id:2,title:"Paper Comets 3"}]),null); // two that fit
assert.equal(guess({exe:"papercomets.exe"},[{id:1,title:"Paper Comets"},{id:2,title:"Paper Comets 3"}]).id,1);assert.equal(guess({exe:"x.exe",title:"Doom"},[{id:1,title:"Doom"},{id:2,title:"Doom"}]),null);
const cfg={gameAsk:true,gameNever:["editor.exe"],gameLinks:{"tidewrack.exe":{item:1,title:"Tidewrack"}}},on=exe=>({fullscreen:true,exe});
assert.equal(decide(cfg,on("Tidewrack.exe")),"open");assert.equal(decide(cfg,on("new.exe")),"ask");assert.equal(decide(cfg,on("Editor.exe")),"nothing");assert.equal(decide(cfg,on("chrome.exe")),"nothing");
assert.equal(decide(cfg,{fullscreen:false,exe:"new.exe"}),"nothing");assert.equal(decide({...cfg,gameAsk:false},on("new.exe")),"nothing");assert.equal(decide({...cfg,gameAsk:false},on("tidewrack.exe")),"open");
for(const odd of ["constructor","toString","__proto__"])assert.equal(decide(cfg,on(odd)),"ask");
assert.deepEqual(tidy({}),{gameLinks:{},gameAllowed:[],gameNever:[],gameAsk:true,gameOpen:false});
assert.deepEqual(tidy({gameLinks:{"a.exe":{item:1},"b.exe":{item:"1"},"C:\\x\\d.exe":{item:2},"e.exe":null},gameNever:["C:\\Tools\\Editor.EXE","editor.exe",7,""],gameAsk:false,gameOpen:"yes"}),{gameLinks:{"a.exe":{item:1,title:""}},gameAllowed:[],gameNever:["editor.exe","7"],gameAsk:false,gameOpen:false});
assert.deepEqual(tidy({gameAllowed:["Chrome.EXE",3]}).gameAllowed,["chrome.exe","3"]);assert.equal(decide({...cfg,gameAllowed:["chrome.exe"]},on("chrome.exe")),"ask");
assert.deepEqual(tidy({gameLinks:[1],gameNever:"x"}).gameNever,[]);
// Friends' pop-ups: only with a game in front, by the G badge's rule.
const mine={...cfg,badgeAutoHide:"fullscreen",gameList:["windowed.exe"],gameAllowed:[]};
for(const [f,want] of [[null,false],[{},false],[{fullscreen:false,exe:"explorer.exe"},false],[{fullscreen:false,exe:"new.exe"},false],[on("new.exe"),true],[on("chrome.exe"),false],[on("netflix.exe"),false],[on("Editor.exe"),false],[{fullscreen:false,exe:"windowed.exe"},true],[{fullscreen:false,exe:"tidewrack.exe"},true]])assert.equal(inGame(f,mine),want,JSON.stringify(f));
assert.equal(inGame(on("new.exe"),{...mine,badgeAutoHide:"games"}),false);assert.equal(inGame(on("windowed.exe"),{...mine,badgeAutoHide:"games"}),true);assert.equal(inGame(on("chrome.exe"),{...mine,gameAllowed:["chrome.exe"]}),true);assert.equal(inGame(on("new.exe"),{...mine,badgeAutoHide:"always"}),true);
const now=1e10;assert.deepEqual(stillNews([{uid:1,born:now-7.3e6},{uid:2,born:now-6e6},{uid:3,bypass:true}],now).map(t=>t.uid),[2,3]);
console.log("Overlay games: OK");
