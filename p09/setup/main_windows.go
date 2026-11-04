//go:build windows

// Mesh Scout P09 per-user installer (no admin, no browser profile mutation).
// The only remaining Chrome step is the explicitly user-approved Load unpacked flow.
package main

import (
    "archive/zip"
    "bytes"
    "context"
    "crypto/rand"
    "embed"
    "encoding/base64"
    "encoding/json"
    "errors"
    "fmt"
    "io"
    "os"
    "os/exec"
    "path/filepath"
    "regexp"
    "runtime"
    "strings"
    "syscall"
    "time"
    "unsafe"
)

//go:embed assets/payload.zip assets/meshscout-native-host.exe
var embedded embed.FS

const extensionID = "phnlbpccdjaoiekeaideeabkmfjpmlmi"
const hostName = "com.meshscout.bridge"
var regPath = `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.meshscout.bridge`

var logLines []string
func logf(format string, a ...interface{}) { logLines=append(logLines,time.Now().Format("15:04:05")+" "+fmt.Sprintf(format,a...)) }
func must(err error){if err!=nil{panic(err)}}

var user32 = syscall.NewLazyDLL("user32.dll")
var kernel32 = syscall.NewLazyDLL("kernel32.dll")
var msgBoxProc = user32.NewProc("MessageBoxW")
func msgbox(text, title string, flags uintptr) int {
    t,_:=syscall.UTF16PtrFromString(text); caption,_:=syscall.UTF16PtrFromString(title)
    result,_,_:=msgBoxProc.Call(0,uintptr(unsafe.Pointer(t)),uintptr(unsafe.Pointer(caption)),flags)
    return int(result)
}
func copyToClipboard(value string) error {
    text,_:=syscall.UTF16FromString(value)
    alloc:=kernel32.NewProc("GlobalAlloc")
    lock:=kernel32.NewProc("GlobalLock")
    unlock:=kernel32.NewProc("GlobalUnlock")
    free:=kernel32.NewProc("GlobalFree")
    open:=user32.NewProc("OpenClipboard")
    close:=user32.NewProc("CloseClipboard")
    empty:=user32.NewProc("EmptyClipboard")
    set:=user32.NewProc("SetClipboardData")
    // GMEM_MOVEABLE, CF_UNICODETEXT
    h,_,_:=alloc.Call(2,uintptr(len(text)*2));if h==0 {return errors.New("GlobalAlloc failed")}
    p,_,_:=lock.Call(h);if p==0 {free.Call(h);return errors.New("GlobalLock failed")}
    copy(unsafe.Slice((*uint16)(unsafe.Pointer(p)),len(text)),text)
    unlock.Call(h)
    ok,_,_:=open.Call(0);if ok==0 {free.Call(h);return errors.New("OpenClipboard failed")}
    defer close.Call()
    empty.Call()
    ok,_,_ =set.Call(13,h)
    if ok==0 {free.Call(h);return errors.New("SetClipboardData failed")}
    return nil // clipboard takes ownership of the allocation
}

