"""Create or verify an independent eyelid quad mesh on a SHA-bound P06B Maya scene copy."""

import argparse
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import tempfile
import zlib


P05_MANIFEST = '7ecae54ec85f816adbbfac08371afeb2574e7d96cf40bb7804286345340a9e95'
P06B_MANIFEST = 'fa8fbfc228f09850f0f22d9b4d49ef5cd86e35b1cb9ae626ddf3a8495fe093e3'
PATCH = 'Eyelid_Image_Left_Retopo_GEO'
SHAPE = PATCH + 'Shape'
MATERIAL = 'Eyelid_Retopo_Surface'
SG = 'Eyelid_Retopo_SG'
FILE = 'Eyelid_Baked_BaseColor'
PLACE = 'Eyelid_Retopo_UV'
SOURCE_LAYER = 'Reference_Source_LYR'
PATCH_LAYER = 'Eyelid_Retopo_LYR'
WIRE = (.12, .94, 1.)


def require(condition, reason):
    if not condition:
        raise ValueError('HOLD_EYELID_' + reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _pin(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _boot_file(path, limit):
    path = Path(path).absolute()
    require(path == path.resolve(strict=True) and not str(path).startswith(('\\\\', '//')), 'CODE_PATH')
    for part in (*path.parents, path):
        info = part.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 0x400, 'CODE_PATH')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'CODE_SIZE')
    return data


def _upstream(p05_root, p06b_root):
    for root, package, pin, files in (
        (p05_root, 'p05', P05_MANIFEST, ('__init__.py', 'seal.py', 'geometry_input.py')),
        (p06b_root, 'p06_guides', P06B_MANIFEST, ('__init__.py', 'maya_scene.py')),
    ):
        folder = Path(root) / package
        manifest = _boot_file(folder / 'manifest.json', 65536)
        require(sha(manifest) == pin, 'UPSTREAM_PIN')
        known = json.loads(manifest)['files']
        for name in files:
            require(sha(_boot_file(folder / name, 1 << 20)) == known[name], 'UPSTREAM_PIN')
    sys.path[:0] = [str(p05_root), str(p06b_root)]
    from p06_guides import maya_scene as native
    return native


def _baked_png(raw):
    require(len(raw) <= 32 << 20 and raw[:8] == b'\x89PNG\r\n\x1a\n', 'BAKE_PNG')
    cursor, size, channels = 8, None, None
    compressed = bytearray()
    while cursor + 12 <= len(raw):
        length, tag = struct.unpack_from('>I4s', raw, cursor)
        end = cursor + 12 + length
        require(end <= len(raw), 'BAKE_CHUNK')
        block = memoryview(raw)[cursor+8:end-4]
        require(zlib.crc32(block, zlib.crc32(tag)) == struct.unpack_from('>I', raw, end-4)[0], 'BAKE_CRC')
        if size is None:
            require(tag == b'IHDR' and length == 13, 'BAKE_HEADER')
            w, h, bits, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', block)
            require(0 < w <= 4096 and 0 < h <= 4096 and bits == 8 and color in (2, 6)
                    and (compression, filtering, interlace) == (0, 0, 0), 'BAKE_PROFILE')
            size, channels = [w, h], 3 if color == 2 else 4
        elif tag == b'IDAT':
            compressed.extend(block)
        elif tag == b'IEND':
            require(length == 0 and end == len(raw) and compressed, 'BAKE_END')
            decoder = zlib.decompressobj()
            stride = 1 + size[0] * channels
            try:
                pixels = decoder.decompress(compressed, stride * size[1] + 1)
            except zlib.error as error:
                raise ValueError('HOLD_EYELID_BAKE_DATA') from error
            require(len(pixels) == stride*size[1] and decoder.eof and not decoder.unused_data
                    and not decoder.unconsumed_tail and max(pixels[::stride]) <= 4, 'BAKE_DATA')
            return size
        else:
            require(tag in (b'sRGB', b'gAMA', b'cHRM', b'pHYs') and not compressed and length <= 32, 'BAKE_CHUNK')
        cursor = end
    raise ValueError('HOLD_EYELID_BAKE_END')


def _ring_face(row, column, width):
    a = row*width + column
    b = row*width + (column+1) % width
    return [a, b, b+width, a+width]


def _front_cross(a, b, c):
    # Camera looks along -X. Front-facing triangles have a positive X normal.
    return (b[1]-a[1])*(c[2]-a[2]) - (b[2]-a[2])*(c[1]-a[1])


