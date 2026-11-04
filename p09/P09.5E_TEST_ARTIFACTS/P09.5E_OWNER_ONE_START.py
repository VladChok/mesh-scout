import sys, os, json, hashlib
from pathlib import Path
import maya.cmds as cmds

_EXPECTED_OLD_BRIDGE_SHA = "c0bdcd2c031087d86d3279d5e8e51de65ba19aba90478a27112b72a4867b0280"
m = sys.modules.get("mesh_scout_maya")
state = getattr(m, "_STATE", None) if m else None
state = state if isinstance(state, dict) else {}

def safe_queue_size(value):
    try:
        return value.qsize() if value is not None else None
    except Exception:
        return None

def status_flags(value):
    value = str(value or "").lower()
    return {
        "stopped": "останов" in value or "stopped" in value,
        "connected": "подключ" in value or "ready" in value or "running" in value,
        "error": any(t in value for t in ("error", "ошиб", "failed", "hold", "не удалось")),
        "config": any(t in value for t in ("config", "pair", "ключ", "токен")),
        "timer": "timer" in value or "mtimer" in value,
        "port_conflict": "10048" in value or "address already in use" in value,
    }

def current_state():
    rec = state.get("receiver")
    server = getattr(rec, "server", None)
    thread = getattr(rec, "thread", None)
    try:
        socket_open = server.fileno() >= 0 if server is not None else None
    except Exception:
        socket_open = None
    return {
        "pid": os.getpid(),
        "receiver": rec is not None,
        "http_thread_alive": thread.is_alive() if thread is not None else None,
        "socket_open": socket_open,
        "server_port": server.server_address[1] if server is not None else None,
        "timer": state.get("timer") is not None,
        "timer_callback": state.get("timer_callback") is not None,
        "pending_receiver": state.get("pending_receiver") is not None,
        "enabled": state.get("enabled"),
        "busy": state.get("busy") is not None,
        "ready_queue": safe_queue_size(state.get("ready")),
        "status_flags": status_flags(state.get("status")),
        "scene_modified": cmds.file(q=True, modified=True),
        "scene_named": bool(cmds.file(q=True, sceneName=True)),
    }

source_ok = False
try:
    source_path = Path(m.__file__).resolve() if m else None
    user_scripts = Path(cmds.internalVar(userScriptDir=True)).resolve()
    if source_path and source_path.is_file():
        source_ok = (source_path.is_relative_to(user_scripts) and
                     hashlib.sha256(source_path.read_bytes()).hexdigest() == _EXPECTED_OLD_BRIDGE_SHA)
except Exception:
    pass

before = current_state()
reasons = []
if m is None or not callable(getattr(m, "start", None)):
    reasons.append("BRIDGE_MODULE_NOT_READY")
if not source_ok:
    reasons.append("OLD_INSTALLED_SOURCE_SHA_OR_PATH_CHANGED")
if before["receiver"] or before["timer"] or before["timer_callback"] or before["pending_receiver"]:
    reasons.append("EXISTING_BRIDGE_RESOURCES")
if before["busy"]:
    reasons.append("BUSY_JOB")
if before["ready_queue"] is None or before["ready_queue"] != 0:
    reasons.append("READY_QUEUE_UNKNOWN_OR_NOT_EMPTY")
if before["enabled"] is True:
    reasons.append("STALE_DISPATCH_FLAG")
if before["scene_modified"]:
    reasons.append("UNSAVED_SCENE")
if getattr(sys, "_meshscout_p095e_start_attempted", False):
    reasons.append("ONE_START_ALREADY_ATTEMPTED")

print("P095E_PREFLIGHT", json.dumps({
    "pid": before["pid"], "module_loaded": m is not None,
    "old_source_sha_matches": source_ok, "before": before,
    "pass": not reasons, "hold_reasons": reasons
}, ensure_ascii=False))

if not reasons:
    sys._meshscout_p095e_start_attempted = True
    call_error = None
    try:
        m.start()  # EXACTLY ONE CALL; may enable HTTP listener, timer and UI
    except Exception as exc:
        call_error = {
            "type": type(exc).__name__,
            "errno": getattr(exc, "errno", None),
            "winerror": getattr(exc, "winerror", None)
        }
    after = current_state()
    print("P095E_ONE_START_RESULT", json.dumps({
        "pid": os.getpid(), "attempt_count": 1,
        "caught_exception": call_error, "after": after,
        "scene_flag_unchanged": after["scene_modified"] == before["scene_modified"],
    }, ensure_ascii=False))
else:
    print("P095E_NOT_EXECUTED: preflight HOLD; start() call count=0")
