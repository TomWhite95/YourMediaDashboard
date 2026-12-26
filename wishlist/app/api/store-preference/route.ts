import {getVaultUser} from "../../vault-auth";
import {db,storeGame} from "../../../lib/steam-index";
import type {Game} from "../../../lib/scoring";
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{const body:any=await req.json();if(typeof body.id!=="string"||!["steam","gog","both"].includes(body.preferredStore))return Response.json({error:"Select Steam, GOG or both."},{status:400});const row=await db().prepare("SELECT payload FROM tracked_games WHERE owner=? AND id=?").bind(user.userId,body.id).first<{payload:string}>();if(!row)return Response.json({error:"Game not found."},{status:404});const g:Game=JSON.parse(row.payload);g.preferredStore=body.preferredStore;return Response.json({game:await storeGame(user.userId,g)})}catch(e){return Response.json({error:e instanceof Error?e.message:"Could not save store preference."},{status:400})}
}
