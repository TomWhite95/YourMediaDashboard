// Private data backups intentionally contain data, not credentials, auth
// records, cookies, user identifiers or obsolete OAuth tables.
export type GameBackupRow={id:string;app_id:number|null;payload:string;updated:number};
export type ManualBackupRow={id:string;payload:string;updated:number};
export type PreferenceBackupRow={weights:string};
export type VaultBackup={format:"gamevault-data-v1";exportedAt:string;trackedGames:GameBackupRow[];manualHistory:ManualBackupRow[];preferences:PreferenceBackupRow|null};

export function makeBackup(games:GameBackupRow[],history:ManualBackupRow[],prefs:PreferenceBackupRow|null,exportedAt=new Date().toISOString()):VaultBackup{
 // Pick fields explicitly even if the caller's SELECT changes later.
 return {format:"gamevault-data-v1",exportedAt,
  trackedGames:games.map(({id,app_id,payload,updated})=>({id,app_id,payload,updated})),
  manualHistory:history.map(({id,payload,updated})=>({id,payload,updated})),
  preferences:prefs?{weights:prefs.weights}:null};
}

const integer=(n:unknown):n is number=>Number.isSafeInteger(n)&&(n as number)>=0;
const isRecord=(x:unknown):x is Record<string,unknown>=>x!==null&&typeof x==="object"&&!Array.isArray(x);
function check(condition:unknown,message:string):asserts condition{if(!condition)throw new Error(message)}
function jsonRecord(s:unknown,name:string){check(typeof s==="string",name+" is not JSON text.");let value:unknown;try{value=JSON.parse(s)}catch{throw new Error(name+" is not valid JSON.")}check(isRecord(value),name+" must contain an object.");return value}

export function validateBackup(data:any):VaultBackup{
 check(isRecord(data)&&data.format==="gamevault-data-v1","Not a supported wishlist backup.");
 check(Array.isArray(data.trackedGames)&&Array.isArray(data.manualHistory),"Backup is missing its rows.");
 check(data.trackedGames.length<=100000&&data.manualHistory.length<=100000,"Backup exceeds the restore limit.");
 const ids=new Set<string>(),apps=new Set<number>(),manualIds=new Set<string>();
 for(const row of data.trackedGames){
  check(isRecord(row)&&typeof row.id==="string"&&row.id.length>0&&row.id.length<=256&&integer(row.updated),"Invalid tracked game row.");
  check(!ids.has(row.id),"Duplicate game ID.");ids.add(row.id);
  const game=jsonRecord(row.payload,"Game payload");
  check(game.id===row.id&&typeof game.title==="string"&&Array.isArray(game.history),"Game payload does not match its tracked ID.");
  check(row.app_id===null||integer(row.app_id)&&row.app_id>0&&row.app_id<=4294967295,"Invalid Steam App ID.");
  check((game.appId??null)===row.app_id,"Steam App ID mismatch.");
  if(row.app_id!==null){check(!apps.has(row.app_id),"Duplicate Steam App ID.");apps.add(row.app_id);}
 }
 for(const row of data.manualHistory){
  check(isRecord(row)&&typeof row.id==="string"&&row.id.length>0&&row.id.length<=256&&integer(row.updated),"Invalid manual-history row.");
  check(!manualIds.has(row.id),"Duplicate manual-history ID.");manualIds.add(row.id);
  jsonRecord(row.payload,"Manual history payload");
 }
 if(data.preferences!==null){check(isRecord(data.preferences),"Invalid saved preferences.");jsonRecord(data.preferences.weights,"Scoring preferences");}
 return data as unknown as VaultBackup;
}
