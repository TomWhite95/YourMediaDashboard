package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// Version 1.0 was called Media Suite. Installing this version moves that collection over and removes the old program.
const oldName = "Media Suite"

func oldHome() string {
	if v := os.Getenv("YMD_OLD_HOME"); v != "" {
		return v
	}
	return filepath.Join(localAppData(), oldName)
}
func oldApp() string {
	if v := os.Getenv("YMD_OLD_APP"); v != "" {
		return v
	}
	return filepath.Join(localAppData(), "Programs", oldName)
}

// renameWishlist: up to version 1.1 the wishlist was called GameVault, in the program folder and in the data folder.
func renameWishlist() error {
	_ = os.RemoveAll(filepath.Join(appDir(), "gamevault"))
	from, to := filepath.Join(homeDir(), "gamevault"), filepath.Join(homeDir(), "wishlist")
	if _, err := os.Stat(from); os.IsNotExist(err) {
		return nil
	}
	if _, err := os.Stat(to); err == nil {
		return nil // already moved
	}
	var err error
	if !waitFor(8*time.Second, func() bool { err = os.Rename(from, to); return err == nil }) {
		return fmt.Errorf("Your wishlist could not be moved to its new folder. It is safe in %s. Close anything that uses it and try again (%w).", from, err)
	}
	return nil
}

func oldConfig() (Config, bool) {
	c := Config{Ports: defaultPorts}
	raw, err := os.ReadFile(filepath.Join(oldHome(), "config.json"))
	if err != nil || json.Unmarshal(raw, &c) != nil {
		return Config{Ports: defaultPorts}, false
	}
	_, err = os.Stat(filepath.Join(oldHome(), "data", "media.sqlite3"))
	return c, err == nil
}

// hasOld is false when there is a collection here already: then the old one is left alone.
func hasOld() bool {
	_, old := oldConfig()
	_, err := os.Stat(filepath.Join(dataDir(), "media.sqlite3"))
	return old && err != nil
}

func stopOld() error {
	if !hasOld() {
		return nil
	}
	home := oldHome()
	signalEvent(instanceNameFor("MediaSuite", "stop", home))
	if !waitFor(15*time.Second, func() bool {
		release, free := claimMutex(instanceNameFor("MediaSuite", "runner", home))
		if free {
			release()
		}
		return free
	}) {
		return errors.New("The older Media Suite is still running and could not be stopped. Restart your PC and run this again.")
	}
	return nil
}

// adoptOld runs once everything new is in place, so a failed install leaves the old one as it was.
func adoptOld() error {
	if !hasOld() {
		return nil
	}
	if err := stopOld(); err != nil {
		return err
	}
	home := oldHome()
	var made []string
	if raw, err := os.ReadFile(filepath.Join(home, "shortcuts.json")); err == nil {
		_ = json.Unmarshal(raw, &made)
	}
	if err := os.MkdirAll(homeDir(), 0o755); err != nil {
		return err
	}
	// Renaming a folder is all or nothing, so the collection is never half moved.
	for _, name := range []string{"data", "gamevault"} {
		from, to := filepath.Join(home, name), filepath.Join(homeDir(), name)
		if _, err := os.Stat(from); os.IsNotExist(err) {
			continue
		}
		_ = os.Remove(to) // only if it is empty
		var err error
		if !waitFor(8*time.Second, func() bool { err = os.Rename(from, to); return err == nil }) {
			return fmt.Errorf("Your collection could not be moved from Media Suite. It is safe in %s. Close anything that uses it and try again (%w).", home, err)
		}
	}
	for _, path := range made {
		if strings.HasSuffix(path, shortcutSuffix) {
			_ = os.Remove(path)
		}
	}
	_ = os.Remove(filepath.Join(programsDir(), oldName)) // only if it is empty
	forgetOld()
	moveAside(filepath.Join(oldApp(), oldName+exeSuffix))
	waitFor(5*time.Second, func() bool { return os.RemoveAll(oldApp()) == nil })
	for _, name := range []string{"logs", "config.json", "shortcuts.json"} {
		_ = os.RemoveAll(filepath.Join(home, name))
	}
	_ = os.Remove(home) // only if nothing else is in it
	return nil
}
