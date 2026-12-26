# Stage 3 · Design the achievements

Run this stage when I ask for Stage 3. Read the actual `GAMERSCORE-CONTRACT.md` in Project knowledge, then `[code]-catalogue.md`, including its **Inclusion** section and its **Voice brief**. Deliver `[code]-achievements.md`: the complete list, the unlock rules and the contract mapping Stage 4 will implement. Design only around the story, the picks and the samples on the path. Work through to the finished file without stopping to ask.

## The shape of the list

**Exactly 1000G.** The final achievement is worth **100G**. It is the one that rolls the credits: completing the base game's story on my path, with any valid ending. Its predicate requires every required main story tick on that path, not only the last one, so removing an earlier step withdraws it. If the game has no credits, use the catalogue's personal finish and label it as such. Budget this 100G first, then allocate the remaining 900G. DLC and post-game have their own finishes inside the 900G.

**Fit the list to the game.** The number of achievements and their values come from this game's length, density and structure, not from a fixed formula. A two-hour game gets a short list, and a sixty-hour path through an open world gets a long one. Before writing anything, estimate the playtime of the path from the catalogue and set a rough achievement count and the main categories with how much of the 1000G each gets. Report the plan in the handoff with a one-line reason.

**A tick should feel rewarded.** Unlocks should arrive regularly over the time I actually spend playing, so ticking things off feels rewarded throughout. Prefer smaller, more frequent achievements to a few large, irregular ones, at a rate that suits the game. Every pick is on the path because it is special, so give each one its own achievement. A quest chain gets one for finishing it, and one for a step along the way if that step is a moment in its own right. Story missions can have their own too, or share in a very long story. Give each leg an award for completing everything on it. In a short game, group more and give each award more weight. Every tick must still move at least one achievement.

**Never write counting ladders.** Generic milestones like "Complete 5 side quests / Complete 10 side quests" are exactly what I do not want. A milestone must name something real: a specific member, a chain, a chapter or a leg of the path. Never ask for a whole family, because the path includes only the best of it. "First" awards are welcome when the first one is a moment in its own right, such as a first climb or a first duel, and are written as such.

**Every logged item counts, and only logged items count.** Every included member feeds at least one achievement. Every achievement's predicate uses only included IDs and game-native values I can see. Nothing excluded becomes a requirement.

**Sampled activities stay light.** A sampled minigame or repeating activity gets only a few achievements that match its sample ticks, such as having a go, winning and one natural milestone, weighted as a taste of the game rather than a grind. Never require exhaustive or endless completion.

**What counts as fair game.** The full 1000G is attainable in one playthrough, with any valid ending and no replay. Difficulty completions and extra endings are out. A game-native rating counts only where the catalogue asks for one, and a higher grade also satisfies it. Where the story branches, map the equivalent missions and picks on each branch to one shared ID. A missable pick may carry an achievement as long as the path places it safely inside its window and the tracker warns me in time. Online, multiplayer, co-op, leaderboards, real-money purchases, unobtainable content and self-imposed challenges are out. The 100G finish is always earned by the first valid ending, whichever it is.

## Points

There are no fixed point bands, but there is a fixed order of importance. Use the inclusion rule recorded for each member in the catalogue:

1. **Story is worth the most.** This tier covers main story missions, chapter and act completions, and the 100G finish. It takes the largest share of the 1000G, and a story award is worth more than any comparable award in the tiers below.
2. **The picks and the legs come next.** This tier covers every hand-picked activity, hunt, tracked find and DLC campaign, and the award for completing each leg. Weight a pick by how much of a highlight it is as well as by its length.
3. **Samples come last.** This tier covers the tastes of minigames, repeating or generated content and mass-placed targets. It takes the smallest share, at the lowest values.

Within each tier, weight each award by its effort relative to the others, so a quick task is worth less than a hard one and a small set less than a large one. A big set completion in a lower tier can outweigh a single small award in a higher tier, but each tier's total must stay below the tier above it. A short game will naturally have higher values per award, and a sprawling one lower values. In a game with little or no story, the next tier present takes the lead.

