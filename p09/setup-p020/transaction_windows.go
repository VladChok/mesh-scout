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

const journal = "app/setup-p021/pending.json"
const oldHook = "\n# >>> MeshScout P09 approved Maya Bridge\nimport maya.utils as _ms_utils\n_ms_utils.executeDeferred('import mesh_scout_maya; mesh_scout_maya.start()')\n# <<< MeshScout P09\n"
const addonHook = "\n# >>> MeshScout P021 approved After Import\nimport maya.utils as _meshscout_p021_utils\n_meshscout_p021_utils.executeDeferred(\"import os, runpy; runpy.run_path(os.path.join(os.environ['LOCALAPPDATA'], 'MeshScout', 'workbench', 'P02.1', 'startup.py'))['start']()\")\n# <<< MeshScout P021\n"

type ownedFile struct {
	Before []byte
	Hash   string
}

type state struct {
	Profile     string
	Files       map[string]ownedFile
	RegPrevious *string
	RegCurrent  string
	Overlay     bool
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
	if err := json.Unmarshal(raw, &result); err != nil || result.Files == nil || (!result.Overlay && result.RegCurrent == "") {
		return nil, errors.New("the P02.1 maintenance receipt is incomplete")
	}
	if !strings.EqualFold(result.Profile, l.profile) {
		return nil, fmt.Errorf("P02.1 ownership belongs to the Maya profile %s", result.Profile)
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

func hasApprovedHook(raw []byte, value string) bool {
	// Some Maya profiles have a pre-existing CRLF userSetup and a managed
	// hook appended with LF. Normalize only the comparison, never the file.
	normalized := bytes.ReplaceAll(raw, []byte("\r\n"), []byte("\n"))
	return bytes.Count(normalized, []byte(value)) == 1
}

func receiverHook(raw []byte) ([]byte, error) {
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

func startHook(raw []byte, overlay bool) ([]byte, error) {
	base := raw
	var err error
	if overlay {
		if !hasApprovedHook(raw, hook) && !hasApprovedHook(raw, oldHook) {
			return nil, errors.New("existing Receiver startup uses an unrecognised hook")
		}
	} else {
		base, err = receiverHook(raw)
		if err != nil {
			return nil, err
		}
	}
	block := hookFor(base, addonHook)
	if bytes.Count(base, block) == 1 {
		return base, nil
	}
	if bytes.Contains(base, []byte("MeshScout P021")) {
		return nil, errors.New("the After Import startup marker was edited")
	}
	return append(bytes.Clone(base), block...), nil
}

func removeHook(raw, baseline []byte) ([]byte, error) {
	addon := hookFor(raw, addonHook)
	if bytes.Count(raw, addon) != 1 {
		return nil, errors.New("the After Import startup hook was edited and needs review")
	}
	raw = bytes.Replace(raw, addon, nil, 1)
	if hasApprovedHook(baseline, hook) ||
		(hasApprovedHook(baseline, oldHook) && hasApprovedHook(raw, oldHook)) {
		return raw, nil
	}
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

func equivalentShelf(name string, raw []byte) bool {
	// Maya 2026.3 expands its shelves the first time it saves preferences.
	// Recognize that serialization while holding if the artist changed anything.
	pins := map[string]string{
		"maya/prefs/shelves/shelf_MeshScout_Repair.mel":  "6559332f617e096c43eb0c98058b3a1e3b9c3e47d8c08a4bcf1a3469fc71ec89",
		"maya/prefs/shelves/shelf_MeshScout_QuadsV2.mel": "deca493615a9aecc980dbeca893b163e6e7ade807b5501c84be29c2f77efb20d",
	}
	expected, ok := pins[name]
	if !ok || len(raw) > 8192 {
		return false
	}
	lines := bytes.Split(raw, []byte("\n"))
	for i, line := range lines {
		lines[i] = bytes.TrimRight(line, " \t\r")
	}
	return sha(bytes.Join(lines, []byte("\n"))) == expected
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
	overlay := oldState != nil && oldState.Overlay
	if oldState == nil || overlay {
		overlay, err = l.existingBaseline(candidate)
		if err != nil {
			return err
		}
		if oldState != nil && !overlay {
			return errors.New("the previous Mesh Scout baseline is missing")
		}
	}
	if overlay {
		for name := range candidate {
			if !strings.HasPrefix(name, addonPrefix) {
				delete(candidate, name)
			}
		}
		return l.planInstall(candidate, oldState, regOld, regOld, true, step)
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
	if oldState != nil {
		if regOld != nil && !sameRegistry(regOld, &oldState.RegCurrent) {
			return errors.New("another Chrome Native Messaging host now uses the Mesh Scout name")
		}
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
	return l.planInstall(candidate, oldState, regOld, &native, false, step)
}

func (l locations) existingBaseline(candidate map[string][]byte) (bool, error) {
	previous, err := l.read("app/workbench/P01.9-Artist-RC/README.md")
	if err != nil || previous == nil {
		return false, err
	}
	for _, name := range sorted(candidate) {
		if !strings.HasPrefix(name, "app/workbench/P01.9-Artist-RC/") && !strings.HasPrefix(name, "maya/scripts/") {
			continue
		}
		raw, err := l.read(name)
		if err != nil || !same(raw, candidate[name]) {
			return false, fmt.Errorf("the existing Mesh Scout baseline differs: %s", name)
		}
	}
	pairing, err := l.read(pairPath)
	var value pair
	if err != nil || json.Unmarshal(pairing, &value) != nil || value.Origin != extensionOrigin ||
		!validToken.MatchString(value.Token) {
		return false, errors.New("the existing Mesh Scout pairing is unavailable")
	}
	return true, nil
}

func (l locations) planInstall(candidate map[string][]byte, oldState *state, regOld, regNew *string,
	overlay bool, step func(string) error) error {
	s := state{Profile: l.profile, Files: map[string]ownedFile{}, RegPrevious: regOld, Overlay: overlay}
	if regNew != nil {
		s.RegCurrent = *regNew
	}
	if oldState != nil {
		s = *oldState
	}
	setup, err := l.read(startup)
	if err != nil {
		return err
	}
	candidate[startup], err = startHook(setup, overlay)
	if err != nil {
		return err
	}
	t := transaction{Profile: l.profile, RegOld: regOld, RegNew: regNew}
	for _, name := range sorted(candidate) {
		target := candidate[name]
		raw, err := l.read(name)
		if err != nil {
			return err
		}
		if same(raw, target) || equivalentShelf(name, raw) {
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
	if !s.Overlay && regOld != nil && !sameRegistry(regOld, &s.RegCurrent) {
		return errors.New("Chrome Native Messaging registration no longer belongs to P02.1")
	}
	regNew := s.RegPrevious
	if s.Overlay {
		regNew = regOld
	}
	t := transaction{Profile: l.profile, RegOld: regOld, RegNew: regNew}
	for _, name := range sorted(s.Files) {
		entry := s.Files[name]
		raw, err := l.read(name)
		if err != nil {
			return err
		}
		if same(raw, entry.Before) {
			continue
		}
		if raw != nil && sha(raw) != entry.Hash && !equivalentShelf(name, raw) {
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
