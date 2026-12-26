# Stage 3 · Design the achievements

Run this stage when I ask for Stage 3. Read the actual `GAMERSCORE-CONTRACT.md` in Project knowledge, then `[code]-catalogue.md`, including its **Inclusion** section and its **Voice brief**. Deliver `[code]-achievements.md`: the complete list, the unlock rules and the contract mapping Stage 4 will implement. Design only around the catalogue's members, scenes and categories. Work through to the finished file without stopping to ask.

## Rule one: cheats count

An achievement marks something that happened in my game. It never cares how. Money from a cheat code buys a real zoo. A boss beaten in god mode is beaten. No title, description, toast, condition, category or note may mention, reward, discourage or joke about using or not using cheats, mods, easy settings or reloaded saves. Never write "without", "unaided", "legitimately", "in one go", "on hard" or anything that means the same. If a condition would only be impressive without cheats, change what it celebrates: the story of it, not the feat.

## The shape of the list

**Exactly 1000G.** One award is worth **100G**: **the big one**, for making this world mine. It unlocks when I have earned **600G of the other 900G, in any mix whatsoever**. It never asks for the campaign, a particular scene or a full list. Nobody plays a sandbox to a checklist's ending, so the big one arrives while there is still plenty left to play with. Allocate the remaining 900G across the rest.

**Fit the list to the game.** The number of achievements comes from how much there is to do in this game, not from a formula. A small toy gets a short list and a sprawling builder gets a long one. Before writing anything, set a rough count and how much of the 900G each category gets. Report the plan in the handoff with a one-line reason.

**Reward the moment.** Most members get an achievement of their own, because each is on the list for being fun to do once. Very small ones may share, two or three to an award, when they belong together. Every tick must move at least one achievement, and in the first half hour of play something should unlock every few minutes.

**Awards for the two views.**

- **Scenes.** Each scene on the Path has an award for doing **any four of its things** (any three in a short scene). It celebrates the premise, as if I had told that story. Never ask for a whole scene.
- **Categories.** Each category on the List has an award for having done **about half of it**, worded around what I have become, such as a proper animal person, never as a count.
- Both views feed the same awards. Switching view never changes a score.

**My own story.** The tracker lets me write goals of my own. Give exactly three small awards to them: finishing the first goal I set myself, finishing a third, and writing a line in the story journal. They are worth the same whatever I wrote.

**Never write counting ladders**, such as "Build 5 / Build 10 / Build 25". A counter from the catalogue may complete one award.

**Every logged item counts, and only logged items count.** Every included member feeds at least one achievement. Every predicate uses only included IDs, scene and category thresholds, my own goals and the 600G rule. Nothing excluded becomes a requirement.

**Nothing can be lost.** No award depends on order, timing, a branch, a single save or anything else that can shut me out. The campaign is one category, and no award outside it needs a campaign tick.

## Points

Points follow how memorable a thing is, never how hard it is. Use the size recorded in the catalogue:

1. **Big** moments are worth the most.
2. **Medium** ones come next, together with the scene and category awards.
3. **Small** ones come last, but there are many of them, so they add up.

The average big award is worth more than the average medium one, and the average medium one more than the average small one. The campaign's share of the 1000G is no larger than that of any other well-filled category. Points need not be multiples of five. Prefer whole numbers. Use fractional values (the contract accepts up to three decimal places) only if a long list genuinely needs them, and keep them simple, such as 0.5G. Never pad a small game with filler to spend the budget. Raise the values instead. Report the totals by size and by category, and adjust until the sum is exactly 1000.

## Writing each achievement

Each achievement has an **evocative title**, an **evocative description** and an **evocative victory toast**.

