# Achievement pop-up, in two steps

A design to build from. **Nothing in the app has changed on this branch.** It only adds this folder.

![The pop-up moving](moving.gif)

- **[mock-up.html](mock-up.html)**: download it and open it in a browser. It's plain CSS and a few lines of code, so it can be copied across. Add `?step=1` or `?step=2` to hold it still.
- Pictures: [first](1-first.png), [then](2-then.png), [on a phone](3-phone.png)

## What it does

One card, two steps. **The icon never leaves.**

| | How long | What it shows |
| --- | --- | --- |
| **First** | About 3 seconds | The icon, "Achievement unlocked", +25 G, the name, and what you did |
| **Then** | About 6 seconds | The same icon. The words fade to the joke, with "482 of 1,000 G" under it |

**The ring** goes round the icon in the same rounded square shape, and shows the score. In the second step it grows by what was just earned. That new bit is a lighter pink, and it stays lit. The whole way round is 1000, so the score goes straight in.

## Rules

- Keep each achievement's own icon. The crow in the mock-up is only a copy.
- Where the mock-up is pink, use the guide's own colour. There are three to set: `--game`, `--game-light` and `--game-text`. The last one has to be readable on the dark card.
- No joke for that achievement? The second step shows the score by itself, and stays for about 3 seconds.
- A guide that isn't out of 1000: work out the ring as a share, and show the real numbers.
- A long joke stays longer: about a second for every four words, and never under 6 seconds.
- Several at once are shown one after another, never on top of each other.
- With "reduce motion" on, the words swap and nothing moves.
- Take out the separate circle, the timer bar, and "23/46 done".
- No Open button or X on top of a game. Keep them where people can click or tap.

## It's done when

- [ ] It looks like the pictures in Your Overlay and in the browser
- [ ] The icon doesn't move or change between the two steps
- [ ] The ring and the number both end on the right score
- [ ] It works with no joke, a very long name, and a very long joke
- [ ] It's readable on a telly from across the room, and on a phone
- [ ] The dares pop-up can use the same card, in a different colour
- [ ] This folder is deleted before it goes out
