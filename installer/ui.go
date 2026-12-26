package main

import (
	"crypto/rand"
	"crypto/subtle"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"net"
	"net/http"
	"net/url"
	"os"
	"path"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

//go:embed ui
var uiFiles embed.FS

type uiState struct {
	sync.Mutex
	Step     string  `json:"step"`
	Fraction float64 `json:"fraction"`
	Running  bool    `json:"running"`
	Finished bool    `json:"finished"`
	Error    string  `json:"error"`
}

// serveUI shows the wizard or the control panel in its own window. The page is served on this PC only,
// and every request needs the one-time key that only that window was given.
func serveUI(mode string) error {
	cleanTemp()
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return err
	}
	raw := make([]byte, 24)
	if _, err := rand.Read(raw); err != nil {
		return err
	}
	key, host := hex.EncodeToString(raw), listener.Addr().String()
	quit := make(chan struct{})
	var once sync.Once
	leave := func() { once.Do(func() { close(quit) }) }
	var seen atomic.Int64
	seen.Store(time.Now().Unix())
	work := &uiState{}
	pages, _ := fs.Sub(uiFiles, "ui")

	mux := http.NewServeMux()
	api := func(route string, handler func(body []byte) (any, error)) {
		mux.HandleFunc("/api/"+route, func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json; charset=utf-8")
			w.Header().Set("Cache-Control", "no-store")
			if r.Method != http.MethodPost || subtle.ConstantTimeCompare([]byte(r.Header.Get("X-Key")), []byte(key)) != 1 {
				w.WriteHeader(http.StatusForbidden)
				return
			}
			seen.Store(time.Now().Unix())
			body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 8<<20))
			var result any
			if err == nil {
				result, err = handler(body)
			}
			if err != nil {
				w.WriteHeader(http.StatusBadRequest)
				result = map[string]string{"error": err.Error()}
			}
			_ = json.NewEncoder(w).Encode(result)
		})
	}
	background := func(job func(progress) error) error {
		work.Lock()
		defer work.Unlock()
		if work.Running {
			return errors.New("Already working on it.")
		}
		work.Running, work.Finished, work.Error, work.Step, work.Fraction = true, false, "", "Getting ready", 0
		go func() {
			err := job(func(step string, fraction float64) {
				work.Lock()
				work.Step, work.Fraction = step, fraction
				work.Unlock()
			})
			work.Lock()
			work.Running, work.Finished = false, err == nil
			if err != nil {
				work.Error = err.Error()
			}
			work.Unlock()
		}()
		return nil
	}

	saved := "" // the backup made from this window
	api("state", func([]byte) (any, error) { return describe(mode), nil })
	api("ports", func(body []byte) (any, error) {
		var p Ports
		if err := json.Unmarshal(body, &p); err != nil {
			return nil, err
		}
		c, installed := loadConfig()
		if !installed && hasOld() {
			c, installed = oldConfig()
		}
		busy := map[string]bool{}
		for name, port := range map[string]int{"dashboard": p.Dashboard, "friends": p.Friends, "gamevault": p.GameVault} {
			mine := installed && (port == c.Ports.Dashboard || port == c.Ports.Friends || port == c.Ports.GameVault)
			busy[name] = !mine && !portFree(port)
		}
		return busy, nil
	})
	api("install", func(body []byte) (any, error) {
		var ch Choices
		if err := json.Unmarshal(body, &ch); err != nil {
			return nil, err
		}
		if err := ch.check(); err != nil {
			return nil, err
		}
		return map[string]bool{"ok": true}, background(func(p progress) error { return install(ch, false, p) })
	})
	api("latest", func([]byte) (any, error) {
		c, _ := loadConfig()
		what, err := newestRelease()
		return map[string]any{"version": c.Version, "latest": what.Version, "newer": compare(what.Version, c.Version) > 0, "ready": what.Ready}, err
	})
	// Two ways to the same end: the files attached to this program, or the newest ones from GitHub.
	api("update", func([]byte) (any, error) {
		if _, _, closePayload, err := payload(); err == nil {
			closePayload()
			return map[string]bool{"ok": true}, background(quickUpdate)
		}
		return map[string]bool{"ok": true, "online": true}, background(updateOnline)
	})
	api("progress", func([]byte) (any, error) {
		work.Lock()
		defer work.Unlock()
		return map[string]any{"step": work.Step, "fraction": work.Fraction, "running": work.Running, "finished": work.Finished, "error": work.Error}, nil
	})
	api("start", func([]byte) (any, error) {
		c, _ := loadConfig()
		if err := startRunner(); err != nil {
			return nil, err
		}
		if !waitFor(25*time.Second, func() bool { return dashboardUp(c) }) {
			return nil, errors.New("The dashboard did not start. The log is in " + logDir())
		}
		return describe(mode), nil
	})
	api("stop", func([]byte) (any, error) {
		if !stopRunner() {
			return nil, errors.New("Your Media Dashboard did not stop in time. Try again in a moment.")
		}
		return describe(mode), nil
	})
	api("autostart", func(body []byte) (any, error) {
		var on bool
		if err := json.Unmarshal(body, &on); err != nil {
			return nil, err
		}
		setAutostart(on)
		return describe(mode), nil
	})
	api("open", func(body []byte) (any, error) {
		var what string
		_ = json.Unmarshal(body, &what)
		c, _ := loadConfig()
		switch what {
		case "dashboard":
			return map[string]bool{"ok": true}, openDashboard()
		case "gamevault":
			return map[string]bool{"ok": true}, openExternal("http://127.0.0.1:" + strconv.Itoa(c.Ports.GameVault) + "/")
		case "https://steamidx.com/settings/api", "https://www.steamgriddb.com/profile/preferences/api", "https://www.themoviedb.org/settings/api":
			return map[string]bool{"ok": true}, openExternal(what)
		case "phone":
			return map[string]bool{"ok": true}, openExternal(dashboardURL(c) + "#phone")
		case "help":
			return map[string]bool{"ok": true}, openExternal(dashboardURL(c) + "#help")
		case "backup":
			if saved == "" {
				return nil, errors.New("No backup has been saved yet.")
			}
			return map[string]bool{"ok": true}, showFile(saved)
		case "overlay":
			return map[string]bool{"ok": true}, startOverlay()
		case "data":
			return map[string]bool{"ok": true}, openExternal(homeDir())
		case "logs":
			return map[string]bool{"ok": true}, openExternal(logDir())
		}
		return nil, errors.New("unknown")
	})
	api("uninstall", func(body []byte) (any, error) {
		var deleteData bool
		if err := json.Unmarshal(body, &deleteData); err != nil {
			return nil, err
		}
		return map[string]bool{"ok": true}, background(func(p progress) error { return uninstall(deleteData, p) })
	})
	api("backup", func([]byte) (any, error) {
		path, err := saveBackup()
		if err == nil {
			saved = path
		}
		return map[string]string{"path": path}, err
	})
	api("quit", func([]byte) (any, error) {
		time.AfterFunc(300*time.Millisecond, leave)
		return map[string]bool{"ok": true}, nil
	})
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		name := strings.TrimPrefix(path.Clean(r.URL.Path), "/")
		if name == "" {
			name = "index.html"
		}
		data, err := fs.ReadFile(pages, name)
		if err != nil {
			http.NotFound(w, r)
			return
		}
		types := map[string]string{".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json"}
		w.Header().Set("Content-Type", types[filepath.Ext(name)])
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		_, _ = w.Write(data)
	})
	server := &http.Server{Handler: http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Host != host { // a web page elsewhere cannot reach this by pointing a name at 127.0.0.1
			w.WriteHeader(http.StatusForbidden)
			return
		}
		mux.ServeHTTP(w, r)
	})}
	go func() { _ = server.Serve(listener) }()

	address := "http://" + host + "/#" + url.QueryEscape(key)
	var closed <-chan struct{}
	if os.Getenv("YMD_TEST") != "" { // automated tests drive the page with their own browser
		println(address)
	} else {
		closed = openWindow(address)
	}
	busy := func() bool { work.Lock(); defer work.Unlock(); return work.Running }
	tick := time.NewTicker(2 * time.Second)
	defer tick.Stop()
	for {
		select {
		case <-quit:
			return nil
		case <-closed:
			for busy() {
				time.Sleep(300 * time.Millisecond)
			}
			return nil
		case <-tick.C:
			// Browsers slow down hidden pages to about one call a minute, so be patient.
			if !busy() && time.Now().Unix()-seen.Load() > 180 {
				return nil
			}
		}
	}
}

