package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"time"
	"unicode"
)

// Choices is what the wizard sends.
type Choices struct {
	Name         string   `json:"name"`
	Gamertag     string   `json:"gamertag"`
	Avatar       string   `json:"avatar"` // data: URL or empty
	Libraries    []string `json:"libraries"`
	Achievements bool     `json:"achievements"`
	Friends      bool     `json:"friends"`
	FriendURL    string   `json:"friend_url"`
	OpenPort     bool     `json:"open_port"`
	Overlay      bool     `json:"overlay"`
	GameVault    bool     `json:"gamevault"`
	Currency     string   `json:"currency"` // for Your Wishlist; empty leaves it to the wishlist to ask
	Guide        Guide    `json:"guide"`
	Ports        Ports    `json:"ports"`
	Autostart    bool     `json:"autostart"`
	Shortcut     bool     `json:"shortcut"`
	Keys         Keys     `json:"keys"`
}

// Keys are the free API keys someone can add during setup. All are optional; empty ones leave a saved key alone.
type Keys struct {
	SteamGridDB string `json:"steamgriddb"`
	TMDB        string `json:"tmdb"`
	SteamIndex  string `json:"steamindex"`
}

var currencyCode = regexp.MustCompile(`^[A-Z]{3}$`)
var plainKey = regexp.MustCompile(`^[A-Za-z0-9_.\-]{16,900}$`)

// Guide is the kind of guide the guide builder makes, and its voice. The names match dashboard/guides.py.
type Guide struct {
	Type  string `json:"type"`
	Voice string `json:"voice"`
}

var (
	guideTypes  = []string{"creators-vision", "main-story", "curated", "completionist", "sandbox"}
	guideVoices = []string{"creators-vision", "neutral", "epic", "game-by-game"}
)

// Manifest travels inside the installer.
type Manifest struct {
	Version string `json:"version"`
	Python  struct {
		URL    string `json:"url"`
		SHA256 string `json:"sha256"`
	} `json:"python"`
}

type progress func(step string, fraction float64)

func (ch *Choices) check() error {
	ch.Name = strings.Join(strings.Fields(ch.Name), " ")
	if ch.Name == "" || len([]rune(ch.Name)) > 40 {
		return errors.New("Enter your name (up to 40 characters).")
	}
	if len(ch.Libraries) == 0 {
		return errors.New("Choose at least one thing to keep track of.")
	}
	if !slices.Contains(guideTypes, ch.Guide.Type) || !slices.Contains(guideVoices, ch.Guide.Voice) {
		return errors.New("Choose a guide style.")
	}
	for name, key := range map[string]*string{"SteamGridDB": &ch.Keys.SteamGridDB, "TMDB": &ch.Keys.TMDB, "Steam Index": &ch.Keys.SteamIndex} {
		*key = strings.TrimSpace(*key)
		if *key != "" && (!plainKey.MatchString(*key) || name == "Steam Index" && !strings.HasPrefix(*key, "sidx_")) {
			return errors.New("That " + name + " key doesn’t look right. Copy it again, or leave it empty.")
		}
	}
	if ch.Currency != "" && !currencyCode.MatchString(ch.Currency) {
		return errors.New("Choose a currency from the list.")
	}
	seen := map[int]bool{}
	for _, p := range []int{ch.Ports.Dashboard, ch.Ports.Friends, ch.Ports.GameVault} {
		if p < 1024 || p > 65535 {
			return errors.New("Ports must be between 1024 and 65535.")
		}
		if seen[p] {
			return errors.New("Each port must be different.")
		}
		seen[p] = true
	}
	return nil
}

func safeJoin(root, name string) (string, error) {
	path := filepath.Join(root, filepath.FromSlash(name))
	if rel, err := filepath.Rel(root, path); err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(filepath.Separator)) {
		return "", errors.New("unsafe path in archive: " + name)
	}
	return path, nil
}

