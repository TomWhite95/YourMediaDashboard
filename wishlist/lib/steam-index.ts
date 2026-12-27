import {env} from "../server/env";
import {ANCIENT_GODS,knownSteamPackage,packageIdForGame,isAncientGodsSearch,fetchPackageQuote,refreshPackageGame} from "./steam-packages";
import {parseSteamAppId,poundsFromPence,validChanges,eventsToDaily,type Change} from "./history";
import type {Game} from "./scoring";
import {currency,gameIn,manualIn} from "./currency";
import {fetchStoreApp,parseIndexPrice,reconcileAppPrice,type PriceCheck} from "./steam-store";
import {mergeManual,type ManualBundle} from "./manual-history";
export const db=()=>{if(!env.DB)throw new Error("Database unavailable.");return env.DB};
export const encryptionReady=()=>Boolean(env.STEAM_INDEX_KEY_ENCRYPTION_SECRET);
const encoder=new TextEncoder(),decoder=new TextDecoder();
const bytes=(s:string)=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const b64=(s:Uint8Array)=>btoa(String.fromCharCode(...s));
async function cipherKey(){if(!env.STEAM_INDEX_KEY_ENCRYPTION_SECRET)throw new Error("Secure key storage is not configured.");return crypto.subtle.importKey("raw",bytes(env.STEAM_INDEX_KEY_ENCRYPTION_SECRET),{name:"AES-GCM"},false,["encrypt","decrypt"])}
export async function saveKey(owner:string,key:string){
 const iv=crypto.getRandomValues(new Uint8Array(12));const cipher=await crypto.subtle.encrypt({name:"AES-GCM",iv,additionalData:encoder.encode(owner)},await cipherKey(),encoder.encode(key));
 const encrypted=b64(iv)+"."+b64(new Uint8Array(cipher));
 await db().prepare("INSERT INTO steam_index_credentials (owner,encrypted_key,updated) VALUES (?,?,?) ON CONFLICT(owner) DO UPDATE SET encrypted_key=excluded.encrypted_key,updated=excluded.updated").bind(owner,encrypted,Date.now()).run();
}
export async function getKey(owner:string):Promise<string|null>{
 const row=await db().prepare("SELECT encrypted_key FROM steam_index_credentials WHERE owner=?").bind(owner).first<{encrypted_key:string}>();
 if(!row)return env.STEAM_INDEX_API_KEY||null;
 try{const [iv,cipher]=row.encrypted_key.split(".");const clear=await crypto.subtle.decrypt({name:"AES-GCM",iv:bytes(iv),additionalData:encoder.encode(owner)},await cipherKey(),bytes(cipher));return decoder.decode(clear)}catch{throw new Error("The stored key could not be decrypted. Replace it in Settings.")}
}
export async function hasKey(owner:string){return Boolean(env.STEAM_INDEX_API_KEY||await db().prepare("SELECT owner FROM steam_index_credentials WHERE owner=?").bind(owner).first())}
export class ProviderError extends Error{constructor(message:string,public status:number){super(message)}}
export async function request(path:string,key:string):Promise<any>{
 let r:Response;try{r=await fetch("https://public-api.steamidx.com/v1"+path,{headers:{Authorization:"Bearer "+key,Accept:"application/json"},cache:"no-store",signal:AbortSignal.timeout(8000)})}catch{throw new ProviderError("Steam Index could not be reached. Try again later.",502)}
 if(!r.ok)throw new ProviderError(r.status===429?"Steam Index rate limit reached; wait and retry.":r.status===401?"Steam Index rejected the API key. Generate or replace it in Settings.":r.status===403?"Steam Index denied API access. Check the key account.":r.status===404?"Steam Index has not indexed this app. Verify the App ID.":`Steam Index returned ${r.status}.`,r.status);
 const j:any=await r.json();if(!j||!Object.hasOwn(j,"data"))throw new ProviderError("Unexpected response from Steam Index.",502);return j;
}
const safeImage=(x:unknown)=>{if(typeof x!=="string")return undefined;try{const u=new URL(x);return u.protocol==="https:"&&(/(^|\.)steamstatic\.com$/.test(u.hostname)||/(^|\.)steamcontent\.com$/.test(u.hostname))?u.href:undefined}catch{return undefined}};
const safeUrl=(x:unknown,id:number)=>typeof x==="string"&&x===`https://steamidx.com/app/${id}`?x:`https://steamidx.com/app/${id}`;
export type Candidate={appId:number;title:string;type:string;year?:number|string;price:number|null;image?:string};
function candidate(x:any):Candidate|null{
 const id=parseSteamAppId(x.appId);if(!id||typeof x.name!=="string")return null;
 return{appId:id,title:x.name,type:typeof x.type==="string"?x.type:"unknown",year:x.releaseYear??x.releaseDate?.slice(0,4),price:x.price?.currency===currency()?poundsFromPence(x.price.finalPrice):null,image:safeImage(x.headerImage)};
}
export async function search(query:string,key:string|null):Promise<Candidate[]>{
 const id=parseSteamAppId(query);
 if(knownSteamPackage(id)||!id&&isAncientGodsSearch(query)){
  const quote=await fetchPackageQuote().catch(()=>null);
  return [{appId:ANCIENT_GODS.appId,title:ANCIENT_GODS.title,type:"dlc",year:2020,price:quote?.price??null,image:quote?.image}];
 }
 if(id){const direct=await fetchStoreApp(id);if(direct.meta?.title)return [{appId:id,title:direct.meta.title,type:direct.meta.type??"unknown",price:direct.quote?.price??null,image:direct.meta.image}];if(!key)return [];const j=await request(`/apps/${id}`,key);const c=candidate(j.data);return c?[c]:[]}
 if(!key)throw new Error("Connect Steam Index to search by title, or enter the exact Steam App ID.");
 const j=await request("/search?"+new URLSearchParams({q:query,currency:currency(),limit:"25"}),key);
 if(!Array.isArray(j.data))throw new ProviderError("Unexpected catalogue result.",502);
 return j.data.map(candidate).filter(Boolean).filter((x:Candidate)=>["game","dlc","unknown"].includes(x.type.toLowerCase()));
}
export async function pullHistory(id:number,key:string):Promise<{history:Game["history"];allTimeLow:number|null;allTimeLowDate?:string;coverageStart?:string;historyPartial:boolean;historyLastEventDate?:string}>{
 let cursor:string|null=null,all:Change[]=[],low:number|null=null,lowAt:string|undefined;let pages=0;
 const asOf=new Date().toISOString();
 do{
  const params=new URLSearchParams({currency:currency(),limit:"100"});if(cursor)params.set("cursor",cursor);
  const r=await request(`/apps/${id}/prices/history?`+params,key);if(r.data?.currency!==currency()||r.data?.appId!==id||!Array.isArray(r.data.changes))throw new ProviderError("Steam Index did not return "+currency()+" price history for this app.",502);
  all.push(...validChanges(r.data.changes));const floor=poundsFromPence(r.data.lowest?.finalPrice);if(floor!==null&&floor>0&&(low===null||floor<=low)){low=floor;const at=r.data.lowest?.at;if(typeof at==="string"&&Number.isFinite(Date.parse(at)))lowAt=at.slice(0,10)}
  cursor=typeof r.meta?.nextCursor==="string"&&r.meta.nextCursor? r.meta.nextCursor:null;pages++;
 }while(cursor&&pages<8&&(!all.length||Math.min(...all.map(c=>Date.parse(c.at)))>Date.now()-366*86400000));
 const events=validChanges(all);
 const history=eventsToDaily(events,asOf);
 const paidEvents=events.filter(e=>e.finalPrice>0);for(const e of paidEvents){const p=e.finalPrice/100;if(low===null||p<low){low=p;lowAt=e.at.slice(0,10)}}
 const allTimeLowDate=paidEvents.filter(e=>e.finalPrice/100===low).at(-1)?.at?.slice(0,10)??lowAt;
 const coverageStart=events[0]?.at;
 const historyPartial=Boolean(cursor&&(!coverageStart||Date.parse(coverageStart)>Date.now()-365*86400000));
 return{history,allTimeLow:low,allTimeLowDate,coverageStart,historyPartial,historyLastEventDate:events.at(-1)?.at.slice(0,10)};
}
export async function refreshGame(g:Game,key:string|null,opts:{forceHistory?:boolean;detail?:boolean;storeCheck?:PriceCheck;indexCheck?:PriceCheck}={}):Promise<Game>{
 if(packageIdForGame(g))return refreshPackageGame(g);
 const id=g.appId;if(!id)return g;
 const [store,index]=await Promise.all([
  opts.storeCheck??fetchStoreApp(id),
  opts.indexCheck??(key?request("/apps?"+new URLSearchParams({ids:String(id),currency:currency()}),key).then(r=>parseIndexPrice(Array.isArray(r.data)?r.data.find((row:any)=>row.appId===id):null,id)).catch(e=>({quote:null,issue:e instanceof Error?e.message:"Steam Index unavailable."} as PriceCheck)):Promise.resolve({quote:null,issue:"Steam Index not connected."} as PriceCheck))
 ]);
 const updated=reconcileAppPrice(g,store,index),audit=updated.steamPriceAudit!;
 const changedAt=index.quote?.changedAt;
 const needHistory=opts.forceHistory||!g.lastHistorySync||!g.history.length||changedAt!==g.changedAt||Date.now()-Date.parse(g.lastHistorySync)>7*86400000;
 // The current verified price is independent of historical provider availability.
 // Never overwrite a live quote merely because history is unavailable.
 if(key&&needHistory&&(index.quote||opts.forceHistory)){
  try{
   const fresh=await pullHistory(id,key);
   if(!fresh.history.length&&g.history.length)throw new Error("No new history returned; existing records retained.");
   const previousLow=[g.allTimeLow,...g.history.map(p=>p.price),...(g.steamAppObservations??[]).map(p=>p.price)].filter((p):p is number=>typeof p==="number"&&p>0);
   const oldLow=previousLow.length?Math.min(...previousLow):null;
   if(oldLow!==null&&(fresh.allTimeLow===null||oldLow<fresh.allTimeLow)){fresh.allTimeLow=oldLow;fresh.allTimeLowDate=[...g.history,...(g.steamAppObservations??[])].filter(p=>p.price===oldLow).at(-1)?.date??g.allTimeLowDate}
   // A provider can expand its last change through today even when Steam
   // has already changed. Do not treat that extrapolation as observed days.
   if(store.quote&&fresh.history.at(-1)?.price!==store.quote.price&&fresh.historyLastEventDate){
    const lastVerified=g.steamPriceAudit?.status==="match"?g.steamPriceAudit.checkedAt.slice(0,10):"";
    const cutoff=[fresh.historyLastEventDate,lastVerified].sort().at(-1)!;
    fresh.history=fresh.history.filter(p=>p.date<=cutoff);
    audit.historyIssue="Steam Index's latest history differs from the live quote; unconfirmed trailing days are omitted.";
   }
   Object.assign(updated,fresh);updated.lastHistorySync=new Date().toISOString();updated.changedAt=changedAt;
  }catch(e){audit.historyIssue=e instanceof Error?e.message:"Historical refresh failed; saved records retained."}
 }
 // Even if the provider's history was not refreshed, never allow today's
 // indexed price to beat the verified storefront quote in the score.
 if(store.quote&&updated.history.some(p=>p.date===audit.checkedAt.slice(0,10))){
  updated.history=updated.history.map(p=>p.date===audit.checkedAt.slice(0,10)?{...p,price:store.quote!.price}:p);
 }
 return updated;
}
export async function getManual(owner:string,id:string):Promise<ManualBundle|undefined>{const r=await db().prepare("SELECT payload FROM manual_history WHERE owner=? AND id=?").bind(owner,id).first<{payload:string}>();return r?JSON.parse(r.payload):undefined}
export async function withManual(owner:string,g:Game):Promise<Game>{return mergeManual(g,await getManual(owner,g.id))}
export async function getGames(owner:string):Promise<Game[]>{
 const rows=await db().prepare("SELECT g.payload,m.payload AS manual FROM tracked_games g LEFT JOIN manual_history m ON m.owner=g.owner AND m.id=g.id WHERE g.owner=? ORDER BY g.updated DESC").bind(owner).all<{payload:string;manual:string|null}>();
 return rows.results.map(r=>mergeManual(JSON.parse(r.payload),r.manual?JSON.parse(r.manual):undefined));
}
export async function storeGame(owner:string,g:Game){
 // A refresh that was under way while the currency changed must not write the old one's prices over the new.
 if(g.currency&&g.currency!==currency())throw new Error("The currency changed meanwhile. Refresh again.");
 g={...g,currency:currency()};
 const packageId=packageIdForGame(g);
 if(packageId){const dup=await db().prepare("SELECT id FROM tracked_games WHERE owner=? AND id!=? AND json_extract(payload,'$.steamPackageId')=?").bind(owner,g.id,packageId).first();if(dup)throw new Error("That Steam package is already on your wishlist.")}

 if(g.appId){const dup=await db().prepare("SELECT id FROM tracked_games WHERE owner=? AND app_id=? AND id!=?").bind(owner,g.appId,g.id).first();if(dup)throw new Error("That Steam app is already on your wishlist.")}
 await db().prepare("INSERT INTO tracked_games (owner,id,app_id,payload,updated) VALUES (?,?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET app_id=excluded.app_id,payload=excluded.payload,updated=excluded.updated").bind(owner,g.id,g.appId??null,JSON.stringify(g),Date.now()).run();
 return withManual(owner,g);
}
// Every game and every pasted history at once, or nothing.
export async function changeCurrency(owner:string){
 const to=currency(),games=(await db().prepare("SELECT id,payload FROM tracked_games WHERE owner=?").bind(owner).all<{id:string;payload:string}>()).results,manual=(await db().prepare("SELECT id,payload FROM manual_history WHERE owner=?").bind(owner).all<{id:string;payload:string}>()).results;
 await db().batch([...games.map(r=>db().prepare("UPDATE tracked_games SET payload=? WHERE owner=? AND id=?").bind(JSON.stringify(gameIn(JSON.parse(r.payload),to)),owner,r.id)),...manual.map(r=>db().prepare("UPDATE manual_history SET payload=? WHERE owner=? AND id=?").bind(JSON.stringify(manualIn(JSON.parse(r.payload),to)),owner,r.id))]);
}
