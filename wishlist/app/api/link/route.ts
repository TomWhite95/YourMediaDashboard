// The dashboard on this PC, keeping its Wishlist tab and this list the same. It comes with a key the dashboard writes in its own folder at every start, and
// only from this PC. Nobody signs in for it, and nothing else can use it.
import {readFileSync} from "node:fs";
import {timingSafeEqual} from "node:crypto";
import {dirname,join} from "node:path";
import {requestHeaders,isLocalVisitor} from "../../../server/env";
import {config} from "../../vault-auth";
import {db,getGames,getKey,refreshGame,search,storeGame} from "../../../lib/steam-index";
import {packageIdForGame} from "../../../lib/steam-packages";
import {parseSteamAppId} from "../../../lib/history";
import {titleKey} from "../../../lib/gog";
import {calculate,grade,normaliseWeights,normaliseBonus,pounds,storePreference,type Game} from "../../../lib/scoring";
const KEEP=90*86400000;
function trusted(){
 if(!isLocalVisitor()||!process.env.GAMEVAULT_PROFILE)return false;
 try{const want=Buffer.from(readFileSync(join(dirname(process.env.GAMEVAULT_PROFILE),"wishlist.key"),"utf8").trim()),got=Buffer.from(requestHeaders().get("x-wishlist-key")??"");return want.length>=32&&want.length===got.length&&timingSafeEqual(want,got)}catch{return false}
}
const no=()=>Response.json({error:"Not for you."},{status:403});
const table=()=>db().prepare("CREATE TABLE IF NOT EXISTS link_removed (owner text NOT NULL, id text NOT NULL, app_id integer, title text NOT NULL, payload text NOT NULL, manual text, removed integer NOT NULL, PRIMARY KEY(owner,id))").run();
async function list(owner:string){
 const pref=await db().prepare("SELECT weights FROM preferences WHERE owner=?").bind(owner).first<{weights:string}>(),p=pref?JSON.parse(pref.weights):null,weights=p&&(p.weights||!p.currency)?normaliseWeights(p.weights??p):undefined,bonus=normaliseBonus(p?.dlcBonus);
 return (await getGames(owner)).map(g=>{
  const packaged=packageIdForGame(g)!==null,score=calculate(g,weights,bonus).score;
  return {id:g.id,title:g.title,app_id:g.appId??null,kind:packaged?"package":g.kind==="dlc"||g.providerType==="dlc"?"dlc":"game",price:g.price===null||g.price===undefined?"":pounds(g.price),was:g.regular&&g.price!==null&&g.regular>g.price?pounds(g.regular):"",cut:g.regular&&g.price!==null&&g.regular>g.price?Math.round(100*(1-g.price/g.regular)):0,deal:g.price===null?"":grade(score).label,score:score===null?null:Math.round(score)};
 });
}
export async function GET(){
 if(!trusted())return no();const c=await config();if(!c)return Response.json({ready:false,games:[]});
 return Response.json({ready:true,games:await list(c.owner)});
}
export async function POST(req:Request){
 if(!trusted())return no();const c=await config();if(!c)return Response.json({error:"Your Wishlist has no password yet."},{status:409});
 const body:any=await req.json().catch(()=>null);if(!body)return Response.json({error:"Nothing to do."},{status:400});
 await table();await db().prepare("DELETE FROM link_removed WHERE removed<?").bind(Date.now()-KEEP).run();
 const added:{title:string;id:string}[]=[],games=await getGames(c.owner);
 for(const id of (Array.isArray(body.remove)?body.remove:[]).filter((x:unknown)=>typeof x==="string").slice(0,500)){
  const row=await db().prepare("SELECT app_id,payload FROM tracked_games WHERE owner=? AND id=?").bind(c.owner,id).first<{app_id:number|null;payload:string}>();if(!row)continue;
  const manual=await db().prepare("SELECT payload FROM manual_history WHERE owner=? AND id=?").bind(c.owner,id).first<{payload:string}>();
  await db().batch([db().prepare("INSERT OR REPLACE INTO link_removed(owner,id,app_id,title,payload,manual,removed) VALUES(?,?,?,?,?,?,?)").bind(c.owner,id,row.app_id,titleKey(JSON.parse(row.payload).title),row.payload,manual?.payload??null,Date.now()),
   db().prepare("DELETE FROM manual_history WHERE owner=? AND id=?").bind(c.owner,id),db().prepare("DELETE FROM tracked_games WHERE owner=? AND id=?").bind(c.owner,id)]);
 }
 const key=await getKey(c.owner).catch(()=>null);
 for(const one of (Array.isArray(body.add)?body.add:[]).slice(0,200)){
  const title=typeof one?.title==="string"?one.title.trim().slice(0,240):"";if(!title)continue;let appId=one.app_id?parseSteamAppId(one.app_id):null;
  const have=games.find(g=>appId&&g.appId===appId||titleKey(g.title)===titleKey(title)&&g.kind!=="dlc");if(have){added.push({title,id:have.id});continue}
  // It was here not long ago: it comes back with its price history.
  const was=await db().prepare("SELECT id,payload,manual FROM link_removed WHERE owner=? AND (app_id=? OR title=?) ORDER BY removed DESC").bind(c.owner,appId??-1,titleKey(title)).first<{id:string;payload:string;manual:string|null}>();
  if(was){
   await storeGame(c.owner,JSON.parse(was.payload));if(was.manual)await db().prepare("INSERT OR REPLACE INTO manual_history(owner,id,payload,updated) VALUES(?,?,?,?)").bind(c.owner,was.id,was.manual,Date.now()).run();
   await db().prepare("DELETE FROM link_removed WHERE owner=? AND id=?").bind(c.owner,was.id).run();added.push({title,id:was.id});continue;
  }
  if(!appId&&key){try{const hits=(await search(title,key)).filter(h=>titleKey(h.title)===titleKey(title)&&h.type!=="dlc");if(hits.length===1)appId=hits[0].appId}catch{/* without a number it's still on the list */}}
  if(appId&&games.some(g=>g.appId===appId))appId=null;
  let g:Game={id:crypto.randomUUID(),title,kind:"game",appId,shop:"Steam",price:null,regular:null,history:[],allTimeLow:null,mappingStatus:"pending",added:new Date().toISOString()};g.preferredStore=storePreference(undefined);
  if(appId)try{g=await refreshGame(g,key,{detail:true,forceHistory:true})}catch{/* the next price check gets it */}
  await storeGame(c.owner,g);games.push(g);added.push({title,id:g.id});
 }
 return Response.json({ready:true,added,games:await list(c.owner)});
}
