# Connecting friends

Each person runs their own copy. **Only one of you needs an address** that the other can reach. Whoever has it creates the code.

Never done this before? **[Your own address: the basics](YOUR-OWN-ADDRESS.md)** explains the words and takes you through it one step at a time.

## If your friend sent you a code

1. Open your dashboard and go to **Settings → Friends**. If it says Friends is off, switch it on under **You** first.
2. Paste the code under **My friend sent me a code** and press **Connect**.

That's all. You need no domain and no open port.

## If you are sending the code

First get an address, using one of the three ways below. Then, in **Settings → Friends**:

1. Enter it under **My address** and press **Save address**.
2. Type your friend's name and press **Create code**.
3. Send the code to that friend, privately. Each code works for one friend.

### Way 1: your own domain

Uses a free Cloudflare account and a domain you own.

1. [Add your domain to Cloudflare](https://developers.cloudflare.com/fundamentals/manage-domains/add-site/).
2. [Create a tunnel](https://developers.cloudflare.com/tunnel/get-started/) and install its connector on the PC that runs Your Media Dashboard.
3. Add a **published application** to the tunnel:
   - Hostname: `friends.example.com` (any name on your domain)
   - Service URL: `http://localhost:8791`
4. Your address is `https://friends.example.com`.

Don't put Cloudflare Access or another login page in front of this hostname. Friends' dashboards can't get past it, and it isn't needed: every request is signed.

### Way 2: no domain

[Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel) gives you a free https address. Your friend installs nothing.

1. Install [Tailscale](https://tailscale.com/download) on the PC that runs Your Media Dashboard and sign in.
2. Open Terminal **as administrator** and run `tailscale funnel --bg 8791`. The first time, it asks you to approve Funnel in your browser.
3. It prints an address ending in `.ts.net`. That is your address. A new one can take about ten minutes to work.

### Way 3: an open port

Works without any other service, but **what you share is not encrypted on the way**. The two ways above are safer.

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
- **Per entry:** open it and press **🔒 Make private**. No friend sees it, its guide or its score. For a lot at once, use **Edit multiple**.

Changes arrive the next time your dashboards talk, usually within a minute. What a friend has already seen can't be unseen, and what they copied into their own library stays theirs. Private hides things from friends; anyone signed in to your own dashboard still sees everything.

## Add something of theirs to yours

Open it on your friend's dashboard and press **＋ Add to mine**. Choose a status and what comes along: the details, the cover, their notes if they share them, and a copy of the walkthrough that starts from zero.

Did you play or watch it together? Tick **Import all** for the same status, hours, dates and everything else. You can also pick just the hours or just the dates. Their rating never comes along, and their notes only if you tick them.

If you have it already, only what's empty is filled in, and your status changes only if you pick another. Copying a walkthrough needs version 1.11 or newer on both sides.

**Remove** cuts someone off at once. To link up again, make a new code.

## If it doesn't connect

| Message | What to do |
|---|---|
| Can't reach your friend's dashboard | Their PC must be on, with it running. Check the address. |
| Something answered, but it is not a friend link | The tunnel or port forwarding goes to the wrong port. Use `8791`, or the friends port you chose during setup. |
| That address forwards to another page | A login page is in the way. Give the friend link its own hostname without one. |
| The clocks on your two PCs disagree | Turn on **Set time automatically** in Windows on both PCs. |
| This friend link is no longer valid | One of you removed the other. Make a new code. |

To test an address, open `YOUR-ADDRESS/peer/v1/hello` in a browser. It should show `{"your_media_dashboard":true}`.

## Using your own dashboard away from home

This is separate, and you can do it without hosting for friends. See [Your dashboard on your phone](YOUR-OWN-ADDRESS.md#your-dashboard-on-your-phone).
