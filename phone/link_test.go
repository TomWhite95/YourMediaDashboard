package main

import (
	"bufio"
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
	"time"

	"tailscale.com/client/local"
	"tailscale.com/ipn/store/mem"
	"tailscale.com/net/netns"
	"tailscale.com/tailcfg"
	"tailscale.com/tsnet"
	"tailscale.com/tstest/integration"
	"tailscale.com/tstest/integration/testcontrol"
	"tailscale.com/types/logger"
)

const domain = "media-test01.tail-scale.ts.net"

func selfSigned(t *testing.T) *tls.Config {
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	cert := &x509.Certificate{SerialNumber: big.NewInt(1), DNSNames: []string{domain}, NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(time.Hour)}
	der, err := x509.CreateCertificate(rand.Reader, cert, cert, &key.PublicKey, key)
	if err != nil {
		t.Fatal(err)
	}
	return &tls.Config{Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: key}}}
}

// The whole way: sign in, allow the address, and a visitor from the internet reaching the dashboard's door.
func TestFromNothingToAPhone(t *testing.T) {
	netns.SetEnabled(false)
	defer netns.SetEnabled(true)
	none := tailcfg.NodeCapMap{}
	control := &testcontrol.Server{DERPMap: integration.RunDERPAndSTUN(t, logger.Discard, "127.0.0.1"), DNSConfig: &tailcfg.DNSConfig{Proxied: true},
		MagicDNSDomain: "tail-scale.ts.net", Logf: logger.Discard, RequireAuth: true, DefaultNodeCapabilities: &none}
	control.HTTPTestServer = httptest.NewUnstartedServer(control)
	control.HTTPTestServer.Start()
	defer control.HTTPTestServer.Close()

	door := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		fmt.Fprintf(w, "%s %s host=%s for=%s proto=%s cf=%q body=%s", r.Method, r.URL, r.Host, r.Header.Get("X-Forwarded-For"), r.Header.Get("X-Forwarded-Proto"), r.Header.Get("CF-Connecting-IP"), body)
	}))
	defer door.Close()
	target, err := parseTarget(door.URL)
	if err != nil {
		t.Fatal(err)
	}

	out, in := io.Pipe()
	l := newLink(t.TempDir(), "media-test01", target, in)
	l.server.ControlURL, l.every = control.HTTPTestServer.URL, 100*time.Millisecond
	l.askFeature = func(context.Context, *local.Client) (*tailcfg.QueryFeatureResponse, error) {
		return &tailcfg.QueryFeatureResponse{URL: "https://login.tailscale.com/f/funnel?node=x", ShouldWait: true}, nil
	}
	l.certificate = func(context.Context, *local.Client, string) error { return nil }
	l.reachable = func(context.Context, string) bool { return true }
	l.options = []tsnet.FunnelOption{tsnet.FunnelTLSConfig(selfSigned(t))}
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	defer cancel()
	ended := make(chan error, 1)
	go func() { ended <- l.run(ctx); in.Close() }()

	events := make(chan event, 50)
	go func() {
		for lines := bufio.NewScanner(out); lines.Scan(); {
			var e event
			if json.Unmarshal(lines.Bytes(), &e) == nil {
				t.Logf("%s", lines.Bytes())
				events <- e
			}
		}
	}()
	until := func(state string) event {
		for {
			select {
			case e := <-events:
				if e.State == state {
					return e
				}
			case <-ctx.Done():
				t.Fatalf("never got to %q", state)
			}
		}
	}

	login := until("login")
	if !control.CompleteAuth(login.URL) {
		t.Fatalf("the sign-in address %q is not the one Tailscale gave", login.URL)
	}
	if enable := until("enable"); !strings.HasPrefix(enable.URL, "https://login.tailscale.com/f/funnel") {
		t.Fatalf("no page to allow the address: %+v", enable)
	}
	lc, _ := l.server.LocalClient()
	st, err := lc.StatusWithoutPeers(ctx)
	if err != nil {
		t.Fatal(err)
	}
	control.SetNodeCapMap(st.Self.PublicKey, tailcfg.NodeCapMap{"https": nil, "funnel": nil, "https://tailscale.com/cap/funnel-ports?ports=443,8443,10000": nil})
	if ready := until("ready"); ready.Address != "https://"+domain {
		t.Fatalf("the address is %q", ready.Address)
	}

	// A stand-in for Tailscale's public servers, which pass on what arrives from the internet.
	relay := &tsnet.Server{Dir: t.TempDir(), ControlURL: control.HTTPTestServer.URL, Hostname: "relay", Store: new(mem.Store), Ephemeral: true, UserLogf: logger.Discard, Logf: logger.Discard}
	defer relay.Close()
	go func() {
		rc, err := relay.LocalClient()
		for err == nil && ctx.Err() == nil {
			if s, e := rc.StatusWithoutPeers(ctx); e == nil && s.AuthURL != "" && control.CompleteAuth(s.AuthURL) {
				return
			}
			time.Sleep(100 * time.Millisecond)
		}
	}()
	rst, err := relay.Up(ctx)
	if err != nil {
		t.Fatal(err)
	}
	control.SetUnsignedPeerAPIOnly(rst.Self.PublicKey, true)
	st, _ = lc.StatusWithoutPeers(ctx)
	peerAPI := strings.TrimPrefix(st.Self.PeerAPIURL[len(st.Self.PeerAPIURL)-1], "http://")
	dial := func(context.Context, string, string) (net.Conn, error) {
		var last error
		for try := 0; try < 60 && ctx.Err() == nil; try++ {
			c, err := relay.Dial(ctx, "tcp", peerAPI)
			if err == nil {
				fmt.Fprintf(c, "POST /v0/ingress HTTP/1.1\r\nHost: %s\r\nTailscale-Ingress-Src: 203.0.113.9:4711\r\nTailscale-Ingress-Target: %s:443\r\nContent-Length: 0\r\n\r\n", peerAPI, domain)
				r := bufio.NewReader(c)
				reply, err := http.ReadResponse(r, nil)
				if err == nil && reply.StatusCode == 101 {
					return buffered{c, r}, nil
				}
				if err == nil {
					err = fmt.Errorf("status %d", reply.StatusCode)
				}
				c.Close()
				last = err
			} else {
				last = err
			}
			time.Sleep(250 * time.Millisecond)
		}
		return nil, last
	}
	visitor := &http.Client{Timeout: 40 * time.Second, Transport: &http.Transport{DialContext: dial, TLSClientConfig: &tls.Config{InsecureSkipVerify: true, ServerName: domain}}}
	request, _ := http.NewRequest("POST", "https://"+domain+"/api/x?y=1", strings.NewReader("hello"))
	request.Header.Set("X-Forwarded-For", "127.0.0.1")
	request.Header.Set("CF-Connecting-IP", "10.0.0.1")
	reply, err := visitor.Do(request)
	if err != nil {
		t.Fatal(err)
	}
	body, _ := io.ReadAll(reply.Body)
	if want := "POST /api/x?y=1 host=" + domain + " for=203.0.113.9 proto=https cf=\"\" body=hello"; string(body) != want {
		t.Fatalf("got  %s\nwant %s", body, want)
	}
	if ping, err := visitor.Get("https://" + domain + pingPath); err != nil || ping.Header.Get("X-Phone-Link") != "1" {
		t.Fatalf("the address can't be tried: %v", err)
	}
	cancel()
	select {
	case err := <-ended:
		if err != nil {
			t.Fatal(err)
		}
	case <-time.After(20 * time.Second):
		t.Fatal("it didn't end when asked")
	}
}

