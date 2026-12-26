import {getVaultUser} from "../../vault-auth";
import {db,storeGame} from "../../../lib/steam-index";
import type {Game} from "../../../lib/scoring";
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{
  const body=await req.json() as {id?:string;image?:string};
  if(typeof body.id!=="string"||typeof body.image!=="string")throw new Error("Select a title and enter an image URL.");
  const image=body.image.trim();
  if(image){
   if(image.length>2048)throw new Error("Image URL is too long.");
   const u=new URL(image);if(u.protocol!=="https:"||u.username||u.password)throw new Error("Use a direct HTTPS image URL.");
  }
  const row=await db().prepare("SELECT payload FROM tracked_games WHERE owner=? AND id=?").bind(user.userId,body.id).first<{payload:string}>();
  if(!row)return Response.json({error:"Title not found."},{status:404});
  const g:Game=JSON.parse(row.payload);if(image)g.customImage=image;else delete g.customImage;
  return Response.json({game:await storeGame(user.userId,g)});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"Could not update artwork."},{status:400})}
}
