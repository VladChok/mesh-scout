"""Run the extracted artist lab in a disposable Maya GUI profile."""

import json
import os
from pathlib import Path
import runpy
import sys
import traceback
from types import ModuleType

from maya import cmds, utils
from maya.api import OpenMaya as om
from PySide6.QtCore import QTimer


OUT = Path(os.environ['MESHSCOUT_V2_QA_DIR'])
LAUNCH = Path(os.environ['MESHSCOUT_V2_LAUNCH'])


def shape(root):
    [mesh] = cmds.listRelatives(root, shapes=True, noIntermediate=True, fullPath=True, type='mesh')
    return mesh


def fixture(ms):
    root = cmds.createNode('transform', name='AuthoredMixed')
    points = [om.MPoint(x, y, 0) for y in range(2) for x in range(4)]
    faces = [(0, 1, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6)]
    fn = ms._new_shape(root, points, faces)
    fn.setUVs([p.x / 3 for p in points], [p.y for p in points], 'map1')
    fn.assignUVs([len(face) for face in faces], [i for face in faces for i in face], 'map1')
    edges = list(range(fn.numEdges))
    fn.setEdgeSmoothings(edges, [True] * len(edges))
    fn.cleanupEdgeSmoothing()
    fn.updateSurface()
    cmds.sets(fn.fullPathName(), edit=True, forceElement='initialShadingGroup')
    cmds.polyTriangulate(f'{fn.fullPathName()}.f[0]', constructionHistory=True)
    return root


def capture(name):
    cmds.refresh(force=True)
    image = OUT / f'{name}.png'
    cmds.playblast(completeFilename=str(image), format='image', compression='png', viewer=False,
                   offScreen=True, showOrnaments=False, widthHeight=(1120, 690), percent=100,
                   frame=[1], forceOverwrite=True)
    assert image.is_file(), image


def camera():
    panel = 'modelPanel4'
    cmds.setFocus(panel)
    view, view_shape = cmds.camera(name='ArtistComparisonCamera')
    cmds.setAttr(view_shape + '.orthographic', True)
    cmds.setAttr(view_shape + '.orthographicWidth', 3.55)
    cmds.xform(view, worldSpace=True, translation=(1.5, .5, 5), rotation=(0, 0, 0))
    cmds.modelPanel(panel, edit=True, camera=view)
    cmds.modelEditor(panel, edit=True, displayAppearance='smoothShaded', wireframeOnShaded=True,
                     displayTextures=False, grid=False, headsUpDisplay=False, cameras=False, lights=False)