// unpack extracts one top-level folder next to the old one, then swaps them, so a failed copy never leaves half a program.
func unpack(z *zip.Reader, folder string, report func(float64)) error {
	target := filepath.Join(appDir(), folder)
	fresh, prefix := target+".new", folder+"/"
	if err := os.RemoveAll(fresh); err != nil {
		return err
	}
	var total, done uint64
	for _, f := range z.File {
		if strings.HasPrefix(f.Name, prefix) {
			total += f.UncompressedSize64
		}
	}
	if total == 0 {
		return errors.New("this installer does not contain " + folder)
	}
	for _, f := range z.File {
		if !strings.HasPrefix(f.Name, prefix) || strings.HasSuffix(f.Name, "/") {
			continue
		}
		path, err := safeJoin(fresh, strings.TrimPrefix(f.Name, prefix))
		if err != nil {
			return err
		}
		if err := extract(f, path); err != nil {
			return err
		}
		done += f.UncompressedSize64
		report(float64(done) / float64(total))
	}
	return swap(fresh, target)
}

func extract(f *zip.File, path string) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	in, err := f.Open()
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.Create(path)
	if err != nil {
		return err
	}
	if _, err = io.Copy(out, in); err != nil {
		out.Close()
		return err
	}
	return out.Close()
}

func swap(fresh, target string) error {
	var err error
	// Virus scanners briefly hold new files open, so give them a moment.
	for i := 0; i < 25; i++ {
		if err = os.RemoveAll(target); err == nil {
			if err = os.Rename(fresh, target); err == nil {
				return nil
			}
		}
		time.Sleep(200 * time.Millisecond)
	}
	return fmt.Errorf("could not replace %s. Close anything that uses it and try again (%w)", target, err)
}

// ensurePython uses the attached copy, else downloads the official one and checks its fingerprint, else falls back to an installed Python.
func ensurePython(z *zip.Reader, m Manifest, report func(string, float64)) (string, error) {
	for _, f := range z.File {
		if strings.HasPrefix(f.Name, "python/") {
			return "", unpack(z, "python", func(v float64) { report("Adding Python", v) })
		}
	}
	private := filepath.Join(appDir(), "python", "python"+exeSuffix)
	if mark, err := os.ReadFile(filepath.Join(appDir(), "python", "your-media-dashboard.txt")); err == nil && string(mark) == m.Python.SHA256 && pythonWorks(private) {
		return "", nil
	}
	err := downloadPython(m, func(v float64) { report("Downloading Python from python.org", v) })
	if err == nil && pythonWorks(private) {
		return "", nil
	}
	if found := findPython(); found != "" {
		return found, nil
	}
	if err == nil {
		err = errors.New("Python was downloaded but does not start on this PC")
	}
	return "", fmt.Errorf("Python is needed and could not be set up. Check your internet connection and try again (%w)", err)
}

func downloadPython(m Manifest, report func(float64)) error {
	if exeSuffix == "" || m.Python.URL == "" {
		return errors.New("no download for this system")
	}
	client := &http.Client{Timeout: 10 * time.Minute}
	r, err := client.Get(m.Python.URL)
	if err != nil {
		return err
	}
	defer r.Body.Close()
	if r.StatusCode != 200 {
		return fmt.Errorf("python.org answered %d", r.StatusCode)
	}
	var buffer bytes.Buffer
	chunk := make([]byte, 64<<10)
	for {
		n, err := r.Body.Read(chunk)
		buffer.Write(chunk[:n])
		if r.ContentLength > 0 {
			report(float64(buffer.Len()) / float64(r.ContentLength))
		}
		if err == io.EOF {
			break
		}
		if err != nil {
			return err
		}
		if buffer.Len() > 80<<20 {
			return errors.New("unexpected download size")
		}
	}
	sum := sha256.Sum256(buffer.Bytes())
	if hex.EncodeToString(sum[:]) != m.Python.SHA256 {
		return errors.New("the download does not match its published fingerprint")
	}
	z, err := zip.NewReader(bytes.NewReader(buffer.Bytes()), int64(buffer.Len()))
	if err != nil {
		return err
	}
	target := filepath.Join(appDir(), "python")
	fresh := target + ".new"
	_ = os.RemoveAll(fresh)
	for _, f := range z.File {
		path, err := safeJoin(fresh, f.Name)
		if err != nil {
			return err
		}
		if strings.HasSuffix(f.Name, "/") {
			continue
		}
		if err := extract(f, path); err != nil {
			return err
		}
	}
	if err := os.WriteFile(filepath.Join(fresh, "your-media-dashboard.txt"), []byte(m.Python.SHA256), 0o644); err != nil {
		return err
	}
	return swap(fresh, target)
}

