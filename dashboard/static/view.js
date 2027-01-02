/* Your Media Dashboard: the window for one thing. Everything in it is a block, and a block only shows when there's something in it.
   In this order: status and stars, facts, dates and hours, how far you are, notes, review, quote, links. Loaded before app.js; it runs once app.js has started. */
'use strict';
// What each fact is called, for each kind of thing. The order here is the order in the window.
const VIEW_FACTS={
 games:{genre:'Genre',platform:'Platform',year:'Year',creator:'Developer',series:'Series',ownership:'Ownership',subscription:'Subscription',cost:'Money spent',installation_size:'Installation size'},
 books:{creator:'Author',genre:'Genre',platform:'Format',year:'Year',length:'Pages',series:'Series',series_number:'Number in series',narrator:'Narrator',listening_platform:'Listened on',ownership:'Ownership'},
 movies:{creator:'Director',genre:'Genre',platform:'Watching on',year:'Year',series:'Series',series_number:'Number in series',ownership:'Ownership'},
 shows:{series_number:'Season',creator:'Network',genre:'Genre',platform:'Watching on',year:'Year',series:'Franchise',ownership:'Ownership'}};
// These have a block of their own, or were never meant to be read.
const VIEW_APART=new Set(['status','date_unknown','rating','quote','notes','review','comments','links','walkthrough_url','episode_guide_url','extra_genre','extra_series','total_minutes','progress_percent','progress','overall_completion','dlc_completed','categories','private','scope','start_date','completed_date','stopped_date','release_date']);
const longDate=v=>/^\d{4}-\d\d-\d\d$/.test(v)?new Date(v+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'}):/^\d{4}-\d\d$/.test(v)?new Date(v+'-15T12:00:00').toLocaleDateString('en-GB',{month:'long',year:'numeric'}):labelDate(v);
function viewFacts(i){
 const a=i.attrs||{},own=isOwn(i.type)?Object.fromEntries((fields[i.type]||[]).map(f=>[f[0],f[1]])):null,names_=own||VIEW_FACTS[i.type]||{},audio=i.type!=='books'||bookFormat(a)==='Audiobook',out=[];
 const skip=k=>VIEW_APART.has(k)||k.startsWith('_')||!audio&&(k==='narrator'||k==='listening_platform')||i.type==='shows'&&k==='series_number'&&!isSeason(a)||k==='length'&&i.type!=='books';
 for(const k of [...Object.keys(names_),...own?[]:Object.keys(a).filter(k=>!(k in names_))]){
  const v=a[k];if(v===undefined||v===null||v===''||v==='0'||skip(k))continue;
  out.push([names_[k]||readable[k]||k.replaceAll('_',' '),k==='platform'&&i.type==='books'?bookFormat(a):/^\d{4}-\d\d-\d\d$/.test(v)?longDate(v):v]);
 }
 // A rating in words, from an old import. The stars say the rest.
 if(a.rating&&numericGameRating(a.rating)===null)out.push(['Rating',a.rating]);
 // Dates, and how long it took
 const done=isCompleted(i),base=statusBase(a.status),raw=Number(a.length),minutes=Number(a.total_minutes),length=raw>0?raw:i.type!=='books'&&minutes>0?minutes/60:0,day=(k,l)=>{if(a[k])out.push([l,longDate(a[k])])};
 day('start_date','Started');day('completed_date','Finished on');day('stopped_date',base==='Abandoned'?'Abandoned on':base==='On Hold'?'On hold since':'Stopped on');day('release_date',String(a.release_date||'')>localDate()?'Comes out':'Came out');
 if(length&&i.type!=='books')out.push([own?.length||(done?'It took':'So far'),own?`${fmt(length)} ${amountUnit(i.type,length)}`:Number.isInteger(length)?`${fmt(length)} ${length===1?'hour':'hours'}`:hoursText(length)]);
 return out;
}
const viewBar=(pct,label)=>`<span class="tick-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}" aria-label="${H(label)}"><i style="width:${pct}%"></i></span>`;
function viewProgress(i){
 if(ownEpisodes(i)){
  const e=i.guide_progress.episodes,next=nextEpisode(i),out=/is available$/.test(next),p=i.guide_progress.next.find(episodeOut),say=out&&p?`${p.n===null?'A special':seasonName(i)?`Episode ${p.n}`:`S${p.s} E${p.n}`} is out`:next;
  return `<div class="view-box"><p class="view-far"><b>${fmt(e.done)} of ${fmt(e.total)} episodes</b><span class="${out?'out':''}">${H(say)}</span></p>${viewBar(e.total?wholePercent(e.done,e.total):0,'Episodes watched')}</div>`;
 }
 const pct=i.type==='games'?gameOverallPercent(i):i.type==='shows'?guidePercent(i,'episodes_pct'):i.type==='books'&&!isCompleted(i)?bookProgress(i.attrs.progress_percent)||null:null;
 return pct===null?'':`<div class="view-guide"><p class="view-far"><span>${i.type==='books'?'Read':'Guide'}</span><span>${pct===100?'Finished':pct+'%'}</span></p>${viewBar(pct,i.type==='books'?'Read':'Guide')}</div>`;
}
function viewLinks(i){
 const all=[...(validUrl(i.attrs.walkthrough_url)?[{label:'Walkthrough',url:validUrl(i.attrs.walkthrough_url)}]:[]),...(validUrl(i.attrs.episode_guide_url)?[{label:'Episode guide',url:validUrl(i.attrs.episode_guide_url)}]:[]),...linkEntries(i.attrs.links)],one=all.filter((l,n)=>all.findIndex(z=>z.url===l.url)===n);
 return one.length?`<p class="view-links">${one.map(l=>externalLink(l.url,l.label,'view-link')).join('')}</p>`:'';
}
function viewItem(id){
 const i=state.items.find(i=>i.id===id);if(!i)return;
 const facts=viewFacts(i),note=(k,label)=>i.attrs[k]?`<div class="view-box"><b>${label}</b><p>${txt(i.attrs[k])}</p></div>`:'',show=i.type==='shows',edit=main=>`<button type="button" class="button button-${main?'primary':'outline'}" data-edit="${i.id}">✎ Edit</button>`;
 const from=state.samples?.includes(i.id)?'A sample entry':i.source_sheet?`Imported from ${i.source_sheet}, row ${i.source_row}`:'';
 // A guide is the main thing to do with a game or a show. Everything else gets changed.
 const main=i.walkthrough_file?`<a class="button button-primary" href="/walkthrough/${i.id}" target="_blank" rel="noopener">${show?'Open episode guide':'Open guide'} ↗</a><button type="button" class="button button-outline danger" data-view-guide-delete="${i.id}">Delete guide</button>`:show?`<button type="button" class="button button-primary" data-make-episodes="${i.id}">＋ Add an episode guide</button>`:'';
 openModal(`<div class="modal view ${i.hero?'has-wall':''}" data-seen="mine:${i.id}" role="dialog" aria-modal="true" aria-labelledby="view-title">${i.hero?`<div class="view-wall"${backdrop(i)}></div>`:''}
 <div class="view-layout"><div class="view-name"><div class="eyebrow">${H(names[i.type].toUpperCase())} / COLLECTION ENTRY</div><h2 id="view-title">${H(i.title)}</h2></div><button type="button" class="close-modal" aria-label="Close" data-close="1">×</button>
 <div class="view-cover">${cover(i,'detail-img')||`<div class="detail-empty">${typeMark(i.type)}</div>`}</div>
 <div class="view-status">${pillRow(i,true)}${gameStars(i.attrs.rating)}</div>
 <div class="view-body">${isPrivate(i)?`<p class="private-line-note">${mark('lock')} Private. Your friends don’t see this entry.</p>`:''}
 ${facts.length?`<dl class="view-facts">${facts.map(([k,v])=>`<div><dt>${H(k)}</dt><dd>${H(v)}</dd></div>`).join('')}</dl>`:''}${viewProgress(i)}${takesBox(i)}${i.type==='games'&&i.walkthrough_file?`<p class="view-dares"><button type="button" class="subtle-link" data-dares-for="${i.id}">Add or change dares</button></p>`:''}${i.type==='games'&&!i.walkthrough_file&&!i.guide_builder?agBox(i):''}${mateBox(i)}${note('notes','Notes')}${note('comments','Comments')}${note('review','Review')}${note('quote','Quote')}${viewLinks(i)}${from?`<p class="small muted">${H(from)}</p>`:''}</div></div>
 <div class="view-foot"><div class="view-small"><button type="button" class="subtle-link danger" data-delete="${i.id}">Delete ${H(lowOne(i.type))}</button>${feature('friends')?`<button type="button" class="subtle-link" data-private="${i.id}" title="${isPrivate(i)?'Linked friends don’t see this entry':'Linked friends can see this entry'}">${isPrivate(i)?mark('eye')+' Show to friends':mark('lock')+' Make private'}</button>${mateButton(i)}`:''}</div><div class="view-main">${edit(!main)}${i.guide_builder?`<a class="button button-${i.walkthrough_file?'outline':'primary'}" href="/builder/${i.id}" target="_blank" rel="noopener">Guide builder ↗</a>`:''}${i.guide_builder&&!i.walkthrough_file?'':main}</div></div></div>`);
 takesFor(id);
}
// Straight to the three choices for this game.
function guideFor(id){
 const i=state.items.find(x=>x.id===id);if(i){closeModal();agPick({item:id})}
}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-guide-for]');if(b)guideFor(+b.dataset.guideFor);const dare=e.target.closest?.('[data-dares-for]');if(dare){closeModal();agAfter(+dare.dataset.daresFor,false)}const gone=e.target.closest?.('[data-view-guide-delete]');if(gone){const id=+gone.dataset.viewGuideDelete;busyButton(gone,async()=>{if(await guideRemove(id)){render();viewItem(id)}})}});
