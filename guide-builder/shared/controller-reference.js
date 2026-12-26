/* controller-reference.js — Guide Builder V5.2 (controller builds only)
 *
 * A working, game-independent controller layer for a tracker. Copy it into the tracker's single script
 * (trackers are self-contained) and give it an adapter that names your tracker's own pieces. Restyle and
 * rename freely; keep the behaviour, the GuidePad interface and the __GSO_PAD__ rule. It contains no styling:
 * the pad layout (body.pad) is styled by each tracker in its own design. The selectors below are examples.
 *
 * Two drivers, one set of commands:
 *   1. The browser's Gamepad API (Edge, Xbox Game Bar, any browser), polled here.
 *   2. The game overlay app, which drives the controller itself and calls window.GuidePad.cmd(name, arg).
 *      It sets window.__GSO_PAD__ = true in every frame first, and then this file stops polling, so each
 *      press is handled exactly once.
 *
 * Usage (after the tracker's own code has defined its views, navigation and modals):
 *
 *   const Pad = createGuidePad({
 *     views: () => VIEWS.map(([key, name]) => ({key, name})),   // sections in tab order
 *     currentView: () => S.view,
 *     navigate: key => navigate(key),                           // switch section (must not smooth-scroll)
 *     openSearch: () => btnSearch.click(),
 *     openSettings: () => btnMenu.click(),
 *     resume: () => btnResume.click(),
 *     modal: () => modalOpen,                                   // the open modal element, or null
 *     closeModal: () => closeModal(),
 *     content: () => document.querySelector("main"),           // what up/down/left/right move through
 *     header: () => document.querySelector(".nav"),            // the lowest sticky header element
 *     units: ".row, fieldset.grade, .ach, .tile, .results li, .card-head",  // one stop per row/card head/etc.
 *     cards: "main .card, main fieldset.grade",                // what LT/RT jump between
 *     reveal: "[data-reveal]",                                 // the Reveal button inside a row, if any
 *     hintBar: document.getElementById("padbar"),              // optional; shown while a pad is in use
 *     hintTip: document.getElementById("padtip"),              // optional; briefly names the new section
 *   });
 *   window.GuidePad = {cmd: (name, arg) => Pad.cmd(name, arg), version: 1};
 */
