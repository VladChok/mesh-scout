import sys, os, json, hashlib
from pathlib import Path
import maya.cmds as cmds

m = sys.modules.get("mesh_scout_maya")  # never import/reload the Bridge
mr = sys.modules.get("mesh_scout_receiver")
st = getattr(m, "_STATE", {}) if m else {}
st = st if isinstance(st, dict) else {}
r = st.get("receiver")
app = Path(os.environ.get("LOCALAPPDATA", "C:/nonexistent")) / "MeshScout" / "maya"
try:
    maya_scripts = Path(cmds.internalVar(userScriptDir=True)).resolve()
except Exception:
    maya_scripts = None

def safe_module_path(value):
    if value is None:
        return {"loaded": False}
    try:
        p = Path(value).resolve()
        root = ("MAYA_USER_SCRIPTS" if maya_scripts and p.is_relative_to(maya_scripts)
                else "MESHSCOUT_APP" if p.is_relative_to(app.resolve())
                else "OTHER_PATH")
        return {"loaded": True, "root": root, "basename": p.name,
                "exists": p.is_file(),
                "disk_sha256": hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None}
    except Exception as exc:
        return {"loaded": True, "error_type": type(exc).__name__}

phases = {}
try:
    for job in list(getattr(r, "jobs", {}).values()):
        phase = str(job.get("status", "unknown")) if isinstance(job, dict) else "unknown"
        phase = phase if phase in {"receiving", "queued", "converting", "importing", "done", "error", "cancelled"} else "other"
        phases[phase] = phases.get(phase, 0) + 1
except RuntimeError:
    phases = {"snapshot_changed_during_read": True}

ids = sorted(cmds.ls(uuid=True) or [])
server = getattr(r, "server", None)
thread = getattr(r, "thread", None)
info = {
    "modules": {
        "maya_bridge": safe_module_path(getattr(m, "__file__", None)),
        "receiver": safe_module_path(getattr(mr, "__file__", None)),
        "converter_expected": safe_module_path(getattr(m, "CONVERT", None))
    },
    "receiver_present": r is not None,
    "http_thread_alive": thread.is_alive() if thread else None,
    "receiver_port": server.server_address[1] if server else None,
    "timer_handle_present": st.get("timer") is not None,
    "ticks_if_available": st.get("ticks"),
    "busy": st.get("busy") is not None,
    "queue_size": getattr(getattr(r, "queue", None), "qsize", lambda: None)(),
    "ready_size": getattr(st.get("ready"), "qsize", lambda: None)(),
    "job_phase_counts": phases,
    "scene": {
        "modified": cmds.file(q=True, modified=True),
        "has_filename": bool(cmds.file(q=True, sceneName=True)),
        "node_count": len(ids), "mesh_count": len(cmds.ls(type="mesh") or []),
        "uuid_set_sha256_16": hashlib.sha256("|".join(ids).encode("utf-8")).hexdigest()[:16]
    }
}
print("MESHSCOUT_P095B", json.dumps(info, ensure_ascii=False, sort_keys=True))