def validate_patch(doc, *, source_sha, guide_sha, base_scene_sha, bake_sha, proposal_sha, placement):
    require(type(doc) is dict and doc.get('schema') == 'semantic-quad-patch/v1'
            and doc.get('status') == 'PATCH_VERIFIED' and doc.get('scope') == 'ONE_EYELID_SEPARATE_MESH'
            and doc.get('id') == 'eye_a', 'PATCH_SCOPE')
    for key, expected in [('source_sha256', source_sha), ('guide_sha256', guide_sha), ('base_scene_sha256', base_scene_sha),
                          ('bake_sha256', bake_sha), ('proposal_sha256', proposal_sha)]:
        require(_pin(expected) and doc.get(key) == expected, 'PATCH_BINDING')
    require(_pin(doc.get('approved_faces_sha256')) and doc.get('maya_placement') == placement, 'PATCH_BINDING')
    rows, cols = doc.get('rows'), doc.get('columns')
    require(type(rows) is int and type(cols) is int and 2 <= rows <= 64 and 8 <= cols <= 1024
            and rows*cols <= 32768, 'RING_DIMENSIONS')
    points, quads, uvs = doc.get('positions_m'), doc.get('quads'), doc.get('uvs')
    require(type(points) is list and type(quads) is list and type(uvs) is list
            and len(points) == len(uvs) == (rows+1)*cols and len(quads) == rows*cols, 'RING_COUNTS')
    for p, uv in zip(points, uvs):
        require(type(p) is list and len(p) == 3 and all(type(v) in (int,float) and abs(v) <= 1e9 for v in p), 'POSITION')
        require(type(uv) is list and len(uv) == 2 and all(type(v) in (int,float) and 0 <= v <= 1 for v in uv), 'BAKE_UV')
    for i, face in enumerate(quads):
        require(type(face) is list and all(type(v) is int for v in face)
                and face == _ring_face(i//cols, i%cols, cols), 'QUAD_ORDER')
        for corner in range(4):
            a,b,c = (points[face[(corner+j)%4]] for j in range(3))
            require(_front_cross(a,b,c) > 0, 'QUAD_WINDING')
    return points, quads, uvs


def _groups(flat, width):
    return [list(flat[i:i+width]) for i in range(0, len(flat), width)]


def _xyz(v):
    return [v.x, v.y, v.z]


def _canon(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(',', ':')).encode()


def _source_proof(cmds, om, base, original_texture):
    """Comparable mesh/curve/material state; per-layer draw overrides are intentionally excluded."""
    mesh = om.MFnMesh(base._dag(om, base.MODEL+'Shape'))
    uv_set = mesh.currentUVSetName()
    groups, face_groups = mesh.getConnectedShaders(0)
    q = lambda pair: [list(a) for a in pair]
    geometry = dict(points=[_xyz(v) for v in mesh.getPoints(om.MSpace.kWorld)], polygons=q(mesh.getVertices()),
                    uv_sets=list(mesh.getUVSetNames()), uvs=q(mesh.getUVs(uv_set)), uv_ids=q(mesh.getAssignedUVs(uv_set)),
                    normals=[_xyz(v) for v in mesh.getNormals(om.MSpace.kWorld)], normal_ids=q(mesh.getNormalIds()),
                    mesh_normal_locks=[bool(mesh.isNormalLocked(i)) for i in range(mesh.numNormals)],
                    materials=[om.MFnDependencyNode(v).name() for v in groups], face_groups=list(face_groups),
                    double_sided=cmds.getAttr(base.MODEL+'Shape.doubleSided'))
    curves = []
    for name in base.NAMES.values():
        dag = base._dag(om, name+'Shape'); fn = om.MFnNurbsCurve(dag)
        curves.append(dict(id=name,shape=dag.fullPathName(),degree=fn.degree,form=fn.form,knots=list(fn.knots()),
                           cvs=[_xyz(p) for p in fn.cvPositions(om.MSpace.kWorld)],
                           display=[cmds.getAttr(name+'Shape.'+key) for key in ('overrideEnabled','overrideRGBColors',
                                    'overrideColorRGB','lineWidth','alwaysDrawOnTop','dispGeometry')]))
    transforms = {name:[cmds.xform(name,q=True,ws=True,matrix=True),cmds.xform(name,q=True,ws=True,rotatePivot=True),
                        cmds.xform(name,q=True,ws=True,scalePivot=True)] for name in (base.MODEL,base.GROUP,*base.NAMES.values())}
    graph = {node:{'type':cmds.nodeType(node),'inputs':sorted(zip(*(iter(cmds.listConnections(node,source=True,
                destination=False,connections=True,plugs=True) or []),)*2))} for node in (base.SHADER,base.SG,base.FILE,base.PLACE)}
    for node, keys in [(base.SHADER,('base','metalness','specularRoughness')),
                       (base.FILE,('colorSpace','ignoreColorSpaceFileRules','filterType','uvTilingMode','useFrameExtension')),
                       (base.PLACE,('coverage','translateFrame','rotateFrame','mirrorU','mirrorV','stagger','wrapU','wrapV','repeatUV','offset','rotateUV','noiseUV'))]:
        graph[node]['attributes'] = {key:cmds.getAttr(node+'.'+key) for key in keys}
    resolved = base._native_texture(base.FILE)
    require(resolved == base.local(original_texture), 'SOURCE_TEXTURE_RESOLUTION')
    from p05.seal import read
    return dict(mesh_sha256=sha(_canon(geometry)), curves_sha256=sha(_canon(curves)), transforms_sha256=sha(_canon(transforms)),
                material_sha256=sha(_canon(graph)),original_texture_sha256=sha(read(resolved,32<<20)),
                vertices=mesh.numVertices,triangles=mesh.numPolygons,guide_count=len(curves))


def _material(cmds, texture_name):
    shader = cmds.shadingNode('standardSurface',asShader=True,name=MATERIAL)
    group = cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name=SG)
    file = cmds.shadingNode('file',asTexture=True,isColorManaged=True,name=FILE)
    place = cmds.shadingNode('place2dTexture',asUtility=True,name=PLACE)
    for attr in ('coverage','translateFrame','rotateFrame','mirrorU','mirrorV','stagger','wrapU','wrapV','repeatUV',
                 'offset','rotateUV','noiseUV','vertexUvOne','vertexUvTwo','vertexUvThree','vertexCameraOne'):
        cmds.connectAttr(place+'.'+attr,file+'.'+attr)
    cmds.connectAttr(place+'.outUV',file+'.uvCoord')
    cmds.connectAttr(place+'.outUvFilterSize',file+'.uvFilterSize')
    cmds.setAttr(place+'.wrapU',False); cmds.setAttr(place+'.wrapV',False)
    cmds.setAttr(file+'.fileTextureName',texture_name,type='string')
    cmds.setAttr(file+'.ignoreColorSpaceFileRules',True); cmds.setAttr(file+'.colorSpace','sRGB',type='string')
    cmds.setAttr(shader+'.base',1); cmds.setAttr(shader+'.metalness',0); cmds.setAttr(shader+'.specularRoughness',1)
    cmds.connectAttr(file+'.outColor',shader+'.baseColor'); cmds.connectAttr(shader+'.outColor',group+'.surfaceShader')
    cmds.sets(PATCH,edit=True,forceElement=group)


def _build(cmds, om, base, part, world_m, quads, uvs, original_name, baked_name, authored):
    transform = cmds.createNode('transform',name=PATCH)
    ids = [v for face in quads for v in face]; counts = [4]*len(quads)
    fn = om.MFnMesh()
    vertices = [om.MPoint(*(x*100 for x in p)) for p in world_m]
    shape = fn.create(vertices,counts,ids,parent=base._dag(om,transform).node())
    om.MFnDagNode(shape).setName(SHAPE)
    fn = om.MFnMesh(base._dag(om,SHAPE))
    fn.setUVs([uv[0] for uv in uvs],[1-uv[1] for uv in uvs]); fn.assignUVs(counts,ids)
    fn.setEdgeSmoothings(list(range(fn.numEdges)),[True]*fn.numEdges); fn.cleanupEdgeSmoothing(); fn.updateSurface()
    _material(cmds,baked_name)
    cmds.setAttr(base.FILE+'.fileTextureName',original_name,type='string')
    source = cmds.createDisplayLayer(base.MODEL,noRecurse=True,name=SOURCE_LAYER)
    patch = cmds.createDisplayLayer(PATCH,noRecurse=True,name=PATCH_LAYER)
    cmds.setAttr(source+'.displayType',2)  # Shaded, visible reference geometry; picking reaches the editable patch.
    cmds.setAttr(patch+'.displayType',0); cmds.setAttr(patch+'.shading',False); cmds.setAttr(patch+'.texturing',True)
    cmds.setAttr(patch+'.overrideRGBColors',True); cmds.setAttr(patch+'.overrideColorRGB',*WIRE,type='double3')
    cmds.setAttr(base.GROUP+'.visibility',False)
    camera = base._camera_plan(part,{'eye_a':world_m})
    cmds.xform('persp',ws=True,translation=camera['position_cm'],rotation=(0,90,0))
    cmds.camera('persp',e=True,orthographic=False,orthographicWidth=camera['width_cm'],focalLength=camera['focal_length_mm'],
                horizontalFilmAperture=camera['horizontal_gate_mm']/25.4,verticalFilmAperture=24/25.4,filmFit='horizontal',overscan=1,
                nearClipPlane=camera['near_cm'],farClipPlane=camera['far_cm'],centerOfInterest=camera['interest_cm'])
    cmds.setAttr('perspShape.tumblePivot',*camera['center_cm'],type='double3')
    cmds.select(PATCH,replace=True)
    cmds.file(rename=str(authored)); cmds.file(save=True,type='mayaAscii',options='v=1;p=17',uiConfiguration=False)


def _drawing(cmds, base):
    source_members=cmds.editDisplayLayerMembers(SOURCE_LAYER,query=True,fullNames=True) or []
    patch_members=cmds.editDisplayLayerMembers(PATCH_LAYER,query=True,fullNames=True) or []
    require(source_members==['|'+base.MODEL] and patch_members==['|'+PATCH] and
            set(cmds.ls(type='displayLayer'))=={'defaultLayer',SOURCE_LAYER,PATCH_LAYER},'DISPLAY_LAYERS')
    require(cmds.getAttr(SOURCE_LAYER+'.enabled') and cmds.getAttr(SOURCE_LAYER+'.visibility') and
            cmds.getAttr(SOURCE_LAYER+'.displayType')==2 and cmds.getAttr(SOURCE_LAYER+'.shading') and
            cmds.getAttr(SOURCE_LAYER+'.texturing') and cmds.getAttr(PATCH_LAYER+'.enabled') and
            cmds.getAttr(PATCH_LAYER+'.visibility') and cmds.getAttr(PATCH_LAYER+'.displayType')==0 and
            not cmds.getAttr(PATCH_LAYER+'.shading') and cmds.getAttr(PATCH_LAYER+'.texturing') and
            cmds.getAttr(PATCH_LAYER+'.overrideRGBColors') and
            math.dist(cmds.getAttr(PATCH_LAYER+'.overrideColorRGB')[0],WIRE)<1e-5 and
            not cmds.getAttr(base.GROUP+'.visibility'),'DEFAULT_COMPARISON')
    return dict(source_layer=SOURCE_LAYER,source_layer_visible=True,source_reference=True,source_layer_textured=True,
                patch_layer=PATCH_LAYER,patch_layer_visible=True,patch_layer_shaded=False,patch_layer_editable=True,
                wire_rgb=list(WIRE),guides_present=3,guides_group_visible=False,
                selection_on_open=cmds.ls(selection=True,long=True) or [])


def _patch_proof(cmds, om, base, packet, offset, bake_path, bake_sha, bake_size):
    dag=base._dag(om,SHAPE); fn=om.MFnMesh(dag)
    rows,cols=packet['rows'],packet['columns']
    counts,ids=fn.getVertices(); quads=_groups(ids,4)
    require(fn.numPolygons==rows*cols and fn.numVertices==(rows+1)*cols and list(counts)==[4]*fn.numPolygons
            and quads==packet['quads'],'NATIVE_QUAD_ORDER')
    cm=[_xyz(p) for p in fn.getPoints(om.MSpace.kWorld)]
    points=[[(p[i]+offset[i])/100 for i in range(3)] for p in cm]
    error=max(math.dist(p,q) for p,q in zip(points,packet['positions_m']))
    require(error<=2e-6,'NATIVE_PATCH_POSITIONS')
    identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    require(cmds.xform(PATCH,q=True,ws=True,matrix=True)==identity and
            cmds.xform(PATCH,q=True,ws=True,rotatePivot=True)==[0,0,0] and
            cmds.xform(PATCH,q=True,ws=True,scalePivot=True)==[0,0,0] and not cmds.listConnections(SHAPE+'.inMesh',s=True,d=False),
            'NATIVE_PATCH_TRANSFORM')
    uv_set=fn.currentUVSetName(); require(list(fn.getUVSetNames())==[uv_set],'PATCH_UV_SET')
    u,v=fn.getUVs(uv_set); uv_counts,uv_ids=fn.getAssignedUVs(uv_set)
    require(len(u)==len(v)==fn.numVertices and list(uv_counts)==list(counts) and list(uv_ids)==list(ids),'PATCH_UV_CORNERS')
    uvs=[[a,1-b] for a,b in zip(u,v)]; uv_error=max(math.dist(a,b) for a,b in zip(uvs,packet['uvs']))
    require(uv_error<=2e-6,'PATCH_UV_VALUES')
    edges=[list(fn.getEdgeVertices(i)) for i in range(fn.numEdges)]
    incidence=Counter(tuple(sorted((f[i],f[(i+1)%4]))) for f in quads for i in range(4))
    require(set(map(lambda e:tuple(sorted(e)),edges))==set(incidence) and set(incidence.values())=={1,2}
            and sum(n==1 for n in incidence.values())==2*cols and fn.numVertices-fn.numEdges+fn.numPolygons==0,
            'NATIVE_ANNULUS')
    # Maya marks a one-face boundary as hard. Smoothing applies across every two-face interior edge.
    smooth_edges=[bool(fn.isEdgeSmooth(i)) for i in range(fn.numEdges)]
    require(all(smooth or incidence[tuple(sorted(edge))]==1 for edge,smooth in zip(edges,smooth_edges))
            and not any(fn.isNormalLocked(i) for i in range(fn.numNormals)),
            'PATCH_NORMAL_EDITABILITY')
    tri_counts,tri_ids=fn.getTriangles(); require(list(tri_counts)==[2]*len(quads),'NATIVE_TESSELLATION')
    triangles=_groups(tri_ids,3); per_face=_groups(triangles,2)
    normals=[_xyz(n) for n in fn.getNormals(om.MSpace.kWorld)]
    normal_counts,normal_ids=fn.getNormalIds(); require(list(normal_counts)==list(counts),'NATIVE_NORMAL_CORNERS')
    face_normals=[_xyz(fn.getPolygonNormal(i,om.MSpace.kWorld)) for i in range(fn.numPolygons)]
    min_dot=1.
    for f,(quad,ts) in enumerate(zip(quads,per_face)):
        require(set(quad)==set(ts[0])|set(ts[1]) and len(set(ts[0])&set(ts[1]))==2 and
                all(_front_cross(*(points[i] for i in t))>0 for t in ts) and face_normals[f][0]>0,'NATIVE_TRIANGLE_WINDING')
        for idx in normal_ids[4*f:4*f+4]:
            n=normals[idx]
            require(abs(math.hypot(*n)-1)<1e-4 and n[0]>0,'PATCH_NORMAL')
            min_dot=min(min_dot,sum(a*b for a,b in zip(n,face_normals[f])))
    require(min_dot>0,'PATCH_NORMAL_DIRECTION')
    shaders,slots=fn.getConnectedShaders(0)
    require(len(shaders)==1 and om.MFnDependencyNode(shaders[0]).name()==SG and list(slots)==[0]*len(quads)
            and cmds.nodeType(MATERIAL)=='standardSurface' and cmds.isConnected(FILE+'.outColor',MATERIAL+'.baseColor')
            and cmds.isConnected(MATERIAL+'.outColor',SG+'.surfaceShader') and cmds.isConnected(PLACE+'.outUV',FILE+'.uvCoord')
            and cmds.getAttr(FILE+'.colorSpace')=='sRGB' and cmds.getAttr(FILE+'.ignoreColorSpaceFileRules')
            and cmds.getAttr(MATERIAL+'.base')==1 and cmds.getAttr(MATERIAL+'.metalness')==0
            and cmds.getAttr(MATERIAL+'.specularRoughness')==1,'NATIVE_PATCH_MATERIAL')
    resolved=base._native_texture(FILE)
    require(resolved==base.local(bake_path) and sha(base.bound(resolved,bake_sha,32<<20))==bake_sha,'NATIVE_PATCH_TEXTURE')
    return dict(node=PATCH,shape=SHAPE,vertices=fn.numVertices,quad_faces=fn.numPolygons,edge_count=fn.numEdges,
                boundary_edges=2*cols,euler=0,rows=rows,columns=cols,position_max_error_m=error,
                positions_m=points,positions_world_cm=cm,quads=quads,edges=edges,triangles_by_quad=per_face,
                uv_set=uv_set,uv_ids_per_face=_groups(uv_ids,4),uvs_gltf=uvs,uv_max_error=uv_error,
                geometric_face_normals=face_normals,normals=normals,corner_normal_ids=_groups(normal_ids,4),
                vertex_normals=[_xyz(n) for n in fn.getVertexNormals(False,om.MSpace.kWorld)],
                normal_policy='UNLOCKED_NATIVE_SMOOTH_GEOMETRIC',interior_edges_smooth=True,locked_normals=0,
                minimum_corner_face_normal_dot=min_dot,
                material=MATERIAL,shading_group=SG,file_node=FILE,colorspace='sRGB',texture=resolved.name,
                texture_sha256=bake_sha,texture_dimensions=bake_size,all_faces_assigned=True,identity_transform=True)


def _isolation_test(cmds,base,quads,uvs,bake_path):
    # In-memory cold-read exercise only. The stored scene keeps its visible-source wire review.
    cmds.setAttr(SOURCE_LAYER+'.visibility',False)
    cmds.setAttr(PATCH_LAYER+'.shading',True)
    try:
        require(not cmds.getAttr(base.MODEL+'.overrideVisibility') and cmds.getAttr(PATCH+'.overrideVisibility')
                and cmds.getAttr(PATCH+'.overrideShading') and cmds.getAttr(PATCH+'.overrideTexturing'), 'SHADED_ISOLATION')
        samples=[]
        for face in sorted({0,len(quads)//2,len(quads)-1}):
            u,v=[sum(uvs[i][axis] for i in quads[face])/4 for axis in range(2)]
            rgb=cmds.colorAtPoint(FILE,output='RGB',u=u,v=1-v)
            require(len(rgb)==3 and all(math.isfinite(x) for x in rgb),'NATIVE_BAKE_SAMPLE')
            samples.append(dict(face=face,uv_gltf=[u,v],native_file_rgb=list(rgb)))
        require(base._native_texture(FILE)==base.local(bake_path),'SHADED_ISOLATION_TEXTURE')
        return dict(source_hidden=True,patch_visible=True,patch_shaded=True,patch_textured=True,native_samples=samples)
    finally:
        cmds.setAttr(PATCH_LAYER+'.shading',False)
        cmds.setAttr(SOURCE_LAYER+'.visibility',True)


def _safe_scene(raw, expected_names):
    require(raw.startswith(b'//Maya ASCII') and re.findall(rb'^requires\s+([^;]+);',raw,re.M)==[b'maya "2026"']
            and not re.search(rb'^\s*(?:createNode\s+(?:script|expression)\b|file\s+-|python\s*\(|eval\s*\()',raw,re.M),
            'PLAIN_MAYA_SCENE')
    names=re.findall(rb'setAttr\s+"\.(?:ftn|fileTextureName)"\s+-type\s+"string"\s+"([^"\r\n]+)";',raw)
    require(sorted(names)==sorted(n.encode('ascii') for n in expected_names),'PORTABLE_TEXTURE_NAMES')


def _open(cmds,base,scene,pin,textures):
    """Caller keeps this context open during both Maya file open and native observations."""
    stack=ExitStack()
    try:
        for path in (scene,*textures):
            stack.enter_context(base._read_lock(path))
        raw=base.bound(scene,pin,160<<20)
        _safe_scene(raw,[path.name for path in textures])
        for path,pin in textures.items():
            base.bound(path,pin,32<<20)
        cmds.file(new=True,force=True)
        cmds.file(str(scene),open=True,force=True,executeScriptNodes=False,loadReferenceDepth='none')
        require(not cmds.file(q=True,reference=True) and not cmds.ls(type='script') and not cmds.ls(type='expression'), 'SCENE_SCOPE')
        return stack
    except BaseException:
        stack.close()
        raise


def _worker(args,base):
    from p05.seal import decode, read
    root=base.local(args.qa_root)
    require(sys.flags.isolated and Path(sys.executable).name.lower()=='mayapy.exe' and base.local(Path.cwd())==root/'workspace'
            and base.local(os.environ['MAYA_APP_DIR'])==root/'profile' and os.environ.get('MAYA_SKIP_USERSETUP_PY')=='1', 'ISOLATED_PROCESS')
    part,original_png,material,curves,proposal,placement=base.inputs(args)
    require(set(curves)==set(base.NAMES),'PREVIOUS_GUIDE_INVENTORY')
    guide_doc=decode(base.bound(args.guides,args.guide_sha,16<<20))
    packet=decode(base.bound(args.patch,args.patch_sha,48<<20)); bake=base.bound(args.bake,args.bake_sha,32<<20)
    bake_size=_baked_png(bake)
    points,quads,uvs=validate_patch(packet,source_sha=args.source_sha,guide_sha=args.guide_sha,base_scene_sha=args.base_scene_sha,
                                    bake_sha=args.bake_sha,proposal_sha=proposal,placement=guide_doc['maya_placement'])
    offset=placement['normalization_offset_cm']; world_m=[[v-o/100 for v,o in zip(p,offset)] for p in points]
    original_name='BaseColor_'+sha(original_png)[:24]+'.png'; baked_name='EyelidBake_'+args.bake_sha[:24]+'.png'
    out=base.local(args.out,new=args.build); report=base.local(args.report,new=True); original=base.local(args.base_scene)
    require(out.suffix.lower()==original.suffix.lower()=='.ma' and report.suffix.lower()=='.json' and out.parent!=original.parent,
            'NEW_COPY_LOCATION')
    master_tex=original.parent/original_name
    if args.build:
        base.local(out.parent/original_name,new=True); base.local(out.parent/baked_name,new=True)
    # Read pinned prior bytes only; Maya itself opens the staging copy under its private QA root.
    with base._read_lock(original), base._read_lock(master_tex):
        prior=base.bound(original,args.base_scene_sha,160<<20)
        _safe_scene(prior,[original_name]); require(base.bound(master_tex,sha(original_png),32<<20)==original_png,'PREVIOUS_PNG')
    private_base=Path(tempfile.mkdtemp(prefix='prior-',dir=root))
    prior_path=private_base/'Facial_Guides.ma'; prior_png=private_base/original_name
    base._exclusive(prior_path,prior); base._exclusive(prior_png,original_png)
    import maya.standalone
    maya.standalone.initialize(name='python')
    try:
        from maya import cmds
        from maya.api import OpenMaya as om
        require(cmds.about(batch=True) and cmds.about(apiVersion=True)==20260300 and
                base.local(cmds.internalVar(userAppDir=True))==root/'profile' and
                not cmds.file(q=True,sceneName=True) and not cmds.ls(type='mesh'),'FRESH_MAYA')
        cmds.workspace(str(root/'workspace'),openWorkspace=True)
        require(base.local(cmds.workspace(q=True,rootDirectory=True))==root/'workspace','PRIVATE_PROJECT')
        with _open(cmds,base,prior_path,args.base_scene_sha,{prior_png:sha(original_png)}):
            prior_readback=base._snapshot(cmds,om,part,prior_png,material,curves,placement)
            preserved=_source_proof(cmds,om,base,prior_png)
        if args.build:
            dest=Path(tempfile.mkdtemp(prefix='patch-',dir=root)); final=dest/out.name
            base._exclusive(dest/original_name,original_png);base._exclusive(dest/baked_name,bake)
            authored=dest/('native-'+out.name)
            _build(cmds,om,base,part,world_m,quads,uvs,original_name,baked_name,authored)
            scene_bytes=base._clean_native_ascii(read(authored,160<<20))
            _safe_scene(scene_bytes,[original_name,baked_name]);base._exclusive(final,scene_bytes)
            final_sha=sha(scene_bytes)
        else:
            final=out;dest=out.parent;final_sha=args.scene_sha
        with _open(cmds,base,final,final_sha,{dest/original_name:sha(original_png),dest/baked_name:args.bake_sha}):
            require(set(cmds.ls(type='mesh',long=True))=={'|'+base.MODEL+'|'+base.MODEL+'Shape','|'+PATCH+'|'+SHAPE}
                    and set(cmds.ls(type='file'))=={base.FILE,FILE} and
                    set(cmds.ls(type='nurbsCurve',long=True))=={'|'+base.GROUP+'|'+n+'|'+n+'Shape' for n in base.NAMES.values()}
                    and set(cmds.ls(type='camera'))=={'perspShape','frontShape','sideShape','topShape'},'NATIVE_INVENTORY')
            updated=_source_proof(cmds,om,base,dest/original_name)
            for category in preserved:
                require(preserved[category]==updated[category],'ORIGINAL_CHANGED_'+category.upper())
            patch=_patch_proof(cmds,om,base,packet,offset,dest/baked_name,args.bake_sha,bake_size)
            viewing=_drawing(cmds,base)
            actual_world=[[v/100 for v in p] for p in patch['positions_world_cm']]
            cam=base._camera_readback(cmds,om,'persp',base._camera_plan(part,{'eye_a':world_m}),
                                      [{'cvs_m':actual_world,'spans':len(actual_world)}])
            for port in cam['viewports']:
                port['patch_bounds_01']=port.pop('guide_hull_bounds_01');port['patch_fill_fraction']=port.pop('guide_hull_fill_fraction')
            front=base._camera_readback(cmds,om,'front',base._camera_plan(part,curves),prior_readback['curves'])
            require(front==prior_readback['inspection_camera'],'ORIGINAL_INSPECTION_CAMERA')
            isolated=_isolation_test(cmds,base,quads,uvs,dest/baked_name)
            require(_drawing(cmds,base)==viewing,'RESTORED_COMPARISON')
        for path,pin,limit in [(original,args.base_scene_sha,160<<20),(master_tex,sha(original_png),32<<20),
                               (args.glb,args.source_sha,32<<20),(args.guides,args.guide_sha,16<<20),
                               (args.patch,args.patch_sha,48<<20),(args.bake,args.bake_sha,32<<20)]:
            base.bound(path,pin,limit)
        result=dict(schema='eyelid-quad-maya-native/v1',mode='build' if args.build else 'verify',maya_api=cmds.about(apiVersion=True),
                    pid=os.getpid(),scene_sha256=final_sha,base_scene_sha256=args.base_scene_sha,guide_sha256=args.guide_sha,
                    source_sha256=args.source_sha,patch_sha256=args.patch_sha,bake_sha256=args.bake_sha,proposal_sha256=proposal,
                    approved_faces_sha256=packet['approved_faces_sha256'],p06b_manifest_sha256=P06B_MANIFEST,
                    p05_manifest_sha256=P05_MANIFEST,maya_placement=prior_readback['maya_placement'],source=updated,
                    original_native_state_identical=True,patch=patch,artist_view=viewing,shaded_isolation=isolated,
                    camera=cam,inspection_camera=front,texture_files=[original_name,baked_name],
                    separate_mesh=True,stitched=False,rig_or_deformation_verified=False)
        report_bytes=_canon(result);require(len(report_bytes)<=64<<20,'REPORT_LIMIT')
        created=[]
        try:
            if args.build:
                created.append(base._exclusive(out.parent/original_name,original_png))
                created.append(base._exclusive(out.parent/baked_name,bake))
                created.append(base._exclusive(out,scene_bytes))
            base._exclusive(report,report_bytes)
        except BaseException:
            for path,identity in reversed(created):
                base._remove_owned(path,identity)
            raise
    finally:
        maya.standalone.uninitialize()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--build',action='store_true');modes.add_argument('--verify',action='store_true')
    paths=('qa-root','p05-root','p06b-root','base-scene','glb','guides','patch','bake','out','report')
    pins=('base-scene-sha','source-sha','guide-sha','patch-sha','bake-sha','scene-sha')
    for key in paths:
        parser.add_argument('--'+key,type=Path,required=True)
    for key in pins:
        parser.add_argument('--'+key,required=key!='scene-sha')
    parser.add_argument('--mayapy',type=Path);parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    for key in paths:
        attr=key.replace('-','_');setattr(args,attr,getattr(args,attr).absolute())
    require(all(_pin(getattr(args,k.replace('-','_'))) for k in pins if k!='scene-sha' or args.verify),'PINS')
    base=_upstream(args.p05_root,args.p06b_root)
    if args.worker:
        _worker(args,base);return 0
    executable=base._configured_mayapy(args.mayapy or os.environ.get('P06C_MAYAPY'))
    require(os.name=='nt' and sha(base.local(executable).read_bytes())==base.MAYAPY_PIN
            and sha(base.local(executable.with_name('maya.exe')).read_bytes())==base.MAYA_PIN,'MAYA_BINARY')
    root=base.local(args.qa_root,new=True);root.mkdir()
    for child in ('profile','local','roaming','temp','workspace'):
        (root/child).mkdir()
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','MAYA','MESHSCOUT','MTOA','ARNOLD','BLENDER','OCIO','QT_'))}
    env.update(MAYA_APP_DIR=str(root/'profile'),MAYA_SKIP_USERSETUP_PY='1',MAYA_DISABLE_CER='1',MAYA_DISABLE_CIP='1',MAYA_DISABLE_ADP='1',
               MAYA_PROJECT=str(root/'workspace'),LOCALAPPDATA=str(root/'local'),APPDATA=str(root/'roaming'),
               TMP=str(root/'temp'),TEMP=str(root/'temp'),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    command=[str(executable),'-I','-B',str(Path(__file__).resolve()),'--worker','--build' if args.build else '--verify']
    for key in (*paths,*pins):
        value=getattr(args,key.replace('-','_'))
        if value is not None:
            command.extend(['--'+key,str(value)])
    with (root/'native.log').open('xb') as log:
        child=subprocess.run(command,cwd=root/'workspace',env=env,stdout=log,stderr=subprocess.STDOUT,
                             timeout=240,creationflags=subprocess.CREATE_NO_WINDOW)
    require(child.returncode==0 and args.report.is_file(),'NATIVE_WORKER_SEE_PRIVATE_LOG')
    return 0


if __name__=='__main__':
    raise SystemExit(main())

