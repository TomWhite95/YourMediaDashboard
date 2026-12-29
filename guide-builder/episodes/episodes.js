
/* The guide. Everything it knows is in the episode-data block; everything ticked is kept under one storage key. */
const SHOW = JSON.parse(document.getElementById("episode-data").textContent);
(() => {
  const E = SHOW.episodes, BY = new Map(E.map((e, i) => [e.id, i])), KEY = document.documentElement.dataset.code + "-tracker-v1";
  const el = id => document.getElementById(id), esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const seasons = [...new Set(E.map(e => e.s))], seasonName = s => s ? `Season ${s}` : "Specials", many = seasons.length > 1;
  let S = {done: {}, last: "", veil: false}, show = "all", query = "", shown = new Set(), folded = null, at = null, timer = 0;

  // ---- dates
  const pad = n => String(n).padStart(2, "0"), today = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
  const isOut = e => e.out ? true : !e.date ? false : e.from && Number.isFinite(Date.parse(e.from)) ? Date.now() >= Date.parse(e.from) : today() >= e.date;
  function longDate(value, weekday) {
    const d = new Date(value + "T12:00:00"), n = d.getDate(), th = n % 10 === 1 && n !== 11 ? "st" : n % 10 === 2 && n !== 12 ? "nd" : n % 10 === 3 && n !== 13 ? "rd" : "th";
    return `${weekday ? d.toLocaleDateString("en-GB", {weekday: "long"}) + " " : ""}${n}${weekday ? th : ""} ${d.toLocaleDateString("en-GB", {month: "long"})} ${d.getFullYear()}`;
  }
  const due = e => !e.date ? "Date not announced yet" : e.date <= today() ? "Due today" : `Due ${longDate(e.date, true)}`;

  // ---- keeping what is ticked. Ticks for episodes this page doesn't list are kept too, in case they come back.
  function tidy(raw) {
    const out = {done: {}, last: typeof raw.last === "string" ? raw.last.slice(0, 40) : "", veil: raw.veil === true};
    for (const [id, at] of Object.entries(raw.done || {}).slice(0, 6000)) if (/^tvm-\d{1,12}$/.test(id)) out.done[id] = Number.isFinite(Date.parse(at)) ? new Date(at).toISOString() : "";
    return out;
  }
  try { const raw = JSON.parse(localStorage.getItem(KEY) || "null"); if (raw && typeof raw === "object") S = tidy(raw); } catch {}
  const seen = e => Object.prototype.hasOwnProperty.call(S.done, e.id);
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} };
  // After the furthest one watched, or else the first one that was skipped. The dashboard works it out the same way.
  function nextUp() {
    let far = -1; E.forEach((e, i) => { if (seen(e)) far = i; });
    const a = E.find((e, i) => i > far && !seen(e)), b = E.find(e => !seen(e));
    return [a, b].find(e => e && isOut(e)) || a || b || null;
  }

  // ---- drawing
  const covered = e => S.veil && !seen(e) && !shown.has(e.id), label = e => e.n === null ? "Special" : `Episode ${e.n}`, short = e => e.n === null ? "special" : `${many || e.s > 1 ? `S${e.s} ` : ""}E${e.n}`;
  const matches = e => (show === "all" || (show === "done") === seen(e)) && (!query || `${covered(e) ? label(e) : `${e.title} ${e.about}`} s${e.s}e${e.n}`.toLowerCase().includes(query));
  function item(e) {
    const done = seen(e), out = isOut(e), veil = covered(e), id = esc(e.id), plainName = e.n !== null && e.title === `Episode ${e.n}`;
    const facts = [!out && !done ? `<span class="due">${esc(due(e))}</span>` : e.date ? esc(longDate(e.date)) : "", e.min ? `${e.min} min` : "", done && S.done[e.id] ? `Watched ${esc(new Date(S.done[e.id]).toLocaleDateString("en-GB", {day: "numeric", month: "short", year: "numeric"}))}` : ""].filter(Boolean).join(" · ");
    return `<li class="item ${done ? "done" : out ? "" : "later"}" id="i-${id}"><label class="row"><input type="checkbox" data-id="${id}" ${done ? "checked" : ""}><span><b>${e.n === null ? "<i>Special</i> " : `<i>${e.n}.</i> `}${veil ? "Not seen yet" : plainName ? "Episode " + e.n : esc(e.title)}</b><span class="when">${facts}</span></span></label>${
      veil ? `<p class="about"><button class="link" type="button" data-reveal="${id}">Show it</button></p>` : e.about ? `<p class="about">${esc(e.about)}</p>` : ""}</li>`;
  }
  function draw() {
    const focus = document.activeElement, back = focus?.dataset?.id ? `[data-id="${CSS.escape(focus.dataset.id)}"]` : focus?.dataset?.all ? `[data-all="${focus.dataset.all}"]` : focus?.dataset?.season ? `#s-${focus.dataset.season} summary` : "";
    const got = E.filter(seen).length, percent = Math.floor(100 * got / E.length), next = nextUp(), waiting = E.filter(e => !seen(e) && isOut(e)).length, mark = el("progress-mark");
    // The season you're in is open, the others are folded. After that they stay the way you leave them.
    if (!folded) { at = next ? next.s : seasons[0]; folded = new Set(many ? seasons.filter(s => s !== at) : []); }
    else if (next && next.s !== at) { at = next.s; folded.delete(at); }   // on to the next season
    mark.dataset.completed = got; mark.dataset.total = E.length;
    el("count").textContent = `${got} / ${E.length} episodes`; el("percent").textContent = percent + "%"; el("bar").style.width = 100 * got / E.length + "%"; el("left").textContent = waiting ? `${waiting} to watch now` : "";
    el("next").innerHTML = !next ? `<div><b>${SHOW.status === "Ended" || SHOW.seasons !== "all" ? "All watched" : "You’re up to date"}</b><span>${SHOW.status === "Ended" || SHOW.seasons !== "all" ? "That was the last one in this guide." : "No new episode has been announced yet."}</span></div>`
      : isOut(next) ? `<div><b>Next episode available</b><span>${esc(short(next))}${covered(next) || next.title === `Episode ${next.n}` ? "" : " · " + esc(next.title)}</span></div><button class="btn main" type="button" data-watched="${esc(next.id)}">I’ve watched it</button>`
      : `<div><b>${next.date ? "Next episode due " + (next.date <= today() ? "today" : esc(longDate(next.date, true))) : "Next episode: date not announced yet"}</b><span>${esc(short(next))}</span></div>`;
    const searching = query || show !== "all", parts = seasons.map(s => {
      const all = E.filter(e => e.s === s), rows = all.filter(matches), have = all.filter(seen).length, ready = all.filter(e => isOut(e) || seen(e)), full = ready.length && ready.every(seen);
      return rows.length ? `<details class="season" id="s-${s}" data-fold="${s}" ${searching || !folded.has(s) ? "open" : ""}><summary data-season="${s}"><h2>${seasonName(s)}</h2><small>${have} of ${all.length}</small>${ready.length ? `<button class="btn" type="button" data-all="${s}">${full ? "Untick all" : "Tick all"}</button>` : ""}</summary><ul class="list">${rows.map(item).join("")}</ul></details>` : "";
    }).join("");
    el("list").innerHTML = parts || '<p class="none">Nothing here.</p>';
    document.querySelector(".crumb").innerHTML = `${esc(SHOW.show)} / <b>${esc(SHOW.one || "Episodes")}</b>`;
    if (back) document.querySelector(back)?.focus({preventScroll: true});
    // When the next one comes out while the page is open, it says so.
    clearTimeout(timer); timer = setTimeout(draw, 10 * 60 * 1000);
  }
  const after = () => { save(); draw(); };
  function go(id) {
    const e = E[BY.get(id)]; if (!e) return; if (show !== "all" || query) reset(); folded.delete(e.s); draw();
    const box = el("i-" + id); if (!box) return; box.scrollIntoView({block: "center"}); box.classList.add("found"); setTimeout(() => box.classList.remove("found"), 1600); box.querySelector("input")?.focus({preventScroll: true});
  }
  function reset() { show = "all"; query = el("find").value = ""; document.querySelectorAll("[data-show]").forEach(x => x.setAttribute("aria-pressed", x.dataset.show === "all")); }

  // ---- ticking
  let bye = 0;
  function toast(text, name, act) {
    clearTimeout(bye); el("toasts").innerHTML = `<div class="toast"><span>${esc(text)}</span><button type="button">${esc(name)}</button></div>`;
    el("toasts").querySelector("button").onclick = () => { el("toasts").innerHTML = ""; act(); }; bye = setTimeout(() => { el("toasts").innerHTML = ""; }, 12000);
  }
  const watch = (list, at) => { for (const e of list) if (!seen(e)) S.done[e.id] = at; };
  function tick(id, on) {
    const i = BY.get(id), e = E[i]; if (!e) return; S.last = id;
    if (!on) { delete S.done[id]; el("toasts").innerHTML = ""; after(); return; }
    S.done[id] = new Date().toISOString(); after();
    const missed = E.slice(0, i).filter(x => !seen(x) && x.n !== null && isOut(x));   // joining in halfway: offer the ones before it
    if (missed.length) toast(`${missed.length === 1 ? "One earlier episode isn’t" : `${missed.length} earlier episodes aren’t`} ticked.`, missed.length === 1 ? "Tick it too" : "Tick them too", () => { const kept = {...S.done}; watch(missed, ""); after(); toast("Ticked.", "Undo", () => { S.done = kept; after(); }); });
    else el("toasts").innerHTML = "";
  }

  // ---- controls
  const say = text => { el("set-msg").textContent = text; }, set = el("set"), paintVeil = () => { const b = set.querySelector('[data-set="veil"]'); b.textContent = S.veil ? "On" : "Off"; b.setAttribute("aria-pressed", S.veil); };
  document.addEventListener("change", ev => {
    const t = ev.target;
    if (t.dataset.id) tick(t.dataset.id, t.checked);
    else if (t.id === "season" && t.value) { const s = +t.value; if (show !== "all" || query) reset(); folded.delete(s); draw(); el("s-" + s)?.scrollIntoView({block: "start"}); t.value = ""; }
    else if (t.id === "set-file" && t.files[0]) {
      t.files[0].text().then(text => {
        let raw; try { raw = JSON.parse(text); } catch { throw Error("That file isn’t a progress file."); }
        if (!raw || raw.code !== KEY || !raw.state) throw Error("That file belongs to another guide.");
        S = tidy(raw.state); paintVeil(); after(); say("Progress brought back.");
      }).catch(err => say(err.message)); t.value = "";
    }
  });
  document.addEventListener("click", ev => {
    const hit = s => ev.target.closest(s); let b;
    if (b = hit("[data-all]")) {
      ev.preventDefault(); const s = +b.dataset.all, ready = E.filter(e => e.s === s && (isOut(e) || seen(e))), kept = {...S.done};
      if (ready.every(seen)) for (const e of ready) delete S.done[e.id]; else watch(ready, new Date().toISOString());
      after(); toast(`${seasonName(s)} ${ready.every(seen) ? "ticked" : "unticked"}.`, "Undo", () => { S.done = kept; after(); });
    }
    else if (b = hit("[data-watched]")) tick(b.dataset.watched, true);
    else if (b = hit("[data-show]")) { show = b.dataset.show; document.querySelectorAll("[data-show]").forEach(x => x.setAttribute("aria-pressed", x === b)); draw(); }
    else if (b = hit("[data-reveal]")) { shown.add(b.dataset.reveal); draw(); }
    else if (hit('[aria-label="Settings and corrections"]')) { say(""); paintVeil(); const art = HeroArt.state(); el("set-art").textContent = art.wall || art.logo ? "Change art" : "Import art"; set.showModal(); }
    else if (hit('[aria-label="Search"]')) { el("find").focus(); el("find").scrollIntoView({block: "center"}); }
    else if (hit(".resume")) go((nextUp() || E[E.length - 1]).id);
    else if (hit("[data-art-open]") && set.open) set.close();
    else if (b = hit("[data-set]")) {
      const act = b.dataset.set;
      if (act === "close") set.close();
      else if (act === "veil") { S.veil = !S.veil; shown.clear(); paintVeil(); after(); }
      else if (act === "import") el("set-file").click();
      else if (act === "export") { const a = document.createElement("a"), u = URL.createObjectURL(new Blob([JSON.stringify({code: KEY, state: S}, null, 1)], {type: "application/json"})); a.href = u; a.download = KEY + "-progress.json"; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 60000); say("Saved to your downloads."); }
      else if (act === "reset" && confirm("Clear every tick in this guide?")) { for (const e of E) delete S.done[e.id]; S.last = ""; after(); say("Cleared."); }
    }
  });
  document.addEventListener("toggle", ev => { const s = ev.target.dataset?.fold; if (s === undefined || query || show !== "all") return; ev.target.open ? folded.delete(+s) : folded.add(+s); }, true);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) draw(); });
  el("find").addEventListener("input", ev => { query = ev.target.value.trim().toLowerCase(); draw(); });
  if (many) { el("jump").hidden = false; el("season").innerHTML = '<option value="">Choose…</option>' + seasons.map(s => `<option value="${s}">${seasonName(s)}</option>`).join(""); }
  el("maze").href = `https://www.tvmaze.com/shows/${SHOW.maze}`;
  if (E.some(e => e.wiki)) el("wiki").innerHTML = ', and some descriptions from <a href="https://en.wikipedia.org/" rel="noopener noreferrer">Wikipedia</a>, under the same licence';
  el("checked").textContent = /^\d{4}-\d\d-\d\d$/.test(SHOW.checked) ? `List checked ${longDate(SHOW.checked)}.` : "";

  save(); draw();
})();
