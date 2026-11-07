"""Run with mayapy -I -B test_maya_quads.py <path to MeshScout_Quads.py>."""
import importlib.util
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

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
    root, shape = fixture("ambiguousSquare", "plain")
    cmds.select(root)
    baseline = set(cmds.ls(dag=True, long=True))
    for options in ({}, {"all_quads": True}):
        try:
            tool.build_copies([root], hide_source=True, **options)
        except ValueError:
            assert set(cmds.ls(dag=True, long=True)) == baseline and cmds.getAttr(shape + ".visibility")
            assert cmds.ls(selection=True) == [root]
        else:
            raise AssertionError("Silent inference or subdivision on a triangle-only source")
    results["no_guess_without_consent"] = True
    for kind, count in [("plain",1), ("uv_seam",0), ("material",0), ("hard",0),
                        ("colors",1), ("split_normals",0), ("fold",0), ("disconnected",0)]:
        root, shape = fixture(kind, kind)
        expected = tool._Source(shape)
        cmds.rotate(12,25,54,root)
        cmds.move(3,7,9,root)
        cmds.xform(root, pivots=(1,0,0), objectSpace=True)
        cmds.select(root)
        result = tool.build_copies(hide_source=True, approximate=True)[0]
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
    results.update(history_cases())
    return results


def history_cases():
    # The very same four visible triangles can come from either mixed topology.
    # One pair is an original quad; the adjacent, equally flat pair is two real triangles.
    points = [om.MPoint(*p) for p in [(0,0,0),(1,0,0),(2,0,0),(2,1,0),(1,1,0),(0,1,0)]]
    original_quads = [(0,1,4,5),(1,2,3,4)]
    def obj(name, loops):
        root = cmds.createNode("transform", name=name)
        fn = tool._new_shape(root, points, loops)
        cmds.sets(fn.fullPathName(), edit=True, forceElement="initialShadingGroup")
        fn.setEdgeSmoothings(list(range(fn.numEdges)), [True]*fn.numEdges)
        fn.cleanupEdgeSmoothing()
        fn.setUVs([p.x/2 for p in points], [p.y for p in points], "map1")
        fn.assignUVs([len(loop) for loop in loops], [v for loop in loops for v in loop], "map1")
        return root
    def current(root):
        shape = cmds.listRelatives(root, shapes=True, noIntermediate=True, fullPath=True)[0]
        return tool._Source(shape)
    def signature(loops):
        return sorted(tool._oriented(loop) for loop in loops)
    probe = obj("chooseNativeDiagonals", original_quads)
    cmds.polyTriangulate(probe, constructionHistory=True)
    baseline = current(probe).faces
    sides = [[f for f in baseline if set(f) <= set(q)] for q in original_quads]
    assert all(len(side) == 2 for side in sides)
    outputs = []
    for side in (0, 1):
        loops = [original_quads[side], *sides[1-side]]
        root = obj("authoredMixed" + str(side), loops)
        results = tool.build_copies([root], approximate=True)
        assert results[0]["mode"] == "existing" and signature(current(results[0]["mesh"]).faces) == signature(loops)
        cmds.polyTriangulate(root, constructionHistory=True)
        src = current(root)
        assert signature(src.faces) == signature(baseline) and len(src.faces) == 4
        for allow in (False, True):
            row = tool.build_copies([root], approximate=allow)[0]
            restored = current(row["mesh"])
            assert (row["mode"],row["joined"],row["known_candidates"]) == ("history",1,1), row
            assert signature(restored.faces) == signature(loops), (side, restored.faces, loops)
            assert list(restored.points) == list(src.points) and restored.fn.numEdges == src.fn.numEdges-1
            assert restored.fn.getUvShellsIds("map1")[0] == src.fn.getUvShellsIds("map1")[0]
            assert signature(current(root).faces) == signature(baseline)
            if not allow:
                outputs.append(row["mesh"])
    # If an original n-gon was triangulated, it must not supply speculative quad pairs.
    ngon = obj("knownNgon", [(0,1,2,3,4,5)])
    cmds.polyTriangulate(ngon, constructionHistory=True)
    old = current(ngon)
    row = tool.build_copies([ngon], approximate=True)[0]
    assert row["joined"] == 0 and signature(current(row["mesh"]).faces) == signature(old.faces)
    def geometry(root):
        src = current(root)
        points = [tuple(round(k, 5) for k in tuple(p)[:3]) for p in src.fn.getPoints(om.MSpace.kWorld)]
        return sorted(tool._oriented(tuple(points[v] for v in face)) for face in src.faces)
    wanted = sorted(geometry(root) for root in outputs)
    assert wanted[0] != wanted[1]
    with TemporaryDirectory() as td:
        ma, fbx = Path(td)/"authored.ma", Path(td)/"authored.fbx"
        cmds.select(outputs)
        cmds.file(str(ma), type="mayaAscii", exportSelected=True)
        tool.export_fbx(outputs, str(fbx))
        for path in (ma, fbx):
            cmds.file(new=True, force=True)
            if path == ma:
                cmds.file(str(ma), open=True, force=True)
            else:
                cmds.file(str(fbx), i=True, type="FBX", options="fbx")
            meshes = cmds.ls(type="mesh", long=True, noIntermediate=True)
            roots = [cmds.listRelatives(m, parent=True, fullPath=True)[0] for m in meshes]
            assert sorted(geometry(root) for root in roots) == wanted, path.suffix
    return {"same_triangles_two_authored_topologies": True, "original_triangles_stay": True,
            "known_ngon_not_reinterpreted": True, "mixed_mesh_stays_mixed": True,
            "authored_faces_survive_ma_fbx": True}


if __name__ == "__main__":
    cmds.undoInfo(state=True)
    outcome = run()
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(outcome, indent=2))
    maya.standalone.uninitialize()
