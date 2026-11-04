import os, sys, json, re
from pathlib import Path
import maya.cmds as cmds

m = sys.modules.get("mesh_scout_maya")
s = getattr(m, "_STATE", {}) if m else {}
s = s if isinstance(s, dict) else {}
status = str(s.get("status") or "")
panel = bool(cmds.window("meshScoutMayaWindow", exists=True))
panel_status = ""
if panel and cmds.control("meshScoutMayaStatus", exists=True):
    panel_status = str(cmds.text("meshScoutMayaStatus", q=True, label=True))
def flags(v):
    v = v.casefold()
    return {
        "empty": not v,
        "stopped": "останов" in v or "stopped" in v,
        "connected": "подключ" in v or "ready" in v or "running" in v,
        "error": any(t in v for t in ("ошиб", "error", "failed", "не удалось", "hold")),
        "port_conflict": any(t in v for t in ("10048", "address already in use", "порт занят")),
        "connection_refused": "10061" in v or "connection refused" in v,
        "config": any(t in v for t in ("pair", "config", "ключ", "токен")),
        "timer": "timer" in v or "mtimer" in v,
    }
pair = getattr(m, "PAIR", None)
try:
    pair_exists = Path(pair).is_file() if pair is not None else None
except Exception:
    pair_exists = None
print("MESHSCOUT_P095D", json.dumps({
    "pid": os.getpid(),
    "module_loaded": m is not None,
    "status_flags": flags(status),
    "status_char_count": len(status),
    "panel_exists": panel,
    "panel_status_flags": flags(panel_status),
    "pair_file_exists_at_loaded_module_path": pair_exists,
    "receiver_present": s.get("receiver") is not None,
    "timer_handle_present": s.get("timer") is not None,
    "scene_modified": cmds.file(q=True, modified=True),
    "scene_named": bool(cmds.file(q=True, sceneName=True))
}, ensure_ascii=False))
