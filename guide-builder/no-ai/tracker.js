
/* The guide. Everything it knows is in the guide-data block; everything ticked is kept under one storage key. */
const GUIDE_DATA = JSON.parse(document.getElementById("guide-data").textContent);
/*STEAM*/
/*SAVE*/
(() => {
  const A = GUIDE_DATA.achievements, BY = new Map(A.map(a => [a.id, a])), KEY = document.documentElement.dataset.code + "-tracker-v1";
  const el = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const full = a => a.desc ? `${a.title} - ${a.desc}` : a.title, num = n => String(Math.round(n * 1000) / 1000);
  const POPUPS = window.MediaDashboardGuide?.popups !== false;   // off to begin with where Your Overlay shows them
  let S = {done: {}, parts: {}, open: {}, swap: {}, save: {}, last: "", notify: POPUPS}, view = "path", show = "all", query = "", shown = new Set();

  // ---- keeping and checking what is ticked
  function tidy(raw) {
    const out = {done: {}, parts: {}, open: {}, swap: {}, save: {}, last: "", notify: typeof raw.notify === "boolean" ? raw.notify : POPUPS}; let skipped = 0;
    for (const [id, at] of Object.entries(raw.done || {})) { if (BY.has(id) && at === "before") out.done[id] = at; else if (BY.has(id) && Number.isFinite(Date.parse(at))) out.done[id] = new Date(at).toISOString(); else skipped++; }
    for (const [id, list] of Object.entries(raw.parts || {})) { const a = BY.get(id); if (a && Array.isArray(list)) out.parts[id] = [...new Set(list.filter(n => Number.isInteger(n) && n >= 0 && n < a.parts.length))]; }
    for (const k of ["open", "swap"]) for (const id of Object.keys(raw[k] || {})) if (BY.get(id)?.sealed && raw[k][id] === true) out[k][id] = true;
    if (BY.has(raw.last)) out.last = raw.last;
    const read = raw.save?.read, off = Object.entries(raw.save?.off || {}).filter(([id, v]) => BY.has(id.replace(/\/\d+$/, "")) && Number.isFinite(v));   // what the game's save said, and what was unticked by hand
    if (typeof read === "string" && read.length < 40) out.save.read = read; if (off.length) out.save.off = Object.fromEntries(off);
    return [out, skipped];
  }
  try { const raw = JSON.parse(localStorage.getItem(KEY) || "null"); if (raw && typeof raw === "object") S = tidy(raw)[0]; } catch {}
  const SECTIONS = A.some(a => a.section) ? [...new Set(A.map(a => a.section || "More"))] : null, group = a => SECTIONS ? a.section || "More" : a.kind;
  // A few sections each get a tab of their own, as they had in the guide this came from. With very many, they share one.
  const TABS = SECTIONS && SECTIONS.length > 1 && SECTIONS.length <= 30 ? SECTIONS : null, tabOf = a => "s" + TABS.indexOf(group(a)), inTab = a => !TABS || view === "path" || query || tabOf(a) === view;
  const SITE = GUIDE_DATA.appid < 0 ? "RetroAchievements" : "Steam";
  const locked = id => SteamSync.has.has(id);

  // ---- sealed ones: nobody has read them, not even whoever built this. Each opens once enough of the guide is earned.
  const FIRST = new Map(A.filter(a => a.sealed).map(a => [a.id, {title: a.title, desc: a.desc}])), shut = a => !!a.sealed && !S.done[a.id] && !S.open[a.id];
  function faces() { for (const [id, was] of FIRST) { const a = BY.get(id), now = S.swap[id] && a.spare ? a.spare : was; a.title = now.title; a.desc = now.desc || ""; } }
  function unseal(loud) {
    for (let more = true; more;) {
      more = false; const got = A.filter(a => S.done[a.id]).length, waiting = A.filter(shut).sort((x, y) => x.sealed - y.sealed); if (!waiting.length) return;
      const a = waiting[0]; if (100 * got / A.length >= a.sealed || A.every(x => S.done[x.id] || shut(x))) { S.open[a.id] = true; more = true; if (loud) toast({title: "A sealed achievement has opened", points: a.points, desc: full(a), toast: "No peeking next time."}); }
    }
  }
  function publish() {
    try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {}
    const got = A.filter(a => S.done[a.id]);
    const payload = {earned: Math.round(got.reduce((n, a) => n + a.points, 0) * 1000) / 1000, total: GUIDE_DATA.total, objectives: {completed: got.length, total: A.length},
      achievements: got.map(a => ({id: a.id, title: full(a), points: a.points, earnedAt: S.done[a.id] === "before" ? null : S.done[a.id]}))};
    try { localStorage.setItem("gamerscore", JSON.stringify(payload)); } catch {}
    try { window.MediaDashboardGamerscore?.publish(payload); } catch {}
  }

  // ---- ticking
  function earn(id, at, loud) {
    const a = BY.get(id); if (!a) return;
    const fresh = !S.done[id]; S.done[id] = at || S.done[id] || new Date().toISOString();
    if (a.parts.length && (S.parts[id] || []).length < need(a)) S.parts[id] = a.parts.map((_, n) => n);
    if (loud && fresh) toast(a);
  }
  function lose(id, parts) { if (locked(id)) return; delete S.done[id]; if (parts) delete S.parts[id]; }

  const need = a => a.least || a.parts.length;

  // ---- drawing
  const matches = a => (!shut(a) || !query) && (show === "all" || (show === "done") === !!S.done[a.id]) && (!query || (a.safe && !S.done[a.id] && !shown.has(a.id) ? `${a.safe.title} ${a.safe.desc}` : `${a.title} ${a.hidden && !S.done[a.id] && !shown.has(a.id) ? "" : a.desc} ${a.parts.join(" ")}`).toLowerCase().includes(query));
  // The guide's own drawings, when it came with them. Grey until it's earned, and only the padlock while it's a secret.
  const ICONS = (() => { try { return JSON.parse(el("achievement-icons").textContent).icons || {}; } catch { return {}; } })();
  const drawing = (id, secret, done) => { const key = secret ? "secret-iconlocked" : `${id}-iconunlocked`, v = ICONS[key]; return v ? `<img class="drawn${done || secret ? "" : " grey"}" alt="" width="44" height="44" data-icon="${esc(secret ? key : `${id}-icon${done ? "un" : ""}locked`)}" src="${esc(v.startsWith("data:") ? v : "data:image/svg+xml," + encodeURIComponent(v))}">` : ""; };
  function item(a) {
    const done = S.done[a.id], closed = !done && !shown.has(a.id), veil = a.hidden && closed, mask = a.safe && closed ? a.safe : null, have = S.parts[a.id] || [], id = esc(a.id);
    if (shut(a)) return `<li class="item sealed" id="i-${id}"><div class="row"><i class="seal" aria-hidden="true">✦</i><span><b>Sealed achievement</b><em>Opens when you’ve earned ${a.sealed}% of this guide.</em></span><span class="g">${num(a.points)} G</span></div><div class="meta"><button class="link" type="button" data-unseal="${id}">Can’t wait? Open it now</button></div></li>`;
    const meta = [a.sealed ? '<span class="own">Was sealed</span>' : "", a.sealed && a.spare && !done && !S.swap[a.id] ? `<button class="link" type="button" data-swap="${id}">Can’t be done in this game? Swap it</button>` : "", a.missable && !done ? '<span class="warn">Can be missed</span>' : "", a.note && !done && !mask ? `<span class="note-line">${esc(a.note)}</span>` : "", mask ? `<button class="link" type="button" data-reveal="${id}">Show it</button>` : "", locked(a.id) ? `<span class="own">From ${SITE}</span>` : a.api ? `<span class="own">${SITE} ticks this one</span>` : "", done && done !== "before" ? `<span>${esc(new Date(done).toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"}))}</span>` : "", veil ? `<button class="link" type="button" data-reveal="${id}">Hidden achievement: show it</button>` : ""].filter(Boolean).join("");
    return `<li class="item ${done ? "done" : ""}" id="i-${id}"><label class="row"><input type="checkbox" data-id="${id}" ${done ? "checked" : ""} ${locked(a.id) ? "disabled" : ""}>${drawing(a.id, veil || mask, done)}<span><b>${veil ? "Hidden achievement" : esc((mask || a).title)}</b>${veil || !(mask || a).desc ? "" : `<em>${esc((mask || a).desc)}</em>`}</span><span class="g">${num(a.points)} G</span></label>${meta ? `<div class="meta">${meta}</div>` : ""}${
      a.parts.length ? `<details class="sub" data-open="${id}" ${have.length && !done || opened.has(a.id) ? "open" : ""}><summary>${have.length} of ${a.parts.length}${a.least && a.least < a.parts.length ? `, ${a.least} needed` : ""}</summary><ul class="parts">${a.parts.map((p, n) => `<li><label><input type="checkbox" data-part="${id}" data-n="${n}" ${have.includes(n) ? "checked" : ""} ${locked(a.id) ? "disabled" : ""}><span>${esc(mask && !have.includes(n) ? a.safeParts?.[n] || `Part ${n + 1}` : p)}</span></label></li>`).join("")}</ul></details>` : ""}</li>`;
  }
  const opened = new Set();
  function draw() {
    const focus = document.activeElement, back = focus?.dataset?.id ? `[data-id="${CSS.escape(focus.dataset.id)}"]` : focus?.dataset?.part ? `[data-part="${CSS.escape(focus.dataset.part)}"][data-n="${focus.dataset.n}"]` : focus?.dataset?.reveal || focus?.dataset?.unseal || focus?.dataset?.swap ? `[data-id="${CSS.escape(focus.dataset.reveal || focus.dataset.unseal || focus.dataset.swap)}"]` : focus?.matches?.("summary") ? `[data-open="${CSS.escape(focus.parentElement.dataset.open || "")}"] summary` : "";
    const rows = A.filter(a => inTab(a) && matches(a)), got = A.filter(a => S.done[a.id]), earned = got.reduce((n, a) => n + a.points, 0);
    el("earned").textContent = `${num(earned)} / ${GUIDE_DATA.total} G`; el("count").textContent = `${got.length} of ${A.length} earned`; el("percent").textContent = Math.floor(100 * got.length / A.length) + "%"; el("bar").style.width = 100 * earned / GUIDE_DATA.total + "%";
    el("list").innerHTML = !rows.length ? '<p class="none">Nothing here.</p>' : view === "path" || TABS && !query ? `<ul class="list">${rows.map(item).join("")}</ul>` :
      (SECTIONS ? SECTIONS.map(s => [s, s]) : Object.entries(GUIDE_DATA.kinds)).map(([k, name]) => { const mine = rows.filter(a => group(a) === k), all = A.filter(a => group(a) === k); return mine.length ? `<h2 class="kind">${esc(name)} <small>${all.filter(a => S.done[a.id]).length} of ${all.length}</small></h2><ul class="list">${mine.map(item).join("")}</ul>` : ""; }).join("");
    document.querySelector(".crumb").innerHTML = `${esc(GUIDE_DATA.game)} / <b>${view === "path" ? "Path" : TABS ? esc(TABS[+view.slice(1)]) : SECTIONS ? "Sections" : "By kind"}</b>`;
    if (TABS) document.querySelectorAll("[data-view] small").forEach((x, n) => { const all = A.filter(a => group(a) === TABS[n]), mine = all.filter(a => S.done[a.id]).length; x.textContent = `${mine}/${all.length}`; x.parentElement.classList.toggle("full", mine === all.length); });
    if (back) document.querySelector(back)?.focus({preventScroll: true});
  }
  const after = () => { unseal(true); publish(); draw(); };
  function go(id) { const box = el("i-" + id); if (!box) return; box.scrollIntoView({block: "center"}); box.classList.add("found"); setTimeout(() => box.classList.remove("found"), 1600); box.querySelector("input")?.focus({preventScroll: true}); }

  // ---- pop-ups: up to three at once, each for its full time
  const waiting = [];
  function toast(a) { if (!S.notify) return; waiting.push(a); next(); }
  function next() {
    const box = el("toasts"); if (box.children.length >= 3 || !waiting.length) return;
    const a = waiting.shift(), card = document.createElement("div"); card.className = "toast";
    card.innerHTML = `<b>${esc(a.title)}</b><i>${num(a.points)} G</i><span>${esc(a.desc)}</span><q>${esc(a.toast)}</q>`; box.append(card);
    setTimeout(() => { card.remove(); next(); }, 15000); next();
  }

  // ---- controls
  document.addEventListener("change", e => {
    const t = e.target;
    if (t.dataset.id) { const all = [t.dataset.id, ...BY.get(t.dataset.id).parts.map((_, n) => `${t.dataset.id}/${n}`)]; if (t.checked) { all.forEach(id => SaveSync.on(id)); earn(t.dataset.id, null, true); } else { lose(t.dataset.id, true); if (!locked(t.dataset.id)) all.forEach(id => SaveSync.off(id, 1)); } S.last = t.dataset.id; after(); }
    else if (t.dataset.part) {
      const id = t.dataset.part, a = BY.get(id), have = new Set(S.parts[id] || []); t.checked ? have.add(+t.dataset.n) : have.delete(+t.dataset.n); S.parts[id] = [...have].sort((x, y) => x - y); opened.add(id); S.last = id;
      if (!t.checked) SaveSync.off(id + "/" + t.dataset.n, 1); else SaveSync.on(id + "/" + t.dataset.n);
      if (have.size >= need(a)) { SaveSync.on(id); earn(id, null, true); } else { if (S.done[id] && !locked(id)) SaveSync.off(id, 1); lose(id, false); }
      after();
    } else if (t.id === "set-file" && t.files[0]) {
      t.files[0].text().then(text => {
        let raw; try { raw = JSON.parse(text); } catch { throw Error("That file isn’t a progress file."); }
        if (!raw || raw.code !== KEY || !raw.state) throw Error("That file belongs to another guide.");
        const [state, skipped] = tidy(raw.state); S = state; faces(); for (const id of SteamSync.has) earn(id); after(); SaveSync.again(S.save); say(`Progress brought back.${skipped ? ` ${skipped} ticks no longer exist in this guide.` : ""}`);
      }).catch(err => say(err.message)); t.value = "";
    }
  });
  function look(to) { view = to; document.querySelectorAll("[data-view]").forEach(x => { const on = x.dataset.view === to; x.setAttribute("aria-selected", on); if (on && TABS) x.parentElement.scrollLeft = x.offsetLeft - (x.parentElement.clientWidth - x.offsetWidth) / 2; }); }
  const say = text => { el("set-msg").textContent = text; }, set = el("set");
  document.addEventListener("click", e => {
    const hit = s => e.target.closest(s); let b;
    if (b = hit("[data-view]")) { if (TABS && query) query = el("find").value = ""; look(b.dataset.view); draw(); }
    else if (b = hit("[data-show]")) { show = b.dataset.show; document.querySelectorAll("[data-show]").forEach(x => x.setAttribute("aria-pressed", x === b)); draw(); }
    else if (b = hit("[data-unseal]")) { S.open[b.dataset.unseal] = true; publish(); draw(); go(b.dataset.unseal); }
    else if (b = hit("[data-swap]")) { S.swap[b.dataset.swap] = true; faces(); publish(); draw(); go(b.dataset.swap); }
    else if (b = hit("[data-reveal]")) { shown.add(b.dataset.reveal); draw(); }
    else if (hit('[aria-label="Settings and corrections"]')) { say(""); const n = set.querySelector('[data-set="notify"]'); n.textContent = S.notify ? "On" : "Off"; n.setAttribute("aria-pressed", S.notify); const art = HeroArt.state(); el("set-art").textContent = art.wall || art.logo ? "Change art" : "Import art"; set.showModal(); }
    else if (hit('[aria-label="Search"]')) { el("find").focus(); el("find").scrollIntoView({block: "center"}); }
    else if (hit(".resume")) { if (show !== "all" || query) { show = "all"; query = el("find").value = ""; document.querySelectorAll("[data-show]").forEach(x => x.setAttribute("aria-pressed", x.dataset.show === "all")); draw(); } const to = S.last || (A.find(a => !S.done[a.id] && !shut(a)) || A[0]).id; if (!inTab(BY.get(to))) { look(tabOf(BY.get(to))); draw(); } go(to); }
    else if (hit("[data-art-open]") && set.open) set.close();
    else if (b = hit("[data-set]")) {
      const act = b.dataset.set;
      if (act === "close") set.close();
      else if (act === "notify") { S.notify = !S.notify; b.textContent = S.notify ? "On" : "Off"; b.setAttribute("aria-pressed", S.notify); publish(); }
      else if (act === "import") el("set-file").click();
      else if (act === "export") { const a = document.createElement("a"), u = URL.createObjectURL(new Blob([JSON.stringify({code: KEY, state: S}, null, 1)], {type: "application/json"})); a.href = u; a.download = KEY + "-progress.json"; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 60000); say("Saved to your downloads."); }
      else if (act === "reset" && confirm("Clear every tick in this guide?")) { S.done = {}; S.parts = {}; S.open = {}; S.swap = {}; S.save = {}; S.last = ""; faces(); for (const id of SteamSync.has) earn(id); after(); SaveSync.again(S.save); say(SteamSync.has.size ? `Cleared. What ${SITE} has unlocked stays.` : "Cleared."); }
    }
  });
  document.addEventListener("toggle", e => { const id = e.target.dataset?.open; if (id) e.target.open ? opened.add(id) : opened.delete(id); }, true);
  el("find").addEventListener("input", e => { query = e.target.value.trim().toLowerCase(); draw(); });
  const based = GUIDE_DATA.based;
  el("about").textContent = based ? `Based on ${based.by ? `the guide by ${based.by}` : "another guide"}, changed in Your Media Dashboard.` : `${GUIDE_DATA.typeName} guide, built without AI in Your Media Dashboard.`;
  if (SECTIONS) document.querySelector('[data-view="kind"]').textContent = "Sections";
  if (TABS) { const row = document.querySelector('[data-view="path"]').parentElement; row.classList.add("tabs"); row.setAttribute("aria-label", "Sections"); document.querySelector('[data-view="kind"]').remove(); row.insertAdjacentHTML("beforeend", TABS.map((s, n) => `<button class="pill" type="button" role="tab" data-view="s${n}" aria-selected="false">${esc(s)} <small></small></button>`).join("")); }

  faces(); unseal(false); publish(); draw();
  SteamSync.start((id, at, fresh) => { if (!BY.has(id)) return; const had = !!S.done[id]; if (at) delete S.done[id]; earn(id, at, fresh && !had); after(); });
  // What the save says is about an achievement, or about one of the parts listed under it: "its ID/2" is the third.
  const part = id => { const m = /^(.+)\/(\d+)$/.exec(id), a = m && BY.get(m[1]); return a && a.parts[m[2]] !== undefined ? [a, +m[2]] : null; };
  let fresh = [];
  SaveSync.start({kept: S.save, level: id => { if (BY.has(id)) return S.done[id] ? 1 : 0; const p = part(id); return p ? ((S.parts[p[0].id] || []).includes(p[1]) ? 1 : 0) : undefined; },
    set: (id, value, at) => {
      if (BY.has(id)) { if (!S.done[id]) fresh.push(id); return earn(id, at || "before"); }
      const [a, n] = part(id); S.parts[a.id] = [...new Set([...(S.parts[a.id] || []), n])].sort((x, y) => x - y);
      if (!S.done[a.id] && S.parts[a.id].length >= need(a)) { fresh.push(a.id); earn(a.id, at || "before"); }
    },
    finish: (ids, quiet) => { if (!quiet) for (const id of fresh) toast(BY.get(id)); fresh = []; after(); }});
})();
