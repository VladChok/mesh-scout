"""Run with mayapy -I -B test_maya_quads.py <path to MeshScout_Quads.py>."""
import importlib.util
import json
import sys
from pathlib import Path

import maya.standalone
maya.standalone.initialize(name="python")
import maya.api.OpenMaya as om
import maya.cmds as cmds


def load(path):
    spec = importlib.util.spec_from_file_location("mesh_scout_quad_test_subject", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = load(Path(sys.argv[1]))


def fixture(name, kind):
    root = cmds.createNode("transform", name=name)
    points = [om.MPoint(*p) for p in [(0,0,0), (1,0,0), (1,1,0), (0,1,0)]]
    faces = [(0,1,2), (0,2,3)]
    if kind == "disconnected":
        points.extend([points[0], points[2]])
        faces = [(0,1,2), (4,5,3)]
    if kind == "fold":
        points[3] = om.MPoint(0.5,0.5,1)
    fn = tool._new_shape(root, points, faces)
    if kind != "hard":
        fn.setEdgeSmoothings(list(range(fn.numEdges)), [True] * fn.numEdges)
    else:
        fn.setEdgeSmoothings(list(range(fn.numEdges)), [False] * fn.numEdges)
    fn.cleanupEdgeSmoothing()
    fn.updateSurface()
    cmds.sets(fn.fullPathName(), edit=True, forceElement="initialShadingGroup")
    fn.setUVs([0,1,1,0], [0,0,1,1], "map1")
    fn.assignUVs([3,3], [0,1,2,0,2,3], "map1")
    if kind == "uv_seam":
        uv = fn.createUVSet("second")
        fn.setUVs([0,1,1,0,0,1], [0,0,1,1,0,1], uv)
        fn.assignUVs([3,3], [0,1,2,4,5,3], uv)
    if kind == "colors":
        color = fn.createColorSet("paint", False, om.MFnMesh.kRGBA)
        fn.setColors([om.MColor(v) for v in [(1,0,0,1),(0,1,0,1),(0,0,1,1),(1,1,0,1)]], color)
        fn.assignColors([0,1,2,0,2,3], color)
    if kind == "material":
        sg = cmds.sets(renderable=True, empty=True, noSurfaceShader=True, name="secondSG")
        cmds.sets(fn.fullPathName() + ".f[1]", edit=True, forceElement=sg)
    if kind == "split_normals":
        fn.setFaceVertexNormals([om.MVector(0,0,1)]*3 + [om.MVector(0,1,0)]*3,
                                [0]*3+[1]*3, [0,1,2,0,2,3])
    return root, fn.fullPathName()


def run():
    results = {}
    for kind, count in [("plain",1), ("uv_seam",0), ("material",0), ("hard",0),
                        ("colors",1), ("split_normals",0), ("fold",0), ("disconnected",0)]:
        root, shape = fixture(kind, kind)
        expected = tool._Source(shape)
        cmds.rotate(12,25,54,root)
        cmds.move(3,7,9,root)
        cmds.xform(root, pivots=(1,0,0), objectSpace=True)
        cmds.select(root)
        result = tool.build_copies(hide_source=True)[0]
        assert result["joined"] == count, (kind, result)
        copy = result["mesh"]
        target = tool._Source(cmds.listRelatives(copy,shapes=True,fullPath=True)[0])
        assert target.uv.keys() == expected.uv.keys()
        assert target.colors.keys() == expected.colors.keys()
        if kind == "colors":
            assert list(target.colors["paint"][0]) == [target.faces[0][i] for i in range(4)]
        if kind == "uv_seam":
            assert target.uv["second"] == expected.uv["second"]
        if kind == "material":
            got = [om.MFnDependencyNode(target.shaders[i]).name() for i in target.shader_ids]
            assert got == [om.MFnDependencyNode(expected.shaders[i]).name() for i in expected.shader_ids]
        assert max(abs(a-b) for a,b in zip(cmds.xform(root,q=True,ws=True,m=True),
                                           cmds.xform(copy,q=True,ws=True,m=True))) < 1e-8
        assert max(abs(a-b) for a,b in zip(cmds.xform(root,q=True,ws=True,rp=True),
                                           cmds.xform(copy,q=True,ws=True,rp=True))) < 1e-8
        assert not cmds.getAttr(shape + ".visibility")
        cmds.undo()
        assert not cmds.objExists(copy) and cmds.getAttr(shape + ".visibility")
        assert tool._Source(shape).faces == expected.faces
        cmds.redo()
        assert cmds.objExists(copy)
        restored = tool._Source(cmds.listRelatives(copy,shapes=True,fullPath=True)[0])
        assert restored.faces == target.faces and restored.uv == target.uv
        results[kind] = count
    for kind in ("uv_seam", "material", "colors", "split_normals", "disconnected"):
        root, shape = fixture("full_"+kind, kind)
        original = tool._Source(shape)
        row = tool.build_copies([root], all_quads=True)[0]
        assert row["quads"] == 6 and row["triangles"] == 0
        copy_shape = cmds.listRelatives(row["mesh"], shapes=True, fullPath=True)[0]
        copied = tool._Source(copy_shape)
        for uv in original.uv:
            assert original.fn.getUvShellsIds(uv)[0] == copied.fn.getUvShellsIds(uv)[0], (kind, uv)
        assert set(copied.colors) == set(original.colors)
        if kind == "material":
            assert sorted(list(copied.shader_ids).count(i) for i in set(copied.shader_ids)) == [3,3]
        if kind == "disconnected":
            assert cmds.polyEvaluate(copy_shape, shell=True) == 2
        cmds.undo()
        assert not cmds.objExists(row["mesh"]) and tool._Source(shape).faces == original.faces
        results["all_quads_"+kind] = 6
    return results


if __name__ == "__main__":
    cmds.undoInfo(state=True)
    outcome = run()
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(outcome, indent=2))
    maya.standalone.uninitialize()
