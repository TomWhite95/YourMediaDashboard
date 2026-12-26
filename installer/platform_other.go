//go:build !windows

// Development stand-ins, so the wizard and the background runner can be tried on Linux and macOS.
package main

import (
	"fmt"
	"net"
	"os"
	"os/exec"
	"path/filepath"
)

const (
	exeSuffix      = ""
	shortcutSuffix = ".lnk"
)

func localAppData() string   { return filepath.Join(os.Getenv("HOME"), ".local", "share") }
func roamingAppData() string { return homeDir() }
func desktopDir() string     { return filepath.Join(homeDir(), "fake-desktop") }
func programsDir() string    { return filepath.Join(homeDir(), "fake-start-menu") }
func createShortcut(path, target, args, icon, description string) error {
	_ = os.MkdirAll(filepath.Dir(path), 0o755)
	return os.WriteFile(path, []byte(target+" "+args+"\n"+icon+"\n"), 0o644)
}

func autostartFile() string { return filepath.Join(homeDir(), "fake-autostart") }
func setAutostart(on bool) {
	if on {
		_ = os.WriteFile(autostartFile(), nil, 0o644)
	} else {
		_ = os.Remove(autostartFile())
	}
}
func autostartOn() bool        { _, err := os.Stat(autostartFile()); return err == nil }
func registerUninstall(string) {}
func unregisterUninstall()     {}
func forgetOld()               {}

// Version 1.0 never ran here, so there is nothing to stop.
func instanceNameFor(app, kind, home string) string { return "" }
func signalEvent(string)                            {}
func claimMutex(string) (func(), bool)              { return func() {}, true }

var runnerSocket net.Listener

func socketPath() string { return filepath.Join(homeDir(), "runner.sock") }
func claimRunner() (func(), bool) {
	if c, err := net.Dial("unix", socketPath()); err == nil {
		c.Close()
		return nil, false
	}
	_ = os.MkdirAll(homeDir(), 0o755)
	_ = os.Remove(socketPath())
	l, err := net.Listen("unix", socketPath())
	if err != nil {
		return nil, false
	}
	runnerSocket = l
	return func() { l.Close() }, true
}
func stopRequested() <-chan struct{} {
	out := make(chan struct{})
	go func() {
		for {
			c, err := runnerSocket.Accept()
			if err != nil {
				return
			}
			b := make([]byte, 4)
			n, _ := c.Read(b)
			c.Close()
			if string(b[:n]) == "stop" {
				close(out)
				return
			}
		}
	}()
	return out
}
func signalStop() {
	if c, err := net.Dial("unix", socketPath()); err == nil {
		_, _ = c.Write([]byte("stop"))
		c.Close()
	}
}

type processGroup struct{}

func newProcessGroup() *processGroup   { return &processGroup{} }
func (g *processGroup) add(*exec.Cmd)  {}
func (g *processGroup) close()         {}
func killTree(cmd *exec.Cmd)           { _ = cmd.Process.Kill() }
func hideWindow(*exec.Cmd)             {}
func messageBox(text string)           { fmt.Fprintln(os.Stderr, text) }
func openExternal(target string) error { fmt.Println("open", target); return nil }
func openWindow(url string) <-chan struct{} {
	fmt.Println("window", url)
	return nil
}

func runningInside(string) map[uint32]string { return nil }
func endProcess(uint32)                      {}
func downloadsDir() string                   { return filepath.Join(homeDir(), "fake-downloads") }
func showFile(path string) error             { return openExternal(filepath.Dir(path)) }
