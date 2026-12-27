// When Your Overlay offers its first-time setup. Run: node tests/overlay_setup.mjs
import assert from "node:assert/strict";
import {createRequire} from "node:module";
const {leftAlone,isGame,alreadyUsed,shouldOffer,guideKey}=createRequire(import.meta.url)("../overlay/src/setup.js");
const game={fullscreen:true,exe:"ShadowOfMordor.exe"};
assert(isGame(game));assert(!isGame({fullscreen:false,exe:"ShadowOfMordor.exe"}));assert(!isGame({fullscreen:true,exe:"Chrome.exe"}));
for(const exe of ["msedge.exe","Firefox.exe","Netflix.exe","WWAHost.exe","PrimeVideo.exe","vlc.exe","Stremio.exe","kodi.exe"]){assert(!isGame({fullscreen:true,exe}));assert(leftAlone(exe))}
assert(isGame({fullscreen:true,exe:"Chrome.exe"},["chrome.exe"]));assert(!leftAlone("ShadowOfMordor.exe"));assert(!isGame({fullscreen:true,exe:""}));assert(!isGame(null));
assert(shouldOffer({done:false,later:false,f:game}));assert(!shouldOffer({done:true,later:false,f:game}));assert(!shouldOffer({done:false,later:true,f:game}));
assert(!alreadyUsed(null));assert(!alreadyUsed({url:"http://127.0.0.1:8790/",friendEnabled:true}));
assert(alreadyUsed({last:{title:"x"}}));assert(alreadyUsed({seenApps:["a.exe"]}));assert(alreadyUsed({setupDone:true}));assert(!alreadyUsed({setupDone:false,seenApps:["a.exe"]}));
assert.equal(guideKey("http://127.0.0.1:8790/walkthrough-files/9/1798328100-80b2/index.html"),"http://127.0.0.1:8790/walkthrough/9");
for(const same of ["http://127.0.0.1:8790/walkthrough/9","https://example.com/guide.html","file:///C:/guide.html"])assert.equal(guideKey(same),same);
console.log("Overlay setup: OK");