- **Title.** Original and short, in this game's own register as set out in the catalogue's **Voice brief**. Puns, wordplay and references are welcome only if this game would make them. Title case.
- **Description.** A plain, precise statement of what happened, in title case, starting with a verb: "Open [Attraction]", "Raise a [Creature]", "Let the [Disaster] Do Its Worst". Capitalise principal words. Keep articles, short conjunctions and short prepositions (a, an, the, and, or, of, on, in, at, to, for, by) lower case unless they come first.
- **Points** written as a number followed by G, such as "1G".
- **Victory toast.** One to three sentences in sentence case, written as if this game had written them. Follow the **Voice brief** in the catalogue for who is speaking, how they speak and how much humour there is. A horror game unsettles, a cosy game comforts, an arcade racer shouts, a noir broods. If the game shifts its tone, match the moment being rewarded. Swear only if the game does, and never more than it does. Write original lines: use the game's manner, never its actual dialogue, narration or catchphrases. Read each line back and ask whether it could belong to a different game. If it could, rewrite it. Never explain the mechanics or spoil what comes next. The voice belongs to the titles and toasts only. Descriptions, buttons, warnings and settings stay plain.
- **Write to a storyteller.** The toast speaks to someone whose own story just gained a scene. Leave room for theirs: react to what happened, and never tell me why I did it or what it means for my story.

The format for the list is `Title - Description - Points.` followed by the toast on its own line. From imaginary games, for tone and capitalisation only. The point values are not a guide:

The same award in three imaginary games shows how far the voice should travel:

> **Little Boat, Big Morning - Buy the Harbour Skiff - 1G.**
> (A cosy fishing game.) She wobbles a bit, but the heron seems to approve. Pack a sandwich.
>
> **What the Tide Returned - Buy the Harbour Skiff - 1G.**
> (A survival horror.) It floats. The scratches are on the inside.
>
> **Full Throttle - Buy the Harbour Skiff - 1G.**
> (An arcade racer.) Engine hot! Nose up! That harbour speed limit never stood a chance!

The labels in brackets are for this example only and never appear in a real toast.

Use real names from this game, never placeholders. Write original text. Keep campaign achievements spoiler-safe: give them a safe label and description until earned (as secret achievements), then reveal the real title, description and toast. Everything else is visible from the start, because the list is where I look for ideas.

## Deliver the implementation data

For **each** achievement give: immutable game-prefixed ID (for example `[code]-ach-0001`), title, description, points, size, category, scene, list order, reveal rule (visible, or secret plus a safe label for the campaign), the exact unlock predicate with member IDs or thresholds, and the toast. Include a **reverse index** from each loggable ID or counter to every achievement it feeds, so the tracker can show what a tick contributes to.

**Contract mapping.** In a short appendix, cite the contract headings used and map them to this tracker: `earned` and `total` (1000) as numbers, `objectives.completed` / `objectives.total` as the logged members of the list (my own goals stay out of both), and the `achievements` snapshot of earned awards only, each with stable `id`, `title` in the exact form "Title - Description", numeric `points` and original ISO 8601 `earnedAt` with a timezone. The toast and everything I write myself stay outside the payload. Publication happens on first load and on every tick, correction, import and reset, as a full current snapshot, via `localStorage.setItem('gamerscore', …)` and `window.MediaDashboardGamerscore?.publish(payload)` when present. Give one valid example payload based on a real early unlock in this list. Record any conflict with the contract.

**Validate with code.** Run a script over the actual list and show: achievement count, total exactly 1000, points by size and category, unique IDs, every predicate references existing logged IDs, every member feeds at least one achievement, every member has one scene and one category, scene and category awards never need more than the thresholds above, the big one unlocks at 600G of the other 900G for at least three very different random mixes including one with no campaign ticks at all, full 1000G is reachable by ticking everything in a shuffled order, no wording breaks rule one (search titles, descriptions and toasts for "cheat", "without", "unaided", "legit", "hard mode", "no damage" and similar), and a correction trace in which an award is removed and then re-earned with a fresh timestamp. Report any failures and checks that did not run. For a large list, checkpoint by category and validate the merged result.

**Handoff.** Deliver the file with a short, spoiler-free summary: achievement count, the split by category and by scene with points, and any judgement calls.
