package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

const journal = "app/setup-p020/pending.json"
const oldHook = "\n# >>> MeshScout P09 approved Maya Bridge\nimport maya.utils as _ms_utils\n_ms_utils.executeDeferred('import mesh_scout_maya; mesh_scout_maya.start()')\n# <<< MeshScout P09\n"

type ownedFile struct {
	Before []byte
	Hash   string
}

type state struct {
	Profile     string
	Files       map[string]ownedFile
	RegPrevious *string
	RegCurrent  string
}

type operation struct {
	Name string
	Old  []byte
	New  []byte
}

type transaction struct {
	Profile string
	Files   []operation
	RegOld  *string
	RegNew  *string
}

func same(a, b []byte) bool {
	return (a == nil) == (b == nil) && bytes.Equal(a, b)
}

func sameRegistry(a, b *string) bool {
	if a == nil || b == nil {
		return a == b
	}
	return strings.EqualFold(*a, *b)
}

func (l locations) write(name string, raw []byte) error {
	f, err := l.target(name)
	if err != nil {
		return err
	}
	if raw == nil {
		err := os.Remove(f)
		if errors.Is(err, os.ErrNotExist) {
			return nil
		}
		return err
	}
	if err := os.MkdirAll(filepath.Dir(f), 0700); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(filepath.Dir(f), ".meshscout-p020-*.tmp")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name())
	_, err = tmp.Write(raw)
	if err == nil {
		err = tmp.Sync()
	}
	closeErr := tmp.Close()
	if err != nil || closeErr != nil {
		return errors.Join(err, closeErr)
	}
	from, _ := syscall.UTF16PtrFromString(tmp.Name())
	to, _ := syscall.UTF16PtrFromString(f)
	result, _, err := kernel32.NewProc("MoveFileExW").Call(uintptr(unsafe.Pointer(from)), uintptr(unsafe.Pointer(to)), 0x1|0x8)
	if result == 0 {
		return err
	}
	return nil
}

func (l locations) status() (*state, error) {
	raw, err := l.read(receipt)
	if err != nil || raw == nil {
		return nil, err
	}
	var result state
	if err := json.Unmarshal(raw, &result); err != nil || result.Files == nil || result.RegCurrent == "" {
		return nil, errors.New("the P02.0 maintenance receipt is incomplete")
	}
	if !strings.EqualFold(result.Profile, l.profile) {
		return nil, fmt.Errorf("P02.0 ownership belongs to the Maya profile %s", result.Profile)
	}
	return &result, nil
}

func (l locations) validateTransaction(t transaction) error {
	if !strings.EqualFold(l.profile, t.Profile) || len(t.Files) > 200 {
		return errors.New("interrupted installation belongs to another Maya profile")
	}
	allowed, err := loadPayload()
	if err != nil {
		return err
	}
	seen := map[string]bool{}
	for _, f := range t.Files {
		switch f.Name {
		case startup, pairPath, config, hostManifest, receipt:
		default:
			if _, ok := allowed[f.Name]; !ok {
				return fmt.Errorf("unrecognised setup journal member %q", f.Name)
			}
		}
		key := strings.ToLower(f.Name)
		if seen[key] {
			return fmt.Errorf("repeated setup journal member %q", f.Name)
		}
		seen[key] = true
	}
	return nil
}

func (l locations) reconcile(t transaction, rollback bool, step func(string) error) error {
	// The preimage and intended bytes are durable before any changes. If another
	// program writes a third version, leave it alone and retain the journal.
	regValue, err := l.reg.read()
	if err != nil {
		return err
	}
	if !sameRegistry(regValue, t.RegOld) && !sameRegistry(regValue, t.RegNew) {
		return errors.New("Chrome Native Messaging registration changed since setup began")
	}
	for _, f := range t.Files {
		raw, err := l.read(f.Name)
		if err != nil {
			return err
		}
		if !same(raw, f.Old) && !same(raw, f.New) {
			return fmt.Errorf("file was edited during setup: %s", f.Name)
		}
	}
	if rollback && !sameRegistry(regValue, t.RegOld) {
		if err := l.reg.set(t.RegOld); err != nil {
			return err
		}
	}
	for i := range t.Files {
		f := t.Files[i]
		from, to := f.Old, f.New
		if rollback {
			f = t.Files[len(t.Files)-1-i]
			from, to = f.New, f.Old
		}
		raw, err := l.read(f.Name)
		if err != nil {
			return err
		}
		if same(raw, to) {
			continue
		}
		if !same(raw, from) {
			return fmt.Errorf("file changed while applying setup: %s", f.Name)
		}
		if err := l.write(f.Name, to); err != nil {
			return fmt.Errorf("%s: %w", f.Name, err)
		}
		actual, err := l.read(f.Name)
		if err != nil || !same(actual, to) {
			return fmt.Errorf("post-write verification failed: %s", f.Name)
		}
		if step != nil {
			if err := step(f.Name); err != nil {
				return err
			}
		}
	}
	if !rollback && !sameRegistry(regValue, t.RegNew) {
		if err := l.reg.set(t.RegNew); err != nil {
			return err
		}
	}
	finalReg, err := l.reg.read()
	target := t.RegNew
	if rollback {
		target = t.RegOld
	}
	if err != nil || !sameRegistry(finalReg, target) {
		return errors.New("post-write verification of Chrome Native Messaging failed")
	}
	return nil
}

