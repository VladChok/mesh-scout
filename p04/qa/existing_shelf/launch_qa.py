"""Launch only a fresh Maya GUI, with a private app root and no startup hooks."""
import json, os, subprocess, sys, time
from pathlib import Path

base = Path(__file__).resolve().parent
assert sys.argv[1] in ("exercise","cold","cold-direct","survivor")
run = (base/"runs"/sys.argv[2]).resolve()
assert run.parent == (base/"runs").resolve()
assert not (run/(sys.argv[1]+"-result.json")).exists(), "use a fresh case/profile"
run.mkdir(parents=True, exist_ok=True)
for n in ("app", "local", "roaming", "tmp", "project", "imports"):
    (run/n).mkdir(exist_ok=True)
env = {k:v for k,v in os.environ.items() if not k.upper().startswith(
    ("MAYA","MESHSCOUT","PYTHON","MTOA","ARNOLD","OCIO","QT_","P04_"))}
env.update(MAYA_APP_DIR=str(run/"app"), MAYA_SKIP_USERSETUP_PY="1", PYTHONNOUSERSITE="1",
           PYTHONDONTWRITEBYTECODE="1", MAYA_DISABLE_CIP="1", MAYA_DISABLE_CER="1",
           MAYA_PROJECT=str(run/"project"), LOCALAPPDATA=str(run/"local"), APPDATA=str(run/"roaming"),
           TMP=str(run/"tmp"), TEMP=str(run/"tmp"), MESHSCOUT_MAYA_IMPORT_ROOT=str(run/"imports"),
           P04_SHELF_QA_ROOT=str(run), P04_SHELF_QA_CASE=sys.argv[1])
bundle = Path(sys.argv[3]).resolve() if len(sys.argv)>3 else base.parents[1]/"tools"/"shelf_repair"
env["P04_SHELF_QA_BUNDLE"]=str(bundle)
casefile="exercise" if sys.argv[1].startswith("cold") or sys.argv[1]=="survivor" else sys.argv[1]
if sys.argv[1]=="cold-direct":
    # Isolated fixture only: replay the exact bytes the repair wrote (before Maya resaved).
    path=run/"app"/"2026"/"prefs"/"shelves"/"shelf_MeshScout_FORGE.mel"
    import hashlib
    witness=json.loads((run/"exercise-result.json").read_bytes())
    before=path.read_bytes(); direct=(run/"direct.mel.bin").read_bytes()
    assert witness["status"]=="PASS" and hashlib.sha256(before).hexdigest()==witness["native_resave_sha"]
    assert hashlib.sha256(direct).hexdigest()==witness["empty_repair"]["after_sha"]
    path.write_bytes(direct)
code = 'import runpy;runpy.run_path('+repr(str(base/(casefile+".py")))+',run_name="__main__")'
exe = Path(sys.argv[4]) if len(sys.argv)>4 else Path(os.environ["ProgramFiles"])/"Autodesk/Maya2026/bin/maya.exe"
assert exe.is_absolute() and exe.is_file() and exe.name.lower()=="maya.exe"
with (run/(sys.argv[1]+".out")).open("w") as out:
    proc = subprocess.Popen([str(exe),"-noAutoloadPlugins","-log",str(run/(sys.argv[1]+".log")),
        "-command","python("+json.dumps(code)+")"],cwd=run/"project",env=env,
        stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    print("QA Maya PID",proc.pid,flush=True)
    result=run/(sys.argv[1]+"-result.json")
    for attempt in range(210):
        if result.is_file() or (proc.poll() is not None and attempt >= 15): break
        time.sleep(1)
    if result.is_file():
        status=json.loads(result.read_text())
        print(status.get("status"),status.get("error",""),flush=True)
        try: proc.wait(timeout=12)
        except subprocess.TimeoutExpired: pass
        sys.exit(0 if status.get("status")=="PASS" else 1)
    print("No QA result; launcher exit:",proc.poll(),"; no other process was signalled.",flush=True)
    sys.exit(2)
