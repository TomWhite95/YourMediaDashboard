/* Your Media Dashboard: the icons the dashboard picks itself, in two styles: emoji, or drawn in the colour of the text. You choose under Settings → Look.
   Both are on the page and the style sheet shows one, so changing it is instant. Emoji you picked yourself, for a category or a library, stay as they are. Loaded first. */
'use strict';
const MARKS={
 // the menu
 home:'🏠',friends:'👥',trophy:'🏆',flag:'👑',past:'🕰️',wish:'🎁',guides:'📝',games:'🎮',books:'📖',movies:'🎬',shows:'📺',label:'🏷️',add:'➕',help:'❓',settings:'⚙️',report:'✉️',
 // the top of the page
 menu:'☰',shield:'⛨',phone:'📱',moon:'🌙',sun:'☀️',
 // small signs next to words
 plus:'＋',tag:'◈',clock:'◷',spark:'✦',warn:'⚠',lock:'🔒',power:'⏻',eye:'👁️',grid:'▦',list:'☷',crown:'♛',dice:'🎲',like:'👍',
 // settings, and ways to do something
 switches:'🎛️',palette:'🎨',image:'🖼️',user:'👤',update:'⬆️',archive:'🗄️',plug:'🔌',flask:'🧪',news:'📰',cards:'🗂️',inbox:'📥',sparkles:'✨',tool:'🧹',info:'🌿',learn:'🧠',bug:'🐞',bulb:'💡',file:'📄',hammer:'🛠️',stack:'📚',style:'📖',medal:'🏅',
 // what you're in the mood for
 sofa:'🛋️',compass:'🧭',timer:'⏱️',mountain:'🏔️',burst:'💥',ghost:'👻',scroll:'📜',laugh:'😂',
 // with a friend
 both:'🤝'};
