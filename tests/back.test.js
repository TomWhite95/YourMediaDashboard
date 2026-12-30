// The Back button: dashboard/static/back.js, with a made-up browser history around it. Run: node --test tests/back.test.js
const test=require('node:test'),assert=require('node:assert'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const CODE=fs.readFileSync(path.join(__dirname,'../dashboard/static/back.js'),'utf8'),rest=(ms=5)=>new Promise(r=>setTimeout(r,ms));

function browser(){
 const stack=[{state:null,hash:'#home'}];let at=0,left=0;const on={},observers=[],location={get hash(){return stack[at].hash}};
 const go=n=>setTimeout(()=>{if(at+n<0){left++;return}if(at+n>=stack.length)return;at+=n;(on.popstate||[]).forEach(f=>f())},1);
 const history={get state(){return stack[at].state},get length(){return stack.length},go,back:()=>go(-1),pushState(s,_,u){stack.length=at+1;stack.push({state:structuredClone(s),hash:u||stack[at].hash});at++},replaceState(s,_,u){stack[at]={state:structuredClone(s),hash:u||stack[at].hash}}};
 const told=()=>queueMicrotask(()=>observers.forEach(f=>f()));
 const thing=(...names)=>{const has=new Set(names);return {classList:{contains:n=>has.has(n),add(n){has.add(n);told()},remove(n){has.delete(n);told()}}}};
 const root=thing('hidden'),side=thing(),app=thing();root.seen='';root.form=null;
 class HTMLDialogElement{constructor(){this.open=false;this.isConnected=true;this.heard={}}showModal(){this.open=true}close(){this.open=false;setTimeout(()=>(this.heard.close||[]).forEach(f=>f()),0)}addEventListener(n,f){(this.heard[n]||=[]).push(f)}dispatchEvent(){return !this.stubborn}}
 const w={page:'home',asks:0,shown:[],dialog:()=>new HTMLDialogElement()};
 const document={readyState:'complete',addEventListener(){},querySelector:s=>s==='#modal-root'?root:s==='#sidebar'?side:s==='#app'?app:s==='#sidebar.open'?side.classList.contains('open')?side:null:s==='#modal-root [data-seen]'?root.seen?{dataset:{seen:root.seen}}:null:s==='#entry-form'?root.form:null};
 const show=(seen,form=null)=>{root.seen=seen;root.form=form;root.classList.remove('hidden')},closeModal=()=>{root.seen='';root.form=null;root.classList.add('hidden')};
 const context=vm.createContext({history,location,document,HTMLDialogElement,structuredClone,setTimeout,clearTimeout,queueMicrotask,scrollY:0,scrollTo(){},Event:class{},MutationObserver:class{constructor(f){observers.push(f)}observe(){}},addEventListener:(n,f)=>(on[n]||=[]).push(f),
  closeModal,fromHash:h=>[h.slice(1),''],viewItem:id=>{w.shown.push(id);show('mine:'+id)},openFriendItem(){},
  navigate(page){const from=w.page;w.page=page;context.steps.to('#'+page,page!==from)},
  leaveModal(){if(!root.form?.dataset.touched){closeModal();return Promise.resolve()}w.asks++;w.ask=w.dialog();w.ask.showModal();return new Promise(done=>{w.answer=drop=>{w.ask.close();w.ask.isConnected=false;if(drop)closeModal();done()}})}});
 vm.runInContext(CODE+';globalThis.steps=steps',context);
 return Object.assign(w,{history,show,closeModal,side,go:p=>context.navigate(p),open:()=>!root.classList.contains('hidden'),hash:()=>location.hash,left:()=>left,async back(){history.back();await rest(25)}});
}
const typed=()=>({dataset:{touched:'yes'}});

test('Back closes what is open, and the page stays',async()=>{const b=browser();b.go('games');b.show('mine:5');await rest();await b.back();assert.deepEqual([b.open(),b.page,b.hash()],[false,'games','#games']);await b.back();assert.equal(b.page,'home');await b.back();assert.equal(b.left(),1)});
test('closing with ✕ leaves no step behind',async()=>{const b=browser();b.go('games');b.show('mine:5');await rest();b.closeModal();await rest(25);assert.equal(b.history.state.cover,undefined);await b.back();assert.equal(b.page,'home')});
test('one press, one step: from Edit to the entry, and then to the page',async()=>{const b=browser();b.go('games');b.show('mine:5');await rest();b.show('',{dataset:{}});await rest();assert.equal(b.history.state.cover,2);await b.back();assert.deepEqual([b.open(),b.shown],[true,[5]]);await b.back();assert.deepEqual([b.open(),b.page],[false,'games'])});
test('nothing typed is lost without asking',async()=>{const b=browser();b.go('games');b.show('',typed());await rest();await b.back();assert.deepEqual([b.asks,b.open(),b.page],[1,true,'games']);b.answer(false);await rest(25);assert.equal(b.open(),true);
 await b.back();assert.equal(b.asks,2);await b.back();assert.deepEqual([b.ask.open,b.open()],[false,true]);b.answer(false);await rest(25);await b.back();b.answer(true);await rest(25);assert.deepEqual([b.open(),b.page],[false,'games']);await b.back();assert.equal(b.page,'home')});
test('a browser that skips a step still loses nothing',async()=>{const b=browser();b.go('games');b.show('',typed());await rest();b.history.go(-2);await rest(25);assert.deepEqual([b.open(),b.page,b.hash(),b.asks],[true,'games','#games',1])});
test('a window that leads to another page',async()=>{const b=browser();b.go('games');b.show('mine:5');await rest();b.closeModal();b.go('guides');await rest(25);assert.equal(b.hash(),'#guides');await b.back();assert.equal(b.page,'games');await b.back();assert.equal(b.page,'home')});
test('a page that is opened while a step is on its way out',async()=>{const b=browser();b.go('games');b.show('mine:5');await rest();b.closeModal();await null;await null;b.go('rewind');await rest(25);assert.deepEqual([b.page,b.hash()],['rewind','#rewind']);await b.back();assert.equal(b.page,'games')});
test('the menu on a phone, and small windows',async()=>{const b=browser();b.go('games');b.side.classList.add('open');await rest();await b.back();assert.deepEqual([b.side.classList.contains('open'),b.page],[false,'games']);const d=b.dialog();d.showModal();await rest();assert.equal(b.history.state.cover,1);await b.back();assert.deepEqual([d.open,b.page],[false,'games']);d.showModal();await rest();d.close();await rest(25);await b.back();assert.equal(b.page,'home')});