Points need not be multiples of five. Whole numbers are preferred. Use fractional values (the contract accepts up to three decimal places) only if a long list genuinely needs them, and keep them simple, such as 0.5G. Never pad a short game with filler awards to spend the budget. Raise the values instead. Report the totals by tier and by category, and adjust until the sum is exactly 1000.

## Writing each achievement

Each achievement has an **evocative title**, an **evocative description** and an **evocative victory toast**.

- **Title.** Original and short, in this game's own register as set out in the catalogue's **Voice brief**. Puns, wordplay and references are welcome only if this game would make them. Title case.
- **Description.** A plain, precise statement of the condition in title case, starting with a verb: "Complete [Quest]", "Defeat [Boss]", "Climb [Landmark]", "Finish Every Stop in [Leg]". Capitalise principal words. Keep articles, short conjunctions and short prepositions (a, an, the, and, or, of, on, in, at, to, for, by) lower case unless they come first.
- **Points** written as a number followed by G, such as "1G".
- **Victory toast.** One to three sentences in sentence case, written as if this game had written them. Follow the **Voice brief** in the catalogue for who is speaking, how they speak and how much humour there is. A horror game unsettles, a cosy game comforts, an arcade racer shouts, a noir broods. If the game shifts its tone, match the moment being rewarded. Swear only if the game does, and never more than it does. Write original lines: use the game's manner, never its actual dialogue, narration or catchphrases. Read each line back and ask whether it could belong to a different game. If it could, rewrite it. Never explain the mechanics or spoil what comes next. The voice belongs to the titles and toasts only. Descriptions, buttons, warnings and settings stay plain.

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

Use real names from this game, never placeholders. Write original text. Keep story achievements spoiler-safe: give them a safe label and description until earned (as secret achievements), then reveal the real title, description and toast.

## Deliver the implementation data

For **each** achievement give: immutable game-prefixed ID (for example `[code]-ach-0001`), title, description, points, category (use the legs of the path), list order (path order), reveal rule (visible or secret, plus a safe label), the exact unlock predicate with member IDs, groupings, ratings and branch mapping, and the toast. Add worked examples for predicates that are not obvious. Include a **reverse index** from each loggable ID or counter to every achievement it feeds, so the tracker can show what a tick contributes to.

**Contract mapping.** In a short appendix, cite the contract headings used and map them to this tracker: `earned` and `total` (1000) as numbers, `objectives.completed` / `objectives.total` as the logged units on my path, and the `achievements` snapshot of earned awards only, each with stable `id`, `title` in the exact form "Title - Description", numeric `points` and original ISO 8601 `earnedAt` with a timezone. The toast stays outside the payload. Publication happens on first load and on every tick, correction, import and reset, as a full current snapshot, via `localStorage.setItem('gamerscore', …)` and `window.MediaDashboardGamerscore?.publish(payload)` when present. Give one valid example payload based on a real early unlock in this list. Record any conflict with the contract.

**Validate with code.** Run a script over the actual list and show: achievement count, total exactly 1000, points by tier and category, tier totals in order (story above picks and legs, above samples), the average story award above the average in each lower tier, unique IDs, every predicate references existing logged IDs, every logged member feeds at least one achievement, no excluded family is referenced, sampled families never require exhaustive completion, the 100G finish requires all required story ticks, full 1000G is attainable on each distinct branch in one playthrough with any valid ending, no pick sits on the path before it opens or after it closes, no leg award depends on something outside its leg, any rating is satisfied by a higher grade, and a correction trace in which an award is removed and then re-earned with a fresh timestamp. Report any failures and checks that did not run. For a large list, checkpoint by family and validate the merged result.

**Handoff.** Deliver the file with a short, spoiler-free summary: achievement count, the split by tier and by leg with points, how branches were mapped and any judgement calls.
