'use strict';
// Decides when Your Overlay offers its first-time setup. Kept free of Electron so it can be tested on its own.
// Full-screen programs that are not games, and are left alone from the start: no question, no badge and no pausing over a film.
const BROWSERS = ['chrome.exe', 'msedge.exe', 'msedgewebview2.exe', 'firefox.exe', 'brave.exe', 'opera.exe', 'opera_gx.exe', 'vivaldi.exe', 'arc.exe', 'chromium.exe', 'zen.exe', 'librewolf.exe', 'waterfox.exe', 'floorp.exe',
  'thorium.exe', 'duckduckgo.exe', 'browser.exe', 'whale.exe', 'maxthon.exe', 'iexplore.exe', 'safari.exe', 'palemoon.exe', 'seamonkey.exe'];
const VIDEO = ['netflix.exe', 'wwahost.exe', 'disneyplus.exe', 'disney+.exe', 'primevideo.exe', 'prime video.exe', 'amazon prime video.exe', 'hulu.exe', 'max.exe', 'hbomax.exe', 'now tv player.exe', 'appletv.exe', 'itunes.exe', 'crunchyroll.exe',
  'paramountplus.exe', 'youtube.exe', 'youtube music.exe', 'freetube.exe', 'twitch.exe', 'stremio.exe', 'stremio-shell-ng.exe', 'kodi.exe', 'plex.exe', 'plex htpc.exe', 'plexmediaplayer.exe', 'jellyfinmediaplayer.exe', 'jellyfin media player.exe',
  'jellyfin-desktop.exe', 'emby theater.exe', 'embytheater.exe', 'vlc.exe', 'mpc-hc.exe', 'mpc-hc64.exe', 'mpc-be.exe', 'mpc-be64.exe', 'mpv.exe', 'mpvnet.exe', 'potplayermini.exe', 'potplayermini64.exe', 'smplayer.exe', 'kmplayer.exe', 'kmplayer64.exe',
  'gom.exe', 'wmplayer.exe', 'video.ui.exe', 'microsoft.media.player.exe', 'powerdvd.exe', 'spotify.exe', 'tidal.exe', 'applicationframehost.exe'];
const OTHER = ['desktop', 'explorer.exe', 'searchhost.exe', 'startmenuexperiencehost.exe', 'shellexperiencehost.exe', 'lockapp.exe', 'obs64.exe',
  'powerpnt.exe', 'acrobat.exe', 'code.exe', 'devenv.exe', 'windowsterminal.exe', 'mstsc.exe', 'teams.exe', 'ms-teams.exe', 'zoom.exe', 'discord.exe', 'slack.exe',
  'steam.exe', 'steamwebhelper.exe', 'epicgameslauncher.exe', 'galaxyclient.exe', 'yourmediadashboard.exe', 'your overlay.exe'];
const NOT_GAMES = new Set([...BROWSERS, ...VIDEO, ...OTHER]);
const leftAlone = (exe, allowed) => { exe = String(exe || '').toLowerCase(); return NOT_GAMES.has(exe) && !(allowed || []).includes(exe); };
const isGame = (f, allowed) => !!(f && f.fullscreen && f.exe && !leftAlone(f.exe, allowed));
// Copies from before 1.4 have no setupDone: one that has already been used with a guide or a game is set up.
const alreadyUsed = saved => !!(saved && (saved.setupDone === true || (saved.setupDone === undefined && (saved.last || (saved.seenApps || []).length))));
const shouldOffer = ({ done, later, f, allowed }) => !done && !later && isGame(f, allowed);
// One guide, one name. The dashboard's guide page and the guide's own file inside it (whose address changes every time it is
// opened) are the same guide: treated as two, the first tick after opening looked like old news and never popped up.
const guideKey = href => String(href || '').replace(/\/walkthrough-files\/(\d+)\/[^/]+\/.*$/, '/walkthrough/$1');
module.exports = { BROWSERS, VIDEO, NOT_GAMES, leftAlone, isGame, alreadyUsed, shouldOffer, guideKey };
