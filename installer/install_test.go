package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
)

// Reset my password shows the key in this account's own folder, and opens a page with the code it gets back.
func TestResetLink(t *testing.T) {
	status, file := http.StatusOK, filepath.Join(t.TempDir(), "overlay.key")
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var sent struct{ Key string }
		if json.NewDecoder(r.Body).Decode(&sent) != nil || r.URL.Path != "/api/reset-link" || r.Method != "POST" || sent.Key != "the key" {
			t.Error("asked for", r.Method, r.URL.Path, sent.Key)
		}
		w.WriteHeader(status)
		_, _ = w.Write([]byte(`{"code":"abc"}`))
	}))
	defer server.Close()
	at, _ := url.Parse(server.URL)
	c := Config{}
	c.Ports.Dashboard, _ = strconv.Atoi(at.Port())
	if _, err := resetLink(c, file); err == nil {
		t.Error("no key, and still a link")
	}
	if err := os.WriteFile(file, []byte("the key\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if link, err := resetLink(c, file); err != nil || link != dashboardURL(c)+"#reset-abc" {
		t.Error(link, err)
	}
	status = http.StatusConflict // no password yet
	if link, err := resetLink(c, file); err != nil || link != dashboardURL(c) {
		t.Error(link, err)
	}
	status = http.StatusUnauthorized
	if link, err := resetLink(c, file); err == nil || strings.Contains(link, "abc") {
		t.Error(link, err)
	}
}

// Uninstalling takes the borderless helper out of games' folders, and nothing else.
func TestRemoveHelpers(t *testing.T) {
	t.Setenv("APPDATA", t.TempDir())
	t.Setenv("YMD_HOME", t.TempDir())
	games, helper := t.TempDir(), []byte("MZ ... YourOverlayBorderlessHelper 1 ...")
	put := func(folder, name string, contents []byte) string {
		path := filepath.Join(games, folder, name)
		if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(path, contents, 0o644); err != nil {
			t.Fatal(err)
		}
		return path
	}
	ours, waiting, mod, other := put("a", "d3d9.dll", helper), put("b", "D3D8.dll", helper), put("c", "d3d9.dll", []byte("somebody's mod")), put("d", "save.dat", helper)
	flat, ini, theirs := put("f", "ddraw.dll", helper), put("f", "ddraw.ini", []byte("; Put here by Your Overlay. x")), put("g", "ddraw.ini", []byte("; my own"))
	flat2 := put("g", "ddraw.dll", helper)
	unlisted, game := put("e", "d3d9.dll", helper), put("a", "game.exe", []byte("game"))
	settings := filepath.Join(roamingAppData(), "Your Media Dashboard Overlay", "config.json")
	if err := os.MkdirAll(filepath.Dir(settings), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := writeJSON(settings, map[string]any{"borderlessHelpers": map[string]any{"a.exe": ours, "c.exe": mod, "d.exe": other, "f.exe": flat, "g.exe": flat2, "x.exe": 5, "y.exe": "d3d9.dll", "z.exe": filepath.Join(games, "gone", "d3d9.dll")}, "borderlessLeaving": []string{waiting}}); err != nil {
		t.Fatal(err)
	}
	if left := removeHelpers(); len(left) != 0 {
		t.Fatal(left)
	}
	for _, path := range []string{ours, waiting, flat, ini, flat2} {
		if _, err := os.Stat(path); !os.IsNotExist(err) {
			t.Error("still there:", path)
		}
	}
	for _, path := range []string{mod, other, unlisted, game, theirs} {
		if _, err := os.Stat(path); err != nil {
			t.Error("should have stayed:", path)
		}
	}
	if err := os.WriteFile(settings, []byte("not JSON"), 0o644); err != nil {
		t.Fatal(err)
	}
	if left := removeHelpers(); len(left) != 0 {
		t.Fatal(left)
	}
}
