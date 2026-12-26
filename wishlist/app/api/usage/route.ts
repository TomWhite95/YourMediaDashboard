import {getVaultUser} from "../../vault-auth";
import {getKey,request,ProviderError} from "../../../lib/steam-index";
export const dynamic="force-dynamic";
export async function GET(){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 try{
  const key=await getKey(user.userId);if(!key)return Response.json({error:"No Steam Index key connected."},{status:428});
  const {data}=await request("/usage",key);
  if(![data?.dailyLimit,data?.used,data?.remaining].every(x=>Number.isFinite(x)&&x>=0)||typeof data?.resetsAt!=="string")throw new Error("Unexpected usage response.");
  return Response.json({limit:data.dailyLimit,used:data.used,remaining:data.remaining,resetsAt:data.resetsAt});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"Cannot read usage."},{status:e instanceof ProviderError?e.status:502})}
}
