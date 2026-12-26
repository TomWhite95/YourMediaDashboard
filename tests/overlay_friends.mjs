// Used by test_overlay.py: runs the overlay's friend polling against a real dashboard.
import {createRequire} from 'node:module'; import {tmpdir} from 'node:os'; import {join} from 'node:path';
const {createFriends}=createRequire(import.meta.url)('../overlay/src/friends.js');
const [url,cookie]=process.argv.slice(2),news=[];
const f=createFriends({getSession:()=>({fetch:(u,o)=>fetch(u,{...o,headers:{...o.headers,cookie}})}),getCfg:()=>({url,friendEnabled:true}),storePath:join(tmpdir(),'seen-'+process.pid+'.json'),withTimeout:p=>p,onNew:n=>news.push(...n),onStatus:()=>{}});
await f.poll(); console.log(JSON.stringify({status:f.status(),news}));
for await(const _ of process.stdin){ await f.poll(); console.log(JSON.stringify({status:f.status(),news})); break }
f.resetSeen(); process.exit(0);
