import {db} from "../../../lib/steam-index";
import {config,setupOwner,getVaultUser,issueSession,deleteSession,checkPassword,allowAttempt,pepper} from "../../vault-auth";
import {isSameOrigin,randomHex,passwordHash,validPassword,sessionCookie} from "../../../lib/password";
export const dynamic="force-dynamic";
const json=(body:object,status=200,cookie?:string)=>Response.json(body,{status,headers:{"Cache-Control":"no-store",...(cookie?{"Set-Cookie":cookie}:{})}});
export async function GET(){
 try{
  const current=await config();
  if(!current)return json({authenticated:false,needsSetup:true,canSetup:Boolean(await setupOwner())&&/^[0-9a-f]{64}$/.test(pepper())});
  return json({authenticated:Boolean(await getVaultUser()),needsSetup:false,canSetup:false});
 }catch{return json({error:"Password protection is unavailable. Please try again."},503)}
}
export async function POST(req:Request){
 if(!isSameOrigin(req))return json({error:"Cross-origin request rejected."},403);
 try{
  const body:any=await req.json(),action=body?.action;
  if(action==="logout"){await deleteSession(req);return json({authenticated:false},200,sessionCookie("",0))}
  const current=await config();
  if(action==="setup"){
   if(current)return json({error:"Password already configured. Sign in instead."},409);
   const owner=await setupOwner();if(!owner)return json({error:"Choose the first password on the PC that runs Your Wishlist."},403);
   if(!validPassword(body.password))return json({error:"Choose a password of 12–256 characters."},400);
   if(body.password!==body.confirm)return json({error:"Passwords do not match."},400);
   if(!await allowAttempt(req))return json({error:"Too many attempts. Try again in 10 minutes."},429);
   const salt=randomHex(16),hash=await passwordHash(body.password,salt,pepper());
   const r=await db().prepare("INSERT OR IGNORE INTO vault_auth(id,owner,salt,password_hash,updated) VALUES(1,?,?,?,?)").bind(owner,salt,hash,Date.now()).run();
   if(r.meta.changes!==1)return json({error:"Password already configured. Sign in instead."},409);
   // Issue session only after the password is actually committed. Readiness is
   // written after a successful subsequent sign-in, not on setup.
   return json({authenticated:true},200,await issueSession());
  }
  if(action==="login"){
   if(!current)return json({error:"Your Wishlist has not been configured yet."},403);
   if(!validPassword(body.password))return json({error:"Incorrect password."},401);
   if(!await allowAttempt(req))return json({error:"Too many attempts. Try again in 10 minutes."},429);
   if(!await checkPassword(body.password,current))return json({error:"Incorrect password."},401);
   const cookie=await issueSession();
   await db().prepare("INSERT INTO vault_ready(id,confirmed) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET confirmed=excluded.confirmed").bind(Date.now()).run();
   return json({authenticated:true},200,cookie);
  }
  if(action==="change"){
   if(!current||!await getVaultUser())return json({error:"Sign in required."},401);
   if(!validPassword(body.password)||!validPassword(body.newPassword)||body.newPassword!==body.confirm)return json({error:"Enter your current password and a matching new password of at least 12 characters."},400);
   if(!await allowAttempt(req))return json({error:"Too many attempts. Try again in 10 minutes."},429);
   if(!await checkPassword(body.password,current))return json({error:"Incorrect current password."},401);
   const salt=randomHex(16),hash=await passwordHash(body.newPassword,salt,pepper());
   await db().batch([db().prepare("UPDATE vault_auth SET salt=?,password_hash=?,updated=? WHERE id=1").bind(salt,hash,Date.now()),db().prepare("DELETE FROM vault_sessions")]);
   return json({authenticated:true},200,await issueSession());
  }
  return json({error:"Invalid action."},400);
 }catch{return json({error:"Password operation failed. Please try again."},503)}
}
