# Adding a guide, redesigned

A design to build from. **Nothing in the app has changed on this branch.** It only adds this folder.

- **[mock-up.html](mock-up.html)**: download it and open it in a browser. Every button works. It uses the dashboard's own colour names, so the styles can be copied across.
- **[dares-pack-1.txt](dares-pack-1.txt)**: the dares.
- **[screens](screens)**: a picture of every screen, at phone size. Two are at computer size as well.

To open one screen by itself, add `?screen=choose&game=1` to the address, and `&ai=1` for a guide an AI built. Screens: `guides`, `game`, `choose`, `manual`, `ask`, `change`, `dealt`, `none`. Games: 0 Call of Duty, 1 Planet Zoo 2, 2 Commandos 3, 3 007: Agent Under Fire, 4 The Purring Quest, 5 a game nobody's heard of.

## How it goes

1. **Pick a game** on Guides, or press **Add a guide** on the game's own page, which skips this step.
2. **Pick one of three:** Automatic, Manual, Guide Mapping.
3. **Automatic** matches the guide to the game by itself, adds it, and goes to the dares.
4. **Manual** offers a ready-made guide if there is one, or making one with or without AI.
5. **Dares** ask if you want any and how often. Then you're in your guide.

## The three choices

| Choice | When | What it does |
| --- | --- | --- |
| **Automatic** (Recommended) | The game has achievements on Steam or RetroAchievements, or somebody has shared a guide with the label `guide-automatic` | Adds it and goes to the dares |
| **Automatic**, Connect Steam | It would come from Steam, and Steam isn't connected | A **Connect Steam** button. Come back to this page afterwards |
| **Automatic**, greyed out | None of those | "Nobody's made one for this game yet", and the request link |
| **Manual** | Always | Goes to the Manual page |
| **Guide Mapping (Advanced)** | Always greyed out for now | Nothing. **Don't link it up yet** |

**Manual page:** "Somebody's already made one" only shows when there's a shared guide for the game that you tick by hand. Without one, the page is only With AI and Without AI. Those two go to the pages there are now (`make` and `build`), with the game filled in. Tom is redesigning both. When the guide's built, both go on to the dares.

## Keep these

They're on the Guides page today and need to stay:

- Add a guide I've already got
- Make a TV episode guide, when TV is on
- **Do all my Steam games at once.** It isn't in the mock-up. Put it with the other two at the bottom
- What ticks itself, and Settings
- See all the ready-made guides
- With only TV turned on, the page as it is now

## Dares

**Which kind of game:** the dashboard works it out. Nobody picks anything unless it's wrong or stuck.

1. **Wikipedia first**, as it does for decks: "It's a shooter. Wikipedia says so."
2. **Then Steam**, when Wikipedia has no page or no genre: "It's a platformer. Steam says so." The Purring Quest is one like this. Use the tags players give a game, like Platformer. Steam's own genres, like Indie, are too broad.
3. **Then ask**, when neither knows. The 12 boxes come up straight away with "What sort of game is it?" and nothing picked. **That's the one** can't be pressed until a box is. **No dares, ta** is there too, so nobody has to answer to get to their guide.

**No it isn't** opens the same boxes with "My mistake. What is it?" and the guess already picked. The smaller kinds under a box can always be skipped. Remember the answer for that game.

**How often:** from the number of objectives in the guide. One dare for every so many, with a least and a most, spread across the whole guide.

| Choice | One for every | Least | Most | 31 objectives | 107 | 618 |
| --- | --- | --- | --- | --- | --- | --- |
| Regular, keep things fresh | 8 | 3 | 25 | 4 | 13 | 25 |
| **Every now and then** (already picked) | 15 | 2 | 12 | 2 | 7 | 12 |
| Rarely | 30 | 1 | 6 | 1 | 4 | 6 |

**In the game:**

- A dare turns up after an objective, once any achievement pop-up has gone. One at a time.
- **Ctrl+Shift+E** I'll do it. **Ctrl+Shift+R** swap it, once. **Ctrl+Shift+T** not this one. The overlay already uses G, X, B and J, so these three are free there.
- Then it hides. After the next objective it asks if you did it: E for yes, T for no. Not answering means not yet.
- Only objectives ticked while you play count. A first sync that ticks fifty deals nothing.

**No points.** Dares never touch the Gamerscore, the dashboard's scores or championships. The guide keeps its own count, like "4 of 7 dares done".

