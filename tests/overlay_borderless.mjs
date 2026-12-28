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

// ---- the helper: one file, only where there is none, and only ours comes out
const exe=machine=>{const b=Buffer.alloc(4096);b.write("MZ");b.writeUInt32LE(0x80,0x3C);b.write("PE\0\0",0x80,"latin1");b.writeUInt16LE(machine,0x84);return b};
const dir=mkdtempSync(join(tmpdir(),"helper-")),game=(name,machine=0x14C)=>{const d=join(dir,name);mkdirSync(d);writeFileSync(join(d,"game.exe"),exe(machine));return d};
const ask=(d,...files)=>helper.inspect(1,()=>false,{exe:join(d,"game.exe"),files});
try{
 for(const [name,machine,file,kind,bits] of [["nine",0x14C,"D3D9.dll","d3d9",32],["eight",0x14C,"d3d8.dll","d3d8",32],["nine64",0x8664,"d3d9.dll","d3d9",64]]){
  const d=game(name,machine),i=ask(d,"C:\\Windows\\"+file);assert.deepEqual([i.ok,i.there,i.kind,i.bits],[true,false,kind,bits]);assert.equal((await helper.add(i)).ok,true);
  const dll=readFileSync(i.file),pe=dll.readUInt32LE(0x3C);assert.equal(dll.readUInt16LE(pe+4),bits===32?0x14C:0x8664);assert(dll.includes(kind==="d3d8"?"Direct3DCreate8":"Direct3DCreate9"));
  assert.equal(ask(d,"d3d9.dll").there,true);assert.equal((await helper.add(i)).why,"taken");assert.equal(await helper.remove(i.file),"gone");assert.deepEqual(readdirSync(d),["game.exe"])}
 {const d=game("flat"),i=ask(d,"C:\\Windows\\ddraw.dll");assert.deepEqual([i.ok,i.kind],[true,"ddraw"]);assert.equal((await helper.add(i)).ok,true);assert.deepEqual(readdirSync(d).sort(),["ddraw.dll","ddraw.ini","game.exe"]); // 2D: two files in, two files out
  const ini=readFileSync(join(d,"ddraw.ini"),"latin1");for(const line of ["fullscreen= true","windowed= true","border= false","maintas= true"])assert(ini.includes("\n"+line),line);
  assert.equal(await helper.remove(i.file),"gone");assert.deepEqual(readdirSync(d),["game.exe"]);writeFileSync(join(d,"ddraw.ini"),"; my own");assert.equal(ask(d,"ddraw.dll").why,"taken");assert.equal(ask(game("flat64",0x8664),"ddraw.dll").why,"locked")}
 const d=game("mod"),mod=join(d,"d3d9.dll");writeFileSync(mod,"somebody's mod");assert.equal(ask(d,"d3d9.dll").why,"taken");assert.equal(await helper.remove(mod),"other");assert.equal(readFileSync(mod,"utf8"),"somebody's mod");
 assert.equal(await helper.remove(join(d,"nothing.dll")),"gone");const save=join(d,"save.dat");writeFileSync(save,"x YourOverlayBorderlessHelper x");assert.equal(await helper.remove(save),"other");assert(existsSync(save));
 const e=game("others");assert.equal(ask(e,"ddraw.dll","d3dim700.dll").why,"older");assert.equal(ask(e,"d3d11.dll").why,"locked");assert.equal(ask(e,"opengl32.dll").why,"locked");assert.equal(helper.inspect(1,()=>true,{exe:join(e,"game.exe"),files:["d3d9.dll"]}).why,"anticheat");
 const listed=game("Apex Legends");assert.equal(ask(listed,"d3d9.dll").why,"anticheat");for(const name of ["Program Files (x86)","steamapps","common","Games","bin","Rome Total War Gold"])assert(!helper.listed("Q:\\zz\\"+name),name);
}finally{rmSync(dir,{recursive:true,force:true})}

// ---- shortcuts in a game that keeps the keyboard
assert.deepEqual(parse("Control+Shift+G"),{mods:["Control","Shift"],key:0x47});assert.equal(parse("Alt+F12").key,0x7B);assert.equal(parse("Control+;"),null);assert.equal(parse(""),null);
let n=0,t=1000;const w=new Watch("Control+Shift+G",()=>n++),hold=(keys,ms=50)=>{for(let i=0;i<ms;i+=25){t+=25;w.look(v=>keys.includes(v),t)}},C=17,S=16,G=71,A=18;
hold([]);hold([C,S]);hold([C,S,G]);assert.equal(n,0);hold([C]);assert.equal(n,0);hold([],300);assert.equal(n,1);          // when it's let go, once
hold([C,S,G],2000);assert.equal(n,2);hold([],300);assert.equal(n,2);hold([C,S,A,G]);hold([]);hold([G]);hold([G,C,S]);hold([]);assert.equal(n,2); // held; with Alt too; in the wrong order
hold([C,S,G]);w.windows(t);hold([],300);assert.equal(n,2);hold([C,S,G]);hold([],300);assert.equal(n,3);                    // Windows passed it on already: not twice
w.rest();hold([C,S,G]);hold([]);assert.equal(n,3);                                                                         // already down when the game came up
console.log("Old games: everything holds.");
