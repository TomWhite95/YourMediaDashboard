# Your Media Dashboard

**Your games, books, films and shows on one private dashboard, with your own achievements, guides, friends and a game overlay.** It runs on your Windows PC. No account, no subscription, no cloud, and one button puts it on your phone. AI was used to create this project.

![The home page](docs/images/home.webp)

## Install

1. Download **`YourMediaDashboardSetup.exe`** from [the latest release](../../releases/latest).
2. Open it and answer a few questions. You don't need administrator rights.
3. Your dashboard opens. Choose a password and look around: it starts with a few sample entries, including three finished guides.
4. When you're ready, press **Ready to start? Remove the sample data**. Anything you added yourself stays.

> **Windows may say “Windows protected your PC”.** That appears for any new program without a paid certificate. Choose **More info → Run anyway**. Each release lists a SHA-256 fingerprint so you can check your download, and you can [build the installer yourself](docs/BUILDING.md).

You need Windows 10 or 11 (64-bit).

![Setup asks one question at a time](docs/images/setup.webp)

## What you choose during setup

| Question | If you say yes | If you say no |
|---|---|---|
| **Your name** | Your dashboard is named after you, with your initial as its icon | |
| **Picture and gamertag** | Friends see them next to your scores | Your initial is used |
| **Achievements** | Guides earn Gamerscore, with a trophy room and history. An AI assistant makes the fullest guides, or you can [build one without AI](#build-a-guide-without-ai) | All scores are hidden |
| **Guide type and voice** | Every guide you make follows them. See [Guides](#guides-and-achievements) | |
| **Friends** | You can link up and compare | Nothing listens for friends |
| **Your Overlay** | Your guides float over the game you're playing. It's made for achievements, and isn't much use without them | It isn't installed |
| **Your Wishlist** | You get a wishlist that rates Steam and GOG deals. Price history needs a free Steam Index key | It isn't installed |
| **Sharper artwork** | Optional free keys for SteamGridDB and TMDB | Covers still come from Wikipedia, TVmaze and Open Library |

You can change your mind. Name, picture, colours, achievements, guide style, friends, artwork keys and the overlay's on/off switch are in the dashboard's **Settings**, and so is **Uninstall**. To add Your Overlay or Your Wishlist later, run the installer again; your collection stays as it is.

## What's inside

### The dashboard
Libraries for games, books, films and shows, with covers, ratings, an "up next" queue, monthly charts and a yearly rewind. A backup button puts everything in one file.

**Make it your colour.** Pick a main colour and a background in **Settings** and the whole dashboard follows. **Return to creator's** brings the original look back.

**Statuses your way.** Every status has its own colour. Pick one of five sets in **Settings**, or choose each colour yourself. Make your own statuses too, such as "Replaying" or "100% done", and say which usual one each counts as, so your totals stay right.

**Hide a status.** Don't want to look at what you gave up on? Hide Abandoned, or any other status, from the status filter or **Settings**. Nothing is deleted, and it still counts in your totals.

**More on your cards.** Completed entries show when you finished and how long it took. In **Settings**, you can add start dates, the day you abandoned something or put it on hold, and the hours or pages so far.

**Your own categories.** Put anything in as many as you like: Cosy, Co-op, Lent out. They show next to the status, in grey or a colour you pick. Show only one, hide one, or open **My categories**, where each has a page of its own with games, books, films and shows together. Friends see your statuses, but never your categories.

**Edit multiple.** Tick several entries, or all that are shown, and change their status, categories and dates in one go, with an **Undo**. Deleting several asks you to type `DELETE` first.

**Import what you already have.** Press **Import a list** on any library page and choose a CSV, Excel (`.xlsx`) or JSON file, or a ZIP with any of those inside. It works out what each column holds, from the headings and the contents, and which library each sheet belongs to. It understands your own spreadsheets and exports from sites such as Goodreads, StoryGraph, Letterboxd, IMDb, Trakt, Backloggd and HowLongToBeat. A title that is in several lists of one ZIP, such as watched and ratings, becomes one entry. You check the result and correct anything before it is saved. Things you own but haven't started go into **Backlog**, and things you'd like to have into **Wishlist**. Entries you already have are skipped, and one button undoes the whole import.

![Importing a spreadsheet](docs/images/import.webp)

**Fill in an entry from Wikipedia.** Type a title, press the button and pick the right one. The developer, author or director, genre, year and series are filled in where Wikipedia has them, along with a film's running time or a book's pages. It never replaces what you wrote.

**Add your Steam games (optional).** Sign in on Steam's own website, see your whole library, and tick what you want: everything, only games you've played, or only those over an hour. They join your **Backlog** with the hours Steam has, then Steam's own covers follow, with genre, developer and year from Wikipedia. If you already have a game, Steam only fills in its hours; your rating, notes and everything else stay. A bar at the top of every page shows how far it is and tells you when it's done. One button undoes it. You don't need a website: where Steam's form asks for a domain name, [type `localhost`](docs/YOUR-OWN-ADDRESS.md#steams-domain-box). See [Steam and your privacy](#steam-and-your-privacy).

![Choosing games from Steam](docs/images/steam.webp)

**Dates you half remember.** Give the exact day, just the month, just the year, or, for films and TV, the day it came out. For Steam games you can also choose the day you last played or your first achievement. Steam doesn't tell apps which day you got a game, but its own licences page shows you: copy that page into **Add from Steam → Dates from Steam**, and you can choose that day too.

**TV your way.** Add a whole show, or one season at a time. Either way, the year and total watching time are filled in.

**Find covers.** Search without leaving the page. Covers of another size are stretched to 600 × 900.

| For | Source | What you need |
|---|---|---|
| Films | [Wikipedia](https://en.wikipedia.org/) | Nothing |
| Shows, by season too | [TVmaze](https://www.tvmaze.com/) or Wikipedia | Nothing |
| Books | [Open Library](https://openlibrary.org/) or Wikipedia | Nothing |
| Games | Wikipedia | Nothing |
| Games, sharper, with wallpapers | [SteamGridDB](https://www.steamgriddb.com/) | Your own free key |
| Films and shows, sharper, with wallpapers | [TMDB](https://www.themoviedb.org/) | Your own free key |

For a wallpaper from anywhere else, choose **Google** in the wallpaper finder. It opens Google Images with large, wide pictures; copy the one you like and paste or drag it back. Google doesn't let other programs show its results.

Wikipedia keeps most covers small, so they can look a little soft. Add keys during setup or in **Settings**. They stay on your PC.

### Guides and achievements
The **guide builder** is a set of instructions for an AI assistant. It researches a game and builds a checklist page with its own 1000 G of achievements. You bring your own AI: any assistant that can read attached files, search the web and hand back an HTML file should do.

You choose what goes in and how it sounds, 20 combinations in all. Pick a default during setup, change it in **Settings**, or choose differently for one guide.

| Type | What goes in |
|---|---|
| **Creator's Vision** | The original recipe: a hand-picked selection |
| **Main Story Only** | From the first scene to the credits, all 1000 G in one playthrough |
| **Curated** | The whole story, plus the best optional content along a loose path |
| **Completionist** | Everything worth doing, plus every collectible |
| **Sandbox Mode** | For people who'd rather make up their own story than follow the game's. See below |

| Voice | How it sounds |
|---|---|
| **Creator's Vision** | Dry, cheeky and rather British |
| **Neutral** | Clear, warm and even |
| **Epic** | Grave, grand and very serious |
| **Game by Game** | Matched to each game |

**Sandbox Mode** is for the player who opens a zoo game, skips the campaign and builds their own zoo. One guide has two views of the same list: the **Path**, a fun little route of story ideas with things to do in each, and the **List**, the same things by category. Do them in any order, start anywhere, and add goals and a journal of your own. Nothing can be failed or missed. **Cheats always count:** if it happened in your game, tick it off.

> Sandbox Mode was my wife's idea. She tested the whole thing, ignored the campaign, and was right.

**Custom or Steam achievements?** You choose for each guide.

| | Custom achievements | Copy Steam's achievements |
|---|---|---|
| **Which ones** | Your AI designs them for the guide | The official ones your guide type would include |
| **Order, G and pop-ups** | Yes, 1000 G in all | The same |
| **Ticking off** | **By hand, always.** The guide can't see what you do in the game | **By themselves**, usually within a minute of unlocking. Only the ones in your guide |
| **Works for** | Any game, any platform | Games you play on Steam, with Steam connected |

With Steam's achievements, your guide type decides which go in:

- **Completionist** takes every one that can still be earned, including stats, levelling and upgrades.
- **Main Story Only** and **Curated** take only what a single playthrough can earn. Where one achievement rules out another, such as rival factions or endings, all of the rivals are left out, and your AI tells you which.
- **DLC** achievements are left out unless you say which DLC you have.

You can also **include online achievements**. They're left out unless you tick the box, and not every game has online features.

**Which AI?**

| AI | Fit | Why |
|---|---|---|
| **Claude** | Best | The guide builder was written for it |
| **ChatGPT** | Should work | Opens the ZIP when its data analysis tool is available. Free accounts can upload only a few files a day |
| **Gemini** | Should work | Takes ZIPs of up to 10 files, so it gets a smaller pack |
| **Copilot** | Not recommended | Can't take ZIPs, web pages or scripts, so it gets the files one by one as plain text |

This is based on each company's help pages in December 2026, not on a finished guide from each.

> **Before you start.** A guide uses your own AI plan and counts towards its limits. Bigger games use a lot more and may take several chats. AI makes mistakes, so a guide can miss things or get them wrong.

**Someone may have made it already.** Press **Find a guide** to search the [ready-made guides](../../issues?q=is%3Aissue+label%3Aguide) people have shared, then **Add it**. No AI needed. You see what each one covers, who made it, and whether it needs DLC. The list is fetched when you open that page and searched on your PC, so nobody learns what you look for.

**To make one:**

1. Open **Make a guide**, type the game and your platform, and choose your AI: on the web, or an app on your PC.
2. Press **Open**. The guide builder is put on your clipboard. Paste it into a new chat, paste the message, and press Enter.
3. Save the finished guide. Your dashboard finds it and offers to add it. See [Adding a finished guide](#adding-a-finished-guide).
4. Press **Open walkthrough** and tick things off as you play. With a SteamGridDB key, the guide picks up a wallpaper and logo when you upload it. Press **Find art** to choose others, or **Import art** for your own files. Your AI never sees the key.

#### Adding a finished guide
You never need to open the file, or know what HTML is.

- **Saved it?** Your dashboard looks in your Downloads folder and on your Desktop, and shows **A finished guide is waiting** with an **Add it** button.
- **Got a page of code instead?** Press **Copy** on it in your AI, then **Paste it here** on the **Add a finished guide** page. Chat text around it doesn't matter.
- **Opened in Notepad?** Press Ctrl + A, Ctrl + C, and paste it the same way. A `.txt` file or a ZIP works too, and you can drop a file anywhere on your dashboard.
- **Only got half?** It notices, tells you to write "continue" to your AI, and joins the pieces.
- **Opened it in your browser?** New guides have an **Add to my dashboard** button.

It works out which game the guide is for, tries it once, and tells you whether it keeps score. If not, it gives you the message to send your AI. Only web pages, text files and ZIPs from the last few days are looked at, only on your own PC while your dashboard is open, and nothing leaves it.

You can add a newer version of a guide at any time: your progress and artwork stay. Changing an existing guide is much easier than building one from scratch. Give your AI the file and say what you want different. **Ready-made guides** you can search for, and **episode guides** for TV, are coming soon.

![Make a guide](docs/images/make-a-guide.webp)

The dashboard doesn't type into your AI. There is an optional "paste and send for me" for apps other than Claude, which is off. Some AI companies don't allow automated use of a personal account, so check their terms before you switch it on.

![Achievements](docs/images/achievements.webp)

### Build a guide without AI
No AI, no account, no limits: **Build without AI** in the menu works everything out on your own PC, with rules and arithmetic.

| Start from | How it works |
|---|---|
| **Official achievements** | Search **Steam** or **RetroAchievements** with your own free key, and tick the ones you want. **Xbox** has no search that apps like this may use, so copy its list from any page and paste it in. PlayStation trophies work the same way |
| **A walkthrough** | Paste one, and it picks out the chapters, bosses, side quests and collectibles. **It won't get everything right:** it follows headings and doesn't understand the text, and walkthroughs are written by players. English ones with clear headings work best |
| **Your own ideas** | Write them one by one, or paste a whole list |

You can mix all three. Your guide type decides what gets ticked, with a reason for anything left out, and you can change every name, order and size. Press **Build**: it shares out exactly 1000 G, writes the page, and saves it to your dashboard or your downloads. You can open it again later and change it; your ticks stay, even if you rename things. Only finishing the story gets the 100 G finish: harder runs and speedruns are challenges, and trophies for having all the others are left out.

With Steam connected, any achievement with the same name as one of Steam's own **ticks itself**. The rest are ticked by hand.

An AI guide is still richer: it researches the game, writes its own descriptions and designs the page around it. This one is quicker, free, and entirely yours.

![Build without AI](docs/images/build-without-ai.webp)

### Add several at once
Press **Add several** on any library page, or under **＋ Add entry**. Type or paste titles, one per line, check what was found, and add them all in one press.

For shows, put seasons after the name, such as `1-5`, `season 3` or `all seasons`, or tick them from the list. Every season becomes its own entry with its year, running time and the first cover that's found. Anything you have already is skipped, and one **Undo** takes it all away again.

### On your phone
Your whole dashboard, at home and out of the house. Nothing to install on your phone.

1. Press **Use it on my phone** at the top of your dashboard, on your PC.
2. The first time, sign in with Google, Microsoft, Apple or GitHub, and allow the address. This makes a free [Tailscale](https://tailscale.com/) account.
3. Point your phone's camera at the code, and tap the link.

Only devices that scanned a code get in. Anyone else who finds the address sees "This device isn't linked": no name, no login page. Lost a phone? Remove it on the same page. Your PC has to be on and awake. More, and other ways to do it: [Your dashboard on your phone](docs/YOUR-OWN-ADDRESS.md#your-dashboard-on-your-phone).

### Friends
Each person runs their own copy. **Only one of you needs an address the other can reach**: that person creates an invite code, and the other pastes it. You can link up to 50 friends and compare with each of them.

Seen something you like? **＋ Add to mine** copies it into your own library: you choose the details, cover, notes and walkthrough. Played or watched it together? **Import all** brings the same status, hours and dates too, but never their rating or notes.

**You choose what each friend sees.** Under **Settings → Friends**, pick the libraries for each one, also while you're linking up. Anything can be made **🔒 private**, one entry or many at once: no friend sees it, its guide or its score.

| How to be reachable | Cost | Encrypted |
|---|---|---|
| Your own domain with a Cloudflare Tunnel | The domain | Yes |
| Tailscale Funnel, no domain needed | Free | Yes |
| Opening a port on your router | Free | **No** |

The **Friends** page walks you through it until someone is linked. Step by step: **[Connecting friends](docs/CONNECTING-FRIENDS.md)**. New to domains and tunnels? Start with **[Your own address: the basics](docs/YOUR-OWN-ADDRESS.md)**.

![A friend's dashboard](docs/images/friends.webp)

### Your Overlay
Your dashboard and guides on top of any borderless or windowed game, with pop-ups when you or a friend unlocks something.

| Shortcut | Controller | Does |
|---|---|---|
| Ctrl + Shift + G | View + Menu | Shows or hides the overlay |
| Ctrl + Shift + X | View + B | Dismisses the pop-ups on screen |
| Ctrl + Shift + B | View + RB | Shows or hides the score badge |

The first time you play a full-screen game, a small card offers to set the overlay up: try the shortcut, choose where pop-ups go, and pick a guide. There is no password to type: it opens the dashboard on your own PC by itself. After that it stays out of the way until you call it. To turn it off, use the switch in your dashboard's **Settings**.

It can also pause the game while it is open, so your controller doesn't reach it. **Pausing is off** until you switch it on in the overlay's settings. Use it for single-player games only, and don't use the overlay with online games that have anti-cheat.

### Your Wishlist
A wishlist that scores each deal against that game's own price history. It works in pounds (GBP), with UK Steam and GOG prices. Current prices need nothing extra; title search and price history need a free [Steam Index](https://steamidx.com/) key, which you can enter during setup or later. A **Get started** page takes you through it.

![Your Wishlist with sample data](docs/images/wishlist.webp)

<sub>Sample data. The prices shown are made up.</sub>

## Everyday use

The **Your Media Dashboard** folder in your Start menu has everything:

| | |
|---|---|
| **Your Media Dashboard** | Opens your dashboard, starting it first if it was closed |
| **Your Overlay** | Starts the overlay again if you closed it |
| **Your Wishlist** | Opens your wishlist |
| **Control panel** | Start, stop, open your data folder, or uninstall |

You can also open the control panel, or uninstall, from the dashboard's **Settings**.

| | Address on your PC |
|---|---|
| Dashboard | `http://127.0.0.1:8790` |
| Friend link | `http://127.0.0.1:8791` |
| Your Wishlist | `http://127.0.0.1:8792` |

You can change these ports during setup.

- **Your data** is in `%LOCALAPPDATA%\Your Media Dashboard`. Updates never touch it. Uninstalling closes everything, offers to save a backup first, and keeps your data unless you tick the box to delete it.
- **Update** from **Settings → Updates**, or with **Update** in the Start menu: it finds the newest version, checks the download against its fingerprint and installs it, with every choice you made. You can also run a newer `YourMediaDashboardSetup.exe`, which offers **Just update** or going through setup again. If you have version 1.0, which was called Media Suite, your collection moves over and the old program is removed.
- **Back up** from the dashboard's Settings. Your Wishlist has its own backup in its Settings.
- **Move to another PC:** install there, stop Your Media Dashboard, then follow `HOW-TO-RESTORE.txt` inside your backup.
- **Forgotten passwords can't be recovered.** They are stored only as a one-way hash.

## Privacy and security

- The servers listen on your own PC only. The friend link is reachable from outside only if you set that up.
- **On your phone** gives your PC a public https address, once you press the button. Only devices that scanned a code on your PC get in; anyone else gets a page that says nothing about you. The connection is encrypted between your phone and your PC, and Tailscale passes it on.
- The friend link has its own port. Your dashboard, login page and files are not on it.
- Friends' requests are signed with a secret only the two of you share. Friends see your entries, covers, dates, scores and guides, in the libraries you chose for them and without your private entries. They can copy a guide, without your ticks, unless you switch that off. Notes stay private unless you allow them.
- Guides run in a sandbox. They can't read your dashboard or your login, and they can't load anything from other websites or send anything to them. That goes for your friends' guides too. A link in a guide shows you the address and asks before it opens.
- There is no tracking. It goes online only for prices, for Steam if you connect it, for the list of ready-made guides when you open it, to ask GitHub for the newest version when you open Settings, for Wikipedia, TVmaze and artwork searches when you press the button or upload a guide, for Tailscale if you use it on your phone, your friends, and a one-time Python download if your installer doesn't include it.
- **Make a guide** can open only the AI app you chose in a Windows dialog or from the apps found on your PC, and only from a browser on that same PC. What you send to your AI is covered by its own terms.
- Your SteamGridDB and TMDB keys are left out of backups and never sent back to the browser.

### Steam and your privacy

Steam is entirely optional. If you never connect it, this app never contacts your Steam account.

- **Your password never comes here.** You sign in on `steamcommunity.com`, and Steam tells the app your public Steam ID. It never sees, saves or shares your password or Steam Guard code.
- **It only reads.** Steam shares your games and achievements only with a free key you make yourself at [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey). The app uses it for your games and hours, your name and current game, and achievements. It never buys, trades, posts or changes anything. The full list of requests is at the top of [`dashboard/steam.py`](dashboard/steam.py).
- **Your key stays on your PC,** encrypted for your Windows account. It is sent to Steam and nowhere else. It is never put in a backup, a log or a guide, never shown again, and never given to friends or your AI.
- **Treat the key like a password.** Don't give it to anyone who asks. You can cancel it on the same Steam page.
- **RetroAchievements** is optional too, and its key is kept the same way: encrypted on your PC, sent only to that site, and left out of backups.
- **Disconnect** in Settings whenever you like. That deletes the key, your Steam ID and the days Steam gave from your PC, and so does uninstalling. Your games stay.
- Games you add are part of your collection, so friends you've linked see them there, with their hours. Covers come from Steam, and titles and Steam game numbers are looked up on Wikipedia and Wikidata.

Found a security problem? Please report it privately through the **Security** tab.

## Found a bug, or have an idea?

Press **Report or suggest** in the menu. You write it in your dashboard, see exactly what is sent, and submit it on GitHub with a free account. [Everything people have asked for](../../issues) is there too.

## For developers

| Folder | What it is |
|---|---|
| `dashboard/` | The main server: Python standard library, plain JavaScript |
| `wishlist/` | The price tracker: TypeScript, Node's built-in SQLite |
| `overlay/` | The game overlay: Electron |
| `guide-builder/` | The AI instructions: `shared/`, then one folder per type, then one per voice |
| `dashboard/samples/` | The sample entries, their guides and covers |
| `installer/` | Setup, control panel and background runner: Go standard library |
| `phone/` | The phone link: gives your PC an https address through Tailscale. Go, with Tailscale's own library |

```
python dashboard/app.py            # http://127.0.0.1:8790
python tests/test_dashboard.py     # three linked dashboards, end to end
python tests/test_import.py        # what each kind of spreadsheet is understood as
python tests/test_lookup.py        # Wikipedia and cover searches
python tests/test_guidein.py       # finished guides arriving as files, pasted code, halves and mistakes
python tests/test_noai.py          # Build without AI: reading lists and walkthroughs, 1000 G, and the finished guide
python tests/test_ready.py         # ready-made guides, against a stand-in for GitHub
python tests/test_update.py        # finding a newer version, against a stand-in for GitHub
python tests/test_phone.py         # the phone link: strangers, codes, linked phones, with a stand-in for Tailscale
python tests/test_several.py       # adding several titles or seasons at once, against a stand-in for TVmaze
python tests/test_sharing.py       # what each friend gets to see, and private entries
python tests/test_shelf.py         # statuses, categories, editing several at once, dates from Steam, JSON and ZIP
python tests/test_steam.py         # sign-in, import, undo and self-ticking guides, against a stand-in for Steam
```

[Building the installer](docs/BUILDING.md) · [The achievement format](guide-builder/shared/GAMERSCORE-CONTRACT.md)

## Licence

[MIT](LICENSE), © 2026 Tom White. Bundled software keeps its own licences: see [THIRD-PARTY-NOTICES](THIRD-PARTY-NOTICES.md).

Scores here are your own custom points. The sample entries name real games, films, shows and books only as examples; their pictures were drawn for this project. This project is not connected to the makers of those titles, or to Microsoft, Xbox, Valve, Steam, GOG, SteamGridDB, RetroAchievements, TMDB, TVmaze, Open Library, Wikipedia or any AI company, and "Gamerscore" is a Microsoft trademark.
