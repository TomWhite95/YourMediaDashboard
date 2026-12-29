/* Your Media Dashboard: the emoji and signs the dashboard picks itself, in one list, so the same thing looks the same everywhere.
   Emoji you picked yourself, for a category or a library, come from your own settings. Loaded first. */
'use strict';
const MARKS={
 // the menu
 home:'🏠',friends:'👥',trophy:'🏆',flag:'👑',past:'🕰️',wish:'🎁',guides:'📝',games:'🎮',books:'📖',movies:'🎬',shows:'📺',label:'🏷️',add:'➕',help:'❓',settings:'⚙️',report:'✉️',
 // the top of the page
 menu:'☰',shield:'⛨',phone:'📱',moon:'🌙',sun:'☀️',
 // small signs next to words
 plus:'＋',tag:'◈',clock:'◷',spark:'✦',warn:'⚠',lock:'🔒',power:'⏻',grid:'▦',list:'☷',crown:'♛',dice:'🎲',like:'👍',
 // settings, and ways to do something
 switches:'🎛️',palette:'🎨',image:'🖼️',user:'👤',update:'⬆️',archive:'🗄️',plug:'🔌',flask:'🧪',news:'📰',cards:'🗂️',inbox:'📥',sparkles:'✨',tool:'🧹',info:'🌿',learn:'🧠',bug:'🐞',bulb:'💡',file:'📄',hammer:'🛠️',stack:'📚',style:'📖',medal:'🏅',
 // what you're in the mood for
 sofa:'🛋️',compass:'🧭',timer:'⏱️',mountain:'🏔️',burst:'💥',ghost:'👻',scroll:'📜',laugh:'😂',finish:'🏁'};
const mark=name=>MARKS[name]?`<span class="mark" aria-hidden="true">${MARKS[name]}</span>`:'';
// A library's own icon: these for the ones that come with the dashboard, and the emoji you chose for one of your own.
const typeMark=type=>typeof emoji==='object'&&emoji[type]?H(emoji[type]):mark(type)||mark('games');
for(const at of document.querySelectorAll('[data-mark]'))at.textContent=MARKS[at.dataset.mark]||'';
