"""Real native Maya shelf test. Only runnable in launch_qa's isolated profile."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import traceback

import maya.cmds as c
import maya.mel as mel
import maya.OpenMayaUI as mui
from PySide6 import QtCore as qc, QtWidgets as qw, QtTest
from shiboken6 import wrapInstance

root = Path(os.environ["P04_SHELF_QA_ROOT"]).resolve()
app = Path(c.internalVar(userAppDir=True)).resolve()
assert app == root/"app" and Path(os.environ["LOCALAPPDATA"]) == root/"local"
assert not {"mesh_scout_maya","mesh_scout_receiver","operator_host.bootstrap"}.intersection(sys.modules)
base = Path(__file__).absolute().parent
bundle0 = Path(os.environ["P04_SHELF_QA_BUNDLE"])
bundle = root/"repair"
bundle.mkdir(exist_ok=True)
for f in ["Repair_MeshScout_FORGE.py","forge-label.png","disconnect-label.png"]:
    shutil.copyfile(bundle0/f,bundle/f)
mod = importlib.util.spec_from_file_location("isolated_shelf_repair", bundle/"Repair_MeshScout_FORGE.py")
R = importlib.util.module_from_spec(mod); mod.loader.exec_module(R)
stage = os.environ["P04_SHELF_QA_CASE"]
out = {"maya_api":c.about(apiVersion=True),"stage":stage}

def finish(error=None):
    out["status"] = "HOLD" if error else "PASS"
    if error: out["error"]=error
    (root/(stage+"-result.json")).write_text(json.dumps(out,indent=2))
    qc.QTimer.singleShot(50,lambda: c.quit(force=True))

def later(ms, f):
    def wrapper():
        try: f()
        except Exception: finish(traceback.format_exc())
    qc.QTimer.singleShot(ms,wrapper)

def scene():
    nodes=c.ls(long=True) or []
    return (tuple(sorted(c.ls(nodes,uuid=True) or [])), tuple(c.ls(sl=True,long=True) or []),
            c.file(q=True,sn=True),c.file(q=True,modified=True))

def handles(p):
    return [p+"|"+s.split("|")[-1] for s in (c.shelfLayout(p,q=True,childArray=True) or [])]

def widget(ch):
    return wrapInstance(int(mui.MQtUtil.findControl(ch)),qw.QWidget)

def readback(p, card=None):
    rows=[]; widgets=[]
    for ch in handles(p):
        w = widget(ch); widgets.append(w)
        rows.append({"label":c.shelfButton(ch,q=True,label=True),"style":c.shelfButton(ch,q=True,style=True),
                     "button_type":w.metaObject().className(),"actual_width":w.width(),"actual_height":w.height(),
                     "visible":w.isVisible(),"enabled":w.isEnabled(),
                     "image":Path(c.shelfButton(ch,q=True,image1=True) or "").name,
                     "command_sha":R.sha(c.shelfButton(ch,q=True,command=True).encode())})
    if widgets and card:
        parent=widgets[0].parentWidget()
        rect=qc.QRect()
        for w in widgets:
            rect=rect.united(qc.QRect(w.mapTo(parent,qc.QPoint(0,0)),w.size()))
        assert parent.grab(rect).save(str(root/card))
    return rows

def exclusions(top):
    # Actual other shelves, UI identities, callbacks and selected tab, plus the scene.
    tabs = c.shelfTabLayout(top,q=True,childArray=True)
    neighbor=[]
    for n in tabs:
        p=top+"|"+n.split("|")[-1]
        if p.endswith("|"+R.NAME): continue
        children=handles(p)
        neighbor.append((p,int(mui.MQtUtil.findLayout(p)),[(v,c.shelfButton(v,q=True,command=True)
            if c.shelfButton(v,exists=True) else None) for v in children]))
    protected = ("mesh_scout_maya","mesh_scout_receiver","operator_host.bootstrap")
    return (scene(),tabs,neighbor,c.shelfTabLayout(top,q=True,selectTab=True),tuple(sys.modules.get(k) for k in protected))

def hold(fn, why):
    try: fn()
    except RuntimeError as ex:
        assert why in str(ex), str(ex)
    else: raise AssertionError("missing HOLD: "+why)


def test_surviving_disconnect(top, path, obj, original, disk):
    # Reproduce the actual primary readback: only the authenticated Disconnect survived.
    c.deleteUI(handles(path)[0], control=True)
    survivor=handles(path)[0]
    survivor_id=int(mui.MQtUtil.findControl(survivor))
    assert c.shelfButton(survivor,q=True,label=True)=="Disconnect"
    # During an ordinary Maya exit the sole remaining native child is saved to disk, too.
    R.backup_once(obj.backup,original)
    c.saveShelf(path,(disk.parent/R.STEM).as_posix())
    partial=disk.read_bytes()
    assert partial==R.disconnect_only(original)
    disk.write_bytes(partial+b"// unrelated change")
    hold(obj.apply,"SHELF_SHA")
    assert handles(path)==[survivor]
    disk.write_bytes(partial)
    out["before"]=readback(path)
    snapshot=exclusions(top)
    shelf_id=int(mui.MQtUtil.findLayout(path))

    class RejectMove:
        def __getattr__(self,name):
            return getattr(c,name)
        def shelfLayout(self,*args,**kwargs):
            result=c.shelfLayout(*args,**kwargs)
            if "position" in kwargs:
                raise RuntimeError("TEST_MOVE_DENIED")
            return result
    obj.c=RejectMove()
    try:
        hold(obj.apply,"TEST_MOVE_DENIED")
        assert handles(path)==[survivor] and disk.read_bytes()==partial
    finally:
        obj.c=c
    out["move_failure_restored_single_survivor"]=True
    publish=R.replace_checked
    def after_commit(f,a,b):
        publish(f,a,b)
        if b!=partial:raise OSError("TEST_AFTER_PUBLISH")
    R.replace_checked=after_commit
    try:
        try:obj.apply()
        except OSError as err:assert str(err)=="TEST_AFTER_PUBLISH"
        else:raise AssertionError("missing write failure")
        assert disk.read_bytes()==partial and handles(path)==[survivor]
    finally:R.replace_checked=publish
    out["exact_singleton_rollback"]=True
    # A hidden but owned shelf is a valid starting point. No other tab should become selected.
    neighbor=next(n for n in c.shelfTabLayout(top,q=True,childArray=True) if n.split("|")[-1]!=R.NAME)
    c.shelfTabLayout(top,e=True,selectTab=neighbor)
    qw.QApplication.processEvents()
    inactive=exclusions(top)
    out["inactive_before"]=readback(path)
    out["applied"]=obj.apply()
    assert exclusions(top)==inactive and out["applied"]["created"]==1
    out["inactive_tab_preserved"]=True
    assert int(mui.MQtUtil.findControl(handles(path)[1]))==survivor_id
    assert obj.backup.read_bytes()==original
    assert (bundle/("before-"+R.sha(partial)+".mel.bak")).read_bytes()==partial
    out["both_exact_backups"]=True
    c.shelfTabLayout(top,e=True,selectTab=R.NAME)
    def after():
        assert int(mui.MQtUtil.findLayout(path))==shelf_id
        rows=readback(path,"survivor.png")
        assert [r["label"] for r in rows]==["FORGE","Disconnect"]
        assert all(r["visible"] and r["enabled"] and r["actual_width"]>=80 for r in rows)
        out["visible_readback"]=rows
        out["repeat"]=obj.apply()
        assert out["repeat"]["created"]==out["repeat"]["restyled"]==0 and not out["repeat"]["file_written"]
        assert scene()==snapshot[0] and int(mui.MQtUtil.findControl(handles(path)[1]))==survivor_id
        for ctrl in handles(path):QtTest.QTest.mouseClick(widget(ctrl),qc.Qt.MouseButton.LeftButton)
        assert (root/"clicks").read_text().splitlines()==list(R.BUTTONS)
        out["same_disconnect_scene_and_two_clicks"]=True
        (root/"direct.mel.bin").write_bytes(disk.read_bytes())
        c.saveShelf(path,(disk.parent/R.STEM).as_posix())
        assert R.recognized_native(disk.read_bytes(),original,bundle)
        out["saved_native_recognized"]=True
        c.savePrefs(general=True)
        finish()
    later(550,after)

def start():
    main=wrapInstance(int(mui.MQtUtil.mainWindow()),qw.QWidget)
    main.setAttribute(qc.Qt.WidgetAttribute.WA_ShowWithoutActivating,True)
    main.showNormal()
    top=mel.eval('global string $gShelfTopLevel; $p04testTop=$gShelfTopLevel;')
    path=top+"|"+R.NAME
    shelfdir=Path(c.internalVar(userPrefDir=True))/"shelves"; shelfdir.mkdir(exist_ok=True)
    disk=shelfdir/(R.STEM+".mel")
    script=Path(c.internalVar(userScriptDir=True))/"mesh_scout_forge_p04.py"
    mpath=root/"qa-pins.json"
    if stage.startswith("cold"):
        meta=json.loads(mpath.read_text())
        obj=R.Repair(bundle,meta["entry"],meta["shelf"])
        # Real startup: never create a missing layout/control to make this pass.
        assert c.shelfLayout(path,exists=True), "native restart lost registered shelf"
        c.shelfTabLayout(top,e=True,selectTab=R.NAME)
        mel.eval("setShelfVisible 1;")
        def verify_cold():
            baseline=exclusions(top)
            out["startup_readback"]=readback(path,stage+".png")
            assert [v["label"] for v in out["startup_readback"]]==list(R.BUTTONS)
            assert all(v["actual_width"]>=80 and v["visible"] and v["enabled"] for v in out["startup_readback"])
            out["repeat"]=obj.apply()
            assert out["repeat"]["created"]==out["repeat"]["restyled"]==0 and not out["repeat"]["file_written"]
            assert baseline==exclusions(top); out["other_state_unchanged"]=True
            finish()
        later(550,verify_cold);return

    assert not c.shelfLayout(path,exists=True) and not disk.exists() and not script.exists()
    # Synthetic, visible native buttons call this sealed canary, not a real Receiver.
    script.parent.mkdir(exist_ok=True,parents=True)
    script.write_text("from pathlib import Path\n"+ "target=Path("+repr(str(root/"clicks"))+")\n"+
        "def show():\n    with target.open('a') as f: f.write('FORGE\\n')\n"+
        "def disconnect():\n    with target.open('a') as f: f.write('Disconnect\\n')\n")
    pin=R.sha(script.read_bytes()); tag="mesh-scout-forge-p04:"+pin
    c.shelfLayout(R.NAME,parent=top)
    c.shelfTabLayout(top,e=True,selectTab=R.NAME)
    mel.eval("setShelfVisible 1;")
    idx=c.shelfTabLayout(top,q=True,selectTabIndex=True)
    for key,value in (("shelfName",R.NAME),("shelfFile",R.STEM)):
        c.optionVar(stringValue=(key+str(idx),value))
    c.optionVar(intValue=("shelfLoad"+str(idx),1))
    c.optionVar(intValue=("selectedShelf",idx))
    c.optionVar(intValue=("numShelves",idx))
    # Construct Maya's real native-saved 9-pixel shelf with the two sealed commands.
    for label,(fn, _, _, note) in R.BUTTONS.items():
        c.shelfButton(parent=path,label=label,sourceType="python",command=R.action(script,pin,fn),
                      docTag=tag,annotation=note)
    mel.eval('shelfStyle "iconOnly" "Small" "'+R.NAME+'";')
    qw.QApplication.processEvents()
    for ch in handles(path): c.shelfButton(ch,e=True,width=9,visible=True)
    qw.QApplication.processEvents()
    c.saveShelf(path,(shelfdir/R.STEM).as_posix())
    original=disk.read_bytes()
    obj=R.Repair(bundle,pin,R.sha(original))
    mpath.write_text(json.dumps({"entry":pin,"shelf":R.sha(original)}))
    # Use a nonempty QA scene to detect unintended operations.
    c.polyCube(name="QA_protected"); c.select("QA_protected")
    before=exclusions(top); layout_id=int(mui.MQtUtil.findLayout(path))
    out["blank_native_readback"]=readback(path,"before.png")
    assert len(out["blank_native_readback"])==2 and all(not v["image"] and v["actual_width"]<=10 for v in out["blank_native_readback"])
    obj.scan()
    if stage=="survivor":
        test_surviving_disconnect(top,path,obj,original,disk)
        return
    # Foreign controls are not repaired/deleted. A forged command with the right tag/label is rejected.
    extra=c.shelfButton(parent=path,label="Neighbor",command="pass")
    hold(obj.apply,"FOREIGN_OR_DUPLICATE")
    assert c.shelfButton(extra,exists=True); c.deleteUI(extra)
    old=handles(path)[0]; cb=c.shelfButton(old,q=True,command=True)
    c.shelfButton(old,e=True,sourceType="python",command="pass")
    hold(obj.apply,"FOREIGN_COMMAND")
    c.shelfButton(old,e=True,sourceType="python",command=cb)
    vcc=[]
    c.shelfButton(old,e=True,visible=False)
    c.shelfButton(old,e=True,visibleChangeCommand=lambda *_:vcc.append(True))
    hold(obj.apply,"FOREIGN_COMMAND")
    assert not vcc
    c.shelfButton(old,e=True,visibleChangeCommand="")
    c.shelfButton(old,e=True,visible=True)
    c.shelfLayout(path,e=True,docTag="foreign")
    hold(obj.apply,"FOREIGN_LAYOUT"); c.shelfLayout(path,e=True,docTag="")
    disk.write_bytes(original+b"// unexpected")
    hold(obj.apply,"ORIGINAL_SHA"); disk.write_bytes(original)
    raw=script.read_bytes(); script.write_bytes(raw+b"# drift")
    hold(obj.apply,"ENTRY_SHA");script.write_bytes(raw)
    out["denied"]=["foreign child","forged command","foreign visibility callback","foreign layout","shelf hash","entry hash"]
    otherfile=c.optionVar(q="shelfFile1")
    c.optionVar(stringValue=("shelfFile1",R.STEM))
    try: hold(obj.apply,"REGISTRATION")
    finally: c.optionVar(stringValue=("shelfFile1",otherfile))
    out["denied"].append("shared registration")
    def break_publish(*args): raise RuntimeError("TEST_PUBLISH_DENIED")
    publish=R.replace_checked
    R.replace_checked=break_publish
    try:
        hold(obj.apply,"TEST_PUBLISH_DENIED")
        assert disk.read_bytes()==original and all(not c.shelfButton(v,q=True,image1=True) for v in handles(path))
    finally: R.replace_checked=publish
    out["existing_controls_rolled_back"]=True
    # Existing but invisible controls must retain their native identities.
    ids=[int(mui.MQtUtil.findControl(v)) for v in handles(path)]
    out["restyle"]=obj.apply()
    assert out["restyle"]["restyled"]==2 and out["restyle"]["created"]==0
    assert ids==[int(mui.MQtUtil.findControl(v)) for v in handles(path)]
    assert obj.backup.read_bytes()==original
    out["backup_byte_exact"]=True
    # QA fixture resets ONLY these test controls; production code cannot reset a tab.
    for v in handles(path): c.deleteUI(v,control=True)
    assert not handles(path)
    try: mel.eval("loadNewShelf "+json.dumps(disk.as_posix())+";")
    except RuntimeError as exc:
        # MAYA may localize or omit the error from the Python wrapper; Maya log retains the native message.
        out["native_collision"]=str(exc).split("\n")[-1][:180]
    else: raise AssertionError("native loader incorrectly allowed duplicate name")
    assert not handles(path); out["after_duplicate_loader_children"]=0
    disk.write_bytes(original)
    R.replace_checked=break_publish
    try:
        hold(obj.apply,"TEST_PUBLISH_DENIED")
        assert not handles(path) and disk.read_bytes()==original
    finally: R.replace_checked=publish
    out["new_controls_rolled_back"]=True
    def postcommit(target,a,b):
        publish(target,a,b)
        if b!=original: raise OSError("TEST_POSTCOMMIT")
    R.replace_checked=postcommit
    try:
        try: obj.apply()
        except OSError as ex: assert str(ex)=="TEST_POSTCOMMIT"
        else: raise AssertionError("post-commit fault not observed")
        assert disk.read_bytes()==original and not handles(path)
    finally: R.replace_checked=publish
    out["disk_and_ui_postcommit_rollback"]=True
    out["empty_repair"]=obj.apply()
    assert out["empty_repair"]["created"]==2 and out["empty_repair"]["restyled"]==0
    out["repeat"]=obj.apply()
    assert out["repeat"]["created"]==out["repeat"]["restyled"]==0 and not out["repeat"]["file_written"]
    def done():
        rows=readback(path,"repaired.png");out["repaired_readback"]=rows
        assert [v["label"] for v in rows]==list(R.BUTTONS)
        assert all(v["visible"] and v["enabled"] and v["actual_width"]>=80 for v in rows)
        for v in handles(path): QtTest.QTest.mouseClick(widget(v),qc.Qt.MouseButton.LeftButton)
        out["real_qt_clicks"]=(root/"clicks").read_text().splitlines()
        assert out["real_qt_clicks"]==list(R.BUTTONS)
        assert before==exclusions(top) and int(mui.MQtUtil.findLayout(path))==layout_id
        out["same_layout_other_shelves_scene_selection_receiver_unchanged"]=True
        # Real Maya serialization, not a hand-built fixture; next GUI process loads it.
        (root/"direct.mel.bin").write_bytes(disk.read_bytes())
        c.saveShelf(path,(shelfdir/R.STEM).as_posix())
        out["native_resave_recognized"]=R.recognized_native(disk.read_bytes(),original,bundle)
        out["native_resave_sha"]=R.sha(disk.read_bytes())
        assert out["native_resave_recognized"], "native persisted form rejected"
        assert obj.apply()["file_written"] is False
        c.savePrefs(general=True)
        finish()
    later(500,done)

later(1000,start)
