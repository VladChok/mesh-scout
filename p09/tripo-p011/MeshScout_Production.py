"""Drop in a Maya viewport once to add the Mesh Scout P01.1 shelf button."""
from pathlib import Path
import runpy
import sys


def onMayaDroppedPythonFile(*_args):
    import maya.cmds as cmds
    import maya.mel as mel

    top = mel.eval('$meshScoutShelf = $gShelfTopLevel')
    shelf = next((name for name in (cmds.tabLayout(top, query=True, childArray=True) or [])
                  if 'meshscout' in name.rsplit('|', 1)[-1].replace('_', '').casefold()), None)
    if not shelf:
        shelf = cmds.shelfLayout('MeshScout', parent=top)
    action = Path(__file__).resolve().with_name('launch.py')
    command = f"import runpy\nrunpy.run_path({str(action)!r})['launch']('maya')"
    for item in cmds.shelfLayout(shelf, query=True, childArray=True) or []:
        if cmds.shelfButton(item, exists=True) and cmds.shelfButton(item, query=True, docTag=True) == 'MeshScoutP011':
            cmds.shelfButton(item, edit=True, command=command)
            return
    cmds.shelfButton(parent=shelf, label='Mesh Scout', annotation='RAW / CLEAN / REPAIR',
                     image1='polyMergeVertex.png', sourceType='python', command=command, docTag='MeshScoutP011')
