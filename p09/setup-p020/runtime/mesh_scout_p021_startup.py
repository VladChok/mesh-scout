"""Start the session service after the already-approved Maya Receiver hook."""
from pathlib import Path
import sys


def start():
    from maya import cmds

    if cmds.about(batch=True) or cmds.about(apiVersion=True) != 20260300:
        return
    folder = Path(__file__).resolve().parent / 'AfterImport/p09/tripo-p013'
    # The existing shelf imports this name. Make its panel a view of this
    # instance without rewriting either shelf or the installed P01.9 package.
    for name in ('maya_after_import', 'import_job', 'after_import_service'):
        current = sys.modules.get(name)
        if current is not None and Path(current.__file__).resolve().parent != folder:
            cmds.warning('Mesh Scout P02.1 HOLD: an earlier After Import module is already loaded.')
            return
    sys.path.insert(0, str(folder))
    import maya_after_import

    return maya_after_import.start()
