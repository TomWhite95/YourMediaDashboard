# Your own address: the basics

Your dashboard runs on your PC, and to begin with only your PC can open it. This page is for people who want more: friends linking up, or your own dashboard on your phone.

## Do you need this?

| You want to… | You need |
|---|---|
| Use the dashboard on your PC | Nothing. You're done. |
| Link with a friend who already has an address | Nothing. Ask them for a code and paste it. |
| Be the one who invites friends | An address. [Way A](#way-a-no-domain-free) or [Way B](#way-b-your-own-domain) |
| Open your own dashboard on your phone or laptop | [Your dashboard on your phone](#your-dashboard-on-your-phone) |
| Import your Steam games | **No domain.** See [Steam's domain box](#steams-domain-box) |

In a group, only one person needs an address for each link. If one of you hosts, everyone else just pastes a code.

## Four words worth knowing

- **Domain:** a name you rent, such as `example.com`. You pay for it every year.
- **Hostname:** a name on that domain, such as `friends.example.com`. You can make as many as you like, free.
- **Tunnel:** a small program on your PC that connects out to a company such as Cloudflare or Tailscale. Visitors go to them, and they pass it on to your PC. You don't open anything on your router.
- **Port:** the door number on your PC. Yours are **8791** for friends and **8790** for your own dashboard, unless you chose others during setup.

**Keep the two doors apart.** The friends door shows friends what you share and has no login page. The other one is your whole dashboard.

## Way A: no domain, free

Best if you've never done this. It takes about ten minutes.

1. Install [Tailscale](https://tailscale.com/download) on the PC that runs your dashboard, and sign in.
2. Right-click the Start button, choose **Terminal (Admin)**, and run:

   ```
   tailscale funnel --bg 8791
   ```

3. The first time, it asks you to approve Funnel in your browser. Do that, and run the line again if it stopped.
4. It prints an address ending in `.ts.net`. That's yours. A new one can take about ten minutes to work.

Now go to [Invite your friends](#invite-your-friends).

## Way B: your own domain

Best if you have a domain, or would like a nicer address. You need a free Cloudflare account.

**1. Get a domain**

- **Buying one?** Buying it [from Cloudflare](https://domains.cloudflare.com/) is the simplest, because it's set up for you. Look at the yearly renewal price, not only the first year.
- **Already have one somewhere else?** [Add it to Cloudflare](https://developers.cloudflare.com/fundamentals/manage-domains/add-site/): choose **Domains → Onboard a domain**, then change the two nameservers at the company you bought it from. That can take a while to come through.
- **Does it already run a website or your email?** Check that Cloudflare copied every DNS record **before** you change the nameservers, and turn DNSSEC off at the old company first. If that sounds worrying, use a different domain or Way A.

**2. Make the tunnel**

1. In Cloudflare, open **Networking → Tunnels** and press **Create Tunnel**. Any name will do, such as `home-pc`.
2. Choose Windows, and follow its steps on the PC that runs your dashboard. You install a small program, then run one line in Terminal (Admin).
3. Wait until the tunnel says **Healthy**.

That line contains a secret token. Don't post it anywhere or send it to anyone.

**3. Point a name at the friends door**

1. Open your tunnel, and under **Routes** press **Add route → Published application**.
2. Hostname: `friends`, and pick your domain.
3. Service URL: `http://localhost:8791`
4. Press **Add route**. Your address is `https://friends.example.com`, with your own domain in it.

Don't put Cloudflare Access or another login page in front of this one. Friends' dashboards can't get past it, and every request is signed already.

Menu names change now and then. [Cloudflare's own guide](https://developers.cloudflare.com/tunnel/get-started/) is always current.

## Invite your friends

1. **Test it.** Open your address with `/peer/v1/hello` after it, such as `https://friends.example.com/peer/v1/hello`. You should see `{"your_media_dashboard":true}`. Try it on your phone with Wi-Fi off, to be sure it works from outside.
2. In your dashboard, open **Settings → Friends**. Enter the address under **My address** and press **Save address**.
3. Type a friend's name, press **Create code**, and send it to them privately. Each code works for one friend.
4. They install their own copy, switch Friends on, paste the code and press **Connect**.

Your PC has to be on for new updates to reach them. When it's off, they still see your last one.

Something not working? See [If it doesn't connect](CONNECTING-FRIENDS.md#if-it-doesnt-connect).

## Your dashboard on your phone

**Out of the box, only the PC it's installed on can open it.** You can change that whether or not you host for friends. Your PC must be on, and you sign in with your dashboard password.

### Just for you (safest, free, no domain)

Only devices signed in to your own Tailscale account can open it.

1. Install [Tailscale](https://tailscale.com/download) on the PC and on your phone, with the same account.
2. On the PC, in Terminal (Admin), run:

   ```
   tailscale serve --bg --https=8443 8790
   ```

3. Open the address it prints on your phone, with `:8443` at the end.

Type `serve` here, not `funnel`. Funnel would put your login page on the public internet.

### From any browser, with your own domain

1. Do Way B, but with the hostname `dashboard` and the Service URL `http://localhost:8790`.
2. Before you add that route, put a lock in front: in Cloudflare, open **Zero Trust → Access controls → Applications**, add `dashboard.example.com`, and allow only your own email address. Then nobody else even sees your login page.
3. Use a long password that you use nowhere else.

### What only works on the PC itself

Everything in your collection, your guides and your charts works from anywhere. These stay on the PC, on purpose: the first setup, finding guides in your Downloads folder by itself (you can still choose or paste one), opening your AI app, Your Overlay, and uninstalling.

## Steam's domain box

To import your games, Steam asks you to make a free key, and its form has a **Domain Name** box. It's meant for people who run websites. **You don't need a domain.** Type:

```
localhost
```

That just means "this computer", which is where your dashboard runs. It changes nothing about what you can import.

- **Have your own domain?** You can type that instead. It makes no difference here.
- **Leave out** `https://`, and don't type someone else's website, a friend's address or your home IP address.
- **Steam doesn't accept it?** Try `localhost.localdomain`.
- **There's a key already?** Steam gives each account one. If you made it, use it. If you didn't, press **Revoke**, change your Steam password, and make a new one: someone may have had access to your account.
- **No form at all?** Steam doesn't give keys to accounts that have never spent money there.

Your key stays on your PC. Don't type it into any other website.

## Staying safe

- Give out the **friends** address only, never the one for your own dashboard.
- Avoid forwarding port 8790 on your router. It isn't encrypted.
- To stop, run `tailscale funnel --https=443 off` or `tailscale serve --https=8443 off`, or delete the route or tunnel in Cloudflare. Removing a friend in Settings cuts that one person off at once.
