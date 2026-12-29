'use strict';
// Which games may be paused while the overlay is open. None, until you turn it on for one. A paused online game gets
// disconnected, and pausing something with anti-cheat can look like cheating, so those can't be turned on at all.
const { exeName } = require('./games');

const exes = list => [...new Set((Array.isArray(list) ? list : []).map(exeName).filter(Boolean))].slice(-300);

// The settings as they were read. Until 5.0.3 it was one switch for every game: that's off now, and Settings says so once.
function tidy(cfg) {
  const out = { pauseGames: exes(cfg.pauseGames), pauseNever: exes(cfg.pauseNever), pauseNote: cfg.pauseNote === true || cfg.freezeGame === true };
  out.pauseGames = out.pauseGames.filter(x => !out.pauseNever.includes(x));
  delete cfg.freezeGame; delete cfg.freezeExclude;
  return Object.assign(cfg, out);
}
const on = (cfg, exe) => cfg.pauseGames.includes(exeName(exe)) && !cfg.pauseNever.includes(exeName(exe));
function turn(cfg, exe, yes) {
  exe = exeName(exe); if (!exe) return false;
  cfg.pauseGames = exes([...cfg.pauseGames.filter(x => x !== exe), ...(yes && !cfg.pauseNever.includes(exe) ? [exe] : [])]); cfg.pauseNote = false;
  return on(cfg, exe);
}
// It has anti-cheat: remembered, and switched off again if it was on.
function never(cfg, exe) { exe = exeName(exe); if (!exe || cfg.pauseNever.includes(exe)) return false; cfg.pauseNever = exes([...cfg.pauseNever, exe]); cfg.pauseGames = cfg.pauseGames.filter(x => x !== exe); return true; }
// What Settings lists: the game you're in, the ones that are on, then the ones played lately.
function rows(cfg, now, skip = () => false) {
  now = exeName(now);
  return exes([now, ...cfg.pauseGames, ...cfg.seenApps]).filter(x => x === now ? !skip(x) : cfg.pauseGames.includes(x) || !skip(x)).map(exe => { const link = Object.prototype.hasOwnProperty.call(cfg.gameLinks || {}, exe) && cfg.gameLinks[exe];
    return { exe, title: link && !(link.games && link.games.length > 1) ? link.title : '', on: on(cfg, exe), never: cfg.pauseNever.includes(exe), now: exe === now }; });
}
module.exports = { tidy, on, turn, never, rows };
