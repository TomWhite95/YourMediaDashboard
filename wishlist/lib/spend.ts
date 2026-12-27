import {staleSteamOffer} from "./steam-store.ts";
import {storeScores} from "./store-choice.ts";
import {mostBudget} from "./currency.ts";
import {defaults,DEFAULT_DLC_BONUS,type Game,type Weights} from "./scoring.ts";
export type Bias="dlc"|"game"|"blend";
type Offer=ReturnType<typeof storeScores>[number]&{game:Game;cost:number;rating:number};
type State={cost:number;weighted:number;dlcCost:number;mask:number;count:number;hasPackage?:boolean;item?:Offer;prev?:State};
export type Basket={items:Offer[];total:number;remaining:number;rating:number;savings:number;store:"Steam"|"GOG"|"Mixed";label:string};
function signature(s:State){const items:string[]=[];for(let p:State|undefined=s;p?.item;p=p.prev)items.push(p.item.game.id+":"+p.item.store);return items.sort().join("|")}
function affinity(s:State,bias:Bias){
 if(!s.cost)return 0;const share=s.dlcCost/s.cost;
 return bias==="dlc"?share:bias==="game"?1-share:1-Math.abs(share-.5)*2;
}
function overlap(a:Offer,b:Offer){
 if(a.store!=="Steam"||b.store!=="Steam"||!a.game.steamPackageId&&!b.game.steamPackageId)return false;
 const content=(o:Offer)=>o.game.steamPackageId?(o.game.steamPackageApps??[]).map(x=>x.id):o.game.appId?[o.game.appId]:[];
 const ids=new Set(content(a));return content(b).some(id=>ids.has(id))||Boolean(a.game.steamPackageId&&a.game.steamPackageId===b.game.steamPackageId);
}
function conflicts(s:State,item:Offer){
 if(item.store!=="Steam"||!s.hasPackage&&!item.game.steamPackageId)return false;
 for(let p:State|undefined=s;p?.item;p=p.prev)if(overlap(p.item,item))return true;
 return false;
}
function states(groups:Offer[][],budget:number,bias:Bias){
 const empty:State={cost:0,weighted:0,dlcCost:0,mask:0,count:0};
 let dp=new Map<string,State>([["0:0",empty]]);
 // Keep the best candidate in each small budget/type bucket. Prices and
 // all final totals stay in integer pennies; the bucket only prunes search.
 const bucket=Math.max(1,Math.ceil(budget/700));
 const utility=(s:State)=>s.weighted+s.cost*affinity(s,bias)*12;
 for(const offers of groups){
  const next=new Map(dp);
  for(const s of dp.values())for(const item of offers){
   const cost=s.cost+item.cost;if(cost>budget||conflicts(s,item))continue;
   const dlc=item.game.kind==="dlc",dlcCost=s.dlcCost+(dlc?item.cost:0),mask=s.mask|(dlc?1:2);
   const candidate:State={cost,weighted:s.weighted+item.cost*item.rating,dlcCost,mask,count:s.count+1,hasPackage:s.hasPackage||Boolean(item.store==="Steam"&&item.game.steamPackageId),item,prev:s};
   const key=Math.floor(cost/bucket)+":"+mask;
   const old=next.get(key);if(!old||utility(candidate)>utility(old)||utility(candidate)===utility(old)&&cost<old.cost)next.set(key,candidate);
  }
  dp=next;
 }
 return [...dp.values()].filter(s=>s.cost>0);
}
export function suggestBaskets(games:Game[],budgetNow:number,bias:Bias="blend",mixed=false,weights:Weights=defaults,bonus=DEFAULT_DLC_BONUS):Basket[]{
 const budget=Math.round(budgetNow*100);
 if(!Number.isFinite(budget)||budget<1||budget>mostBudget()*100)return [];
 const groups=games.map(game=>storeScores(game,weights,bonus).filter(o=>!(o.store==="Steam"&&staleSteamOffer(o.scoreGame))&&!(o.store==="GOG"&&game.gogPriceNote)&&o.scoreGame.price!==null&&o.scoreGame.price>0&&o.result.drop>0&&o.result.score!==null&&o.result.score>=40).map(o=>({...o,game,cost:Math.round(o.scoreGame.price!*100),rating:o.result.score!})).filter(o=>o.cost>0&&o.cost<=budget)).filter(g=>g.length);
 const paths=mixed?[groups]:["Steam","GOG"].map(store=>groups.map(g=>g.filter(o=>o.store===store)).filter(g=>g.length));
 const all=paths.flatMap(g=>states(g,budget,bias));
 const rank=(s:State)=>.62*s.weighted/s.cost+30*s.cost/budget+12*affinity(s,bias);
 const nearest=(s:State)=>s.cost*1000+s.weighted/s.cost+8*affinity(s,bias);
 const quality=(s:State)=>.72*s.weighted/s.cost+18*s.cost/budget+10*affinity(s,bias);
 const picks:Basket[]=[],seen=new Set<string>();
 for(const [label,fn] of [["Best overall",rank],["Closest to budget",nearest],["Quality-focused",quality]] as const){
  const ordered=[...all].sort((a,b)=>fn(b)-fn(a)||b.cost-a.cost);
  const s=ordered.find(s=>!seen.has(signature(s)));if(!s)continue;
  seen.add(signature(s));
  const items:Offer[]=[];for(let p:State|undefined=s;p?.item;p=p.prev)items.push(p.item);
  items.sort((a,b)=>b.rating-a.rating||b.cost-a.cost);
  const stores=new Set(items.map(o=>o.store));
  picks.push({items,total:s.cost/100,remaining:(budget-s.cost)/100,rating:Math.round(s.weighted/s.cost),savings:items.reduce((n,o)=>n+Math.max(0,Math.round((o.scoreGame.regular??o.scoreGame.price!)*100)-o.cost),0)/100,store:stores.size>1?"Mixed":items[0].store,label});
 }
 return picks;
}
