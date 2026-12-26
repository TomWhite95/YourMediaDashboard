import {getVaultUser} from "../../vault-auth";
import {fetchPackageQuote,parseSteamPackageId} from "../../../lib/steam-packages";
export async function GET(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 const input=new URL(req.url).searchParams.get("q"),packageId=parseSteamPackageId(input);
 if(!packageId)return Response.json({error:"Enter a Steam package ID or a Steam /sub/ URL. Steam /bundle/ URLs are a different product type."},{status:400});
 try{return Response.json({package:await fetchPackageQuote({packageId})})}
 catch(e){return Response.json({error:e instanceof Error?e.message:"Steam package could not be verified."},{status:502})}
}
