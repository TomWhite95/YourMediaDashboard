// Programs that play several games: the window title chooses the walkthrough. Run: node tests/overlay_titles.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
const G=createRequire(import.meta.url)("../overlay/src/games.js");
const list=G.choices([[1,"Brass Harbour"],[2,"Lantern Road X"],[3,"Lantern Road X-2"],[4,"Tidewrack"],[5,"Halo: The Master Chief Collection"],[6,"Halo 3"],[7,"Halo 2"],[8,"Minecraft"],[9,"Ys"]].map(([id,title])=>({id,title,type:"games",walkthrough_file:true})));
const by=id=>list.find(g=>g.id===id),cfg=(gameLinks={},more={})=>({gameAsk:true,...G.tidy({gameLinks}),...more}),full=(exe,title="")=>({fullscreen:true,exe,title});
const key=(exe,title,want)=>assert.equal(G.meaning(exe,title).key,want,title);

// Which programs are like that
for(const exe of ["pcsx2.exe","pcsx2-qt.exe","PCSX2-qtx64-avx2.exe","Dolphin.exe","retroarch.exe","xemu.exe","rpcs3.exe","PPSSPPWindows64.exe","duckstation-qt-x64-ReleaseLTCG.exe","DolphinQt2.exe","xenia_canary.exe","snes9x-x64.exe","mesen.exe","MCC-Win64-Shipping.exe","MCCWinStore-Win64-Shipping.exe"])assert.equal(G.known(exe)?.many,true,exe);
for(const exe of ["game.exe","javaw.exe","Game-Win64-Shipping.exe","nw.exe","hl2.exe"])assert.equal(G.known(exe)?.many,false,exe);
for(const exe of ["tidewrack.exe","halo3.exe","gamera.exe","mainframe.exe","dolphinquest.exe","eldenring.exe","stellaris.exe","genshinimpact.exe","puyopuyotetris.exe","vicecity.exe","aresurrected.exe","xeniablade.exe","mameda.exe","constructor"])assert.equal(G.known(exe),null,exe);

// What a title says
key("pcsx2-qt.exe","Brass Harbour (USA) [SLUS-20312]","brassharbour");key("dolphin.exe","Dolphin 2407 | JIT64 DC | Direct3D 11 | HLE | Brass Harbour (GBHE01)","brassharbour");
key("rpcs3.exe","FPS: 59.94 | Vulkan | 0.0.30-16 | Brass Harbour [BLUS30443]","brassharbour");key("rpcs3.exe","FPS: 31.02 | Vulkan | 0.0.30-16 | Brass Harbour [BLUS30443]","brassharbour");
key("cemu.exe","Cemu 2.0 - FPS: 60.01 - [Vulkan] - [TitleId: 00050000-101c9500] Brass Harbour [EU v208]","brassharbour");key("ryujinx.exe","Ryujinx 1.1.1403 - Brass Harbour v1.2.1 (0100F2C0115B6000) (64-bit)","brassharbour");
key("mgba.exe","mGBA - Brass Harbour - (60 fps) - 0.10.3","brassharbour");key("ppssppwindows64.exe","PPSSPP v1.17.1 - ULUS10041 : Brass Harbour","brassharbour");
key("dosbox.exe","DOSBox 0.74-3, Cpu speed:     3000 cycles, Frameskip  0, Program:  HARBOUR","harbour");key("javaw.exe","Minecraft* 1.21.4 - Multiplayer (3rd-party Server)","minecraft");key("javaw.exe","Minecraft 1.21.4","minecraft");
key("game.exe","Halo 3","halo3");key("game.exe","Ratchet - Going Home","ratchetgoinghome");key("game.exe","Área 7","area7");
for(const [exe,t] of [["pcsx2-qt.exe","PCSX2 v2.2.0"],["dolphin.exe","Dolphin 2407"],["dolphin.exe","Dolphin 5.0 | JIT64 DC | OpenGL | HLE"],["retroarch.exe","RetroArch Snes9x 1.62.3"],["xemu.exe","xemu | v0.7.120"],["mcc-win64-shipping.exe","Halo: The Master Chief Collection  "],["rpcs3.exe","RPCS3 0.0.30"],["dosbox.exe","DOSBox 0.74-3, Cpu speed: 3000 cycles"],["game.exe",""],["game.exe","Game"],["javaw.exe","OpenJDK Platform"],["game.exe","2048"]])key(exe,t,"");