func pythonWorks(path string) bool {
	cmd := exec.Command(path, "-c", "import sys,sqlite3,ssl;sys.exit(sys.version_info<(3,10))")
	hideWindow(cmd)
	return cmd.Run() == nil
}

func findPython() string {
	for _, try := range [][]string{{"py", "-3"}, {"python"}, {"python3"}} {
		path, err := exec.LookPath(try[0])
		if err != nil {
			continue
		}
		cmd := exec.Command(path, append(try[1:], "-c", "import sys;print(sys.executable)")...)
		hideWindow(cmd)
		out, err := cmd.Output()
		if found := strings.TrimSpace(string(out)); err == nil && found != "" && pythonWorks(found) {
			return found
		}
	}
	return ""
}

var dataURL = regexp.MustCompile(`^data:image/(?:png|jpeg|webp);base64,`)

func saveAvatar(value string) (string, error) {
	head := dataURL.FindString(value)
	if head == "" || len(value) > 5<<20 {
		return "", errors.New("That picture could not be used. Choose a JPG, PNG or WebP under 3 MB.")
	}
	raw, err := base64.StdEncoding.DecodeString(value[len(head):])
	if err != nil {
		return "", errors.New("That picture could not be read.")
	}
	ext := ""
	switch {
	case bytes.HasPrefix(raw, []byte("\x89PNG\r\n\x1a\n")):
		ext = "png"
	case bytes.HasPrefix(raw, []byte("\xff\xd8\xff")):
		ext = "jpg"
	case len(raw) > 12 && string(raw[:4]) == "RIFF" && string(raw[8:12]) == "WEBP":
		ext = "webp"
	default:
		return "", errors.New("That file is not a picture.")
	}
	sum := sha256.Sum256(raw)
	name := "avatar-" + hex.EncodeToString(sum[:])[:12] + "." + ext
	dir := filepath.Join(dataDir(), "profile")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return "", err
	}
	return name, os.WriteFile(filepath.Join(dir, name), raw, 0o644)
}

func owner(name string) string {
	if strings.HasSuffix(strings.ToLower(name), "s") {
		return name + "’"
	}
	return name + "’s"
}

// iconFor picks the letter icon the dashboard will use too. If the dashboard has drawn one in the person's own colours, it's that one.
func iconFor(name string) string {
	letter := "star"
	for _, r := range strings.ToUpper(foldAccents(name)) {
		if r >= 'A' && r <= 'Z' || r >= '0' && r <= '9' {
			letter = string(r)
			break
		}
		if unicode.IsLetter(r) || unicode.IsDigit(r) {
			break
		}
	}
	if own, _ := filepath.Glob(filepath.Join(dataDir(), "profile", "icon-"+letter+"-*.ico")); len(own) == 1 {
		return own[0]
	}
	return filepath.Join(appDir(), "dashboard", "static", "icons", letter+".ico")
}

func fileName(s string) string {
	return strings.TrimSpace(strings.Map(func(r rune) rune {
		if strings.ContainsRune(`<>:"/\|?*`, r) || r < 32 {
			return -1
		}
		return r
	}, s))
}

