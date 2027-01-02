# Privacy and security

- The servers listen on your own PC only. The friend link is reachable from outside only if you set that up.
- **Settings → Phone** gives your PC a public https address, once you press the button. Only devices that scanned a code on your PC get in; anyone else gets a page that says nothing about you. The connection is encrypted between your phone and your PC, and Tailscale passes it on.
- **Make a code** gives your friends the same kind of address, and shares it with your phone if you use both. Friends' dashboards reach the friend link there and nothing else. Phones and friends are switched on and off separately.
- The friend link has its own port. Your dashboard, login page and files are not on it.
- Friends' requests are signed with a secret only the two of you share. Friends see your entries, covers, dates, scores and guides, in the libraries you chose for them and without your private entries. A library you made yourself is only shared once you tick it for that friend. They can copy a guide, without your ticks, unless you switch that off. Notes stay private unless you allow them.
- **FriendSync** works only for what you both agreed to link. Your friend's dashboard gets what you tick in that one thing, with its name and the moment you ticked it, and which guide you use for it. Everything you ticked before goes along only if they ask for it. What comes in can add a tick there, or take away one that isn't your own, and nothing else. Make it private, and nothing about it is sent.
- **In a championship,** every player who accepted sees the others' name, picture and score, and their achievements with game, points and date, even without being linked. It uses only what you share with whoever made it, so private entries stay out. Leaving takes you off the board.
- **In a club or contest,** every player who accepted sees the others' name and picture, and only what counts for that challenge: titles, dates and lengths, or your star rating and what you write in the club. It can include a library you don't normally share, and the invitation says so. Private entries stay out. If what counts is changed, nothing more is sent until you accept again. Challenges just for you are never sent to anyone.
- **The prompt in What next?** is made on your PC and goes nowhere until you paste it somewhere yourself. Private entries are never in it. Friends' names are left out unless you tick them.
- Guides run in a sandbox. They can't read your dashboard or your login, and they can't load anything from other websites or send anything to them. That goes for your friends' guides too. A link in a guide shows you the address and asks before it opens.
- There is no tracking. It goes online only for prices, for Steam if you connect it, for the list of ready-made guides when you open **Guides**, for the list of voices when you open it, for that same list of guides and the list of games with a save map when you open **Make a guide**, **Build without AI** or **What ticks itself** (the whole lists come, so nobody learns which game you look up; the one map or guide you choose is fetched when you use it), once a day for the list of save maps while a guide that ticks itself is open, to say so when somebody has worked out more, for a game's Wikipedia article when you press **Look it up** in the guide builder and it has no pack, for the kind of game and whether Steam has achievements for it when you add a guide or make a pack for your AI (Wikipedia and Steam's shop; only the title is sent), for two lists from GitHub when you use **Read my save**, once a week at most (where games keep their saves, and which games have anti-cheat; the whole lists come, so nobody learns which game you look up), for RetroAchievements if you connect it, to ask GitHub for the newest version when you open your home page or Settings, once a day for new episodes of shows that have an episode guide, once a day for release dates of what's on your waiting lists (Wikidata, TVmaze, and TMDB if you added a key; only the title is sent, and you can turn it off under the calendar), for Wikipedia or TVmaze while you type a title under **Add entry** (only what you typed is sent), and for the details and first cover of what you add there, for Wikipedia, TVmaze and artwork searches when you press the button or upload a guide, for the site you chose when you type or look up a title in a library of your own (only the title is sent), for Tailscale if you use it for your phone or your friends, your friends' dashboards, and a one-time Python download if your installer doesn't include it.
- Your Downloads folder and Desktop are only looked in while **Guides → Add a guide I've already got** is open, on this PC, for guides you saved in the last few days. Nothing is moved, changed or sent.
- **Manual → With AI** can open only the AI app you chose in a Windows dialog or from the apps found on your PC, and only from a browser on that same PC. What you send to your AI is covered by its own terms.
- Your SteamGridDB, TMDB and Rebrickable keys, and a BoardGameGeek token, are left out of backups and never sent back to the browser.
- **A LEGO library** asks Rebrickable only when you type a number or a name to add. It gets what you typed and your own key, and once a day it's asked for its list of themes. It never gets your collection. Pictures come from Rebrickable and are kept on your PC.

## What you connect yourself

All of these are optional and off until you set them up. Your keys and sign-ins stay on your PC, locked to your Windows account. They're in no backup, no log and nothing a friend sees.

