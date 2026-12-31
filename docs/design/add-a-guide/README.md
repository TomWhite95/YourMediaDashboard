# Adding a guide, redesigned

A design to build from. **Nothing in the app has changed on this branch.** It only adds this folder.

- **[mock-up.html](mock-up.html)**: download it and open it in a browser. Every button works. It uses the dashboard's own colour names, so the styles can be copied across.
- **[dares-pack-1.txt](dares-pack-1.txt)**: the dares.
- **[screens](screens)**: a picture of every screen, at phone size. Two are at computer size as well.

To open one screen by itself, add `?screen=choose&game=1` to the address. Screens: `guides`, `game`, `choose`, `manual`, `ask`, `change`, `dealt`, `none`. Games: 0 Call of Duty, 1 Planet Zoo 2, 2 Commandos 3, 3 007: Agent Under Fire, 4 The Purring Quest, 5 a game nobody's heard of.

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

**Manual page:** "Somebody's already made one" only shows when there's a shared guide for the game that you tick by hand. Without one, the page is only With AI and Without AI. Those two go to the pages there are now (`make` and `build`), with the game filled in. Tom is redesigning both.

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

**Which dares:** [dares-pack-1.txt](dares-pack-1.txt), 3,166 of them for 59 kinds of game. The top of the file explains it. The two labels on the end of each line and the `wiki:` tags are new, so `packs.py` doesn't read them yet. Leave out a dare that needs something the game hasn't got, and don't deal one somebody has had until they've been through the rest.

**Football comes in two sorts.** A dare labelled `fullpitch` needs corners, throw-ins or two halves, and one labelled `street` needs walls and tricks. If the genre or the first lines on Wikipedia say street, indoor, five-a-side or futsal, leave out `fullpitch`. Otherwise leave out `street`. FIFA Street 2 is a good one to test.

## The 12 boxes

Each leads to these sections of the dares file:

| Box | Without a smaller kind | Smaller kinds |
| --- | --- | --- |
| Shooting | shooter | lightgun, shmup, online, immersive |
| Fighting or sneaking | fighting, stealth | brawler, ring, stealth, rtt |
| Exploring and RPGs | openworld, rpg | openworld, jrpg, soulslike, crawler, creature, mmo |
| Jumping about | platformer | metroidvania, roguelike |
| Scary or surviving | survhorror | survhorror, survhorror, sandbox |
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

## Ask Tom

- Where **Request it here** goes. There's no request form on GitHub yet. Leave the link out until there is.
- Which one Automatic uses when a game has more than one. Suggestion: a shared guide first, then Steam, then RetroAchievements.

## It's done when

- [ ] You can get from a game's page to a finished automatic guide in two presses, plus the dares
- [ ] Each of the six games in the mock-up has a real one that behaves the same way
- [ ] Nothing under "Keep these" has gone
- [ ] Guide Mapping can't be pressed, or reached with the keyboard
- [ ] Saying no to dares leaves the guide exactly as it is today
- [ ] It works on a phone, in dark mode, and with the keyboard
- [ ] The dares file has moved to where the app keeps its decks, and the rest of this folder is deleted before it goes out
