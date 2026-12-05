package main

import (
	"archive/zip"
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	_ "embed"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"syscall"
)

//go:embed embedded.zip
var archive []byte

//go:embed stable/baseline.json
var baselineJSON []byte

const extensionOrigin = "chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi"
const hostManifest = "app/config/native-host-p020.json"
const config = "app/config/setup-p020.json"
const pairPath = "app/config/pair.json"
const startup = "maya/scripts/userSetup.py"
const receipt = "app/setup-p021/receipt.json"
const addonPrefix = "app/workbench/P02.1/"
const hook = "\n# >>> MeshScout P020 approved Maya Bridge\nimport maya.utils as _meshscout_p020_utils\n_meshscout_p020_utils.executeDeferred(\"import os, runpy; runpy.run_path(os.path.join(os.environ['LOCALAPPDATA'], 'MeshScout', 'workbench', 'p020_startup.py'))['start']()\")\n# <<< MeshScout P020\n"

var validToken = regexp.MustCompile(`^[A-Za-z0-9_-]{32,128}$`)
var pathComponent = regexp.MustCompile(`^[A-Za-z0-9_ .@+()\[\]-]+$`)

type parameters struct {
	maya, chrome, blender, profile string
}

type locations struct {
	app, profile, documents string
	reg                     registry
	cold                    func() error
}

func locate(o parameters) (locations, error) {
	local := os.Getenv("LOCALAPPDATA")
	if !filepath.IsAbs(local) {
		return locations{}, errors.New("Windows LOCALAPPDATA is unavailable")
	}
	documents, err := documentsPath()
	if err != nil {
		return locations{}, err
	}
	appDir := o.profile
	if appDir == "" {
		appDir = os.Getenv("MAYA_APP_DIR")
	}
	if appDir == "" {
		appDir = filepath.Join(documents, "maya")
	}
	if !filepath.IsAbs(appDir) {
		return locations{}, errors.New("choose the full Maya preferences root (the folder containing 2026)")
	}
	return locations{filepath.Join(local, "MeshScout"), filepath.Join(appDir, "2026"), documents,
		registry{nativeKey}, coldMaya}, nil
}

type runtimePaths struct {
	Maya        string `json:"maya"`
	Chrome      string `json:"chrome"`
	Blender     string `json:"blender"`
	BlenderSHA  string `json:"blender_sha256"`
	MayaScripts string `json:"maya_scripts"`
	Imports     string `json:"imports"`
}

type compatibilityPins struct {
	Receiver  map[string]string `json:"receiver"`
	Companion map[string]string `json:"companion"`
	Forge     string            `json:"forge_release_manifest_sha256"`
}

func sha(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}

func fileSHA(name string) (string, error) {
	f, err := os.Open(name)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func jsonData(v any) []byte {
	data, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		panic(err) // Only known JSON types are persisted here.
	}
	return append(data, '\n')
}

func loadPayload() (map[string][]byte, error) {
	reader, err := zip.NewReader(bytes.NewReader(archive), int64(len(archive)))
	if err != nil {
		return nil, err
	}
	files := map[string][]byte{}
	for _, f := range reader.File {
		if _, seen := files[strings.ToLower(f.Name)]; seen ||
			!f.Mode().IsRegular() || f.UncompressedSize64 > 32<<20 {
			return nil, fmt.Errorf("invalid payload member %q", f.Name)
		}
		if f.Name != "manifest.json" && !validMember(f.Name) {
			return nil, fmt.Errorf("unsafe payload member %q", f.Name)
		}
		r, err := f.Open()
		if err != nil {
			return nil, err
		}
		raw, err := io.ReadAll(io.LimitReader(r, (32<<20)+1))
		r.Close()
		if err != nil || len(raw) != int(f.UncompressedSize64) {
			return nil, fmt.Errorf("unreadable payload member %q", f.Name)
		}
		files[strings.ToLower(f.Name)] = raw
	}
	var hashes map[string]string
	if err = json.Unmarshal(files["manifest.json"], &hashes); err != nil || len(hashes)+1 != len(files) {
		return nil, errors.New("embedded checksum listing is damaged")
	}
	result := make(map[string][]byte, len(hashes))
	for name, expected := range hashes {
		raw, ok := files[strings.ToLower(name)]
		if !ok || sha(raw) != expected {
			return nil, fmt.Errorf("embedded checksum mismatch: %s", name)
		}
		result[name] = raw
	}
	return result, nil
}