// install puts the attached files in place. quick: an update that keeps every choice, so the profile, keys and settings are not written.
func install(ch Choices, quick bool, report progress) error {
	if err := ch.check(); err != nil {
		return err
	}
	z, stub, closePayload, err := payload()
	if err != nil {
		return err
	}
	defer closePayload()
	var m Manifest
	if raw, err := z.Open("manifest.json"); err == nil {
		_ = json.NewDecoder(raw).Decode(&m)
		raw.Close()
	}
	report("Getting ready", 0.01)
	if err := stopEverything(); err != nil {
		return err
	}
	if err := stopOld(); err != nil {
		return err
	}
	needed := []int{ch.Ports.Dashboard}
	if ch.Friends {
		needed = append(needed, ch.Ports.Friends)
	}
	if ch.GameVault {
		needed = append(needed, ch.Ports.GameVault)
	}
	for _, p := range needed {
		if !waitFor(3*time.Second, func() bool { return portFree(p) }) {
			return fmt.Errorf("Port %d is already used by another program. Go back and choose another one.", p)
		}
	}
	part := func(from, to float64, label string) func(float64) {
		return func(v float64) { report(label, from+(to-from)*v) }
	}
	if err := unpack(z, "dashboard", part(.02, .12, "Copying your dashboard")); err != nil {
		return err
	}
	if slices.ContainsFunc(z.File, func(f *zip.File) bool { return strings.HasPrefix(f.Name, "phone/") }) {
		if err := unpack(z, "phone", part(.12, .16, "Adding the phone link")); err != nil {
			return err
		}
	} else {
		_ = os.RemoveAll(filepath.Join(appDir(), "phone")) // built without it
	}
	python, err := ensurePython(z, m, func(label string, v float64) { report(label, .16+.19*v) })
	if err != nil {
		return err
	}
	if ch.GameVault {
		if err := unpack(z, "wishlist", part(.35, .37, "Adding Your Wishlist")); err != nil {
			return err
		}
		if exeSuffix != "" {
			if err := unpack(z, "node", part(.37, .5, "Adding Your Wishlist")); err != nil {
				return err
			}
		}
	} else {
		_ = os.RemoveAll(filepath.Join(appDir(), "wishlist"))
		_ = os.RemoveAll(filepath.Join(appDir(), "node"))
	}
	if ch.Overlay {
		if err := unpack(z, "overlay", part(.5, .86, "Adding Your Overlay")); err != nil {
			return err
		}
		if !quick {
			if err := configureOverlay(ch); err != nil {
				return err
			}
		}
	} else {
		_ = removeHelpers()
		_ = os.RemoveAll(filepath.Join(appDir(), "overlay"))
	}
	if err := adoptOld(); err != nil {
		return err
	}
	if err := renameWishlist(); err != nil {
		return err
	}
	if !quick {
		report("Saving your choices", .88)
		if err := saveChoices(ch); err != nil {
			return err
		}
	}
	if err := copyStub(stub); err != nil {
		return err
	}
	c := Config{Version: m.Version, Ports: ch.Ports, GameVault: ch.GameVault, Overlay: ch.Overlay, Python: python}
	if err := writeJSON(configFile(), c); err != nil {
		return err
	}
	report("Adding shortcuts", .92)
	addShortcuts(ch)
	if !quick {
		setAutostart(ch.Autostart)
	}
	registerUninstall(m.Version)
	report("Starting your dashboard", .95)
	if err := startRunner(); err != nil {
		return err
	}
	if !waitFor(40*time.Second, func() bool { return dashboardUp(c) }) {
		return errors.New("Everything is installed, but the dashboard did not start. The log is in " + logDir())
	}
	if ch.GameVault && !waitFor(20*time.Second, func() bool { return gamevaultUp(c) }) {
		return errors.New("Your dashboard is running, but Your Wishlist did not start. The log is in " + logDir())
	}
	report("Done", 1)
	return nil
}

func saveChoices(ch Choices) error {
	profile := readMap(profileFile())
	if had, _ := profile["features"].(map[string]any); ch.Overlay && had["overlay"] != true {
		delete(profile, "overlay_off") // newly added, so it starts switched on
	}
	profile["name"], profile["gamertag"], profile["libraries"] = ch.Name, strings.TrimSpace(ch.Gamertag), ch.Libraries
	profile["features"] = map[string]bool{"achievements": ch.Achievements, "friends": ch.Friends, "overlay": ch.Overlay, "gamevault": ch.GameVault}
	profile["guide"] = ch.Guide
	profile["ports"] = map[string]int{"gamevault": ch.Ports.GameVault}
	if ch.Avatar != "" {
		name, err := saveAvatar(ch.Avatar)
		if err != nil {
			return err
		}
		profile["avatar"] = name
	}
	if err := writeJSON(profileFile(), profile); err != nil {
		return err
	}
	if err := saveKeys(ch); err != nil {
		return err
	}
	links := filepath.Join(dataDir(), "friends", "friends.json")
	if _, err := os.Stat(links); ch.Friends && os.IsNotExist(err) && (ch.FriendURL != "" || ch.OpenPort) {
		return writeJSON(links, map[string]any{"url": strings.TrimRight(strings.TrimSpace(ch.FriendURL), "/"), "open_port": ch.OpenPort, "friends": []any{}})
	}
	return nil
}