- **How long a game takes** asks IGDB for one game at a time, by its Steam number or its name.
- **Where details and artwork come from** lets you ask TMDB, IGDB, Open Library and Google Books too. Each gets the title you look up. A service you add from a file only gets what you type in the search box, and your own key for it.
- **Scanning a barcode** happens on your phone. No picture leaves it. Only the digits are looked up: a book's on Open Library, a record's on MusicBrainz, a comic's on VerseDB or Metron if you connect one of them, and the rest at UPCitemdb.
- **Jellyfin and Trakt** are only read. What you watched goes into a list on your PC, and into your library when you say so. Your password is never asked for. What other apps send to Trakt is stored with Trakt.
- **Automatic backups** go to the folder you pick, or to your own web folder over WebDAV. They hold your notes and ratings, and aren't locked with a password, so pick a place that's yours. Outside your home, it only sends to an address that starts with https.
- **Finding games on this PC** reads what GOG, Epic and GOG Galaxy have written down here, or the names of the files in a folder you choose. None of it is sent anywhere, apart from the titles you add, which are looked up like any other.
- **Asking a friend to make a guide** sends them the pack once they've said yes. It says so first when your save is in it. Your friend sees what's in the pack, and so does the AI they give it to.
- **Your Wishlist** and the dashboard talk to each other on this PC only, with a key that's new at every start.
- **The show in Yearly rewind** is made in your browser. Nothing is sent, and private entries are never in it.

## Your saves

**Read my save** is experimental, and off until you turn it on for a guide.

- It only reads. It never writes to, moves or locks anything of your game's.
- It works on the PC the game is on. A phone you linked can turn it on and off and put wrong ticks right, but it's never told where the save is. Only a browser on that PC can choose the game, take a new map from your AI, or delete what was learnt.
- A guide gets the ids of what is done, and nothing else. The folder and what is in the save don't go to guides, friends, your phone, logs or backups.
- Your AI gets a list of what's in the save when you make a guide, and you see that list first. The save itself goes along only if you tick **Give my AI my save**.
- **To know a new save from yours**, it remembers for each playthrough which files it's in, what's done in it, and a short row of numbers that shows whether two saves are alike. The numbers can't be turned back into the save. It all stays on this PC, apart from backups, and goes when you take the game out of your dashboard.
- **Learning while you play** keeps copies of your save, and notes of what changed in it, on this PC: up to 100 MB for each game. They're in no backup, and no guide, friend or phone gets them. Your AI gets the notes only when you make a pack from them. **Forget it**, when you switch the learning off, deletes them, and so does taking the game out of your dashboard. You can pause it for one game, say no when you turn a guide on, or switch it off for every game under **Settings → Guides**.
- **Guide Mapping** keeps copies of your saves while it listens, on this PC: up to 120 MB for each game. They're in no backup. Your AI gets what you reported and the names in your save. A few of the saves go along only if you leave that ticked when you make the pack. **Forget everything** deletes it all.
- **Save maps** say what there is in a game and where its save keeps it. They have names and places, never what you've done. They stay on this PC until you make a file and share it yourself. Which places a guess came from, and what you answered, never goes into that file.
- Games with anti-cheat are ruled out. Playing alone, or online with friends in a game without anti-cheat, is fine. Never use it where you compete against other people online. There's no promise that a game's maker is fine with it.

## Steam and your privacy

Steam is entirely optional. If you never connect it, this app never contacts your Steam account.

- **Your password never comes here.** You sign in on `steamcommunity.com`, and Steam tells the app your public Steam ID. It never sees, saves or shares your password or Steam Guard code.
- **It looks at two of Steam's files on this PC.** For games with a guide that follows Steam, it reads which achievements your own account has unlocked, so they show up straight away. It never changes them, and nothing in them is sent anywhere.
- **It only reads.** Steam shares your games and achievements only with a free key you make yourself at [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey). The app uses it for your games and hours (every 15 minutes while your dashboard is on), your name and current game, and achievements. It never buys, trades, posts or changes anything. The full list of requests is at the top of [`dashboard/steam.py`](../dashboard/steam.py).
- **Your key stays on your PC,** encrypted for your Windows account. It is sent to Steam and nowhere else. It is never put in a backup, a log or a guide, never shown again, and never given to friends or your AI.
- **Treat the key like a password.** Don't give it to anyone who asks. You can cancel it on the same Steam page.
- **RetroAchievements** is optional too, and its key is kept the same way: encrypted on your PC, sent only to that site, and left out of backups.
- **Disconnect** in **Settings → Connections** whenever you like. That deletes the key, your Steam ID and the days Steam gave from your PC, and so does uninstalling. Your games stay.
- Games you add are part of your collection, so friends you've linked see them there, with their hours. Covers come from Steam, as do the wallpapers and logos of guides you make for all your Steam games, and titles and Steam game numbers are looked up on Wikipedia and Wikidata.

Found a security problem? Please report it privately through the **Security** tab.
