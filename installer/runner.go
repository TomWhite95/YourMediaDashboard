package main

import (
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"sync"
	"time"
)

type service struct {
	name string
	cmd  func() *exec.Cmd
	once bool // started once, not restarted when the person closes it, and switched on and off in Settings
}

func pythonExe(c Config) string {
	if c.Python != "" {
		return c.Python
	}
	return filepath.Join(appDir(), "python", "python"+exeSuffix)
}

func nodeExe() string {
	if exeSuffix == "" {
		return "node"
	}
	return filepath.Join(appDir(), "node", "node"+exeSuffix)
}

func services(c Config) []service {
	list := []service{{name: "dashboard", cmd: func() *exec.Cmd {
		dir := filepath.Join(appDir(), "dashboard")
		// -X utf8 because the private Python ignores environment settings, and names can be in any script.
		cmd := exec.Command(pythonExe(c), "-X", "utf8", "-u", "-B", filepath.Join(dir, "app.py"))
		cmd.Dir = dir
		cmd.Env = append(os.Environ(), "MEDIA_DATA="+dataDir(), "MEDIA_HOST=127.0.0.1", "MEDIA_PORT="+strconv.Itoa(c.Ports.Dashboard),
			"MEDIA_PEER_PORT="+strconv.Itoa(c.Ports.Friends), "MEDIA_OPEN_BROWSER=0", "MEDIA_MANAGER="+installedExe(),
			"MEDIA_PHONE_HELPER="+filepath.Join(appDir(), "phone", "Your Media Dashboard Phone Link"+exeSuffix))
		return cmd
	}}}
	if c.GameVault {
		list = append(list, service{name: "gamevault", cmd: func() *exec.Cmd {
			dir := filepath.Join(appDir(), "wishlist")
			cmd := exec.Command(nodeExe(), "--no-warnings", filepath.Join(dir, "server.mjs"))
			cmd.Dir = dir
			cmd.Env = append(os.Environ(), "GAMEVAULT_DATA="+filepath.Join(homeDir(), "wishlist"), "GAMEVAULT_PORT="+strconv.Itoa(c.Ports.GameVault),
				"GAMEVAULT_PROFILE="+profileFile(), "GAMEVAULT_DASHBOARD_PORT="+strconv.Itoa(c.Ports.Dashboard), "GAMEVAULT_ICONS="+filepath.Join(appDir(), "dashboard", "static", "icons"))
			return cmd
		}})
	}
	if c.Overlay {
		list = append(list, service{name: "overlay", once: true, cmd: func() *exec.Cmd {
			exe := filepath.Join(appDir(), "overlay", "Your Overlay"+exeSuffix)
			cmd := exec.Command(exe, "--background")
			cmd.Dir = filepath.Dir(exe)
			cmd.Env = append(os.Environ(), "GSO_KEY_FILE="+filepath.Join(dataDir(), "overlay.key"))
			return cmd
		}})
	}
	return list
}

