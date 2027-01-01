# Making a good guide

[What makes one good](#what-makes-one-good) · [A guide in ten minutes](#a-guide-in-ten-minutes) · [Writing your own dares](#writing-your-own-dares) · [Pasting a walkthrough](#pasting-a-walkthrough) · [Making a game pack](#making-a-game-pack) · [Sharing](#sharing)

This is for guides you build yourself, with no AI. For the other ways to get one, see [Guides and achievements](GUIDES.md).

## What makes one good

A dull guide tells you what you were going to do anyway. A good one makes you play differently.

| Dull | Better | Why |
|---|---|---|
| Complete level 1 | **Jailbreak:** Finish level 1, La Roca | It has a name, so you remember it |
| Beat the boss | **Paws Off:** Beat Le Rauxe without firing your pistol | You have to change how you play |
| Find all the collectibles | **Finders Keepers:** Find all 9 gems | You know exactly when you've done it |
| Play for 10 hours | **Sunset and Chill:** Watch a whole sunset | It's a memory, not a meter |

**A good mix.** For 30 achievements, try about:

- **12 for the story**, spread from the start to the end
- **10 dares** that ask for something you wouldn't normally do
- **5 silly or quiet ones**, such as taking a photo or annoying somebody
- **3 for collecting or levelling up**

**Three quick tests**

1. **Would you tell a friend about it?** If not, change it or drop it.
2. **Can you tell when it's done?** "Get good at jumping" never ends. "Cross the bridge without falling" does.
3. **Is it possible?** If you're not sure, try it, or make it a little easier.

**Things to leave out**

- Ten of the same thing in a row. Keep the first, the hardest and the last.
- Anything that only counts the others, such as "earn every achievement".
- Anything that needs luck, or a hundred hours, unless you'd enjoy that.
- Spoilers in a title. "Goodbye, Old Friend" is worse than you think.

## A guide in ten minutes

Open **Guides**, pick the game, and choose **Manual → Without AI**.

1. **Type the game's name** and press **Look it up**.
   - If there's a **pack**, the levels, bosses and more are filled in for you.
   - If there isn't, it reads the game's Wikipedia article and picks out what it can. **Check these**, because some will be wrong.
2. **Say what kind of game it is.** Up to four kinds. This decides which dares you're dealt.
3. **Add a few names.** Even three bosses make a big difference. "Beat Le Rauxe without healing" is far better than "Beat a boss without healing".
4. **Press Deal me a guide.** The story and a hand of dares go straight into your guide.
5. **Go through your dares.** They're all in your guide. **Swap** the ones that don't make you grin, or **Take out** one. Some can be made **Harder**. **Deal me a new hand** swaps every one you haven't changed.
6. **Add some sealed ones.** You won't know what they are. They open one at a time as you earn the rest, and each has a spare in case it can't be done in your game.
7. **Look at the fun meter.** It tells you what's making the guide dull, if anything is.
8. **Press Build.**

The builder doesn't understand your game. It puts names into dares that were written beforehand, so now and then one won't make sense. That's what **Swap** is for.

## Writing your own dares

Choose **Write my own**, and give each one a name and what to do.

**Names**

- Two to four words is about right.
- Use a joke, a pun, a saying or something from the game.
- Don't start them all the same way.

**What to do**

- Start with a doing word: beat, find, finish, cross, take.
- Ask for one thing.
- Say exactly what counts.

**Stuck for ideas?** Take something ordinary and add one of these:

| Add | Example |
|---|---|
| Without something | Finish the docks without using your sword |
| With only something | Win a fight with only the frying pan |
| In one go | Climb the tower without falling |
| Faster | Finish the first level in half your usual time |
| In the wrong order | Visit the last town first |
| Kindly | Finish a mission without hurting anyone |
| Badly | Finish a race in last place, on purpose |
| Just looking | Find the best view in the game |

## Pasting a walkthrough

Choose **Paste a walkthrough** to turn a whole one into a list. Or, in **Deal me a guide**, open **The names in it → Get the names from a web page** to pick out only the names.

It looks for headings by rules. These work well:

```
Level 1: La Roca
Boss: Le Rauxe
Side Quest: The Lost Ferryman
Collectible 1/3 - Behind the door
```

So does a name on the line below:

```
LEVEL 1
La Roca
```

If it only finds "Level 1, Level 2, Level 3", the page didn't have names where it could see them. Try another page, or type them in. If nobody knows what they're called, press **Turn the numbered ones into milestones**. You get a few steps such as "Halfway House", and can still tick each level.

Walkthroughs belong to whoever wrote them. Only take names from them, never their writing.

## Making a game pack

A pack is a small text file with the names in one game. With a pack, anyone can deal a proper guide for it in seconds.

**The easy way:** fill in the boxes under **The names in it**, then press **Save them as a pack**.

**By hand:** make a text file like this. Only the first line and `kind` are needed.

```
== Claw
also: Captain Claw
on: PC
year: 1997
kind: platformer
hero: Captain Claw
levels: La Roca = Jailbreak | The Battlements | The Footpath
bosses: Le Rauxe @2 | Omar @3!
collect: gem/gems x9 | treasure
weapons: pistol | sword
powers: catnip
enemies: Cocker Spaniard guards | pirates
dare: c2 Paws Off :: Beat Le Rauxe without firing your pistol
dare: s1 Landing on Your Feet :: Drop from somewhere high, and live
```

| Line | What goes in it |
|---|---|
| `also` | Other names people might type, with commas between them |
| `kind` | One to four kinds of game, best first. They're listed below |
| `part` | What the game calls its levels, such as `mission`, `chapter` or `world` |
| `levels` | In order. Add ` = ` and a title to give one a name of its own |
| `bosses` | `@2` means it's in the second level. `!` marks the last boss of the game |
| `collect` | One, a slash, and more than one: `gem/gems`. Then `x` and how many there are |
| `weapons` | Without "the" or "a" |
| `powers` | As you'd say it after "without using": `the double jump` |
| `enemies` | More than one: `pirates` |
| `friends`, `places`, `hard` | People who help you, places to go, and what the hardest setting is called |
| `goal` | For games without levels: the big steps, in order. `goal: Title :: What to do` |
| `dare` | A dare only this game could have |

**How a dare is written:** `dare: c2 Title :: What to do ^^ A harder version`

- The letter is the kind: `c` challenge, `s` side quest, `o` collecting, `b` levelling up, `n` online.
- The number is the size: `1` small, `2` normal, `3` big.
- The harder version is optional.

**Four to six dares is plenty.** They matter more than anything else in the pack. Use the moments everyone who's played it remembers.

**Kinds of game**

`platformer` `shooter` `thirdperson` `openworld` `rpg` `jrpg` `soulslike` `metroidvania` `roguelike` `stealth` `horror` `survival` `racing` `sports` `fighting` `brawler` `strategy` `tactics` `grand` `city` `management` `farming` `puzzle` `adventure` `story` `rhythm` `shmup` `arcade` `party` `online` `mmo` `sandbox` `space` `vehicular` `immersive` `card` `creature` `jobs` `crawler` `casual`

**Check it before you share it.** Open it with **Open a pack file**, deal a guide, and read every line out loud. If one sounds odd, a name probably has a "the" too many.

**Using an AI to make a pack** is fine. Give it this page and ask for a pack in this format. Check every name yourself, because AI makes some of them up.

## Sharing

- **A guide:** [share a guide](https://github.com/TomWhite95/YourMediaDashboard/issues/new?template=share-a-guide.yml)
- **A pack:** [share a pack](https://github.com/TomWhite95/YourMediaDashboard/issues/new?template=share-a-pack.yml)

Both start as **pending**, and are checked before anyone else gets them. Packs that pass come with the next version of the dashboard.

Names of levels and characters are fine. Please don't copy anybody's writing, and don't include anything private.

**The packs that come with the dashboard** were written with an AI's help. Those for games with a verified guide were compared with that guide. The rest haven't been checked against the game, so if you spot a mistake, please [report it](https://github.com/TomWhite95/YourMediaDashboard/issues/new).
