"""Drop in a Maya viewport to add a separate After Import shelf button."""
from pathlib import Path
import sys


def open_panel():
    folder = str(Path(__file__).resolve().parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    from maya_after_import import show
    show()


def onMayaDroppedPythonFile(*_args):
    from maya import cmds, mel

    top = mel.eval('$meshScoutShelves = $gShelfTopLevel')
    name = 'MeshScout_Repair'
    shelf = next((child for child in cmds.tabLayout(top, query=True, childArray=True) or []
                  if child.rsplit('|', 1)[-1] == name), None)
    if not shelf:
        shelf = cmds.shelfLayout(name, parent=top)
    path = str(Path(__file__).resolve())
    command = f"import runpy\nrunpy.run_path({path!r})['open_panel']()"
    for item in cmds.shelfLayout(shelf, query=True, childArray=True) or []:
        if cmds.shelfButton(item, exists=True) and cmds.shelfButton(item, query=True, docTag=True) == 'MeshScoutP013':
            cmds.shelfButton(item, edit=True, command=command)
            break
    else:
        cmds.shelfButton(parent=shelf, label='Repair + Quads', annotation='Mesh Scout · После импорта',
                         image1='polyMergeVertex.png', sourceType='python', command=command, docTag='MeshScoutP013')
    open_panel()
