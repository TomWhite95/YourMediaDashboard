'use strict';
// My achievement pop-ups and the G bar take turns. A pop-up shows the score itself, so the bar only has a turn when it couldn't, or when points came without one.
// Only the order of things lives here. Windows, sounds and settings are main.js's, so this can be tested on its own.

// ------------------------------------------------------------------ the layout
// NEW is what everyone starts with. OLD is how it looked before 4.1. Since 5.0, whoever still had that is moved over once, and can go back.
// Whoever chose for themselves in 4.1 (layout 3) keeps their choice.
const NEW = { badgeAutoHide: 'fullscreen', badgeDock: true, barComes: false, badgeCorner: 'bottom-centre', badgePos: null, toastCorner: 'bottom-centre', toastSeconds: 8, toastMany: false, friendCorner: 'top-left', friendSeconds: 8, friendClear: 0.5, takeTurns: true, edge: 6 };
const OLD = { badgeAutoHide: 'fullscreen', badgeDock: false, barComes: true, badgeCorner: 'top-right', badgePos: null, toastCorner: 'top-right', toastSeconds: 15, toastMany: true, friendCorner: 'top-left', friendSeconds: 8, friendClear: 0, takeTurns: false, edge: -1 };
const KEYS = Object.keys(NEW);
// The installer writes a few settings before the first start. A copy that has run writes all of them, and always has these.
const ranBefore = saved => !!saved && ['badgeVisible', 'badgeCorner', 'opacity', 'overlayBounds', 'last', 'seenApps', 'setupDone'].some(k => k in saved);
// What to change in a saved file, once. {} when there is nothing to do. layoutNews: say so, the first time.
function moveOver(saved) {
  const calm = saved && saved.barCalm ? {} : { barComes: false, barCalm: true }; // the pop-up shows the score now, so a tucked bar stays tucked
  if (saved && saved.layout >= 3) return calm;
  if (!ranBefore(saved)) return { layout: 3, ...calm };
  const had = { ...OLD, badgeVisible: true, ...saved };
  if (isNew({ ...had, barComes: false })) return { layout: 3, ...calm };
  return { ...switchLayout(had, true), ...calm, badgeVisible: had.badgeVisible !== false, layoutNews: true }; // a bar you had switched off stays off
}
// "Use the new layout", and back again.
function switchLayout(cfg, on) {
  if (on) return { ...NEW, badgeVisible: true, badgeTucked: true, layout: 3, layoutBefore: Object.fromEntries([...KEYS, 'badgeVisible'].map(k => [k, cfg[k]])) };
  const was = cfg.layoutBefore || {}; return { ...Object.fromEntries([...KEYS, 'badgeVisible'].filter(k => k in was).map(k => [k, was[k]])), layout: 3, layoutBefore: null };
}
const isNew = cfg => KEYS.every(k => cfg[k] === NEW[k]) && cfg.badgeVisible !== false;
const meets = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;

// ------------------------------------------------------------------ whose turn it is
const FADE = 300, LOOK = 600, COUNT = 900, STAY = 4000;
/* io: next()      takes the next pop-up that may be shown now, or null      waiting()  how many are queued, held ones too
       held()      pop-ups wait, because the overlay is open                 shared()   the bar and the pop-up use the same spot
       kept()      the bar belongs on screen now by itself                   allowed()  the bar may be shown at all
       still()     Windows is set not to animate                             left(t)    how much longer a pop-up stays, in ms. It can grow: a joke that came in late
       told(t)     it showed the new score                                   gap()      how long it takes to slide away
       stays()     how long the bar stays after it has counted, in seconds
       away()      take the bar's lip off the screen too, true when it was there
   pop(t|null) show this one, or take it away    bar(on, ms)  fade it    draw(score, {count, plus})    real()  the score as it is now */
