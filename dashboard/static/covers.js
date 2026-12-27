/* Your Media Dashboard: the shape of covers, and what happens to a picture of another shape. The picture files are never changed. See covers.py. */
'use strict';
const COVER_SHAPES={poster:['Poster','600 × 900. The usual one',600,900],tall:['Tall','660 × 930',660,930],square:['Square','1024 × 1024. Good for albums',1024,1024],wide:['Wide','920 × 430. Like Steam’s store (460 × 215)',920,430]};
const COVER_FITS={stretch:['Stretch','Pulled into shape. As it has always been'],crop:['Crop','Fills the frame, and cuts off what sticks out'],blur:['Fill and blur','The whole picture, with a blurred copy around it']};
// null: nothing chosen for this library, so covers look the way they always have.
const coverLook=type=>{const c=state.profile?.covers||{};return c[type]||c.all||null};
const coverSize=look=>!look?[600,900]:look.shape==='custom'?[look.w,look.h]:COVER_SHAPES[look.shape].slice(2);
function coverFrame(type,look=coverLook(type)){  // {cls, css} for whatever holds a cover
 if(!look)return {cls:'',css:''};const [w,h]=coverSize(look),r=w/h;return {cls:` cv cv-${look.fit}${r>1.35?' cv-wide':''}`,css:` style="--cr:${+r.toFixed(4)}"`};
}
function coverPicture(src,alt,type,cls='',look=coverLook(type)){
 const f=coverFrame(type,look),img=(c,extra)=>`<img src="${H(src)}" ${extra} class="${c}" loading="lazy">`;
 return look?.fit==='blur'?`<span class="${cls} cv-stack${f.cls}"${f.css}>${img('cv-back','alt="" aria-hidden="true"')}${img('cv-main',`alt="${H(alt)}"`)}</span>`:`<img src="${H(src)}" alt="${H(alt)}" class="${cls}${f.cls}"${f.css} loading="lazy">`;
}
const cover=(i,cls='')=>i.cover?coverPicture(i.cover,'Cover artwork for '+i.title,i.type,cls):null;
const coverHint=type=>{const [w,h]=coverSize(coverLook(type)),fit=coverLook(type)?.fit||'stretch';return `JPG, PNG, WebP or GIF. ${{stretch:`Other sizes are stretched to fit ${w} × ${h}.`,crop:`Other sizes are cropped to ${w} × ${h}.`,blur:'Any size: what’s left over is filled with a blurred copy.'}[fit]}`};

// ---- Settings, Look
let coverFor='all';
function coverSettings(){
 const mine=state.profile.covers||{},look=mine[coverFor]||(coverFor==='all'?{shape:'poster',fit:'stretch'}:mine.all||{shape:'poster',fit:'stretch'}),own=coverFor!=='all'&&!!mine[coverFor],[w,h]=coverSize(look);
 const some=state.items.filter(i=>i.cover&&(coverFor==='all'||i.type===coverFor)).slice(0,4),box=r=>`<i class="cv-shape" style="width:${Math.round(Math.min(36*r,58))}px;height:${Math.round(Math.min(36,58/r))}px;margin-top:${36-Math.round(Math.min(36,58/r))}px"></i>`;
 return `<p>Choose the shape of your covers. Your pictures stay as they are, so you can change this back at any time.</p>
 <label class="import-type">For <select id="cover-for"><option value="all">All libraries</option>${Object.entries(names).map(([k,n])=>`<option value="${k}" ${coverFor===k?'selected':''}>Only ${H(n)}${mine[k]?' (its own)':''}</option>`).join('')}</select></label>
 <p class="tick-title">Shape</p><div class="guide-cards cv-shapes" role="radiogroup" aria-label="Shape">${Object.entries({...COVER_SHAPES,custom:['Your own size','Width and height',look.shape==='custom'?w:3,look.shape==='custom'?h:4]}).map(([k,[n,t,a,b]])=>`<label class="guide-card"><input type="radio" name="cover-shape" value="${k}" ${look.shape===k?'checked':''}>${box(a/b)}<b>${n}</b><span>${t}</span></label>`).join('')}</div>
 ${look.shape==='custom'?`<form id="cover-size" class="cv-own"><label>Width <input type="number" name="w" min="50" max="4000" value="${w}" required></label><span aria-hidden="true">×</span><label>Height <input type="number" name="h" min="50" max="4000" value="${h}" required></label><button class="button button-outline" type="submit">Use it</button><div class="field-error" role="alert"></div></form>`:''}
 <p class="tick-title">A picture with another shape</p><div class="guide-cards three" role="radiogroup" aria-label="How pictures fit">${Object.entries(COVER_FITS).map(([k,[n,t]])=>`<label class="guide-card"><input type="radio" name="cover-fit" value="${k}" ${look.fit===k?'checked':''}><b>${n}</b><span>${t}</span></label>`).join('')}</div>
 ${some.length?`<p class="tick-title">On your own covers</p><div class="cv-try">${some.map(i=>`<div class="media-poster cv cv-${look.fit}" style="--cr:${+(w/h).toFixed(4)}">${coverPicture(i.cover,i.title,i.type,'',look)}</div>`).join('')}</div>`:''}
 ${names.games?'<p class="small muted">SteamGridDB has pictures of its own in the first four shapes, and looking for a cover there asks for yours. Covers that come with a Steam import do the same for Wide.</p>':''}
 ${own||coverFor==='all'&&mine.all?`<button type="button" class="button button-outline" data-cover-reset>${own?'Same as my other libraries':'Back to how it was'}</button>`:''}`;
}
const paintCovers=()=>{const box=$('#cover-look');if(box)box.innerHTML=coverSettings()};
async function saveCovers(look){const all={...state.profile.covers};look?all[coverFor]=look:delete all[coverFor];applyProfile(await api('/profile',{method:'POST',body:JSON.stringify({covers:all})}));paintCovers()}
document.addEventListener('change',e=>{
 const t=e.target;if(t.id==='cover-for'){coverFor=t.value;paintCovers();$('#cover-for')?.focus();return}
 if(t.name!=='cover-shape'&&t.name!=='cover-fit')return;
 const was=state.profile.covers?.[coverFor]||state.profile.covers?.all||{shape:'poster',fit:'stretch'},[w,h]=coverSize(was),look={...was,[t.name.slice(6)]:t.value};if(look.shape==='custom'){look.w=w;look.h=h}
 saveCovers(look).then(()=>document.querySelector(`[name="${t.name}"][value="${t.value}"]`)?.focus()).catch(x=>toast(x.message,true));
});
document.addEventListener('submit',e=>{
 if(e.target.id!=='cover-size')return;e.preventDefault();const f=e.target,w=+f.w.value,h=+f.h.value,say=f.querySelector('.field-error');
 if(!(w/h>=.25&&w/h<=4)){say.textContent='One side can be at most four times the other.';return}
 busyButton(f.querySelector('button'),async()=>{await saveCovers({...state.profile.covers[coverFor],shape:'custom',w,h});toast('Covers are '+w+' × '+h+' now')});
});
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-cover-reset]');if(b)busyButton(b,()=>saveCovers(null))});
