//go:build windows

package main

import (
	"bytes"
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// Opt-in: production installer engine + real Blender extension CLI, with every
// profile/root redirected and only a dummy HKCU key. Never invokes Setup main/UI.
func TestOwnedProfileInstallRepairRollback(t *testing.T) {
	blender := os.Getenv("MESHSCOUT_REAL_BLENDER_QA")
	if blender == "" {
		t.Skip("opt-in real Blender QA executable required")
	}
	for _, fault := range []bool{false, true} {
		t.Run(map[bool]string{false: "fresh-repair-restore", true: "interrupted-maya-stage"}[fault], func(t *testing.T) {
			base := t.TempDir()
			t.Setenv("LOCALAPPDATA", filepath.Join(base, "local"))
			t.Setenv("APPDATA", filepath.Join(base, "roaming"))
			t.Setenv("USERPROFILE", filepath.Join(base, "home"))
			t.Setenv("MAYA_APP_DIR", filepath.Join(base, "maya-profile"))
			t.Setenv("MESHSCOUT_BLENDER_EXE", blender)
			t.Setenv("BLENDER_USER_CONFIG", filepath.Join(base, "roaming", "Blender Foundation", "Blender", "5.2", "config"))
			t.Setenv("BLENDER_USER_RESOURCES", "")
			for _, variable := range []string{"LOCALAPPDATA", "APPDATA", "USERPROFILE", "MAYA_APP_DIR", "BLENDER_USER_CONFIG"} {
				if fault && variable == "MAYA_APP_DIR" {
					continue
				}
				if err := os.MkdirAll(os.Getenv(variable), 0700); err != nil {
					t.Fatal(err)
				}
			}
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
			root := filepath.Join(os.Getenv("LOCALAPPDATA"), "MeshScout")
			startup := filepath.Join(os.Getenv("MAYA_APP_DIR"), "2026", "scripts", "userSetup.py")
			legacyBridge := filepath.Join(os.Getenv("MAYA_APP_DIR"), "2026", "scripts", "mesh_scout_maya.py")
			var priorPrefs []byte
			original := []byte("# synthetic prior QA startup\r\n")
			if !fault {
				if err := atomicWrite(startup, original); err != nil {
					t.Fatal(err)
				}
				if err := atomicWrite(legacyBridge, []byte("# previous QA bridge")); err != nil {
					t.Fatal(err)
				}
				// Construct a valid earlier QA preference file in real Blender.
				if _, err := runHidden(ctx, blender, "--background", "--factory-startup", "--disable-autoexec", "--python-expr", "import bpy; bpy.context.preferences.view.show_splash=False; bpy.ops.wm.save_userpref()"); err != nil {
					t.Fatal(err)
				}
				var err error
				priorPrefs, err = os.ReadFile(filepath.Join(configDir(), "userpref.blend"))
				if err != nil {
					t.Fatal(err)
				}
			} else {
				// A file in place of the profile causes a deterministic late-stage
				// failure after unpack/native registration, before Blender is run.
				if err := atomicWrite(os.Getenv("MAYA_APP_DIR"), []byte("block profile creation")); err != nil {
					t.Fatal(err)
				}
			}
			beforePair := pair{Origin: "chrome-extension://" + extensionID, Token: strings.Repeat("Q", 40)}
			if err := writeJSON(filepath.Join(configDir(), "mesh-scout-pair.json"), beforePair); err != nil {
				t.Fatal(err)
			}
			pairBytes, _ := os.ReadFile(filepath.Join(configDir(), "mesh-scout-pair.json"))
			prior := filepath.Join(root, "extension", "popup.js")
			if err := atomicWrite(prior, []byte("previous QA version")); err != nil {
				t.Fatal(err)
			}
			summary, err := performInstall(true)
			for _, line := range logLines {
				t.Log(strings.ReplaceAll(line, base, "$QA_SETUP_ROOT"))
			}
			logLines = nil
			if fault {
				if err == nil {
					t.Fatal("injected late failure was ignored")
				}
				rollback = nil
			} else {
				if err != nil {
					t.Fatal(err)
				}
				if !strings.Contains(summary, "official Blender extension CLI") {
					t.Fatalf("real Blender CLI did not install: %s", summary)
				}
				for _, name := range []string{"mesh_scout_maya.py", "mesh_scout_receiver.py", "maya_convert.py", "mesh_scout_clean_topology.py", "mesh_scout_clean_blender.py", "mesh_scout_clean_maya.py"} {
					a, e := os.ReadFile(filepath.Join(root, "maya", name))
					if e != nil {
						t.Fatal(e)
					}
					b, e := os.ReadFile(filepath.Join(os.Getenv("MAYA_APP_DIR"), "2026", "scripts", name))
					if e != nil || !bytes.Equal(a, b) {
						t.Fatal("mixed Maya cohort")
					}
				}
				if _, err = performInstall(true); err != nil {
					t.Fatalf("repair: %v", err)
				}
			}
			if err := uninstallP09(); err != nil {
				t.Fatal(err)
			}
			raw, _ := os.ReadFile(prior)
			if string(raw) != "previous QA version" {
				t.Fatal("prior extension not restored")
			}
			raw, _ = os.ReadFile(filepath.Join(configDir(), "mesh-scout-pair.json"))
			if !bytes.Equal(raw, pairBytes) {
				t.Fatal("pair rotated/lost")
			}
			if !fault {
				raw, _ = os.ReadFile(startup)
				if !bytes.Equal(raw, original) {
					t.Fatal("prior startup bytes changed")
				}
				raw, _ = os.ReadFile(legacyBridge)
				if string(raw) != "# previous QA bridge" {
					t.Fatal("prior Maya bridge lost")
				}
				raw, _ = os.ReadFile(filepath.Join(configDir(), "userpref.blend"))
				if !bytes.Equal(raw, priorPrefs) {
					t.Fatal("prior Blender preferences changed")
				}
				if _, err := os.Stat(filepath.Join(os.Getenv("MAYA_APP_DIR"), "2026", "scripts", "mesh_scout_clean_maya.py")); !os.IsNotExist(err) {
					t.Fatal("absent helper not restored")
				}
			}
			if _, exists, err := readNativeRegistration(); err != nil || exists {
				t.Fatal("dummy registration not restored")
			}
		})
	}
}
