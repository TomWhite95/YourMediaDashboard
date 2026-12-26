'use strict';
// Decides when Your Overlay offers its first-time setup. Kept free of Electron so it can be tested on its own.
// Full-screen programs that are not games: watching a film should not bring up "Set me up".
const NOT_GAMES = new Set(['desktop', 'explorer.exe', 'searchhost.exe', 'startmenuexperiencehost.exe', 'shellexperiencehost.exe', 'lockapp.exe', 'applicationframehost.exe',
  'chrome.exe', 'msedge.exe', 'msedgewebview2.exe', 'firefox.exe', 'brave.exe', 'opera.exe', 'vivaldi.exe', 'arc.exe',
  'vlc.exe', 'mpc-hc64.exe', 'mpc-hc.exe', 'mpv.exe', 'wmplayer.exe', 'video.ui.exe', 'microsoft.media.player.exe', 'plex.exe', 'netflix.exe', 'spotify.exe', 'obs64.exe',
  'powerpnt.exe', 'acrobat.exe', 'code.exe', 'devenv.exe', 'windowsterminal.exe', 'mstsc.exe', 'teams.exe', 'ms-teams.exe', 'zoom.exe', 'discord.exe', 'slack.exe',
  'steam.exe', 'steamwebhelper.exe', 'epicgameslauncher.exe', 'galaxyclient.exe', 'yourmediadashboard.exe', 'your overlay.exe']);
const isGame = f => !!(f && f.fullscreen && f.exe && !NOT_GAMES.has(String(f.exe).toLowerCase()));
// Copies from before 1.4 have no setupDone: one that has already been used with a guide or a game is set up.
const alreadyUsed = saved => !!(saved && (saved.setupDone === true || (saved.setupDone === undefined && (saved.last || (saved.seenApps || []).length))));
const shouldOffer = ({ done, later, f }) => !done && !later && isGame(f);
// One guide, one name. The dashboard's guide page and the guide's own file inside it (whose address changes every time it is
// opened) are the same guide: treated as two, the first tick after opening looked like old news and never popped up.
const guideKey = href => String(href || '').replace(/\/walkthrough-files\/(\d+)\/[^/]+\/.*$/, '/walkthrough/$1');
module.exports = { isGame, alreadyUsed, shouldOffer, guideKey };
