// "Report a problem or suggest something": written here, submitted by the person on GitHub.
const REPO='https://github.com/TomWhite95/YourMediaDashboard';
const report={kind:'',title:'',a:'',b:'',facts:true,version:'',opened:false};
try{Object.assign(report,JSON.parse(localStorage.getItem('ymd-report')||'{}'),{opened:false})}catch{}
const reportKeep=()=>{try{localStorage.setItem('ymd-report',JSON.stringify({kind:report.kind,title:report.title,a:report.a,b:report.b,facts:report.facts}))}catch{}};
const reportWhere=()=>{const ua=navigator.userAgent,system=/Windows/.test(ua)?'Windows':/iPhone|iPad/.test(ua)?'iPhone or iPad':/Android/.test(ua)?'Android':/Mac/.test(ua)?'Mac':'another system',m=ua.match(/(Edg|OPR|Firefox|Chrome|Version)\/(\d+)/),name={Edg:'Edge',OPR:'Opera',Version:'Safari'}[m?.[1]]||m?.[1]||'a browser';return `${name}${m?' '+m[2]:''} on ${system}`};
function reportBody(){
 const bug=report.kind==='bug',part=(h,t)=>t.trim()?`**${h}**\n\n${t.trim()}\n\n`:'';
 return (part(bug?'What happens':'What I’d like',report.a)+part(bug?'What I did, and what I expected':'Why, or how it could work',report.b)+(bug&&report.facts?`---\nVersion ${report.version||'?'} · ${reportWhere()}\n`:'')).trim();
}
function reportBox(){
 if(!report.version)api('/status').then(s=>{report.version=s.version;reportPreview()}).catch(()=>{});
 const bug=report.kind==='bug';
 const choice=(k,icon,name,text)=>`<button type="button" class="choice-card ${report.kind===k?'on':''}" data-report-kind="${k}" aria-pressed="${report.kind===k}"><span aria-hidden="true">${icon}</span><b>${name}</b><small>${text}</small></button>`;
 return `<div class="report-choices">${choice('bug',mark('bug'),'Something is broken','It doesn’t work, or not the way it should')}${choice('idea',mark('bulb'),'I have an idea','Something new, or something better')}</div>
 ${!report.kind?'':`<section class="panel make-part"><form id="report-form"><label for="report-title">In one line</label><input id="report-title" maxlength="140" required value="${H(report.title)}" placeholder="${bug?'e.g. The cover search shows nothing':'e.g. Sort books by series'}">
 <label for="report-a">${bug?'What happens?':'What would you like?'}</label><textarea id="report-a" rows="5" maxlength="3000" required>${H(report.a)}</textarea>
 <label for="report-b">${bug?'What did you do, and what did you expect?':'Why, or how could it work?'} <span class="muted">(optional)</span></label><textarea id="report-b" rows="4" maxlength="2000">${H(report.b)}</textarea>
 ${bug?`<label class="tick"><input type="checkbox" id="report-facts" ${report.facts?'checked':''}><span>Add my version and browser. Nothing from my collection.</span></label>`:''}
 <details class="report-preview"><summary>See exactly what is sent</summary><pre id="report-text"></pre></details>
 <p class="small muted"><b>Issues are public.</b> Leave out names, passwords, keys and addresses. Nothing is sent until you submit it on GitHub.</p><div class="field-error" role="alert"></div>
 <button type="submit" class="button button-primary">Continue on GitHub ↗</button>
 <div class="report-next" ${report.opened?'':'hidden'}><p><b>GitHub opened in a new tab.</b> Signed in? Check it and press the button to submit it.</p><p>No account yet? ${ext('https://github.com/signup','Make a free one')}, then come back here and press <b>Continue on GitHub</b> again. Your text is kept. <button type="button" class="subtle-link" data-report-clear>I’ve sent it, clear this</button></p></div></form></section>`}
 <p class="small muted">Want to see what others have asked for? ${ext(REPO+'/issues','All issues')}</p>`;
}
const reportPage=()=>`${heading('Report a bug or suggest something','It goes to the project’s page on GitHub, where it gets read.','✦ — TELL US —')}<div id="report-box">${reportBox()}</div>`;
const reportShow=()=>{const box=$('#report-box');if(box)box.innerHTML=reportBox()};
const reportPreview=()=>{const p=$('#report-text');if(p)p.textContent=`${report.title.trim()||'(no title yet)'}\n\n${reportBody()}`};
document.addEventListener('input',e=>{const k={'report-title':'title','report-a':'a','report-b':'b'}[e.target.id];if(k){report[k]=e.target.value;reportKeep();reportPreview()}});
document.addEventListener('change',e=>{if(e.target.id==='report-facts'){report.facts=e.target.checked;reportKeep();reportPreview()}});
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('report-preview'))reportPreview()},true);
document.addEventListener('click',e=>{
 const b=e.target.closest?.('[data-report-kind]');if(b){report.kind=b.dataset.reportKind;reportKeep();reportShow();$('#report-title')?.focus();return}
 if(e.target.closest?.('[data-report-clear]')){Object.assign(report,{kind:'',title:'',a:'',b:'',facts:true,opened:false});reportKeep();reportShow();toast('Thank you!')}
});
document.addEventListener('submit',async e=>{
 if(e.target.id!=='report-form')return;e.preventDefault();const slot=e.target.querySelector('.field-error');slot.textContent='';
 if(!report.title.trim()||!report.a.trim()){slot.textContent='A title and a few words are enough, but both are needed.';return}
 const address=body=>REPO+'/issues/new?'+new URLSearchParams({title:report.title.trim(),body,labels:report.kind==='bug'?'bug':'enhancement'});
 let url=address(reportBody());
 // GitHub refuses very long addresses, so a long story goes by clipboard.
 if(url.length>7000){try{await navigator.clipboard.writeText(reportBody());url=address('(Paste your text here: it has been copied.)');toast('It’s long, so the text was copied. Paste it on GitHub.')}catch{slot.textContent='That is a bit too long. Shorten it, or put the rest in a comment afterwards.';return}}
 window.open(url,'_blank','noopener,noreferrer');report.opened=true;e.target.querySelector('.report-next').hidden=false;
});
