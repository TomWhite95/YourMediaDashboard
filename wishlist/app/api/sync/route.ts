import {getVaultUser} from "../../vault-auth";
import {db,getKey,getGames,request,refreshGame,storeGame,ProviderError} from "../../../lib/steam-index";
import {packageIdForGame,refreshPackageGame} from "../../../lib/steam-packages";
import {fetchStorePrices,parseIndexPrice,steamStoreCoolingDown,type PriceCheck} from "../../../lib/steam-store";
import type {Game} from "../../../lib/scoring";
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{
  const body:any=await req.json();
  const requested=Array.isArray(body.ids)?body.ids.slice(0,8):[];
  if(!requested.length)return Response.json({games:[],warnings:[]});
  const rows=await db().prepare("SELECT payload FROM tracked_games WHERE owner=? AND id IN ("+requested.map(()=>"?").join(",")+")").bind(user.userId,...requested).all<{payload:string}>();const games:Game[]=rows.results.map(r=>JSON.parse(r.payload)).filter(g=>(g.appId||packageIdForGame(g))&&g.preferredStore!=="gog");
  if(!games.length)return Response.json({games:[],warnings:[]});
  const packageGames=games.filter(g=>packageIdForGame(g)),indexedGames=games.filter(g=>!packageIdForGame(g));
  // A failure or missing result in the app endpoint must not block a verified
  // independent package. Refresh package entries before querying the batch.
  const changed:Game[]=[],warnings:string[]=[];let storeBackoff=body.storeBackoff===true,indexBackoff=body.indexBackoff===true;
  for(let i=0;i<packageGames.length;i+=4)await Promise.all(packageGames.slice(i,i+4).map(async g=>{
   try{const updated=await refreshPackageGame(g,storeBackoff);if(updated.priceNote)warnings.push(g.title+": "+updated.priceNote);changed.push(await storeGame(user.userId,updated))}
   catch(e){warnings.push(g.title+": "+(e instanceof Error?e.message:"Could not update package"))}
  }));
  storeBackoff=storeBackoff||steamStoreCoolingDown();
  if(!indexedGames.length)return Response.json({games:changed,warnings,storeBackoff,indexBackoff});
  let key:string|null=null,keyIssue:string|undefined;
  try{key=await getKey(user.userId)}catch(e){keyIssue=e instanceof Error?e.message:"Steam Index key unavailable."}
  const ids=indexedGames.map(g=>g.appId!);
  const [direct,index]=await Promise.all([
   fetchStorePrices(ids,storeBackoff),
   key&&!indexBackoff?request("/apps?"+new URLSearchParams({ids:ids.join(","),currency:"GBP"}),key).then(r=>({rows:Array.isArray(r.data)?r.data:[],issue:undefined as string|undefined})).catch(e=>({rows:[],issue:e instanceof Error?e.message:"Steam Index unavailable."})):Promise.resolve({rows:[],issue:indexBackoff?"Steam Index cooling down after rate limit.":keyIssue??"Steam Index not connected."})
  ]);
  indexBackoff=indexBackoff||!!index.issue?.includes("rate limit");
  const map=new Map(index.rows.map((x:any)=>[x.appId,x]));
  for(const g of indexedGames){
   try{
    const indexCheck:PriceCheck=index.issue?{quote:null,issue:index.issue}:parseIndexPrice(map.get(g.appId),g.appId!);
    const updated=await refreshGame(g,indexBackoff?null:key,{storeCheck:direct.get(g.appId!),indexCheck,forceHistory:!!body.forceHistory});
    if(updated.priceNote)warnings.push(g.title+": "+updated.priceNote);
    if(updated.steamPriceAudit?.historyIssue){warnings.push(g.title+": "+updated.steamPriceAudit.historyIssue);if(updated.steamPriceAudit.historyIssue.includes("rate limit"))indexBackoff=true;}
    changed.push(await storeGame(user.userId,updated));
   }catch(e){warnings.push(g.title+": "+(e instanceof Error?e.message:"Could not update"))}
  }
  return Response.json({games:changed,warnings,indexBackoff,storeBackoff:storeBackoff||[...direct.values()].some(c=>c.throttled)});

 }catch(e){return Response.json({error:e instanceof Error?e.message:"Refresh failed."},{status:e instanceof ProviderError?e.status:502})}
}
