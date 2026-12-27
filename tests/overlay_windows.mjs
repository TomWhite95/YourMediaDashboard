// The real Windows calls behind game detection. Needs overlay/node_modules, so run it after tools/build.py. Run: node tests/overlay_windows.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
if(process.platform!=="win32"){console.log("Overlay on Windows: skipped, this isn't Windows");process.exit(0)}
const fg=createRequire(import.meta.url)("../overlay/src/foreground.js"),api=fg.load();
assert(api,fg.start(()=>{},()=>[]).error);
const now=api.read();assert.equal(typeof now.exe,"string");assert.equal(typeof now.fullscreen,"boolean");assert.equal(typeof api.title(now.h),"string");assert.equal(api.title(null),"");
const seen=[],run=fg.start(f=>seen.push(f),()=>[]);assert.equal(run.available,true);assert.equal(typeof run.title(),"string");await new Promise(r=>setTimeout(r,1000));run.stop();
console.log("Overlay on Windows: OK",JSON.stringify({exe:now.exe,fullscreen:now.fullscreen,title:api.title(now.h)}));process.exit(0);
