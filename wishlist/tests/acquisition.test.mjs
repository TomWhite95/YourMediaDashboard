import assert from "node:assert/strict";
import {calculate,sixMonthsAgo} from "../lib/scoring.ts";
import {chooseScore,storeScores} from "../lib/store-choice.ts";
import {suggestBaskets} from "../lib/spend.ts";
const asOf=new Date().toISOString().slice(0,10);
const date=n=>new Date(Date.parse(asOf)-n*86400000).toISOString().slice(0,10);
const history=Array.from({length:120},(_,i)=>({date:date(120-i),price:i%40<7?7:20}));
const game={id:"game",title:"Game",appId:1,kind:"game",shop:"Steam",price:6,regular:20,history,allTimeLow:7};
const a=calculate(game),old=calculate({...game,history:[{date:date(500),price:1},...history],allTimeLow:1}),free=calculate({...game,history:[{date:date(121),price:0},...history],allTimeLow:0});
assert.equal(a.score,old.score);assert.equal(a.score,free.score);assert.equal(old.floor,6);assert.equal(old.allTimeFloor,1);assert.equal(free.allTimeFloor,6);assert(old.context.includes("£1.00"));assert(!Object.hasOwn(a,"provisional"));
assert.equal(calculate({...game,price:0}).score,null);
assert.equal(calculate({...game,history:[{date:date(500),price:1}]}).score,null);
assert.equal(sixMonthsAgo("2026-08-31"),"2026-02-28");
const obs={appId:1,records:[{date:date(20),price:3},{date:date(800),price:1},{date:date(12),price:0}],daily:[],importedAt:asOf};
const imported=calculate({...game,manualHistory:obs,history:[]});
assert.equal(imported.floor,3);assert.equal(imported.allTimeFloor,1);assert.equal(imported.available.rarity,false);assert(imported.context.includes("£1.00"));
const gog={id:"123",title:"Game",type:"game",price:2,regular:20,url:"https://www.gog.com/en/game/game",checkedAt:asOf};
const gogManualHistory={...obs,gogId:"123",records:[{date:date(1),price:5}],daily:history};
const both={...game,gog,gogManualHistory};
assert.equal(chooseScore({...both,preferredStore:"steam"}).result.score,a.score);
assert.equal(chooseScore({...both,preferredStore:"gog"}).store,"GOG");
assert.equal(chooseScore({...both,preferredStore:"gog"}).result.allTimeFloor,2);
assert.equal(storeScores({...both,preferredStore:"steam"}).length,1);
const games=[{...both,preferredStore:"both"},{...game,id:"dlc",kind:"dlc",price:3,preferredStore:"steam"},{...both,id:"gog",title:"GOG game",preferredStore:"gog",gog:{...gog,title:"GOG game"}},{...game,id:"other",price:4,preferredStore:"steam"},{...game,id:"free",price:0}];
for(const mixed of [false,true])for(const bias of ["game","dlc","blend"]){
 const baskets=suggestBaskets(games,10,bias,mixed);
 assert(baskets.length);
 for(const b of baskets){assert(b.total<=10&&b.remaining>=0);assert.equal(Math.round((b.total+b.remaining)*100),1000);assert.equal(new Set(b.items.map(i=>i.game.id)).size,b.items.length);if(!mixed)assert.equal(new Set(b.items.map(i=>i.store)).size,1);assert(b.items.every(i=>i.game.id!=="free"&&(i.game.preferredStore==="both"||i.game.preferredStore===i.store.toLowerCase())));assert.equal(b.rating,Math.round(b.items.reduce((s,i)=>s+i.rating*i.cost,0)/(b.total*100)))}
}
assert.equal(suggestBaskets(games,.01).length,0);
console.log("Paid-only scoring, six-month boundaries, historical context, store independence and spend baskets passed.");
