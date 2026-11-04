//go:build windows

package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

// Keep the first pre-P09 bytes across repairs. Never restore over later user edits.
type rollbackFile struct {
	Path         string `json:"path"`
	Existed      bool   `json:"existed"`
	Backup       string `json:"backup,omitempty"`
	InstalledSHA string `json:"installed_sha256,omitempty"`
}
type rollbackState struct {
	Files            map[string]*rollbackFile `json:"files"`
	RegistryPrevious string                   `json:"registry_previous"`
	RegistryExisted  bool                     `json:"registry_existed"`
}

var rollback *rollbackState
var rollbackRoot string

const mayaHook = "\n# >>> MeshScout P09 approved Maya Bridge\nimport maya.utils as _ms_utils\n_ms_utils.executeDeferred('import mesh_scout_maya; mesh_scout_maya.start()')\n# <<< MeshScout P09\n"

func readNativeRegistration() (string, bool, error) {
	sub, _ := syscall.UTF16PtrFromString(strings.TrimPrefix(regPath, `HKCU\`))
	var key syscall.Handle
	err := syscall.RegOpenKeyEx(syscall.HKEY_CURRENT_USER, sub, 0, syscall.KEY_QUERY_VALUE, &key)
	if err == syscall.ERROR_FILE_NOT_FOUND {
		return "", false, nil
	}
	if err != nil {
		return "", false, err
	}
	defer syscall.RegCloseKey(key)
	var kind, n uint32
	err = syscall.RegQueryValueEx(key, nil, nil, &kind, nil, &n)
	if err == syscall.ERROR_FILE_NOT_FOUND {
		return "", false, nil
	}
	if err != nil {
		return "", false, err
	}
	if kind != syscall.REG_SZ || n > 65536 {
		return "", false, fmt.Errorf("unexpected native registration type/size")
	}
	raw := make([]uint16, n/2+1)
	if err = syscall.RegQueryValueEx(key, nil, nil, &kind, (*byte)(unsafe.Pointer(&raw[0])), &n); err != nil {
		return "", false, err
	}
	return syscall.UTF16ToString(raw), true, nil
}

func uninstallP09() error {
	root := filepath.Join(os.Getenv("LOCALAPPDATA"), "MeshScout")
	folder := filepath.Join(root, ".p09-rollback")
	raw, err := os.ReadFile(filepath.Join(folder, "state.json"))
	if err != nil {
		return fmt.Errorf("P09 rollback state unavailable; preserve shared P06/P07/P08 registration and files: %w", err)
	}
	var state rollbackState
	if err = json.Unmarshal(raw, &state); err != nil {
		return err
	}
	current, exists, err := readNativeRegistration()
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	if exists && strings.EqualFold(current, filepath.Join(root, "config", "native-host.json")) {
		if state.RegistryExisted {
			if _, err = runHidden(ctx, "reg.exe", "ADD", regPath, "/ve", "/t", "REG_SZ", "/d", state.RegistryPrevious, "/f"); err != nil {
				return err
			}
		} else if _, err = runHidden(ctx, "reg.exe", "DELETE", regPath, "/f"); err != nil {
			return err
		}
	}
	return restoreFiles(&state, folder)
}

func hashBytes(raw []byte) string { s := sha256.Sum256(raw); return hex.EncodeToString(s[:]) }
func saveRollback() error {
	raw, err := json.MarshalIndent(rollback, "", "  ")
	if err != nil {
		return err
	}
	path := filepath.Join(rollbackRoot, "state.json")
	if err = os.MkdirAll(rollbackRoot, 0700); err != nil {
		return err
	}
	return os.WriteFile(path, raw, 0600)
}
func beginRollback(root string, previous string, existed bool) error {
	rollbackRoot = filepath.Join(root, ".p09-rollback")
	path := filepath.Join(rollbackRoot, "state.json")
	rollback = &rollbackState{Files: map[string]*rollbackFile{}, RegistryPrevious: previous, RegistryExisted: existed}
	if raw, err := os.ReadFile(path); err == nil {
		if err = json.Unmarshal(raw, rollback); err != nil {
			return fmt.Errorf("invalid P09 rollback state: %w", err)
		}
		if rollback.Files == nil {
			return fmt.Errorf("missing P09 rollback file map")
		}
	} else if !os.IsNotExist(err) {
		return err
	}
	return saveRollback()
}
func captureBefore(path string) error {
	if rollback == nil {
		return nil
	}
	absolute, err := filepath.Abs(path)
	if err != nil {
		return err
	}
	key := strings.ToLower(absolute)
	if _, ok := rollback.Files[key]; ok {
		return nil
	}
	entry := &rollbackFile{Path: absolute}
	raw, err := os.ReadFile(absolute)
	if err == nil {
		entry.Existed = true
		entry.Backup = hashBytes([]byte(key)) + ".bak"
		if err = os.WriteFile(filepath.Join(rollbackRoot, entry.Backup), raw, 0600); err != nil {
			return err
		}
	} else if !os.IsNotExist(err) {
		return err
	}
	rollback.Files[key] = entry
	return saveRollback()
}
func recordWriteIntent(path string, raw []byte) error {
	if rollback == nil {
		return nil
	}
	absolute, err := filepath.Abs(path)
	if err != nil {
		return err
	}
	entry := rollback.Files[strings.ToLower(absolute)]
	if entry == nil {
		return fmt.Errorf("write was not captured before mutation")
	}
	previous := entry.InstalledSHA
	entry.InstalledSHA = hashBytes(raw)
	if err = saveRollback(); err != nil {
		entry.InstalledSHA = previous
		return err
	}
	return nil
}
func finishRollback() error {
	if rollback == nil {
		return nil
	}
	for _, entry := range rollback.Files {
		raw, err := os.ReadFile(entry.Path)
		if err == nil {
			if entry.InstalledSHA != "" && hashBytes(raw) != entry.InstalledSHA {
				// Startup repair owns only its exact hook, never the owner's
				// surrounding Python. Keep the original hash, not the new bytes.
				if strings.EqualFold(filepath.Base(entry.Path), "userSetup.py") && bytes.Count(raw, []byte(mayaHook)) == 1 {
					continue
				}
				return fmt.Errorf("file changed after installer write; preserve external edit")
			}
			entry.InstalledSHA = hashBytes(raw)
		} else if !os.IsNotExist(err) {
			return err
		}
	}
	return saveRollback()
}
func restoreFiles(state *rollbackState, folder string) error {
	for _, entry := range state.Files {
		raw, err := os.ReadFile(entry.Path)
		if os.IsNotExist(err) {
			continue
		}
		if err != nil {
			return err
		}
		if strings.EqualFold(filepath.Base(entry.Path), "userSetup.py") && bytes.Count(raw, []byte(mayaHook)) == 1 {
			before := []byte{}
			if entry.Existed {
				if filepath.Base(entry.Backup) != entry.Backup {
					return fmt.Errorf("invalid rollback backup")
				}
				before, err = os.ReadFile(filepath.Join(folder, entry.Backup))
				if err != nil {
					return err
				}
			}
			if !bytes.Contains(before, []byte(mayaHook)) {
				remaining := bytes.Replace(raw, []byte(mayaHook), nil, 1)
				if len(remaining) == 0 && !entry.Existed {
					err = os.Remove(entry.Path)
				} else {
					err = atomicWrite(entry.Path, remaining)
				}
				if err != nil {
					return err
				}
				continue
			}
		}
		if hashBytes(raw) != entry.InstalledSHA {
			logf("Preserve post-install user edit: %s", entry.Path)
			continue
		}
		if entry.Existed {
			// Backup names never designate arbitrary paths, even if state.json is malformed.
			if filepath.Base(entry.Backup) != entry.Backup {
				return fmt.Errorf("invalid rollback backup")
			}
			before, err := os.ReadFile(filepath.Join(folder, entry.Backup))
			if err != nil {
				return err
			}
			if err = atomicWrite(entry.Path, before); err != nil {
				return err
			}
		} else if err = os.Remove(entry.Path); err != nil {
			exe, _ := os.Executable()
			if strings.EqualFold(entry.Path, exe) {
				logf("Running installer retained: %s", entry.Path)
			} else {
				return err
			}
		}
	}
	return nil
}
