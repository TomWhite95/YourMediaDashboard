'use strict';
// Controller navigation inside a page/frame of your website. Installed on demand into the open guide's frame.
// move(dir)  - spatial navigation between focusable controls, preferring the same column (checkbox to checkbox)
// tab(delta) - previous/next section: [role=tab] lists, or the button/link group holding aria-current/aria-selected/active
// activate() - tick/press whatever is highlighted
// scroll(px), page(dir) - scroll the area under the highlight (or the page)

const NAV = String.raw`(() => {
  if (window.__gsNav) return;
  const SEL = 'a[href], button, input:not([type=hidden]), select, textarea, summary, [tabindex]:not([tabindex="-1"]), [role=button], [role=tab], [role=checkbox], [role=link]';
  const css = document.createElement('style');
  css.textContent = '.__gs-nav{outline:3px solid #e0587e !important;outline-offset:2px !important;box-shadow:0 0 0 6px rgba(224,88,126,.28) !important;border-radius:8px}';
  (document.head || document.documentElement).appendChild(css);
  let ringEl = null;
  const vis = el => {
    if (el.disabled || el.closest('[hidden],[inert],[aria-hidden="true"]')) return false;
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    // invisible-but-real controls (e.g. styled radios) count; their label is what you see
    return true;
  };
  // A tiny/transparent input is shown by its label; use the label for position and the highlight.
  const face = el => { const r = el.getBoundingClientRect(); if ((r.width < 6 || r.height < 6 || getComputedStyle(el).opacity === '0') && el.closest('label')) return el.closest('label'); return el; };
  const rect = el => face(el).getBoundingClientRect();
  const all = () => [...document.querySelectorAll(SEL)].filter(vis);
  const ring = el => { if (ringEl) ringEl.classList.remove('__gs-nav'); ringEl = face(el); ringEl.classList.add('__gs-nav'); };
  addEventListener('pointerdown', () => { if (ringEl) { ringEl.classList.remove('__gs-nav'); ringEl = null; } }, true);
  const go = (el, block) => { try { el.focus({ preventScroll: true }); } catch (e) {} ring(el); face(el).scrollIntoView({ block: block || 'nearest', inline: 'nearest' }); return label(el); };
  const label = el => (el.getAttribute('aria-label') || el.textContent || el.value || el.title || '').trim().replace(/\s+/g, ' ').slice(0, 60);
  const current = () => { const a = document.activeElement; return a && a !== document.body && a.matches && a.matches(SEL) && vis(a) ? a : null; };
  const firstInView = () => {
    const els = all(); const H = innerHeight;
    const inView = els.filter(e => { const r = rect(e); return r.bottom > 60 && r.top < H; });
    return (inView.length ? inView : els).sort((a, b) => rect(a).top - rect(b).top || rect(a).left - rect(b).left)[0] || null;
  };
  // Form controls (checkboxes, level pickers, fields) are the "list" you move through with up/down;
  // buttons and chips along a row are reached with left/right.
  const isField = el => el.matches('input, select, textarea, [role=checkbox]');
  function move(dir) {
    const cur = current();
    if (!cur) { const f = firstInView(); return f ? go(f, 'nearest') : null; }
    const c = rect(cur), cx = (c.left + c.right) / 2, cy = (c.top + c.bottom) / 2;
    const vertical = dir === 'up' || dir === 'down';
    let pool = all();
    if (vertical && isField(cur)) { const fields = pool.filter(isField); if (fields.some(el => { const r = rect(el); return dir === 'down' ? r.top > c.bottom - 2 : r.bottom < c.top + 2; })) pool = fields; }
    let best = null, bestScore = Infinity;
    for (const el of pool) {
      if (el === cur || face(el) === face(cur)) continue;
      const r = rect(el), x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
      let primary, orth;
      if (dir === 'down' || dir === 'up') {
        if (dir === 'down' ? y <= cy + 2 : y >= cy - 2) continue;
        primary = dir === 'down' ? Math.max(0, r.top - c.bottom) : Math.max(0, c.top - r.bottom);
        orth = Math.max(0, r.left - c.right, c.left - r.right) + Math.abs(r.left - c.left) * 0.5; // same column wins
      } else {
        if (dir === 'right' ? x <= cx + 2 : x >= cx - 2) continue;
        primary = dir === 'right' ? Math.max(0, r.left - c.right) : Math.max(0, c.left - r.right);
        orth = Math.max(0, r.top - c.bottom, c.top - r.bottom) * 2 + Math.abs(y - cy) * 0.5; // same row wins
      }
      const score = (primary + orth * 3) * (vertical && isField(el) ? 0.5 : 1);
      if (score < bestScore) { bestScore = score; best = el; }
    }
    return best ? go(best, dir === 'up' || dir === 'down' ? 'center' : 'nearest') : label(cur);
  }
  function tabGroup() {
    const click = e => e.matches('button, a[href], [role=tab], [role=link], [role=button]');
    const lists = [...document.querySelectorAll('[role=tablist]')].map(l => [...l.querySelectorAll('[role=tab]')].filter(vis)).filter(g => g.length > 1);
    if (lists.length) { const g = lists[0]; return { items: g, idx: Math.max(0, g.findIndex(t => t.getAttribute('aria-selected') === 'true')) }; }
    const marks = [...document.querySelectorAll('[aria-current]:not([aria-current=false]), [aria-selected=true], .active, .is-active, .current, .selected')].filter(e => click(e) && vis(e));
    let best = null;
    for (const m of marks) {
      const sib = [...m.parentElement.children].filter(e => click(e) && vis(e));
      if (sib.length >= 3 && (!best || sib.length > best.items.length)) best = { items: sib, idx: sib.indexOf(m) };
    }
    return best;
  }
  function tab(delta) {
    const g = tabGroup();
    if (!g) return null;
    const n = g.items.length, next = g.items[(g.idx + delta + n) % n];
    const name = label(next);
    next.click();
    setTimeout(() => { const g2 = tabGroup(); const el = g2 ? g2.items[g2.idx] : null; if (el) go(el, 'nearest'); }, 60);
    return name;
  }
  function activate() {
    const el = current();
    if (!el) { const f = firstInView(); return f ? go(f) : null; }
    if (el.tagName === 'SELECT') { try { el.showPicker(); } catch (e) { el.focus(); } }
    else el.click();
    setTimeout(() => { const now = current() || document.querySelector('#' + CSS.escape(el.id || '__none')); if (now) ring(now); }, 60);
    return label(el);
  }
  const scroller = () => {
    let el = current() || ringEl;
    while (el && el !== document.body && el !== document.documentElement) {
      const cs = getComputedStyle(el);
      if (/(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 4) return el;
      el = el.parentElement;
    }
    return null;
  };
  function scroll(px) { const s = scroller(); if (s) s.scrollBy({ top: px }); else scrollBy({ top: px }); return null; }
  function page(dir) { const s = scroller(); const h = (s ? s.clientHeight : innerHeight) * 0.85; if (s) s.scrollBy({ top: dir * h, behavior: 'smooth' }); else scrollBy({ top: dir * h, behavior: 'smooth' }); return null; }
  // Pages that drive the controller themselves (window.GuidePad, e.g. your trackers) get the presses instead,
  // so they're handled once and the way the page was designed for.
  const GP = () => (window.GuidePad && typeof window.GuidePad.cmd === 'function') ? window.GuidePad : null;
  window.__gsNav = {
    move: d => GP() ? (GP().cmd(d), null) : move(d),
    tab: d => { const g = GP(); if (!g) return tab(d); const r = g.cmd('tab', d); return typeof r === 'string' ? r : null; },
    activate: () => GP() ? (GP().cmd('a'), null) : activate(),
    scroll: px => GP() ? (GP().cmd('scroll', px), null) : scroll(px),
    page: d => GP() ? (GP().cmd('card', d), null) : page(d),
    key: k => GP() ? !!GP().cmd(k) : false      // x, y, menu, close
  };
})()`;

module.exports = { NAV };
