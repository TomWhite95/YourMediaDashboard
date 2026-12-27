// Runs the unit checks, then the built server end to end with a throwaway database.
import {spawn,spawnSync} from "node:child_process";
import {readdirSync,mkdtempSync,rmSync,existsSync,writeFileSync,mkdirSync,readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {tmpdir} from "node:os";
import {join} from "node:path";
import assert from "node:assert/strict";
const here=fileURLToPath(new URL("./",import.meta.url));let failed=0;
for(const name of readdirSync(here).filter(n=>n.endsWith(".test.mjs"))){
 const r=spawnSync(process.execPath,["--no-warnings","--experimental-strip-types",join(here,name)],{encoding:"utf8"});
 console.log((r.status?"FAIL ":"ok   ")+name);if(r.status){failed++;console.error(r.stderr)}
}
{const ours=[...readFileSync(join(here,"..","lib","currency.ts"),"utf8").matchAll(/^ ([A-Z]{3}):\{name:"([^"]+)"/gm)].map(m=>m[1]+m[2]).sort(),wizard=join(here,"..","..","installer","ui","wizard.js");
 if(existsSync(wizard)){const list=[...readFileSync(wizard,"utf8").match(/const CURRENCIES=(.*);/)[1].matchAll(/\['([A-Z]{3})','([^']+)'\]/g)].map(m=>m[1]+m[2]).sort();assert.deepEqual(list,ours);console.log("ok   the installer has the same currencies")}}
const entry=join(here,"..","dist","server.mjs");
if(!existsSync(entry)){console.error("Run npm run build first.");process.exit(1)}
const data=mkdtempSync(join(tmpdir(),"gamevault-")),port=18792+Math.floor(Math.random()*500),base="http://127.0.0.1:"+port;
writeFileSync(join(data,"profile.json"),JSON.stringify({name:"James"}));
mkdirSync(join(data,"db"));writeFileSync(join(data,"db","new-key.json"),JSON.stringify({steam_index:"",currency:"PLN"}));
const server=spawn(process.execPath,[entry],{env:{...process.env,GAMEVAULT_PORT:String(port),GAMEVAULT_DATA:join(data,"db"),GAMEVAULT_PROFILE:join(data,"profile.json")},stdio:["ignore","pipe","inherit"]});
try{
 await new Promise(r=>server.stdout.once("data",r));
 let cookie="";
 const call=async(path,body,headers={})=>{const r=await fetch(base+path,{method:body?"POST":"GET",headers:{...(body?{"Content-Type":"application/json"}:{}),cookie,...headers},body:body?JSON.stringify(body):undefined});const c=r.headers.getSetCookie()[0];if(c)cookie=c.split(";")[0];return {status:r.status,json:await r.json().catch(()=>null),cookie:c}};
 assert((await (await fetch(base+"/")).text()).includes("James’ Wishlist"));
 assert.equal((await fetch(base+"/..%2f..%2fpackage.json")).status,404);
 assert.equal((await call("/api/auth")).json.canSetup,true);
 assert.equal((await call("/api/auth",null,{"X-Forwarded-For":"9.9.9.9"})).json.canSetup,false);
 assert.equal((await call("/api/entries",{title:"x"})).status,401);
 const pw="a long passphrase";
 assert.equal((await call("/api/auth",{action:"setup",password:pw,confirm:pw},{"X-Forwarded-For":"9.9.9.9"})).status,403);
 assert.equal((await call("/api/auth",{action:"setup",password:pw,confirm:pw})).status,200);
 const added=await call("/api/entries",{title:"Lanterns of Vell",kind:"game",preferredStore:"steam"});assert.equal(added.status,200,JSON.stringify(added.json));
 let d=(await call("/api/dashboard")).json;assert.equal(d.games.length,1);assert.equal(d.currency,"PLN");
 // The currency from setup is there. Changing it keeps the entry, survives saving the scoring, and travels in a backup.
 assert.equal((await call("/api/currency",{currency:"XYZ"})).status,400);assert.deepEqual((await call("/api/currency",{currency:"EUR"})).json,{currency:"EUR",changed:true});
 await call("/api/dashboard",{weights:{historical:50},dlcBonus:3});d=(await call("/api/dashboard")).json;assert.deepEqual([d.currency,d.askCurrency,d.weights.historical,d.dlcBonus,d.games[0].currency,d.games[0].title],["EUR",false,50,3,"EUR","Lanterns of Vell"]);
 const backup=(await call("/api/backup")).json;assert.equal(backup.trackedGames.length,1);
 assert.equal((await call("/api/backup",{...backup,trackedGames:[{...backup.trackedGames[0],id:"wrong"}]})).status,400);
 assert.equal((await call("/api/dashboard")).json.games.length,1);
 assert.equal((await call("/api/backup",backup)).json.titles,1);
 assert.equal((await call("/api/backup",backup,{origin:"https://evil.example"})).status,403);
 await call("/api/auth",{action:"logout"});assert.equal((await call("/api/dashboard")).json.authenticated,false);
 const login=await call("/api/auth",{action:"login",password:pw},{"X-Forwarded-Proto":"https"});assert.equal(login.status,200);assert(login.cookie.includes("; Secure"));
 assert.equal((await call("/api/auth",{action:"login",password:"wrong password"})).status,401);
 console.log("ok   built server");
}catch(e){failed++;console.error("FAIL built server",e)}finally{server.kill();await new Promise(r=>server.once("exit",r));rmSync(data,{recursive:true,force:true})}
process.exit(failed?1:0);