type pair struct { Origin string `json:"origin"`; Token string `json:"token"` }
type hostManifest struct {Name string `json:"name"`; Description string `json:"description"`; Path string `json:"path"`; Type string `json:"type"`; AllowedOrigins []string `json:"allowed_origins"`}
var validToken=regexp.MustCompile(`^[A-Za-z0-9_-]{32,128}$`)
func writeJSON(path string, v any) error {
    buf,err:=json.MarshalIndent(v,"","  ");if err!=nil{return err}
    return atomicWrite(path,append(buf,'\n'))
}
func atomicWrite(path string, data []byte) error {
    if err:=captureBefore(path);err!=nil{return err}
    if err:=os.MkdirAll(filepath.Dir(path),0700);err!=nil{return err}
    temp:=path+".tmp-setup"
    if err:=os.WriteFile(temp,data,0600);err!=nil{return err}
    // Persist the expected candidate hash before mutation. An interrupted
    // install must remain conditionally reversible without finishRollback.
    if err:=recordWriteIntent(path,data);err!=nil{_ = os.Remove(temp);return err}
    if err:=os.Rename(temp,path);err!=nil{_ = os.Remove(temp);return fmt.Errorf("writing %s: %w",path,err)}
    return nil
}
func unpack(base string, archive []byte) error {
    z,err:=zip.NewReader(bytes.NewReader(archive),int64(len(archive)));if err!=nil{return err}
    for _,f:=range z.File {
        if f.FileInfo().IsDir() {continue}
        if f.UncompressedSize64>64*1024*1024 {return errors.New("unexpected oversized payload file")}
        path:=filepath.FromSlash(f.Name)
        if path==""||filepath.IsAbs(path)||strings.Contains(f.Name,"..")||strings.Contains(f.Name,"\\") {return fmt.Errorf("unsafe package path %q",f.Name)}
        absolute:=filepath.Join(base,path)
        if rel,err:=filepath.Rel(base,absolute);err!=nil||strings.HasPrefix(rel,"..") {return errors.New("payload escaped install directory")}
        r,err:=f.Open();if err!=nil{return err}
        content,err:=io.ReadAll(io.LimitReader(r,64*1024*1024+1));r.Close();if err!=nil{return err}
        if err:=atomicWrite(absolute,content);err!=nil{return err}
    }
    return nil
}
func configDir() string {
    if custom:=os.Getenv("BLENDER_USER_CONFIG");custom!=""{return custom}
    return filepath.Join(os.Getenv("APPDATA"),"Blender Foundation","Blender","5.2","config")
}
func getOrCreatePair(local string) (pair,error) {
    target:=filepath.Join(configDir(),"mesh-scout-pair.json")
    origin:="chrome-extension://"+extensionID
    if raw,err:=os.ReadFile(target);err==nil{
        var old pair
        if json.Unmarshal(raw,&old)==nil&&old.Origin==origin&&validToken.MatchString(old.Token){
            logf("Reuse prior paired Chrome extension (no secret logged)")
            return old,nil
        }
        bak:=target+".backup-"+time.Now().Format("20060102-150405")
        if err:=os.WriteFile(bak,raw,0600);err!=nil{return pair{},err}
        logf("Existing Blender pairing preserved in backup")
    }
    secret:=make([]byte,32)
    if _,err:=rand.Read(secret);err!=nil{return pair{},err}
    p:=pair{Origin:origin,Token:base64.RawURLEncoding.EncodeToString(secret)}
    if err:=writeJSON(target,p);err!=nil{return pair{},err}
    return p,nil
}
func blenderCandidates() []string {
    var p []string
    if path:=os.Getenv("MESHSCOUT_BLENDER_EXE");path!="" {p=append(p,path)}
    for _,base:=range []string{os.Getenv("ProgramFiles"),os.Getenv("ProgramFiles(x86)"),os.Getenv("LOCALAPPDATA")} {
        if base=="" {continue}
        for _,folder:=range []string{"Blender Foundation\\Blender 5.2", "Blender Foundation\\Blender 5.2 LTS", "Blender Foundation\\Blender 5.3", "Blender Foundation\\Blender"}{p=append(p,filepath.Join(base,folder,"blender.exe"))}
    }
    for _,drive:=range []string{"C:","D:","E:","F:","G:"} {
        for _,prefix:=range []string{`\Program Files\Blender Foundation\Blender 5.2\blender.exe`,
            `\Program Files\Steam\steamapps\common\Blender\blender.exe`,
            `\SteamLibrary\steamapps\common\Blender\blender.exe`,
            `\apps\steam\steamapps\common\Blender\blender.exe`,
            `\steam\steamapps\common\Blender\blender.exe`} {p=append(p,drive+prefix)}
    }
    if path,err:=exec.LookPath("blender.exe");err==nil {p=append(p,path)}
    return p
}
func findBlender() string {
    for _,f:=range blenderCandidates(){if s,err:=os.Stat(f);err==nil&&!s.IsDir(){return f}}
    return ""
}
func runHidden(ctx context.Context, program string, args ...string) (string,error){
    cmd:=exec.CommandContext(ctx,program,args...)
    cmd.SysProcAttr=&syscall.SysProcAttr{HideWindow:true}
    raw,err:=cmd.CombinedOutput();return string(raw),err
}
func blenderInstall(root string) (bool,string){
    blender:=findBlender()
    if blender=="" {return false,"Blender 5.2 executable not found; addon staged for manual installation."}
    logf("Found Blender executable: %s",blender)
    ctx,cancel:=context.WithTimeout(context.Background(),90*time.Second);defer cancel()
    pkg:=filepath.Join(root,"blender","mesh_scout_blender_bridge_addon.zip")
    // The extension CLI also updates user preferences. Snapshot only the files
    // this package owns plus the preferences file before invoking it.
    externalPaths:=[]string{filepath.Join(configDir(),"userpref.blend")}
    for _,path:=range externalPaths {
        if err:=captureBefore(path);err!=nil{return false,"Cannot preserve Blender config: "+err.Error()}
    }
    if archive,err:=zip.OpenReader(pkg);err==nil {
        for _,entry:=range archive.File {
            if entry.FileInfo().IsDir(){continue}
            for _,base:=range []string{
                filepath.Join(os.Getenv("APPDATA"),"Blender Foundation","Blender","5.2","extensions","user_default","mesh_scout_bridge"),
                filepath.Join(os.Getenv("APPDATA"),"Blender Foundation","Blender","5.2","scripts","addons","mesh_scout_bridge"),
            } {
                dest:=filepath.Join(base,filepath.FromSlash(entry.Name))
                externalPaths=append(externalPaths,dest)
                if err:=captureBefore(dest);err!=nil{archive.Close();return false,"Cannot preserve Blender addon: "+err.Error()}
            }
        }
        archive.Close()
    }
    // Fresh Blender profiles may contain only the read-only system repository.
    // Add our local install target only when a successful listing proves it is
    // absent. Never clear repositories or change an existing target.
    repos,repoErr:=runHidden(ctx,blender,"--background","--disable-autoexec","--command","extension","repo-list")
    if repoErr==nil && !regexp.MustCompile(`(?m)^user_default:\s*$`).MatchString(repos) {
        directory:=filepath.Join(os.Getenv("APPDATA"),"Blender Foundation","Blender","5.2","extensions","user_default")
        _,repoErr=runHidden(ctx,blender,"--background","--disable-autoexec","--command","extension","repo-add","user_default","--name","User Default","--directory",directory)
    }
    var output string
    var err error
    if repoErr!=nil {err=fmt.Errorf("cannot establish local Blender repository: %w",repoErr)} else {
        output,err=runHidden(ctx,blender,"--background","--disable-autoexec","--command","extension","install-file","-r","user_default","-e",pkg)
    }
    if err==nil{
        // The official CLI, unlike atomicWrite, writes preferences/package
        // files itself. Commit only its bounded, previously captured targets;
        // finishRollback must not adopt changes to other installer writes.
        for _,path:=range externalPaths {
            raw,readErr:=os.ReadFile(path)
            if os.IsNotExist(readErr){continue}
            if readErr!=nil{return false,"Cannot verify Blender CLI output"}
            if writeErr:=recordWriteIntent(path,raw);writeErr!=nil{return false,"Cannot journal Blender CLI output"}
        }
        return true,"Blender addon installed/enabled by official Blender extension CLI."
    }
    if ctx.Err()!=nil {logf("Blender CLI timeout: %v",ctx.Err())} else {logf("Blender CLI error: %v; output: %s",err,strings.TrimSpace(output)[:min(len(strings.TrimSpace(output)),400)])}
    // Fallback does not alter existing unsaved projects or user preferences.
    legacy:=filepath.Join(os.Getenv("APPDATA"),"Blender Foundation","Blender","5.2","scripts","addons","mesh_scout_bridge")
    f,err:=zip.OpenReader(pkg);if err!=nil{return false,"Blender install failed and package could not be read"}
    defer f.Close()
    for _,entry:=range f.File {
        if entry.FileInfo().IsDir() || strings.Contains(entry.Name,"..") || strings.Contains(entry.Name,"/") || strings.Contains(entry.Name,"\\") {continue}
        reader,err:=entry.Open();if err!=nil{continue}
        content,err:=io.ReadAll(reader);reader.Close();if err!=nil{continue}
        if err:=atomicWrite(filepath.Join(legacy,entry.Name),content);err!=nil{logf("Legacy fallback error: %v",err)}
    }
    return false,"Blender CLI install failed; addon staged at "+legacy+". Enable it under Preferences → Add-ons, then restart Blender."
}
// Adds a *separate*, explicitly approved Maya startup hook without replacing user code.
// This isn't an enterprise policy; Maya may show a trust prompt for userSetup.py.
func mayaInstall(root string) (string,error) {
    home:=os.Getenv("MAYA_APP_DIR")
    if home=="" {home=filepath.Join(os.Getenv("USERPROFILE"),"Documents","maya")}
    if home=="" {return "",errors.New("MAYA_APP_DIR/USERPROFILE missing")}
    scripts:=filepath.Join(home,"2026","scripts")
    if err:=os.MkdirAll(scripts,0700);err!=nil{return "",err}
    for _,name:=range []string{"mesh_scout_maya.py","mesh_scout_receiver.py","maya_convert.py","mesh_scout_clean_topology.py","mesh_scout_clean_blender.py","mesh_scout_clean_maya.py"} {
        src:=filepath.Join(root,"maya",name)
        raw,err:=os.ReadFile(src);if err!=nil{return "",err}
        dest:=filepath.Join(scripts,name)
        if old,err:=os.ReadFile(dest);err==nil && !bytes.Equal(old,raw) {
            backup:=dest+".backup-"+time.Now().Format("20060102-150405")
            if err:=atomicWrite(backup,old);err!=nil{return "",err}
        }
        if err:=atomicWrite(dest,raw);err!=nil{return "",err}
    }
    user:=filepath.Join(scripts,"userSetup.py")
    before:=[]byte{}
    if data,err:=os.ReadFile(user);err==nil{before=data}else if !os.IsNotExist(err){return "",err}
    const begin="# >>> MeshScout P09 approved Maya Bridge"
    if !bytes.Contains(before,[]byte(begin)) {
        if len(before)>0 {
            backup:=user+".meshscout-p09-backup-"+time.Now().Format("20060102-150405")
            if err:=atomicWrite(backup,before);err!=nil{return "",err}
        }
        if err:=atomicWrite(user,append(before,[]byte(mayaHook)...));err!=nil{return "",err}
    }
    return "Maya 2026 Bridge staged with auto-start; localhost 17556",nil
}

