// Everything the routes need from their host: a database, two secrets, and the current request.
import {AsyncLocalStorage} from "node:async_hooks";
import type {Database} from "./database";
export const env:{DB?:Database;STEAM_INDEX_API_KEY?:string;STEAM_INDEX_KEY_ENCRYPTION_SECRET?:string;GAMEVAULT_AUTH_PEPPER?:string}={};
export const current=new AsyncLocalStorage<{headers:Headers;local:boolean}>();
export const requestHeaders=()=>current.getStore()?.headers??new Headers();
/** True only for a browser on this PC, not for visitors arriving through a tunnel. */
export const isLocalVisitor=()=>current.getStore()?.local===true;
