import assert from "node:assert/strict";
import {parseHistory,parseDate,validatePoints,importHistory,mergeManual} from "../lib/manual-history.ts";
import {chooseScore,allowedDrop} from "../lib/store-choice.ts";
import {calculate} from "../lib/scoring.ts";
import {bestPrice,gogDue} from "../lib/gog.ts";
const sample=`30 Jul 2026, 18:03 eTail.Market
 8 days
20%
10%
£39.99
£35.98
+£4.00
16 Jul 2026, 17:00 eTail.Market
 14 days
10%
20%
£39.99
£31.98
-£4.00
09 Jul 2026, 19:17 Steam
 2 months
20%
0%
£39.99
£39.99
+£8.00
09 Jul 2026, 18:23 eTail.Market
 7 hours
28%
21%
£39.99
£31.55
+£2.77
25 Jun 2026, 18:40 Steam
 14 days
0%
20%
£39.99
£31.99
-£8.00
25 Jun 2026, 13:01 eTail.Market
 5 hours
10%
20%
£39.99
£31.98
-£4.00
26 Mar 2026, 18:24 Steam
 2 months
20%
0%
£39.99
£39.99
+£8.00
19 Mar 2026, 17:30 Steam
 7 days
0%
20%
£39.99
£31.99
-£8.00
05 Jan 2026, 12:56 Noctre
21%
0%
£49.99
£49.99
+£10.50
09 Jan 2025, 16:18 Steam
 7 months
0%
£39.99
£39.99
`;
const asOf="2026-12-25",r=parseHistory(sample,asOf);
assert.equal(r.ignoredRetailers,5);
assert.equal(r.rows.length,5);
assert.deepEqual(r.rows.map(x=>x.price),["39.99","31.99","39.99","31.99","39.99"]);
assert.equal(r.through,"2026-07-30");
assert(r.rows.every(x=>x.store==="Steam"));
const mix=parseHistory(sample+"\n01 Jun 2026, 17:30 GOG\n20%\n40%\n£39.99\n£23.99\n-£8.00",asOf);
assert.equal(mix.rows.find(x=>x.store==="GOG").price,"23.99");
assert.equal(parseHistory("2025-01-01 £9.99\n02/02/2025 £5.99\nMar 5, 2025 £3.99",asOf).rows.length,3);
assert.equal(parseDate("31/02/2026",asOf),null);
assert.equal(parseHistory("2026-01-01 USD 2.99",asOf).rows[0].price,"");
assert.equal(parseHistory("2026-01-01 £29.99 £4.99",asOf).rows[0].price,"");
assert.throws(()=>validatePoints([{date:"2026-01-01",price:5},{date:"2026-01-01",price:6}],asOf));
const points=validatePoints(r.rows.map(x=>({date:x.date,price:Number(x.price)})),asOf);
const hist=importHistory(undefined,1,points,"changes",r.through,asOf);
assert.equal(hist.daily.at(-1).price,39.99);
assert.equal(hist.daily.at(-1).date,"2026-07-30");
const observations=importHistory(undefined,1,points,"observations",undefined,asOf);
assert.equal(observations.daily.length,0);
const game={id:"a",title:"Example",appId:1,shop:"Steam",history:[{date:"2026-07-09",price:40}],price:4,regular:40,allTimeLow:4,gog:{id:"x",title:"Example",type:"game",price:10,regular:40,url:"https://gog.com",checkedAt:asOf}};
const merged=mergeManual(game,{steam:hist},asOf);
assert.equal(merged.history.find(x=>x.date==="2026-07-09").price,40);
assert.equal(mergeManual(game,{steam:observations},asOf).history.length,1);
const gogOnly={...game,preferredStore:"gog"};
assert.equal(bestPrice(gogOnly),10);
assert.equal(allowedDrop(gogOnly),75);
assert.equal(chooseScore(gogOnly).store,"GOG");
assert.equal(chooseScore(gogOnly).result.score,null);
assert.equal(gogDue({...gogOnly,preferredStore:"steam"}),false);
const mergedGog=mergeManual(game,{gog:{...importHistory(undefined,1,[{date:"2025-06-01",price:10},{date:"2026-01-01",price:20}],"changes",asOf,asOf),gogId:"x"}},asOf);
assert.deepEqual(calculate(mergedGog),calculate(game)); // GOG does not influence Steam
assert.equal(chooseScore({...mergedGog,preferredStore:"gog"}).store,"GOG");
console.log("Pasted retailer blocks, signed deltas, date/price formats, store-specific backfill and GOG-only scoring passed.");

// Gaps remain unobserved; prices before six calendar months do not influence scoring.
const providerDays=[];
for(let t=Date.parse("2026-09-15");t<=Date.parse(asOf);t+=86400000)providerDays.push({date:new Date(t).toISOString().slice(0,10),price:39.99});
const splitHistory=mergeManual({...game,history:providerDays,price:31.99,regular:39.99,allTimeLow:31.99},{steam:hist},asOf);
const full=calculate(splitHistory,undefined,undefined,asOf);
assert(full.observedDays>100);
assert.equal(full.cutoff,"2026-06-25");
assert.equal(full.floor,31.99);
assert.equal(splitHistory.history.some(p=>p.date==="2026-08-10"),false);
assert(!Object.hasOwn(full,"provisional"));
assert.equal(parseHistory("2026-07-01 £4.99",asOf,"GOG").rows[0].store,"GOG");
console.log("Six-month paid window, gap exclusion and GOG default import passed.");