func validMember(name string) bool {
	folder, _, ok := strings.Cut(name, "/")
	if !ok || (folder != "app" && folder != "maya") || path.Clean(name) != name {
		return false
	}
	for _, part := range strings.Split(name, "/") {
		if part == "." || part == ".." || strings.HasSuffix(part, ".") ||
			strings.HasSuffix(part, " ") || !pathComponent.MatchString(part) {
			return false
		}
		base, _, _ := strings.Cut(strings.ToUpper(part), ".")
		if base == "CON" || base == "PRN" || base == "AUX" || base == "NUL" ||
			(len(base) == 4 && (strings.HasPrefix(base, "COM") || strings.HasPrefix(base, "LPT")) &&
				base[3] >= '0' && base[3] <= '9') {
			return false
		}
	}
	return true
}

func checkedPath(root, relative string) (string, error) {
	if !filepath.IsAbs(root) {
		return "", errors.New("setup root is not absolute")
	}
	// Check the roots and every parent. Existing junctions and other reparse
	// points can redirect writes, so require the actual resolved folder.
	p := filepath.Join(root, filepath.FromSlash(relative))
	for current := p; ; current = filepath.Dir(current) {
		info, err := os.Lstat(current)
		if err == nil {
			if data, ok := info.Sys().(*syscall.Win32FileAttributeData); info.Mode()&fs.ModeSymlink != 0 ||
				(ok && data.FileAttributes&syscall.FILE_ATTRIBUTE_REPARSE_POINT != 0) {
				return "", fmt.Errorf("setup path is a Windows reparse point: %s", current)
			}
		} else if !errors.Is(err, os.ErrNotExist) {
			return "", err
		}
		if filepath.Dir(current) == current {
			break
		}
	}
	return p, nil
}

func (l locations) target(name string) (string, error) {
	if !validMember(name) {
		return "", fmt.Errorf("unexpected target '%s'", name)
	}
	root, rel, _ := strings.Cut(name, "/")
	if root == "maya" {
		return checkedPath(l.profile, rel)
	}
	return checkedPath(l.app, rel)
}