// The same ones, drawn.
const DRAWN={
 home:'<path d="M3.5 11 12 3.8 20.5 11"/><path d="M5.8 9.4V20h12.4V9.4M9.8 20v-5.6h4.4V20"/>',
 both:'<circle cx="8.8" cy="12" r="5.8"/><circle cx="15.2" cy="12" r="5.8"/>',
 friends:'<circle cx="9" cy="8" r="3.5"/><path d="M2.8 20v-1.2a5 5 0 0 1 5-5h2.4a5 5 0 0 1 5 5V20M15.8 4.8a3.5 3.5 0 0 1 0 6.4M17.6 14.2a5 5 0 0 1 3.6 4.7V20"/>',
 trophy:'<path d="M7 4h10v6a5 5 0 0 1-10 0zM7 5.5H3.8V7A3.5 3.5 0 0 0 7.2 10.5M17 5.5h3.2V7a3.5 3.5 0 0 1-3.4 3.5M12 15v5M8.2 20h7.6"/>',
 flag:'<path d="M5 21V4M5 4.5h13.5L15.7 9l2.8 4.5H5"/>',
 past:'<path d="M3.5 12a8.5 8.5 0 1 0 2.7-6.2L3.5 8.3M3.5 3.8v4.5H8M12 7.5V12l3 2"/>',
 wish:'<path d="M12 20s-8.5-5-8.5-11A4.7 4.7 0 0 1 12 6.5 4.7 4.7 0 0 1 20.5 9c0 6-8.5 11-8.5 11z"/>',
 guides:'<path d="m3.5 6 1.6 1.6L8 4.7M3.5 12.5l1.6 1.6L8 11.2M3.5 19l1.6 1.6L8 17.7M12 6.2h8.5M12 12.7h8.5M12 19.2h8.5"/>',
 games:'<path d="M7.5 7h9a5 5 0 0 1 4.9 4.1l.7 3.9a2.6 2.6 0 0 1-4.6 2.1L16 15H8l-1.5 2.1A2.6 2.6 0 0 1 1.9 15l.7-3.9A5 5 0 0 1 7.5 7z"/><path d="M8 9.5v3M6.5 11h3M15 10h.01M17.5 12h.01"/>',
 books:'<path d="M12 6.5C10 5 7 4.5 3 4.5v13.8c4 0 7 .5 9 2 2-1.5 5-2 9-2V4.5c-4 0-7 .5-9 2zM12 6.5v13.8"/>',
 movies:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M8 5v14M16 5v14M3 9.7h5M3 14.3h5M16 9.7h5M16 14.3h5"/>',
 shows:'<rect x="3" y="7.5" width="18" height="12.5" rx="2.2"/><path d="m8 3.5 4 4 4-4"/>',
 help:'<circle cx="12" cy="12" r="8.7"/><path d="M9.5 9.6a2.6 2.6 0 1 1 3.7 2.3c-.8.4-1.2.9-1.2 1.8M12 16.8h.01"/>',
 settings:'<path d="M3.5 7.5h9.2M17.3 7.5h3.2M3.5 16.5h3.2M11.3 16.5h9.2"/><circle cx="15" cy="7.5" r="2.3"/><circle cx="9" cy="16.5" r="2.3"/>',
 report:'<path d="M4.5 4.5h15a1 1 0 0 1 1 1V15a1 1 0 0 1-1 1H9l-5.5 4.5v-15a1 1 0 0 1 1-1z"/>',
 menu:'<path d="M4 7h16M4 12h16M4 17h16"/>',
 shield:'<path d="M12 3.5 5 6v5.5c0 4.3 2.9 7.4 7 9 4.1-1.6 7-4.7 7-9V6z"/>',
 phone:'<rect x="7" y="2.5" width="10" height="19" rx="2.2"/><path d="M11 18.3h2"/>',
 moon:'<path d="M20 14.3A8.3 8.3 0 0 1 9.7 4a8.3 8.3 0 1 0 10.3 10.3z"/>',
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2.8v2M12 19.2v2M2.8 12h2M19.2 12h2M5.5 5.5l1.4 1.4M17.1 17.1l1.4 1.4M18.5 5.5l-1.4 1.4M6.9 17.1l-1.4 1.4"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 tag:'<path d="M3.5 4.5v7l8.7 8.7a1.6 1.6 0 0 0 2.3 0l5.7-5.7a1.6 1.6 0 0 0 0-2.3l-8.7-8.7h-7z"/><path d="M8 8h.01"/>',
 clock:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.2 2"/>',
 spark:'<path d="M12 3.5l2.1 6.4 6.4 2.1-6.4 2.1L12 20.5l-2.1-6.4L3.5 12l6.4-2.1z"/>',
 warn:'<path d="M12 4 2.8 19.5h18.4zM12 10v4.5M12 17h.01"/>',
 lock:'<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
 power:'<path d="M12 3.5V12M7 6.8a7.5 7.5 0 1 0 10 0"/>',
 eye:'<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.7"/>',
 grid:'<rect x="4" y="4" width="6.5" height="6.5" rx="1.3"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.3"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.3"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.3"/>',
 list:'<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
 crown:'<path d="M4 18.5h16M4.5 15 3.5 7l4.7 3.5L12 4.5l3.8 6L20.5 7l-1 8z"/>',
 dice:'<rect x="4" y="4" width="16" height="16" rx="3.5"/><path d="M8.5 8.5h.01M15.5 8.5h.01M12 12h.01M8.5 15.5h.01M15.5 15.5h.01"/>',
 like:'<path d="M7.5 11v9M3.5 11h4l4-7.5a2 2 0 0 1 2.3 2.3L13 9.5h5.5a2 2 0 0 1 2 2.4l-1.3 6.5a2 2 0 0 1-2 1.6H3.5z"/>',
 palette:'<path d="M12 3.5a8.5 8.5 0 1 0 0 17c1.3 0 1.8-.8 1.8-1.7 0-1.5-1.2-1.8-1.2-2.9s.9-1.7 2-1.7h2.4a3.5 3.5 0 0 0 3.5-3.5c0-4-3.8-7.2-8.5-7.2z"/><path d="M7.5 12h.01M9.5 8h.01M14.5 8h.01"/>',
 image:'<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><circle cx="8.7" cy="9.5" r="1.6"/><path d="m4 17.5 5-4.7 3.5 3 3.2-3.3 4.8 4.5"/>',
 user:'<circle cx="12" cy="8" r="4"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
 update:'<path d="M12 20V5M6 11l6-6 6 6"/>',
 archive:'<rect x="3.5" y="4" width="17" height="5" rx="1.3"/><path d="M5.2 9v11h13.6V9M10 13h4"/>',
 plug:'<path d="M9 3v5M15 3v5M6.5 8h11v3.5a5.5 5.5 0 0 1-11 0zM12 17v4"/>',
 flask:'<path d="M9.5 3.5h5M10.3 3.5v6L5 18.3a1.5 1.5 0 0 0 1.3 2.2h11.4a1.5 1.5 0 0 0 1.3-2.2L13.7 9.5v-6M7.5 15h9"/>',
 news:'<path d="M4 5h13v14.5H5.5A1.5 1.5 0 0 1 4 18zM17 9h3v9a1.5 1.5 0 0 1-3 0M7.5 9h6M7.5 12.5h6M7.5 16h4"/>',
 cards:'<rect x="4" y="7.5" width="12.5" height="13" rx="2"/><path d="M8 4h10.5A1.5 1.5 0 0 1 20 5.5V17"/>',
 inbox:'<path d="M12 3.5v10M8 9.7l4 4 4-4M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/>',
 tool:'<path d="M14.5 6.5a4 4 0 0 1 5-1l-2.7 2.7 1 2 2.2.8a4 4 0 0 1-5.7 2.3L7 20.5a1.9 1.9 0 0 1-2.7 0 1.9 1.9 0 0 1 0-2.7l7.2-7.3a4 4 0 0 1 3-4z"/>',
 info:'<circle cx="12" cy="12" r="8.7"/><path d="M12 11v5.5M12 7.7h.01"/>',
 learn:'<path d="M2.5 9.5 12 5l9.5 4.5L12 14zM6.5 11.5v4.7c3 2.4 8 2.4 11 0v-4.7M21.5 9.5V15"/>',
 bug:'<path d="M8 10.5a4 4 0 0 1 8 0V15a4 4 0 0 1-8 0zM9.5 7 8 4.5M14.5 7 16 4.5M8 12.5H4M20 12.5h-4M8.3 16.5 5 19M15.7 16.5 19 19M8.3 9 5 6.8M15.7 9 19 6.8"/>',
 bulb:'<path d="M9 17.5c0-2-3-3.6-3-7.5a6 6 0 0 1 12 0c0 3.9-3 5.5-3 7.5zM9.8 20.5h4.4"/>',
 file:'<path d="M14 3H7.5A1.5 1.5 0 0 0 6 4.5v15A1.5 1.5 0 0 0 7.5 21h9a1.5 1.5 0 0 0 1.5-1.5V7zM14 3v4h4"/>',
 hammer:'<path d="m13.5 9.5-9 9a1.7 1.7 0 0 0 0 2.3 1.7 1.7 0 0 0 2.3 0l8.7-9.3M11 5.5c2-2 5-2.3 7-1l-2.5 2.5 3.5 3.5 2-2M12.5 7l5 5"/>',
 stack:'<path d="M12 3.5l9 4.5-9 4.5L3 8z"/><path d="M3 12.5l9 4.5 9-4.5"/>',
 sofa:'<path d="M5.5 11V8a2.5 2.5 0 0 1 2.5-2.5h8A2.5 2.5 0 0 1 18.5 8v3M3 12.5a1.8 1.8 0 0 1 3.6 0V14h10.8v-1.5a1.8 1.8 0 0 1 3.6 0V18H3zM5.5 18v2M18.5 18v2"/>',
 compass:'<circle cx="12" cy="12" r="8.7"/><path d="m15.8 8.2-2 5.6-5.6 2 2-5.6z"/>',
 mountain:'<path d="M2.5 19.5 9.5 6l4.2 8 2.3-3.5 5.5 9zM7.6 9.8l2 1.7 1.8-1.7"/>',
 burst:'<path d="m12 2.5 2 5.3 4.9-2.7-2 5.3 5.1 1.6-5.1 2.2 1.8 5-5-2.4L12 21.5l-2-4.7-4.9 2.4 1.8-5L2 12l5.1-1.6-2-5.3L10 7.8z"/>',
 ghost:'<path d="M5 20.5V11a7 7 0 0 1 14 0v9.5l-2.4-2-2.3 2-2.3-2-2.3 2-2.3-2zM9.5 11h.01M14.5 11h.01"/>',
 scroll:'<path d="M7 4h11v13.5a2.5 2.5 0 0 1-2.5 2.5H6a2.5 2.5 0 0 1-2.5-2.5V16H13v1.5a2.5 2.5 0 0 0 2.5 2.5M7 16V4M10 8h5M10 11.5h5"/>',
 laugh:'<circle cx="12" cy="12" r="8.7"/><path d="M7.5 13.5h9a4.5 4.5 0 0 1-9 0zM8.5 9.5h.01M15.5 9.5h.01"/>'};
for(const [name,like] of Object.entries({label:'tag',add:'plus',switches:'settings',sparkles:'spark',style:'guides',medal:'trophy',timer:'clock'}))DRAWN[name]=DRAWN[like];
const markIn=(name,cls='')=>[`<span class="mark${cls}" aria-hidden="true">${MARKS[name]}</span>`,`<svg class="mark${cls}" viewBox="0 0 24 24" aria-hidden="true">${DRAWN[name]}</svg>`];
const mark=name=>MARKS[name]?markIn(name).join(''):'';
// A library's own icon: these for the ones that come with the dashboard, and the emoji you chose for one of your own.
const typeMark=type=>typeof emoji==='object'&&emoji[type]?H(emoji[type]):mark(type)||mark('games');
for(const at of document.querySelectorAll('[data-mark]'))at.innerHTML=mark(at.dataset.mark);
