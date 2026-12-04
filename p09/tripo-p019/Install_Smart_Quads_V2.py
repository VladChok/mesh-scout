"""Drop into Maya to register the packaged manual V2 launcher on its shelf."""
from pathlib import Path


def onMayaDroppedPythonFile(*_):
    from maya import cmds, mel

    launcher = Path(__file__).resolve().parent / 'SmartQuadsV2' / 'launch.py'
    if not launcher.is_file():
        raise RuntimeError('Mesh Scout Artist RC is missing SmartQuadsV2/launch.py')
    top = mel.eval('$meshScoutShelves = $gShelfTopLevel')
    name, tag = 'MeshScout_QuadsV2', 'MeshScoutV2ArtistRC'
    shelf = next((path for path in cmds.tabLayout(top, query=True, childArray=True) or []
                  if path.rsplit('|', 1)[-1] == name), None)
    if not shelf:
        shelf = cmds.shelfLayout(name, parent=top)
    command = f"import runpy\nrunpy.run_path({str(launcher)!r})['show']()"
    for item in cmds.shelfLayout(shelf, query=True, childArray=True) or []:
        if cmds.shelfButton(item, exists=True) and cmds.shelfButton(item, query=True, docTag=True) == tag:
            cmds.shelfButton(item, edit=True, command=command)
            break
    else:
        cmds.shelfButton(parent=shelf, label='Smart Quads V2', annotation='Mesh Scout · Smart Quads V2',
                         image1='polyQuad.png', sourceType='python', command=command, docTag=tag)
