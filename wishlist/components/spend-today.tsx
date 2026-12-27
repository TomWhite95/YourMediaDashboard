"use client";
import {currency,mostBudget,region} from "../lib/currency";
import {backdrop} from "../lib/backdrop";
import {useMemo,useState} from "react";
import {X,Wallet,Layers,Gamepad2} from "lucide-react";
import {pounds,grade,type Game,type Weights} from "../lib/scoring";
import {suggestBaskets,type Bias} from "../lib/spend";
export function SpendToday({games,weights,bonus,onClose}:{games:Game[];weights:Weights;bonus:number;onClose:()=>void}){
 const [budget,setBudget]=useState(()=>String(region().scale<3?20:Math.round(20*region().scale))),[bias,setBias]=useState<Bias>("blend"),[mixed,setMixed]=useState(false),[request,setRequest]=useState<{budget:number;bias:Bias;mixed:boolean}|null>(null);
 const combos=useMemo(()=>request?suggestBaskets(games,request.budget,request.bias,request.mixed,weights,bonus):[],[request,games,weights,bonus]);
 return <div className="overlay modal-overlay" {...backdrop(onClose)}><section className="editor spend-modal" role="dialog" aria-modal="true" aria-label="Spend today" onClick={e=>e.stopPropagation()}>
 <div className="detail-head"><span>SPEND TODAY</span><button className="icon-button" aria-label="Close spending planner" onClick={onClose}><X size={22}/></button></div>
 <h2>Your budget, better spent.</h2><p className="subtle">Find a basket of worthwhile wishlist deals without going over budget. No purchases are made.</p>
 <form className="spend-form" onSubmit={e=>{e.preventDefault();setRequest({budget:Number(budget),bias,mixed})}}>
 <label htmlFor="spend-budget">Budget ({currency()})</label><input id="spend-budget" required type="number" min=".01" max={mostBudget()} step=".01" value={budget} onChange={e=>{setBudget(e.target.value);setRequest(null)}}/>
 <label>What do you fancy today?</label><div className="type-switch"><button type="button" className={bias==="dlc"?"selected":""} onClick={()=>{setBias("dlc");setRequest(null)}}><Layers size={16}/> Mainly DLC</button><button type="button" className={bias==="game"?"selected":""} onClick={()=>{setBias("game");setRequest(null)}}><Gamepad2 size={16}/> Mainly games</button><button type="button" className={bias==="blend"?"selected":""} onClick={()=>{setBias("blend");setRequest(null)}}>A blend</button></div>
 <label className="import-confirm"><input type="checkbox" checked={mixed} onChange={e=>{setMixed(e.target.checked);setRequest(null)}}/> Allow a mixed Steam and GOG basket</label>
 <p className="tiny">Otherwise Your Wishlist chooses the stronger single-store basket, respecting every title’s wanted store. Only current paid sales with a score of 40+ are considered.</p>
 <button type="submit" className="primary"><Wallet size={18}/> Find combinations</button></form>
 {request&&<div className="basket-results" aria-live="polite">{!combos.length?<div className="empty-chart">No qualifying paid sales fit this budget. Try a larger budget or add recent history for unscored offers.</div>:combos.map((basket,i)=><article className="basket" key={i}><div className="basket-head"><div><span className="rank">{basket.label} · {basket.store}</span><h3>{pounds(basket.total)} <small>of {pounds(request.budget)}</small></h3><p>{pounds(basket.remaining)} left · {pounds(basket.savings)} saved against regular prices</p></div><div className={"score-badge score-large "+grade(basket.rating).tone}>{basket.rating}<span>{grade(basket.rating).label}</span></div></div>
 <div className="basket-budget"><i style={{width:100*basket.total/request.budget+"%"}}/></div>
 {basket.items.map(({game,result,store,scoreGame})=><div className="basket-item" key={game.id}><div className="basket-item-head"><div><strong>{game.title}</strong><small>{game.kind==="dlc"?"DLC":"Game"} · {store} · {result.score}/100</small></div><a href={store==="GOG"?game.gog?.url:game.steamPackageId?"https://store.steampowered.com/sub/"+game.steamPackageId:game.appId?"https://store.steampowered.com/app/"+game.appId:scoreGame.url} target="_blank" rel="noreferrer">{pounds(scoreGame.price)}</a></div><p>{result.reason} {result.context}</p></div>)}
 </article>)}<p className="tiny">Overall deal rating is the price-weighted mean of the individual acquisition scores. Suggestions balance quality, budget use and your preference; they are not guaranteed to be the mathematical optimum. Check storefront prices before buying.</p></div>}
 </section></div>
}
