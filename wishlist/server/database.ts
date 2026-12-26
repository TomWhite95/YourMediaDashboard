// A small promise-based wrapper around Node's built-in SQLite, with the prepare/bind/first/all/run/batch calls the routes use.
import {DatabaseSync,type SQLInputValue} from "node:sqlite";
export type Result<T=Record<string,unknown>>={results:T[];meta:{changes:number}};
const SCHEMA=`
CREATE TABLE IF NOT EXISTS preferences (owner text PRIMARY KEY NOT NULL, weights text NOT NULL);
CREATE TABLE IF NOT EXISTS steam_index_credentials (owner text PRIMARY KEY NOT NULL, encrypted_key text NOT NULL, updated integer NOT NULL);
CREATE TABLE IF NOT EXISTS tracked_games (owner text NOT NULL, id text NOT NULL, app_id integer, payload text NOT NULL, updated integer NOT NULL, PRIMARY KEY(owner,id));
CREATE UNIQUE INDEX IF NOT EXISTS tracked_owner_app ON tracked_games (owner,app_id);
CREATE TABLE IF NOT EXISTS manual_history (owner text NOT NULL, id text NOT NULL, payload text NOT NULL, updated integer NOT NULL, PRIMARY KEY(owner,id));
CREATE TABLE IF NOT EXISTS vault_auth (id integer PRIMARY KEY NOT NULL, owner text NOT NULL, salt text NOT NULL, password_hash text NOT NULL, updated integer NOT NULL);
CREATE TABLE IF NOT EXISTS vault_sessions (token_hash text PRIMARY KEY NOT NULL, expires integer NOT NULL);
CREATE TABLE IF NOT EXISTS vault_rate (bucket text PRIMARY KEY NOT NULL, window integer NOT NULL, attempts integer NOT NULL);
CREATE TABLE IF NOT EXISTS vault_ready (id integer PRIMARY KEY NOT NULL, confirmed integer NOT NULL);`;
export class Statement{
 constructor(private db:DatabaseSync,private sql:string,private values:SQLInputValue[]=[]){}
 bind(...values:unknown[]){return new Statement(this.db,this.sql,values.map(v=>v===undefined?null:typeof v==="boolean"?Number(v):v as SQLInputValue))}
 execute<T>():Result<T>{
  const statement=this.db.prepare(this.sql);
  // Statements that return columns (SELECT, RETURNING) are read; the rest are run.
  if(statement.columns().length)return {results:statement.all(...this.values) as T[],meta:{changes:0}};
  return {results:[],meta:{changes:Number(statement.run(...this.values).changes)}};
 }
 async all<T=Record<string,unknown>>(){return this.execute<T>()}
 async run<T=Record<string,unknown>>(){return this.execute<T>()}
 async first<T=Record<string,unknown>>():Promise<T|null>{return this.execute<T>().results[0]??null}
}
export class Database{
 private db:DatabaseSync;
 constructor(file:string){this.db=new DatabaseSync(file);this.db.exec("PRAGMA journal_mode=WAL;PRAGMA busy_timeout=10000;"+SCHEMA)}
 prepare(sql:string){return new Statement(this.db,sql)}
 async batch<T=Record<string,unknown>>(statements:Statement[]):Promise<Result<T>[]>{
  this.db.exec("BEGIN IMMEDIATE");
  try{const out=statements.map(s=>s.execute<T>());this.db.exec("COMMIT");return out}catch(e){this.db.exec("ROLLBACK");throw e}
 }
 close(){this.db.close()}
}
