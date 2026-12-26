import {getVaultUser} from "../../vault-auth";
import {parseSteamAppId} from "../../../lib/history";
import {getKey,search} from "../../../lib/steam-index";
export async function GET(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401});
 const query=new URL(req.url).searchParams.get("q")?.trim()??"";
 if(query.length<2||query.length>150)return Response.json({error:"Enter a game title, Steam App ID or Steam app URL."},{status:400});
 try{const key=await getKey(user.userId).catch(()=>null);if(!key&&!parseSteamAppId(query))return Response.json({error:"Connect your Steam Index key in Settings to search the catalogue."},{status:428});
 return Response.json({results:await search(query,key)});}catch(e){return Response.json({error:e instanceof Error?e.message:"Catalogue search failed."},{status:502})}
}