function createGuidePad(cfg) {
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  const vis = el => el && el.offsetParent !== null && !el.disabled && !el.closest("[hidden]");
  const scope = () => cfg.modal() || cfg.content();
  const unitOf = el => el.closest(cfg.units) || el;
  const box = el => el.getBoundingClientRect();
  const overlapX = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const overlapY = (a, b) => Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  // A graded picker is one stop: land on its checked option.
  const target = el => el.type === "radio" ? (el.closest("fieldset")?.querySelector("input:checked") || el) : el;

  function padMode(on) { document.body.classList.toggle("pad", on); }
  let tipTimer = 0;
  function tip(text) {
    if (!cfg.hintTip) return;
    cfg.hintTip.textContent = text; clearTimeout(tipTimer);
    tipTimer = setTimeout(() => (cfg.hintTip.textContent = ""), 1800);
  }

  // ---- scrolling: only when the focused row would be out of sight, only by as much as it takes
  function keepInView(el) {
    const r = box(unitOf(el));
    const modal = cfg.modal();
    if (modal) { el.scrollIntoView({block: "nearest"}); return; }
    const h = cfg.header && cfg.header();
    const top = (h ? box(h).bottom : 0) + 8;
    const bar = cfg.hintBar;
    const bottom = innerHeight - (bar && bar.offsetParent !== null ? bar.offsetHeight + 20 : 0) - 8;
    if (r.top < top) window.scrollBy(0, r.top - top);
    else if (r.bottom > bottom) window.scrollBy(0, Math.min(r.bottom - bottom, r.top - top));
  }
  function go(el, stay) {
    if (!el) return false;
    padMode(true);
    el.focus({preventScroll: true});
    if (!stay) keepInView(el);
    return true;
  }
  const current = () => { const a = document.activeElement; return a && a !== document.body && scope().contains(a) ? a : null; };

  // ---- stops: one per unit (row, grade picker, card head, achievement, search result), in reading order
  function units() {
    const seen = new Map();
    for (const el of $$('button, input, select, textarea, a[href], [tabindex]:not([tabindex="-1"])', scope()).filter(vis)) {
      if (el.type === "radio" && !el.checked) continue;
      const u = unitOf(el);
      if (!seen.has(u)) seen.set(u, el);
    }
    return [...seen.entries()];
  }

  // Up/down follow the column you're in (cards side by side stay in their column) and never jump back up the page.
  function vertical(d) {
    const list = units(); if (!list.length) return false;
    const a = current();
    if (!a) {
      const first = list.find(([u]) => box(u).top >= 0 && box(u).bottom <= innerHeight) || list[0];
      return go(target(first[1]));
    }
    const cu = unitOf(a), cr = box(cu);
    let best = null, bestGap = Infinity;
    for (const [u, ctrl] of list) {
      if (u === cu || u.contains(a)) continue;
      const r = box(u);
      if (overlapX(r, cr) < Math.min(r.width, cr.width) * 0.3) continue;   // another column
      const gap = d > 0 ? r.top - cr.bottom : cr.top - r.bottom;
      if (gap < -4) continue;                                             // not in the direction pressed
      if (gap < bestGap) { bestGap = gap; best = ctrl; }
    }
    if (!best) { // end of the column: carry on in reading order, but never back up the page
      const i = list.findIndex(([x]) => x === cu || x.contains(a));
      for (let k = i + d; k >= 0 && k < list.length; k += d) {
        const r = box(list[k][0]);
        if (d > 0 ? r.top >= cr.top : r.top <= cr.top) { best = list[k][1]; break; }
      }
    }
    return best ? go(target(best)) : false;
  }
  // Left/right move along a row (its award chips, Reveal, a picker's grades), then across to the card beside it.
  function horizontal(d) {
    const a = current(); if (!a) return vertical(1);
    const u = unitOf(a);
    const inUnit = $$("button, input, select, a[href]", u).filter(vis);
    const n = inUnit[inUnit.indexOf(a) + d];
    if (n) return go(n);
    const cr = box(u); let best = null, bestD = Infinity;
    for (const [v, ctrl] of units()) {
      if (v === u) continue;
      const r = box(v);
      if (d > 0 ? r.left < cr.right - 4 : r.right > cr.left + 4) continue;
      if (overlapY(r, cr) <= 0 && Math.abs(r.top - cr.top) > 200) continue;
      const dist = Math.abs(r.top - cr.top) + Math.abs(d > 0 ? r.left - cr.right : cr.left - r.right) * 0.5;
      if (dist < bestD) { bestD = dist; best = ctrl; }
    }
    return best ? go(target(best)) : false;
  }
  function card(d) {
    const cards = $$(cfg.cards).filter(vis);
    const a = current(); const i = a ? cards.findIndex(c => c.contains(a)) : -1;
    const c = cards[Math.max(0, Math.min(cards.length - 1, i + d))]; if (!c) return false;
    const f = $$("input[type=checkbox], input[type=radio]:checked, button, a[href]", c).filter(vis)[0];
    return f ? go(target(f)) : (keepInView(c), true);
  }
  // LB/RB never scroll: at the top nothing moves; scrolled past the hero, the header stays put and the
  // section changes underneath it. Returns the new section's name (the overlay shows it).
  function tab(d) {
    if (cfg.modal()) return false;
    const views = cfg.views(), i = views.findIndex(v => v.key === cfg.currentView());
    const n = views[(i + d + views.length) % views.length];
    const h = cfg.header && cfg.header(), main = cfg.content();
    const headerBottom = h ? box(h).bottom : 0;
    const dockAt = main ? Math.max(0, Math.round(box(main).top + scrollY - headerBottom)) : 0;
    const docked = scrollY > 0 && scrollY >= dockAt - 2;
    cfg.navigate(n.key);
    if (docked) window.scrollTo({top: dockAt});
    tip(n.name);
    if (!current()) {
      const first = units().find(([u]) => { const r = box(u); return r.top >= 0 && r.bottom <= innerHeight; });
      if (first) go(target(first[1]), true);
    }
    padMode(true);
    return n.name;
  }
  function press() {
    const a = current(); if (!a) return vertical(1);
    padMode(true);
    if (a.matches("select")) { a.selectedIndex = (a.selectedIndex + 1) % a.options.length; a.dispatchEvent(new Event("change", {bubbles: true})); return true; }
    a.click(); return true;
  }
  function back() {
    if (cfg.modal()) { cfg.closeModal(); return true; }
    if (history.state && history.length > 1) { history.back(); return true; }
    return false;
  }
  function reveal() {
    const a = current(); const r = a && unitOf(a).querySelector(cfg.reveal);
    if (r) { r.click(); return true; }
    return false;
  }

  // ---- the command set (the overlay calls these by name)
  function cmd(name, arg) {
    switch (name) {
      case "tab": return tab(arg);                 // LB = -1, RB = +1
      case "up": return vertical(-1);
      case "down": return vertical(1);
      case "left": return horizontal(-1);
      case "right": return horizontal(1);
      case "a": return press();
      case "b": return back();                     // browser only; in the overlay B means "close"
      case "close": if (cfg.modal()) { cfg.closeModal(); return true; } return false;  // false → the overlay closes itself
      case "x": return reveal();
      case "y": if (!cfg.modal()) { cfg.openSearch(); padMode(true); } return true;
      case "menu": if (!cfg.modal()) { cfg.openSettings(); padMode(true); } else cfg.closeModal(); return true;
      case "view": if (!cfg.modal()) cfg.resume(); return true;
      case "card": return card(arg);               // LT = -1, RT = +1
      case "scroll": window.scrollBy({top: arg}); return true;
    }
    return false;
  }

  // ---- browser Gamepad API (stands down when the game overlay app that comes with Your Media Dashboard is driving)
  const BTN = {0: "a", 1: "b", 2: "x", 3: "y", 4: "lb", 5: "rb", 6: "lt", 7: "rt", 8: "view", 9: "menu", 12: "up", 13: "down", 14: "left", 15: "right"};
  const REPEAT = new Set(["up", "down", "left", "right"]);
  let prev = {}, nextAt = {}, raf = 0;
  function fire(nm) {
    if (nm === "lb") return cmd("tab", -1);
    if (nm === "rb") return cmd("tab", 1);
    if (nm === "lt") return cmd("card", -1);
    if (nm === "rt") return cmd("card", 1);
    return cmd(nm);
  }
  function poll() {
    raf = 0;
    const pads = navigator.getGamepads ? [...navigator.getGamepads()].filter(Boolean) : [];
    if (!pads.length) { prev = {}; return; }
    raf = requestAnimationFrame(poll);
    if (window.__GSO_PAD__ || !document.hasFocus()) { prev = {}; return; }
    const g = pads[0], now = performance.now(), cur = {}, ax = g.axes || [];
    for (const [i, nm] of Object.entries(BTN)) cur[nm] = !!(g.buttons[i] && g.buttons[i].pressed);
    if ((ax[1] || 0) < -0.6) cur.up = true;
    if ((ax[1] || 0) > 0.6) cur.down = true;
    if ((ax[0] || 0) < -0.6) cur.left = true;
    if ((ax[0] || 0) > 0.6) cur.right = true;
    for (const [nm, down] of Object.entries(cur)) {
      if (down && !prev[nm]) { nextAt[nm] = now + 380; fire(nm); }                       // press
      else if (down && REPEAT.has(nm) && now >= nextAt[nm]) { nextAt[nm] = now + 110; fire(nm); } // hold to repeat
    }
    const ry = ax[3] || 0;
    if (Math.abs(ry) > 0.25) window.scrollBy({top: ry * 18});                            // right stick scrolls
    prev = cur;
  }
  addEventListener("gamepadconnected", () => { padMode(true); if (!raf) raf = requestAnimationFrame(poll); });
  addEventListener("mousedown", () => padMode(false), true);                             // the mouse switches back
  if (navigator.getGamepads && [...navigator.getGamepads()].some(Boolean)) raf = requestAnimationFrame(poll);

  return {cmd, tip};
}
