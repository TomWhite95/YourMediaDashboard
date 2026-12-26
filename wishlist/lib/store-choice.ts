import {staleSteamOffer} from "./steam-store.ts";
import {calculate,storePreference,defaults,DEFAULT_DLC_BONUS,type Game,type Weights} from "./scoring.ts";
import {gogHistoricalGame} from "./manual-history.ts";
export function storeScores(g:Game,weights:Weights=defaults,bonus=DEFAULT_DLC_BONUS){
 const preference=storePreference(g.preferredStore);
 const steam={store:"Steam" as const,scoreGame:{...g,shop:"Steam"},result:calculate(g,weights,bonus)};
 const gogGame=gogHistoricalGame(g)??{...g,shop:"GOG",price:g.gog?.price??null,regular:g.gog?.regular??null,history:[],allTimeLow:null,allTimeLowDate:undefined,manualHistory:undefined,historyPartial:false,coverageStart:undefined};
 const gog={store:"GOG" as const,scoreGame:gogGame,result:calculate(gogGame,weights,bonus)};
 return preference==="steam"?[steam]:preference==="gog"?[gog]:[steam,gog];
}
export function chooseScore(g:Game,weights:Weights=defaults,bonus=DEFAULT_DLC_BONUS){
 return storeScores(g,weights,bonus).sort((a,b)=>{
  const stale=(o:typeof a)=>o.store==="Steam"&&staleSteamOffer(g);
  if(a.scoreGame.price!==null&&b.scoreGame.price!==null&&stale(a)!==stale(b))return Number(stale(a))-Number(stale(b));
  return (b.result.score??-1)-(a.result.score??-1)||(a.scoreGame.price??Infinity)-(b.scoreGame.price??Infinity);
 })[0];
}
export function allowedDrop(g:Game){const st=g.price!==null&&g.regular!==null&&g.regular>0?Math.max(0,Math.round((1-g.price/g.regular)*100)):0;const go=g.gog?.price!==null&&g.gog?.price!==undefined&&g.gog.regular!==null&&g.gog.regular>0?Math.max(0,Math.round((1-g.gog.price/g.gog.regular)*100)):0;return Math.max(g.preferredStore==="gog"?0:st,g.preferredStore==="steam"?0:go)}
