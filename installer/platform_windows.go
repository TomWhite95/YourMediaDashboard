package main

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"syscall"
	"time"
	"unsafe"
)

const (
	exeSuffix      = ".exe"
	shortcutSuffix = ".lnk"
	runKey         = `Software\Microsoft\Windows\CurrentVersion\Run`
	uninstallKey   = `Software\Microsoft\Windows\CurrentVersion\Uninstall\YourMediaDashboard`
	hkcu           = uintptr(0x80000001)
	hklm           = uintptr(0x80000002)
)

var (
	kernel32 = syscall.NewLazyDLL("kernel32.dll")
	user32   = syscall.NewLazyDLL("user32.dll")
	shell32  = syscall.NewLazyDLL("shell32.dll")
	ole32    = syscall.NewLazyDLL("ole32.dll")
	advapi32 = syscall.NewLazyDLL("advapi32.dll")
)

// utf16 converts text for a Windows call. The text is kept alive on purpose: Windows only sees a bare address,
// which Go's memory manager would not count. The few hundred bytes are returned when the program ends.
func utf16(s string) uintptr {
	p, err := syscall.UTF16PtrFromString(strings.ReplaceAll(s, "\x00", ""))
	if err != nil {
		p = new(uint16)
	}
	keptMutex.Lock()
	kept = append(kept, p)
	keptMutex.Unlock()
	return uintptr(unsafe.Pointer(p))
}

var (
	kept      []*uint16
	keptMutex sync.Mutex
)

func localAppData() string   { return folderFromEnv("LOCALAPPDATA", `AppData\Local`) }
func roamingAppData() string { return folderFromEnv("APPDATA", `AppData\Roaming`) }
func folderFromEnv(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return filepath.Join(os.Getenv("USERPROFILE"), fallback)
}

type guid struct {
	a    uint32
	b, c uint16
	d    [8]byte
}

var (
	folderDesktop  = guid{0xB4BFCC3A, 0xDB2C, 0x424C, [8]byte{0xB0, 0x29, 0x7F, 0xE9, 0x9A, 0x87, 0xC6, 0x41}}
	folderPrograms = guid{0xA77F5D77, 0x2E2B, 0x44C3, [8]byte{0xA6, 0xA2, 0xAB, 0xA6, 0x01, 0x05, 0x4A, 0x51}}
	clsidShellLink = guid{0x00021401, 0, 0, [8]byte{0xC0, 0, 0, 0, 0, 0, 0, 0x46}}
	iidShellLinkW  = guid{0x000214F9, 0, 0, [8]byte{0xC0, 0, 0, 0, 0, 0, 0, 0x46}}
	iidPersistFile = guid{0x0000010B, 0, 0, [8]byte{0xC0, 0, 0, 0, 0, 0, 0, 0x46}}
)

// knownFolder follows folders that OneDrive or the person has moved.
func knownFolder(id guid, fallback string) string {
	var out *uint16
	if r, _, _ := shell32.NewProc("SHGetKnownFolderPath").Call(uintptr(unsafe.Pointer(&id)), 0, 0, uintptr(unsafe.Pointer(&out))); r == 0 && out != nil {
		defer ole32.NewProc("CoTaskMemFree").Call(uintptr(unsafe.Pointer(out)))
		var text []uint16
		for p := out; *p != 0; p = (*uint16)(unsafe.Add(unsafe.Pointer(p), 2)) {
			text = append(text, *p)
		}
		return syscall.UTF16ToString(text)
	}
	return fallback
}
func desktopDir() string {
	return knownFolder(folderDesktop, filepath.Join(os.Getenv("USERPROFILE"), "Desktop"))
}
func programsDir() string {
	return knownFolder(folderPrograms, filepath.Join(roamingAppData(), `Microsoft\Windows\Start Menu\Programs`))
}

// ---------------------------------------------------------------- shortcuts (IShellLinkW)

type comObject struct{ table *[32]uintptr }

