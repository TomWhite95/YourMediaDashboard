// Bundles Your Wishlist into dist/: one server file (Node built-ins only) and a static page.
import {build} from "esbuild";
import {execFileSync} from "node:child_process";
import {cpSync,mkdirSync,readFileSync,rmSync,writeFileSync,readdirSync,statSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {join,relative,sep} from "node:path";

const root=fileURLToPath(new URL("./",import.meta.url)),at=(...p)=>join(root,...p);
rmSync(at("dist"),{recursive:true,force:true});mkdirSync(at("dist","public"),{recursive:true});

// Every app/api/<name>/route.ts becomes /api/<name>.
const routes=[];
const walk=dir=>{for(const name of readdirSync(dir).sort()){const path=join(dir,name);if(statSync(path).isDirectory())walk(path);else if(name==="route.ts")routes.push(relative(at("app"),dir).split(sep).join("/"))}};
walk(at("app","api"));
const table=routes.map((r,i)=>`import * as r${i} from ${JSON.stringify(at("app",...r.split("/"),"route.ts"))};`).join("\n")+`\nexport const routes={${routes.map((r,i)=>`${JSON.stringify("/"+r)}:r${i}`).join(",")}};`;

await build({entryPoints:[at("server","main.ts")],outfile:at("dist","server.mjs"),bundle:true,platform:"node",format:"esm",target:"node22",logLevel:"warning",
 plugins:[{name:"routes",setup(b){b.onResolve({filter:/^#routes$/},()=>({path:"routes",namespace:"routes"}));b.onLoad({filter:/.*/,namespace:"routes"},()=>({contents:table,resolveDir:root,loader:"ts"}))}}]});
await build({entryPoints:[at("server","client.tsx")],outfile:at("dist","public","app.js"),bundle:true,platform:"browser",format:"esm",target:["chrome109","firefox115","safari16"],minify:true,jsx:"automatic",legalComments:"linked",logLevel:"warning",define:{"process.env.NODE_ENV":'"production"'}});
execFileSync(process.execPath,[at("node_modules","@tailwindcss","cli","dist","index.mjs"),"-i",at("app","globals.css"),"-o",at("dist","public","app.css"),"--minify"],{stdio:"pipe",cwd:root});
// The same colours after dark, worked out by the code the guides use.
const look=new Function("window",readFileSync(at("..","dashboard","static","look.js"),"utf8")+";return window.GuideLook")({});
writeFileSync(at("dist","public","app-dark.css"),look.css(readFileSync(at("dist","public","app.css"),"utf8"),{dark:true})+readFileSync(at("app","dark.css"),"utf8"));
cpSync(at("public"),at("dist","public"),{recursive:true});
cpSync(at("server","index.html"),at("dist","public","index.html"));
writeFileSync(at("dist","package.json"),'{"type":"module"}\n');
console.log("Your Wishlist built: "+routes.length+" routes.");