func registerNativeHost(root string) error {
    manifest:=hostManifest{Name:hostName,Description:"Mesh Scout automatic pairing helper",Path:filepath.Join(root,"bin","meshscout-native-host.exe"),Type:"stdio",AllowedOrigins:[]string{"chrome-extension://"+extensionID+"/"}}
    path:=filepath.Join(root,"config","native-host.json")
    if err:=writeJSON(path,manifest);err!=nil{return err}
    ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second);defer cancel()
    raw,err:=runHidden(ctx,"reg.exe","ADD",regPath,"/ve","/t","REG_SZ","/d",path,"/f")
    if err!=nil {return fmt.Errorf("register native messaging host failed: %v (%s)",err,strings.TrimSpace(raw))}
    return nil
}
func locateChrome()string{
    for _,folder:=range []string{filepath.Join(os.Getenv("ProgramFiles"),"Google","Chrome","Application","chrome.exe"),filepath.Join(os.Getenv("ProgramFiles(x86)"),"Google","Chrome","Application","chrome.exe"),filepath.Join(os.Getenv("LOCALAPPDATA"),"Google","Chrome","Application","chrome.exe")} {
       if f,err:=os.Stat(folder);err==nil&&!f.IsDir(){return folder}
    }
    return ""
}
func launchShortcuts(root string){
    _=copyToClipboard(filepath.Join(root,"extension"))
    _=exec.Command("explorer.exe",filepath.Join(root,"extension")).Start()
    if chrome:=locateChrome();chrome!="" {_=exec.Command(chrome,"chrome://extensions/").Start()}
}
func performInstall(enableMaya bool) (string,error) {
    local:=os.Getenv("LOCALAPPDATA")
    if local==""||os.Getenv("APPDATA")=="" {return "",errors.New("LOCALAPPDATA or APPDATA environment is missing")}
    root:=filepath.Join(local,"MeshScout")
    logf("Install root: %s",root)
    previous,existed,err:=readNativeRegistration()
    if err!=nil{return "",err}
    if err=beginRollback(root,previous,existed);err!=nil{return "",err}
    payload,err:=embedded.ReadFile("assets/payload.zip");if err!=nil{return "",err}
    if err:=unpack(root,payload);err!=nil{return "",err}
    binary,err:=embedded.ReadFile("assets/meshscout-native-host.exe");if err!=nil{return "",err}
    if err:=atomicWrite(filepath.Join(root,"bin","meshscout-native-host.exe"),binary);err!=nil{return "",err}
    p,err:=getOrCreatePair(local);if err!=nil{return "",err}
    if p.Origin!="chrome-extension://"+extensionID {return "",errors.New("pairing mismatch")}
    if err:=writeJSON(filepath.Join(root,"config","pair.json"),p);err!=nil{return "",err}
    if err:=writeJSON(filepath.Join(configDir(),"mesh-scout-autostart.json"),map[string]bool{"enabled":true});err!=nil{return "",err}
    if err:=registerNativeHost(root);err!=nil{return "",err}
    if enableMaya {
        m,err:=mayaInstall(root)
        if err!=nil {logf("Maya setup: %v",err);return "",err}
        logf("Maya: %s",m)
    } else { logf("Maya auto-start skipped by user") }
    enabled,summary:=blenderInstall(root)
    logf("Blender CLI enabled: %v; note: %s",enabled,summary)
    // Copy installer into installed folder for simple repair/uninstall later.
    installer:=filepath.Join(root,"MeshScout-Setup-P09.exe")
    if src,err:=os.Executable();err==nil {if data,err:=os.ReadFile(src);err==nil { _=atomicWrite(installer,data) }}
    _=atomicWrite(filepath.Join(root,"Repair-MeshScout.cmd"),[]byte("@echo off\r\n\""+installer+"\"\r\n"))
    _=atomicWrite(filepath.Join(root,"Uninstall-MeshScout.cmd"),[]byte("@echo off\r\n\""+installer+"\" --uninstall\r\n"))
    instructions:="Mesh Scout P09\r\n\r\n1. Installer prepared addon + secure local pairing.\r\n2. In chrome://extensions: Developer mode > Load unpacked > select:\r\n"+filepath.Join(root,"extension")+"\r\n3. Restart Blender 5.2. Bridge starts automatically when Blender opens.\r\n4. Open a permitted 3D page and choose Maya or Blender.\r\n5. Maya receiver is optional, source GLB is adapted via Blender FBX (PARTIAL).\r\n\r\nExtension ID: "+extensionID+"\r\nBlender installation status: "+summary+"\r\n\r\nNo admin rights, cloud account, or manual pairing keys required.\r\n"
    _=atomicWrite(filepath.Join(root,"GET_STARTED.txt"),[]byte(instructions))
    if err:=finishRollback();err!=nil{return "",err}
    rollback=nil
    return summary,nil
}
func uninstall()error{
    return uninstallP09()
}
func main(){
    runtime.LockOSThread()
    root:=filepath.Join(os.Getenv("LOCALAPPDATA"),"MeshScout")
    defer func(){
        if value:=recover();value!=nil {logf("ERROR: %v",value);msgbox(fmt.Sprint("Ошибка установки:\n",value,"\n\nПроверь ",root,"\\setup.log"),"Mesh Scout Setup",0x10)}
        if root!=""{_ = os.MkdirAll(root,0700); _=os.WriteFile(filepath.Join(root,"setup.log"),[]byte(strings.Join(logLines,"\r\n")+"\r\n"),0600)}
    }()
    if len(os.Args)>1 && os.Args[1]=="--uninstall" {
        if msgbox("Удалить изменения P09 и восстановить предыдущую установку из снимка? Более поздние изменения пользователя будут сохранены. Открытые сцены не изменяются.","Mesh Scout Uninstall",0x24)!=6{return}
        if err:=uninstall();err!=nil {msgbox("Удаление P09 остановлено: "+err.Error(),"Mesh Scout",0x10)}else{msgbox("Восстановление P09 завершено. Проверь setup.log: изменённые пользователем файлы сохранены. Управление расширением остаётся в Chrome.","Mesh Scout",0x40)}
        return
    }
    if msgbox("Установить Mesh Scout P09?\n\n• Blender Bridge + автозапуск только при открытом Blender\n• Автоматическое безопасное сопряжение с Chrome\n• Опционально Maya 2026 Bridge\n• Никаких прав администратора\n\nВАЖНО: Chrome попросит ОДИН РАЗ подтвердить локальное расширение.\nСохрани свою сцену Blender перед установкой.","Mesh Scout · Quick Setup",0x24)!=6{return}
    mayaEnabled:=msgbox("Добавить Maya 2026 Bridge и автоматический запуск в Maya?\n\nУстановщик создаст или дополнит userSetup.py в пользовательской папке Maya.\nСуществующий файл будет сохранён в резервной копии.\n\nЕсли не хочешь менять настройки Maya, выбери Нет.","Mesh Scout P09 · Maya",0x24)==6
    summary,err:=performInstall(mayaEnabled)
    if err!=nil{panic(err)}
    logf("Install completed")
    msgbox("Файлы установлены.\n\nBlender: "+summary+"\n\nОстался один шаг в Chrome:\nDeveloper mode → Load unpacked\nВставь путь из буфера обмена (установщик сейчас его скопирует).\n\nПосле этого перезапусти Blender или Maya. Вручную копировать ID и ключи не нужно.\n\nОткрою папку расширения и Chrome.","Mesh Scout P09 · готово",0x40)
    launchShortcuts(root)
}
