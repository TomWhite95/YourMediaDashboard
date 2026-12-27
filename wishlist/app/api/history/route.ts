import {getVaultUser} from "../../vault-auth";
import {db,getManual,withManual} from "../../../lib/steam-index";
import {importHistory,validatePoints,steamManualForGame,type ManualBundle} from "../../../lib/manual-history";
import {packageIdForGame} from "../../../lib/steam-packages";
import type {Game} from "../../../lib/scoring";
import {currency} from "../../../lib/currency";
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{
  const body:any=await req.json(),id=body?.id;
  if(typeof id!=="string")return Response.json({error:"Choose a tracked game."},{status:400});
  const raw=await db().prepare("SELECT payload FROM tracked_games WHERE owner=? AND id=?").bind(user.userId,id).first<{payload:string}>();
  if(!raw)return Response.json({error:"Game not found."},{status:404});
  const g:Game=JSON.parse(raw.payload);
  const packageId=packageIdForGame(g);
  if((g.appId??null)!==(body.appId??null)||packageId!==(body.steamPackageId??null))return Response.json({error:"The mapped Steam pricing source changed. Reopen the import."},{status:400});
  const old=await getManual(user.userId,id),bundle:ManualBundle={...old,currency:currency()};
  if(body.action==="clear"){
   if(packageId)bundle.steamPackages={...bundle.steamPackages,[String(packageId)]:null};else if(bundle.steam?.appId===g.appId)delete bundle.steam;
   delete bundle.gog;
   await db().prepare("INSERT INTO manual_history(owner,id,payload,updated) VALUES(?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated").bind(user.userId,id,JSON.stringify(bundle),Date.now()).run();
   return Response.json({game:await withManual(user.userId,g)});
  }
  if(body.mode!=="observations"&&body.mode!=="changes")return Response.json({error:"Select an import type."},{status:400});
  if(body.confirmed!==true)return Response.json({error:"Review and confirm the actual Steam/GOG "+currency()+" prices first."},{status:400});
  if(!Array.isArray(body.points)||!body.points.length||body.points.length>1200||body.points.some((x:any)=>!["Steam","GOG"].includes(x?.store)))return Response.json({error:"Select only Steam or GOG dated prices."},{status:400});
  for(const store of ["Steam","GOG"] as const){
   const rows=body.points.filter((x:any)=>x.store===store);if(!rows.length)continue;
   const points=validatePoints(rows),through=typeof body.through==="string"?body.through:undefined;
   if(store==="Steam"){
    if(!g.appId&&!packageId)throw new Error("Match the exact Steam app or package before importing Steam prices.");
    if(packageId){const previous=steamManualForGame(g,old);bundle.steamPackages={...bundle.steamPackages,[String(packageId)]:importHistory(previous?{...previous,appId:null}:undefined,null,points,body.mode,through)}}
    else bundle.steam=importHistory(old?.steam,g.appId!,points,body.mode,through);
   }
   else{if(!g.gog&&!g.appId&&!packageId)throw new Error("Link the exact GOG edition before importing GOG prices.");const previous=old?.gog?.gogId&&g.gog?.id!==old.gog.gogId?undefined:old?.gog;bundle.gog={...importHistory(previous,g.appId??null,points,body.mode,through),gogId:g.gog?.id}}
  }
  await db().prepare("INSERT INTO manual_history(owner,id,payload,updated) VALUES(?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated").bind(user.userId,id,JSON.stringify(bundle),Date.now()).run();
  return Response.json({game:await withManual(user.userId,g)});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"Could not import history."},{status:400})}
}
