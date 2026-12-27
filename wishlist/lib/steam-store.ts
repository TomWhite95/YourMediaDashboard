import type {Game,Point} from "./scoring.ts";
import {currency,region,MOST_HUNDREDTHS} from "./currency.ts";
export type Quote={price:number;regular:number;title?:string;type?:string;image?:string;changedAt?:string};
export type PriceCheck={quote:Quote|null;issue?:string;unpriced?:boolean;throttled?:boolean;meta?:Pick<Quote,"title"|"type"|"image">};
export type PriceAudit={checkedAt:string;store:Quote|null;index:Quote|null;status:"match"|"different"|"store-only"|"index-fallback"|"cached"|"unavailable";storeIssue?:string;indexIssue?:string;storeUnpriced?:boolean;historyIssue?:string};
const pence=(n:unknown):n is number=>typeof n==="number"&&Number.isSafeInteger(n)&&n>=0&&n<=MOST_HUNDREDTHS();
const clean=(v:unknown)=>typeof v==="string"&&v.trim()?v.trim().slice(0,240):undefined;
function image(v:unknown){try{const u=new URL(String(v));return u.protocol==="https:"&&(/(^|\.)steamstatic\.com$/.test(u.hostname)||/(^|\.)steamcontent\.com$/.test(u.hostname))?u.href:undefined}catch{return undefined}}
export function parseStorePrice(payload:any,id:number,full=false):PriceCheck{
 const row=payload?.[String(id)],d=row?.data;
 if(row?.success!==true||!d||typeof d!=="object"||(d.steam_appid!==undefined&&d.steam_appid!==id))return {quote:null,issue:"Steam did not confirm this app."};
 const meta={title:clean(d.name),type:clean(d.type),image:image(d.header_image)};
 const p=d.price_overview;
 if(p?.currency===currency()&&pence(p.initial)&&pence(p.final)&&p.initial>=p.final&&p.initial>0&&(p.final>0||p.discount_percent===100))return {quote:{price:p.final/100,regular:p.initial/100,...meta},meta};
 if(full&&!p&&d.steam_appid===id&&d.is_free===true)return {quote:{price:0,regular:0,...meta},meta};
 if(p)return {quote:null,issue:"Steam did not return valid "+currency()+" pricing.",meta};
 return {quote:null,issue:full?"No standalone price in your region; check the purchase package if applicable.":"No price in the batch response.",unpriced:full,meta};
}
export function parseIndexPrice(row:any,id:number):PriceCheck{
 if(!row||row.appId!==id)return {quote:null,issue:"No matching Steam Index entry."};
 const p=row.price,meta={title:clean(row.name),type:clean(row.type),image:image(row.headerImage)};
 if(p?.currency===currency()&&pence(p.initialPrice)&&pence(p.finalPrice)&&p.initialPrice>=p.finalPrice&&(p.initialPrice>0||row.isFree===true))return {quote:{price:p.finalPrice/100,regular:p.initialPrice/100,...meta,changedAt:clean(p.changedAt)},meta};
 return {quote:null,issue:"Steam Index did not return valid "+currency()+" pricing.",meta};
}
// Best-effort, isolate-local backoff; the caller also carries backoff across
// the batches of a refresh. No retry loop on a 403, 429, timeout or outage.
let blockedUntil=0;
export const steamStoreCoolingDown=()=>Date.now()<blockedUntil;
export const noteStoreThrottle=()=>{blockedUntil=Date.now()+300000};
const backoff=()=>({quote:null,issue:"Steam storefront throttled or denied requests; cooling down.",throttled:true} as PriceCheck);
async function fetchPayload(ids:number[],full:boolean):Promise<{payload?:any;failure?:PriceCheck;unsupported?:boolean}>{
 if(steamStoreCoolingDown())return {failure:backoff()};
 const url=new URL("https://store.steampowered.com/api/appdetails");
 url.searchParams.set("appids",ids.join(","));url.searchParams.set("cc",region().cc);url.searchParams.set("l","en");
 if(!full)url.searchParams.set("filters","price_overview");
 try{
  const r=await fetch(url,{headers:{Accept:"application/json"},credentials:"omit",cache:"no-store",signal:AbortSignal.timeout(8000)});
  if(r.status===429||r.status===403){noteStoreThrottle();return {failure:backoff()}}
  if(r.status===400&&!full)return {unsupported:true};
  if(!r.ok)return {failure:{quote:null,issue:"Steam storefront returned HTTP "+r.status+"."}};
  return {payload:await r.json()};
 }catch{return {failure:{quote:null,issue:"Steam storefront unavailable or timed out."}}}
}
export async function fetchStoreApp(id:number):Promise<PriceCheck>{
 const r=await fetchPayload([id],true);return r.failure??parseStorePrice(r.payload,id,true);
}
export async function fetchStorePrices(ids:number[],skip=false):Promise<Map<number,PriceCheck>>{
 const out=new Map<number,PriceCheck>();if(!ids.length)return out;
 if(skip){for(const id of ids)out.set(id,backoff());return out}
 const r=await fetchPayload(ids,false);
 if(r.failure){for(const id of ids)out.set(id,r.failure);return out}
 // Batch price_overview cannot distinguish free-to-play from missing prices.
 // One full exact-app request for each ambiguous row, sequential, stop if blocked.
 let failed:PriceCheck|undefined;
 for(const id of ids){
  let check=parseStorePrice(r.payload,id);
  if(!check.quote){check=failed??await fetchStoreApp(id);if(check.throttled||check.issue?.includes("timed out")||check.issue?.includes("HTTP"))failed=check;}
  out.set(id,check);
 }
 return out;
}
export const storePriceLabel=(g:Game)=>g.steamPriceAudit?.status==="different"?"Steam store · price differs":g.steamPriceAudit?.status==="index-fallback"?"Index fallback":g.steamPriceAudit?.status==="cached"?"Cached price":g.steamPriceAudit?.status==="unavailable"?"Unavailable":g.steamPriceAudit?"Steam store":g.appId?"Not yet compared":"";
export const staleSteamOffer=(g:Game)=>!!(g.steamPackageId&&g.priceNote||g.steamPriceAudit?.status==="cached"||g.steamPriceAudit?.status==="unavailable"||g.steamPriceAudit?.storeUnpriced);
export function reconcileAppPrice(g:Game,store:PriceCheck,index:PriceCheck,checkedAt=new Date().toISOString()):Game{
 const a=store.quote,b=index.quote,selected=store.unpriced?null:a??b;
 const status:PriceAudit["status"]=a?b?(a.price===b.price&&a.regular===b.regular?"match":"different"):"store-only":store.unpriced?"unavailable":b?"index-fallback":g.price!==null?"cached":"unavailable";
 const audit:PriceAudit={checkedAt,store:a,index:b,status,storeIssue:store.issue,indexIssue:index.issue,storeUnpriced:store.unpriced};
 const sm=store.meta??a,im=index.meta??b;
 const meta={title:sm?.title??im?.title,type:sm?.type??im?.type,image:sm?.image??im?.image};
 const type=(meta?.type??g.providerType??"unknown").toLowerCase();
 const updated:Game={...g,shop:"Steam",title:meta?.title??g.title,kind:type==="dlc"?"dlc":g.kind??"game",providerType:type,image:meta?.image??g.image,steamPriceAudit:audit,url:"https://store.steampowered.com/app/"+g.appId,mappingStatus:meta?.title||selected?"verified":g.mappingStatus};
 if(selected){
  Object.assign(updated,{price:selected.price,regular:selected.regular,available:!store.unpriced,updated:checkedAt,steamPriceProvider:a?"store":"index",priceNote:a?undefined:store.unpriced?"Steam reports no standalone price. Index quote shown for reference; check the exact purchase package.":"Steam storefront unavailable; using the current Steam Index quote."});
  if(a){
   const observations=new Map((g.steamAppObservations??[]).map(p=>[p.date,p.price]));
   observations.set(checkedAt.slice(0,10),a.price);
   const points:Point[]=[...observations].map(([date,price])=>({date,price})).sort((x,y)=>x.date.localeCompare(y.date)).slice(-2500);
   updated.steamAppObservations=points;
  }
 }else if(store.unpriced){updated.available=false;updated.price=null;updated.regular=null;updated.priceNote="Steam reports no standalone price. Check the exact purchase package; the Index quote is shown only for reference.";}else{updated.available=false;updated.priceNote=g.price!==null?"Neither source confirmed a current price; last recorded price retained.":"Neither source confirmed a current price in your region."}
 return updated;
}
