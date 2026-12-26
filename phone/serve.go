package main

import (
	"context"
	"crypto/tls"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
	"sync"
	"time"

	"tailscale.com/ipn"
)

const (
	pingPath     = "/link/ping" // answered here, so the address can be tried before anyone uses it
	maxAtOnce    = 96           // requests being answered, from everyone together
	maxFromOne   = 32           // and from one address. A page with many covers asks for a lot at once
	maxBodyBytes = 64 << 20
)

type sourceKey struct{}

// source is the address the visitor really comes from, also when Tailscale's public servers pass the connection on.
func source(ctx context.Context, c net.Conn) context.Context {
	from := c.RemoteAddr().String()
	if t, ok := c.(*tls.Conn); ok {
		if f, ok := t.NetConn().(*ipn.FunnelConn); ok {
			from = f.Src.String()
		}
	}
	if host, _, err := net.SplitHostPort(from); err == nil {
		from = host
	}
	return context.WithValue(ctx, sourceKey{}, from)
}

// limits counts what is going on, so nobody on the internet can keep the dashboard busy.
type limits struct {
	sync.Mutex
	all  int
	from map[string]int
}

func (l *limits) enter(who string) bool {
	l.Lock()
	defer l.Unlock()
	if l.all >= maxAtOnce || l.from[who] >= maxFromOne {
		return false
	}
	l.all++
	l.from[who]++
	return true
}

func (l *limits) leave(who string) {
	l.Lock()
	defer l.Unlock()
	l.all--
	if l.from[who]--; l.from[who] <= 0 {
		delete(l.from, who)
	}
}

func handler(target *url.URL) http.Handler {
	count := &limits{from: map[string]int{}}
	forward := &httputil.ReverseProxy{
		// Rewrite drops every forwarding header a visitor sent. The rest that could pass for one goes too.
		Rewrite: func(r *httputil.ProxyRequest) {
			r.SetURL(target)
			r.Out.Host = r.In.Host
			for name := range r.Out.Header {
				if n := strings.ToLower(name); strings.HasPrefix(n, "cf-") || strings.HasPrefix(n, "x-forwarded") || strings.HasPrefix(n, "tailscale-") || n == "x-real-ip" || n == "forwarded" || n == "via" {
					r.Out.Header.Del(name)
				}
			}
			from, _ := r.In.Context().Value(sourceKey{}).(string)
			r.Out.Header.Set("X-Forwarded-For", from)
			r.Out.Header.Set("X-Forwarded-Proto", "https")
		},
		Transport:     &http.Transport{Proxy: nil, MaxIdleConnsPerHost: 32, IdleConnTimeout: 60 * time.Second, ResponseHeaderTimeout: 3 * time.Minute},
		FlushInterval: 200 * time.Millisecond,
		ErrorLog:      log.New(io.Discard, "", 0),
		ErrorHandler: func(w http.ResponseWriter, _ *http.Request, _ error) {
			http.Error(w, "Not available right now. Try again in a minute.", http.StatusBadGateway)
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == pingPath {
			w.Header().Set("X-Phone-Link", "1")
			w.WriteHeader(http.StatusNoContent)
			return
		}
		who, _ := r.Context().Value(sourceKey{}).(string)
		if !count.enter(who) {
			w.Header().Set("Retry-After", "5")
			http.Error(w, "Too much at once. Try again in a moment.", http.StatusTooManyRequests)
			return
		}
		defer count.leave(who)
		r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
		forward.ServeHTTP(w, r)
	})
}

func serve(ctx context.Context, listener net.Listener, target *url.URL) {
	server := &http.Server{Handler: handler(target), ConnContext: source, ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 90 * time.Second,
		MaxHeaderBytes: 32 << 10, ErrorLog: log.New(io.Discard, "", 0)}
	go func() { <-ctx.Done(); _ = server.Close() }()
	_ = server.Serve(listener)
}

// reachable asks the public internet for the address, the way a phone on mobile data would. It asks public name servers
// itself: the router at home would remember a "no such name" and keep the phone on the same Wi-Fi waiting.
func reachable(ctx context.Context, domain string) bool {
	ctx, cancel := context.WithTimeout(ctx, 15*time.Second)
	defer cancel()
	var found []string
	for _, server := range []string{"1.1.1.1:53", "8.8.8.8:53"} {
		names := &net.Resolver{PreferGo: true, Dial: func(ctx context.Context, network, _ string) (net.Conn, error) {
			return (&net.Dialer{Timeout: 4 * time.Second}).DialContext(ctx, network, server)
		}}
		if found, _ = names.LookupHost(ctx, domain); len(found) > 0 {
			break
		}
	}
	for _, address := range found {
		client := &http.Client{Transport: &http.Transport{Proxy: nil, DisableKeepAlives: true, DialContext: func(ctx context.Context, network, _ string) (net.Conn, error) {
			return (&net.Dialer{Timeout: 6 * time.Second}).DialContext(ctx, network, net.JoinHostPort(address, "443"))
		}}}
		request, _ := http.NewRequestWithContext(ctx, "GET", "https://"+domain+pingPath, nil)
		if reply, err := client.Do(request); err == nil {
			reply.Body.Close()
			if reply.Header.Get("X-Phone-Link") == "1" {
				return true
			}
		}
	}
	return false
}