func (l locations) recover() (bool, error) {
	raw, err := l.read(journal)
	if err != nil || raw == nil {
		return false, err
	}
	if err := l.cold(); err != nil {
		return false, err
	}
	var t transaction
	if err := json.Unmarshal(raw, &t); err != nil {
		return false, errors.New("pending transaction could not be read")
	}
	if err := l.validateTransaction(t); err != nil {
		return false, err
	}
	if err := l.reconcile(t, true, nil); err != nil {
		return false, fmt.Errorf("rollback is on hold: %w", err)
	}
	return true, l.write(journal, nil)
}

func (l locations) execute(t transaction, step func(string) error) error {
	if err := l.validateTransaction(t); err != nil {
		return err
	}
	if !sameRegistry(t.RegOld, t.RegNew) || len(t.Files) != 0 {
		if err := l.cold(); err != nil {
			return err
		}
		if err := l.write(journal, jsonData(t)); err != nil {
			return err
		}
		if err := l.reconcile(t, false, step); err != nil {
			_, rollbackErr := l.recover()
			if rollbackErr != nil {
				return fmt.Errorf("%w. Recovery journal retained: %v", err, rollbackErr)
			}
			return fmt.Errorf("%w. Previous files and registration restored", err)
		}
		if err := l.write(journal, nil); err != nil {
			return fmt.Errorf("setup completed verification but could not finalize its journal: %w", err)
		}
	}
	return nil
}

func hookFor(raw []byte, value string) []byte {
	if bytes.Contains(raw, []byte("\r\n")) {
		return []byte(strings.ReplaceAll(value, "\n", "\r\n"))
	}
	return []byte(value)
}

func startHook(raw []byte) ([]byte, error) {
	block := hookFor(raw, hook)
	if bytes.Count(raw, block) == 1 {
		return raw, nil
	}
	if bytes.Contains(raw, []byte("MeshScout P020")) {
		return nil, errors.New("the Mesh Scout startup marker was edited")
	}
	old := hookFor(raw, oldHook)
	if bytes.Count(raw, old) == 1 {
		return bytes.Replace(raw, old, block, 1), nil
	}
	if bytes.Contains(raw, []byte("mesh_scout_maya")) || bytes.Contains(raw, []byte("MeshScout P09")) {
		return nil, errors.New("existing Maya Receiver startup uses an unrecognised hook")
	}
	if bytes.HasPrefix(raw, []byte{0xff, 0xfe}) || bytes.HasPrefix(raw, []byte{0xfe, 0xff}) ||
		bytes.Contains(raw, []byte{0}) {
		return nil, errors.New("Maya userSetup.py uses an unsupported text encoding")
	}
	return append(bytes.Clone(raw), block...), nil
}

func removeHook(raw, baseline []byte) ([]byte, error) {
	block := hookFor(raw, hook)
	if bytes.Count(raw, block) != 1 {
		return nil, errors.New("the Maya startup hook was edited and needs review")
	}
	var old []byte
	if bytes.Contains(baseline, hookFor(baseline, oldHook)) {
		old = hookFor(raw, oldHook)
	}
	return bytes.Replace(raw, block, old, 1), nil
}

func equivalentShelf(name string, raw, expected []byte) bool {
	if !strings.HasPrefix(name, "maya/prefs/shelves/shelf_MeshScout_") || len(raw) > 8192 {
		return false
	}
	tag := []byte(`-docTag "MeshScoutP020Repair"`)
	if strings.HasSuffix(name, "_QuadsV2.mel") {
		tag = []byte(`-docTag "MeshScoutP020V2"`)
	}
	command := bytes.SplitN(expected, []byte(`-command "`), 2)
	if len(command) != 2 {
		return false
	}
	command = bytes.SplitN(command[1], []byte(`";`), 2)
	return bytes.Count(raw, []byte("shelfButton")) == 1 &&
		bytes.Count(raw, tag) == 1 && bytes.Contains(raw, command[0]) &&
		bytes.Count(raw, []byte(";")) == 4 && bytes.Count(raw, []byte("global proc")) == 1
}