// An ordinary program is as it always was
let c=cfg({"tidewrack.exe":{item:4,title:"Tidewrack"}});assert.deepEqual(c.gameLinks,{"tidewrack.exe":{item:4,title:"Tidewrack"}});assert.equal(G.decide(c,full("tidewrack.exe","Whatever")),"open");assert.equal(G.decide(c,full("new.exe")),"ask");
G.link(c,"tidewrack.exe",by(1),{title:"Something"});assert.deepEqual(c.gameLinks["tidewrack.exe"],{item:1,title:"Brass Harbour"});

// A link from before: kept, right for its own game, and no longer opened for another
c=cfg({"pcsx2-qt.exe":{item:2,title:"Lantern Road X"}});assert.deepEqual(c.gameLinks["pcsx2-qt.exe"],{item:2,title:"Lantern Road X",games:[{item:2,title:"Lantern Road X",windows:[]}]});assert.deepEqual(G.tidy(c).gameLinks,c.gameLinks);
assert.equal(G.decide(c,full("pcsx2-qt.exe")),"title");const at=t=>G.which(c,full("pcsx2-qt.exe",t),list);
assert.equal(at("Lantern Road X (USA)").open.id,2);assert.deepEqual([at("Lantern Road X-2 (USA)").open,at("Lantern Road X-2 (USA)").guess.id],[undefined,3]);assert.deepEqual([at("Unknown Game").ask,at("Unknown Game").guess],[true,null]);assert.equal(at("PCSX2 v2.2.0").vague,true);
// Only a close match is a question, never opened by itself
c=cfg({"pcsx2.exe":{item:3,title:"Lantern Road X-2"}});assert.deepEqual([G.which(c,full("pcsx2.exe","Lantern Road"),list).open,G.which(c,full("pcsx2.exe","Lantern Road X"),list).open],[undefined,undefined]);
c=cfg({"mgba.exe":{item:4,title:"Tidewrack"}});assert.equal(G.which(c,full("mgba.exe","mGBA - Tidewrack - Second Wave"),list).open,undefined);

// Several walkthroughs in one program, each with its own window titles
c=cfg();G.link(c,"dolphin.exe",by(1),{title:"Dolphin 2407 | HLE | Brazen Port (GBHE01)"});G.link(c,"dolphin.exe",by(4),{title:"Dolphin 2407 | HLE | Tide (GTDE01)"});
const d=t=>G.which(c,full("dolphin.exe",t),list);assert.equal(d("Dolphin 2412 | Vulkan | HLE | Brazen Port (GBHE01)").open.id,1);assert.equal(d("Dolphin 2407 | HLE | Tide (GTDE01)").open.id,4);assert.equal(d("Dolphin 2407").ask,true);
assert.deepEqual(G.linked(c,"dolphin.exe").map(g=>g.item),[4,1]);assert.equal(G.mayChange(c,"dolphin.exe"),true);
G.link(c,"dolphin.exe",by(6),{title:"Tide"});assert.equal(d("Tide").open.id,6); // corrected: the last answer counts
G.link(c,"dolphin.exe",by(6),{title:"Dolphin 2407"});assert.deepEqual(G.linked(c,"dolphin.exe")[0].windows,["tide"]); // a title that says nothing isn't remembered
assert.deepEqual(G.tidy(c).gameLinks,c.gameLinks);assert.deepEqual(G.tidy(JSON.parse(JSON.stringify(c))).gameLinks,c.gameLinks);

// A collection whose title never changes
c=cfg({"mcc-win64-shipping.exe":{item:5,title:"Halo: The Master Chief Collection"}});const mcc=()=>G.which(c,full("MCC-Win64-Shipping.exe","Halo: The Master Chief Collection  "),list);assert.equal(mcc().open.id,5);
G.link(c,"mcc-win64-shipping.exe",by(6),{title:"Halo: The Master Chief Collection  "});assert.equal(mcc().ask,true);assert.deepEqual(G.linked(c,"mcc-win64-shipping.exe").map(g=>g.windows),[[],[]]);

