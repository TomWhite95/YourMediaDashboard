/* Your Media Dashboard: notes that only tell you something go away by themselves, ten minutes after you first had them on your screen. Updates,
   things that went wrong, work in progress and an entry you haven't saved stay until you've dealt with them. What a note was about is still on
   its own page. Loaded before the pages that show notes. */
'use strict';
const NOTE_LIFE=10*60*1000;
let notesSeen={},noteTimer=0;const noteEnds={};
try{const kept=JSON.parse(localStorage.getItem('notes-seen')||'{}');if(kept&&typeof kept==='object'&&!Array.isArray(kept))notesSeen=kept}catch{}
const notesKeep=()=>{const now=Date.now();for(const [k,at] of Object.entries(notesSeen))if(!(at>now-60*86400000&&at<=now+60000))delete notesSeen[k];try{localStorage.setItem('notes-seen',JSON.stringify(notesSeen))}catch{}};
// The clock only starts once the page is in front of somebody.
function noteAlive(key){
 if(!notesSeen[key]){if(document.hidden)return true;notesSeen[key]=Date.now();notesKeep();noteNext()}
 return Date.now()-notesSeen[key]<NOTE_LIFE;
}
function noteForget(key){if(key in notesSeen){delete notesSeen[key];notesKeep()}}
// html: one element. ended: what to do besides taking it off the page, once.
function passing(key,html,ended){
 if(!html)return '';if(ended)noteEnds[key]=ended;
 if(!noteAlive(key)){noteOver(key);return ''}
 return html.replace(/^(\s*<[a-z]+)/,`$1 data-note="${H(key)}"`);
}
function noteOver(key){const ended=noteEnds[key];if(ended){delete noteEnds[key];Promise.resolve().then(ended).catch(()=>{})}}
function noteNext(){
 clearTimeout(noteTimer);const now=Date.now(),soon=Object.values(notesSeen).map(at=>at+NOTE_LIFE-now).filter(ms=>ms>0);
 if(soon.length)noteTimer=setTimeout(noteSweep,Math.min(...soon)+50);
}
function noteSweep(){
 for(const el of document.querySelectorAll('[data-note]')){const key=el.dataset.note;if(notesSeen[key]&&!noteAlive(key)&&!el.contains(document.activeElement)){el.remove();noteOver(key)}}
 noteNext();
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)return;for(const el of document.querySelectorAll('[data-note]'))noteAlive(el.dataset.note);noteSweep()});
noteNext();
