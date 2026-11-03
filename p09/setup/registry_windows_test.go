//go:build windows

package main

import (
	"context"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestNativeRegistrationAndRollbackOnRealWindowsHKCU(t *testing.T) {
	for _, existed := range []bool{false, true} {
		t.Run(map[bool]string{false: "new-install", true: "existing-P08"}[existed], func(t *testing.T) {
			base := t.TempDir()
			t.Setenv("LOCALAPPDATA", base)
			oldKey := regPath
			regPath = `HKCU\Software\MeshScoutP09QA\` + filepath.Base(base)
			ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
			defer cancel()
			defer func() {
				_, _ = runHidden(ctx, "reg.exe", "DELETE", regPath, "/f")
				regPath = oldKey
				rollback = nil
				rollbackRoot = ""
			}()
			root := filepath.Join(base, "MeshScout")
			previous := filepath.Join(base, "P08-native.json")
			if existed {
				if _, err := runHidden(ctx, "reg.exe", "ADD", regPath, "/ve", "/t", "REG_SZ", "/d", previous, "/f"); err != nil {
					t.Fatal(err)
				}
			}
			got, had, err := readNativeRegistration()
			if err != nil {
				t.Fatal(err)
			}
			if had != existed {
				t.Fatal("wrong initial registration state")
			}
			if err = beginRollback(root, got, had); err != nil {
				t.Fatal(err)
			}
			if err = registerNativeHost(root); err != nil {
				t.Fatal(err)
			}
			if err = finishRollback(); err != nil {
				t.Fatal(err)
			}
			rollback = nil
			got, had, err = readNativeRegistration()
			if err != nil || !had || got != filepath.Join(root, "config", "native-host.json") {
				t.Fatalf("registration failed: %q %v", got, err)
			}
			if err = uninstallP09(); err != nil {
				t.Fatal(err)
			}
			got, had, err = readNativeRegistration()
			if err != nil || had != existed || (existed && got != previous) {
				t.Fatalf("prior registration not restored: %q %v", got, err)
			}
			if _, err = os.Stat(filepath.Join(root, "config", "native-host.json")); !os.IsNotExist(err) {
				t.Fatal("new P09 manifest retained")
			}
		})
	}
}