function createTurns(io, clock = { set: setTimeout, clear: clearTimeout }) {
  // due: something I earned still has to be counted. test: {from, to} of "Show a test pop-up", which never touches the real score.
  let step = 'rest', timer = null, live = null, from = null, to = null, due = false, key = null, test = null, drawn = null, barOn = false, told = false;
  const fade = () => io.still() ? 0 : FADE, gone = () => io.still() ? 0 : FADE + 50, stay = () => (io.still() ? 0 : COUNT) + (io.stays ? io.stays() * 1000 : STAY);
  const stop = () => { clock.clear(timer); timer = null; };
  const go = (name, ms, then) => { stop(); step = name; timer = clock.set(() => { timer = null; then(); }, ms); };
  const bar = on => { if (on !== barOn) { barOn = on; io.bar(on, fade()); } };
  const draw = (score, how) => { drawn = score; io.draw(score, how || {}); };
  const count = (score, plus) => draw(score, { count: !io.still(), plus: plus > 0 ? plus : 0 });
  const same = (a, b) => !!a && !!b && a.href === b.href;
  const gain = (a, b) => Math.round((b.earned - a.earned) * 1000) / 1000;
  const after1 = () => io.shared() || !io.kept();          // the bar counts after the pop-up. Otherwise it is on screen in a spot of its own and counts there

  function begin(t) {
    if (!from) from = drawn;
    const lip = io.shared() && !!io.away && io.away();
    if (io.shared() && (barOn || lip)) { bar(false); go('clear', gone(), () => pop(t)); } else pop(t);
  }
  function pop(t) {
    live = t;
    if (t.test) { test = t.test; if (!after1()) { draw(test.from); count(test.to, gain(test.from, test.to)); } }
    else if (!t.note) { due = true; key = t.key || key; }
    io.pop(t); go('pop', Math.max(50, io.left(t)), over);
  }
  function over() { const more = live ? io.left(live) : 0; if (more > 60) return go('pop', more, over); popped(); }
  // The next one takes its place straight away. After the last one, the bar has its turn.
  function popped() { if (live && !live.note) told = io.told(live); const t = io.next(); if (t) return pop(t); live = null; io.pop(null); go('gap', io.gap(), next); }
  function next() {
    const t = io.next(); if (t) return pop(t);
    if (!after1() || (told && (due || test))) { told = due = false; test = null; return rest(); }   // the pop-up has said it
    if (due && test) test = null;                           // a real one matters more than the test
    if (io.waiting() || !(due || test) || (io.held() && !io.kept() && !test)) return rest();   // the others come when the overlay closes, and the bar after them
    show();
  }
  function rest() { stop(); step = 'rest'; if (!due) forget(); bar(io.kept()); }
  function forget() { from = to = key = test = null; due = false; const now = io.real(); if (drawn !== now) draw(now); }
  // The bar's turn: the old score first, then the new one.
  function show() {
    const real = io.real(), a = test ? test.from : from, b = test ? test.to : to || (same(from, real) ? real : null);
    if (!io.allowed() || !a || !b || (!test && key && a.href !== key)) { due = false; return rest(); }   // nothing true to show, such as Steam news about a guide that isn't open
    const seen = barOn; if (a !== drawn) draw(a);
    bar(true); go('bar', seen ? 0 : fade() + LOOK, () => {
      count(b, gain(a, b)); if (!test) { from = to = key = null; due = false; }
      go('stay', stay(), leave);
    });
  }
  function leave() {
    if (test) { test = null; due = !!from && !!to && gain(from, to) > 0; if (!due) from = to = null; }   // earned something during the test: that comes next
    if (io.kept()) return rest();
    bar(false); go('leave', gone(), rest);
  }

  return {
    // Something may be ready: a pop-up came in, or the overlay closed. Called often.
    kick() {
      if (step !== 'rest' && step !== 'bar' && step !== 'stay') return;
      const t = io.next();
      if (t) { if (test) { test = null; if (!from) from = io.real(); } return begin(t); }
      if (step === 'rest' && due && !io.waiting() && (!io.held() || io.kept())) show();
    },
    // The score changed (or another guide was opened). now: the new one. before: the one it replaces. gained: points earned since the last look.
    score(now, before, gained) {
      const busy = ['clear', 'pop', 'gap', 'bar'].includes(step) || io.waiting() > 0 || due;
      if (test || (busy && after1())) { if (!from) from = test ? before : drawn; if (same(from, now)) to = now; return; }
      if (step === 'stay') { if (gained > 0) { count(now, gained); go('stay', stay(), leave); } else draw(now); return; }
      if (gained > 0 && step === 'rest' && !io.kept() && io.allowed()) { if (!from) from = before; to = now; due = true; return; }   // points without a pop-up: kick() shows the bar
      if (gained > 0 && barOn) count(now, gained); else draw(now);
    },
    // A setting, or the game in front, changed: is the bar still where it belongs?
    look() {
      if (step === 'rest' || (!io.shared() && (step === 'pop' || step === 'gap'))) bar(io.kept());
      else if ((step === 'bar' || step === 'stay') && !io.allowed()) this.hide();
    },
    // The shortcut, pressed while the bar is up: gone now, and back with the next achievement.
    hide() {
      if (step === 'clear' || step === 'pop' || step === 'gap') { if (!io.shared()) bar(false); return; }   // a pop-up has the spot
      due = false; from = to = key = test = null; bar(false); go('leave', gone(), rest);
    },
    // One pop-up closed by hand, or everything cleared.
    drop(uid) {
      if (uid !== undefined) { if (live && live.uid === uid) popped(); return; }
      stop(); if (live) { live = null; io.pop(null); } due = false; step = 'rest'; forget(); bar(io.kept());
    },
    start(on) { stop(); step = 'rest'; live = null; due = false; from = to = key = test = null; barOn = !!on; drawn = io.real(); },
    get step() { return step; }, get live() { return live; }, get barOn() { return barOn; }, get drawn() { return drawn; }, get due() { return due; },
  };
}
module.exports = { NEW, OLD, moveOver, ranBefore, switchLayout, isNew, meets, createTurns, FADE, LOOK, COUNT, STAY };