// logFile keeps the current log plus one older one, so logs never grow without limit.
func logFile(name string) (*os.File, error) {
	path := filepath.Join(logDir(), name+".log")
	if s, err := os.Stat(path); err == nil && s.Size() > 2<<20 {
		os.Remove(path + ".old")
		_ = os.Rename(path, path+".old")
	}
	return os.OpenFile(path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
}

// runServices starts everything and restarts what stops, until stopRunner asks it to end.
func runServices() error {
	c, ok := loadConfig()
	if !ok {
		return errors.New("not installed")
	}
	release, first := claimRunner()
	if !first {
		return nil // already running
	}
	defer release()
	if err := os.MkdirAll(logDir(), 0o755); err != nil {
		return err
	}
	stop, group := stopRequested(), newProcessGroup()
	defer group.close() // ends every child, also if this program is killed
	done := make(chan struct{})
	var wait sync.WaitGroup
	for _, s := range services(c) {
		wait.Add(1)
		if s.once {
			go func(s service) { defer wait.Done(); runSwitched(s, group, done) }(s)
			continue
		}
		go func(s service) {
			defer wait.Done()
			for pause := time.Second; ; {
				out, err := logFile(s.name)
				if err != nil {
					return
				}
				started := time.Now()
				fmt.Fprintf(out, "\n[%s] starting\n", started.Format("2006-01-02 15:04:05"))
				err = runChild(s, out, group, done)
				fmt.Fprintf(out, "[%s] stopped: %v\n", time.Now().Format("2006-01-02 15:04:05"), err)
				out.Close()
				if time.Since(started) > time.Minute {
					pause = time.Second
				}
				select {
				case <-done:
					return
				case <-time.After(pause):
				}
				if pause *= 2; pause > 30*time.Second {
					pause = 30 * time.Second
				}
			}
		}(s)
	}
	<-stop
	close(done)
	wait.Wait()
	return nil
}

// overlayWanted reads the switch on the dashboard's Settings page.
func overlayWanted() bool { return readMap(profileFile())["overlay_off"] != true }

// overlayRequest is a note left by "Your Overlay" in the Start menu, or by Start it now in Settings.
func overlayRequest() string { return filepath.Join(homeDir(), "start-overlay") }

func alive(ended <-chan struct{}) bool {
	select {
	case <-ended:
		return false
	default:
		return true
	}
}

// runSwitched runs Your Overlay while its switch is on. Closed by hand, it stays closed until someone starts it again.
func runSwitched(s service, group *processGroup, done <-chan struct{}) {
	var stop, ended chan struct{}
	on := false
	for {
		asked := os.Remove(overlayRequest()) == nil
		if want := overlayWanted(); want != on || asked && on && stop != nil && !alive(ended) {
			on = want
			if on {
				stop, ended = make(chan struct{}), make(chan struct{})
				go func(stop, ended chan struct{}) {
					defer close(ended)
					out, err := logFile(s.name)
					if err != nil {
						return
					}
					defer out.Close()
					fmt.Fprintf(out, "\n[%s] starting\n", time.Now().Format("2006-01-02 15:04:05"))
					err = runChild(s, out, group, stop)
					fmt.Fprintf(out, "[%s] stopped: %v\n", time.Now().Format("2006-01-02 15:04:05"), err)
				}(stop, ended)
			} else if stop != nil {
				closeOverlay(s, ended)
				close(stop)
				<-ended
				stop = nil
			}
		}
		select {
		case <-done:
			if stop != nil {
				close(stop)
				<-ended
			}
			return
		case <-time.After(1500 * time.Millisecond):
		}
	}
}

// closeOverlay asks the overlay to close by itself first, so a game it has paused is set going again.
func closeOverlay(s service, ended <-chan struct{}) {
	ask := s.cmd()
	ask.Args = append(ask.Args[:1], "--quit")
	hideWindow(ask)
	if ask.Start() == nil {
		go func() { _ = ask.Wait() }()
	}
	select {
	case <-ended:
	case <-time.After(6 * time.Second):
	}
}

func runChild(s service, out io.Writer, group *processGroup, done <-chan struct{}) error {
	cmd := s.cmd()
	cmd.Stdout, cmd.Stderr = out, out
	hideWindow(cmd)
	if err := cmd.Start(); err != nil {
		return err
	}
	group.add(cmd)
	ended := make(chan error, 1)
	go func() { ended <- cmd.Wait() }()
	select {
	case err := <-ended:
		return err
	case <-done:
		killTree(cmd)
		<-ended
		return nil
	}
}

func startRunner() error {
	cmd := exec.Command(installedExe(), "--run")
	cmd.Dir = homeDir()
	hideWindow(cmd)
	if err := cmd.Start(); err != nil {
		return err
	}
	return cmd.Process.Release()
}

// stopRunner asks the background runner to end and waits until it has let go of its files.
func stopRunner() bool {
	signalStop()
	return waitFor(15*time.Second, func() bool {
		release, first := claimRunner()
		if first {
			release()
		}
		return first
	})
}
