"""Capture source, locked, and editable shading with the same Maya camera."""

import json
import math
import os
from pathlib import Path
import traceback

from maya import cmds, utils
from PySide6.QtCore import QTimer


RUN = Path(os.environ['MESHSCOUT_V2_QA_DIR']) / 'normal-policy'
OUT = RUN / 'views'


def capture():
    OUT.mkdir(exist_ok=True)
    files = []
    try:
        evidence = json.loads((RUN / 'policy-qa.json').read_bytes())
        for name, case in evidence['cases'].items():
            if case['modes']['Strict Preserve']['status'] != 'HOLD':
                continue
            cmds.file(str(RUN / case['artifact']), open=True, force=True, executeScriptNodes=False)
            locked = case['modes']['Lock & Preserve']
            variants = {'source': locked['source_shape'], 'locked': locked['mesh'],
                        'editable': case['modes']['Editable Smooth']['mesh']}
            roots = {name: path.rsplit('|', 1)[0] for name, path in variants.items()}
            setup_camera(roots['source'], name)
            for key, root in roots.items():
                for other in roots.values():
                    cmds.setAttr(other + '.visibility', other == root)
                cmds.refresh(force=True)
                file = OUT / f'{name}-{key}.png'
                cmds.playblast(completeFilename=str(file), format='image', compression='png', viewer=False,
                               offScreen=True, showOrnaments=False, widthHeight=(860, 720), percent=100,
                               frame=[1], forceOverwrite=True)
                if not file.is_file():
                    raise RuntimeError(f'Maya did not save {file.name}')
                files.append(file.name)
        result = {'status': 'PASS', 'files': files}
    except Exception:
        result = {'status': 'HOLD', 'error': traceback.format_exc(), 'files': files}
    (OUT / 'capture.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    QTimer.singleShot(250, lambda: cmds.quit(force=True))


def setup_camera(source, case):
    box = cmds.exactWorldBoundingBox(source)
    center = tuple((box[i] + box[i + 3]) * .5 for i in range(3))
    size = math.dist(box[:3], box[3:])
    focus = cmds.createNode('transform', name='ShadingComparisonFocus')
    cmds.xform(focus, worldSpace=True, translation=center)
    camera, camera_shape = cmds.camera(name='ShadingComparisonCamera')
    cmds.setAttr(camera_shape + '.orthographic', True)
    cmds.setAttr(camera_shape + '.orthographicWidth', size * 1.10)
    view = (.84, 1.47, 1.68) if case == 'maya_torus' else (.66, .54, 1.8)
    cmds.xform(camera, worldSpace=True, translation=tuple(value + size * v for value, v in zip(center, view)))
    cmds.delete(cmds.aimConstraint(focus, camera, aimVector=(0, 0, -1), upVector=(0, 1, 0)))
    cmds.delete(focus)
    panel = 'modelPanel4'
    cmds.setFocus(panel)
    cmds.modelPanel(panel, edit=True, camera=camera)
    cmds.modelEditor(panel, edit=True, displayAppearance='smoothShaded', wireframeOnShaded=False,
                     displayLights='default', grid=False, headsUpDisplay=False, cameras=False, lights=False)
    cmds.select(clear=True)


utils.executeDeferred(capture)
