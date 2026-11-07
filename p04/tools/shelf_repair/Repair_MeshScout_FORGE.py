"""Maya 2026.3: repair two controls on the existing P04 shelf. Importing does nothing."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import uuid

NAME = "MeshScout_FORGE"
STEM = "shelf_" + NAME
ENTRY_PIN = "5373b77da61e347224c63fadf0ace96af51b6490806d964b8ddda8b5800dd44d"
SHELF_PIN = "ae79e426b43a7a57eb1f11cf7ed7ed89e371cf369550618bc471ab6e732dd9bf"
BUTTONS = {
    "FORGE": ("show", "forge-label.png", "8093dbd64a4d608c4b097f5b0881ec9b641367d1141caea2457e6f26bf66b06e", "Mesh Scout -> FORGE: connect before a new import"),
    "Disconnect": ("disconnect", "disconnect-label.png", "de9f014901a89a568b46c3b0ca669b4e086f31d46e1255a48dd39f56fd33dc58", "Disconnect FORGE after its active work ends"),
}


def require(ok, code):
    if not ok:
        raise RuntimeError("HOLD_" + code)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def local(path, file=False):
    p = Path(path)
    require(p.is_absolute() and not str(p).startswith(("//", "\\\\")) and ".." not in p.parts, "PATH")
    for part in (*reversed(p.parents), p):
        st = part.lstat()
        require(not stat.S_ISLNK(st.st_mode) and not (getattr(st, "st_file_attributes", 0) & 0x400), "LINK")
    if file:
        require(p.is_file() and p.stat().st_nlink == 1, "FILE_IDENTITY")
    return p


def action(path, pin, fn):
    # Keep the sealed P04 generator's commands byte-for-byte.
    return "\n".join([
        "from pathlib import Path", "import hashlib", "path=Path(" + repr(str(path)) + ")",
        "raw=path.read_bytes()",
        "if hashlib.sha256(raw).hexdigest()!=" + repr(pin) + ": raise ValueError('HOLD_OPERATOR_ENTRY_PIN')",
        "scope={'__name__':'mesh_scout_p04_shelf_action','__file__':str(path)}",
        "exec(compile(raw,str(path),'exec',dont_inherit=True,optimize=0),scope)",
        "scope[" + repr(fn) + "]()",
    ])


def split_native(raw):
    return raw.decode("utf-8").replace("\r\n", "\n").split("    shelfButton\n")


def disconnect_only(original):
    # Exact native save of the original shelf after FORGE disappeared. No MEL is evaluated.
    header, _, disconnect = split_native(original)
    result = (header + "    shelfButton\n" + disconnect).encode("utf-8")
    return result.replace(b"\n", b"\r\n") if b"\r\n" in original else result


def fixed(raw, bundle):
    parts = split_native(raw)
    require(len(parts) == 3, "SHELF_FORMAT")
    for i, (label, (_, name, _, _)) in enumerate(BUTTONS.items(), 1):
        anchor = '        -label "' + label + '"'
        require(parts[i].count(anchor) == 1 and parts[i].count("        -width 9\n") == 1, "SHELF_FORMAT")
        image_path = (bundle / name).as_posix()
        require(not any(ord(k) < 32 or k in '"`$;' for k in image_path), "MEL_PATH")
        icon = json.dumps(image_path, ensure_ascii=False)
        parts[i] = parts[i].replace(anchor, "        -image1 " + icon + "\n" + anchor).replace("        -width 9\n", "        -width 108\n")
    result = "    shelfButton\n".join(parts).encode()
    return result.replace(b"\n", b"\r\n") if b"\r\n" in raw else result


def recognized_native(raw, original, bundle):
    """Accept native reserialization only if BOTH exact icons and all other instructions match."""
    expected = split_native(original)
    actual = split_native(raw)
    if len(actual) != 3 or actual[0] != expected[0]:
        return False
    for i, (_, filename, _, _) in enumerate(BUTTONS.values(), 1):
        icon = json.dumps((bundle / filename).as_posix(), ensure_ascii=False)
        image_lines = re.findall(r'(?m)^        -(image[1-3]?|imageOverlayLabel) (.*?) *$', actual[i])
        if [flag for flag,val in image_lines] not in (["image1"],["image","image1"]) or any(val.strip() != icon for flag,val in image_lines):
            return False
        stripped = re.sub(r'(?m)^        -image1? .*? *\n', '', actual[i])
        if len(re.findall(r'(?m)^        -width (?:108|111) *$', stripped)) != 1:
            return False
        stripped = re.sub(r'(?m)^        -width (?:108|111) *$', '        -width 9', stripped)
        stripped = stripped.replace('        -flexibleWidthValue 108\n','        -flexibleWidthValue 0\n')
        if stripped != expected[i]:
            return False
    return True


def native_replace(target,tmp,displaced):
    from ctypes import wintypes as w
    fn = ctypes.WinDLL("kernel32", use_last_error=True).ReplaceFileW
    fn.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, w.DWORD, w.LPVOID, w.LPVOID]
    fn.restype = w.BOOL
    ok=fn(str(target),str(tmp),str(displaced) if displaced else None,0,None,None)
    return bool(ok),ctypes.get_last_error()


def replace_checked(target, before, after):
    # Win32 ReplaceFile retains the destination's DACL. Refuse to fall back to copy.
    require(os.name == "nt" and local(target, True).read_bytes() == before, "DISK_CHANGED")
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".p04-ui-", suffix=".tmp", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(after); f.flush(); os.fsync(f.fileno())
        except BaseException:
            f.close(); tmp.unlink(); raise
    displaced=target.parent/(".p04-displaced-"+uuid.uuid4().hex+".tmp")
    require(not os.path.lexists(displaced),"BACKUP_NAME")
    try:
        require(local(tmp, True).read_bytes() == after and local(target, True).read_bytes() == before, "DISK_CHANGED")
        ok,error=native_replace(target,tmp,displaced)
        if ok and displaced.exists() and target.exists() and local(displaced,True).read_bytes()==before and local(target,True).read_bytes()==after:
            displaced.unlink()
            return
        # Windows can report a partial rename. Preserve unexpected bytes. Restore only if the
        # destination is absent or still contains our exact candidate; never overwrite foreign drift.
        if displaced.exists():
            lost=local(displaced,True).read_bytes()
            if not os.path.lexists(target):
                os.rename(displaced,target)  # Windows create-only, original identity and ACL
            elif local(target,True).read_bytes()==after:
                # Direct ReplaceFileW, no recursion. Keep evidence if the recovery itself fails.
                require(native_replace(target,displaced,None)[0],"DISK_RECOVERY_EVIDENCE")
                require(local(target,True).read_bytes()==lost,"DISK_RECOVERY_EVIDENCE")
            elif lost==before and local(target,True).read_bytes()==before:
                displaced.unlink()
        require(os.path.lexists(target) and local(target,True).read_bytes()==before,"DISK_CHANGED_EVIDENCE")
        if not ok: raise ctypes.WinError(error)
        require(False,"DISK_RACE")
    finally:
        if os.path.lexists(tmp) and local(tmp,True).read_bytes()==after:
            tmp.unlink()


def backup_once(path, original):
    if not path.exists():
        require(os.name=="nt","HOST")
        with tempfile.NamedTemporaryFile(dir=local(path.parent), prefix=".backup-",delete=False) as f:
            tmp=Path(f.name)
            try:
                f.write(original); f.flush(); os.fsync(f.fileno())
            except BaseException:
                f.close(); tmp.unlink(); raise
        try:
            require(local(tmp,True).read_bytes()==original,"BACKUP_SHA")
            try: os.rename(tmp,path)  # Windows: no overwrite, even if another process won the race.
            except FileExistsError: pass
        finally:
            tmp.unlink(missing_ok=True)
    require(local(path,True).read_bytes()==original,"BACKUP_SHA")


class Repair:
    def __init__(self, bundle, entry_pin=ENTRY_PIN, shelf_pin=SHELF_PIN):
        import maya.cmds as c
        import maya.mel as mel
        self.c, self.mel, self.bundle = c, mel, local(bundle)
        self.entry_pin, self.shelf_pin = entry_pin, shelf_pin
        self.tag = "mesh-scout-forge-p04:" + entry_pin
        self.file = Path(c.internalVar(userPrefDir=True)) / "shelves" / (STEM + ".mel")
        self.entry = Path(c.internalVar(userScriptDir=True)) / "mesh_scout_forge_p04.py"
        self.backup = self.bundle / ("before-" + shelf_pin + ".mel.bak")

    def scan(self):
        c = self.c
        require(not c.about(batch=True) and c.about(apiVersion=True) == 20260300, "MAYA_VERSION")
        require(sha(local(self.entry, True).read_bytes()) == self.entry_pin, "ENTRY_SHA")
        raw = local(self.file, True).read_bytes()
        for _, name, pin, _ in BUTTONS.values():
            require(sha(local(self.bundle / name, True).read_bytes()) == pin, "ICON_SHA")
        if self.backup.exists():
            original = local(self.backup, True).read_bytes()
        else:
            original = raw
        require(sha(original) == self.shelf_pin, "ORIGINAL_SHA")
        incoming = fixed(original, self.bundle)
        require(raw in (original, disconnect_only(original), incoming) or recognized_native(raw, original, self.bundle), "SHELF_SHA")
        # Verify both callbacks in the trusted MEL before adopting even an empty untagged layout.
        blocks = split_native(original)
        for i,(label,(fn, _, _, _)) in enumerate(BUTTONS.items(), 1):
            cmd = re.findall(r'(?m)^        -command (".*") *$', blocks[i])
            require(len(cmd) == 1 and json.loads(cmd[0]) == action(self.entry, self.entry_pin, fn)
                    and ('-docTag "' + self.tag + '"') in blocks[i], "ORIGINAL_COMMAND")
        top = self.mel.eval('global string $gShelfTopLevel; $p04ShelfRepairTop = $gShelfTopLevel;')
        tabs = [s.split("|")[-1] for s in c.shelfTabLayout(top,q=True,childArray=True) or []]
        require(tabs.count(NAME) == 1, "EXISTING_TAB")
        opts = [(k,c.optionVar(q=k)) for k in c.optionVar(list=True) if re.fullmatch(r"shelfName\d+",k)]
        ix = [int(k[9:]) for k,v in opts if v == NAME]
        owners=[i for i in range(1,len(tabs)+1) if c.optionVar(exists="shelfFile"+str(i))
                and c.optionVar(q="shelfFile"+str(i)) == STEM]
        require(ix == [tabs.index(NAME)+1] and owners==ix, "REGISTRATION")
        p = top + "|" + NAME
        require(c.shelfLayout(p,q=True,docTag=True) in ("", None, self.tag), "FOREIGN_LAYOUT")
        found = {}
        for item in c.shelfLayout(p,q=True,childArray=True) or []:
            ch = p + "|" + item.split("|")[-1]
            require(c.shelfButton(ch,exists=True), "FOREIGN_CONTROL")
            def q(flag): return c.shelfButton(ch,q=True,**{flag:True})
            label = q("label")
            require(label in BUTTONS and label not in found, "FOREIGN_OR_DUPLICATE")
            require(q("docTag") == self.tag and q("sourceType") == "python" and q("annotation")==BUTTONS[label][3] and
                    q("command") == action(self.entry, self.entry_pin, BUTTONS[label][0])
                    and not q("doubleClickCommand") and not q("visibleChangeCommand"), "FOREIGN_COMMAND")
            state = {k:q(k) for k in ("image1","flexibleWidthType","flexibleWidthValue","width","visible","manage","enable")}
            found[label] = (ch,state)
        # Either one of the two verified controls can survive a partial native load.
        if len(found) == len(BUTTONS):
            require(list(found) == list(BUTTONS), "UNEXPECTED_ORDER")
        return p, found, raw, original, incoming

    def desired(self, label):
        return dict(image1=(self.bundle/BUTTONS[label][1]).as_posix(), flexibleWidthType=3, visible=True, manage=True, enable=True)

    def apply(self):
        import maya.OpenMayaUI as mui
        from PySide6.QtWidgets import QWidget
        from shiboken6 import wrapInstance
        c = self.c
        p, found, before, original, incoming = self.scan()
        edits, made, disk_written, disk_attempted = [], [], False, False
        def identity(ch):
            return int(mui.MQtUtil.findControl(ch) or 0)
        def still_owned(ch,ptr,label):
            return (ptr and identity(ch)==ptr and c.shelfButton(ch,q=True,docTag=True)==self.tag and
                    c.shelfButton(ch,q=True,label=True)==label and
                    c.shelfButton(ch,q=True,command=True)==action(self.entry,self.entry_pin,BUTTONS[label][0]))
        needs_write = before in (original, disconnect_only(original))
        prior = self.bundle / ("before-" + sha(before) + ".mel.bak")
        if needs_write:
            backup_once(prior,before)
        try:
            for label,(fn, _, _, note) in BUTTONS.items():
                wanted = self.desired(label)
                if label in found:
                    ctrl, attrs = found[label]
                    change = {k:v for k,v in wanted.items() if attrs[k] != v}
                    if change:
                        ptr=identity(ctrl); require(ptr,"NATIVE_BUTTON")
                        w=wrapInstance(ptr,QWidget)
                        edits.append((ctrl,ptr,label,attrs,(w.minimumWidth(),w.maximumWidth(),w.height())))
                        c.shelfButton(ctrl,e=True,**change)
                else:
                    ctrl = c.shelfButton(parent=p,label=label,docTag=self.tag,sourceType="python",
                        command=action(self.entry,self.entry_pin,fn),annotation=note,**wanted)
                    full=p+"|"+ctrl.split("|")[-1]
                    made.append((full,identity(full),label))
                    if label == "FORGE" and "Disconnect" in found:
                        # Same native command as Maya's Shelf Editor. Move our new button only.
                        c.shelfLayout(p, edit=True, position=(ctrl.split("|")[-1], 1))
            _, children, now, _, _ = self.scan()
            require(now == before and list(children) == list(BUTTONS), "UI_READBACK")
            for label,(_, attrs) in children.items():
                require(all(attrs[k]==v for k,v in self.desired(label).items()),"UI_READBACK")
            if needs_write:
                require(local(self.backup, True).read_bytes() == original, "BACKUP_SHA")
                require(local(prior, True).read_bytes() == before, "BACKUP_SHA")
                disk_attempted = True
                replace_checked(self.file,before,incoming)
                disk_written = True
                require(local(self.file,True).read_bytes()==incoming, "WRITE_READBACK")
            return dict(created=len(made), restyled=len(edits), file_written=disk_written,
                        before_sha=sha(before), after_sha=sha(self.file.read_bytes()))
        except BaseException as cause:
            failed=[]
            if disk_attempted:
                try:
                    actual=local(self.file,True).read_bytes()
                    if actual==incoming:
                        replace_checked(self.file,incoming,before)
                    require(local(self.file,True).read_bytes()==before,"ROLLBACK_DISK")
                except Exception: failed.append("disk")
            for ctrl,ptr,label,attrs,limits in reversed(edits):
                try:
                    require(still_owned(ctrl,ptr,label),"ROLLBACK_ID")
                    c.shelfButton(ctrl,e=True,image=attrs["image1"] or "", image1=attrs["image1"] or "")
                    for k in ("flexibleWidthType","flexibleWidthValue","manage","enable","visible","width"):
                        c.shelfButton(ctrl,e=True,**{k:attrs[k]})
                    # Native automatic-width layout can retain the previous painted geometry
                    # until the next idle turn. Restore only this original QWidget's geometry.
                    w=wrapInstance(ptr,QWidget)
                    w.setMinimumWidth(limits[0]); w.setMaximumWidth(limits[1]); w.resize(attrs["width"],limits[2])
                    diff=[k+":"+str(v)+"->"+str(c.shelfButton(ctrl,q=True,**{k:True})) for k,v in attrs.items()
                          if (c.shelfButton(ctrl,q=True,**{k:True}) or "")!=(v or "")]
                    require(not diff,"ROLLBACK_UI_"+",".join(diff))
                except Exception as ex: failed.append(label+":"+str(ex))
            for ctrl,ptr,label in reversed(made):
                try:
                    require(still_owned(ctrl,ptr,label),"ROLLBACK_ID")
                    c.deleteUI(ctrl,control=True)
                    require(not identity(ctrl),"ROLLBACK_UI")
                except Exception: failed.append(label)
            if failed:
                raise RuntimeError("HOLD_ROLLBACK_CHECK: " + ", ".join(failed)) from cause
            raise


def onMayaDroppedPythonFile(*_):
    import maya.cmds as c
    repair = Repair(Path(__file__).absolute().parent)
    repair.scan()
    if c.confirmDialog(title="Mesh Scout · FORGE", message="Восстановить FORGE и Disconnect в существующей полке MeshScout_FORGE? Сохранится резервная копия её MEL.",
            button=["Восстановить","Отмена"],defaultButton="Отмена",cancelButton="Отмена",dismissString="Отмена") == "Восстановить":
        result = repair.apply()
        print("P04_EXISTING_SHELF", result)