func (o *comObject) call(index int, args ...uintptr) error {
	r, _, _ := syscall.SyscallN(o.table[index], append([]uintptr{uintptr(unsafe.Pointer(o))}, args...)...)
	if int32(r) < 0 {
		return syscall.Errno(r)
	}
	return nil
}

func createShortcut(path, target, args, icon, description string) error {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	if r, _, _ := ole32.NewProc("CoInitializeEx").Call(0, 2); int32(r) >= 0 {
		defer ole32.NewProc("CoUninitialize").Call()
	}
	var link, file *comObject
	if r, _, _ := ole32.NewProc("CoCreateInstance").Call(uintptr(unsafe.Pointer(&clsidShellLink)), 0, 1, uintptr(unsafe.Pointer(&iidShellLinkW)), uintptr(unsafe.Pointer(&link))); int32(r) < 0 || link == nil {
		return syscall.Errno(r)
	}
	defer link.call(2)
	for _, step := range []struct {
		index int
		args  []uintptr
	}{{20, []uintptr{utf16(target)}}, {11, []uintptr{utf16(args)}}, {9, []uintptr{utf16(filepath.Dir(target))}}, {7, []uintptr{utf16(description)}}, {17, []uintptr{utf16(icon), 0}}} {
		if err := link.call(step.index, step.args...); err != nil {
			return err
		}
	}
	if err := link.call(0, uintptr(unsafe.Pointer(&iidPersistFile)), uintptr(unsafe.Pointer(&file))); err != nil || file == nil {
		return errors.New("shortcut could not be saved")
	}
	defer file.call(2)
	return file.call(6, utf16(path), 1)
}

// ---------------------------------------------------------------- registry (this user only)

func regSet(key, name string, value any) error {
	var handle uintptr
	if r, _, _ := advapi32.NewProc("RegCreateKeyExW").Call(hkcu, utf16(key), 0, 0, 0, 0x2, 0, uintptr(unsafe.Pointer(&handle)), 0); r != 0 {
		return syscall.Errno(r)
	}
	defer advapi32.NewProc("RegCloseKey").Call(handle)
	set := advapi32.NewProc("RegSetValueExW")
	var r uintptr
	switch v := value.(type) {
	case string:
		text, err := syscall.UTF16FromString(v)
		if err != nil {
			return err
		}
		r, _, _ = set.Call(handle, utf16(name), 0, 1, uintptr(unsafe.Pointer(&text[0])), uintptr(len(text)*2))
	case uint32:
		r, _, _ = set.Call(handle, utf16(name), 0, 4, uintptr(unsafe.Pointer(&v)), 4)
	}
	if r != 0 {
		return syscall.Errno(r)
	}
	return nil
}

func regGet(root uintptr, key, name string) string {
	buffer := make([]uint16, 2048)
	size := uint32(len(buffer) * 2)
	if r, _, _ := advapi32.NewProc("RegGetValueW").Call(root, utf16(key), utf16(name), 0x2, 0, uintptr(unsafe.Pointer(&buffer[0])), uintptr(unsafe.Pointer(&size))); r != 0 {
		return ""
	}
	return syscall.UTF16ToString(buffer)
}

func setAutostart(on bool) {
	if on {
		_ = regSet(runKey, appName, `"`+installedExe()+`" --run`)
		return
	}
	forgetAutostart(appName)
}

func forgetAutostart(name string) {
	var handle uintptr
	if r, _, _ := advapi32.NewProc("RegOpenKeyExW").Call(hkcu, utf16(runKey), 0, 0x2, uintptr(unsafe.Pointer(&handle))); r == 0 {
		advapi32.NewProc("RegDeleteValueW").Call(handle, utf16(name))
		advapi32.NewProc("RegCloseKey").Call(handle)
	}
}
func autostartOn() bool { return regGet(hkcu, runKey, appName) != "" }

