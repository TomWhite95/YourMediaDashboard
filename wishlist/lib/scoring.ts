import type {SteamPricingSource,PackageApp,PackageArchive} from "./steam-packages";
import type {PriceAudit} from "./steam-store";
import type {ManualHistory} from "./manual-history";
import {money,region,type Currency} from "./currency.ts";
export type Point={date:string;price:number};
export type GogOffer={id:string;title:string;type:"game"|"dlc"|"pack";price:number|null;regular:number|null;url:string;checkedAt:string};
export type StorePreference="steam"|"gog"|"both";
export const storePreference=(v:unknown):StorePreference=>v==="steam"||v==="gog"?v:"both";
export type Game={currency?:Currency;otherCurrencies?:Record<string,unknown>;preferredStore?:StorePreference;manualHistory?:ManualHistory;gogManualHistory?:ManualHistory & {gogId?:string};manualUsedDays?:number;manualIgnored?:number;gog?:GogOffer;gogCheckedAt?:string;gogPriceNote?:string;gogDisabled?:boolean;id:string;title:string;kind?:"game"|"dlc";appId?:number|null;providerType?:string;price:number|null;regular:number|null;shop:string;url?:string;image?:string;customImage?:string;steamPricingSource?:SteamPricingSource;steamPackageId?:number;steamPackageTitle?:string;steamPackageApps?:PackageApp[];packageArchives?:Record<string,PackageArchive>;packageCheckedAt?:string;packageObservations?:Point[];steamAppObservations?:Point[];steamPriceProvider?:"store"|"index";steamPriceAudit?:PriceAudit;historyLastEventDate?:string;legacySteamAppHistory?:{history:Point[];observations?:Point[];allTimeLow?:number|null;allTimeLowDate?:string;coverageStart?:string};history:Point[];allTimeLow?:number|null;allTimeLowDate?:string;updated?:string;available?:boolean;added?:string;coverageStart?:string;historyPartial?:boolean;lastHistorySync?:string;changedAt?:string;mappingStatus?:"pending"|"verified";priceNote?:string};
export const defaults={historical:35,rarity:25,maturity:20,discount:10,affordability:10};
export const DEFAULT_DLC_BONUS=8;
export type Weights=typeof defaults;
export const factors=[{key:"historical",label:"Historical value",description:"How close the current price is to the lowest paid price in the last six months."},{key:"rarity",label:"Sale rarity",description:"How infrequently this price or better has appeared."},{key:"maturity",label:"Price maturity",description:"How stable the low-price trend has been."},{key:"discount",label:"Discount strength",description:"Current saving versus the selected store's regular price."},{key:"affordability",label:"Affordability",description:"Absolute price, with diminishing returns for cheap games."}] as const;
const clamp=(n:number)=>Math.min(100,Math.max(0,n));
const quantile=(a:number[],q:number)=>{const b=[...a].sort((x,y)=>x-y);return b[Math.floor((b.length-1)*q)]??0};
const DAY=86400000;
export const sixMonthsAgo=(asOf=new Date().toISOString().slice(0,10))=>{
 const d=new Date(asOf+"T00:00:00Z"), original=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()-6);
 const last=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate();d.setUTCDate(Math.min(original,last));return d.toISOString().slice(0,10);
};
const paid=(n:unknown):n is number=>typeof n==="number"&&Number.isFinite(n)&&n>0;
const low=(n:number[])=>n.length?Math.min(...n):null;
const elapsed=(days:number)=>days<14?days===1?"1 day":days+" days":days<60?"about "+Math.round(days/7)+" weeks":days<365?"about "+Math.round(days/30.44)+" months":"about "+(Math.round(days/365.25*10)/10)+" year"+(days>=548?"s":"");
export function calculate(game:Game,weights:Weights=defaults,dlcBonus=DEFAULT_DLC_BONUS,asOf=new Date().toISOString().slice(0,10)){
 const now=game.price, cutoff=sixMonthsAgo(asOf);
 const points=new Map(game.history.filter(p=>Number.isFinite(Date.parse(p.date))&&p.date<=asOf).map(p=>[p.date,p.price]));
 const observations=new Map(points);
 // Provider daily values take precedence on overlapping dates. Standalone
 // imported observations can set a floor, but never create a sale duration.
 for(const p of game.manualHistory?.records??[])if(p.date<=asOf&&!observations.has(p.date))observations.set(p.date,p.price);
 // Public package refreshes are individual observations, never simulated daily
 // coverage. They are scoped to Steam and cannot influence a GOG score.
 const packageMode=game.shop==="Steam"&&Boolean(game.steamPackageId);
 const snapshots=game.shop==="Steam"?(packageMode?game.packageObservations:game.steamAppObservations)??[]:[];
 for(const p of snapshots)if(p.date<=asOf&&Number.isFinite(Date.parse(p.date))){observations.set(p.date,p.price);if(points.has(p.date))points.set(p.date,p.price);}
 const all=[...observations].filter(([,p])=>paid(p)).sort(([a],[b])=>a.localeCompare(b)).map(([date,price])=>({date,price}));
 const history=[...points].filter(([d,p])=>d>=cutoff&&d<=asOf&&paid(p)).sort(([a],[b])=>a.localeCompare(b)).map(([date,price])=>({date,price}));
 const recorded=all.filter(p=>p.date>=cutoff);
 const prior=recorded.filter(p=>p.date<asOf);
 const historicalFloor=(packageMode||snapshots.length>0)&&!prior.length?null:low(recorded.map(p=>p.price));
 const floor=low([...recorded.map(p=>p.price),...(paid(now)?[now]:[])]);
 const allTimeFloor=low([...all.map(p=>p.price),...(paid(game.allTimeLow)?[game.allTimeLow]:[]),...(paid(now)?[now]:[])]);
 const lowDate=allTimeFloor===null?undefined:all.filter(p=>p.price===allTimeFloor).at(-1)?.date??(game.allTimeLow===allTimeFloor?game.allTimeLowDate:undefined);
 const data=history.map(p=>p.price),n=data.length;
 const span=n>1?(Date.parse(history[n-1].date)-Date.parse(history[0].date))/DAY:0;
 const temporal=span>=30&&n>=20;
 const hasDiscount=paid(now)&&paid(game.regular);
 const drop=hasDiscount?clamp((1-now!/game.regular!)*100):0;
 const recent=n?quantile(data.slice(Math.floor(n/2)),.15):null;
 let historical=0,rarity=0,maturity=0,episodes=0,frequency=0;
 const available={historical:historicalFloor!==null&&paid(now),rarity:temporal&&paid(now),maturity:temporal&&paid(now),discount:hasDiscount,affordability:paid(now)};
 if(paid(now)&&historicalFloor!==null){
  const near=now*1.05+.01;
  frequency=n?data.filter(p=>p<=near).length/n:0;
  // Free days and unobserved gaps cannot invent price episodes.
  let was:boolean|undefined;
  for(const p of data){const hit=p<=near;if(hit&&was!==true)episodes++;was=hit;}
  const closeness=now<=historicalFloor+.01?100:clamp(100*historicalFloor/now);
  const rank=clamp(100*(1-frequency));
  historical=temporal?.55*closeness+.45*rank:closeness;
  if(temporal){
   rarity=clamp((1-frequency)*100-Math.max(episodes-1,0)*6);
   const early=quantile(data.slice(0,Math.max(1,Math.floor(n/2))),.15),late=recent??early;
   maturity=early>0?clamp(100-200*Math.max(0,(early-late)/early)):100;
   maturity*=Math.min(1,closeness/75);
  }
 }
 const affordability=paid(now)?clamp(100*(1-Math.log1p(now/region().scale)/Math.log1p(60))):0;
 const values={historical,rarity,maturity,discount:drop,affordability};
 const denom=factors.reduce((sum,f)=>sum+(available[f.key]?weights[f.key]:0),0);
 const raw=denom?factors.reduce((s,f)=>s+(available[f.key]?values[f.key]*weights[f.key]/denom:0),0):0;
 const isSale=hasDiscount&&drop>.01;
 const bonus=game.kind==="dlc"?Math.max(0,Math.min(20,Math.round(dlcBonus))):0;
 const base=!paid(now)||historicalFloor===null||!denom?null:Math.round(isSale?(temporal?raw:Math.min(74,raw)):Math.min(39,raw));
 const score=base===null?null:Math.min(100,base+bonus);
 let reason:string,context="";
 if(now===null){reason="There is no current price recorded for this store.";context="Refresh or check the exact store edition before deciding."}
 else if(now===0){reason="Currently free. Giveaways are excluded from paid-price scoring and recorded lows.";context="Claim it separately if this is an offer you want."}
 else if(historicalFloor===null){reason="At "+pounds(now)+", there is no recorded paid history in the last six months to compare this offer with.";context="Paste recent history to assess whether this is a good buying opportunity."}
 else{
  const previous=prior.filter(p=>p.price<=now+.01).at(-1),prevLow=low(prior.map(p=>p.price));
  if(prevLow===null)reason="At "+pounds(now)+", this is the first recorded paid price in the recent history.";
  else if(now<prevLow-.01)reason="At "+pounds(now)+", this is the lowest paid price recorded in the last six months, beating the previous low of "+pounds(prevLow)+".";
  else if(!previous)reason="At "+pounds(now)+", this is as cheap as it has been in the recorded recent history.";
  else if(frequency>=.3&&temporal)reason="At "+pounds(now)+", this price is relatively routine: comparable paid prices appeared on "+Math.round(frequency*100)+"% of observed days.";
  else if(now<=prevLow+.01)reason="At "+pounds(now)+", this matches the lowest paid price recorded in the last six months.";
  else reason="At "+pounds(now)+", this is "+(frequency<.15&&temporal?"an uncommon price":"above the recent low")+"; the lowest recorded paid price in the last six months was "+pounds(prevLow)+".";
  if(allTimeFloor!==null&&allTimeFloor<now-.01){
   const age=lowDate?Math.round((Date.parse(asOf)-Date.parse(lowDate))/DAY):null;
   context="It previously reached "+pounds(allTimeFloor)+(age!==null&&age>0?", last recorded "+elapsed(age)+" ago":" at an earlier recorded low")+".";
  }
  // Only estimate cadence from observed starts of comparable paid sales,
  // with every intervening day known; no extrapolation from isolated lows.
  const starts:string[]=[];
  for(let i=1;i<history.length;i++){const p=history[i],prev=history[i-1];if(Date.parse(p.date)-Date.parse(prev.date)===DAY&&p.price<=now*1.05+.01&&prev.price>now*1.05+.01)starts.push(p.date)}
  const gaps:number[]=[];
  for(let i=1;i<starts.length;i++){const days=Math.round((Date.parse(starts[i])-Date.parse(starts[i-1]))/DAY);if(days>=7&&history.filter(p=>p.date>=starts[i-1]&&p.date<=starts[i]).length===days+1)gaps.push(days)}
  if(gaps.length>=2){const typical=quantile(gaps,.5);context+=(context?" ":"")+"Similar sales have started roughly every "+elapsed(typical).replace(/^about /,"")+" in the observed record; that is a guide, not a guarantee."}
  else if(temporal&&previous){const ago=Math.round((Date.parse(asOf)-Date.parse(previous.date))/DAY);if(ago>=14)context+=(context?" ":"")+"The last recorded equal or lower paid price was "+elapsed(ago)+" ago."}
  if(!isSale)context+=(context?" ":"")+"It is not currently discounted, so waiting may be worthwhile.";
  else if(temporal&&frequency>=.3)context+=(context?" ":"")+"There is little historical reason to rush; this price has returned regularly.";
  else if(temporal&&frequency<.15&&now<=historicalFloor*1.05+.01)context+=(context?" ":"")+"This looks like a strong buying window, though the next sale cannot be predicted reliably.";
  else if(prevLow!==null&&now>prevLow*1.1+.01)context+=(context?" ":"")+"Waiting for the recent low to return could save "+pounds(now-prevLow)+", if that offer comes back.";
  else if(gaps.length<2)context+=(context?" ":"")+"There is not enough repeated sale evidence to estimate when this price will return.";
 }
 return {score,base,bonus,values,available,drop:Math.round(drop),frequency,episodes,floor,allTimeFloor,lowDate,span,observedDays:n,reason,context,cutoff};
}
export function grade(score:number|null){return score===null?{label:"Pending",tone:"muted"}:score>=90?{label:"Exceptional",tone:"green"}:score>=75?{label:"Excellent",tone:"green"}:score>=60?{label:"Good",tone:"blue"}:score>=40?{label:"Routine",tone:"amber"}:{label:"Wait",tone:"muted"}}
export function normaliseWeights(input:Partial<Weights>):Weights{
 const out={...defaults};for(const f of factors){const n=Number(input[f.key]);if(Number.isFinite(n))out[f.key]=Math.max(0,Math.min(100,n))}
 return Object.values(out).some(Boolean)?out:{...defaults};
}
export const normaliseBonus=(v:unknown)=>typeof v==="number"&&Number.isFinite(v)?Math.min(20,Math.max(0,Math.round(v))):DEFAULT_DLC_BONUS;
export const pounds=(n:number|null|undefined)=>money(n);  // in the chosen currency
