import {getVaultUser} from "../../vault-auth";
import {db,saveKey,request,encryptionReady} from "../../../lib/steam-index";
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 if(!encryptionReady())return Response.json({error:"Secure credential storage is not ready."},{status:503});
 try{
  const body:any=await req.json();const key=typeof body.key==="string"?body.key.trim():"";
  if(!key.startsWith("sidx_")||key.length>500||/\s/.test(key))return Response.json({error:"Enter a valid Steam Index key beginning sidx_."},{status:400});
  await request("/usage",key);await saveKey(user.userId,key);
  return Response.json({connected:true});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"Unable to verify key."},{status:400})}
}
export async function DELETE(){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 await db().prepare("DELETE FROM steam_index_credentials WHERE owner=?").bind(user.userId).run();return Response.json({ok:true});
}
