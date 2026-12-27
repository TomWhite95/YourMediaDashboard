/* ===== LOOK START ===== Dark mode and colours for a guide: finished, tested code. It reads the page's own styles, works
 * out a dark version and other colours from them, and puts those beside the originals, which stay untouched.
 *   GuideLook.open()  the window (any [data-look-open] button does this too)
 * The choice is kept with the guide. Inside a dashboard it follows the dashboard until something else is chosen. */
window.GuideLook = window.GuideLook || (() => {
  const page = typeof document === "undefined" ? null : document, root = page && page.documentElement;
  const {hypot, atan2, cos, sin, min, max, PI, cbrt, round} = Math, clamp = (v, a, b) => min(max(v, a), b);
  // ---- colour, as the eye sees it: lightness, strength, hue
  const lin = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
  const lum = c => .2126 * lin(c[0]) + .7152 * lin(c[1]) + .0722 * lin(c[2]);
  function lch(c) {
    const [r, g, b] = c.map(lin), l = cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b), m = cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b), s = cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b);
    const x = 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, y = .0259040371 * l + .7827717662 * m - .808675766 * s;
    return [.2104542553 * l + .793617785 * m - .0040720468 * s, hypot(x, y), (atan2(y, x) * 180 / PI + 360) % 360];
  }
  function rgb(L, C, H) {
    for (;;) {
      const a = C * cos(H * PI / 180), b = C * sin(H * PI / 180), l = (L + .3963377774 * a + .2158037573 * b) ** 3, m = (L - .1055613458 * a - .0638541728 * b) ** 3, s = (L - .0894841775 * a - 1.291485548 * b) ** 3;
      const o = [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s];
      if (C < .002 || o.every(v => v >= -.0005 && v <= 1.0005)) return o.map(v => round(255 * clamp(v <= .0031308 ? 12.92 * v : 1.055 * max(v, 0) ** (1 / 2.4) - .055, 0, 1)));
      C *= .94;
    }
  }
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), text = c => "#" + c.map(v => v.toString(16).padStart(2, "0")).join("");
  // ---- after dark: light surfaces turn dark, dark words turn light, buttons keep their colour
  function night(c, alpha, job) {
    const [L, C, H] = lch(c); let M = L;
    if (job === "shadow") return L < .8 || alpha < .5 ? c : rgb(.3, min(C, .03), H);
    if (job === "fill") job = L < .7 || L > .985 ? "text" : "line";
    if (job === "star") { if (L >= .7 && L < .93) return rgb(.5, min(C, .05), H); job = "text"; }  // faint on a light page: faint on a dark one
    if (job === "text") M = L < .3 ? .93 : L < .7 ? .93 - (L - .3) * .85 : L;
    else if (job === "line") M = alpha < .5 && L > .9 ? L : L < .62 ? max(L, .55) : .32 + max(0, .96 - L) * .5;
    else if (L >= .62) M = alpha < .35 ? L : L >= .96 ? .205 + (L - .96) * 1.25 : .255 + (.96 - L);
    else if (L < .4 && alpha > .25 && alpha <= .9) M = min(L, .13);
    else if (L >= .2 && L < .36 && alpha > .9 && job !== "picture") M = .36 + (L - .2) * .1;
    return M === L ? c : rgb(M, min(C * (job === "text" ? .9 : L >= .96 ? .55 : .75), job === "text" ? .13 : .055), H);
  }
  // ---- other colours: every shade keeps its brightness, so words stay readable, and takes the picked hue and strength
  function family(css) {
    const find = n => { const m = css.match(RegExp("--" + n + "\\s*:\\s*(#[0-9a-f]{6}|#[0-9a-f]{3})\\b", "i")); return m && (m[1].length < 7 ? "#" + [...m[1].slice(1)].map(x => x + x).join("") : m[1]).toLowerCase(); };
    return {main: find("accent"), back: find("page") || find("bg")};
  }
  const apart = (a, b) => { const d = Math.abs(a - b) % 360; return min(d, 360 - d); };
  function painter(own, pick) {
    const part = k => own[k] && pick[k] && pick[k] !== own[k] ? {own: lch(hex(own[k])), to: lch(hex(pick[k]))} : null, main = part("main"), back = part("back"), done = new Map();
    const move = (c, p) => {
      const [L, C, H] = lch(c), grey = p.to[1] < .004, hue = grey ? H : p.to[2], s = grey ? 0 : min(max(C, p.own[1] < .012 ? p.to[1] * .5 : 0) * min(p.to[1] / max(p.own[1], .008), 3.6), .2), want = lum(c);
      let lo = max(0, L - .14), hi = min(1, L + .14), out = c;
      for (let i = 0; i < 14; i++) { const m = (lo + hi) / 2; out = rgb(m, s, hue); lum(out) < want ? (lo = m) : (hi = m); }
      return out;
    };
    return c => {
      const k = c.join(); if (done.has(k)) return done.get(k);
      const [L, C, H] = lch(c); let o = c;
      if (main && C >= .03 && apart(H, main.own[2]) <= 30) o = move(c, main);
      else if (back && L >= .72 && C < .06 && (C < .004 ? L < .995 : apart(H, back.own[2]) <= 50)) o = move(c, back);
      done.set(k, o); return o;
    };
  }
  // ---- a stylesheet, read declaration by declaration
  const PIECE = /\/\*[\s\S]*?\*\/|url\(\s*"[^"]*"\s*\)|url\(\s*'[^']*'\s*\)|url\([^)]*\)|"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*'|[{};]/g;
  const COLOUR = /url\([^)]*\)|#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b|rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})(?:\s*[,/]\s*([\d.]+%?))?\s*\)|(?<![\w#.-])(?:white|black)(?![\w(-])/g;
  const INKED = /((fill|stroke)=\\?["']%23)([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])/g;  // drawings kept inside a stylesheet
  const has = v => v.search(COLOUR) >= 0;
  function css(source, {dark = false, own = {}, pick = null} = {}) {
    const paint = pick ? painter(own, pick) : null;
    const swap = (value, job) => value.replace(COLOUR, (found, r, g, b, a) => {
      if (found.startsWith("url(")) return found.includes("svg") ? found.replace(INKED, (_, a, k, h) => a + swap("#" + h, k === "fill" ? "surface" : "text").slice(1)) : found;
      let c, alpha = 1, tail = "";
      if (found === "white" || found === "black") c = found === "white" ? [255, 255, 255] : [0, 0, 0];
      else if (found[0] === "#") { let d = found.slice(1); if (d.length < 5) d = [...d].map(x => x + x).join(""); c = hex("#" + d.slice(0, 6)); tail = d.slice(6); if (tail) alpha = parseInt(tail, 16) / 255; }
      else { c = [r, g, b].map(v => min(255, +v)); if (a) alpha = a.endsWith("%") ? parseFloat(a) / 100 : +a; }
      let o = paint && job !== "shadow" ? paint(c) : c; if (dark) o = night(o, alpha, job);
      return o.join() === c.join() ? found : found.startsWith("rgb") ? `rgba(${o},${a || 1})` : text(o) + tail;
    });
    const names = (v, t) => dark ? v.replace(/var\(\s*(--[\w-]+)\s*(\)|,)/g, (_, n, e) => e === ")" ? `var(${n}${t},var(${n}))` : `var(${n}${t},`) : v;
    const declare = (s, star) => {
      const at = s.indexOf(":"); if (at < 0) return s;
      const name = s.slice(0, at), value = s.slice(at + 1), prop = name.replace(/\/\*[\s\S]*?\*\//g, "").trim().toLowerCase();
      if (value.includes("light-dark(")) return s;
      if (prop.startsWith("--")) {
        if (/\d(?:px|em)\b/.test(value)) return name + ":" + swap(value, "shadow");
        if (!has(value) && !value.includes("var(")) return s;
        const v = value.trimEnd(); return dark ? `${name}:${swap(v, "surface")};${prop}-tx:${names(swap(v, "text"), "-tx")};${prop}-ln:${names(swap(v, "line"), "-ln")};${prop}-fl:${names(swap(v, "fill"), "-fl")}` : name + ":" + swap(value, "surface");
      }
      if (/^(?:(?:-webkit-text-fill-|-webkit-text-stroke-|text-decoration-|caret-)?color|text-decoration)$/.test(prop)) return name + ":" + names(swap(value, star ? "star" : "text"), "-tx");
      if (prop === "fill" || prop === "stroke") return name + ":" + names(swap(value, "fill"), "-fl");
      if (/^(?:border|outline|column-rule|text-emphasis)/.test(prop)) return name + ":" + names(swap(value, "line"), "-ln");
      if (/^(?:-webkit-)?(?:box-shadow|text-shadow|filter|backdrop-filter)$/.test(prop)) return name + ":" + swap(value, "shadow");
      return /^(?:background|accent-color|scrollbar-color)/.test(prop) ? name + ":" + swap(value, value.includes("gradient(") ? "picture" : "surface") : s;
    };
    let out = "", start = 0, star = false;
    for (const m of source.matchAll(PIECE)) {
      if (m[0].length > 1) continue;
      const part = source.slice(start, m.index); if (m[0] === "{") star = part.toLowerCase().includes("star"); out += (m[0] === "{" ? part : declare(part, star)) + m[0]; start = m.index + 1;
    }
    // Words coloured on the spot, style="color:var(--muted)", are pointed at the after-dark version too.
    const spots = [...new Set([...out.matchAll(/(--[\w-]+)-tx:/g)].map(m => m[1]))].map(n => ['^="', '*=";', '*=" '].map(w => `[style${w}color:var(${n})"]`).join() + `{color:var(${n}-tx)!important}`).join("");
    return out + source.slice(start) + (dark ? "\n:root{color-scheme:dark}" + spots + "\n" : "");
  }
  if (!page) return {css, family, night, lch};

  // ---- what was chosen, and wearing it
  const KEY = (root.dataset.code || "guide") + "-look-v1", host = () => window.GuideLookHost || null;  // set by a dashboard: {mode, main, back, guides}
  const device = matchMedia("(prefers-color-scheme: dark)"), COLOR = /^#[0-9a-f]{6}$/;
  let pick = {}, worn = "", own = {};
  for (const read of [() => localStorage.getItem(KEY), () => root.dataset.lookDefault]) try { const p = JSON.parse(read()); if (p && typeof p === "object") { pick = p; break; } } catch {}  // a saved copy can bring a look of its own
  const now = () => {
    const h = host() || {}, mode = ["light", "dark", "auto"].includes(pick.mode) ? pick.mode : h.mode || "light";
    const mine = COLOR.test(pick.main) && COLOR.test(pick.back) ? pick : pick.own ? null : h.guides && h.main ? h : null;
    return {dark: mode === "dark" || (mode === "auto" && device.matches), main: mine && mine.main, back: mine && mine.back};
  };
  const styles = () => [...page.querySelectorAll("style:not([data-look]):not([data-look-keep])")];
  function dress(el, look) {              // the worn copy sits right after the original, which is switched off
    const next = el.nextElementSibling && el.nextElementSibling.hasAttribute("data-look") ? el.nextElementSibling : null;
    if (!look.dark && !look.main) { if (next) next.remove(); if (el.dataset.lookMedia !== undefined) { el.dataset.lookMedia ? el.setAttribute("media", el.dataset.lookMedia) : el.removeAttribute("media"); delete el.dataset.lookMedia; } return; }
    const copy = next || Object.assign(page.createElement("style")), was = el.dataset.lookMedia ?? (el.getAttribute("media") || "");
    copy.setAttribute("data-look", ""); if (was) copy.setAttribute("media", was);
    copy.textContent = css(el.textContent, {dark: look.dark, own, pick: look.main ? look : null});
    if (!next) el.after(copy); el.dataset.lookMedia = was; el.setAttribute("media", "not all");
  }
  let extra = null;                       // shapes the page draws with a colour written on them
  function drawn(look) {
    if (extra) extra.remove(); extra = null; if (!look.dark && !look.main) return;
    const found = new Set(); for (const s of page.querySelectorAll("script:not([type]),svg")) for (const m of (s.nodeName === "SCRIPT" ? s.textContent : s.outerHTML).matchAll(/(fill|stroke)=\\?["'](#[0-9a-fA-F]{3,8})\b/g)) found.add(m[1] + m[2].toLowerCase());
    if (!found.size) return;
    extra = page.createElement("style"); extra.setAttribute("data-look", ""); (page.head || root).append(extra);
    extra.textContent = css([...found].map(f => { const k = f.split("#")[0], c = "#" + f.split("#")[1]; return `[${k}="${c}" i]{${k}:${c}}`; }).join(""), {dark: look.dark, own, pick: look.main ? look : null});
  }
  function wear(force) {
    const look = now(), tag = JSON.stringify(look), all = styles(); if (!own.main) own = family(all.map(s => s.textContent).join("\n"));
    if (tag !== worn || force) { for (const s of all) dress(s, look); drawn(look); } worn = tag; root.dataset.look = look.dark ? "dark" : "light";
  }
  function choose(change) {
    pick = {...pick, ...change}; for (const k in pick) if (pick[k] == null) delete pick[k];
    try { localStorage.setItem(KEY, JSON.stringify(pick)); } catch {}
    wear(); page.dispatchEvent(new CustomEvent("guide-look"));
  }
  // Takes the worn copies out of a copy of the page, so what gets saved is the guide as it was written.
  function clean(doc) {
    doc.querySelectorAll("style[data-look]").forEach(s => s.remove());
    doc.querySelectorAll("style[data-look-media]").forEach(s => { s.dataset.lookMedia ? s.setAttribute("media", s.dataset.lookMedia) : s.removeAttribute("media"); s.removeAttribute("data-look-media"); });
    doc.removeAttribute && doc.removeAttribute("data-look"); return doc;
  }
  // ---- the window: in a corner of its own, so the page's styles and this one leave each other alone
  let box = null;
  function open() {
    if (!box) {
      const holder = page.createElement("div"); holder.setAttribute("data-look-holder", ""); const shade = holder.attachShadow({mode: "open"}); page.body.append(holder);
      shade.innerHTML = `<style>:host{all:initial}dialog{width:min(430px,calc(100vw - 24px));max-height:calc(100dvh - 24px);box-sizing:border-box;border:1px solid var(--l);border-radius:20px;padding:20px;background:var(--c);color:var(--i);font:15px/1.5 "Segoe UI",system-ui,sans-serif;box-shadow:0 18px 60px #0007;--c:#fffdf9;--p:#f7f0e7;--i:#1f2a2e;--m:#5f6669;--l:#e6dbcf}
        dialog.d{color-scheme:dark;--c:#25272b;--p:#303338;--i:#f0ece7;--m:#b3b0ac;--l:#45484e}dialog::backdrop{background:#0009}h2{margin:0;font-size:20px}h3{margin:18px 0 8px;font-size:14px}p{margin:8px 0 0;font-size:13px;color:var(--m)}.t{display:flex;justify-content:space-between;align-items:center}
        button{min-height:42px;padding:0 15px;border:1px solid var(--l);border-radius:11px;background:var(--c);color:inherit;font:600 14px "Segoe UI",system-ui,sans-serif;cursor:pointer}button:focus-visible,input:focus-visible{outline:3px solid #7aa7d8;outline-offset:2px}button:disabled{opacity:.45;cursor:default}
        .s{display:flex;gap:4px;padding:4px;border-radius:13px;background:var(--p)}.s button{flex:1;padding:0 6px;border-color:transparent;background:none}.s [aria-pressed=true]{background:var(--c);border-color:var(--l);box-shadow:0 1px 4px #0003}
        .c{display:grid;grid-template-columns:1fr 1fr;gap:10px}.c label{display:flex;align-items:center;gap:11px;padding:9px 11px;border:1px solid var(--l);border-radius:13px;font-weight:600;font-size:14px;cursor:pointer}.c input{width:40px;height:36px;padding:0;border:0;border-radius:8px;background:none;cursor:pointer}.r{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}</style>
        <dialog aria-labelledby="h"><div class="t"><h2 id="h">Dark mode and colours</h2><button type="button" data-x>Close</button></div><h3 id="a">Light or dark</h3><div class="s" role="group" aria-labelledby="a"></div>
        <div class="k"><h3>Colours of this guide</h3><div class="c"><label><input type="color" data-k="main">Main colour</label><label><input type="color" data-k="back">Background</label></div><p>Shades are adjusted so words stay easy to read.</p><div class="r"><button type="button" data-own>This guide’s own colours</button><button type="button" data-dash>My dashboard’s colours</button></div></div></dialog>`;
      box = shade.querySelector("dialog"); const q = s => box.querySelector(s);
      const paint = () => {
        const h = host(), look = now(), mode = pick.mode || (h ? "" : "light");
        q(".s").innerHTML = [...(h ? [["", "Dashboard"]] : []), ["light", "Light"], ["dark", "Dark"], ["auto", "Device"]].map(([k, n]) => `<button type="button" data-m="${k}" aria-pressed="${mode === k}">${n}</button>`).join("");
        box.classList.toggle("d", look.dark); q(".k").hidden = !own.main || !own.back; for (const i of box.querySelectorAll("[data-k]")) if (box.getRootNode().activeElement !== i) i.value = look[i.dataset.k] || own[i.dataset.k] || "#000000";
        q("[data-own]").disabled = !look.main; q("[data-dash]").hidden = !(h && h.main);
      };
      box.addEventListener("click", e => {
        const b = e.target.closest("button"); if (e.target === box || (b && b.dataset.x !== undefined)) return box.close(); if (!b) return;
        if (b.dataset.m !== undefined) { choose({mode: b.dataset.m || null}); q(`[data-m="${b.dataset.m}"]`).focus(); }
        else if (b.dataset.own !== undefined) choose({main: null, back: null, own: host() && host().guides ? true : null}); else if (b.dataset.dash !== undefined) choose({main: host().main, back: host().back, own: null});
      });
      addEventListener("keydown", e => { if (box.open) e.stopPropagation(); }, true);  // keys belong to this window while it is open
      let wait; const colours = () => choose({own: null, ...Object.fromEntries([...box.querySelectorAll("[data-k]")].map(i => [i.dataset.k, i.value]))});
      box.addEventListener("input", e => { if (e.target.dataset.k) { clearTimeout(wait); wait = setTimeout(colours, 80); } });
      page.addEventListener("guide-look", paint); box.paint = paint;
    }
    box.getRootNode().host.inert = false; box.paint(); if (!box.open) box.showModal();  // a guide's own window may have switched the rest of the page off
  }
  device.addEventListener?.("change", () => { wear(); page.dispatchEvent(new CustomEvent("guide-look")); });
  page.addEventListener("click", e => { if (e.target.closest && e.target.closest("[data-look-open]")) open(); });
  // Styles are dressed as they arrive, so a dark guide never flashes white. Once the page is read, only new ones are looked at.
  addEventListener("message", e => { if (parent !== window && e.source === parent && e.data && e.data.kind === "your-media-dashboard-look-open-v1") open(); });
  if (page.readyState === "loading") page.addEventListener("DOMContentLoaded", () => { own = {}; wear(true); });
  wear(true); new MutationObserver(list => { if (list.some(m => [...m.addedNodes].some(n => n.nodeName === "STYLE" && !n.hasAttribute("data-look")))) { own = {}; wear(true); } }).observe(root, {childList: true, subtree: true});
  return {open, css, clean, choose, state: () => ({...now(), pick: {...pick}}), family: () => ({...own})};
})();
/* ===== LOOK END ===== */
