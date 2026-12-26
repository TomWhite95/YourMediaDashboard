# Controller build · add-on to Stage 4

Apply this file **only when I ask for a controller build** (for example "Stage 4: [game], controller build" or "pad build"). Otherwise build the standard Stage 4 tracker and add no controller support. Everything in `04_Build_the_Tracker.md` still applies; this adds to it.

I play with a controller and use the tracker inside the **Your Overlay** app. The overlay already drives a controller on any page, but a controller build takes over that job itself, so the tracker behaves the way it was designed to. Do not build, change or ship the overlay.

**This add-on covers navigation and controller ergonomics only.** The tracker's look, layout and structure stay yours to design under Stage 4. Nothing here asks you to copy another game's tracker; the sizes below are minimums for hitting things with a pad, styled in this tracker's own way.

## How it is driven

One set of commands, driven two ways:

1. **The browser's Gamepad API**, for Edge, Xbox Game Bar or any browser. Poll it while a pad is connected and the page has focus.
2. **The game overlay.** It sets `window.__GSO_PAD__ = true` in every frame before the page runs, then calls `window.GuidePad.cmd(name, arg)` for each press. When `__GSO_PAD__` is set, stop reading the Gamepad API so every press is handled exactly once.

The Import art dialog counts as a modal: while `#art-dlg` is open, the adapter's `modal` returns it and `closeModal` closes it. Browsers open a file picker only for a mouse, keyboard or touch, so importing art is a job for one of those, and the dialog says so if a pad press tries it.

Expose exactly this on `window`:

```js
window.GuidePad = { cmd(name, arg) { /* … */ }, version: 1 };
```

| `cmd` | Arg | Does | Returns |
|---|---|---|---|
| `tab` | -1 / +1 | Previous / next section (wraps) | the new section's name (the overlay shows it) |
| `up` `down` `left` `right` | — | Move focus (rules below) | true if focus moved |
| `a` | — | Tick or untick, choose a grade, press a button | true |
| `b` | — | Close search or Settings; otherwise back to the previous section (browser only) | true if handled |
| `close` | — | Close search or Settings if one is open | **true** if it closed one, **false** if nothing was open (the overlay then closes itself) |
| `x` | — | Reveal the focused row's hidden story name | true if revealed |
| `y` | — | Open search | true |
| `menu` | — | Open Settings (or close it) | true |
| `view` | — | Resume | true |
| `card` | -1 / +1 | Previous / next card (LT / RT) | true |
| `scroll` | pixels | Scroll the page (right stick) | true |

Button map for the Gamepad API (standard mapping): A 0, B 1, X 2, Y 3, LB 4, RB 5, LT 6, RT 7, View 8, Menu 9, D-pad 12–15; left stick moves like the D-pad (threshold 0.6); right stick scrolls. D-pad and stick repeat when held: first repeat after 380 ms, then every 110 ms. In the overlay, View is reserved for its hotkeys and B closes the overlay once `close` returns false.

## Movement rules

- **Never jump.** Only scroll when the control you move to would be out of sight, and only by as much as it takes. Never recentre, never smooth-scroll a move.
- **LB/RB never scroll.** At the top of the page nothing moves. Once scrolled past the hero, keep the header where it is and change the section under it. Focus the first row that is already on screen, in place.
- **Up/down step one stop at a time:** a row (its checkbox), a grade picker (its checked grade), a card's header button, an achievement, a search result. Never step through every award chip. Follow the column you are in when cards sit side by side, and never send focus back up the page.
- **Left/right move along the row** (its award chips, Reveal, a picker's grades), then across to the card beside it.
- **Inside search or Settings**, movement stays in the modal, scrolling only within it.
- With nothing focused, the first press lands on the first row on screen.

`controller-reference.js` in Project knowledge is a working, game-independent implementation of all of the above (driver, commands and movement). Copy it into the tracker's script and give it the small adapter it describes, naming this tracker's views, navigation, modals and selectors. Adapt it to the game's layout; do not change the `GuidePad` interface or the `__GSO_PAD__` rule.

## Controller layout

While a pad is in use, put `pad` on `<body>` and switch to a controller layout. The first mouse click switches back.

- A focus mark that is obvious from the sofa: at least a 3px ring or equivalent, in the tracker's accent, with the focused row or card clearly marked as well.
- Bigger targets: checkboxes and radios at least 24px, rows at least about 44px tall, chips and section pills enlarged to match.
- A **button-hint bar** clear of the bottom-right toasts (bottom left works well), styled to suit the tracker: LB RB Sections · ✚ Move · A Tick / choose · X Reveal · Y Search · LT RT Cards · ☰ Settings · B Back, plus a short tip naming the section after LB/RB. At 390px keep only the essentials (LB/RB, Move, A, Y, B) across the bottom.
- Mark the section pills as a tab list (`role="tablist"`, each `role="tab"` with `aria-selected`), so any controller tool can find them.
- Toasts still never take focus.

## Extra checks

Run these in a real browser with a simulated standard-mapping pad (override `navigator.getGamepads` in the test page), after the eleven Stage 4 checks, and record them in a **Controller** section of the test log with the mapping table:

1. LB/RB step through every section and wrap; the hint bar shows.
2. D-pad down/up move row to row without stopping on chips; right/left reach the chips in the same row.
3. A ticks the focused row (its award unlocks) and A again unticks it.
4. Holding the D-pad repeats; the left stick moves like the D-pad.
5. A graded picker, only if this tracker has one: the D-pad lands on its checked grade, right moves along the grades, A chooses one, down goes to the picker below.
6. X reveals a hidden story name.
7. Y opens search, the D-pad moves into the results, B closes it; Menu opens Settings, the D-pad stays inside, B closes it; View resumes.
8. RT/LT jump card to card; B steps back to the previous section.
9. Pad mode enlarges targets; a mouse click leaves it.
10. With `window.__GSO_PAD__ = true` the page ignores the Gamepad API, and `GuidePad.cmd` handles `tab` (returning the section name), `down`, `a`, `y` and `close` (false with nothing open, true when it closes search).
11. No jumping: LB/RB at the top never change `scrollY`; D-pad steps scroll only when the next row would be out of sight, by about a row, never upwards when moving down; deep in a page, RB leaves the header where it was.
12. Pad mode at 390px has no horizontal overflow, and the console stays clean.

In the handoff, say it is a controller build and that the presses were simulated.