// describe is everything the page needs to draw itself.
func describe(mode string) map[string]any {
	c, installed := loadConfig()
	profile, old := readMap(profileFile()), false
	if !installed {
		// Offer the choices made in version 1.0, which had another name.
		if previous, ok := oldConfig(); ok && hasOld() {
			c, old = previous, true
			profile = readMap(filepath.Join(oldHome(), "data", "profile.json"))
		}
	}
	z, _, closePayload, err := payload()
	have := map[string]bool{}
	newVersion := ""
	if err == nil {
		for _, f := range z.File {
			have[strings.SplitN(f.Name, "/", 2)[0]] = true
			if f.Name == "manifest.json" {
				if r, err := f.Open(); err == nil {
					var m Manifest
					_ = json.NewDecoder(r).Decode(&m)
					r.Close()
					newVersion = m.Version
				}
			}
		}
		closePayload()
	}
	ports := c.Ports
	if !installed && !old {
		ports = freePorts(ports)
	}
	data := dataDir()
	if old {
		data = filepath.Join(oldHome(), "data")
	}
	keys := readMap(filepath.Join(data, "art-config.json"))
	links := readMap(filepath.Join(data, "friends", "friends.json"))
	_, dataErr := os.Stat(filepath.Join(data, "media.sqlite3"))
	return map[string]any{
		"mode": mode, "setup": err == nil, "installed": installed, "version": c.Version, "new_version": newVersion, "step": compare(newVersion, c.Version), "has": have,
		"ports": ports, "gamevault": c.GameVault, "overlay": c.Overlay, "profile": profile, "friend_url": links["url"], "open_port": links["open_port"],
		"running": installed && dashboardUp(c), "gamevault_running": installed && c.GameVault && gamevaultUp(c), "autostart": autostartOn(),
		"keys":     map[string]bool{"steamgriddb": keys["steamgriddb_key"] != nil, "tmdb": keys["tmdb_key"] != nil},
		"data_dir": homeDir(), "had_data": dataErr == nil, "old": old,
	}
}

func freePorts(p Ports) Ports {
	taken := map[int]bool{}
	next := func(port int) int {
		for ; port < 65000; port++ {
			if !taken[port] && portFree(port) {
				taken[port] = true
				return port
			}
		}
		return port
	}
	return Ports{next(p.Dashboard), next(p.Friends), next(p.GameVault)}
}
