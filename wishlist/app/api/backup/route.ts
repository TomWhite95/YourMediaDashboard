import {getVaultUser} from "../../vault-auth";
import {isSameOrigin} from "../../../lib/password";
import {db} from "../../../lib/steam-index";
import {isCurrency,setCurrency} from "../../../lib/currency";
import {makeBackup,validateBackup,type GameBackupRow,type ManualBackupRow,type PreferenceBackupRow} from "../../../lib/backup";
export const dynamic="force-dynamic";
const privateHeaders={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"};
export async function GET(){
 try{
  const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401,headers:privateHeaders});
  const owner=user.userId;
  // One D1 batch keeps the three reads consistent and scoped to the signed-in vault.
  const [games,history,prefs]=await db().batch([
   db().prepare("SELECT id,app_id,payload,updated FROM tracked_games WHERE owner=? ORDER BY id").bind(owner),
   db().prepare("SELECT id,payload,updated FROM manual_history WHERE owner=? ORDER BY id").bind(owner),
   db().prepare("SELECT weights FROM preferences WHERE owner=?").bind(owner)
  ]);
  const backup=makeBackup(games.results as GameBackupRow[],history.results as ManualBackupRow[],(prefs.results[0] as PreferenceBackupRow|undefined)??null);
  const filename="wishlist-data-"+backup.exportedAt.slice(0,10)+".json";
  return new Response(JSON.stringify(backup,null,2)+"\n",{headers:{...privateHeaders,"Content-Type":"application/json; charset=utf-8","Content-Disposition":'attachment; filename="'+filename+'"'}});
 }catch{return Response.json({error:"Could not export saved data. Please try again."},{status:500,headers:privateHeaders})}
}

// Replaces the wishlist with a backup file. All or nothing: a bad file changes nothing.
export async function POST(req:Request){
 const user=await getVaultUser();if(!user)return Response.json({error:"Sign in required."},{status:401,headers:privateHeaders});
 if(!isSameOrigin(req))return Response.json({error:"Cross-origin request rejected."},{status:403,headers:privateHeaders});
 try{
  const data=validateBackup(await req.json()),owner=user.userId,q=(sql:string,...v:unknown[])=>db().prepare(sql).bind(...v);
  await db().batch([
   ...["tracked_games","manual_history","preferences"].map(t=>q(`DELETE FROM ${t} WHERE owner=?`,owner)),
   ...data.trackedGames.map(r=>q("INSERT INTO tracked_games(owner,id,app_id,payload,updated) VALUES(?,?,?,?,?)",owner,r.id,r.app_id,r.payload,r.updated)),
   ...data.manualHistory.map(r=>q("INSERT INTO manual_history(owner,id,payload,updated) VALUES(?,?,?,?)",owner,r.id,r.payload,r.updated)),
   ...(data.preferences?[q("INSERT INTO preferences(owner,weights) VALUES(?,?)",owner,data.preferences.weights)]:[])
  ]);
  const saved=data.preferences?JSON.parse(data.preferences.weights).currency:undefined;setCurrency(isCurrency(saved)?saved:"GBP");
  return Response.json({titles:data.trackedGames.length},{headers:privateHeaders});
 }catch(e){return Response.json({error:e instanceof Error?e.message:"That file could not be restored."},{status:400,headers:privateHeaders})}
}
