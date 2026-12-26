import {env,requestHeaders,isLocalVisitor} from "../server/env";
import {db} from "../lib/steam-index";
import {getToken,tokenDigest,randomHex,sessionCookie,SESSION_SECONDS,passwordHash,timingEqual} from "../lib/password";
export type VaultConfig={owner:string;salt:string;password_hash:string;updated:number};
export const config=()=>db().prepare("SELECT owner,salt,password_hash,updated FROM vault_auth WHERE id=1").first<VaultConfig>();
export const pepper=()=>env.GAMEVAULT_AUTH_PEPPER??"";
export async function setupOwner(){
 // The first password can only be chosen in a browser on this PC, never through a tunnel.
 return isLocalVisitor()?"vault-owner":null;
}
export async function getVaultUser():Promise<{userId:string}|null>{
 const h=requestHeaders(),site=h.get("sec-fetch-site");
 if(site&&site!=="same-origin"&&site!=="none")return null;
 const token=getToken(h.get("cookie"));if(!token)return null;
 const hash=await tokenDigest(token);
 const session=await db().prepare("SELECT a.owner FROM vault_sessions s JOIN vault_auth a ON a.id=1 WHERE s.token_hash=? AND s.expires>?").bind(hash,Date.now()).first<{owner:string}>();
 return session?{userId:session.owner}:null;
}
export async function issueSession(){
 const token=randomHex(32),hash=await tokenDigest(token),expires=Date.now()+SESSION_SECONDS*1000;
 await db().batch([db().prepare("DELETE FROM vault_sessions WHERE expires<=?").bind(Date.now()),db().prepare("INSERT INTO vault_sessions(token_hash,expires) VALUES (?,?)").bind(hash,expires)]);
 return sessionCookie(token);
}
export async function deleteSession(req:Request){
 const token=getToken(req.headers.get("cookie"));if(token)await db().prepare("DELETE FROM vault_sessions WHERE token_hash=?").bind(await tokenDigest(token)).run();
}
export async function checkPassword(password:string,c:VaultConfig){
 return timingEqual(await passwordHash(password,c.salt,pepper()),c.password_hash);
}
export async function allowAttempt(req:Request){
 const window=Math.floor(Date.now()/600000),ip=req.headers.get("cf-connecting-ip")??"unknown";
 const ipHash=await tokenDigest("gamevault-auth:"+ip);
 const stmt=(bucket:string)=>db().prepare("INSERT INTO vault_rate(bucket,window,attempts) VALUES (?,?,1) ON CONFLICT(bucket) DO UPDATE SET attempts=CASE WHEN window=excluded.window THEN attempts+1 ELSE 1 END,window=excluded.window RETURNING attempts").bind(bucket,window);
 const results=await db().batch<{attempts:number}>([stmt("global"),stmt("ip:"+ipHash)]);
 return Number(results[0].results[0]?.attempts??999)<=30&&Number(results[1].results[0]?.attempts??999)<=5;
}
