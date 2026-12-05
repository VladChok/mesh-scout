package main

import (
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

const (
	nativeKey  = `Software\Google\Chrome\NativeMessagingHosts\com.meshscout.bridge`
	blenderPin = "6670c69fbb562c0fd1fae1e35f5413a90781cdf7d44af151ee4c9c3b82a38174"
	blenderURL = "https://download.blender.org/release/Blender5.3/blender-5.3.0-windows-x64.zip"
	view32     = 0x0200
	view64     = 0x0100
)

var (
	shell32    = syscall.NewLazyDLL("shell32.dll")
	user32     = syscall.NewLazyDLL("user32.dll")
	kernel32   = syscall.NewLazyDLL("kernel32.dll")
	advapi32   = syscall.NewLazyDLL("advapi32.dll")
	versionDLL = syscall.NewLazyDLL("version.dll")
)

func wide(text string) *uint16 {
	p, _ := syscall.UTF16PtrFromString(text)
	return p
}

func textAt(address uintptr, length int) string {
	return syscall.UTF16ToString(unsafe.Slice((*uint16)(unsafe.Pointer(address)), length))
}

func documentsPath() (string, error) {
	// FOLDERID_Documents, including Known Folder redirection.
	id := syscall.GUID{Data1: 0xfdd39ad0, Data2: 0x238f, Data3: 0x46af,
		Data4: [8]byte{0xad, 0xb4, 0x6c, 0x85, 0x48, 0x03, 0x69, 0xc7}}
	var value uintptr
	result, _, _ := shell32.NewProc("SHGetKnownFolderPath").Call(uintptr(unsafe.Pointer(&id)), 0, 0, uintptr(unsafe.Pointer(&value)))
	if int32(result) < 0 || value == 0 {
		return "", fmt.Errorf("cannot resolve Windows Documents (0x%08x)", uint32(result))
	}
	defer syscall.NewLazyDLL("ole32.dll").NewProc("CoTaskMemFree").Call(value)
	for i := 0; i < 32768; i++ {
		if *(*uint16)(unsafe.Pointer(value + uintptr(i*2))) == 0 {
			return textAt(value, i), nil
		}
	}
	return "", errors.New("Windows Documents returned an invalid path")
}

type registry struct{ key string }

func readRegistry(hive syscall.Handle, sub, name string, view uint32) (*string, error) {
	var key syscall.Handle
	path, _ := syscall.UTF16PtrFromString(sub)
	err := syscall.RegOpenKeyEx(hive, path, 0, syscall.KEY_QUERY_VALUE|view, &key)
	if errors.Is(err, syscall.ERROR_FILE_NOT_FOUND) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	defer syscall.RegCloseKey(key)
	var valueName *uint16
	if name != "" {
		valueName, _ = syscall.UTF16PtrFromString(name)
	}
	var kind, n uint32
	err = syscall.RegQueryValueEx(key, valueName, nil, &kind, nil, &n)
	if errors.Is(err, syscall.ERROR_FILE_NOT_FOUND) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if (kind != syscall.REG_SZ && kind != syscall.REG_EXPAND_SZ) || n < 2 || n > 65536 || n%2 != 0 {
		return nil, errors.New("unexpected registry value type or size")
	}
	raw := make([]uint16, n/2+1)
	if err := syscall.RegQueryValueEx(key, valueName, nil, &kind, (*byte)(unsafe.Pointer(&raw[0])), &n); err != nil {
		return nil, err
	}
	value := syscall.UTF16ToString(raw)
	if kind == syscall.REG_EXPAND_SZ {
		if sub == nativeKey {
			return nil, errors.New("unexpected expandable Chrome Native Messaging registration")
		}
		resolved, err := syscall.UTF16PtrFromString(value)
		if err != nil {
			return nil, err
		}
		buffer := make([]uint16, 32768)
		length, _, _ := kernel32.NewProc("ExpandEnvironmentStringsW").Call(
			uintptr(unsafe.Pointer(resolved)), uintptr(unsafe.Pointer(&buffer[0])), uintptr(len(buffer)))
		if length == 0 || length > uintptr(len(buffer)) {
			return nil, errors.New("cannot expand application registry path")
		}
		value = syscall.UTF16ToString(buffer)
	}
	return &value, nil
}

func (r registry) read() (*string, error) {
	return readRegistry(syscall.HKEY_CURRENT_USER, r.key, "", view32)
}

func (r registry) set(value *string) error {
	hive := syscall.Handle(syscall.HKEY_CURRENT_USER)
	name, _ := syscall.UTF16PtrFromString(r.key)
	var key syscall.Handle
	if value == nil {
		err := syscall.RegOpenKeyEx(hive, name, 0, syscall.KEY_SET_VALUE|view32, &key)
		if errors.Is(err, syscall.ERROR_FILE_NOT_FOUND) {
			return nil
		}
		if err != nil {
			return err
		}
		defer syscall.RegCloseKey(key)
		result, _, _ := advapi32.NewProc("RegDeleteValueW").Call(uintptr(key), 0)
		if result == 0 || syscall.Errno(result) == syscall.ERROR_FILE_NOT_FOUND {
			return nil
		}
		return syscall.Errno(result)
	}
	result, _, _ := advapi32.NewProc("RegCreateKeyExW").Call(
		uintptr(hive), uintptr(unsafe.Pointer(name)), 0, 0, 0, syscall.KEY_SET_VALUE|view32,
		0, uintptr(unsafe.Pointer(&key)), 0)
	if result != 0 {
		return syscall.Errno(result)
	}
	defer syscall.RegCloseKey(key)
	raw, err := syscall.UTF16FromString(*value)
	if err != nil {
		return err
	}
	result, _, _ = advapi32.NewProc("RegSetValueExW").Call(
		uintptr(key), 0, 0, syscall.REG_SZ, uintptr(unsafe.Pointer(&raw[0])), uintptr(2*len(raw)))
	if result != 0 {
		return syscall.Errno(result)
	}
	return nil
}

func readVersion(path string) ([4]uint32, error) {
	var result [4]uint32
	p, err := syscall.UTF16PtrFromString(path)
	if err != nil {
		return result, err
	}
	name := uintptr(unsafe.Pointer(p))
	n, _, _ := versionDLL.NewProc("GetFileVersionInfoSizeW").Call(name, 0)
	if n == 0 || n > 1<<20 {
		return result, errors.New("Windows executable version unavailable")
	}
	buf := make([]byte, n)
	rc, _, callErr := versionDLL.NewProc("GetFileVersionInfoW").Call(name, 0, n, uintptr(unsafe.Pointer(&buf[0])))
	if rc == 0 {
		return result, callErr
	}
	var ptr uintptr
	var size uint32
	rc, _, _ = versionDLL.NewProc("VerQueryValueW").Call(uintptr(unsafe.Pointer(&buf[0])), uintptr(unsafe.Pointer(wide(`\`))),
		uintptr(unsafe.Pointer(&ptr)), uintptr(unsafe.Pointer(&size)))
	if rc == 0 || size < 24 {
		return result, errors.New("missing VS_FIXEDFILEINFO")
	}
	v := unsafe.Slice((*uint32)(unsafe.Pointer(ptr)), 6)
	if v[0] != 0xfeef04bd {
		return result, errors.New("invalid VS_FIXEDFILEINFO")
	}
	return [4]uint32{v[4] >> 16, v[4] & 65535, v[5] >> 16, v[5] & 65535}, nil
}

func regularExe(path, basename string) bool {
	if !filepath.IsAbs(path) || !strings.EqualFold(filepath.Base(path), basename) {
		return false
	}
	f, err := os.Open(path)
	if err != nil {
		return false
	}
	defer f.Close()
	raw := make([]byte, 2)
	_, err = io.ReadFull(f, raw)
	return err == nil && string(raw) == "MZ"
}

func openPort(port string) error {
	listener, err := net.Listen("tcp4", "127.0.0.1:"+port)
	if err != nil {
		return fmt.Errorf("Receiver port %s is occupied or unavailable: %w", port, err)
	}
	return listener.Close()
}

func coldMaya() error {
	handle, err := syscall.CreateToolhelp32Snapshot(syscall.TH32CS_SNAPPROCESS, 0)
	if err != nil {
		return err
	}
	defer syscall.CloseHandle(handle)
	var process syscall.ProcessEntry32
	process.Size = uint32(unsafe.Sizeof(process))
	for err = syscall.Process32First(handle, &process); err == nil; err = syscall.Process32Next(handle, &process) {
		name := strings.ToLower(syscall.UTF16ToString(process.ExeFile[:]))
		if name == "maya.exe" || name == "mayabatch.exe" || name == "mayapy.exe" {
			return errors.New("Maya is running. Save your work, then close Maya and rerun Setup")
		}
	}
	if !errors.Is(err, syscall.ERROR_NO_MORE_FILES) {
		return err
	}
	return openPort("17556")
}

func openTarget(target string) error {
	rc, _, _ := shell32.NewProc("ShellExecuteW").Call(0, uintptr(unsafe.Pointer(wide("open"))), uintptr(unsafe.Pointer(wide(target))), 0, 0, 1)
	if rc <= 32 {
		return fmt.Errorf("Windows could not open %s (%d)", target, rc)
	}
	return nil
}

func setupLock() (func(), error) {
	handle, _, err := kernel32.NewProc("CreateMutexW").Call(0, 0, uintptr(unsafe.Pointer(wide(`Local\MeshScout-Setup-P020`))))
	if handle == 0 {
		return nil, err
	}
	wait, _, _ := kernel32.NewProc("WaitForSingleObject").Call(handle, 0)
	if wait != 0 && wait != 0x80 {
		syscall.CloseHandle(syscall.Handle(handle))
		return nil, errors.New("another Mesh Scout Setup window is running")
	}
	return func() {
		kernel32.NewProc("ReleaseMutex").Call(handle)
		syscall.CloseHandle(syscall.Handle(handle))
	}, nil
}
