// Your Media Dashboard: setup wizard, control panel, background runner and uninstaller in one program.
//
//	YourMediaDashboardSetup.exe        the wizard (this program with the suite's files attached to its end)
//	Your Media Dashboard.exe            the control panel (the same program without the files, installed)
//	Your Media Dashboard.exe --run      keeps the servers running, without a window
//	Your Media Dashboard.exe --open     opens the dashboard, starting it first if needed
//	Your Media Dashboard.exe --update   looks for a newer version and installs it, keeping every choice
//	YourMediaDashboardSetup.exe --update   updates what is installed with the files attached to it
//	Your Media Dashboard.exe --uninstall
//
// Standard library only.
package main

import (
	"archive/zip"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const appName = "Your Media Dashboard"

var version = "dev" // set by the build

type Ports struct {
	Dashboard int `json:"dashboard"`
	Friends   int `json:"friends"`
	GameVault int `json:"gamevault"`
}

// Config is what the program itself needs. Everything about the person lives in data/profile.json.
type Config struct {
	Version   string `json:"version"`
	Ports     Ports  `json:"ports"`
	GameVault bool   `json:"gamevault"`
	Overlay   bool   `json:"overlay"`
	Python    string `json:"python"` // empty = the private copy in the program folder
}

var defaultPorts = Ports{8790, 8791, 8792}

func appDir() string {
	if v := os.Getenv("YMD_APP"); v != "" {
		return v
	}
	return filepath.Join(localAppData(), "Programs", appName)
}
func homeDir() string {
	if v := os.Getenv("YMD_HOME"); v != "" {
		return v
	}
	return filepath.Join(localAppData(), appName)
}
func dataDir() string      { return filepath.Join(homeDir(), "data") }
func logDir() string       { return filepath.Join(homeDir(), "logs") }
func configFile() string   { return filepath.Join(homeDir(), "config.json") }
func profileFile() string  { return filepath.Join(dataDir(), "profile.json") }
func installedExe() string { return filepath.Join(appDir(), appName+exeSuffix) }
func dashboardURL(c Config) string {
	return "http://127.0.0.1:" + strconv.Itoa(c.Ports.Dashboard) + "/"
}

func loadConfig() (Config, bool) {
	c := Config{Ports: defaultPorts}
	raw, err := os.ReadFile(configFile())
	if err != nil || json.Unmarshal(raw, &c) != nil {
		return Config{Ports: defaultPorts}, false
	}
	_, err = os.Stat(filepath.Join(appDir(), "dashboard", "app.py"))
	return c, err == nil
}

func writeJSON(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", " ")
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	if err := os.WriteFile(path+".tmp", raw, 0o644); err != nil {
		return err
	}
	return os.Rename(path+".tmp", path)
}

func readMap(path string) map[string]any {
	out := map[string]any{}
	if raw, err := os.ReadFile(path); err == nil {
		_ = json.Unmarshal(raw, &out)
	}
	return out
}

// ---------------------------------------------------------------- attached files

const trailerMagic = "MSUITE01"

// payload opens the archive attached to this program: [program][zip][zip length, 8 bytes][magic].
func payload() (*zip.Reader, int64, func(), error) {
	path, err := os.Executable()
	if err != nil {
		return nil, 0, nil, err
	}
	f, err := os.Open(path)
	if err != nil {
		return nil, 0, nil, err
	}
	fail := func(e error) (*zip.Reader, int64, func(), error) { f.Close(); return nil, 0, nil, e }
	size, err := f.Seek(0, io.SeekEnd)
	if err != nil || size < 16 {
		return fail(errors.New("no attached files"))
	}
	tail := make([]byte, 16)
	if _, err := f.ReadAt(tail, size-16); err != nil {
		return fail(err)
	}
	length := int64(binary.LittleEndian.Uint64(tail[:8]))
	if string(tail[8:]) != trailerMagic || length <= 0 || length > size-16 {
		return fail(errors.New("no attached files"))
	}
	start := size - 16 - length
	z, err := zip.NewReader(io.NewSectionReader(f, start, length), length)
	if err != nil {
		return fail(fmt.Errorf("this installer is damaged, download it again (%w)", err))
	}
	return z, start, func() { f.Close() }, nil
}

func portFree(port int) bool {
	l, err := net.Listen("tcp", net.JoinHostPort("127.0.0.1", strconv.Itoa(port)))
	if err != nil {
		return false
	}
	l.Close()
	return true
}

var quick = &http.Client{Timeout: 2 * time.Second, Transport: &http.Transport{Proxy: nil, DisableKeepAlives: true}}

// answers reports whether OUR server is on that port, not just any program.
func answers(port int, path, app string) bool {
	r, err := quick.Get("http://127.0.0.1:" + strconv.Itoa(port) + path)
	if err != nil {
		return false
	}
	defer r.Body.Close()
	var body struct{ App string }
	return json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&body) == nil && body.App == app
}
func dashboardUp(c Config) bool {
	return answers(c.Ports.Dashboard, "/api/status", "your-media-dashboard")
}
func gamevaultUp(c Config) bool { return answers(c.Ports.GameVault, "/api/health", "gamevault") }