func (l locations) read(name string) ([]byte, error) {
	file, err := l.target(name)
	if err != nil {
		return nil, err
	}
	f, err := os.Open(file)
	if errors.Is(err, os.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	defer f.Close()
	stat, err := f.Stat()
	if err != nil {
		return nil, err
	}
	if !stat.Mode().IsRegular() || stat.Size() > 48<<20 {
		return nil, fmt.Errorf("unexpected file type or size: %s", file)
	}
	return io.ReadAll(f)
}

func uniquePath(label, override, executable string, candidates []string,
	validate func(string) bool) (string, error) {
	if override != "" {
		resolved, err := filepath.Abs(override)
		if err == nil && regularExe(resolved, executable) && validate(resolved) {
			return resolved, nil
		}
		return "", fmt.Errorf("%s: the selected %s is unsupported or inaccessible", label, executable)
	}
	var found []string
	dedup := map[string]bool{}
	for _, candidate := range candidates {
		key := strings.ToLower(filepath.Clean(candidate))
		if dedup[key] || !regularExe(candidate, executable) || !validate(candidate) {
			continue
		}
		dedup[key] = true
		found = append(found, candidate)
	}
	switch len(found) {
	case 0:
		return "", fmt.Errorf("%s was not found. Install it or select %s in Setup", label, executable)
	case 1:
		return found[0], nil
	default:
		return "", fmt.Errorf("multiple %s installations found. Use Choose %s", label, executable)
	}
}

func executableLocations(bin string) []string {
	var found []string
	for _, hive := range []syscall.Handle{syscall.HKEY_CURRENT_USER, syscall.HKEY_LOCAL_MACHINE} {
		for _, view := range []uint32{view32, view64} {
			if p, err := readRegistry(hive, `Software\Microsoft\Windows\CurrentVersion\App Paths\`+bin, "", view); err == nil && p != nil {
				found = append(found, strings.Trim(*p, "\""))
			}
		}
	}
	if p, err := exec.LookPath(bin); err == nil {
		found = append(found, p)
	}
	return found
}

func detectRequirements(o parameters, l locations) (runtimePaths, []error) {
	var result runtimePaths
	var issues []error
	if raw, _ := l.read(config); raw != nil {
		_ = json.Unmarshal(raw, &result)
	}
	if o.maya == "" {
		o.maya = result.Maya
	}
	if o.chrome == "" {
		o.chrome = result.Chrome
	}
	if o.blender == "" {
		o.blender = result.Blender
	}
	maya, chrome, blender := executableLocations("maya.exe"), executableLocations("chrome.exe"), executableLocations("blender.exe")
	for _, hive := range []syscall.Handle{syscall.HKEY_CURRENT_USER, syscall.HKEY_LOCAL_MACHINE} {
		for _, view := range []uint32{view32, view64} {
			if value, _ := readRegistry(hive, `Software\Autodesk\Maya\2026\Setup\InstallPath`, "MAYA_INSTALL_LOCATION", view); value != nil {
				maya = append(maya, filepath.Join(*value, "bin", "maya.exe"))
			}
		}
	}
	for _, variable := range []string{"ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"} {
		if base := os.Getenv(variable); base != "" {
			maya = append(maya, filepath.Join(base, "Autodesk", "Maya2026", "bin", "maya.exe"))
			chrome = append(chrome, filepath.Join(base, "Google", "Chrome", "Application", "chrome.exe"))
			blender = append(blender, filepath.Join(base, "Blender Foundation", "Blender 5.3", "blender.exe"))
		}
	}
	if exe := os.Getenv("MESHSCOUT_BLENDER_EXE"); exe != "" {
		blender = append(blender, exe)
	}
	if custom := os.Getenv("MAYA_LOCATION"); custom != "" {
		maya = append(maya, filepath.Join(custom, "bin", "maya.exe"))
	}
	for _, hive := range []syscall.Handle{syscall.HKEY_CURRENT_USER, syscall.HKEY_LOCAL_MACHINE} {
		for _, name := range []string{"SteamPath", "InstallPath"} {
			if steam, _ := readRegistry(hive, `Software\Valve\Steam`, name, view32); steam != nil {
				blender = append(blender, filepath.Join(*steam, "steamapps", "common", "Blender", "blender.exe"))
				// The primary Steam folder and redirected Steam libraries use the same layout.
				if list, err := os.ReadFile(filepath.Join(*steam, "steamapps", "libraryfolders.vdf")); err == nil && len(list) < 1<<20 {
					for _, match := range regexp.MustCompile(`(?m)"path"\s+"([^"]+)"`).FindAllSubmatch(list, -1) {
						dir := strings.ReplaceAll(string(match[1]), `\\`, `\`)
						blender = append(blender, filepath.Join(dir, "steamapps", "common", "Blender", "blender.exe"))
					}
				}
			}
		}
	}
	if exe, err := os.Executable(); err == nil {
		blender = append(blender, filepath.Join(filepath.Dir(exe), "blender-5.3.0-windows-x64", "blender.exe"))
	}
	var err error
	result.Maya, err = uniquePath("Maya 2026.3", o.maya, "maya.exe", maya, func(p string) bool {
		v, err := readVersion(p)
		return err == nil && v[0] == 26 && v[1] == 3 && regularExe(filepath.Join(filepath.Dir(p), "mayapy.exe"), "mayapy.exe")
	})
	if err != nil {
		issues = append(issues, err)
	}
	result.Chrome, err = uniquePath("Google Chrome", o.chrome, "chrome.exe", chrome, func(p string) bool {
		v, err := readVersion(p)
		return err == nil && v[0] >= 120
	})
	if err != nil {
		issues = append(issues, err)
	}
	result.Blender, err = uniquePath("pinned Blender 5.3.0 converter", o.blender, "blender.exe", blender, func(p string) bool {
		h, err := fileSHA(p)
		if err != nil || h != blenderPin {
			return false
		}
		info, err := os.Stat(filepath.Join(filepath.Dir(p), "5.3", "scripts"))
		return err == nil && info.IsDir()
	})
	if err != nil {
		issues = append(issues, err)
	}
	result.BlenderSHA = blenderPin
	result.MayaScripts = filepath.Join(l.profile, "scripts")
	result.Imports = filepath.Join(l.documents, "MeshScoutImportsMaya")
	return result, issues
}

func (l locations) forgeCheck() error {
	var pins compatibilityPins
	if err := json.Unmarshal(baselineJSON, &pins); err != nil {
		return err
	}
	local := filepath.Dir(l.app)
	manifest := filepath.Join(local, "FORGE", "releases", "2.2.2-rc.1", "manifest.json")
	root := filepath.Join(l.app, "forge-p044", "p04")
	forge := filepath.Join(local, "FORGE")
	found := false
	for _, dir := range []string{forge, filepath.Dir(root), filepath.Join(l.app, "forge-p04")} {
		if _, err := os.Stat(dir); err == nil {
			found = true
		} else if !errors.Is(err, os.ErrNotExist) {
			return err
		}
	}
	if !found {
		return nil
	}
	var info struct {
		Active struct {
			Version  string `json:"version"`
			Manifest string `json:"manifest"`
		} `json:"active"`
	}
	raw, err := os.ReadFile(filepath.Join(forge, "state.json"))
	if err != nil || json.Unmarshal(raw, &info) != nil ||
		info.Active.Version != "2.2.2-rc.1" || info.Active.Manifest != pins.Forge {
		return errors.New("active FORGE version is outside the qualified cohort")
	}
	releases, err := os.ReadDir(filepath.Dir(filepath.Dir(manifest)))
	if err != nil {
		return errors.New("existing FORGE release could not be identified")
	}
	for _, dir := range releases {
		if dir.IsDir() && dir.Name() != "2.1.1-rc.1" && dir.Name() != "2.2.1-rc.1" && dir.Name() != "2.2.2-rc.1" {
			return errors.New("unqualified FORGE release is installed")
		}
	}
	if h, err := fileSHA(manifest); err != nil || h != pins.Forge {
		return errors.New("existing FORGE release manifest does not match the qualified cohort")
	}
	var host struct {
		BlenderSHA string `json:"blender_sha256"`
	}
	raw, err = os.ReadFile(filepath.Join(filepath.Dir(root), "host.json"))
	if err != nil || json.Unmarshal(raw, &host) != nil || host.BlenderSHA != blenderPin {
		return errors.New("existing FORGE host uses a different Blender converter")
	}
	for _, key := range sorted(pins.Companion) {
		data, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(key)))
		if err != nil || sha(bytes.ReplaceAll(data, []byte("\r\n"), []byte("\n"))) != pins.Companion[key] {
			return fmt.Errorf("existing FORGE Companion differs: %s", key)
		}
	}
	for _, key := range sorted(pins.Receiver) {
		data, err := l.read("maya/scripts/" + key)
		if err != nil || data == nil || sha(data) != pins.Receiver[key] {
			return fmt.Errorf("existing FORGE Receiver differs: %s", key)
		}
	}
	return nil
}

func sorted[V any](values map[string]V) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

type pair struct{ Origin, Token string }

func (l locations) pairing() ([]byte, error) {
	old, err := l.read(pairPath)
	if err != nil {
		return nil, err
	}
	if old != nil {
		var value pair
		if json.Unmarshal(old, &value) != nil || value.Origin != extensionOrigin || !validToken.MatchString(value.Token) {
			return nil, errors.New("existing pairing is invalid or belongs to a different extension")
		}
		return old, nil
	}
	token := make([]byte, 32)
	if _, err := rand.Read(token); err != nil {
		return nil, err
	}
	return jsonData(map[string]string{"origin": extensionOrigin, "token": base64.RawURLEncoding.EncodeToString(token)}), nil
}
