package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
)

// Updating: ask GitHub for the newest release, fetch its installer, check it against the fingerprint GitHub gives, and let that
// installer update what is here with the choices made before. Nothing about the person or this PC is sent.

const (
	projectRepo  = "TomWhite95/YourMediaDashboard"
	setupName    = "YourMediaDashboardSetup.exe"
	maxSetupSize = 800 << 20
	updateFolder = "your-media-dashboard-update-"
)

// testSite stands in for GitHub in automated tests. Only an address on this PC is accepted.
func testSite() string {
	if v := os.Getenv("YMD_UPDATE_TEST"); regexp.MustCompile(`^http://127\.0\.0\.1:\d{2,5}$`).MatchString(v) {
		return v
	}
	return ""
}

type release struct {
	Version string
	Ready   bool // its installer is there. GitHub builds it in the first minutes after publishing
	SHA256  string
	Size    int64
}

// compare tells whether version a is newer (1), the same (0) or older (-1) than b.
func compare(a, b string) int {
	numbers := func(v string) (out [3]int) {
		for i, part := range strings.SplitN(strings.TrimPrefix(strings.TrimSpace(v), "v"), ".", 3) {
			out[i], _ = strconv.Atoi(regexp.MustCompile(`^\d*`).FindString(part))
		}
		return
	}
	x, y := numbers(a), numbers(b)
	for i := range x {
		if x[i] != y[i] {
			if x[i] > y[i] {
				return 1
			}
			return -1
		}
	}
	return 0
}

var releaseHosts = regexp.MustCompile(`^(?:api\.github\.com|github\.com|[a-z0-9-]+\.githubusercontent\.com)$`)

func releaseClient(limit time.Duration) *http.Client {
	return &http.Client{Timeout: limit, CheckRedirect: func(r *http.Request, via []*http.Request) error {
		if len(via) > 5 || testSite() == "" && (r.URL.Scheme != "https" || !releaseHosts.MatchString(r.URL.Hostname())) {
			return errors.New("GitHub pointed to another website, so nothing was downloaded")
		}
		return nil
	}}
}

func newestRelease() (release, error) {
	site := "https://api.github.com"
	if t := testSite(); t != "" {
		site = t
	}
	r, _ := http.NewRequest("GET", site+"/repos/"+projectRepo+"/releases/latest", nil)
	r.Header.Set("User-Agent", "YourMediaDashboard")
	r.Header.Set("Accept", "application/vnd.github+json")
	reply, err := releaseClient(25 * time.Second).Do(r)
	if err != nil {
		return release{}, errors.New("Could not reach GitHub. Check your internet connection and try again.")
	}
	defer reply.Body.Close()
	if reply.StatusCode != 200 {
		return release{}, fmt.Errorf("GitHub can’t answer right now (%d). Try again in an hour.", reply.StatusCode)
	}
	var body struct {
		Tag    string `json:"tag_name"`
		Assets []struct {
			Name, State, Digest string
			Size                int64
		}
	}
	if json.NewDecoder(io.LimitReader(reply.Body, 4<<20)).Decode(&body) != nil || !regexp.MustCompile(`^v\d+\.\d+\.\d+$`).MatchString(body.Tag) {
		return release{}, errors.New("GitHub gave an answer this version doesn’t understand. Download the installer yourself this time.")
	}
	out := release{Version: body.Tag[1:]}
	for _, a := range body.Assets {
		if sum := strings.TrimPrefix(a.Digest, "sha256:"); a.Name == setupName && a.State == "uploaded" && len(sum) == 64 && a.Size > 0 && a.Size <= maxSetupSize {
			out.Ready, out.SHA256, out.Size = true, strings.ToLower(sum), a.Size
		}
	}
	return out, nil
}

