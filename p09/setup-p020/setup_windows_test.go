package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func isolated(t *testing.T, root string) locations {
	t.Helper()
	documents := filepath.Join(root, "Redirected Documents — QA")
	key := fmt.Sprintf(`Software\MeshScout-Installer-QA\%d-%d`, os.Getpid(), time.Now().UnixNano())
	l := locations{filepath.Join(root, "Local", "MeshScout"), filepath.Join(documents, "maya", "2026"),
		documents, registry{key}, func() error { return nil }}
	t.Cleanup(func() {
		if err := l.reg.set(nil); err != nil {
			t.Error(err)
		}
	})
	return l
}

func require(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

func readRequired(t *testing.T, l locations, name string) []byte {
	t.Helper()
	raw, err := l.read(name)
	require(t, err)
	if raw == nil {
		t.Fatalf("missing: %s", name)
	}
	return raw
}

func missing(t *testing.T, l locations, name string) {
	t.Helper()
	raw, err := l.read(name)
	require(t, err)
	if raw != nil {
		t.Fatalf("still present: %s", name)
	}
}

func TestIsolatedLifecycle(t *testing.T) {
	l := isolated(t, t.TempDir())
	p := runtimePaths{Blender: filepath.Join(l.documents, "blender.exe"), BlenderSHA: blenderPin,
		Imports: filepath.Join(l.documents, "MeshScoutImportsMaya")}
	glb := []byte("private asset retained")
	const capture = "app/imports/user-model.glb"
	const scene = "maya/scenes/user-scene.ma"
	history := []byte("# unrelated tool\r\nexisting = True\r\n")
	require(t, l.write(capture, glb))
	require(t, l.write(scene, glb))
	require(t, l.write(startup, history))
	require(t, l.install(p, nil))
	if !bytes.HasPrefix(readRequired(t, l, startup), history) {
		t.Fatal("original userSetup bytes changed")
	}
	token := readRequired(t, l, pairPath)
	var generated pair
	require(t, json.Unmarshal(token, &generated))
	if generated.Origin != extensionOrigin || !validToken.MatchString(generated.Token) {
		t.Fatal("invalid new pairing")
	}
	stateBefore := readRequired(t, l, receipt)
	expected, err := loadPayload()
	require(t, err)
	for name, want := range expected {
		if !same(readRequired(t, l, name), want) {
			t.Fatalf("payload mismatch: %s", name)
		}
	}
	host, err := l.reg.read()
	require(t, err)
	native, err := l.target(hostManifest)
	require(t, err)
	if !sameRegistry(host, &native) {
		t.Fatal("private HKCU registration was not applied")
	}
	require(t, l.install(p, func(name string) error { return fmt.Errorf("reinstall attempted write to %s", name) }))
	if !same(stateBefore, readRequired(t, l, receipt)) {
		t.Fatal("idempotent repeat changed receipt")
	}
	const removed = "app/extension/background.js"
	require(t, l.write(removed, nil))
	require(t, l.reg.set(nil))
	require(t, l.install(p, nil))
	if !same(token, readRequired(t, l, pairPath)) || !same(expected[removed], readRequired(t, l, removed)) {
		t.Fatal("repair failed to restore an owned file or changed pairing")
	}
	edited := append(readRequired(t, l, startup), []byte("# user edited after install\r\n")...)
	require(t, l.write(startup, edited))
	require(t, l.uninstall(nil))
	for name := range expected {
		missing(t, l, name)
	}
	for _, name := range []string{receipt, config, hostManifest, pairPath, journal} {
		missing(t, l, name)
	}
	if got := readRequired(t, l, startup); !same(got, append(history, []byte("# user edited after install\r\n")...)) {
		t.Fatal("uninstall lost userSetup content")
	}
	if !same(readRequired(t, l, capture), glb) || !same(readRequired(t, l, scene), glb) {
		t.Fatal("uninstall affected user assets")
	}
	host, err = l.reg.read()
	require(t, err)
	if host != nil {
		t.Fatal("removed host remains registered")
	}
	require(t, l.install(p, nil))
	if same(token, readRequired(t, l, pairPath)) {
		t.Fatal("new installation reused a removed credential")
	}
	require(t, l.uninstall(nil))
}

func TestRollbackAndConflicts(t *testing.T) {
	l := isolated(t, t.TempDir())
	original := []byte("# custom startup\n")
	require(t, l.write(startup, original))
	p := runtimePaths{}
	for _, reason := range []string{"Maya running", "Receiver port occupied"} {
		l.cold = func() error { return errors.New(reason) }
		if err := l.install(p, nil); err == nil || !strings.Contains(err.Error(), reason) {
			t.Fatalf("cold HOLD missing: %v", err)
		}
		missing(t, l, journal)
		missing(t, l, receipt)
	}
	l.cold = func() error { return nil }
	count := 0
	err := l.install(p, func(_ string) error {
		count++
		if count == 8 {
			return errors.New("injected write failure")
		}
		return nil
	})
	if err == nil || !strings.Contains(err.Error(), "Previous files and registration restored") {
		t.Fatal(err)
	}
	missing(t, l, pairPath)
	missing(t, l, journal)
	missing(t, l, receipt)
	if !same(original, readRequired(t, l, startup)) {
		t.Fatal("automatic rollback changed the old startup")
	}
	before := []byte("# distinct user data\n")
	const browser = "app/extension/background.js"
	require(t, l.write(browser, before))
	if err := l.install(p, nil); err == nil || !strings.Contains(err.Error(), browser) {
		t.Fatal("different existing component not held", err)
	}
	require(t, l.write(browser, nil))
	external := "D:\\Custom\\native-host.json"
	require(t, l.reg.set(&external))
	if err := l.install(p, nil); err == nil || !strings.Contains(err.Error(), "host already") {
		t.Fatal("foreign native registration not held", err)
	}
	require(t, l.reg.set(nil))
	forge := filepath.Join(filepath.Dir(l.app), "FORGE")
	require(t, os.MkdirAll(forge, 0700))
	if err := l.install(p, nil); err == nil || !strings.Contains(err.Error(), "FORGE compatibility HOLD") {
		t.Fatal("unqualified FORGE not held", err)
	}
}

func TestInterruptedJournal(t *testing.T) {
	l := isolated(t, t.TempDir())
	expected, err := loadPayload()
	require(t, err)
	const file = "app/extension/background.js"
	next := expected[file]
	host := filepath.Join(l.app, "config", "native-host-p020.json")
	tx := transaction{Profile: l.profile, RegNew: &host, Files: []operation{{file, nil, next}}}
	require(t, l.write(journal, jsonData(tx)))
	require(t, l.write(file, next))
	require(t, l.reg.set(&host))
	edited := []byte("external edit")
	require(t, l.write(file, edited))
	if _, err := l.recover(); err == nil || !strings.Contains(err.Error(), "was edited") {
		t.Fatal("recovery failed to preserve an external edit", err)
	}
	if !same(readRequired(t, l, file), edited) {
		t.Fatal("external edit lost")
	}
	require(t, l.write(file, next))
	found, err := l.recover()
	require(t, err)
	if !found {
		t.Fatal("interrupted setup was not recovered")
	}
	missing(t, l, journal)
	missing(t, l, file)
	current, err := l.reg.read()
	require(t, err)
	if current != nil {
		t.Fatal("recovery left new native host active")
	}
}

func TestOverlayKeepsExistingReceiverChromeAndRollback(t *testing.T) {
	l := isolated(t, t.TempDir())
	payload, err := loadPayload()
	require(t, err)
	pinned := map[string][]byte{
		pairPath:                      jsonData(map[string]string{"origin": extensionOrigin, "token": strings.Repeat("a", 43)}),
		"app/extension/popup.html":    []byte("installed extension may have different setup controls"),
		"app/setup-p020/receipt.json": []byte("previous setup data retained by P02.1"),
	}
	for name, raw := range payload {
		if strings.HasPrefix(name, "app/workbench/P01.9-Artist-RC/") || strings.HasPrefix(name, "maya/scripts/") {
			pinned[name] = raw
		}
	}
	for name, raw := range pinned {
		require(t, l.write(name, raw))
	}
	before := []byte("# other studio tools\r\n" + oldHook + "\n# existing Maya preferences\r\n")
	require(t, l.write(startup, before))
	native := filepath.Join(l.app, "config", "native-host.json")
	require(t, l.reg.set(&native))
	require(t, l.install(runtimePaths{}, nil))
	installed := readRequired(t, l, startup)
	if !bytes.HasPrefix(installed, before) || !bytes.Contains(installed, hookFor(installed, addonHook)) {
		t.Fatal("overlay changed the approved Receiver hook or failed to add its own")
	}
	s, err := l.status()
	require(t, err)
	if s == nil || !s.Overlay {
		t.Fatal("existing workbench was not treated as an overlay")
	}
	for _, name := range sorted(payload) {
		if strings.HasPrefix(name, addonPrefix) && !same(payload[name], readRequired(t, l, name)) {
			t.Fatal("overlay payload failed verification", name)
		}
	}
	unrelated := []byte("# user edited while P02.1 installed\r\n")
	require(t, l.write(startup, append(installed, unrelated...)))
	require(t, l.uninstall(nil))
	if !same(readRequired(t, l, startup), append(before, unrelated...)) {
		t.Fatal("the P01.9 Receiver hook and external edits were not restored")
	}
	for name, raw := range pinned {
		if !same(raw, readRequired(t, l, name)) {
			t.Fatalf("overlay changed retained file %s", name)
		}
	}
	host, err := l.reg.read()
	require(t, err)
	if !sameRegistry(host, &native) {
		t.Fatal("overlay changed the existing native host")
	}
	missing(t, l, addonPrefix+"startup.py")
}

func TestOccupiedPort(t *testing.T) {
	s, err := net.Listen("tcp4", "127.0.0.1:0")
	require(t, err)
	defer s.Close()
	_, port, err := net.SplitHostPort(s.Addr().String())
	require(t, err)
	if err := openPort(port); err == nil {
		t.Fatal("port check accepted a running listener")
	}
}

func TestActualPrerequisitesAndStage(t *testing.T) {
	root := os.Getenv("MESHSCOUT_P020_QA_STAGE")
	if root == "" {
		t.Skip("real application paths and a fresh isolated destination are optional")
	}
	require(t, os.Mkdir(root, 0700))
	l := isolated(t, root)
	o := parameters{maya: os.Getenv("MESHSCOUT_P020_QA_MAYA"), blender: os.Getenv("MESHSCOUT_P020_QA_BLENDER")}
	paths, issues := detectRequirements(o, l)
	require(t, errors.Join(issues...))
	if paths.Maya == "" || paths.Chrome == "" || paths.Blender == "" {
		t.Fatal("real prerequisites were not resolved")
	}
	require(t, l.install(paths, nil))
}

func TestMaintenanceAfterMayaSavedShelves(t *testing.T) {
	root := os.Getenv("MESHSCOUT_P020_QA_SAVED_PROFILE")
	if root == "" {
		t.Skip("requires the isolated Maya test to save both generated shelves")
	}
	l := isolated(t, root)
	receipt, err := l.status()
	require(t, err)
	if receipt == nil || !strings.HasPrefix(filepath.Base(root), "maya-stage-") {
		t.Fatal("expected a private installer staging receipt")
	}
	files := []string{"maya/prefs/shelves/shelf_MeshScout_Repair.mel", "maya/prefs/shelves/shelf_MeshScout_QuadsV2.mel"}
	for _, name := range files {
		raw := readRequired(t, l, name)
		if !equivalentShelf(name, raw) || equivalentShelf(name, bytes.ReplaceAll(raw, []byte("-width 35"), []byte("-width 40"))) {
			t.Fatalf("unexpected Maya serialization or edited shelf accepted: %s", name)
		}
	}
	var p runtimePaths
	require(t, json.Unmarshal(readRequired(t, l, config), &p))
	require(t, l.install(p, nil))
	require(t, l.uninstall(nil))
	for _, name := range files {
		missing(t, l, name)
	}
	if _, err := os.Stat(filepath.Join(l.app, "p013-jobs")); err != nil {
		t.Fatalf("generated Maya results directory was not retained: %v", err)
	}
}