def run():
    assert not cmds.about(batch=True)
    cmds.file(new=True, force=True)
    foreign_module = ModuleType('MeshScout_Quads')
    sys.modules['MeshScout_Quads'] = foreign_module
    original_paths = sys.path[:]
    launch = runpy.run_path(str(LAUNCH))
    artist, button = launch['show']()
    assert cmds.window(artist, query=True, visible=True) and 'MeshScoutQuadTool|' in button
    assert cmds.button(button, query=True, label=True) == 'Smart Quads V2 · ручной режим'
    lab = launch['load_panel']()
    assert sys.modules['MeshScout_Quads'] is foreign_module
    assert lab.ms.__file__ == str(LAUNCH.parent / 'deps/MeshScout_Quads.py')
    panel = lab.show()
    assert panel.policy() == lab.NormalPolicy.STRICT
    ms = lab.ms
    root = fixture(ms)
    mesh = shape(root)
    original = lab.source_state(ms._Source(mesh))
    sentinel = cmds.polyCube(name='OtherArtistObject', constructionHistory=False)[0]
    cmds.move(20, 1, 0, sentinel)
    other = lab.source_state(ms._Source(shape(sentinel)))

    [v1] = ms.build_copies([mesh], approximate=False)
    assert v1['mode'] == 'history' and v1['joined'] == 1 and (v1['quads'], v1['triangles']) == (1, 4), v1
    v1_mesh = shape(v1['mesh'])
    source = ms._Source(v1_mesh)
    original_v1 = lab.source_state(source)
    edge_ids = {lab.edge(*source.fn.getEdgeVertices(i)): i for i in range(source.fn.numEdges)}
    planned = (1, 6)
    planned_faces = source.edges[planned][1]
    keep = (2, 7)
    guide = next(i for i, row in enumerate(source.faces) if len(row) == 4)
    cmds.select(f'{v1_mesh}.f[{guide}]', replace=True)
    panel.action(panel.marks.mark_guides)
    cmds.select(f'{v1_mesh}.e[{edge_ids[keep]}]', replace=True)
    panel.action(panel.marks.mark_edges, True)
    cmds.select(f'{v1_mesh}.e[{edge_ids[planned]}]', replace=True)
    panel.action(panel.marks.mark_edges, False)

    camera()
    cmds.setAttr(root + '.visibility', False)
    cmds.select(clear=True)
    capture('v1')
    components = [f'{v1_mesh}.f[{i}]' for i in planned_faces]
    cmds.select(components, replace=True)
    starting_selection = om.MGlobal.getActiveSelectionList().getSelectionStrings()
    before_nodes = cmds.ls(dag=True, long=True)
    preview = panel.show_preview(True)
    assert preview is not None, cmds.text(panel.status, query=True, label=True)
    selected_path, selected_component = om.MGlobal.getActiveSelectionList().getComponent(0)
    assert selected_path.fullPathName() == v1_mesh
    assert list(om.MFnSingleIndexedComponent(selected_component).getElements()) == [edge_ids[planned]]
    assert preview.plan.result.selected == {planned}
    assert cmds.ls(dag=True, long=True) == before_nodes
    assert lab.source_state(ms._Source(v1_mesh)) == original_v1
    capture('preview')
    panel.cancel_preview()
    assert om.MGlobal.getActiveSelectionList().getSelectionStrings() == starting_selection

    assert panel.show_preview(True)
    cmds.select(sentinel, replace=True)
    assert panel.apply(True) is None
    assert cmds.ls(selection=True, long=True) == [f'|{sentinel}']
    assert cmds.ls(dag=True, long=True) == before_nodes

    cmds.select(components, replace=True)
    assert panel.show_preview(True)
    cmds.xform(v1['mesh'], worldSpace=True, translation=(0, 0, 1))
    assert panel.apply(True) is None
    assert cmds.ls(dag=True, long=True) == before_nodes
    cmds.xform(v1['mesh'], worldSpace=True, translation=(0, 0, 0))
    assert lab.source_state(ms._Source(v1_mesh)) == original_v1

    assert panel.show_preview(True)
    v2 = panel.apply(True)
    assert v2 and v2['joined'] == 1, cmds.text(panel.status, query=True, label=True)
    assert om.MGlobal.getActiveSelectionList().getSelectionStrings() == starting_selection
    v2_mesh = shape(v2['output'])
    target = ms._Source(v2_mesh)
    assert set(source.edges) - set(target.edges) == {planned}
    assert keep in target.edges and (2, 2) == tuple(sum(len(f) == n for f in target.faces) for n in (4, 3))
    assert lab.source_state(ms._Source(v1_mesh)) == original_v1
    assert lab.source_state(ms._Source(mesh)) == original
    assert lab.source_state(ms._Source(shape(sentinel))) == other
    assert sys.path == original_paths

    for mode in (lab.NormalPolicy.LOCK, lab.NormalPolicy.EDITABLE):
        cmds.select(components, replace=True)
        assert panel.show_preview(True)
        cmds.optionMenu(panel.normal_mode, edit=True, value=mode.value)
        panel.change_policy(mode.value)
        assert panel.preview is None and panel.policy() == mode
        assert om.MGlobal.getActiveSelectionList().getSelectionStrings() == starting_selection
        assert panel.show_preview(True).plan.policy == mode
        trial = panel.apply(True)
        assert trial and trial['joined'] == 1 and trial['normal_policy'] == mode, trial
        label = cmds.text(panel.status, query=True, label=True)
        assert mode.value in label and 'Strict Preserve' not in label
        assert ('изменённых углов' if mode == lab.NormalPolicy.EDITABLE else 'новых блокировок') in label
        cmds.delete(trial['output'])
    assert lab.source_state(ms._Source(v1_mesh)) == original_v1

    cmds.setAttr(v1['mesh'] + '.visibility', False)
    cmds.select(clear=True)
    capture('v2')
    output = OUT / 'v1-to-v2-mixed.mb'
    after = lab.source_state(target)
    cmds.file(rename=str(output))
    cmds.file(save=True, type='mayaBinary', force=True)
    cmds.file(str(output), open=True, force=True, executeScriptNodes=False)
    assert lab.source_state(ms._Source(v2_mesh)) == after
    assert lab.source_state(ms._Source(v1_mesh)) == original_v1
    assert lab.source_state(ms._Source(mesh)) == original
    return {'status':'PASS', 'maya_api':cmds.about(apiVersion=True), 'v1':[1, 4], 'v2':[2, 2],
            'preview_edges':1, 'preview_scene_nodes_preserved':True, 'preview_applied_exactly':True,
            'preview_cancel_restored_selection':True, 'stale_preview_held':True,
            'original_copy_and_unrelated_preserved':True, 'saved_readback':output.name,
            'gui_modes':[mode.value for mode in lab.NormalPolicy], 'mode_change_restores_preview_selection':True}


def main():
    try:
        evidence = run()
    except Exception:
        evidence = {'status':'FAIL', 'traceback':traceback.format_exc()}
    (OUT / 'artist.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    QTimer.singleShot(250, lambda: cmds.quit(force=True))


utils.executeDeferred(main)