// fetchSetup downloads the installer of a release and returns where it is, only after its fingerprint has been checked.
func fetchSetup(what release, report progress) (string, error) {
	site := "https://github.com"
	if t := testSite(); t != "" {
		site = t
	}
	reply, err := releaseClient(60 * time.Minute).Get(site + "/" + projectRepo + "/releases/download/" + url.PathEscape("v"+what.Version) + "/" + setupName)
	if err != nil {
		return "", errors.New("The download didn’t start. Check your internet connection and try again.")
	}
	defer reply.Body.Close()
	if reply.StatusCode != 200 {
		return "", fmt.Errorf("GitHub did not hand over the installer (%d). Try again later.", reply.StatusCode)
	}
	folder, err := os.MkdirTemp("", updateFolder)
	if err != nil {
		return "", err
	}
	path := filepath.Join(folder, setupName)
	fail := func(e error) (string, error) { _ = os.RemoveAll(folder); return "", e }
	out, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o755)
	if err != nil {
		return fail(err)
	}
	sum, chunk, got := sha256.New(), make([]byte, 256<<10), int64(0)
	for {
		n, readErr := reply.Body.Read(chunk)
		if got += int64(n); got > what.Size {
			out.Close()
			return fail(errors.New("The download is not what GitHub said it would be. Nothing was changed."))
		}
		if _, err := out.Write(chunk[:n]); err != nil {
			out.Close()
			return fail(errors.New("The download could not be saved. Is there enough space on your disk?"))
		}
		sum.Write(chunk[:n])
		report(fmt.Sprintf("Downloading version %s: %d of %d MB", what.Version, got>>20, what.Size>>20), .02+.93*float64(got)/float64(what.Size))
		if readErr == io.EOF {
			break
		}
		if readErr != nil {
			out.Close()
			return fail(errors.New("The download stopped halfway. Check your internet connection and try again. Nothing was changed."))
		}
	}
	if err := out.Close(); err != nil {
		return fail(err)
	}
	if got != what.Size || hex.EncodeToString(sum.Sum(nil)) != what.SHA256 {
		return fail(errors.New("The download doesn’t match its fingerprint, so it was thrown away. Nothing was changed. Try again."))
	}
	return path, nil
}

// updateOnline fetches the newest version and hands over to it. The new installer opens a window of its own.
func updateOnline(report progress) error {
	c, installed := loadConfig()
	if !installed {
		return errors.New("Your Media Dashboard is not installed yet. Run the installer first.")
	}
	report("Looking for the newest version", .01)
	what, err := newestRelease()
	if err != nil {
		return err
	}
	if compare(what.Version, c.Version) <= 0 {
		return errors.New("You already have the newest version, " + c.Version + ".")
	}
	if !what.Ready {
		return errors.New("Version " + what.Version + " has just come out and is still being built. Try again in a few minutes.")
	}
	path, err := fetchSetup(what, report)
	if err != nil {
		return err
	}
	report("Starting the update", .98)
	next := exec.Command(path, "--update")
	if os.Getenv("YMD_TEST") != "" {
		next.Stdout, next.Stderr = os.Stdout, os.Stderr
	}
	if err := next.Start(); err != nil {
		return errors.New("Windows would not start the new installer. Download it from the project’s page and run it yourself.")
	}
	return nil
}

// quickUpdate installs the attached files over what is here. Every choice, shortcut and setting stays the way it is.
func quickUpdate(report progress) error {
	ch, err := currentChoices()
	if err != nil {
		return err
	}
	return install(ch, true, report)
}

// currentChoices is what someone would have to answer in the wizard to get what they have now.
func currentChoices() (Choices, error) {
	c, installed := loadConfig()
	if !installed {
		return Choices{}, errors.New("Your Media Dashboard is not installed yet.")
	}
	var ch Choices
	if raw, err := os.ReadFile(profileFile()); err == nil {
		_ = json.Unmarshal(raw, &ch)
	}
	features, _ := readMap(profileFile())["features"].(map[string]any)
	ch.Avatar, ch.Keys, ch.Currency, ch.Ports, ch.Overlay, ch.GameVault, ch.Autostart = "", Keys{}, "", c.Ports, c.Overlay, c.GameVault, autostartOn()
	ch.Friends, ch.Achievements = features["friends"] == true, features["achievements"] == true
	if strings.TrimSpace(ch.Name) == "" {
		ch.Name = "My"
	}
	if len(ch.Libraries) == 0 {
		ch.Libraries = []string{"games", "books", "movies", "shows"}
	}
	ch.Guide = Guide{guideTypes[0], guideVoices[0]} // only so that the check passes: a quick update saves none of this
	var made []string
	if raw, err := os.ReadFile(filepath.Join(homeDir(), "shortcuts.json")); err == nil && json.Unmarshal(raw, &made) == nil {
		for _, p := range made {
			if _, err := os.Stat(p); err == nil && filepath.Dir(p) == filepath.Clean(desktopDir()) {
				ch.Shortcut = true
			}
		}
	}
	z, _, closePayload, err := payload()
	if err != nil {
		return ch, err
	}
	defer closePayload()
	has := map[string]bool{}
	for _, f := range z.File {
		has[strings.SplitN(f.Name, "/", 2)[0]] = true
	}
	if ch.Overlay && !has["overlay"] || ch.GameVault && !has["wishlist"] {
		return ch, errors.New("This installer was made without a part that you have installed. Use the full installer.")
	}
	return ch, nil
}
