# Connecting friends

Each person runs their own copy. **One of you makes a code, the other pastes it.** Making one takes a free sign-in, once. Pasting one takes nothing.

## If your friend sent you a code

1. Open your dashboard and go to **Settings → Friends**. If it says Friends is off, switch it on under **You** first.
2. Paste the code under **My friend sent me a code** and press **Connect**.

That's all.

## If you are sending the code

1. On your PC, open **Settings → Friends**, type your friend's name and press **Make a code**.
2. The first time, Tailscale opens in your browser. Sign in with Google, Microsoft, Apple or GitHub, and press **Connect** if it asks. A second page opens, to allow the address (Tailscale calls it **Funnel**). Press its button and go back to your dashboard. Your code appears by itself, after a few minutes the first time.
3. Send the code to that friend, privately. Each code works for one friend.

The next code takes one press. Already using your dashboard on your phone? Then you're signed in, and the first one does too.

No domain, no router settings, nothing to install, and it's free. Your PC has to be on and awake for friends to reach it. Friends get only what you share with them. They reach the friend link and nothing else: your login page isn't at that address, and your dashboard only opens there for phones you linked yourself. **Turn it off** in the same place whenever you like.

**Signing out gives you a new address.** Friends who used your code lose touch until they enter it, so your dashboard warns you first and names them. Only want a break? **Turn it off** keeps your address. If you did sign out, press **Make a code** again to get your new address, send it to them, and they put it under **New address** next to your name. No new code is needed.

## Use an address of your own instead

Press **Use my own domain or an open port instead** in **Settings → Friends**, enter it under **My address**, and press **Save address**. Codes you make from then on use it.

### Your own domain

Uses a free Cloudflare account and a domain you own.

1. [Add your domain to Cloudflare](https://developers.cloudflare.com/fundamentals/manage-domains/add-site/).
2. [Create a tunnel](https://developers.cloudflare.com/tunnel/get-started/) and install its connector on the PC that runs Your Media Dashboard.
3. Add a **published application** to the tunnel:
   - Hostname: `friends.example.com` (any name on your domain)
   - Service URL: `http://localhost:8791`
4. Your address is `https://friends.example.com`.

Don't put Cloudflare Access or another login page in front of this hostname. Friends' dashboards can't get past it, and it isn't needed: every request is signed.

### An open port

Works without any other service, but **what you share is not encrypted on the way**. The other ways are safer.

1. In your router, forward TCP port `8791` to this PC.
2. In **Settings → Friends**, tick **I opened port 8791 on my router**. Allow it if Windows Firewall asks.
3. Your address is `http://YOUR-PUBLIC-IP:8791`. If your provider changes your IP address, friends must update it with **New address**.

## What friends can see

| Shared | Never shared |
|---|---|
| Entries in the libraries you switched on, with covers, dates and ratings | Your password, settings and files |
| Achievements and Gamerscore, if you use them | Your notes, unless you allow it in **Settings → Friends** |
| Your walkthroughs. Friends can copy them, without your ticks, unless you switch that off in **Settings → Friends** | Your Wishlist |

Snapshots update about once a minute, and the last one stays visible when your friend is offline. If only one of you has an address, that person can't open or copy the other's walkthroughs; everything else works both ways.

## Choose what each friend sees

To begin with, a friend sees every library you've switched on. To change that:

- **Per friend:** in **Settings → Friends**, press **Change** next to their name and untick what you'd rather keep to yourself. **Games** includes your achievements and Gamerscore. You can also choose under **What they'll see** while making or pasting a code, before anything is sent.
- **Per entry:** open it and press **Make private**. No friend sees it, its guide or its score. For a lot at once, use **Filters → Select several** on a library page.

Changes arrive the next time your dashboards talk, usually within a minute. What a friend has already seen can't be unseen, and what they copied into their own library stays theirs. Private hides things from friends; anyone signed in to your own dashboard still sees everything.

## Add something of theirs to yours

Open it on your friend's dashboard and press **＋ Add to mine**. Choose a status and what comes along: the details, the cover, their notes if they share them, and a copy of the walkthrough that starts from zero.

Did you play or watch it together? Tick **Import all** for the same status, hours, dates and everything else. You can also pick just the hours or just the dates. Their rating never comes along, and their notes only if you tick them.

If you have it already, only what's empty is filled in, and your status changes only if you pick another. Copying a walkthrough needs version 1.11 or newer on both sides.

## Tick something off together

Watching a show together, or playing something as a pair? With **FriendSync**, what one of you ticks is ticked for the other too, and unticking goes along as well.

1. Open the game, show or movie and press **FriendSync**. When you add something new, there's a tick for it at the bottom.
2. Choose your friend, and what happens when they tick something: **Tick it for me too**, or **Ask me first**. Your friend chooses for their side.
3. They get a question on their home page. If they say yes and don't have it yet, it's added to their library, with your guide.

| | What counts as a tick |
|---|---|
| **TV shows** | An episode. The guides can be made separately: they match by TVmaze's own numbers. An episode one of you doesn't have in the guide yet waits until it is |
| **Movies** | That you've watched it |
| **Games** | Anything in the guide, but only if you both have the very same one. If yours is different, you can take your friend's. In two versions of one guide, only what's in both counts |

Good to know:

- It's only for that one thing. Your friend can't change anything else, and notes, ratings and the dates you typed aren't shared by it.
- Unticking works both ways. If one of you unticks something, the other's goes too. The exception is what you did yourself: if you ticked it, or your own save did, your friend can't take it away.
- Resetting, replacing or restarting a guide only counts for whoever does it. It never unticks anything for a friend.
- There's a list of what your friend ticked and unticked, and you can undo each one or all of them.
- What was ticked before isn't copied, unless you ask for it. Each of you decides that for yourself.
- When one PC is off, ticks wait until both are on.
- Achievements from Steam and RetroAchievements have to be earned, so those never come from a friend.
- Going on without them for a while? Turn on **Keep my own ticks to myself for now**.
- **Stop FriendSync** works for either of you. You both keep what's ticked.
- One friend for each thing, for now. You both need version 6.1.0 or newer, and 6.2.0 for unticking to go along.
- A tick from a friend counts for your Gamerscore like one of your own, in a championship too.

**Remove** cuts someone off at once. To link up again, make a new code.

## If it doesn't connect

| Message | What to do |
|---|---|
| Can't reach your friend's dashboard | Their PC must be on and awake, with it running. A brand-new address can take ten minutes to be known everywhere. |
| Your friends can't reach you right now | Tailscale wants you to sign in again. Press **Fix it** on your home page. |
| Something answered, but it is not a friend link | The tunnel or port forwarding goes to the wrong port. Use `8791`, or the friends port you chose during setup. |
| That address forwards to another page | A login page is in the way. Give the friend link its own hostname without one. |
| The clocks on your two PCs disagree | Turn on **Set time automatically** in Windows on both PCs. |
| This friend link is no longer valid | One of you removed the other. Make a new code. |

To test an address, open `YOUR-ADDRESS/peer/v1/hello` in a browser. It should show `{"your_media_dashboard":true}`.

## Using your own dashboard away from home

This is separate, and you can do it without hosting for friends. See [Your dashboard on your phone](YOUR-OWN-ADDRESS.md#your-dashboard-on-your-phone).