func registerUninstall(version string) {
	exe := installedExe()
	for name, value := range map[string]any{"DisplayName": appName, "DisplayVersion": version, "DisplayIcon": exe, "Publisher": "Tom White",
		"InstallLocation": appDir(), "UninstallString": `"` + exe + `" --uninstall`, "NoModify": uint32(1), "NoRepair": uint32(1)} {
		_ = regSet(uninstallKey, name, value)
	}
}

// forgetOld removes what version 1.0 left in the registry.
func forgetOld() {
	forgetAutostart(oldName)
	advapi32.NewProc("RegDeleteTreeW").Call(hkcu, utf16(`Software\Microsoft\Windows\CurrentVersion\Uninstall\MediaSuite`))
}
func unregisterUninstall() { advapi32.NewProc("RegDeleteTreeW").Call(hkcu, utf16(uninstallKey)) }

// ---------------------------------------------------------------- one runner at a time, and asking it to stop

// The name depends on the data folder, so a test copy and a real one never get in each other's way.
func instanceName(kind string) string { return instanceNameFor("YourMediaDashboard", kind, homeDir()) }
func instanceNameFor(app, kind, home string) string {
	sum := sha256.Sum256([]byte(strings.ToLower(home)))
	return `Local\` + app + "-" + kind + "-" + hex.EncodeToString(sum[:8])
}

func claimRunner() (func(), bool) { return claimMutex(instanceName("runner")) }
func claimMutex(name string) (func(), bool) {
	handle, _, err := kernel32.NewProc("CreateMutexW").Call(0, 0, utf16(name))
	if handle == 0 {
		return nil, false
	}
	if errors.Is(err, syscall.ERROR_ALREADY_EXISTS) {
		syscall.CloseHandle(syscall.Handle(handle))
		return nil, false
	}
	return func() { syscall.CloseHandle(syscall.Handle(handle)) }, true
}

func stopRequested() <-chan struct{} {
	out := make(chan struct{})
	handle, _, _ := kernel32.NewProc("CreateEventW").Call(0, 1, 0, utf16(instanceName("stop")))
	kernel32.NewProc("ResetEvent").Call(handle)
	go func() { syscall.WaitForSingleObject(syscall.Handle(handle), syscall.INFINITE); close(out) }()
	return out
}

func signalStop() { signalEvent(instanceName("stop")) }
func signalEvent(name string) {
	if handle, _, _ := kernel32.NewProc("OpenEventW").Call(0x2, 0, utf16(name)); handle != 0 {
		kernel32.NewProc("SetEvent").Call(handle)
		syscall.CloseHandle(syscall.Handle(handle))
	}
}

// runningInside lists other programs running from a folder: process number and file name.
func runningInside(folder string) map[uint32]string {
	found := map[uint32]string{}
	prefix := strings.ToLower(filepath.Clean(folder)) + `\`
	ids := make([]uint32, 8192)
	var used uint32
	if ok, _, _ := kernel32.NewProc("K32EnumProcesses").Call(uintptr(unsafe.Pointer(&ids[0])), uintptr(len(ids)*4), uintptr(unsafe.Pointer(&used))); ok == 0 {
		return found
	}
	for _, pid := range ids[:used/4] {
		if pid == 0 || pid == uint32(os.Getpid()) {
			continue
		}
		h, err := syscall.OpenProcess(0x1000, false, pid) // QUERY_LIMITED_INFORMATION
		if err != nil {
			continue
		}
		name := make([]uint16, 1024)
		size := uint32(len(name))
		ok, _, _ := kernel32.NewProc("QueryFullProcessImageNameW").Call(uintptr(h), 0, uintptr(unsafe.Pointer(&name[0])), uintptr(unsafe.Pointer(&size)))
		var code uint32
		_ = syscall.GetExitCodeProcess(h, &code)
		syscall.CloseHandle(h)
		if path := syscall.UTF16ToString(name[:size]); ok != 0 && code == 259 && strings.HasPrefix(strings.ToLower(path), prefix) { // 259: still running
			found[pid] = filepath.Base(path)
		}
	}
	return found
}

func endProcess(pid uint32) {
	if h, err := syscall.OpenProcess(0x1, false, pid); err == nil { // TERMINATE
		_ = syscall.TerminateProcess(h, 1)
		syscall.CloseHandle(h)
	}
}

func downloadsDir() string {
	return knownFolder(guid{0x374DE290, 0x123F, 0x4565, [8]byte{0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B}}, filepath.Join(os.Getenv("USERPROFILE"), "Downloads"))
}

func showFile(path string) error {
	cmd := exec.Command("explorer.exe")
	cmd.SysProcAttr = &syscall.SysProcAttr{CmdLine: `explorer.exe /select,"` + path + `"`}
	return cmd.Start()
}

// processGroup is a job object: when this program ends for any reason, Windows ends its children too.
type processGroup struct{ job uintptr }

func newProcessGroup() *processGroup {
	job, _, _ := kernel32.NewProc("CreateJobObjectW").Call(0, 0)
	var limits [144]byte                                      // JOBOBJECT_EXTENDED_LIMIT_INFORMATION on 64-bit Windows
	*(*uint32)(unsafe.Pointer(&limits[16])) = 0x2000 | 0x0800 // KILL_ON_JOB_CLOSE, and let the dashboard start the person's AI app outside the group
	kernel32.NewProc("SetInformationJobObject").Call(job, 9, uintptr(unsafe.Pointer(&limits[0])), uintptr(len(limits)))
	return &processGroup{job}
}
func (g *processGroup) add(cmd *exec.Cmd) {
	if h, err := syscall.OpenProcess(0x0101, false, uint32(cmd.Process.Pid)); err == nil { // SET_QUOTA | TERMINATE
		kernel32.NewProc("AssignProcessToJobObject").Call(g.job, uintptr(h))
		syscall.CloseHandle(h)
	}
}
func (g *processGroup) close() { syscall.CloseHandle(syscall.Handle(g.job)) }

func killTree(cmd *exec.Cmd) { _ = cmd.Process.Kill() }

func hideWindow(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000} // CREATE_NO_WINDOW
}

// ---------------------------------------------------------------- windows

func messageBox(text string) {
	user32.NewProc("MessageBoxW").Call(0, utf16(text), utf16(appName), 0x40)
}

func openExternal(target string) error {
	if r, _, _ := shell32.NewProc("ShellExecuteW").Call(0, utf16("open"), utf16(target), 0, 0, 1); r <= 32 {
		return errors.New("Windows could not open " + target)
	}
	return nil
}

// openWindow shows the page in its own window without browser bars: Edge comes with Windows, Chrome works the same way.
// The returned channel closes when the window does; nil means it opened as a normal browser tab.
func openWindow(url string) <-chan struct{} {
	var found []string
	for _, name := range []string{"msedge.exe", "chrome.exe"} {
		for _, root := range []uintptr{hkcu, hklm} {
			found = append(found, regGet(root, `Software\Microsoft\Windows\CurrentVersion\App Paths\`+name, ""))
		}
	}
	for _, base := range []string{"ProgramFiles(x86)", "ProgramFiles"} {
		found = append(found, filepath.Join(os.Getenv(base), `Microsoft\Edge\Application\msedge.exe`))
	}
	profile := filepath.Join(os.TempDir(), "your-media-dashboard-window")
	for _, exe := range found {
		if s, err := os.Stat(exe); exe == "" || err != nil || s.IsDir() {
			continue
		}
		cmd := exec.Command(exe, "--app="+url, "--user-data-dir="+profile, "--window-size=1080,820", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-extensions")
		started := time.Now()
		if cmd.Start() != nil {
			continue
		}
		closed := make(chan struct{})
		go func() {
			_ = cmd.Wait()
			// Some versions hand over to another process and end at once. Then the page's own heartbeat decides.
			if time.Since(started) > 5*time.Second {
				close(closed)
			}
		}()
		return closed
	}
	_ = openExternal(url)
	return nil
}
