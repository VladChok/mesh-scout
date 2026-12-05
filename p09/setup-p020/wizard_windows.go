package main

import (
	"fmt"
	"os/exec"
	"path/filepath"
	"runtime"
	"syscall"
	"unsafe"
)

const (
	actionInstall = 100 + iota
	actionRepair
	actionUninstall
	actionCheck
	chooseMaya
	chooseChrome
	chooseBlender
	chooseProfile
	downloadBlender
	openExtension
	openChrome
)

const (
	wmDestroy  = 2
	wmClose    = 16
	wmCommand  = 273
	wmWorker   = 0x8001
	wmProgress = 0x8002
)

type windowClass struct {
	size, style                   uint32
	proc                          uintptr
	classExtra, windowExtra       int32
	instance, icon, cursor, brush uintptr
	menu, name, smallIcon         uintptr
}

type nativeMessage struct {
	window         uintptr
	message        uint32
	wparam, lparam uintptr
	time           uint32
	x, y           int32
	private        uint32
}

type fileDialog struct {
	size                                   uint32
	owner, instance, filter, customFilter  uintptr
	maxCustomFilter, filterIndex           uint32
	file                                   uintptr
	maxFile                                uint32
	fileTitle                              uintptr
	maxFileTitle                           uint32
	initialDir, title                      uintptr
	flags                                  uint32
	fileOffset, fileExt                    uint16
	defaultExt, customData, hook, template uintptr
	reserved                               uintptr
	reservedWord, extraFlags               uint32
}

type browseData struct {
	owner, root, displayName, title uintptr
	flags                           uint32
	callback, data                  uintptr
	image                           int32
}

type workerResult struct {
	a    assessment
	note string
	err  error
}

type wizard struct {
	window, status, activity, selection uintptr
	buttons                             []uintptr
	instance, font                      uintptr
	busy                                bool
	options                             parameters
	check                               assessment
	done                                chan workerResult
}

func message(parent uintptr, text string, flags uintptr) int {
	result, _, _ := user32.NewProc("MessageBoxW").Call(parent, uintptr(unsafe.Pointer(wide(text))), uintptr(unsafe.Pointer(wide(setupTitle))), flags)
	return int(result)
}

func chooseFile(parent uintptr, name string) string {
	file := make([]uint16, 32768)
	filter := syscall.StringToUTF16("Windows application")
	filter = append(filter, syscall.StringToUTF16(name)...)
	filter = append(filter, 0)
	title := wide("Choose " + name)
	d := fileDialog{owner: parent, file: uintptr(unsafe.Pointer(&file[0])), maxFile: uint32(len(file)),
		filter: uintptr(unsafe.Pointer(&filter[0])), title: uintptr(unsafe.Pointer(title)), flags: 0x80000 | 0x1800 | 0x8}
	d.size = uint32(unsafe.Sizeof(d))
	ok, _, _ := syscall.NewLazyDLL("comdlg32.dll").NewProc("GetOpenFileNameW").Call(uintptr(unsafe.Pointer(&d)))
	runtime.KeepAlive(title)
	runtime.KeepAlive(filter)
	runtime.KeepAlive(file)
	if ok == 0 {
		return ""
	}
	return syscall.UTF16ToString(file)
}

func chooseFolder(parent uintptr) string {
	var buf [260]uint16
	title := wide("Choose the Maya preferences root (the folder containing 2026).")
	d := browseData{owner: parent, displayName: uintptr(unsafe.Pointer(&buf[0])),
		title: uintptr(unsafe.Pointer(title)), flags: 0x0001 | 0x0040}
	id, _, _ := shell32.NewProc("SHBrowseForFolderW").Call(uintptr(unsafe.Pointer(&d)))
	runtime.KeepAlive(title)
	if id == 0 {
		return ""
	}
	defer syscall.NewLazyDLL("ole32.dll").NewProc("CoTaskMemFree").Call(id)
	ok, _, _ := shell32.NewProc("SHGetPathFromIDListW").Call(id, uintptr(unsafe.Pointer(&buf[0])))
	if ok == 0 {
		return ""
	}
	return syscall.UTF16ToString(buf[:])
}

func setText(window uintptr, text string) {
	user32.NewProc("SetWindowTextW").Call(window, uintptr(unsafe.Pointer(wide(text))))
}

