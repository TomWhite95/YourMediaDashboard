import {ANCIENT_GODS,knownSteamPackage,packageIdForGame,parseSteamPackageId,fetchPackageQuote,applyPackageQuote,switchSteamPricing,type SteamPricingSource,type PackageQuote} from "../../../lib/steam-packages";
import {getVaultUser} from "../../vault-auth";
import {db,getKey,getManual,refreshGame,storeGame,withManual} from "../../../lib/steam-index";
import {manualAfterSourceSwitch} from "../../../lib/manual-history";
import {parseSteamAppId} from "../../../lib/history";
import {titleKey} from "../../../lib/gog";
import {storePreference,type Game} from "../../../lib/scoring";
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{
  const body:any=await req.json();
  const title=typeof body.title==="string"?body.title.trim().slice(0,240):"";
  const appId=body.appId===null||body.appId===undefined||body.appId===""?null:parseSteamAppId(body.appId);
  if(body.appId&&!appId)return Response.json({error:"Invalid Steam App ID or URL."},{status:400});
  if(!title)return Response.json({error:"Enter a title."},{status:400});
  const id=typeof body.id==="string"?body.id:crypto.randomUUID();
  let old:Game|undefined;
  if(body.id){const row=await db().prepare("SELECT payload FROM tracked_games WHERE owner=? AND id=?").bind(user.userId,id).first<{payload:string}>();if(!row)return Response.json({error:"Entry not found."},{status:404});old=JSON.parse(row.payload)}
  if(appId){const exists=await db().prepare("SELECT id FROM tracked_games WHERE owner=? AND app_id=? AND id!=?").bind(user.userId,appId,id).first();if(exists)return Response.json({error:"This Steam app is already tracked. You can leave the optional app mapping blank for a separate package."},{status:409})}
  if(body.steamPricingSource!==undefined&&!["app","package"].includes(body.steamPricingSource))throw new Error("Select app or package pricing.");
  const auto=knownSteamPackage(appId);
  const source:SteamPricingSource=body.steamPricingSource??(old?.steamPricingSource??(packageIdForGame(old)||auto?"package":"app"));
  const packageId=source==="package"?parseSteamPackageId(body.steamPackageId??packageIdForGame(old)??auto?.packageId):null;
  if(source==="package"&&!packageId)throw new Error("Enter a Steam package ID or /sub/ URL.");
  if(packageId){const dup=await db().prepare("SELECT id FROM tracked_games WHERE owner=? AND id!=? AND json_extract(payload,'$.steamPackageId')=?").bind(user.userId,id,packageId).first();if(dup)return Response.json({error:"This Steam package is already tracked."},{status:409})}
  const sameApp=(old?.appId??null)===appId,oldPackageId=packageIdForGame(old);
  const newPackage=source==="package"&&(!old||old.steamPackageId!==packageId||!old.packageCheckedAt||!sameApp);
  let quote:PackageQuote|undefined;
  if(newPackage){
   if(body.steamPricingSource!==undefined&&body.packageConfirmed!==true)throw new Error("Preview the exact Steam package and confirm it before saving.");
   quote=await fetchPackageQuote({packageId:packageId!,appId});
  }
  const kind=body.kind==="dlc"?"dlc":"game";
  let g:Game=old?{...old,title,appId,kind:source==="app"&&oldPackageId===null&&sameApp&&old.providerType==="dlc"?"dlc":kind}:{id,title,kind,appId,shop:"Steam",price:null,regular:null,history:[],allTimeLow:null,mappingStatus:"pending",added:new Date().toISOString()};
  g=switchSteamPricing(g,source,packageId);
  // Changing an app ID must not reuse the previous app's history or price.
  if(source==="app"&&!sameApp){g={...g,history:[],allTimeLow:null,allTimeLowDate:undefined,coverageStart:undefined,lastHistorySync:undefined,changedAt:undefined,steamAppObservations:undefined,steamPriceAudit:undefined,steamPriceProvider:undefined,historyLastEventDate:undefined,price:null,regular:null,available:false,updated:undefined,mappingStatus:"pending",priceNote:undefined,providerType:undefined,url:undefined,image:undefined,kind};}
  if(old&&(titleKey(old.title)!==titleKey(g.title)||old.kind!==g.kind)){delete g.gog;delete g.gogCheckedAt;delete g.gogDisabled;}
  g.preferredStore=storePreference(body.preferredStore??old?.preferredStore);
  if(quote)g=applyPackageQuote(g,quote);
  // An already verified package keeps its quote and user-defined content type.
  if(source==="package"&&g.packageCheckedAt){g.providerType=g.kind==="dlc"?"dlc":"package";g.mappingStatus="verified";}
  let warning:string|undefined;
  if(source==="app"&&appId&&g.preferredStore!=="gog"&&(!old||!sameApp||oldPackageId!==null||g.mappingStatus!=="verified")){
   try{const key=await getKey(user.userId).catch(()=>null);g=await refreshGame(g,key,{detail:true,forceHistory:true});warning=g.priceNote}
   catch(e){warning=e instanceof Error?e.message:"Price lookup failed.";g.priceNote=warning;}
  }
  // Preserve the source association before switching. A requested copy uses
  // only confirmed manual records and won't overwrite an existing package import.
  const bundle=old?await getManual(user.userId,id):undefined;
  const updatedManual=manualAfterSourceSwitch(old,g,bundle,body.copyManual===true);
  const saved=await storeGame(user.userId,g);
  if(updatedManual&&updatedManual!==bundle){
   await db().prepare("INSERT INTO manual_history(owner,id,payload,updated) VALUES(?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated").bind(user.userId,id,JSON.stringify(updatedManual),Date.now()).run();
   return Response.json({game:await withManual(user.userId,g),warning});
  }
  return Response.json({game:saved,warning});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"Could not save entry."},{status:400})}
}
export async function DELETE(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 const id=new URL(req.url).searchParams.get("id");if(!id)return Response.json({error:"Entry ID required."},{status:400});
 await db().batch([db().prepare("DELETE FROM manual_history WHERE owner=? AND id=?").bind(user.userId,id),db().prepare("DELETE FROM tracked_games WHERE owner=? AND id=?").bind(user.userId,id)]);return Response.json({ok:true});
}
