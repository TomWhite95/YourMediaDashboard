# Stage 3 · Design the achievements

Run this stage when I ask for Stage 3. Read the actual `GAMERSCORE-CONTRACT.md` in Project knowledge, then `[code]-catalogue.md`, including its **Inclusion** section and its **Voice brief**. Deliver `[code]-achievements.md`: the complete list, the unlock rules and the contract mapping Stage 4 will implement. Design only around the included story. Work through to the finished file without stopping to ask.

## The shape of the list

**Exactly 1000G.** The final achievement is worth **100G**. It is the one that rolls the credits: completing the main story on my path, with any valid ending. Its predicate requires every required main story tick on that path, not only the last one, so removing an earlier step withdraws it. If the game has no credits, use the catalogue's personal finish and label it as such. Budget this 100G first, then allocate the remaining 900G across the story before it. All 1000G is reached the moment the credits roll, in one playthrough, whatever the difficulty or ending.

**Fit the list to the game.** The number of achievements and their values come from this game's length, density and structure, not from a fixed formula. A two-hour story gets a short list, and a sixty-hour one gets a long one. Before writing anything, estimate the playtime from the catalogue and set a rough achievement count and the chapters or acts with how much of the 1000G each gets. Report the plan in the handoff with a one-line reason.

**A tick should feel rewarded.** Unlocks should arrive regularly over the time I actually spend playing, so ticking things off feels rewarded throughout. Prefer smaller, more frequent achievements to a few large, irregular ones, at a rate that suits the game. As a rule, every story mission has its own achievement, and so does every act, chapter or part completed. A required boss or set piece that is a moment in its own right can have one too. In a very long story, short linking missions can share an award. In a short one, give each award more weight. Every tick must still move at least one achievement.

**Never write counting ladders.** Generic milestones like "Complete 5 missions / Complete 10 missions / Complete 20 missions" are exactly what I do not want. A milestone must name something real: a specific mission, a boss, a chapter, an act or a turning point. "First" awards are welcome when the first one is a moment in its own right, such as the end of the prologue, and are written as such.

**Every logged item counts, and only logged items count.** Every included member feeds at least one achievement. Every achievement's predicate uses only included IDs and game-native values I can see. Nothing excluded becomes a requirement.

**What counts as fair game.** Only what the credits need. Any difficulty and any rating satisfies a mission. Where the story branches, map the equivalent missions on each branch to one shared ID, so that every path reaches exactly 1000G without a replay. If a branch has a mission with no equivalent, let it feed that branch's chapter award and give it no award of its own. The 100G finish is earned by whichever valid ending I reach. Optional content, extra endings, replays, online play and unobtainable content are out.

## Points

There are no fixed point bands, but there is a fixed order of importance:

1. **The finish is worth the most.** The 100G award for reaching the credits is the largest single award wherever the list is long enough to allow it. In a very short story an act may have to be worth more.
2. **Acts and chapters come next.** Completing an act, chapter or part is worth more than any single mission in it.
3. **Missions and required steps come last.** Weight each one by its length and by how much it matters to the story, so a long finale is worth more than a short errand.

Let the values climb gently as the story goes on, so the later acts are worth a little more than the earlier ones. A short game will naturally have higher values per award, and a long one lower values.

Points need not be multiples of five. Whole numbers are preferred. Use fractional values (the contract accepts up to three decimal places) only if a long list genuinely needs them, and keep them simple, such as 0.5G. Never pad a short game with filler awards to spend the budget. Raise the values instead. Report the totals by type and by chapter, and adjust until the sum is exactly 1000.

## Writing each achievement

Each achievement has an **evocative title**, an **evocative description** and an **evocative victory toast**.

- **Title.** Original and short, in this game's own register as set out in the catalogue's **Voice brief**. Puns, wordplay and references are welcome only if this game would make them. Title case.
- **Description.** A plain, precise statement of the condition in title case, starting with a verb: "Complete [Mission]", "Defeat [Boss]", "Finish [Chapter]", "Complete the Main Story". Capitalise principal words. Keep articles, short conjunctions and short prepositions (a, an, the, and, or, of, on, in, at, to, for, by) lower case unless they come first.
- **Points** written as a number followed by G, such as "1G".
- **Victory toast.** One to three sentences in sentence case, written as if this game had written them. Follow the **Voice brief** in the catalogue for who is speaking, how they speak and how much humour there is. A horror game unsettles, a cosy game comforts, an arcade racer shouts, a noir broods. If the game shifts its tone, match the moment being rewarded. Swear only if the game does, and never more than it does. Write original lines: use the game's manner, never its actual dialogue, narration or catchphrases. Read each line back and ask whether it could belong to a different game. If it could, rewrite it. Never explain the mechanics or spoil what comes next. The voice belongs to the titles and toasts only. Descriptions, buttons, warnings and settings stay plain.

The format for the list is `Title - Description - Points.` followed by the toast on its own line. From imaginary games, for tone and capitalisation only. The point values are not a guide:

The same award in three imaginary games shows how far the voice should travel:

> **Settled In - Finish Act One - 25G.**
> (A cosy village game.) The kettle's on, the roof has stopped leaking and half the village knows your name.
>
> **Morning Count - Finish Act One - 25G.**
> (A survival horror.) You lasted until dawn. The logbook lists four keepers. You counted five.
>
> **Season Opener - Finish Act One - 25G.**
> (An arcade racer.) First over the line! Tyres smoking! Somebody wake up second place!

The labels in brackets are for this example only and never appear in a real toast.

Use real names from this game, never placeholders. Write original text. Keep story achievements spoiler-safe: give them a safe label and description until earned (as secret achievements), then reveal the real title, description and toast.

## Deliver the implementation data

For **each** achievement give: immutable game-prefixed ID (for example `[code]-ach-0001`), title, description, points, category (use the game's own chapters or acts), list order, reveal rule (visible or secret, plus a safe label), the exact unlock predicate with member IDs, groupings and branch mapping, and the toast. Add worked examples for predicates that are not obvious. Include a **reverse index** from each loggable ID or counter to every achievement it feeds, so the tracker can show what a tick contributes to.

**Contract mapping.** In a short appendix, cite the contract headings used and map them to this tracker: `earned` and `total` (1000) as numbers, `objectives.completed` / `objectives.total` as the logged units on my path, and the `achievements` snapshot of earned awards only, each with stable `id`, `title` in the exact form "Title - Description", numeric `points` and original ISO 8601 `earnedAt` with a timezone. The toast stays outside the payload. Publication happens on first load and on every tick, correction, import and reset, as a full current snapshot, via `localStorage.setItem('gamerscore', …)` and `window.MediaDashboardGamerscore?.publish(payload)` when present. Give one valid example payload based on a real early unlock in this list. Record any conflict with the contract.

**Validate with code.** Run a script over the actual list and show: achievement count, total exactly 1000, points by type and chapter, the finish as the largest award (or the reason a very short list cannot allow it), every act or chapter award above every mission inside it, unique IDs, every predicate references existing logged IDs, every logged member feeds at least one achievement, nothing optional is referenced, the 100G finish requires all required story ticks, full 1000G is attainable on each distinct path in one playthrough with any valid ending, and a correction trace in which an award is removed and then re-earned with a fresh timestamp. Report any failures and checks that did not run. For a large list, checkpoint by family and validate the merged result.

**Handoff.** Deliver the file with a short, spoiler-free summary: achievement count, the split by chapter with points, how branches were mapped and any judgement calls.
