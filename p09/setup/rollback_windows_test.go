//go:build windows

package main

import (
	"bytes"
	"os"
	"path/filepath"
	"testing"
)

func TestRepairRetainsOriginalAndUninstallPreservesUserEdits(t *testing.T) {
	root := t.TempDir()
	defer func() { rollback = nil; rollbackRoot = "" }()
	prior := filepath.Join(root, "extension", "old.js")
	startup := filepath.Join(root, "scripts", "userSetup.py")
	original := []byte("# user\r\nprint('keep')\r\n")
	if err := atomicWrite(prior, []byte("P08")); err != nil {
		t.Fatal(err)
	}
	if err := atomicWrite(startup, original); err != nil {
		t.Fatal(err)
	}
	if err := beginRollback(root, "old-native.json", true); err != nil {
		t.Fatal(err)
	}
	fresh := filepath.Join(root, "new.py")
	for _, p := range []string{prior, startup, fresh} {
		if err := atomicWrite(p, []byte("P09")); err != nil {
			t.Fatal(err)
		}
	}
	if err := finishRollback(); err != nil {
		t.Fatal(err)
	}
	// Repair must not replace the original P08 snapshot with P09 bytes.
	if err := beginRollback(root, "P09-native.json", true); err != nil {
		t.Fatal(err)
	}
	if err := atomicWrite(prior, []byte("P09 repaired")); err != nil {
		t.Fatal(err)
	}
	if err := finishRollback(); err != nil {
		t.Fatal(err)
	}
	state, folder := rollback, rollbackRoot
	rollback = nil
	if err := os.WriteFile(fresh, []byte("user changed this"), 0600); err != nil {
		t.Fatal(err)
	}
	if err := restoreFiles(state, folder); err != nil {
		t.Fatal(err)
	}
	got, _ := os.ReadFile(prior)
	if string(got) != "P08" {
		t.Fatalf("lost P08: %q", got)
	}
	got, _ = os.ReadFile(startup)
	if !bytes.Equal(got, original) {
		t.Fatal("startup bytes changed")
	}
	got, _ = os.ReadFile(fresh)
	if string(got) != "user changed this" {
		t.Fatal("user edit lost")
	}
	if state.RegistryPrevious != "old-native.json" {
		t.Fatal("repair overwrote prior registration")
	}
}

func TestNewOwnedFileRemovedAndMayaDeclineUnchanged(t *testing.T) {
	root := t.TempDir()
	defer func() { rollback = nil; rollbackRoot = "" }()
	startup := filepath.Join(root, "userSetup.py")
	before := []byte("# untouched\r\n")
	if err := os.WriteFile(startup, before, 0600); err != nil {
		t.Fatal(err)
	}
	if err := beginRollback(root, "", false); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(root, "owned.txt")
	if err := atomicWrite(path, []byte("P09")); err != nil {
		t.Fatal(err)
	}
	if err := finishRollback(); err != nil {
		t.Fatal(err)
	}
	state, folder := rollback, rollbackRoot
	rollback = nil
	if err := restoreFiles(state, folder); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("owned file retained")
	}
	after, _ := os.ReadFile(startup)
	if !bytes.Equal(before, after) {
		t.Fatal("declined Maya startup changed")
	}
}

func TestMayaOptInRepairAndUninstallRetainsOutsideBytes(t *testing.T) {
	root := t.TempDir()
	t.Setenv("MAYA_APP_DIR", filepath.Join(root, "maya"))
	defer func() { rollback = nil; rollbackRoot = "" }()
	for _, name := range []string{"mesh_scout_maya.py", "mesh_scout_receiver.py", "maya_convert.py", "mesh_scout_clean_topology.py", "mesh_scout_clean_blender.py", "mesh_scout_clean_maya.py"} {
		if err := atomicWrite(filepath.Join(root, "maya", name), []byte("# trusted fixture")); err != nil {
			t.Fatal(err)
		}
	}
	startup := filepath.Join(root, "maya", "2026", "scripts", "userSetup.py")
	original := []byte("# owner\r\nprint('keep')\r\n")
	if err := atomicWrite(startup, original); err != nil {
		t.Fatal(err)
	}
	if err := beginRollback(root, "", false); err != nil {
		t.Fatal(err)
	}
	if _, err := mayaInstall(root); err != nil {
		t.Fatal(err)
	}
	raw, _ := os.ReadFile(startup)
	if !bytes.Equal(raw, append(append([]byte{}, original...), []byte(mayaHook)...)) {
		t.Fatal("startup prefix changed")
	}
	if err := os.WriteFile(startup, append(raw, []byte("# later user edit\r\n")...), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := mayaInstall(root); err != nil {
		t.Fatal(err)
	}
	if err := finishRollback(); err != nil {
		t.Fatal(err)
	}
	state, folder := rollback, rollbackRoot
	rollback = nil
	if err := restoreFiles(state, folder); err != nil {
		t.Fatal(err)
	}
	raw, _ = os.ReadFile(startup)
	expected := append(append([]byte{}, original...), []byte("# later user edit\r\n")...)
	if !bytes.Equal(raw, expected) {
		t.Fatalf("lost user bytes after repair: %q", raw)
	}
}
