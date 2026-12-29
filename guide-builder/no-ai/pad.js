/* A controller, for guides made without AI. It only looks at what is on the page, so the dashboard can add it to a guide that was
   made before this existed as well. The driving itself is shared/controller-reference.js, put in below. */
(() => {
  if (window.GuidePad || !document.querySelector('[data-view="path"]')) return;
  /*PAD*/
  const at = s => document.querySelector(s), views = () => [...document.querySelectorAll("[data-view]")].map(b => ({key: b.dataset.view, name: (b.firstChild?.textContent || b.textContent).trim()})), open = () => at("dialog[open]");
  const style = document.createElement("style");
  style.textContent = `.padbar,.padtip{display:none}
  body.pad .padbar{display:flex;flex-wrap:wrap;gap:5px 13px;position:fixed;left:14px;bottom:14px;z-index:50;max-width:min(690px,calc(100vw - 28px));box-sizing:border-box;padding:9px 15px;border-radius:14px;background:#1f1416;color:#f6efe9;font-size:13px;box-shadow:0 10px 30px rgba(20,10,10,.3);pointer-events:none}
  .padbar b{display:inline-block;min-width:16px;text-align:center;border:1px solid rgba(255,255,255,.4);border-radius:7px;padding:0 5px;margin-right:4px;font-weight:700}
  body.pad .padtip:not(:empty){display:block;position:fixed;left:14px;bottom:66px;z-index:50;padding:6px 14px;border-radius:12px;background:var(--accent);color:#fff;font-weight:700;pointer-events:none}
  body.pad :is(button,input,select,summary,a):focus{outline:3px solid var(--accent);outline-offset:3px;border-radius:8px}
  body.pad .item > .row input:focus{outline:none}
  body.pad .item:focus-within{outline:3px solid var(--accent);outline-offset:2px}
  body.pad .parts li:focus-within{background:rgba(127,127,127,.16);border-radius:10px;box-shadow:0 0 0 5px rgba(127,127,127,.16)}
  body.pad .guide{padding-bottom:150px}
  @media (max-width:560px){body.pad .padbar{left:0;right:0;bottom:0;max-width:none;border-radius:14px 14px 0 0;justify-content:center}.padbar .more{display:none}body.pad .padtip:not(:empty){bottom:52px}}`;
  document.head.append(style);
  const bar = document.createElement("div"), tip = document.createElement("div"); bar.className = "padbar"; bar.setAttribute("aria-hidden", "true"); tip.className = "padtip"; tip.setAttribute("role", "status");
  bar.innerHTML = [["LB RB", "Sections"], ["✚", "Move"], ["A", "Tick"], ["X", "Show a secret", 1], ["Y", "Search"], ["LT RT", "One at a time", 1], ["☰", "Settings", 1], ["B", "Back"]].map(([key, does, more]) => `<span class="${more ? "more" : ""}"><b>${key}</b>${does}</span>`).join("");
  document.body.append(bar, tip);
  // A list of parts that is folded up is one stop: its own line. Opened, each part is one.
  const folds = () => { for (const d of document.querySelectorAll("details.sub")) { d.querySelector("summary").tabIndex = 0; d.querySelector(".parts").hidden = !d.open; } };
  folds(); document.addEventListener("toggle", folds, true); new MutationObserver(folds).observe(at("#list"), {childList: true});
  const Pad = createGuidePad({
    views, currentView: () => at('[data-view][aria-selected="true"]')?.dataset.view, navigate: key => at(`[data-view="${key}"]`).click(),
    openSearch: () => at('[aria-label="Search"]').click(), openSettings: () => at('[aria-label="Settings and corrections"]').click(), resume: () => at(".resume").click(),
    modal: open, closeModal: () => open()?.close(), content: () => at("main.guide"), header: () => at("header"),
    units: ".item > .row, .parts li, summary, .meta, .pills, .set-row", cards: ".item", reveal: "[data-reveal]", hintBar: bar, hintTip: tip});
  window.GuidePad = {cmd: (name, arg) => Pad.cmd(name, arg), version: 1};
})();