// saveKeys puts new keys where the dashboard and the wishlist look for them.
func saveKeys(ch Choices) error {
	if ch.Keys.SteamGridDB != "" || ch.Keys.TMDB != "" {
		path := filepath.Join(dataDir(), "art-config.json")
		keys := readMap(path)
		if ch.Keys.SteamGridDB != "" {
			keys["steamgriddb_key"] = ch.Keys.SteamGridDB
		}
		if ch.Keys.TMDB != "" {
			keys["tmdb_key"] = ch.Keys.TMDB
		}
		if err := writeJSON(path, keys); err != nil {
			return err
		}
	}
	if ch.GameVault && (ch.Keys.SteamIndex != "" || ch.Currency != "") {
		// Your Wishlist takes this in when it starts: it stores the key encrypted and deletes the file.
		return writeJSON(filepath.Join(homeDir(), "wishlist", "new-key.json"), map[string]string{"steam_index": ch.Keys.SteamIndex, "currency": ch.Currency})
	}
	return nil
}

func configureOverlay(ch Choices) error {
	path := filepath.Join(roamingAppData(), "Your Media Dashboard Overlay", "config.json")
	settings := readMap(path)
	settings["url"], settings["friendEnabled"] = dashboardURL(Config{Ports: ch.Ports}), ch.Friends
	return writeJSON(path, settings)
}

// copyStub installs this program without the attached files.
func copyStub(length int64) error {
	self, err := os.Executable()
	if err != nil {
		return err
	}
	in, err := os.Open(self)
	if err != nil {
		return err
	}
	defer in.Close()
	fresh := installedExe() + ".new"
	out, err := os.OpenFile(fresh, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, 0o755)
	if err != nil {
		return err
	}
	if _, err = io.Copy(out, io.LimitReader(in, length)); err != nil {
		out.Close()
		return err
	}
	if err := out.Close(); err != nil {
		return err
	}
	// A control panel window may still be open. Windows lets a running program be renamed, not replaced.
	moveAside(installedExe())
	return os.Rename(fresh, installedExe())
}

// moveAside gets a program file out of the way even while it is running, by moving it to the temporary folder.
func moveAside(path string) {
	if os.Remove(path) != nil {
		_ = os.Rename(path, filepath.Join(os.TempDir(), fmt.Sprintf("your-media-dashboard-old-%d%s", time.Now().UnixNano(), exeSuffix)))
	}
}

// cleanTemp deletes program files that earlier updates moved aside and that nothing uses any more.
func cleanTemp() {
	old, _ := filepath.Glob(filepath.Join(os.TempDir(), "your-media-dashboard-old-*"+exeSuffix))
	for _, path := range old {
		_ = os.Remove(path)
	}
	self, _ := os.Executable()
	folders, _ := filepath.Glob(filepath.Join(os.TempDir(), updateFolder+"*"))
	for _, folder := range folders {
		if !strings.HasPrefix(self, folder+string(filepath.Separator)) {
			_ = os.RemoveAll(folder)
		}
	}
}

