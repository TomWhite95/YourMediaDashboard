import {getVaultUser} from "../../vault-auth";
import {db,changeCurrency} from "../../../lib/steam-index";
import {currency,isCurrency,setCurrency} from "../../../lib/currency";
// Every price, history and pasted record is kept per currency, so changing back brings the old ones back.
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 const was=currency();
 try{
  const body:any=await req.json();if(!isCurrency(body?.currency))return Response.json({error:"Choose a currency from the list."},{status:400});
  setCurrency(body.currency);if(body.currency!==was)await changeCurrency(user.userId);
  const row=await db().prepare("SELECT weights FROM preferences WHERE owner=?").bind(user.userId).first<{weights:string}>(),saved=row?JSON.parse(row.weights):{};
  await db().prepare("INSERT INTO preferences (owner,weights) VALUES (?,?) ON CONFLICT(owner) DO UPDATE SET weights=excluded.weights").bind(user.userId,JSON.stringify({...(saved.weights||!Object.keys(saved).length?saved:{weights:saved}),currency:body.currency})).run();
  return Response.json({currency:body.currency,changed:body.currency!==was});
 }catch(e){setCurrency(was);return Response.json({error:e instanceof Error?e.message:"The currency could not be changed."},{status:500})}
}
