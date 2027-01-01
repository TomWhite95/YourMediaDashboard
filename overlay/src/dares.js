'use strict';
// Dares, over a game. Your dashboard says when one turns up, or when it's time to ask about one. Here it only waits for its turn, listens for three keys
// while it's up, and passes the answer on. Windows and keys are main.js's, so this can be tested on its own.
const KEYS = { yes: 'Control+Shift+E', swap: 'Control+Shift+R', no: 'Control+Shift+T' };
const PAD = { yes: ['BACK', 'A'], swap: ['BACK', 'B'], no: ['BACK', 'X'] };   // View + A, B and X, as pad.js calls them
const WAIT = 60000, AFTER = 3000, UP = { new: 15000, ask: 15000 }, OLD = 60 * 60000;   // milliseconds: between the achievement and the dare, after anything else that was up, how long it's up, and when it's too late to show
/* io: free()  nothing else is up, and a game is in front     pops()  an achievement is up, or waiting for its turn
           show(dare) / hide()  the card     keys(list | null)  which ones to listen for
       answer(item, what, title) -> {show, dares}             now()                the time     check(item, title, ask) -> is it still waiting for an answer? */
function createDares(io, clock = { set: setTimeout, clear: clearTimeout }, wait = WAIT) {
  let next = null, live = null, calm = 0, popped = 0, timer = null, busy = false;
  const text = (v, most) => String(v || '').replace(/\s+/g, ' ').trim().slice(0, most);
  function clean(n) {
    const d = n && n.dare, c = d && d.now; if (!c || !Number.isInteger(n.item) || !['new', 'ask'].includes(d.show) || !text(c.title, 80) || !text(c.text, 300)) return null;
    return { item: n.item, game: text(n.game, 60), title: text(c.title, 80), text: text(c.text, 300), ask: d.show === 'ask', maybe: !!c.maybe, swap: !!c.swap && d.show !== 'ask', born: io.now() };
  }
  const answers = d => d.ask ? ['yes', 'no'] : d.swap ? ['yes', 'swap', 'no'] : ['yes', 'no'];
  function up(d) { live = d; io.show(d); io.keys(answers(d).map(what => ({ what, key: KEYS[what] }))); clock.clear(timer); timer = clock.set(ignored, d.ask ? UP.ask : UP.new); }
  // Nobody answered. A new one is theirs to do now, and waits in the guide. A question is asked again after the next objective.
  function ignored() { const d = live; down(); if (d && !d.ask) Promise.resolve(io.answer(d.item, 'ignore', d.title)).catch(() => {}); }
  function down() { clock.clear(timer); timer = null; if (!live) return; live = null; calm = io.now(); io.keys(null); io.hide(); }
  return {
    add(n) {
      const d = clean(n), same = x => x && x.item === d.item && x.title === d.title && x.ask === d.ask; if (!d || same(live) || same(next)) return;   // another objective while it waits doesn't put it off
      next = d; popped = io.now(); if (live && live.item === d.item) down();                                                                      // the achievement it came with may still be on its way
    },
    // Called often. Nothing shows until everything else has been gone for a moment.
    tick() {
      const t = io.now(); if (next && next.from === undefined) { if (io.pops()) popped = t; else if (t - popped >= AFTER) next.from = popped; }   // the wait starts when its achievement has gone
      if (!io.free()) { calm = t; if (live && !busy) { const was = live; down(); if (!next) next = was; } return; }   // it comes back afterwards, unless it was answered somewhere else
      if (next && t - next.born > OLD) next = null;
      if (!next || live || busy || next.from === undefined || t - next.from < wait || t - calm < AFTER) return;
      const d = next; busy = true; io.check(d.item, d.title, d.ask).catch(() => false).then(ok => { busy = false; if (next !== d) return; if (!ok) next = null; else if (io.free()) { next = null; up(d); } });
    },
    async press(what) {
      if (!live || busy || !answers(live).includes(what)) return; const d = live; busy = true;
      try {
        const r = await io.answer(d.item, what, d.title), c = what === 'swap' && r && r.show === 'new' && clean({ item: d.item, game: d.game, dare: { ...r.dares, show: 'new' } });
        busy = false; if (live !== d) return; if (c) up({ ...c, from: d.from }); else down();
      } catch (e) { busy = false; if (live === d) down(); }   // the dashboard didn't answer: the dare is still there, and it's asked again later
    },
    drop() { next = null; down(); },
    ignore() { if (live && !busy) ignored(); },
    get live() { return live; }, get next() { return next; },
  };
}
// What the controller does while a dare is up: its own three first, and nothing else on the same buttons. View + B clears pop-ups the rest of the time, and
// clears a dare that can't be swapped. list: what the controller does otherwise, as [{id, combo, holdMs, fire}].
function withPad(live, holdMs, press, clear, list) {
  if (!live) return list;
  const mine = Object.entries(PAD).map(([what, combo]) => ({ id: 'dare-' + what, combo, holdMs, fire: () => what === 'swap' && (live.ask || !live.swap) ? clear() : press(what) })), same = (a, b) => !!a && a.length === b.length && a.every(x => b.includes(x));
  return [...mine, ...list.filter(b => !mine.some(m => same(b.combo, m.combo)))];
}
module.exports = { createDares, withPad, KEYS, PAD, WAIT, AFTER, UP };