type buffered struct {
	net.Conn
	r *bufio.Reader
}

func (b buffered) Read(p []byte) (int, error) { return b.r.Read(p) }

func TestOnlyThisPC(t *testing.T) {
	for _, bad := range []string{"http://192.168.1.4:80", "https://127.0.0.1:1", "http://127.0.0.1", "http://127.0.0.1:80/x", "http://localhost:80", ""} {
		if _, err := parseTarget(bad); err == nil {
			t.Errorf("%q was accepted", bad)
		}
	}
}

func TestNobodyCanFillIt(t *testing.T) {
	hold, arrived := make(chan struct{}), make(chan struct{}, 200)
	door := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { arrived <- struct{}{}; <-hold }))
	defer door.Close()
	target, _ := url.Parse(door.URL)
	h := handler(target)
	ask := func(from string) int {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", "/", nil).WithContext(context.WithValue(context.Background(), sourceKey{}, from)))
		return w.Code
	}
	for range maxFromOne {
		go ask("203.0.113.9")
	}
	for range maxFromOne {
		<-arrived
	}
	if code := ask("203.0.113.9"); code != http.StatusTooManyRequests {
		t.Errorf("one visitor over the limit got %d", code)
	}
	done := make(chan int)
	go func() { done <- ask("198.51.100.7") }()
	<-arrived // someone else still gets in
	close(hold)
	if code := <-done; code != 200 {
		t.Errorf("another visitor got %d", code)
	}
}

// Friends' dashboards sign the address they ask for, letter by letter, and check the signature on the answer.
func TestFriendsRequestsArriveAsTheyWereSigned(t *testing.T) {
	door := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		w.Header().Set("X-Suite-Sign", "answer")
		fmt.Fprintf(w, "%s %s %s%s%s%s %s", r.Method, r.RequestURI, r.Header.Get("X-Suite-Friend"), r.Header.Get("X-Suite-Time"), r.Header.Get("X-Suite-Nonce"), r.Header.Get("X-Suite-Sign"), body)
	}))
	defer door.Close()
	target, _ := parseTarget(door.URL)
	public := httptest.NewServer(handler(target))
	defer public.Close()
	for _, path := range []string{"/peer/v1/exchange", "/peer/v1/art/avatar", "/peer/v1/guide/7/art/A%20name%20%28it%27s%20odd%29%20%C3%A9%2B%26.png"} {
		request, _ := http.NewRequest("POST", public.URL+path, strings.NewReader("{}"))
		for i, name := range []string{"X-Suite-Friend", "X-Suite-Time", "X-Suite-Nonce", "X-Suite-Sign"} {
			request.Header.Set(name, fmt.Sprint(i))
		}
		reply, err := http.DefaultClient.Do(request)
		if err != nil {
			t.Fatal(err)
		}
		body, _ := io.ReadAll(reply.Body)
		reply.Body.Close()
		if want := "POST " + path + " 0123 {}"; string(body) != want || reply.Header.Get("X-Suite-Sign") != "answer" {
			t.Errorf("got  %s\nwant %s", body, want)
		}
	}
}
