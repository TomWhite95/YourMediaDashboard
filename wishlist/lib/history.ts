import type {Point} from "./scoring";
import {appIdFromPackagePath} from "./steam-packages.ts";
export type Change={at:string;initialPrice:number;finalPrice:number;discountPercent:number};
export const isPence=(x:unknown):x is number=>typeof x==="number"&&Number.isInteger(x)&&x>=0;
export const poundsFromPence=(x:unknown)=>isPence(x)?x/100:null;
export function validChanges(input:unknown):Change[]{
 if(!Array.isArray(input))return [];
 const seen=new Set<string>();
 return input.filter((x:any)=>x&&typeof x.at==="string"&&Number.isFinite(Date.parse(x.at))&&isPence(x.finalPrice)&&isPence(x.initialPrice)&&!seen.has(x.at)&&seen.add(x.at)).sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
}
// Events describe a continuous observed price between changes. Sample one daily closing price,
// never before the earliest recorded event; the actual provider's all-time observed low is kept separately.
export function eventsToDaily(input:Change[],asOf=new Date().toISOString()):Point[]{
 const changes=validChanges(input).filter(c=>Date.parse(c.at)<=Date.parse(asOf));if(!changes.length)return [];
 const endDate=new Date(asOf);endDate.setUTCHours(0,0,0,0);
 const cutoff=endDate.getTime()-365*86400000;
 const startDate=new Date(Math.max(Date.parse(changes[0].at),cutoff));startDate.setUTCHours(0,0,0,0);
 const result:Point[]=[];let i=0,last:Change|undefined;
 for(let t=startDate.getTime();t<=endDate.getTime();t+=86400000){
  const end=Math.min(t+86400000,Date.parse(asOf)+1);
  while(i<changes.length&&Date.parse(changes[i].at)<end)last=changes[i++];
  if(last)result.push({date:new Date(t).toISOString().slice(0,10),price:last.finalPrice/100});
 }
 return result;
}
export function parseSteamAppId(s:unknown):number|null{
 if(typeof s!=="string"&&typeof s!=="number")return null;
 const text=String(s).trim();let n:string;
 if(/^\d{1,10}$/.test(text))n=text;
 else{try{const u=new URL(text);if(u.protocol!=="https:"||!["store.steampowered.com","steamidx.com"].includes(u.hostname))return null;const m=u.pathname.match(/^\/app\/(\d{1,10})(?:\/|$)/);if(!m)return u.hostname==="store.steampowered.com"?appIdFromPackagePath(u.pathname):null;n=m[1]}catch{return null}}
 const id=Number(n);return Number.isSafeInteger(id)&&id>0&&id<=4294967295?id:null;
}
