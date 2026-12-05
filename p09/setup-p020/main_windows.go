package main

import (
	"errors"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"strings"
)

const setupTitle = "Mesh Scout P02.1 • Windows Setup"

type assessment struct {
	location locations
	paths    runtimePaths
	problems []error
	pending  bool
	present  bool
}

func assess(o parameters) (assessment, error) {
	l, err := locate(o)
	if err != nil {
		return assessment{}, err
	}
	a := assessment{location: l}
	a.paths, a.problems = detectRequirements(o, l)
	if err := l.forgeCheck(); err != nil {
		a.problems = append(a.problems, fmt.Errorf("FORGE compatibility HOLD: %w", err))
	}
	if state, err := l.status(); err != nil {
		a.problems = append(a.problems, err)
	} else {
		a.present = state != nil
	}
	if raw, err := l.read(journal); err != nil {
		a.problems = append(a.problems, err)
	} else {
		a.pending = raw != nil
	}
	return a, nil
}

func (a assessment) report() string {
	state := "Ready for a new installation"
	if a.present {
		state = "P02.1 is installed"
	}
	if len(a.problems) != 0 {
		state = "Prerequisites need attention"
	}
	if a.pending {
		state = "Interrupted setup detected. The next action will recover it first."
	}
	label := func(s string) string {
		if s == "" {
			return "not selected or unsupported"
		}
		return s
	}
	report := []string{state, "Maya 2026.3    " + label(a.paths.Maya),
		"Google Chrome    " + label(a.paths.Chrome), "Converter    " + label(a.paths.Blender),
		"Maya profile    " + a.location.profile}
	for _, err := range a.problems {
		report = append(report, err.Error())
	}
	return strings.Join(report, "\r\n")
}

func action(o parameters, mode string, step func(string) error) (bool, error) {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	unlock, err := setupLock()
	if err != nil {
		return false, err
	}
	defer unlock()
	l, err := locate(o)
	if err != nil {
		return false, err
	}
	if err := l.cold(); err != nil {
		return false, err
	}
	recovered, err := l.recover()
	if err != nil || mode == "recover" {
		return recovered, err
	}
	if mode == "uninstall" {
		return recovered, l.uninstall(step)
	}
	paths, errs := detectRequirements(o, l)
	if err := errors.Join(errs...); err != nil {
		return recovered, err
	}
	if mode == "repair" {
		s, err := l.status()
		if err != nil {
			return recovered, err
		}
		if s == nil {
			return recovered, errors.New("no P02.1 installation to repair; choose Install")
		}
	}
	return recovered, l.install(paths, step)
}

func cli() error {
	options := flag.NewFlagSet(setupTitle, flag.ContinueOnError)
	o := parameters{}
	options.StringVar(&o.maya, "maya", "", "Maya 2026.3 maya.exe")
	options.StringVar(&o.chrome, "chrome", "", "Google chrome.exe")
	options.StringVar(&o.blender, "blender", "", "qualified Blender 5.3.0 blender.exe")
	options.StringVar(&o.profile, "maya-profile", "", "Maya preferences root containing 2026")
	output := options.String("report", "", "optional diagnostic text file")
	verify := options.Bool("verify-bundle", false, "verify all binary payload contents without installing")
	if err := options.Parse(os.Args[1:]); err != nil {
		return err
	}
	var report string
	var err error
	if *verify {
		var files map[string][]byte
		files, err = loadPayload()
		report = fmt.Sprintf("P02.1 embedded payload verified: %d files", len(files))
	} else {
		switch mode := options.Arg(0); mode {
		case "status":
			var a assessment
			a, err = assess(o)
			if err == nil {
				report = a.report()
				err = errors.Join(a.problems...)
			}
		case "install", "repair", "uninstall", "recover":
			var recovered bool
			recovered, err = action(o, mode, nil)
			if err == nil {
				report = fmt.Sprintf("P02.1 %s complete (pending transaction recovered: %t)", mode, recovered)
			}
		default:
			err = errors.New("choose status, install, repair, uninstall, recover or -verify-bundle")
		}
	}
	if err != nil {
		report = strings.TrimSpace("HOLD · " + err.Error() + "\r\n" + report)
	}
	if *output != "" {
		if writeErr := os.WriteFile(filepath.Clean(*output), []byte(report+"\r\n"), 0600); writeErr != nil {
			return errors.Join(err, writeErr)
		}
	} else {
		fmt.Fprintln(os.Stdout, report)
	}
	return err
}

func main() {
	if len(os.Args) > 1 {
		if err := cli(); err != nil {
			os.Exit(1)
		}
		return
	}
	if err := runWizard(); err != nil {
		message(0, err.Error(), 0x10)
		os.Exit(1)
	}
}
