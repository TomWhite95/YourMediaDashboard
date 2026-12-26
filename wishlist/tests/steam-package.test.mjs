import assert from "node:assert/strict";
import {ANCIENT_GODS,knownSteamPackage,parsePackageQuote,fetchPackageQuote,applyPackageQuote,refreshPackageGame,isAncientGodsSearch} from "../lib/steam-packages.ts";
import {parseSteamAppId} from "../lib/history.ts";
import {calculate} from "../lib/scoring.ts";
import {mergeManual} from "../lib/manual-history.ts";
import {chooseScore} from "../lib/store-choice.ts";
import {suggestBaskets} from "../lib/spend.ts";
const id=ANCIENT_GODS.appId,sub=ANCIENT_GODS.packageId,checkedAt="2026-12-25T12:30:00Z",today=checkedAt.slice(0,10);
const response={[sub]:{success:true,data:{name:ANCIENT_GODS.title,apps:[{id:1098292},{id},{id:1098293},{id:4764470}],price:{currency:"GBP",initial:1799,final:1259,individual:4000,discount_percent:30},header_image:"https://shared.akamai.steamstatic.com/store_item_assets/steam/subs/370432/header.jpg"}}};
const quote=parsePackageQuote(response,ANCIENT_GODS,checkedAt);
assert.equal(quote.price,12.59);assert.equal(quote.regular,17.99);
assert.equal(parseSteamAppId("https://store.steampowered.com/sub/370432/"),id);
assert.equal(parseSteamAppId("https://store.steampowered.com/sub/370452/"),null);
assert.equal(parseSteamAppId("https://store.steampowered.com/app/1098291/"),id);
assert.equal(knownSteamPackage(1098292),null);
assert(isAncientGodsSearch("Doom Eternal Ancient Gods Collection"));
assert(!isAncientGodsSearch("DOOM Eternal: The Ancient Gods - Part Two"));
for(const wrong of [
 {[370452]:response[sub]},
 {[sub]:{success:false}},
 {[sub]:{success:true,data:{...response[sub].data,apps:[{id:782330}]}}},
 {[sub]:{success:true,data:{...response[sub].data,price:{...response[sub].data.price,currency:"USD"}}}},
 {[sub]:{success:true,data:{...response[sub].data,price:{...response[sub].data.price,final:0}}}}
])assert.throws(()=>parsePackageQuote(wrong));
const prior={id:"doom",title:"Old app title",appId:id,kind:"game",shop:"Steam",price:1,regular:59.99,history:[{date:"2026-10-01",price:1}],allTimeLow:1,customImage:"https://example.com/art.png",preferredStore:"both"};
const g=applyPackageQuote(prior,quote);
assert.equal(g.kind,"dlc");assert.equal(g.steamPackageId,sub);assert.equal(g.url,"https://store.steampowered.com/sub/370432");assert.equal(g.price,12.59);assert.equal(g.history.length,0);assert.equal(g.legacySteamAppHistory.allTimeLow,1);assert.equal(g.customImage,prior.customImage);
const first=calculate(g,undefined,undefined,today);assert.equal(first.score,null);assert.equal(first.allTimeFloor,12.59);
const imported=mergeManual(g,{steam:{appId:id,records:[{date:"2026-10-25",price:9.99}],daily:[],importedAt:checkedAt}},today);
assert.equal(calculate(imported,undefined,undefined,today).allTimeFloor,9.99);
assert.equal(calculate(imported,undefined,undefined,today).floor,9.99);
assert.equal(calculate(imported,undefined,undefined,today).available.rarity,false);
assert(calculate(imported,undefined,undefined,today).score!==null);
const next=applyPackageQuote(g,{...quote,checkedAt:"2026-12-28T12:00:00Z",price:17.99});
assert.equal(next.packageObservations.length,2);assert.equal(next.history.length,0);assert.equal(next.allTimeLow,12.59);
assert.equal(calculate(next,undefined,undefined,"2026-12-28").observedDays,0);
const gog={...imported,preferredStore:"gog",gog:{id:"123",title:g.title,price:2,regular:9,url:"https://gog.com",type:"dlc",checkedAt}};
assert.equal(chooseScore(gog).result.allTimeFloor,2);
assert.equal(chooseScore(gog).result.score,null);
const origFetch=globalThis.fetch;
try{
 globalThis.fetch=async(url,options)=>{const u=new URL(url);assert.equal(u.origin,"https://store.steampowered.com");assert.equal(u.pathname,"/api/packagedetails/");assert.equal(u.searchParams.get("cc"),"gb");assert.equal(u.searchParams.get("packageids"),"370432");assert.equal(options.headers.Authorization,undefined);assert.equal(options.headers.Cookie,undefined);return Response.json(response)};
 assert.equal((await fetchPackageQuote()).price,12.59);
 assert.equal((await refreshPackageGame(prior)).price,12.59);
 globalThis.fetch=async()=>new Response("",{status:503});
 const failed=await refreshPackageGame(g);assert.equal(failed.price,12.59);assert(failed.priceNote.includes("Last verified"));
 const never=await refreshPackageGame(prior);assert.equal(never.price,null);assert.equal(never.history.length,0);assert(never.priceNote.includes("No unverified"));
 assert.equal(suggestBaskets([{...imported,priceNote:failed.priceNote}],30).length,0);
}finally{globalThis.fetch=origFetch}
console.log("Exact DOOM package selection, UK quote validation, manual history, store isolation, cached failures and purchase link tests passed.");
