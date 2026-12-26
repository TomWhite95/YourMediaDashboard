# Stage 2 · Research the game

Run this stage when I ask for Stage 2. Use the game code from `[code]-hero.html`. Research the main story of this game from start to credits, apply the inclusion rules below automatically and record the result. Do not stop to ask me what to log. Finish with a spoiler-free breakdown of what is included and what is not. Stage 3 designs achievements only around the included content.

**Output:** `[code]-catalogue.md`.

## Establish the scope

Identify the release, patch or research cutoff, the edition I own, included and separately sold DLC, platform exceptions and content no longer obtainable. Distinguish owned, obtainable, delisted but playable if owned, expired and unknown. Use the edition and DLC I named. If something is unclear, take the most likely reading (the edition I named, plus DLC it bundles), record the assumption and carry on. Do not ask.

**Research the story completely.** Document every step a single offline player must finish to get from the opening to the credits, in order, on every branch the story can take. Work from the game's own mission list, chapter select or journal, and check it against specialist walkthroughs. For everything optional, one line per family with its rough count is enough, so I can see what was left out.

## Inclusion rules

Apply these to every family and record which rule decided it. The question is whether the credits would still roll if I skipped it. If they would, it is out.

**Always include:**

- **Main story missions.** Every mission, chapter, level or act on the way to the credits. Inventory every one individually.
- **Required steps.** Bosses, dungeons, tutorials and side activities the game forces on me before the story will continue. Where it demands a number of something, such as any three contracts, record one member with that number as a bounded counter.
- **Branches on the way.** Where the story splits, record the missions of each branch. Only the branch I take has to be logged.
- **The ending I reach.** Any valid ending finishes the guide. Record how many there are and what kind of thing decides them, but never require more than one.

**When missions are few and long.** If the story has only a handful of missions, break them down using the game's own smaller units, such as chapter select entries, sub-chapters, named areas or required bosses. Aim for something to tick roughly every half hour to an hour of play. Never invent a unit the game does not show.

**When there is no story.** Use the game's main progression to its natural finish, such as its run of levels, cups or campaign ladder, and say so.

**Exclude:**

- **Optional gameplay.** Side quests, character and faction missions that the story does not need, contracts, hunts, optional bosses, races, challenges, minigames, other modes and post-game content.
- **DLC campaigns.** Their story is not the main story, unless I named the DLC as the game.
- **Difficulty and ratings.** Any difficulty counts, and so does any medal, star, rank or grade.
- **Extra endings and replays.** Nothing may need a second playthrough, chapter select or NG+.
- **Collectibles, character building and stuff, drive-by filler, stat and feat trackers, and anything online or paid.**

**Borderline.** Decide using the credits question. If a mission is optional but the game files it under the main story, include it only if the story cannot be finished without it. Record the reasoning in one line and list it under "judgement calls" in the breakdown. Do not ask.

## Record what later stages need

Use compact tables grouped by family, with shared defaults documented once. Give the story full detail and excluded families a single reference line each.

- **Header.** Game code, edition, research date, scope, storage key, estimated playtime for the included content and a spoiler-free one-paragraph summary.
- **Voice brief.** A short, spoiler-free note Stage 3 can write from: who seems to be speaking to the player (a narrator, a companion, a radio, nobody), the register and rhythm (terse, lyrical, breathless, formal), how much humour there is and what kind, whether it swears and how strongly, the period and vocabulary, words and images that belong to this world, where the tone shifts, and three things that would sound wrong here. Base it on the game's own writing and on how critics describe its tone. Describe the manner only, and quote none of its lines.
- **Content.** For each included member: stable game-prefixed kebab-case ID (for example `[code]-lookout-north-ridge-03`), official name, spoiler-safe label and the point at which the real name can be revealed, inclusion rule (mission, required step, branch or ending, which also guides its points in Stage 3), chapter or act, position in the story, how it starts, an observable finish ("done when"), and source IDs. Give every separately named main story mission its own record, using official chapters, acts or sequences as containers.
- **Grouping.** The game-native groupings that make sets meaningful: chapters, acts, parts, regions or named arcs. Stage 3 builds its milestones from these groupings, not from arbitrary counts.
- **Availability.** Points of no return, branch-exclusive members and which mission on each branch is the equivalent of which, endings and what kind of thing decides each (without spoilers in the summary), and any evidenced progress-breaking bug. Identify the action that rolls the credits, or, if there is none, set a finite personal finish.
- **Logging.** For each kind of story member, the unit I would tick, whether identity matters (individual ticks) or quantity suffices (a bounded counter), and any member the game grants automatically.

**Sources.** Record the exact URLs retrieved, the site or author and what each supports. Prefer authoritative and specialist sources and cross-check the mission list, its order and its branches. Keep a brief discrepancy ledger. Show the expected number of missions per chapter, the verified count and any unresolved gap. Never leave out a mission the story requires. If the evidence runs out, name the exact gap. Put spoilers below the summary and label them.

## Finalise and break it down

Add an **Inclusion** section to the catalogue: every family with Included or Excluded, the rule that decided it and the one-line reason for judgement calls. Check for aliases, duplicates, missing IDs and version mismatches.

Then reply in chat with a spoiler-free **breakdown**:

1. **Included.** The shape of the story: how many acts or chapters, how many missions in each, any required extras, and rough time. Describe the size, never the plot. Give only how many endings there are and roughly what kind of thing decides them.
2. **Excluded.** One line per family with its rough count, so I can see it was considered.
3. **Judgement calls and assumptions.** Borderline decisions, edition assumptions, unverified totals and points of no return, each in one line.

Then stop. If I want to change something, I will say so, and you update the catalogue.

**Handoff.** Stage 3 needs the Voice brief and every included member with a stable ID, its place in the story, its finish, its inclusion rule, the branches and the credits-rolling action. For a large game, research in batches, save the working file, and end each batch with a manifest of completed families, counts, open evidence and the next batch. Give the full breakdown once the whole inventory is done.
