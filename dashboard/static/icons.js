/* Your Media Dashboard: the icons in your own colours. The drawing is an SVG in the colours you chose; it's drawn here at every size
   that a browser tab, a phone and a Windows shortcut want, and icons.py keeps the result. */
'use strict';
let iconsBusy='';
async function drawIcons(){
 const want=state.profile.icon;if(!want?.key||want.ready||iconsBusy===want.key)return;iconsBusy=want.key;
 try{
  const image=new Image();image.src='/static/favicon.svg?v='+want.key+'-'+Date.now();await image.decode();
  const pictures={};for(const size of want.sizes){const canvas=document.createElement('canvas');canvas.width=canvas.height=size;canvas.getContext('2d').drawImage(image,0,0,size,size);pictures[size]=canvas.toDataURL('image/png')}
  const r=await api('/profile/icons',{method:'POST',body:JSON.stringify({key:want.key,pictures})});
  if(r.icon.key===state.profile.icon.key){state.profile.icon=r.icon;showIcons()}
 }catch{}finally{iconsBusy=''}
}
// A new address for each, or the browser keeps showing the old one.
function showIcons(){
 const v=state.profile.icon?.key||'original';
 document.querySelectorAll('link[rel="icon"],link[rel="apple-touch-icon"],.logo-mark img,.brand-symbol img').forEach(el=>{const k=el.tagName==='LINK'?'href':'src',[path,rest='']=el.getAttribute(k).split('?'),q=new URLSearchParams(rest);q.set('v',v+'-'+Date.now().toString(36));el[k]=path+'?'+q});
}
let iconKey=null;
function iconsFollow(){const k=state.profile.icon?.key;if(k===undefined)return;if(iconKey!==null&&iconKey!==k)showIcons();iconKey=k;drawIcons()}
const iconNote=()=>`<p class="small muted">Your icons follow: this browser tab, the desktop shortcut, and your phone. An Android phone offers the new one as an update after a while. On an iPhone, delete the icon from your Home Screen and add it again.</p>`;