**Which dares:** see [Where the dares come from](#where-the-dares-come-from). The pack is [dares-pack-1.txt](dares-pack-1.txt), 3,246 of them for 60 kinds of game. The top of the file explains it. The two labels on the end of each line and the `wiki:` tags are new, so `packs.py` doesn't read them yet. Don't deal one somebody has had until they've been through the rest.

**Football comes in two sorts.** A dare labelled `fullpitch` needs corners, throw-ins or two halves, and one labelled `street` needs walls and tricks. If the genre or the first lines on Wikipedia say street, indoor, five-a-side or futsal, leave out `fullpitch`. Otherwise leave out `street`. FIFA Street 2 is a good one to test.

## Where the dares come from

```mermaid
flowchart TD
  A[Guide is ready] --> B{Did an AI build it?}
  B -->|No| C[Work out the kind of game]
  C --> D[Deal at random from the pack]
  B -->|Yes| E{Did it bring dares that pass the checks?}
  E -->|Yes| F[Use the ones it picked]
  E -->|No, or not enough| C
```

| Guide | Dares |
| --- | --- |
| Automatic, from Steam or RetroAchievements | Dealt from the pack |
| Somebody's already made one | Its own, if it has them. If not, dealt from the pack |
| Without AI | Dealt from the pack |
| **With AI** | **Picked from the pack by the AI, for that game. Up to one in five can be new, when it beats what's in the pack** |

The dashboard never asks an AI for dares by itself. They come with the guide, so they cost nothing extra afterwards.

### Without AI

The site doesn't know what's in a game, so some dares are **sure** and some are **maybes**. Nothing gets hidden: the maybes are often the best ones. A maybe that doesn't fit costs the player nothing.

Every section in the pack says what those games **nearly always have**, like `has: gun, enemies` for shooters.

1. **Find the sections:** every kind Wikipedia, Steam or the player gives, and the ones in their `in:`.
2. **Skip `world` for side-on, 2D and text games.** Look for side-scrolling, 2D, 2.5D, top-down, isometric or text-based in the genre or the first lines on Wikipedia. Platformers and fighting games skip it already.
3. **Add up the `has:` of all those sections.** A dare is **sure** if everything it needs is on that list, or it needs nothing (`-`). Any other is a **maybe**.
4. **Read the game's Wikipedia page for clues,** all of it, not only the top. "Drive", "car" or "vehicle" adds `vehicle, roads`. "Squad", "teammate" or "co-op" adds `friends`. "Animal" adds `animals`. "Horse" adds `animals, mount`. "Swim" adds `water`. "Magic" or "spell" adds `magic`. "Costume", "outfit" or "disguise" adds `clothes`. Match whole words, and count one and many the same: Red River's page says "vehicle sections" and never "vehicles". A maybe with a clue becomes sure.
5. **Mix the hand:** out of five, three from the game's own sections, one from the bigger groups, one from `any`. With no bigger group, four and one. Up to two in five can be maybes, and the first dare of a guide is always sure.
6. **Football:** see above. Never deal `fullpitch` in a street game, or `street` in a full-size one. These aren't maybes.

**When a maybe turns up,** the card has one more line: "Not in this game? Swap it free."

- **Ctrl+Shift+R** swaps it for a sure one, and the player still has their normal swap.
- It remembers. The second time a player swaps a maybe that needs the same thing, that thing is off the list for that game: no more car dares where there are no cars.
- Press **E** on one, and what it needs is sure from then on for that game. The more somebody plays, the better the dares fit.

Test it with Deadlight, which has no armour or base building, and The Saboteur, which has cars.

### With AI

1. **Send only the part of the pack that game needs:** its own section, the ones in `in:`, and `any`. That's 10 to 40 KB, not the whole 276. It goes in with the other files the AI gets. If the kind of game isn't known, send the section names first and let the AI say which it needs.
2. **The AI picks after it has researched the game,** so it knows what's in it and when. Tell it which console or computer the player's copy is on. Forza Horizon 2 has rain and an open world on Xbox One, and neither on Xbox 360. It always hands over enough for **Regular**, each with a spare for Ctrl+Shift+R.
3. **They travel in the guide,** in one block of plain JSON just before the main script, like the save map:

```html
<script type="application/json" id="guide-dares" data-guide>
{"v":1,"dares":[
  {"title":"Hero Walk","text":"Walk away from the next finished job slowly, in the middle of the frame","from":"pack","after":"m03",
   "spare":{"title":"Public Nuisance","text":"Cause a very small problem, then leave","from":"pack"}},
  {"title":"...","text":"...","from":"new","after":null,"spare":{"title":"...","text":"...","from":"new"}}
]}
</script>
```

4. **`after` is the id of an objective,** when a dare only makes sense from there on. The dashboard doesn't deal it before that one is ticked. `null` means any time.
5. **The dashboard deals how many the player asked for,** spread out evenly. On Rarely, the rest stay in the guide in case they change their mind.
6. **It checks them first:** a title and text on every one, no title twice, plain text only, no more than 140 characters, and any with `from: pack` really in the pack. It drops the ones that fail and fills the gaps from the pack. More new ones than one in five is allowed, but worth a note in the log.
7. **On the dares page** the box says "Picked for this game", with no "No it isn't", because nothing was guessed.

New ones stay in that guide. **They don't go in the pack unless Tom says so.**

### What to tell the AI

Add this to the instructions, after the research and before it builds the page:

```text
DARES
You have a list of dares. They are small, silly things to do while
playing. They have nothing to do with the achievements or the score.

1. Work out how many: one for every 8 objectives, at least 3 and at
   most 25. Pick that many, and a spare for each.
2. Go through the list first. Pick the ones that are funniest in THIS
   game. Skip any that need something the game hasn't got. Check the
   version for the player's own console: it can be a different game.
3. Copy the ones you pick word for word, with "from": "pack".
4. You may write up to one in five yourself (one in a hand of three
   to nine), and only when it's funnier than what's left in the list.
   Make it about something only this game has. Mark it "from": "new".
   If the list really runs out of ones that fit, you may write more.
   Writing none is fine.
5. If a dare only works later in the game, put the id of the objective
   it should come after in "after". If not, use null.
6. Mix them up: some to do in the game, some out loud, quick and slow.
   No two alike, and none the same as an achievement.
7. A new dare is one plain sentence, under 140 characters, in the same
   dry British voice as the list. You must be sure it can be done.
8. Never: real money, bothering people online, anything that could lose
   or spoil a save, anything unsafe in real life, or a story spoiler.
9. They are sealed. Don't list, quote or hint at them in the chat.
   Only say how many there are.
```

## The 12 boxes

Each leads to these sections of the dares file:

| Box | Without a smaller kind | Smaller kinds |
| --- | --- | --- |
| Shooting | shooter | lightgun, shmup, online, immersive |
| Fighting or sneaking | fighting, stealth | brawler, ring, stealth, rtt |
| Exploring and RPGs | openworld, rpg | openworld, jrpg, soulslike, crawler, creature, mmo |
| Jumping about | platformer | metroidvania, roguelike |
| Scary or surviving | horror, survival | horror, survival, sandbox |
| Stories and puzzles | adventure, puzzle | pointclick, visualnovel, puzzle, matching, artwalk |
| Building and looking after | building, life | zoo, city, tycoon, farming, pet, god, life |
| Driving or flying | driving, flying | kart, vehicular, lorry, flying |
| Strategy | strategy | tactics, rtt, grand, towerdef |
| Sport | sport | football, golf, skate, ring, teamsports, manager, pubsports |
| Cards, music or party | cards, rhythm, party, arcade, idle | cards, rhythm, party, arcade, idle |
| No idea | any | |

The smaller kinds are in the same order as the buttons in the mock-up.

## On a computer

One column, about 620 pixels wide, as in the two computer pictures. Use the dashboard's own header, buttons and cards where there's one that fits. The mock-up's are only close copies.

## Decided

**"Request it here" opens the request form on GitHub,** in a new tab, with the game and what it's on filled in:

`https://github.com/TomWhite95/YourMediaDashboard/issues/new?template=request-a-guide.yml&title=Request%3A%20Deadlight&game=Deadlight&platform=PC%20(Steam)`

Send only those two, and only when the link is pressed. It needs a free GitHub account, so say so under the link: "Opens GitHub. You'll need a free account."

Requests have the label `guide-request`. They aren't guides: the list of ready-made guides reads the label `guide`, and nothing else.

**When a game has more than one automatic guide,** use one that somebody made first, then Steam, then RetroAchievements.

## It's done when

- [ ] You can get from a game's page to a finished automatic guide in two presses, plus the dares
- [ ] Each of the six games in the mock-up has a real one that behaves the same way
- [ ] Nothing under "Keep these" has gone
- [ ] The request link opens the form with the game already in it
- [ ] Guide Mapping can't be pressed, or reached with the keyboard
- [ ] A guide made with AI brings its own dares, and one with a broken or missing block gets them from the pack instead
- [ ] Its chat doesn't give the dares away
- [ ] A maybe can be swapped free, and the game remembers what it hasn't got
- [ ] Saying no to dares leaves the guide exactly as it is today
- [ ] It works on a phone, in dark mode, and with the keyboard
- [ ] The dares file has moved to where the app keeps its decks, and the rest of this folder is deleted before it goes out
