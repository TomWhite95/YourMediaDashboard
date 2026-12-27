import type {Game,Point} from "./scoring";
import {currency,money,mark,foreign,plainNumbers,MOST_HUNDREDTHS} from "./currency.ts";
import {ANCIENT_GODS,packageIdForGame} from "./steam-packages.ts";
export type StoreName="Steam"|"GOG";
export type ImportRow={store:StoreName;date:string;price:string;source:string;issue?:string};
export type ManualHistory={appId:number|null;records:Point[];daily:Point[];importedAt:string};
export type ManualBundle={currency?:string;otherCurrencies?:Record<string,unknown>;steam?:ManualHistory;steamPackages?:Record<string,ManualHistory|null>;gog?:ManualHistory & {gogId?:string}};
export type ParseResult={rows:ImportRow[];warnings:string[];storeLog?:boolean;through?:string;ignoredRetailers?:number};
const day=86400000,MOST=()=>MOST_HUNDREDTHS()/1000;  // 10,000 pounds, or as much in another currency
const months=["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"];
const monthWord="(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)";
const datePattern=String.raw`\b(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+${monthWord}[,.]?\s+\d{2,4}|${monthWord}\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*|\s+)\d{2,4})\b`;
const dates=()=>new RegExp(datePattern,"gi");
export const today=()=>new Date().toISOString().slice(0,10);
const dateOnly=(t:number)=>new Date(t).toISOString().slice(0,10);
export function parseDate(value:string,max=today()):string|null{
 const t=value.trim().replace(/(\d)(st|nd|rd|th)\b/gi,"$1").replace(/,/g,"").replace(/\s+/g," ");
 let y=0,m=0,d=0;
 let a=t.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$/);
 if(a){y=+a[1];m=+a[2];d=+a[3]}
 else if(a=t.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$/)){d=+a[1];m=+a[2];y=+a[3];if(m>12&&d<=12){[d,m]=[m,d]}}
 else if(a=t.match(/^(\d{1,2})\s+([a-z]+)\.?\s+(\d{2,4})$/i)){d=+a[1];m=months.indexOf(a[2].slice(0,3).toLowerCase())+1;y=+a[3]}
 else if(a=t.match(/^([a-z]+)\s+(\d{1,2})\s+(\d{2,4})$/i)){m=months.indexOf(a[1].slice(0,3).toLowerCase())+1;d=+a[2];y=+a[3]}
 else return null;
 if(y<100)y+=2000;
 if(y<2003||y>2100||m<1||m>12||d<1||d>31)return null;
 const dt=new Date(Date.UTC(y,m-1,d));if(dt.getUTCFullYear()!==y||dt.getUTCMonth()!==m-1||dt.getUTCDate()!==d)return null;
 const iso=dateOnly(dt.getTime());return iso<=max?iso:null;
}
const priceMatches=(raw:string,allowInteger=false):number[]=>{
 // Remove date fragments, times, percentages, and amounts in another currency before extracting prices.
 let s=raw.replace(dates()," ").replace(/\b\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?\b/gi," ").replace(/[-+−]?\d+(?:\.\d+)?\s*%/g," ");
 const others=foreign(),hadForeign=others.test(s);s=s.replace(foreign()," ");
 const explicit=[...s.matchAll(new RegExp(`${mark()}\\s*(\\d{1,9}(?:,\\d{3})*(?:\\.\\d{1,2})?)|(?<![\\d.])(\\d{1,9}(?:,\\d{3})*(?:\\.\\d{1,2})?)\\s*${mark()}`,"gi"))].map(m=>Number((m[1]??m[2]).replace(/,/g,"")));
 if(explicit.length)return explicit.filter(p=>p>=0&&p<=MOST());
 if(hadForeign)return [];
 if(/^\s*(?:free|free to play)\s*$/i.test(s)||/\b(?:price|cost|final)\s*[:=]\s*free\b/i.test(s))return[0];
 s=s.replace(/\b(?:appid|app id|id)\s*[:=]?\s*\d+\b/gi," ");
 const decimals=[...s.matchAll(/(?<![\d.,A-Za-z])\d{1,5}(?:,\d{3})*\.\d{1,2}(?![\d.A-Za-z])/g)].map(m=>Number(m[0].replace(/,/g,"")));
 if(decimals.length)return decimals.filter(p=>p<=MOST());
 if(allowInteger){const plain=s.replace(/["'|,;:\t–—-]/g," ").trim();if(/^\d{1,3}$/.test(plain))return[+plain]}
 return [];
};
function choosePrice(raw:string,allowInteger=false):{price:string;issue?:string}{
 const prices=[...new Set(priceMatches(raw,allowInteger))];
 if(prices.length===1)return{price:prices[0].toFixed(2)};
 if(prices.length>1){
  const label=raw.match(/\b(?:final|sale|discounted|current|actual)\s*(?:price|cost)?\s*[:=]\s*(?:[^\d\s]{1,5}\s*)?(\d+(?:\.\d{1,2})?)/i);
  if(label&&prices.includes(+label[1]))return{price:(+label[1]).toFixed(2)};
  const ds=[...raw.matchAll(/[-−]?(\d{1,3}(?:\.\d+)?)\s*%/g)].map(m=>+m[1]).filter(d=>d>0&&d<=100);
  if(prices.length===2&&ds.length===1){const low=Math.min(...prices),high=Math.max(...prices);if(high>0&&Math.abs((1-low/high)*100-ds[0])<=1)return{price:low.toFixed(2)}}
  return{price:"",issue:"Multiple possible prices: "+prices.map(p=>money(p)).join(", ")+". Enter the actual price."}
 }
 return{price:"",issue:"No clear "+currency()+" price. Enter the actual price or remove the row."};
}
function splitCsv(line:string,delimiter:string){const out:string[]=[];let q=false,cell="";for(let i=0;i<line.length;i++){const c=line[i];if(c==='"'){if(q&&line[i+1]==='"'){cell+='"';i++}else q=!q}else if(c===delimiter&&!q){out.push(cell.trim());cell=""}else cell+=c}out.push(cell.trim());return out}
function headerMap(line:string){
 for(const sep of ["\t",";",",","|"]){
  const fields=splitCsv(line,sep).map(x=>x.toLowerCase().replace(/[_-]/g," ").trim());
  const di=fields.findIndex(f=>/^(date|time|timestamp|date time|change date|start date)$/.test(f));
  const priority=fields.findIndex(f=>/^(?:final|sale|discounted|current|actual|new) (?:price|cost)(?:\s*\([a-z]{3}\))?$/.test(f));
  const pi=priority>=0?priority:fields.findIndex(f=>/^(?:price|cost|gbp|price \([a-z]{3}\)|price [a-z]{3})$/.test(f));
  const si=fields.findIndex(f=>/^(store|shop|retailer|seller)$/.test(f));
  if(di>=0&&pi>=0&&pi!==di)return{sep,di,pi,si};
 }
 return null;
}
export function parseHistory(text:string,max=today(),defaultStore:StoreName="Steam"):ParseResult{
 const rows:ImportRow[]=[],warnings:string[]=[];
 const lines=text.replace(/\r\n?/g,"\n").replace(/[\u00a0\u202f]/g," ").replace(/\u200b/g,"").split("\n").map(plainNumbers);
 const own=mark(),first=new RegExp(`^\\s*(?:${own}\\s*\\d|\\d[.,]\\d|price[:=])`,"i"),delta=new RegExp(`[+−-]\\s*(?:${own}\\s*\\d[\\d,.]*|\\d[\\d,.]*\\s*${own})`,"gi"),stands=new RegExp(`${own}\\s*(\\d{1,9}(?:,\\d{3})*(?:\\.\\d{1,2})?)|(?<![\\d.])(\\d{1,9}(?:,\\d{3})*(?:\\.\\d{1,2})?)\\s*${own}`,"gi"),lone=new RegExp(`^\\s*(?:${own}\\s*\\d+(?:\\.\\d{1,2})?|\\d+(?:\\.\\d{1,2})?\\s*${own})\\s*$`,"i");
 // ITAD-style multi-line price-change table: each event begins with a full
 // date, time and retailer. The last unsigned pound figure is the final price;
 // signed pound figures are deltas, not prices. Filter the retailer *first*.
 const heads:{line:number;date:string;time:string;store:string}[]=[];
 for(let i=0;i<lines.length;i++){
  const line=lines[i].trim(),m=[...line.matchAll(dates())][0];if(!m)continue;
  const trailing=line.slice(m.index!+m[0].length);
  const h=trailing.match(/^,?\s*(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$/);
  if(h&&!first.test(h[2]))heads.push({line:i,date:m[0],time:h[1],store:h[2].trim()});
 }
 const shops=(name:string):StoreName|null=>/^steam$/i.test(name.trim())?"Steam":/^gog(?:\.com)?$/i.test(name.trim())?"GOG":null;
 if(heads.length&&heads.some(h=>shops(h.store)!==null)){
  const byDay=new Map<string,{row:ImportRow;time:string}>();let ignoredRetailers=0,through="";
  for(let i=0;i<heads.length;i++){
   const h=heads[i],d=parseDate(h.date,max);if(d&&d>through)through=d;
   const store=shops(h.store);if(!store){ignoredRetailers++;continue}
   const chunk=lines.slice(h.line+1,heads[i+1]?.line??lines.length);
   const money:number[]=[];
   for(const ln of chunk){
    // Exclude +£4, -£8, and foreign currencies. A standalone base/final
    // price (or two unsigned prices in one table row) is accepted.
    const cleaned=ln.replace(delta," ");
    for(const m of cleaned.matchAll(stands)){const v=Number((m[1]??m[2]).replace(/,/g,""));if(Number.isFinite(v)&&v>=0&&v<=MOST())money.push(v)}
   }
   const row:ImportRow={store,date:d??"",price:money.length===1||money.length===2?money.at(-1)!.toFixed(2):"",source:(lines[h.line]+" | "+chunk.join(" ")).slice(0,350),issue:!d?"Invalid or future date.":money.length===0?"No actual "+currency()+" price found.":money.length>2?"Multiple unsigned prices: verify the actual selling price.":undefined};
   // The latest event of a day is the closing price; never mix stores.
   const key=store+":"+d,old=byDay.get(key);
   const time=h.time.padStart(5,"0");if(!d){rows.push(row);continue}
   if(!old||time>=old.time)byDay.set(key,{row,time});
  }
  rows.push(...[...byDay.values()].map(v=>v.row));
  if(ignoredRetailers)warnings.push(`Ignored ${ignoredRetailers} change records from other retailers.`);
  if(rows.length>1200)warnings.push("Up to 1,200 rows per import are supported. Split longer logs.");
  return{rows:rows.sort((a,b)=>a.date.localeCompare(b.date)||a.store.localeCompare(b.store)).slice(0,1200),warnings,storeLog:true,through,ignoredRetailers};
 }
 // If the paste includes retailer-marked blocks but none are Steam/GOG, don't
 // fall back to treating third-party storefront prices as unlabeled Steam data.
 if(heads.length&&heads.every(h=>!shops(h.store))){return{rows:[],warnings:["No Steam or GOG records found. Other retailers were ignored."],storeLog:true,ignoredRetailers:heads.length}}

 const add=(date:string,raw:string,source:string,allowInteger=false)=>{
  if(rows.length>=1200)return;
  const d=parseDate(date,max);const p=choosePrice(raw,allowInteger);
  rows.push({store:defaultStore,date:d??"",price:p.price,source:source.slice(0,350),issue:!d?"Unrecognised, invalid or future date. Correct the date.":p.issue});
 };
 let header:ReturnType<typeof headerMap>=null;
 const used=new Set<number>();
 for(let i=0;i<lines.length;i++){
  if(used.has(i))continue;
  const line=lines[i].trim();if(!line)continue;
  const h=headerMap(line);if(h){header=h;continue}
  if(header){
   const f=splitCsv(line,header.sep);
   if(f.length>Math.max(header.di,header.pi)){
    const dt=f[header.di].match(dates())?.[0];
    if(dt){const st=header.si>=0?shops(f[header.si]??""):defaultStore;if(!st){warnings.push("Ignored other retailer: "+(f[header.si]??"unknown").slice(0,60));continue}add(dt,f[header.pi],line,true);if(rows.length)rows[rows.length-1].store=st;continue}
   }
  }
  const ds=[...line.matchAll(dates())];
  if(!ds.length)continue;
  for(let j=0;j<ds.length;j++){
   const m=ds[j],start=m.index!,end=start+m[0].length,next=ds[j+1]?.index??line.length;
   const before=j===0?line.slice(0,start):"",after=line.slice(end,next);
   let raw=before+" "+after,source=line;
   if(ds.length>1&&j===0&&/^\s*(?:to|[-–—])\s*$/i.test(after)){warnings.push("Date range needs an explicit price-change date: "+line.slice(0,160));break}
   // A pasted table may put the price on the next line. Only attach nearby non-date lines with a price.
   if(ds.length===1&&!priceMatches(raw,true).length){
    const following:string[]=[];
    for(let k=i+1;k<Math.min(i+5,lines.length);k++){
     const x=lines[k].trim();if([...x.matchAll(dates())].length||headerMap(x))break;if(!x)continue;
     if(priceMatches(x,true).length||/\b(?:price|discount|free)\b|%/i.test(x)){following.push(x);used.add(k)}else if(following.length)break;
    }
    if(following.length){raw+=" "+following.join(" ");source+=" | "+following.join(" | ")}
    else if(i>0&&!used.has(i-1)&&!lines[i-1].match(dates())&&priceMatches(lines[i-1],true).length===1&&lone.test(lines[i-1])){raw+=" "+lines[i-1];used.add(i-1);source=lines[i-1]+" | "+source}
   }
   add(m[0],raw,source,true);
  }
 }
 if(rows.length>=1200)warnings.push("Up to 1,200 rows per import are supported. Split longer logs.");
 if(!rows.length)warnings.push("No dated rows were recognised. Use a full date and a "+currency()+" price, or add rows manually.");
 // Exact duplicates are skipped. Different values on the same date remain editable.
 const seen=new Set<string>(),deduped=rows.filter(r=>{if(!r.date||!r.price)return true;const key=r.store+":"+r.date+":"+r.price;if(seen.has(key))return false;seen.add(key);return true});
 const counts=new Map<string,number>();deduped.forEach(r=>{if(r.date)counts.set(r.store+":"+r.date,(counts.get(r.store+":"+r.date)??0)+1)});
 deduped.forEach(r=>{if(r.date&&(counts.get(r.store+":"+r.date)??0)>1)r.issue=(r.issue?r.issue+" ":"")+"More than one row for this date; keep the correct closing price."});
 return{rows:deduped.sort((a,b)=>a.date.localeCompare(b.date)),warnings};
}
export function validatePoints(input:unknown,max=today()):Point[]{
 if(!Array.isArray(input)||!input.length||input.length>1200)throw new Error("Import between 1 and 1,200 dated prices.");
 const byDate=new Map<string,number>();
 for(const x of input){
  if(typeof x?.date!=="string"||parseDate(x.date,max)!==x.date||typeof x.price!=="number"||!Number.isFinite(x.price)||x.price<0||x.price>MOST()||Math.abs(x.price*100-Math.round(x.price*100))>.00001)throw new Error("Every row must have a valid past or current date and a "+currency()+" price with at most two decimals.");
  if(byDate.has(x.date)&&byDate.get(x.date)!==x.price)throw new Error("Two different prices share a date. Keep only the correct closing price.");
  byDate.set(x.date,x.price);
 }
 return [...byDate].map(([date,price])=>({date,price})).sort((a,b)=>a.date.localeCompare(b.date));
}
export function importHistory(old:ManualHistory|undefined,appId:number|null,points:Point[],mode:"observations"|"changes",through:string|undefined,asOf=today()):ManualHistory{
 const records=new Map((old?.appId===appId?old.records:[]).map(x=>[x.date,x.price]));
 const daily=new Map((old?.appId===appId?old.daily:[]).map(x=>[x.date,x.price]));
 for(const x of points){records.set(x.date,x.price);if(daily.has(x.date))daily.set(x.date,x.price)}
 if(mode==="changes"){
  const start=points[0].date,last=points.at(-1)!.date,end=through||last;
  if(parseDate(end,asOf)!==end||end<last)throw new Error("Coverage end date must be on or after the last change and no later than today.");
  const cutoff=Date.parse(asOf)-365*day;
  let idx=0;
  for(let t=Math.max(Date.parse(start),cutoff);t<=Date.parse(end);t+=day){
   while(idx+1<points.length&&Date.parse(points[idx+1].date)<=t)idx++;
   daily.set(dateOnly(t),points[idx].price);
  }
 }
 if(records.size>2500)throw new Error("Maximum 2,500 manually imported dates per game. Remove previous imports before adding more.");
 const cutoff=dateOnly(Date.parse(asOf)-365*day);
 return{appId,records:[...records].map(([date,price])=>({date,price})).sort((a,b)=>a.date.localeCompare(b.date)),daily:[...daily].filter(([date])=>date>=cutoff&&date<=asOf).map(([date,price])=>({date,price})).sort((a,b)=>a.date.localeCompare(b.date)),importedAt:new Date().toISOString()};
}
export function steamManualForGame(g:Game,bundle:ManualBundle|undefined):ManualHistory|undefined{
 if(!bundle)return undefined;
 const id=packageIdForGame(g);
 if(id){
  const key=String(id);
  if(bundle.steamPackages&&Object.hasOwn(bundle.steamPackages,key))return bundle.steamPackages[key]??undefined;
  // Preserve the original specifically authorised Doom exception imports.
  return id===ANCIENT_GODS.packageId&&bundle.steam?.appId===ANCIENT_GODS.appId?bundle.steam:undefined;
 }
 return g.appId&&bundle.steam?.appId===g.appId?bundle.steam:undefined;
}
// Freeze Doom's legacy package imports before source changes; never let a
// later app import become a silent fallback for a different package.
export function manualAfterSourceSwitch(old:Game|undefined,next:Game,bundle:ManualBundle|undefined,copy:boolean):ManualBundle|undefined{
 if(!old||!bundle)return bundle;
 const before=packageIdForGame(old),after=packageIdForGame(next);
 if(before===after)return bundle;
 let result=bundle;
 const set=(id:number,h:ManualHistory|null)=>{result={...result,steamPackages:{...result.steamPackages,[String(id)]:h}}};
 if(before===ANCIENT_GODS.packageId&&!Object.hasOwn(result.steamPackages??{},String(before))){
  const previous=steamManualForGame(old,bundle);set(before,previous?{...previous,appId:null}:null);
 }
 if(after&&!result.steamPackages?.[String(after)]){
  const previous=steamManualForGame(old,bundle);
  if(copy&&previous)set(after,{...previous,appId:null});
  else if(after===ANCIENT_GODS.packageId&&!Object.hasOwn(result.steamPackages??{},String(after)))set(after,null);
 }
 return result;
}
export function mergeManual(g:Game,bundle:ManualBundle|undefined,asOf=today()):Game{
 if(!bundle)return g;
 const manual=steamManualForGame(g,bundle),gog=bundle.gog&&(bundle.gog.gogId?bundle.gog.gogId===g.gog?.id:bundle.gog.appId===(g.appId??null))?bundle.gog:undefined;
 const enriched={...g,gogManualHistory:gog};
 if(!manual)return enriched;
 const snapshots=(packageIdForGame(g)?g.packageObservations:g.steamAppObservations)??[];
 const provider=new Map([...g.history,...snapshots].map(p=>[p.date,p.price])),cutoff=dateOnly(Date.parse(asOf)-365*day);
 const byDate=new Map(manual.daily.filter(p=>p.date>=cutoff&&p.date<=asOf).map(p=>[p.date,p.price]));for(const p of g.history)byDate.set(p.date,p.price);for(const p of snapshots)if(byDate.has(p.date))byDate.set(p.date,p.price);
 // Isolated manual observations can verify an older floor but never stand in for continuous daily price changes.
 const accepted=manual.records.filter(p=>!provider.has(p.date));
 const lows=[...accepted.map(p=>p.price),...g.history.map(p=>p.price),...(g.allTimeLow===null||g.allTimeLow===undefined?[]:[g.allTimeLow])].filter(p=>Number.isFinite(p)&&p>0);
 const history=[...byDate].map(([date,price])=>({date,price})).sort((a,b)=>a.date.localeCompare(b.date));
 return {...enriched,history,allTimeLow:lows.length?Math.min(...lows):null,manualHistory:manual,manualUsedDays:manual.daily.filter(p=>p.date>=cutoff&&p.date<=asOf&&!provider.has(p.date)).length,manualIgnored:manual.records.length-accepted.length};
}

// Independent GOG acquisition score, calculated only for a linked edition.
// A GOG-only imported history can never influence the Steam score.
export function gogHistoricalGame(g:Game,asOf=today()):Game|null{
 const manual=g.gogManualHistory,offer=g.gog;
 if(!manual||!offer||manual.gogId&&manual.gogId!==offer.id||!manual.gogId&&titleKey(offer.title)!==titleKey(g.title))return null;
 const cutoff=dateOnly(Date.parse(asOf)-365*day);
 return {...g,shop:"GOG",price:offer.price,regular:offer.regular,history:manual.daily.filter(p=>p.date>=cutoff&&p.date<=asOf),allTimeLow:manual.records.some(p=>p.price>0)?Math.min(...manual.records.filter(p=>p.price>0).map(p=>p.price)):null,allTimeLowDate:undefined,historyPartial:!manual.daily.length||Date.parse(asOf)-Date.parse(manual.daily.at(-1)!.date)>7*day,manualHistory:manual,coverageStart:manual.daily[0]?.date};
}
const titleKey=(s:string)=>s.replace(/[™®©]/g,"").normalize("NFKD").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
