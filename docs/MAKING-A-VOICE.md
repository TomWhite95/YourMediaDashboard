# How to make a voice

A voice decides how a guide talks: what its achievements are called, and what pops up when you earn one. You can write your own in any text editor.

1. Copy the example below into a new text file.
2. Change every line to your own.
3. In the dashboard, go to **Settings → Guides** and press **Get more voices → Add your own**.

It then appears next to the built-in voices, for guides made with or without AI.

## An example

```
name: Tired Teacher
short: Kind, patient, and out of coffee.
by: Your name
titles: Like a note in the margin. Short, and never sarcastic.
popups: A teacher marking homework late at night. Gentle praise, small sighs, the odd red pen.

== story
Full marks for turning up.
{level} is finished. Hand it in at the front.
Better. Much better.

== boss
{boss} has been sent to the head's office.

== side
Extra credit.

== win
Class dismissed. I'm very proud of you all. Well, of you.
```

## What goes in

| | |
|---|---|
| **name** | What it's called. Up to 40 letters |
| **short** | What it sounds like, in one line. Up to 110 letters |
| **by** | Your name, if you like |
| **titles** | How it writes achievement titles. Up to 500 letters |
| **popups** | How it writes pop-ups: who's talking, what they notice, and what they'd never say. Up to 900 letters |

**titles** and **popups** are for the AI that makes your guide. The lines underneath are used as they are by **Build without AI**.

Put the lines under the kind of moment they're for, one on each line:

| | When it's used |
|---|---|
| `== story` | Moving the story along. **You need at least three** |
| `== boss` | Beating a boss |
| `== side` | Side quests |
| `== challenge` | Challenges |
| `== collect` | Collectibles |
| `== build` | Levelling up |
| `== online` | Playing online |
| `== win` | Finishing the game |
| `== sealed` | Opening a sealed achievement |
| `== title-boss` | Names for beating a boss, such as `The Fall of {boss}` |

Leave out any you like. Neutral fills in, and boss fights use your story lines.

You can write `{boss}`, `{level}`, `{hero}` and `{game}`. The real name goes there, and a line is only used when it's known.

## Tips

- **Decide who's talking.** "Funny" is hard to write. "A butler who's disappointed in you" writes itself.
- **Write more than you need.** Five or six lines for each kind keeps a long guide from repeating itself.
- **Keep them short.** A pop-up is only there for a few seconds. The limit is 200 letters.
- **Don't name a game.** The same line has to work for a farm and a haunted house.
- **Mix it up.** If every line starts the same way, it stops being funny by the third one.
- **Read them out loud.** You'll hear the ones that don't work.

A voice can't have links, code or web addresses in it.

## Share it

[Share a voice](https://github.com/TomWhite95/YourMediaDashboard/issues/new?template=share-a-voice.yml) with the form. It has to be your own writing, not lines from a game, film, book or song, and it can't pretend to be a real person.

Shared voices start as **pending**. Once the project's owner has read one, it goes on the list in the dashboard, where everyone can add it.

## For whoever checks them

Voices are kept in [`voices/`](../voices), one file each. Only a file with `checked: yes` is offered.

```
python tools/voices.py from-issue 52      # turn issue 52 into a file, not checked yet
python tools/voices.py checked old-clock  # you've read it, and it's fine
python tools/voices.py                    # look at all of them, and write the list again
```

Dashboards read `voices/list.json` from the `main` branch, so a voice is on offer as soon as that's pushed. If you correct one, raise its `version:` by one, and people who have it are offered the update.