// Plain names: javaw and game.exe
c=cfg({"game.exe":{item:4,title:"Tidewrack"}});assert.equal(G.which(c,full("game.exe","Tidewrack"),list).open.id,4);assert.equal(G.which(c,full("game.exe","Minecraft"),list).guess.id,8);assert.equal(G.which(c,full("game.exe",""),list).ask,true);assert.equal(G.mayChange(c,"game.exe"),false);
G.link(c,"javaw.exe",by(8),{title:"Minecraft 1.21.4 - Singleplayer"});assert.equal(G.which(c,full("javaw.exe","Minecraft* 1.22"),list).open.id,8);G.link(c,"game.exe",by(9),{title:"Ys"});assert.equal(G.which(c,full("game.exe","Ys"),list).open.id,9);

// Any other program can have several too, and goes back to an ordinary link
c=cfg({"engine9.exe":{item:4,title:"Tidewrack"}});G.link(c,"engine9.exe",by(4),{add:true});assert.equal(c.gameLinks["engine9.exe"].games,undefined);G.link(c,"engine9.exe",by(1),{add:true});assert.equal(G.shared(c,"engine9.exe"),true);assert.equal(G.decide(c,full("engine9.exe")),"title");
assert.equal(G.which(c,full("engine9.exe","Tidewrack"),list).open.id,4);assert.equal(G.which(c,full("engine9.exe","Engine"),list).ask,true);G.unlink(c,"engine9.exe",1);assert.deepEqual(c.gameLinks["engine9.exe"],{item:4,title:"Tidewrack"});G.unlink(c,"engine9.exe",4);assert.deepEqual(c.gameLinks,{});
c=cfg({"game.exe":{item:4,title:"Tidewrack"}});G.unlink(c,"game.exe",4);assert.deepEqual(c.gameLinks,{});

// Your choice per program: ask every time, or always the same
c=cfg({"retroarch.exe":{item:4,title:"Tidewrack",how:"same"}});assert.equal(G.which(c,full("retroarch.exe","RetroArch Snes9x"),list).open.id,4);c.gameLinks["retroarch.exe"].how="ask";assert.deepEqual([G.which(c,full("retroarch.exe","Tidewrack"),list).ask,G.which(c,full("retroarch.exe","Tidewrack"),list).guess.id],[true,4]);
assert.equal(cfg({"game.exe":{item:4,title:"T",how:"x"}}).gameLinks["game.exe"].how,undefined);

// Questions switched off: never a card, and one old link still opens
c=cfg({"retroarch.exe":{item:4,title:"Tidewrack"}},{gameAsk:false});assert.equal(G.which(c,full("retroarch.exe","RetroArch"),list).open.id,4);assert.deepEqual(G.which(c,full("retroarch.exe","Brass Harbour"),list),{});assert.equal(G.decide(c,full("pcsx2.exe")),"nothing");
c=cfg({},{gameNever:["game.exe"]});assert.equal(G.decide(c,full("game.exe")),"nothing");

// Walkthroughs that are gone, or made again
c=cfg({"dolphin.exe":{item:1,title:"Brass Harbour",games:[{item:1,title:"Brass Harbour",windows:["a"]},{item:77,title:"Tidewrack",windows:["b"]},{item:78,title:"Gone",windows:[]}]}});assert.equal(G.refresh(c,"dolphin.exe",list),true);assert.deepEqual(G.linked(c,"dolphin.exe").map(g=>[g.item,g.windows]),[[1,["a"]],[4,["b"]]]);assert.equal(G.refresh(c,"dolphin.exe",list),false);
c=cfg({"a1.exe":{item:77,title:"Gone"},"b1.exe":{item:77,title:"Tidewrack"}});G.refresh(c,"a1.exe",list);G.refresh(c,"b1.exe",list);assert.deepEqual(c.gameLinks,{"b1.exe":{item:4,title:"Tidewrack"}});

// Settings with odd things in them
assert.deepEqual(G.tidy({gameLinks:{"game.exe":{item:4,title:"T",games:[{item:"4"},null,{item:4,title:"T",windows:["x",7,"x"]},{item:4}]}}}).gameLinks["game.exe"],{item:4,title:"T",games:[{item:4,title:"T",windows:["x"]}]});
assert.equal(G.meaning("game.exe","x".repeat(5000)).key.length,200);for(const odd of [null,undefined,7,{}])assert.equal(typeof G.meaning("game.exe",odd).key,"string");
console.log("Overlay window titles: OK");