func (w *wizard) child(class, title string, x, y, width, height, style uintptr, id int) uintptr {
	window, _, _ := user32.NewProc("CreateWindowExW").Call(0, uintptr(unsafe.Pointer(wide(class))), uintptr(unsafe.Pointer(wide(title))), 0x50000000|style,
		x, y, width, height, w.window, uintptr(id), w.instance, 0)
	user32.NewProc("SendMessageW").Call(window, 0x0030, w.font, 1)
	return window
}

func (w *wizard) button(title string, x, y, width uintptr, id int) {
	w.buttons = append(w.buttons, w.child("BUTTON", title, x, y, width, 30, 0x10000, id))
}

func (w *wizard) controls() {
	w.font, _, _ = syscall.NewLazyDLL("gdi32.dll").NewProc("GetStockObject").Call(17)
	w.child("STATIC", "Mesh Scout for Maya 2026.3 + Google Chrome", 17, 12, 735, 23, 0, 0)
	w.child("STATIC", "Per-user setup • no administrator access required", 17, 38, 735, 20, 0, 0)
	w.status = w.child("EDIT", "", 17, 67, 744, 146, 0x00800000|0x00200000|0x0804, 0)
	w.button("Choose maya.exe…", 17, 222, 172, chooseMaya)
	w.button("Choose chrome.exe…", 197, 222, 172, chooseChrome)
	w.button("Choose blender.exe…", 377, 222, 185, chooseBlender)
	w.button("Choose Maya profile…", 570, 222, 191, chooseProfile)
	w.button("Official Blender download…", 17, 263, 206, downloadBlender)
	w.button("Check prerequisites", 231, 263, 147, actionCheck)
	w.button("Extension folder", 387, 263, 151, openExtension)
	w.button("Chrome extensions", 547, 263, 214, openChrome)
	w.selection = w.child("STATIC", "Chrome activation • Developer mode → Load unpacked → select the Extension folder.", 17, 307, 744, 22, 0, 0)
	w.button("Install", 17, 343, 119, actionInstall)
	w.button("Repair", 145, 343, 119, actionRepair)
	w.button("Uninstall", 273, 343, 119, actionUninstall)
	w.activity = w.child("STATIC", "", 17, 392, 744, 41, 0, 0)
}

func (w *wizard) start(mode string) {
	if w.busy {
		return
	}
	w.busy = true
	for _, button := range w.buttons {
		user32.NewProc("EnableWindow").Call(button, 0)
	}
	setText(w.activity, "Checking prerequisites and the active Windows profile…")
	o, window := w.options, w.window
	go func() {
		r := workerResult{}
		if mode != "" {
			count := 0
			recovered, err := action(o, mode, func(_ string) error {
				count++
				user32.NewProc("PostMessageW").Call(window, wmProgress, uintptr(count), 0)
				return nil
			})
			r.err = err
			if recovered {
				r.note = "Previous interrupted changes were rolled back. "
			}
			if err == nil {
				switch mode {
				case "install", "repair":
					r.note += "Setup verified. Launch Maya and finish Chrome activation if needed."
				case "uninstall":
					r.note += "P02.0 setup removed. Remove Mesh Scout from chrome://extensions if it is still listed."
				}
			}
		}
		a, err := assess(o)
		r.a = a
		if r.err == nil {
			r.err = err
		}
		w.done <- r
		user32.NewProc("PostMessageW").Call(window, wmWorker, 0, 0)
	}()
}

func (w *wizard) complete() {
	result := <-w.done
	w.check = result.a
	w.busy = false
	for _, b := range w.buttons {
		user32.NewProc("EnableWindow").Call(b, 1)
	}
	if result.a.location.app != "" {
		setText(w.status, result.a.report())
	}
	setText(w.activity, result.note)
	if result.err != nil {
		message(w.window, result.note+"HOLD • "+result.err.Error(), 0x30)
	}
}

