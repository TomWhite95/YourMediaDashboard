const encoder=new TextEncoder();
const hex=(a:Uint8Array)=>Array.from(a,x=>x.toString(16).padStart(2,"0")).join("");
const unhex=(s:string)=>Uint8Array.from(s.match(/.{2}/g)??[],x=>parseInt(x,16));
export const randomHex=(length:number)=>hex(crypto.getRandomValues(new Uint8Array(length)));
export const tokenDigest=async(token:string)=>hex(new Uint8Array(await crypto.subtle.digest("SHA-256",encoder.encode(token))));
export const validPassword=(password:unknown):password is string=>typeof password==="string"&&password.length>=12&&password.length<=256;
export function timingEqual(a:string,b:string){
 if(a.length!==b.length)return false;let mismatch=0;for(let i=0;i<a.length;i++)mismatch|=a.charCodeAt(i)^b.charCodeAt(i);return mismatch===0;
}
// 100,000 PBKDF2 iterations plus a server-only 256-bit pepper and a unique 128-bit salt.
export async function passwordHash(password:string,salt:string,pepper:string){
 if(!/^[0-9a-f]{64}$/.test(pepper)||!/^[0-9a-f]{32}$/.test(salt))throw new Error("Password protection is not configured.");
 const k=await crypto.subtle.importKey("raw",unhex(pepper),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
 const prehash=await crypto.subtle.sign("HMAC",k,encoder.encode(password));
 const base=await crypto.subtle.importKey("raw",prehash,"PBKDF2",false,["deriveBits"]);
 return hex(new Uint8Array(await crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:unhex(salt),iterations:100000},base,256)));
}
export const cookieName="gamevault_session";
export const SESSION_SECONDS=30*24*60*60;
export const sessionCookie=(token:string,maxAge=SESSION_SECONDS)=>`${cookieName}=${token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${maxAge}`;
export function getToken(cookie:string|null){
 const token=(cookie??"").split(";").map(x=>x.trim()).find(x=>x.startsWith(cookieName+"="))?.slice(cookieName.length+1);
 return token&&/^[0-9a-f]{64}$/.test(token)?token:null;
}
export function isSameOrigin(req:Request){
 const site=req.headers.get("sec-fetch-site");if(site&&site!=="same-origin"&&site!=="none")return false;
 const origin=req.headers.get("origin");
 return !origin||origin===new URL(req.url).origin;
}
