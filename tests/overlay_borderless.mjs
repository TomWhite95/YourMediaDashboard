// Old games in full screen, and shortcuts in games that keep the keyboard. Run: node tests/overlay_borderless.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
import {fileURLToPath} from "node:url";
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,existsSync,rmSync,readdirSync} from "node:fs";
import {join} from "node:path";
import {tmpdir} from "node:os";
const src=process.argv[2]||fileURLToPath(new URL("../overlay/src",import.meta.url)),need=createRequire(import.meta.url),border=need(src+"/borderless.js"),helper=need(src+"/helper.js"),{parse,Watch}=need(src+"/keys.js");

// ---- telling full screen, borderless and windowed apart
const size=(w,h)=>({w,h}),screen={x:0,y:0,w:2560,h:1440,now:size(2560,1440),usual:size(2560,1440)},look=(rect,held=5)=>({rect,held});
assert.equal(border.kindOf(look({x:0,y:0,w:2560,h:1440}),screen),"borderless");assert.equal(border.kindOf(look({x:0,y:0,w:2560,h:1440},3),screen),"exclusive");
assert.equal(border.kindOf(look({x:0,y:0,w:1024,h:768}),{...screen,w:1024,h:768,now:size(1024,768)}),"exclusive");assert.equal(border.kindOf(look({x:100,y:80,w:1280,h:720}),screen),"windowed");assert.equal(border.kindOf(null,screen),null);
for(const f of ["D:\\SteamLibrary\\steamapps\\common\\Old","C:\\GOG Games\\Old","C:\\Games"])assert(border.inShop(f),f);for(const f of ["C:\\Windows\\System32","C:\\Program Files\\Editor"])assert(!border.inShop(f),f);
assert(border.guarded("C:\\x",()=>["EasyAntiCheat"]));assert(!border.guarded("C:\\x",()=>["game.exe","readme.txt"]));

// ---- what older versions put next to games: only our own files come out, and nothing is ever put there again
const dir=mkdtempSync(join(tmpdir(),"helper-")),game=(name,...files)=>{const d=join(dir,name);mkdirSync(d);writeFileSync(join(d,"game.exe"),"MZ");for(const [f,text] of files)writeFileSync(join(d,f),text);return d},OURS="MZ x YourOverlayBorderlessHelper x";
const why=(d,...files)=>helper.inspect(1,()=>false,{exe:join(d,"game.exe"),files}).why;
try{
 assert.equal(helper.add,undefined);assert(!existsSync(src+"/helper"));
 for(const f of ["d3d9.dll","d3d8.dll"]){const d=game("ours-"+f,[f,OURS]);assert.equal(await helper.remove(join(d,f)),"gone");assert.deepEqual(readdirSync(d),["game.exe"])}
 {const d=game("flat",["ddraw.dll",OURS],["ddraw.ini","; Put here by Your Overlay. x"]);assert.equal(await helper.remove(join(d,"ddraw.dll")),"gone");assert.deepEqual(readdirSync(d),["game.exe"])}  // 2D: two files in, two files out
 {const d=game("flat2",["ddraw.dll",OURS],["ddraw.ini","; my own"]);await helper.remove(join(d,"ddraw.dll"));assert.deepEqual(readdirSync(d).sort(),["ddraw.ini","game.exe"])}
 const d=game("mod",["d3d9.dll","somebody's mod"],["save.dat",OURS]),mod=join(d,"d3d9.dll");assert.equal(await helper.remove(mod),"other");assert.equal(readFileSync(mod,"utf8"),"somebody's mod");
 assert.equal(await helper.remove(join(d,"nothing.dll")),"gone");assert.equal(await helper.remove(join(d,"save.dat")),"other");assert(existsSync(join(d,"save.dat")));
 const e=game("others");assert.equal(why(e,"ddraw.dll","d3dim700.dll"),"older");assert.equal(why(e,"C:\\Windows\\ddraw.dll"),"flat");for(const f of ["d3d8.dll","d3d9.dll","d3d11.dll","opengl32.dll"])assert.equal(why(e,f),"locked");
 assert.equal(helper.inspect(1,()=>true,{exe:join(e,"game.exe"),files:["d3d9.dll"]}).why,"anticheat");
 assert.equal(why(game("Apex Legends"),"d3d9.dll"),"anticheat");for(const name of ["Program Files (x86)","steamapps","common","Games","bin","Rome Total War Gold"])assert(!helper.listed("Q:\\zz\\"+name),name);
}finally{rmSync(dir,{recursive:true,force:true})}

// ---- shortcuts in a game that keeps the keyboard
assert.deepEqual(parse("Control+Shift+G"),{mods:["Control","Shift"],key:0x47});assert.equal(parse("Alt+F12").key,0x7B);assert.equal(parse("Control+;"),null);assert.equal(parse(""),null);
let n=0,t=1000;const w=new Watch("Control+Shift+G",()=>n++),hold=(keys,ms=50)=>{for(let i=0;i<ms;i+=25){t+=25;w.look(v=>keys.includes(v),t)}},C=17,S=16,G=71,A=18;
hold([]);hold([C,S]);hold([C,S,G]);assert.equal(n,0);hold([C]);assert.equal(n,0);hold([],300);assert.equal(n,1);          // when it's let go, once
hold([C,S,G],2000);assert.equal(n,2);hold([],300);assert.equal(n,2);hold([C,S,A,G]);hold([]);hold([G]);hold([G,C,S]);hold([]);assert.equal(n,2); // held; with Alt too; in the wrong order
hold([C,S,G]);w.windows(t);hold([],300);assert.equal(n,2);hold([C,S,G]);hold([],300);assert.equal(n,3);                    // Windows passed it on already: not twice
w.rest();hold([C,S,G]);hold([]);assert.equal(n,3);                                                                         // already down when the game came up
console.log("Old games: everything holds.");