func addShortcuts(ch Choices) {
	removeShortcuts()
	icon, made := iconFor(ch.Name), []string{}
	folder := filepath.Join(programsDir(), appName)
	_ = os.MkdirAll(folder, 0o755)
	add := func(dir, name, args, icon, description string) {
		path := filepath.Join(dir, name+shortcutSuffix)
		if createShortcut(path, installedExe(), args, icon, description) == nil {
			made = append(made, path)
		}
	}
	// Each of these starts whatever has been closed, so nothing can be lost by ending it in Task Manager.
	add(folder, appName, "--open", icon, "Open your dashboard, starting it if it was closed")
	if ch.Overlay {
		add(folder, "Your Overlay", "--overlay", filepath.Join(appDir(), "overlay", "Your Overlay"+exeSuffix), "Start Your Overlay")
	}
	if ch.GameVault {
		add(folder, "Your Wishlist", "--wishlist", icon, "Open Your Wishlist")
	}
	add(folder, "Reset my password", "--reset-password", installedExe(), "Forgot your dashboard password? Choose a new one. Everything stays")
	add(folder, "Update", "--update", installedExe(), "Look for a newer version and install it")
	add(folder, "Control panel", "", installedExe(), "Start, stop, back up or uninstall Your Media Dashboard")
	if ch.Shortcut {
		add(desktopDir(), fileName(owner(ch.Name)+" Dashboard"), "--open", icon, "Open your dashboard")
	}
	// Remembered so an update or uninstall removes exactly these, even after a name change.
	_ = writeJSON(filepath.Join(homeDir(), "shortcuts.json"), made)
}

func removeShortcuts() {
	var made []string
	path := filepath.Join(homeDir(), "shortcuts.json")
	if raw, err := os.ReadFile(path); err == nil && json.Unmarshal(raw, &made) == nil {
		for _, p := range made {
			if strings.HasSuffix(p, shortcutSuffix) {
				_ = os.Remove(p)
			}
		}
	}
	_ = os.Remove(path)
	_ = os.Remove(filepath.Join(programsDir(), appName)) // only if it is empty
}

// stopEverything ends every part of Your Media Dashboard, whoever started it. Only programs in its own folder are touched.
// The overlay is asked first, so a game it has paused is set going again.
func stopEverything() error {
	stopRunner()
	if overlay := filepath.Join(appDir(), "overlay"); len(runningInside(overlay)) > 0 {
		ask := exec.Command(filepath.Join(overlay, "Your Overlay"+exeSuffix), "--quit")
		hideWindow(ask)
		if ask.Start() == nil {
			go func() { _ = ask.Wait() }()
		}
		waitFor(6*time.Second, func() bool { return len(runningInside(overlay)) == 0 })
	}
	left := runningInside(appDir())
	waitFor(10*time.Second, func() bool {
		for pid := range left {
			endProcess(pid)
		}
		left = runningInside(appDir())
		return len(left) == 0
	})
	for _, name := range left {
		return fmt.Errorf("%s is still running and Windows won’t let it be closed from here. End it in Task Manager (or restart your PC), then try again. Nothing has been removed.", name)
	}
	return nil
}

// removeHelpers takes out the small file that Your Overlay may have put next to a game to start it borderless.
// Only where its settings say, only under those two names, and only if the file is its own. It returns what had to stay.
func removeHelpers() []string {
	settings := readMap(filepath.Join(roamingAppData(), "Your Media Dashboard Overlay", "config.json"))
	var paths, left []string
	if games, ok := settings["borderlessHelpers"].(map[string]any); ok {
		for _, path := range games {
			if text, ok := path.(string); ok {
				paths = append(paths, text)
			}
		}
	}
	if waiting, ok := settings["borderlessLeaving"].([]any); ok {
		for _, path := range waiting {
			if text, ok := path.(string); ok {
				paths = append(paths, text)
			}
		}
	}
	for _, path := range paths {
		name := strings.ToLower(filepath.Base(path))
		if info, err := os.Stat(path); !filepath.IsAbs(path) || name != "d3d9.dll" && name != "d3d8.dll" && name != "ddraw.dll" || err != nil || info.IsDir() || info.Size() > 900000 {
			continue
		}
		if contents, err := os.ReadFile(path); err != nil || !bytes.Contains(contents, []byte("YourOverlayBorderlessHelper")) {
			continue
		}
		if os.Remove(path) != nil {
			left = append(left, path)
		} else if ini := filepath.Join(filepath.Dir(path), "ddraw.ini"); name == "ddraw.dll" { // its settings go along
			if contents, err := os.ReadFile(ini); err == nil && bytes.HasPrefix(contents, []byte("; Put here by Your Overlay")) {
				_ = os.Remove(ini)
			}
		}
	}
	return left
}