func waitFor(limit time.Duration, ok func() bool) bool {
	for end := time.Now().Add(limit); time.Now().Before(end); time.Sleep(200 * time.Millisecond) {
		if ok() {
			return true
		}
	}
	return ok()
}

// wake makes sure the background part is running, whatever happened to it.
func wake() (Config, error) {
	c, ok := loadConfig()
	if !ok {
		return c, errors.New("Your Media Dashboard is not installed yet. Run the installer first.")
	}
	if !dashboardUp(c) {
		if err := startRunner(); err != nil {
			return c, err
		}
		if !waitFor(25*time.Second, func() bool { return dashboardUp(c) }) {
			return c, errors.New("The dashboard did not start. The log is in " + logDir())
		}
	}
	return c, nil
}

func startOverlay() error {
	c, err := wake()
	if err != nil {
		return err
	}
	if !c.Overlay {
		return errors.New("Your Overlay is not installed. Run YourMediaDashboardSetup.exe again and choose Yes on its page.")
	}
	profile := readMap(profileFile())
	if profile["overlay_off"] == true {
		delete(profile, "overlay_off")
		if err := writeJSON(profileFile(), profile); err != nil {
			return err
		}
	}
	return os.WriteFile(overlayRequest(), nil, 0o644) // the background part sees this and starts it
}

func openWishlist() error {
	c, err := wake()
	if err != nil {
		return err
	}
	if !waitFor(15*time.Second, func() bool { return gamevaultUp(c) }) {
		return errors.New("Your Wishlist did not start. The log is in " + logDir())
	}
	return openExternal("http://127.0.0.1:" + strconv.Itoa(c.Ports.GameVault) + "/")
}

func openDashboard() error {
	c, err := wake()
	if err != nil {
		return err
	}
	return openExternal(dashboardURL(c))
}

func main() {
	mode := ""
	if len(os.Args) > 1 {
		mode = strings.TrimLeft(os.Args[1], "-/")
	}
	var err error
	switch mode {
	case "run":
		err = runServices()
	case "open":
		if err = openDashboard(); err != nil {
			messageBox(err.Error())
		}
	case "overlay":
		if err = startOverlay(); err != nil {
			messageBox(err.Error())
		}
	case "wishlist":
		if err = openWishlist(); err != nil {
			messageBox(err.Error())
		}
	case "stop":
		stopRunner()
	case "version":
		fmt.Println(version)
	case "", "uninstall", "update":
		if err = serveUI(mode); err != nil {
			messageBox(err.Error())
		}
	default:
		err = errors.New("unknown option " + os.Args[1])
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
