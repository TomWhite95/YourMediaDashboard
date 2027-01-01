/* The guide's own pop-ups, on the card Your Overlay has (popcard.js). This runs beside the guide, in its frame, and the guide isn't changed:
   when it shows an achievement that its score says is earned, that one is hidden and the card comes instead. Anything else it shows is left alone. */
(() => {
 if (parent === window || !window.PopCard || !document.documentElement.attachShadow) return;
 const { make, time, CSS, OUT } = window.PopCard, norm = t => String(t || '').replace(/[’‘]/g, "'").replace(/\s+/g, ' ').trim().toLowerCase(), bare = t => norm(t).replace(/^[^\p{L}\p{N}"'(]+/u, '');
 const read = () => { for (const k of ['media-dashboard-gamerscore-v1', 'gamerscore']) try { const p = JSON.parse(localStorage.getItem(k)); if (p && Array.isArray(p.achievements) && Number.isFinite(p.earned) && p.total > 0) return p; } catch {} return null; };
 const parts = node => { const out = [], w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT); while (w.nextNode()) { const p = w.currentNode.parentElement, t = w.currentNode.data.replace(/\s+/g, ' ').trim(); if (t && !p.closest('style,script,svg')) out.push({ t, button: !!p.closest('button') }); } return out; };
 const split = a => { const full = String(a.title).trim(), i = full.indexOf(' - '); return { title: i > 0 ? full.slice(0, i).trim() : full, desc: i > 0 ? full.slice(i + 3).trim() : String(a.description || a.desc || '').trim() }; };
 // Which achievement is it about? Only one whose name is there by itself, and that is earned.
 function about(node) {
  const said = parts(node), p = read(); if (!p || !said.length || said.length > 24) return null;
  for (let i = p.achievements.length - 1; i >= 0; i--) {
   const a = p.achievements[i]; if (!a || !a.title || a.earned === false || a.completed === false) continue;
   const { title, desc } = split(a), n = norm(title), full = norm(a.title), hit = said.find(x => !x.button && [n, full].some(y => norm(x.t) === y || bare(x.t) === bare(y) || norm(x.t).endsWith(': ' + y))); if (!hit) continue;
   const line = x => !x.button && x !== hit && x.t.length >= 8 && /\s/.test(x.t) && !/^(?:.{0,3}\s*)?(?:achievement|award|trophy)s?\b.{0,24}$/i.test(x.t) && !/^\W*[+]?[\d.,]+\s*(?:G|points?|pts)\b.{0,12}$/i.test(x.t) && ![n, full].includes(norm(x.t));
   const rest = said.filter(line), told = desc ? rest.filter(x => bare(x.t) !== bare(desc)) : rest.slice(1), how = desc || (rest[0] ? rest[0].t : '');
   return { id: String(a.id), title, desc: how, points: Number(a.points) || 0, joke: told.length ? told[told.length - 1].t.slice(0, 600) : '', picture: node.querySelector('img') };
  }
  return null;
 }
 function icon(a) {
  try { const d = JSON.parse(document.getElementById('achievement-icons').textContent), all = d.icons && typeof d.icons === 'object' ? d.icons : d; let v = all[a.id + '-iconunlocked'] || all[a.id];
   if (typeof v === 'string' && v.startsWith('data:image/')) return v;
   if (typeof v === 'string' && /^\s*<svg\b/i.test(v)) { v = v.trim(); if (!/^<svg\b[^>]*\sxmlns=/i.test(v)) v = v.replace(/^<svg\b/i, '<svg xmlns="http://www.w3.org/2000/svg"'); return 'data:image/svg+xml,' + encodeURIComponent(v); } } catch {}
  return a.picture && a.picture.src || '';
 }
 function colour() {   // the guide's own main colour, whatever way it is written
  if (!getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()) return '';
  const x = document.createElement('i'); x.style.cssText = 'display:none;color:var(--accent)'; document.body.append(x); const m = getComputedStyle(x).color.match(/^rgb\((\d+), (\d+), (\d+)\)$/); x.remove();
  return m ? '#' + m.slice(1).map(v => (+v).toString(16).padStart(2, '0')).join('') : '';
 }
 const queue = [], known = new WeakSet(); let host = null, stack = null, live = null, timer = 0;
 function place(box) {
  if (!host) {
   host = document.createElement('div'); host.dataset.pop = 'card'; const s = host.attachShadow({ mode: 'open' }), css = document.createElement('style');
   css.textContent = CSS + '.stack{position:relative;display:grid;justify-items:center;padding:0 12px var(--gap)}.stack>.pop{grid-area:1/1;align-self:end;pointer-events:auto;--far:calc(var(--gap) + 40px)}'; stack = document.createElement('div'); stack.className = 'stack'; stack.setAttribute('role', 'status'); s.append(css, stack);
   host.style.cssText = 'all:initial;position:fixed;inset:auto 0 0 0;width:100%;margin:0;padding:0;border:0;background:none;overflow:visible;pointer-events:none;z-index:2147483000'; if ('popover' in host) host.popover = 'manual';
  }
  if (!host.isConnected) document.body.append(host);
  // Above whatever the guide keeps at the bottom, such as its line of controller buttons.
  const at = box && box.isConnected ? parseFloat(getComputedStyle(box).bottom) : NaN; stack.style.setProperty('--gap', (at > 20 && at < 160 ? at : 20) + 'px');
  if (host.popover) { try { host.hidePopover(); } catch {} try { host.showPopover(); } catch {} }   // in front of an open window of the guide as well
 }
 const score = later => { const p = read(), r = v => Math.max(0, Math.round(v * 1000) / 1000); if (!p) return null; const after = Math.min(p.total, r(p.earned - later.reduce((n, a) => n + a.points, 0))); return a => ({ before: r(after - a.points), after, total: p.total }); };
 function next(wait) {
  if (live || !queue.length) return; const a = queue.shift(); place(a.box);
  live = { a, card: make({ ...a, icon: icon(a), colour: colour(), score: score(queue)?.(a) || null, more: queue.length, wait, close: () => end() }) }; stack.append(live.card.el);
  timer = setTimeout(end, wait + time(a));
 }
 function end() {
  clearTimeout(timer); if (!live) return; const { card } = live; live = null; card.go(() => { if (!live && !queue.length && host) { try { host.hidePopover(); } catch {} host.remove(); } });
  next(OUT);
 }
 function take(node, tries) {
  if (!node.isConnected && tries) return; const a = about(node);
  if (!a) { if (tries < 8) setTimeout(() => take(node, tries + 1), 60); return; }
  node.style.setProperty('display', 'none', 'important'); a.box = node.parentElement; queue.push(a);
  // The guide only has room for a few. With this one closed in it, the next comes, so all of them are known before the first is counted.
  [...node.querySelectorAll('button')].find(b => /^(?:×|✕|✖|x|close|dismiss)$/i.test(b.textContent.trim()) || /^(?:close|dismiss)/i.test(b.getAttribute('aria-label') || ''))?.click();
  if (live) live.card.update({ score: score(queue)?.(live.a) || null, more: queue.length }); else next(0);
 }
 const POP = '.toast,[class~="toast"],#toasts>*,.toasts>*';
 new MutationObserver(all => { for (const m of all) for (const n of m.addedNodes) if (n.nodeType === 1 && n !== host) { const t = n.matches(POP) ? n : n.querySelector(POP); if (t && !known.has(t) && !/^(?:BODY|HTML|SCRIPT|STYLE)$/.test(t.tagName)) { known.add(t); take(t, 0); } } }).observe(document.documentElement, { childList: true, subtree: true });
})();
