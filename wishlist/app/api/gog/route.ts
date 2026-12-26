import {getVaultUser} from "../../vault-auth";
import {db,storeGame} from "../../../lib/steam-index";
import {searchGog,refreshGog,gogDue} from "../../../lib/gog";
import type {Game} from "../../../lib/scoring";
async function load(owner:string,id:string):Promise<Game|null>{
 const row=await db().prepare("SELECT payload FROM tracked_games WHERE owner=? AND id=?").bind(owner,id).first<{payload:string}>();
 return row?JSON.parse(row.payload):null;
}
export async function GET(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{const q=new URL(req.url).searchParams.get("q")??"";return Response.json({results:await searchGog(q)});}catch(e){return Response.json({error:e instanceof Error?e.message:"GOG search failed."},{status:502})}
}
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{
  const body:any=await req.json();
  if(body.action==="link"||body.action==="unlink"){
   if(typeof body.id!=="string")return Response.json({error:"Entry ID required."},{status:400});
   const g=await load(user.userId,body.id);if(!g)return Response.json({error:"Entry not found."},{status:404});
   if(body.action==="unlink"){delete g.gog;g.gogDisabled=true;delete g.gogCheckedAt;delete g.gogPriceNote;}
   else{
    const query=typeof body.query==="string"?body.query.slice(0,240):g.title;
    const results=await searchGog(query),offer=results.find(x=>x.id===String(body.gogId));
    if(!offer)return Response.json({error:"GOG edition could not be verified. Search again."},{status:400});
    if((g.kind==="dlc")!==(offer.type==="dlc"))return Response.json({error:"Select the same content type (game or DLC)."}, {status:400});
    g.gog=offer;g.gogCheckedAt=offer.checkedAt;g.gogDisabled=false;delete g.gogPriceNote;
   }
   return Response.json({game:await storeGame(user.userId,g)});
  }
  const ids=Array.isArray(body.ids)?[...new Set<string>(body.ids.filter((x:unknown)=>typeof x==="string"))].slice(0,4):[];
  const games:Game[]=[],warnings:string[]=[];
  for(const id of ids){
   const g=await load(user.userId,id);const force=body.force===true&&!!g?.gog&&g.preferredStore!=="steam"&&!g.gogDisabled;if(!g||!force&&!gogDue(g))continue;
   try{const updated=await refreshGog(g,force);if(updated!==g){games.push(await storeGame(user.userId,updated))}}catch(e){const issue=e instanceof Error?e.message:"GOG update failed";warnings.push(g.title+": "+issue);if(g.gog)games.push(await storeGame(user.userId,{...g,gogPriceNote:issue+" Last recorded price retained."}));break;}
  }
  return Response.json({games,warnings});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"GOG update failed."},{status:502})}
}
