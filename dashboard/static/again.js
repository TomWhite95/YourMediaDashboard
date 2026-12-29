/* Starting a guide again: what the window says. The guide's own page and the dashboard both show it, each in its own window.
   t is what the dashboard knows about this guide: how much is ticked, where its achievements come from, and whether a save is read. */
'use strict';
const Again=(()=>{
 const many=(n,t)=>t.type==='shows'?`${n.toLocaleString()} ${n===1?'episode':'episodes'}`:`${n.toLocaleString()} ${n===1?'thing':'things'}`;
 const day=at=>new Date(at).toLocaleDateString('en-GB',{day:'numeric',month:'long'});
 const steamHow={title:'Resetting them on Steam',lines:['Steam has no button for this. There are programs from other people that can, such as Steam Achievement Manager (SAM).','That isn’t ours, and it isn’t Valve’s. We take no responsibility for it: what you do with it is up to you. It may go against Steam’s rules, and in some games an achievement never unlocks a second time afterwards.','Never use it for a game with anti-cheat, or one you play online.','If you do reset them, do it before you play on. Your dashboard notices by itself: each one ticks here again when you earn it.']};
 const retroHow={title:'Resetting them on RetroAchievements',lines:['The site can do this itself. Sign in there, open Settings, find Reset Game Progress and choose the game.','It takes that game’s achievements and points off your account, so be sure.','Do it before you play on. Your dashboard notices by itself: each one ticks here again when you earn it.'],link:['Open RetroAchievements settings','https://retroachievements.org/settings']};
 function words(t){
  const steam=t.site==='Steam',theirs=t.live?t.theirs:0,own=t.many-theirs,say=[],on=t.save==='on',score=t.score?`, ${t.score.toLocaleString()} G`:'';let choice=null;
  if(theirs&&t.only){
   say.push(`No problem. This unticks ${theirs===1?'the one thing':`all ${many(theirs,t)}`} in this guide${score}.`,`They come from ${t.site}, and ${steam?'Steam keeps them':'they stay unlocked there'}. So they only tick themselves again if you reset them ${steam?'on Steam':'there'} too. Otherwise, tick them by hand.`);
  }else if(theirs){
   say.push(`No problem. This guide has ${many(own,t)} of its own ticked, and ${theirs.toLocaleString()} from ${t.site}. Its own go back to nothing.`);
   choice=[['keep',`Keep the ${theirs.toLocaleString()} from ${t.site} ticked`,`${t.site} still has them`],['wipe','Start those again too',`They untick here, but ${steam?'Steam keeps them':'stay unlocked there'}. They only tick themselves again if you reset them ${steam?'on Steam':'there'} too`]];
  }else say.push(t.many?`No problem. This wipes what’s ticked in this guide: ${many(t.many,t)}${score}.`:'No problem. Nothing is ticked in this guide yet.');
  if(on)say.push('Then start a new game. Your dashboard waits for your next save and carries on by itself, in the background. What your old save says doesn’t count any more.');
  else if(!(theirs&&t.only))say.push(t.type==='shows'?'Then tick the episodes again as you watch them.':'Then tick things again as you go.');
  return {title:'Start again?',say,choice,site:theirs&&t.only?'wipe':'keep',how:theirs?steam?steamHow:retroHow:null,go:t.many?'Wipe it and start again':'Start again',
   small:`Your old progress is kept, in case you change your mind.${t.learns?' So is what was learnt about your save.':''} Your status, dates, notes and rating stay as they are.`};
 }
 const back=t=>({title:'Go back to before?',say:[`This brings back what was ticked on ${day(t.before.at)}: ${many(t.before.many,t)}${t.before.score?`, ${t.before.score.toLocaleString()} G`:''}.`,'What’s ticked now is kept as well, so you can switch back again.'],go:'Go back'});
 return {words,back,many,day};
})();
