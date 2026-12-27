import assert from "node:assert/strict";
import {setCurrency,currency,money,guess,gameIn,manualIn,plainNumbers,CURRENCIES,flag,mostBudget} from "../lib/currency.ts";
import {parseStorePrice,parseIndexPrice} from "../lib/steam-store.ts";
import {parseHistory,validatePoints} from "../lib/manual-history.ts";
import {parseGogProduct,searchGog} from "../lib/gog.ts";
import {calculate} from "../lib/scoring.ts";
import {suggestBaskets} from "../lib/spend.ts";
const store=(currency,final,initial)=>({7:{success:true,data:{price_overview:{currency,initial,final,discount_percent:50}}}});
assert.equal(currency(),"GBP");assert.equal(money(4.99),"£4.99");assert.equal(money(null),"—");
setCurrency("nonsense");assert.equal(currency(),"GBP");
setCurrency("PLN");assert.equal(money(39.99).replace(/\s/g," "),"39,99 zł");
assert.equal(parseStorePrice(store("PLN",3999,7999),7).quote.price,39.99);assert.equal(parseStorePrice(store("GBP",399,799),7).quote,null);
assert.equal(parseIndexPrice({appId:7,name:"x",price:{currency:"PLN",initialPrice:7999,finalPrice:3999}},7).quote.regular,79.99);
assert.equal(parseGogProduct({id:"1",title:"x",productType:"game",storeLink:"https://www.gog.com/en/game/x",price:{finalMoney:{amount:"39.99",currency:"PLN"},baseMoney:{amount:"79.99",currency:"PLN"}}}).price,39.99);
globalThis.fetch=async u=>{u=new URL(u);assert.equal(u.searchParams.get("currencyCode"),"PLN");assert.equal(u.searchParams.get("countryCode"),"PL");return new Response(JSON.stringify({products:[]}))};await searchGog("some game");
// Pasted the way a Polish page writes it, and other money left out.
const rows=parseHistory("09.07.2026 39,99 zł\n2026-06-25 1.234,56 zł\n2026-06-01 $4.99\n2026-05-01 19,99 PLN","2026-12-01").rows;assert.deepEqual(rows.map(r=>[r.date,r.price]),[["2026-05-01","19.99"],["2026-06-01",""],["2026-06-25","1234.56"],["2026-07-09","39.99"]]);
const log=parseHistory("09 Jul 2026, 19:17 Steam\n20%\n0%\n79,99 zł\n79,99 zł\n+16,00 zł\n25 Jun 2026, 18:40 Steam\n0%\n20%\n79,99 zł\n63,99 zł\n-16,00 zł","2026-12-01");assert(log.storeLog);assert.deepEqual(log.rows.map(r=>r.price),["63.99","79.99"]);
setCurrency("JPY");assert.equal(money(1980).normalize("NFKC"),"¥1,980");assert.equal(parseStorePrice(store("JPY",198000,798000),7).quote.price,1980);
assert.equal(validatePoints([{date:"2026-01-01",price:798000}],"2026-12-01")[0].price,798000);assert.equal(mostBudget(),200000);
const cheap={id:"a",title:"a",shop:"Steam",price:570,regular:1980,history:[],allTimeLow:null};const yen=calculate(cheap).values.affordability;setCurrency("GBP");const pound=calculate({...cheap,price:3,regular:10}).values.affordability;assert(Math.abs(yen-pound)<1);
setCurrency("VND");assert.equal(parseStorePrice(store("VND",59900000,149000000),7).quote.regular,1490000);
setCurrency("JPY");const day=new Date().toISOString().slice(0,10),hist=[1,2,3].map(n=>({date:new Date(Date.now()-n*864e5).toISOString().slice(0,10),price:2000}));assert(suggestBaskets([{...cheap,history:hist,available:true}],5000).length>0,day);
// Changing it and back loses nothing, and never mixes the two.
const game={id:"g",title:"Lamp",kind:"game",appId:7,shop:"Steam",price:5,regular:10,history:[{date:"2026-01-01",price:5}],allTimeLow:4,steamPackageId:9,packageCheckedAt:"x",customImage:"i",gog:{id:"1",title:"Lamp",type:"game",price:6,regular:12,url:"u",checkedAt:"c"},gogCheckedAt:"c"};
const euro=gameIn(game,"EUR");assert.deepEqual([euro.price,euro.regular,euro.history,euro.allTimeLow,euro.currency,euro.gog.price,euro.gog.id,euro.appId,euro.customImage,euro.gogCheckedAt],[null,null,[],null,"EUR",null,"1",7,"i",undefined]);
const later=gameIn({...euro,price:7,history:[{date:"2026-02-01",price:7}],gog:{...euro.gog,price:8}},"GBP");for(const k of ["price","regular","history","allTimeLow","title"])assert.deepEqual(later[k],game[k]);assert.equal(later.gog.price,6);
const again=gameIn(later,"EUR");assert.equal(again.price,7);assert.equal(again.gog.price,8);assert.deepEqual(Object.keys(again.otherCurrencies),["GBP"]);
const bundle={steam:{appId:7,records:[{date:"2026-01-01",price:5}],daily:[],importedAt:"x"}},other=manualIn(bundle,"USD");assert.equal(other.steam,undefined);assert.deepEqual(manualIn(other,"GBP").steam,bundle.steam);
assert.equal(guess(["pl-PL","pl"],"Europe/Warsaw"),"PLN");assert.equal(guess(["en-US"],"Europe/Warsaw"),"PLN");assert.equal(guess(["en-GB"],"Europe/London"),"GBP");assert.equal(guess(["de-DE"],"Europe/Berlin"),"EUR");assert.equal(guess(["en-US"],"America/New_York"),"USD");assert.equal(guess(["en-AU"],"Australia/Sydney"),"AUD");
for(const c of Object.keys(CURRENCIES)){setCurrency(c);assert(money(1234).length>3);assert(flag().length===4);assert(plainNumbers("x 5"))}
console.log("Currency tests passed.");
