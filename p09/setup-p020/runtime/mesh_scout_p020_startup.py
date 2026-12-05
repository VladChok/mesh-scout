"""Start the pinned Maya bridge from the user's approved deferred setup hook."""
import hashlib
import json
import os
from pathlib import Path
import sys


def start():
    from maya import cmds

    if cmds.about(apiVersion=True) != 20260300:
        cmds.warning("Mesh Scout requires Maya 2026.3.")
        return
    root = Path(__file__).resolve().parent.parent
    cfg = json.loads((root / "config" / "setup-p020.json").read_text(encoding="utf-8"))
    blender = Path(cfg["blender"])
    try:
        with blender.open("rb") as executable:
            valid = hashlib.file_digest(executable, "sha256").hexdigest() == cfg["blender_sha256"]
    except OSError:
        valid = False
    if not valid:
        cmds.warning("Mesh Scout HOLD: select the qualified Blender 5.3.0 in Setup → Repair.")
        return
    os.environ["MESHSCOUT_BLENDER_EXE"] = str(blender)
    os.environ["MESHSCOUT_MAYA_IMPORT_ROOT"] = cfg["imports"]
    scripts = Path(cfg["maya_scripts"])
    existing = sys.modules.get("mesh_scout_maya")
    if existing and Path(existing.__file__).resolve().parent != scripts.resolve():
        cmds.warning("Mesh Scout HOLD: a Receiver from another Maya profile is loaded.")
        return
    sys.path.insert(0, str(scripts))
    import mesh_scout_maya

    mesh_scout_maya.start(show_ui=False)
