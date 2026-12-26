// The phone link: gives the dashboard an https address of its own, so a linked phone can open it from anywhere.
//
// It carries a Tailscale node inside itself (tsnet), so nothing is installed and no administrator is needed. The dashboard starts
// it, reads one line of JSON for every step, and ends it by closing its input. Two lines can be sent to it: "stop" and "forget".
//
// This program decides nothing about who gets in. Everything that arrives goes to a door of the dashboard that only answers
// phones linked by scanning a code (dashboard/phone.py). What it does do is keep the internet from wearing that door out.
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net/url"
	"os"
	"regexp"
	"strings"
	"sync"
	"time"

	"tailscale.com/client/local"
	"tailscale.com/envknob"
	"tailscale.com/tailcfg"
	"tailscale.com/tsnet"
)

// event is one line for the dashboard. State is one of:
//
//	starting  getting going, or back after the PC was offline
//	login     someone has to sign in at URL
//	approve   the owner of the Tailscale network has to approve this PC
//	enable    someone has to allow the public address at URL
//	almost    signed in; the certificate and the address are on their way
//	ready     Address works
//	problem   Text says what is wrong; it keeps trying
//	gone      signed out, and forgotten here
type event struct {
	State   string `json:"state"`
	URL     string `json:"url,omitempty"`
	Address string `json:"address,omitempty"`
	Text    string `json:"text,omitempty"`
	Expires int64  `json:"expires,omitempty"` // when Tailscale wants a new sign-in, or 0
}

type link struct {
	server *tsnet.Server
	target *url.URL
	out    io.Writer
	every  time.Duration

	// Replaced by the test, which has no Let's Encrypt, no public DNS and no consent page.
	askFeature  func(context.Context, *local.Client) (*tailcfg.QueryFeatureResponse, error)
	certificate func(context.Context, *local.Client, string) error
	reachable   func(context.Context, string) bool
	options     []tsnet.FunnelOption

	mu   sync.Mutex
	last event
}

func (l *link) say(e event) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if e == l.last {
		return
	}
	l.last = e
	raw, _ := json.Marshal(e)
	fmt.Fprintf(l.out, "%s\n", raw)
}

func newLink(dir, name string, target *url.URL, out io.Writer) *link {
	quiet := func(string, ...any) {}
	return &link{
		server: &tsnet.Server{Dir: dir, Hostname: name, UserLogf: quiet, Logf: quiet},
		target: target, out: out, every: 2 * time.Second,
		askFeature: func(ctx context.Context, lc *local.Client) (*tailcfg.QueryFeatureResponse, error) {
			return lc.QueryFeature(ctx, "funnel")
		},
		certificate: func(ctx context.Context, lc *local.Client, domain string) error {
			_, _, err := lc.CertPair(ctx, domain)
			return err
		},
		reachable: reachable,
	}
}

