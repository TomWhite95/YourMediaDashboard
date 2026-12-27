import {getVaultUser} from "../../vault-auth";
import {db,hasKey,getGames,encryptionReady} from "../../../lib/steam-index";
import {normaliseWeights,normaliseBonus} from "../../../lib/scoring";
import {isCurrency,setCurrency} from "../../../lib/currency";
export const dynamic="force-dynamic";
export async function GET(){
 const user=await getVaultUser();if(!user)return Response.json({configured:encryptionReady(),connected:false,games:[],authenticated:false});
 try{
  const [connected,games,pref]=await Promise.all([hasKey(user.userId),getGames(user.userId),db().prepare("SELECT weights FROM preferences WHERE owner=?").bind(user.userId).first<{weights:string}>()]);
  const p=pref?JSON.parse(pref.weights):null;
  // Until it has been chosen: pounds, as it always was. Somebody new is asked first.
  const currency=setCurrency(isCurrency(p?.currency)?p.currency:"GBP"),askCurrency=!isCurrency(p?.currency)&&!games.length;
  return Response.json({configured:encryptionReady(),connected,games,weights:p&&(p.weights||!p.currency)?normaliseWeights(p.weights??p):null,dlcBonus:normaliseBonus(p?.dlcBonus),currency,askCurrency,authenticated:true});
 }catch{return Response.json({configured:encryptionReady(),connected:false,games:[],authenticated:true,error:"Saved data unavailable."})}
}
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{const body:any=await req.json();const weights=normaliseWeights(body.weights||{}),dlcBonus=normaliseBonus(body.dlcBonus);
 const row=await db().prepare("SELECT weights FROM preferences WHERE owner=?").bind(user.userId).first<{weights:string}>(),currency=row?JSON.parse(row.weights).currency:undefined;
 await db().prepare("INSERT INTO preferences (owner,weights) VALUES (?,?) ON CONFLICT(owner) DO UPDATE SET weights=excluded.weights").bind(user.userId,JSON.stringify({weights,dlcBonus,...(isCurrency(currency)?{currency}:{})})).run();
 return Response.json({weights,dlcBonus});}catch{return Response.json({error:"Unable to save preferences."},{status:500})}
}