func (w *wizard) command(id int) {
	if w.busy {
		return
	}
	switch id {
	case actionInstall:
		w.start("install")
	case actionRepair:
		w.start("repair")
	case actionUninstall:
		if message(w.window, "Remove P02.0 from this Maya profile? Imported models, job results and other tools remain available.", 0x24) == 6 {
			w.start("uninstall")
		}
	case actionCheck:
		w.start("")
	case chooseMaya, chooseChrome, chooseBlender:
		ext := map[int]string{chooseMaya: "maya.exe", chooseChrome: "chrome.exe", chooseBlender: "blender.exe"}
		if file := chooseFile(w.window, ext[id]); file != "" {
			switch id {
			case chooseMaya:
				w.options.maya = file
			case chooseChrome:
				w.options.chrome = file
			case chooseBlender:
				w.options.blender = file
			}
			w.start("")
		}
	case chooseProfile:
		if folder := chooseFolder(w.window); folder != "" {
			if filepath.Base(folder) == "2026" {
				folder = filepath.Dir(folder)
			}
			w.options.profile = folder
			w.start("")
		}
	case downloadBlender:
		if message(w.window, "Open the official Blender 5.3.0 Windows x64 ZIP download (425 MB)? Extract the full folder, then choose its blender.exe here. Mesh Scout checks the executable SHA-256 before use.", 0x24) == 6 {
			if err := openTarget(blenderURL); err != nil {
				message(w.window, err.Error(), 0x30)
			}
		}
	case openExtension:
		if !w.check.present {
			message(w.window, "Install P02.0 first.", 0x40)
		} else if err := openTarget(filepath.Join(w.check.location.app, "extension")); err != nil {
			message(w.window, err.Error(), 0x30)
		}
	case openChrome:
		if w.check.paths.Chrome == "" {
			message(w.window, "Choose a supported Google Chrome executable first.", 0x40)
		} else {
			command := exec.Command(w.check.paths.Chrome, "chrome://extensions")
			if err := command.Start(); err != nil {
				message(w.window, err.Error(), 0x30)
			} else {
				_ = command.Process.Release()
			}
		}
	}
}

func runWizard() error {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	ole := syscall.NewLazyDLL("ole32.dll")
	if result, _, _ := ole.NewProc("CoInitializeEx").Call(0, 2); int32(result) >= 0 {
		defer ole.NewProc("CoUninitialize").Call()
	}
	w := wizard{done: make(chan workerResult, 1)}
	w.instance, _, _ = kernel32.NewProc("GetModuleHandleW").Call(0)
	cursor, _, _ := user32.NewProc("LoadCursorW").Call(0, 32512)
	className, _ := syscall.UTF16PtrFromString("MeshScout.P020.Setup")
	callback := syscall.NewCallback(func(window uintptr, msg uint32, a, b uintptr) uintptr {
		switch msg {
		case wmCommand:
			w.command(int(a & 0xffff))
		case wmWorker:
			w.complete()
		case wmProgress:
			setText(w.activity, fmt.Sprintf("Applying and verifying changes • %d files", a))
		case wmClose:
			if w.busy {
				return 0
			}
			user32.NewProc("DestroyWindow").Call(window)
		case wmDestroy:
			user32.NewProc("PostQuitMessage").Call(0)
		default:
			result, _, _ := user32.NewProc("DefWindowProcW").Call(window, uintptr(msg), a, b)
			return result
		}
		return 0
	})
	class := windowClass{proc: callback, instance: w.instance, cursor: cursor, brush: 16,
		name: uintptr(unsafe.Pointer(className))}
	class.size = uint32(unsafe.Sizeof(class))
	if result, _, err := user32.NewProc("RegisterClassExW").Call(uintptr(unsafe.Pointer(&class))); result == 0 {
		return err
	}
	const useDefault = 0x80000000
	window, _, err := user32.NewProc("CreateWindowExW").Call(0, uintptr(unsafe.Pointer(className)), uintptr(unsafe.Pointer(wide(setupTitle))),
		0x00ca0000, useDefault, useDefault, 799, 480, 0, 0, w.instance, 0)
	if window == 0 {
		return err
	}
	w.window = window
	w.controls()
	user32.NewProc("ShowWindow").Call(window, 5)
	user32.NewProc("UpdateWindow").Call(window)
	w.start("")
	var msg nativeMessage
	for {
		result, _, err := user32.NewProc("GetMessageW").Call(uintptr(unsafe.Pointer(&msg)), 0, 0, 0)
		if int32(result) < 0 {
			return err
		}
		if result == 0 {
			return nil
		}
		if result, _, _ := user32.NewProc("IsDialogMessageW").Call(window, uintptr(unsafe.Pointer(&msg))); result != 0 {
			continue
		}
		user32.NewProc("TranslateMessage").Call(uintptr(unsafe.Pointer(&msg)))
		user32.NewProc("DispatchMessageW").Call(uintptr(unsafe.Pointer(&msg)))
	}
}
