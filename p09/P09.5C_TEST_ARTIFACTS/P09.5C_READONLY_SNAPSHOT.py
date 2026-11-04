import os, sys, json, hashlib
from pathlib import Path
import maya.cmds as cmds

scripts = Path(cmds.internalVar(userScriptDir=True)).resolve()

def module_info(name):
    module = sys.modules.get(name)
    if module is None:
        return {"loaded": False}
    src = getattr(module, "__file__", None)
    try:
        p = Path(src).resolve() if src else None
        return {"loaded": True,
                "root": ("MAYA_USER_SCRIPTS" if p and p.is_relative_to(scripts)
                         else "OTHER_PATH" if p else "NO_FILE"),
                "basename": p.name if p else None,
                "disk_sha256": hashlib.sha256(p.read_bytes()).hexdigest()
                               if p and p.is_file() else None}
    except Exception as exc:
        return {"loaded": True, "inspection_error": type(exc).__name__}

m = sys.modules.get("mesh_scout_maya")
st = getattr(m, "_STATE", {}) if m else {}
st = st if isinstance(st, dict) else {}
rec = st.get("receiver")
server = getattr(rec, "server", None)
thread = getattr(rec, "thread", None)
try:
    jobs = list(getattr(rec, "jobs", {}).values())
    phases = {}
    for job in jobs:
        state = str(job.get("status", "unknown")) if isinstance(job, dict) else "unknown"
        phases[state if state in {"queued", "receiving", "converting", "importing", "done", "error", "cancelled"} else "other"] = phases.get(state if state in {"queued", "receiving", "converting", "importing", "done", "error", "cancelled"} else "other", 0) + 1
except RuntimeError:
    phases = {"concurrent_change": True}

report = {
    "pid": os.getpid(), "maya_version": cmds.about(version=True),
    "modules": {"maya": module_info("mesh_scout_maya"),
                "receiver": module_info("mesh_scout_receiver")},
    "receiver_present": rec is not None,
    "http_thread_alive": thread.is_alive() if thread else None,
    "socket_open": server.fileno() >= 0 if server else None,
    "server_port": server.server_address[1] if server else None,
    "timer_handle_present": st.get("timer") is not None,
    "ticks_if_available": st.get("ticks"),
    "busy": st.get("busy") is not None,
    "queued_count": rec.queue.qsize() if rec and hasattr(rec, "queue") else None,
    "jobs": phases,
    "scene": {"modified": cmds.file(q=True, modified=True),
              "named": bool(cmds.file(q=True, sceneName=True)),
              "meshes": len(cmds.ls(type="mesh") or [])}
}
print("MESHSCOUT_P095C", json.dumps(report, ensure_ascii=False, sort_keys=True))
