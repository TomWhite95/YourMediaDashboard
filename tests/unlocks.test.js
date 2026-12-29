// How Your Overlay hears of a Steam unlock from the dashboard. Run: node --test tests/unlocks.test.js
'use strict';
const {test}=require('node:test'),assert=require('node:assert'),{createSteam}=require('../overlay/src/steam.js');
const later=ms=>new Promise(r=>setTimeout(r,ms));
/** answers: what the dashboard says each time, or a promise of it. */
function overlay(answers){const asked=[],got=[];const s=createSteam({getCfg:()=>({url:'http://localhost:1/x'}),withTimeout:p=>p,guideKey:u=>u,onNew:n=>got.push(n),getSession:()=>({fetch:async url=>{asked.push(url);const a=await answers.shift();if(!a)return new Promise(()=>{});return{ok:!a.status,json:async()=>a}}})});return{s,asked,got}}
const one={n:4,id:'lamp-1',title:'Lamplighter',item:7};
test('waits with the dashboard, and shows it the moment it answers',async()=>{
 let say;const {s,asked,got}=overlay([{last:3,news:[],waits:true},new Promise(r=>say=r)]);s.start();await later(400);assert.deepEqual(asked.map(u=>u.split('?')[1]),['after=-1&wait=1','after=3&wait=1']);assert.equal(got.length,0);
 say({last:4,news:[one],waits:true});await later(20);assert.deepEqual(got.map(n=>[n.id,n.key]),[['lamp-1','http://localhost:1/walkthrough/7']]);await later(400);assert.equal(asked.length,3);assert.match(asked[2],/after=4&/)});
test('an older dashboard, one that is off, or a login page is not asked over and over',async()=>{for(const a of [{last:3,news:[]},{status:401},{}]){const {s,asked}=overlay([a,a,a]);s.start();await later(1200);assert.equal(asked.length,1)}setTimeout(()=>process.exit(),50).unref()});