func (l locations) install(paths runtimePaths, step func(string) error) error {
	if err := l.forgeCheck(); err != nil {
		return fmt.Errorf("FORGE compatibility HOLD: %w", err)
	}
	candidate, err := loadPayload()
	if err != nil {
		return err
	}
	oldState, err := l.status()
	if err != nil {
		return err
	}
	regOld, err := l.reg.read()
	if err != nil {
		return err
	}
	native, err := l.target(hostManifest)
	if err != nil {
		return err
	}
	if l.reg.key == nativeKey {
		for _, hive := range []syscall.Handle{syscall.HKEY_LOCAL_MACHINE, syscall.HKEY_CURRENT_USER} {
			for _, view := range []uint32{view32, view64} {
				if hive == syscall.HKEY_CURRENT_USER && view == view32 {
					continue
				}
				v, err := readRegistry(hive, nativeKey, "", view)
				if err != nil {
					return err
				}
				if v != nil && (hive != syscall.HKEY_CURRENT_USER || !sameRegistry(v, regOld)) {
					return errors.New("conflicting Chrome Native Messaging host registration is present")
				}
			}
		}
	}
	s := state{Profile: l.profile, Files: map[string]ownedFile{}, RegPrevious: regOld, RegCurrent: native}
	if oldState != nil {
		if regOld != nil && !sameRegistry(regOld, &oldState.RegCurrent) {
			return errors.New("another Chrome Native Messaging host now uses the Mesh Scout name")
		}
		s = *oldState
	} else if regOld != nil && !strings.EqualFold(*regOld, filepath.Join(l.app, "config", "native-host.json")) {
		return errors.New("another Chrome Native Messaging host already uses the Mesh Scout name")
	}
	pairing, err := l.pairing()
	if err != nil {
		return err
	}
	candidate[pairPath] = pairing
	candidate[config] = jsonData(paths)
	exe, err := l.target("app/bin/p020/meshscout-native-host.exe")
	if err != nil {
		return err
	}
	candidate[hostManifest] = jsonData(map[string]any{
		"name": "com.meshscout.bridge", "description": "Mesh Scout authenticated Maya connection",
		"path": exe, "type": "stdio", "allowed_origins": []string{extensionOrigin + "/"},
	})
	setup, err := l.read(startup)
	if err != nil {
		return err
	}
	candidate[startup], err = startHook(setup)
	if err != nil {
		return err
	}
	t := transaction{Profile: l.profile, RegOld: regOld, RegNew: &native}
	for _, name := range sorted(candidate) {
		target := candidate[name]
		raw, err := l.read(name)
		if err != nil {
			return err
		}
		if same(raw, target) || equivalentShelf(name, raw, target) {
			continue
		}
		entry, owned := s.Files[name]
		if raw != nil && name != startup && (!owned || sha(raw) != entry.Hash) {
			return fmt.Errorf("existing file differs; Setup kept it: %s", name)
		}
		if !owned {
			entry.Before = raw
		}
		entry.Hash = sha(target)
		s.Files[name] = entry
		t.Files = append(t.Files, operation{name, raw, target})
	}
	oldReceipt, err := l.read(receipt)
	if err != nil {
		return err
	}
	if newReceipt := jsonData(s); !same(oldReceipt, newReceipt) {
		t.Files = append(t.Files, operation{receipt, oldReceipt, newReceipt})
	}
	return l.execute(t, step)
}

func (l locations) uninstall(step func(string) error) error {
	s, err := l.status()
	if err != nil || s == nil {
		return err
	}
	if err := l.forgeCheck(); err != nil {
		return fmt.Errorf("FORGE compatibility HOLD: %w", err)
	}
	regOld, err := l.reg.read()
	if err != nil {
		return err
	}
	if regOld != nil && !sameRegistry(regOld, &s.RegCurrent) {
		return errors.New("Chrome Native Messaging registration no longer belongs to P02.0")
	}
	expected, err := loadPayload()
	if err != nil {
		return err
	}
	t := transaction{Profile: l.profile, RegOld: regOld, RegNew: s.RegPrevious}
	for _, name := range sorted(s.Files) {
		entry := s.Files[name]
		raw, err := l.read(name)
		if err != nil {
			return err
		}
		if same(raw, entry.Before) {
			continue
		}
		if raw != nil && sha(raw) != entry.Hash && !equivalentShelf(name, raw, expected[name]) {
			if name != startup {
				return fmt.Errorf("managed file was edited; uninstall is on hold: %s", name)
			}
			entry.Before, err = removeHook(raw, entry.Before)
			if err != nil {
				return err
			}
		}
		t.Files = append(t.Files, operation{name, raw, entry.Before})
	}
	raw, err := l.read(receipt)
	if err != nil {
		return err
	}
	t.Files = append(t.Files, operation{receipt, raw, nil})
	return l.execute(t, step)
}
