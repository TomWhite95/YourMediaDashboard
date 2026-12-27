import {noteStoreThrottle,steamStoreCoolingDown} from "./steam-store.ts";
import type {Game,Point} from "./scoring.ts";
import {currency,region,MOST_HUNDREDTHS} from "./currency.ts";

// Legacy automatic exception. Every other package must be explicitly selected
// and verified by the user; never select arbitrary containing packages.
export const ANCIENT_GODS={appId:1098291,packageId:370432,title:"DOOM Eternal: The Ancient Gods Expansion Pack"} as const;
export const knownSteamPackage=(appId:unknown)=>appId===ANCIENT_GODS.appId?ANCIENT_GODS:null;
export type SteamPricingSource="app"|"package";
export type PackageApp={id:number;name:string};
export type PackageSpec={packageId:number;appId?:number|null;title?:string};
export type PackageQuote={packageId:number;title:string;apps:PackageApp[];price:number;regular:number;image?:string;checkedAt:string};
export type PackageArchive={observations:Point[];allTimeLow?:number|null;allTimeLowDate?:string};
const validId=(x:unknown):x is number=>typeof x==="number"&&Number.isSafeInteger(x)&&x>0&&x<=4294967295;
export function parseSteamPackageId(input:unknown):number|null{
 if(typeof input!=="string"&&typeof input!=="number")return null;
 const s=String(input).trim();let id:number;
 if(/^\d{1,10}$/.test(s))id=Number(s);
 else{try{const u=new URL(s);if(u.protocol!=="https:"||u.username||u.password||!["store.steampowered.com","steamdb.info"].includes(u.hostname))return null;const m=u.pathname.match(/^\/sub\/(\d{1,10})(?:\/|$)/);if(!m)return null;id=Number(m[1])}catch{return null}}
 return validId(id)?id:null;
}
export function packageIdForGame(g:Pick<Game,"appId"|"steamPackageId"|"steamPricingSource">|null|undefined):number|null{
 if(!g||g.steamPricingSource==="app")return null;
 return validId(g.steamPackageId)?g.steamPackageId:knownSteamPackage(g.appId)?.packageId??null;
}
export const packageStoreUrl=(id:number)=>"https://store.steampowered.com/sub/"+id;
export function appIdFromPackagePath(path:string):number|null{
 const m=path.match(/^\/sub\/(\d+)(?:\/|$)/);
 return m&&Number(m[1])===ANCIENT_GODS.packageId?ANCIENT_GODS.appId:null;
}
export function isAncientGodsSearch(query:string){
 const q=query.toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
 return q.includes("doom eternal")&&!/\b(?:part (?:one|two|1|2|i|ii)|deluxe|anthology)\b/.test(q)&&(/ancient gods.*(?:expansion|collection|pass)/.test(q)||/year (?:one|1) pass/.test(q)||q==="doom eternal the ancient gods"||q==="doom eternal ancient gods");
}
const validPence=(x:unknown):x is number=>typeof x==="number"&&Number.isSafeInteger(x)&&x>=0&&x<=MOST_HUNDREDTHS();
function safeSteamImage(x:unknown):string|undefined{
 if(typeof x!=="string")return undefined;
 try{const u=new URL(x);return u.protocol==="https:"&&/(^|\.)steamstatic\.com$/.test(u.hostname)?u.href:undefined}catch{return undefined}
}
export function parsePackageQuote(payload:unknown,spec:PackageSpec=ANCIENT_GODS,checkedAt=new Date().toISOString()):PackageQuote{
 if(!validId(spec.packageId))throw new Error("Enter a valid Steam package ID.");
 const row=(payload as any)?.[String(spec.packageId)],data=row?.data,p=data?.price;
 if(row?.success!==true||typeof data?.name!=="string"||!data.name.trim()||!Array.isArray(data.apps))throw new Error("Steam could not confirm this exact purchase package.");
 const apps:PackageApp[]=data.apps.filter((a:any)=>validId(a?.id)).map((a:any)=>({id:a.id,name:typeof a.name==="string"&&a.name.trim()?a.name.slice(0,240):"App "+a.id}));
 if(!apps.length)throw new Error("Steam did not provide the package contents.");
 if(spec.appId&&!apps.some(a=>a.id===spec.appId))throw new Error("This package does not contain the selected Steam app. Choose the correct package or remove the optional app mapping.");
 if(p?.currency!==currency()||!validPence(p.initial)||!validPence(p.final)||p.initial<=0||p.final>p.initial||(p.final===0&&p.discount_percent!==100))throw new Error("Steam did not return a valid package price for your region.");
 return {packageId:spec.packageId,title:data.name.trim().slice(0,240),apps,price:p.final/100,regular:p.initial/100,image:safeSteamImage(data.header_image??data.page_image),checkedAt};
}
export async function fetchPackageQuote(spec:PackageSpec=ANCIENT_GODS):Promise<PackageQuote>{
 if(!validId(spec.packageId))throw new Error("Enter a valid Steam package ID.");
 if(steamStoreCoolingDown())throw new Error("Steam storefront cooling down after throttling.");
 const url=new URL("https://store.steampowered.com/api/packagedetails/");
 url.searchParams.set("packageids",String(spec.packageId));url.searchParams.set("cc",region().cc);url.searchParams.set("l","en");
 let response:Response;
 try{response=await fetch(url,{headers:{Accept:"application/json"},credentials:"omit",cache:"no-store",signal:AbortSignal.timeout(8500)})}catch{throw new Error("The Steam storefront package request could not be reached.")}
 if(response.status===429||response.status===403)noteStoreThrottle();
 if(!response.ok)throw new Error("Steam storefront returned HTTP "+response.status+".");
 let payload:unknown;try{payload=await response.json()}catch{throw new Error("Steam storefront did not return package JSON.")}
 return parsePackageQuote(payload,spec);
}
export function switchSteamPricing(game:Game,source:SteamPricingSource,packageId?:number|null):Game{
 if(source==="package"&&!validId(packageId))throw new Error("Choose a valid Steam package.");
 const oldPackage=game.steamPackageId;
 if(source==="package"&&oldPackage===packageId)return {...game,steamPricingSource:"package"};
 if(source==="app"&&!oldPackage)return {...game,steamPricingSource:"app"};
 const archives={...game.packageArchives};
 if(oldPackage)archives[String(oldPackage)]={observations:game.packageObservations??[],allTimeLow:game.allTimeLow,allTimeLowDate:game.allTimeLowDate};
 // Preserve the previous app history for reference only. Do not use it as
 // package history, or restore it against a different app mapping.
 const legacy=!oldPackage&&(game.history.length||game.steamAppObservations?.length||typeof game.allTimeLow==="number")?{history:game.history,observations:game.steamAppObservations,allTimeLow:game.allTimeLow,allTimeLowDate:game.allTimeLowDate,coverageStart:game.coverageStart}:game.legacySteamAppHistory;
 const old=source==="package"?archives[String(packageId)]:undefined;
 if(old)delete archives[String(packageId)];
 return {...game,steamPricingSource:source,steamPackageId:source==="package"?packageId!:undefined,steamPackageTitle:undefined,steamPackageApps:undefined,packageCheckedAt:undefined,packageObservations:source==="package"?old?.observations??[]:undefined,packageArchives:archives,legacySteamAppHistory:legacy,steamAppObservations:undefined,steamPriceAudit:undefined,steamPriceProvider:undefined,historyLastEventDate:undefined,history:[],allTimeLow:old?.allTimeLow??null,allTimeLowDate:old?.allTimeLowDate,coverageStart:old?.observations[0]?.date,lastHistorySync:undefined,changedAt:undefined,price:null,regular:null,available:false,updated:undefined,priceNote:undefined,mappingStatus:"pending",url:source==="package"?packageStoreUrl(packageId!):undefined,providerType:undefined};
}
function preparePackageGame(game:Game,packageId:number):Game{
 const isDoom=game.appId===ANCIENT_GODS.appId&&packageId===ANCIENT_GODS.packageId;
 const prepared=switchSteamPricing(game,"package",packageId);
 const kind=isDoom?"dlc":prepared.kind??"game";
 return {...prepared,kind,providerType:kind==="dlc"?"dlc":"package",shop:"Steam",url:packageStoreUrl(packageId),mappingStatus:"verified"};
}
export function applyPackageQuote(game:Game,quote:PackageQuote):Game{
 const expected=packageIdForGame(game);
 if(expected!==quote.packageId)throw new Error("Package quote does not match the selected pricing source.");
 if(game.appId&&!quote.apps.some(a=>a.id===game.appId))throw new Error("Package does not contain the mapped app.");
 const prepared=preparePackageGame(game,quote.packageId);
 const date=quote.checkedAt.slice(0,10),observations=new Map((prepared.packageObservations??[]).map(p=>[p.date,p.price]));
 observations.set(date,quote.price);
 const points:Point[]=[...observations].map(([date,price])=>({date,price})).sort((a,b)=>a.date.localeCompare(b.date)).slice(-2500);
 let low=prepared.allTimeLow??null,lowDate=prepared.allTimeLowDate;
 for(const p of points){if(p.price>0&&(low===null||low<=0||p.price<=low)){low=p.price;lowDate=p.date}}
 return {...prepared,title:prepared.title||quote.title,steamPackageTitle:quote.title,steamPackageApps:quote.apps,price:quote.price,regular:quote.regular,available:true,updated:quote.checkedAt,packageCheckedAt:quote.checkedAt,packageObservations:points,allTimeLow:low,allTimeLowDate:lowDate,coverageStart:points[0]?.date,image:quote.image??prepared.image,priceNote:undefined};
}
export async function refreshPackageGame(game:Game,skip=false):Promise<Game>{
 const packageId=packageIdForGame(game);if(!packageId)return game;
 try{if(skip)throw new Error("Steam storefront cooling down after throttling.");return applyPackageQuote(game,await fetchPackageQuote({packageId,appId:game.appId}))}
 catch(e){const prepared=preparePackageGame(game,packageId);return {...prepared,priceNote:(e instanceof Error?e.message:"Package price unavailable.")+(prepared.packageCheckedAt?" Last verified package price retained.":" No unverified app price will be substituted.")}}
}