func uninstall(deleteData bool, report progress) error {
	report("Closing everything", .15)
	if err := stopEverything(); err != nil {
		return err
	}
	report("Removing the programs", .5)
	// The programs go first. If that fails, the Start menu entries and this uninstaller are still there to try again.
	var err error
	clear := func() bool {
		entries, _ := os.ReadDir(appDir())
		err = nil
		for _, e := range entries {
			if path := filepath.Join(appDir(), e.Name()); path != installedExe() {
				if problem := os.RemoveAll(path); problem != nil {
					err = problem
				}
			}
		}
		return err == nil
	}
	if !waitFor(15*time.Second, clear) {
		return fmt.Errorf("Some files are still in use (%w). Close anything that uses them, or restart your PC, then uninstall again.", err)
	}
	// This window, or another control panel, may be running from the last file.
	moveAside(installedExe())
	_ = os.Remove(appDir())
	removeShortcuts()
	setAutostart(false)
	unregisterUninstall()
	report("Tidying up", .85)
	left := removeHelpers() // before its settings go
	_ = os.Remove(overlayRequest())
	_ = os.Remove(filepath.Join(dataDir(), "steam.json")) // these keys never stay behind, even when the collection does
	_ = os.Remove(filepath.Join(dataDir(), "retro.json"))
	if deleteData {
		_ = os.RemoveAll(filepath.Join(roamingAppData(), "Your Media Dashboard Overlay"))
		for _, name := range []string{"data", "wishlist", "gamevault", "logs", "config.json"} {
			if err := os.RemoveAll(filepath.Join(homeDir(), name)); err != nil {
				return err
			}
		}
		_ = os.Remove(homeDir()) // only goes if it is empty now
	}
	if len(left) > 0 {
		return fmt.Errorf("Your Media Dashboard is uninstalled. Windows didn’t let one thing go: the file that makes a game borderless. You can delete it yourself: %s", strings.Join(left, ", "))
	}
	return nil
}

// saveBackup puts one file in Downloads: the whole dashboard, and the wishlist in the form its own Settings can restore.
func saveBackup() (string, error) {
	c, ok := loadConfig()
	if !ok {
		return "", errors.New("There is nothing installed to back up.")
	}
	folder := downloadsDir()
	if err := os.MkdirAll(folder, 0o755); err != nil {
		return "", err
	}
	target := filepath.Join(folder, "Your Media Dashboard backup "+time.Now().Format("2006-01-02 1504")+".zip")
	arguments := []string{"-X", "utf8", "-B", filepath.Join(appDir(), "dashboard", "app.py"), "--backup", target}
	run := func(cmd *exec.Cmd) error {
		hideWindow(cmd)
		out, err := cmd.CombinedOutput()
		if err != nil {
			fmt.Fprintln(os.Stderr, string(out))
		}
		return err
	}
	if wishlist := filepath.Join(homeDir(), "wishlist"); c.GameVault {
		if _, err := os.Stat(filepath.Join(wishlist, "gamevault.sqlite3")); err == nil {
			part := filepath.Join(os.TempDir(), fmt.Sprintf("wishlist-%d.json", time.Now().UnixNano()))
			defer os.Remove(part)
			cmd := exec.Command(nodeExe(), "--no-warnings", filepath.Join(appDir(), "wishlist", "server.mjs"), "--backup", part)
			cmd.Env = append(os.Environ(), "GAMEVAULT_DATA="+wishlist)
			if run(cmd) != nil {
				return "", errors.New("Your Wishlist could not be backed up. Open it, and use Download data backup in its Settings.")
			}
			arguments = append(arguments, part)
		}
	}
	cmd := exec.Command(pythonExe(c), arguments...)
	cmd.Dir = filepath.Join(appDir(), "dashboard")
	cmd.Env = append(os.Environ(), "MEDIA_DATA="+dataDir())
	if run(cmd) != nil {
		return "", errors.New("The backup could not be saved. Check that your disk has room, or use Download full backup in your dashboard’s Settings.")
	}
	if _, err := os.Stat(target); err != nil {
		return "", errors.New("The backup could not be saved.")
	}
	return target, nil
}