// run keeps the address up until ctx ends. Every trouble is reported and tried again; none of it is final.
func (l *link) run(ctx context.Context) error {
	l.say(event{State: "starting"})
	if err := l.server.Start(); err != nil {
		return err
	}
	lc, err := l.server.LocalClient()
	if err != nil {
		return err
	}
	var (
		opened           bool
		asked, requested time.Time
		consent          event
		shown            string // the address that has been reported as working
		wait             = l.every
	)
	for {
		st, err := lc.StatusWithoutPeers(ctx)
		if err != nil {
			if ctx.Err() != nil {
				return nil
			}
			l.say(event{State: "problem", Text: "Tailscale does not answer. Trying again."})
		} else {
			switch st.BackendState {
			case "NeedsLogin":
				shown = ""
				if st.AuthURL != "" {
					l.say(event{State: "login", URL: st.AuthURL})
				} else if time.Since(requested) > 20*time.Second {
					requested = time.Now()
					_ = lc.StartLoginInteractive(ctx)
				}
			case "NeedsMachineAuth":
				shown = ""
				l.say(event{State: "approve"})
			case "Running":
				if st.Self == nil || !st.Self.HasCap("https") || !st.Self.HasCap("funnel") {
					if time.Since(asked) > 45*time.Second {
						asked = time.Now()
						consent = event{State: "problem", Text: "Tailscale did not say how to allow the address. Trying again."}
						if info, err := l.askFeature(ctx, lc); err == nil && !info.Complete {
							consent = event{State: "enable", URL: info.URL, Text: info.Text}
						} else if err == nil {
							consent = event{State: "almost"}
						}
					}
					l.say(consent)
					break
				}
				if len(st.CertDomains) == 0 {
					l.say(event{State: "almost"})
					break
				}
				domain := st.CertDomains[0]
				if shown == domain {
					break
				}
				l.say(event{State: "almost"})
				if !opened {
					listener, err := l.server.ListenFunnel("tcp", ":443", l.options...)
					if err != nil {
						l.say(event{State: "problem", Text: "The address could not be opened: " + plain(err)})
						break
					}
					opened = true
					go serve(ctx, listener, l.target)
				}
				if err := l.certificate(ctx, lc, domain); err != nil {
					l.say(event{State: "problem", Text: "The certificate for the address is not there yet: " + plain(err)})
					wait = 30 * time.Second // Let's Encrypt counts attempts
					break
				}
				// A brand-new name can take a few minutes to be known everywhere.
				note := ""
				if end := time.Now().Add(4 * time.Minute); true {
					for !l.reachable(ctx, domain) {
						if ctx.Err() != nil {
							return nil
						}
						if time.Now().After(end) {
							note = "A new address can take ten minutes to be known everywhere."
							break
						}
						pause(ctx, 4*time.Second)
					}
				}
				shown = domain
				ready := event{State: "ready", Address: "https://" + domain, Text: note}
				if st.Self.KeyExpiry != nil {
					ready.Expires = st.Self.KeyExpiry.Unix()
				}
				l.say(ready)
			case "Stopped", "NoState", "Starting":
				if shown == "" {
					l.say(event{State: "starting"})
				}
			}
		}
		if !pause(ctx, wait) {
			return nil
		}
		wait = l.every
	}
}

func pause(ctx context.Context, d time.Duration) bool {
	select {
	case <-ctx.Done():
		return false
	case <-time.After(d):
		return true
	}
}

// plain keeps an error short enough to read, and without the addresses of anyone's network.
func plain(err error) string {
	text := regexp.MustCompile(`\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b`).ReplaceAllString(err.Error(), "…")
	if len(text) > 240 {
		text = text[:240] + "…"
	}
	return text
}

func parseTarget(raw string) (*url.URL, error) {
	u, err := url.Parse(raw)
	if err != nil || u.Scheme != "http" || u.Hostname() != "127.0.0.1" || u.Port() == "" || strings.Trim(u.Path, "/") != "" {
		return nil, errors.New("-to must be an address on this PC, such as http://127.0.0.1:8793")
	}
	return u, nil
}

func main() {
	dir := flag.String("dir", "", "folder for this PC's Tailscale identity")
	name := flag.String("name", "", "name of the address")
	to := flag.String("to", "", "the dashboard's door for phones")
	flag.Parse()
	target, err := parseTarget(*to)
	if err == nil && (*dir == "" || !regexp.MustCompile(`^[a-z][a-z0-9-]{2,40}$`).MatchString(*name)) {
		err = errors.New("-dir and -name are needed")
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	envknob.SetNoLogsNoSupport() // no logs leave this PC
	l := newLink(*dir, *name, target, os.Stdout)
	ctx, cancel := context.WithCancel(context.Background())
	forget := false
	go func() {
		// The dashboard holds the other end. When it ends, for whatever reason, so does this.
		lines := bufio.NewScanner(os.Stdin)
		for lines.Scan() {
			if word := strings.TrimSpace(lines.Text()); word == "stop" || word == "forget" {
				forget = word == "forget"
				break
			}
		}
		cancel()
	}()
	err = l.run(ctx)
	if forget {
		if lc, e := l.server.LocalClient(); e == nil {
			out, done := context.WithTimeout(context.Background(), 10*time.Second)
			_ = lc.Logout(out)
			done()
		}
		l.say(event{State: "gone"})
	}
	_ = l.server.Close()
	if err != nil {
		l.say(event{State: "problem", Text: plain(err)})
		os.Exit(1)
	}
}
