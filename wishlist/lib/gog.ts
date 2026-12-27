import type {Game,GogOffer} from "./scoring";
import {currency,region,MOST_HUNDREDTHS} from "./currency.ts";

export const titleKey=(title:string)=>title.replace(/[™®©]/g,"").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
const money=(x:any):number|null=>{
 if(x?.currency!==currency()||!["string","number"].includes(typeof x.amount)||String(x.amount).trim()==="")return null;
 const n=Number(x.amount);return Number.isFinite(n)&&n>=0&&n<=MOST_HUNDREDTHS()/100?Math.round(n*100)/100:null;
};
export function parseGogProduct(x:any,checkedAt=new Date().toISOString()):GogOffer|null{
 const id=String(x?.id??"");if(!/^\d{1,16}$/.test(id)||typeof x.title!=="string"||!x.title.trim()||!["game","dlc","pack"].includes(x.productType))return null;
 let url:string;try{const u=new URL(x.storeLink);if(u.protocol!=="https:"||!["www.gog.com","gog.com"].includes(u.hostname)||!/^\/(?:[a-z]{2}\/)?game\/[\w-]+\/?$/.test(u.pathname))return null;url=u.origin+u.pathname}catch{return null}
 const price=money(x.price?.finalMoney),regular=money(x.price?.baseMoney);
 return {id,title:x.title,type:x.productType,price,regular,url,checkedAt};
}
export async function searchGog(query:string):Promise<GogOffer[]>{
 const q=query.trim().slice(0,240);if(q.length<2)return [];
 const params=new URLSearchParams({query:"like:"+q,limit:"48",countryCode:region().cc.toUpperCase(),currencyCode:currency(),locale:"en-US",productType:"in:game,pack,dlc",order:"desc:score"});
 let r:Response;try{r=await fetch("https://catalog.gog.com/v1/catalog?"+params,{headers:{Accept:"application/json"},cache:"no-store",signal:AbortSignal.timeout(6500)})}catch{throw new Error("GOG's catalogue could not be reached. Try again later.")}
 if(!r.ok)throw new Error("GOG's catalogue is currently unavailable ("+r.status+").");
 const j:any=await r.json();if(!Array.isArray(j?.products))throw new Error("GOG returned an unexpected catalogue response.");
 return j.products.map((x:any)=>parseGogProduct(x)).filter((x:GogOffer|null):x is GogOffer=>x!==null);
}
export function exactGogMatch(g:Pick<Game,"title"|"kind">,offers:GogOffer[]):GogOffer|null{
 const exact=offers.filter(x=>titleKey(x.title)===titleKey(g.title)&&x.type===(g.kind==="dlc"?"dlc":"game"));
 return exact.length===1?exact[0]:null;
}
export const gogDiscount=(g?:GogOffer|null)=>g&&g.price!==null&&g.regular!==null&&g.regular>0?Math.max(0,Math.round((1-g.price/g.regular)*100)):0;
export const bestPrice=(g:Game)=>Math.min(g.preferredStore==="gog"?Infinity:g.price??Infinity,g.preferredStore==="steam"?Infinity:g.gog?.price??Infinity);
export function gogDue(g:Game,now=Date.now()){
 if(g.gogDisabled||g.preferredStore==="steam")return false;
 const last=Date.parse(g.gogCheckedAt??g.gog?.checkedAt??"");
 return !Number.isFinite(last)||now-last>(g.gog?6*3600000:30*86400000);
}
export async function refreshGog(g:Game,force=false):Promise<Game>{
 if(g.gogDisabled||!force&&!gogDue(g))return g;
 const offers=await searchGog(g.gog?.title??g.title),checkedAt=new Date().toISOString();
 const match=g.gog?offers.find(x=>x.id===g.gog!.id):exactGogMatch(g,offers);
 if(g.gog&&!match)throw new Error("Linked GOG edition could not be found; cached price retained.");
 return {...g,gog:match??undefined,gogCheckedAt:checkedAt,gogPriceNote:undefined};
}
