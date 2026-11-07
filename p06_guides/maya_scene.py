"""Create or cold-read a new facial-guide Maya scene, using a separate native process/profile.

Use a normal Windows Python to launch this file. No Maya module is imported by the launcher.
The approved source GLB and guide JSON are pinned local copies. The artist package consists
of a Maya ASCII scene and a byte-for-byte embedded BaseColor PNG next to it.
"""

import argparse
from contextlib import contextmanager, ExitStack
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


P05_PIN = '7ecae54ec85f816adbbfac08371afeb2574e7d96cf40bb7804286345340a9e95'
MAYAPY_PIN = '26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c'
MAYA_PIN = '681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95'
NAMES = {'eye_a': 'Eye_Image_Left_Guide', 'eye_b': 'Eye_Image_Right_Guide', 'mouth': 'Mouth_Guide'}
COLORS = {'eye_a': (.12,.94,1.), 'eye_b': (.28,1.,.48), 'mouth': (1.,.49,.17)}
GROUP = 'Facial_Guides_GRP'
MODEL = 'Captured_Model'
SHADER = 'Captured_Surface'
SG = 'Captured_Surface_SG'
FILE = 'Captured_BaseColor'
PLACE = 'Captured_UV_Placement'


def require(condition, code):
    if not condition:
        raise ValueError('HOLD_GUIDE_' + code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def local(path, *, new=False):
    p = Path(path).absolute()
    require(not str(p).startswith(('\\\\','//')) and '..' not in p.parts
            and not any(':' in item for item in p.parts[1:]), 'LOCAL_PATH')
    for item in (*reversed(p.parents), p):
        if item == p and new:
            require(not os.path.lexists(item), 'DESTINATION_EXISTS')
            break
        info = item.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0) & 0x400, 'LOCAL_PATH')
    require(p.resolve() == p, 'LOCAL_PATH')
    return p


def bound(path, pin, limit):
    from p05.seal import read
    raw = read(path, limit)
    require(digest(raw) == pin, 'INPUT_SHA')
    return raw


@contextmanager
def _read_lock(path):
    """Permit native read opens while excluding Windows writes/replacements during scene evaluation."""
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    close=kernel.CloseHandle;close.argtypes=[wintypes.HANDLE];close.restype=wintypes.BOOL
    handle=create(str(local(path)),0x80000000,1,None,3,0x80,None)
    require(handle!=ctypes.c_void_p(-1).value,'NATIVE_READ_LOCK')
    try:
        yield
    finally:
        close(handle)


def _clean_native_ascii(raw):
    """Maya always serializes its stock time-range script, even with uiConfiguration off."""
    stock=(rb'^createNode script -name "sceneConfigurationScriptNode";\r?\n'
           rb'\trename -uuid "[0-9A-Fa-f-]{36}";\r?\n'
           rb'\tsetAttr "\.before" -type "string" "playbackOptions -min 1 -max 120 -ast 1 -aet 200 ";\r?\n'
           rb'\tsetAttr "\.scriptType" 6;\r?\n')
    clean=re.sub(stock,b'',raw,flags=re.MULTILINE)
    require(not re.search(rb'^createNode (?:script|expression)\b',clean,re.MULTILINE),'SCRIPT_FREE_SCENE')
    return clean


def _texture(raw, part):
    from p05.geometry_input import _embedded
    doc, binary = _embedded(raw, lambda: None)
    def at(table, index):
        require(type(table) is list and type(index) is int and 0 <= index < len(table), 'MATERIAL_REFERENCE')
        return table[index]
    primitive = doc['meshes'][part['mesh_index']]['primitives'][part['primitive_index']]
    require(set(primitive['attributes']) <= {'POSITION','NORMAL','TEXCOORD_0','TANGENT'} and part['uvs'] is not None
            and part['normals'] is not None and not part['is_reflected'], 'STATIC_MESH_PROFILE')
    mat = at(doc.get('materials'), part['material'])
    require(set(mat) <= {'name','extras','pbrMetallicRoughness','alphaMode','doubleSided','emissiveFactor'}
            and mat.get('alphaMode','OPAQUE') == 'OPAQUE' and mat.get('emissiveFactor',[0,0,0]) == [0,0,0]
            and type(mat.get('doubleSided',False)) is bool, 'MATERIAL_PROFILE')
    pbr = mat['pbrMetallicRoughness']
    require(set(pbr) <= {'baseColorFactor','baseColorTexture','metallicFactor','roughnessFactor','extras'}
            and pbr.get('baseColorFactor',[1,1,1,1]) == [1,1,1,1], 'MATERIAL_PROFILE')
    metal, rough = pbr.get('metallicFactor',1), pbr.get('roughnessFactor',1)
    require(all(type(x) in (float,int) and 0 <= x <= 1 for x in (metal,rough)), 'MATERIAL_PROFILE')
    slot = pbr['baseColorTexture']
    require(type(slot.get('texCoord',0)) is int and slot.get('texCoord',0) == 0, 'UV_SET')
    tex = at(doc['textures'], slot['index'])
    if 'sampler' in tex:
        sampler = at(doc.get('samplers'),tex['sampler'])
        require(sampler.get('wrapS',10497) == sampler.get('wrapT',10497) == 10497
                and sampler.get('magFilter',9729) == 9729 and sampler.get('minFilter',9987) in (9729,9987), 'SAMPLER')
    image = at(doc['images'],tex['source'])
    view = at(doc['bufferViews'],image.get('bufferView'))
    start, length = view.get('byteOffset',0), view['byteLength']
    require(image.get('mimeType') == 'image/png' and 'uri' not in image and type(view.get('buffer')) is int
            and view['buffer'] == 0 and 'byteStride' not in view and type(start) is int and type(length) is int
            and 0 <= start < start+length <= len(binary), 'EMBEDDED_TEXTURE')
    png = bytes(binary[start:start+length]); require(len(png) >= 45 and png[:8] == b'\x89PNG\r\n\x1a\n'
            and png[12:16] == b'IHDR' and png[24] == 8 and png[25] in (2,6), 'PNG')
    w,h = struct.unpack_from('>II',png,16)
    require(w*h <= 16_777_216 and w*h > 0, 'PNG_SIZE')
    return png, dict(source_material_index=part['material'], metallic=metal, roughness=rough,
                     double_sided=mat.get('doubleSided',False), texture_sha256=digest(png), dimensions=[w,h])


def _guides(doc, source_sha):
    rows = doc.get('curves') if type(doc) is dict else None
    require(type(rows) is list and 0 < len(rows) <= len(NAMES), 'CURVES')
    require(doc.get('schema')=='facial-guide-curves/v1' and doc.get('status')=='GUIDES_VERIFIED'
            and doc.get('scope')=='COPY_GUIDES_ONLY' and doc.get('source_sha256')==source_sha
            and type(doc.get('proposal_sha256')) is str and re.fullmatch('[0-9a-f]{64}',doc['proposal_sha256']), 'GUIDE_BINDING')
    curves = {}
    for item in rows:
        require(type(item) is dict and type(item.get('id')) is str and item['id'] in NAMES and item['id'] not in curves, 'CURVE_ID')
        require(type(item.get('degree')) is int and item['degree']==3 and item.get('form')=='periodic','CURVE_FORM')
        profile, proof = item.get('profile'),item.get('verification')
        require(type(profile) is dict and type(proof) is dict, 'FIT_EVIDENCE')
        limit=profile.get('max_distance_m'); sampled=proof.get('max_sample_m'); upper=proof.get('continuous_one_sided_distance_upper_m')
        require(all(type(v) in (int,float) and abs(v)<=1 for v in (limit,sampled,upper))
                and 0 <= sampled <= upper <= limit and 0 < limit < .01, 'FIT_EVIDENCE')
        cvs = item.get('cvs_m')
        require(type(cvs) is list and 4 <= len(cvs) <= 256, 'CV_COUNT')
        for point in cvs:
            require(type(point) is list and len(point) == 3 and all(type(v) in (int,float) and abs(v) <= 1e9 for v in point), 'CV')
        require(len(set(map(tuple,cvs))) == len(cvs), 'REPEATED_CV')
        curves[item['id']] = cvs
    return curves


def _placement(doc, part, curves):
    rule = doc.get('maya_placement')
    require(type(rule) is dict and rule.get('mode') in ('source_world','bottom_center_static_cm_Y_up'), 'PLACEMENT')
    def numbers(value, count):
        return type(value) is list and len(value)==count and all(type(v) in (int,float) and abs(v)<=1e14 for v in value)
    offset = rule.get('normalization_offset_cm')
    require(numbers(offset,3), 'PLACEMENT_OFFSET')
    source_points=part['positions']
    low=[min(p[i] for p in source_points)*100 for i in range(3)]
    high=[max(p[i] for p in source_points)*100 for i in range(3)]
    expected=[(low[0]+high[0])*.5,low[1],(low[2]+high[2])*.5]
    actual_bounds=[value-offset[i%3] for i,value in enumerate(low+high)]
    if rule['mode']=='source_world':
        require(offset==[0,0,0], 'PLACEMENT_OFFSET')
    else:
        require(max(abs(value-exp) for value,exp in zip(offset,expected))<=1e-3, 'PLACEMENT_OFFSET')
        require('resulting_bbox_cm' in rule, 'PLACEMENT_BBOX')
    declared=rule.get('resulting_bbox_cm',actual_bounds)
    require(numbers(declared,6) and max(abs(value-exp) for value,exp in zip(declared,actual_bounds))<=1e-3, 'PLACEMENT_BBOX')
    def placed(points):
        return [[(p[i]*100-offset[i])/100 for i in range(3)] for p in points]
    metadata=dict(mode=rule['mode'],normalization_offset_cm=list(offset),source_bbox_cm=low+high,
                  resulting_bbox_cm=list(declared),sample_coordinates='MAYA_WORLD_METRES',
                  source_recovery='source_m = maya_world_m + normalization_offset_cm/100')
    return dict(part,positions=placed(source_points)),{key:placed(points) for key,points in curves.items()},metadata


def inputs(args):
    from p05.geometry_input import MAX_BYTES, read_parts
    from p05.seal import decode, package_pin
    require(package_pin() == P05_PIN, 'P05_PIN')
    raw = bound(args.glb,args.source_sha,MAX_BYTES); parts = read_parts(raw)
    require(len(parts) == 1, 'ONE_PRIMITIVE')
    png, material = _texture(raw,parts[0])
    guide_doc = decode(bound(args.guides,args.guide_sha,16 << 20))
    curves = _guides(guide_doc,args.source_sha)
    part,curves,placement=_placement(guide_doc,parts[0],curves)
    return part, png, material, curves, guide_doc['proposal_sha256'],placement


def _dag(om, name):
    listing = om.MSelectionList(); listing.add(name)
    return listing.getDagPath(0)


def _native_texture(node):
    from maya import OpenMaya as om1, OpenMayaRender as render
    selected = om1.MSelectionList(); selected.add(node); obj = om1.MObject(); selected.getDependNode(0,obj)
    result = render.MRenderUtil.exactFileTextureName(obj)
    require(bool(result), 'UNRESOLVED_TEXTURE')
    return local(result)


def _camera_plan(part,curves):
    pts = [p for row in curves.values() for p in row]
    lows = [min(p[i] for p in pts) for i in range(3)]; highs = [max(p[i] for p in pts) for i in range(3)]
    center = [(a+b)*50 for a,b in zip(lows,highs)]
    # A horizontally fitted 36 mm film gate also frames the guide hull at 16:9.
    # At the nearest guide depth its widest projected dimension occupies at most 68%.
    aspect, fill, lens, gate = 16/9, .68, 50., 36.
    width = max((highs[2]-lows[2])*100, (highs[1]-lows[1])*100*aspect, .01)/fill
    xs = [p[0]*100 for p in part['positions']]
    front = max(max(xs),highs[0]*100)
    eye_x = max(highs[0]*100 + width*lens/gate, front + .10*width)
    # A protruding piece may require a greater working distance. Compensate the lens
    # at the nearest guide plane so a distant side detail cannot shrink the face view.
    lens = (eye_x - highs[0]*100)*gate/width
    near = max(.0001,min(1.,(eye_x-front)*.1))
    return dict(position_cm=[eye_x,center[1],center[2]], center_cm=center, width_cm=width,
                near_cm=near, far_cm=max(eye_x-min(xs)+width,10), interest_cm=eye_x-center[0],
                focal_length_mm=lens,horizontal_gate_mm=gate)


def _build(cmds, om, part, texture_name, material, curves, scene):
    cmds.currentUnit(linear='cm'); cmds.upAxis(axis='y', rotateView=False)
    model = cmds.createNode('transform',name=MODEL)
    polygons = [i for tri in part['triangles'] for i in tri]; counts = [3] * len(part['triangles'])
    points = [om.MPoint(*(v*100 for v in point)) for point in part['positions']]
    fn = om.MFnMesh(); shape = fn.create(points,counts,polygons,parent=_dag(om,model).node())
    om.MFnDagNode(shape).setName(MODEL+'Shape'); fn = om.MFnMesh(_dag(om,'|'+MODEL+'|'+MODEL+'Shape'))
    us,vs = zip(*part['uvs']); fn.setUVs(us,[1-v for v in vs]); fn.assignUVs(counts,polygons)
    fn.setVertexNormals([om.MVector(*n) for n in part['normals']],list(range(len(points))),om.MSpace.kObject)
    cmds.setAttr(MODEL+'Shape.doubleSided',material['double_sided'])
    shader = cmds.shadingNode('standardSurface',asShader=True,name=SHADER)
    shading_group = cmds.sets(name=SG,renderable=True,noSurfaceShader=True,empty=True)
    file = cmds.shadingNode('file',asTexture=True,isColorManaged=True,name=FILE)
    place = cmds.shadingNode('place2dTexture',asUtility=True,name=PLACE)
    for src,dst in [('outUV','uvCoord'),('outUvFilterSize','uvFilterSize')] + [(p,p) for p in
            ('coverage','translateFrame','rotateFrame','mirrorU','mirrorV','stagger','wrapU','wrapV','repeatUV',
             'offset','rotateUV','noiseUV','vertexUvOne','vertexUvTwo','vertexUvThree','vertexCameraOne')]:
        cmds.connectAttr(place+'.'+src,file+'.'+dst)
    cmds.setAttr(file+'.fileTextureName',texture_name,type='string')
    cmds.setAttr(file+'.ignoreColorSpaceFileRules',True); cmds.setAttr(file+'.colorSpace','sRGB',type='string')
    cmds.setAttr(shader+'.base',1); cmds.setAttr(shader+'.metalness',material['metallic'])
    cmds.setAttr(shader+'.specularRoughness',material['roughness'])
    cmds.connectAttr(file+'.outColor',shader+'.baseColor'); cmds.connectAttr(shader+'.outColor',shading_group+'.surfaceShader')
    cmds.sets(model,edit=True,forceElement=shading_group)
    group = cmds.createNode('transform',name=GROUP)
    for key,controls in curves.items():
        name=NAMES[key]; n = len(controls); transform = cmds.createNode('transform',name=name,parent=group)
        points = [om.MPoint(*(v*100 for v in p)) for p in controls+controls[:3]]
        shape = om.MFnNurbsCurve().create(points,list(range(-2,n+3)),3,om.MFnNurbsCurve.kPeriodic,False,False,
                                          _dag(om,transform).node())
        shape_name = om.MFnDagNode(shape).setName(name+'Shape')
        cmds.setAttr(shape_name+'.overrideEnabled',True); cmds.setAttr(shape_name+'.overrideRGBColors',True)
        cmds.setAttr(shape_name+'.overrideColorRGB',*COLORS[key],type='double3')
        cmds.setAttr(shape_name+'.lineWidth',3.)
        cmds.setAttr(shape_name+'.alwaysDrawOnTop',True)
    camera = _camera_plan(part,curves)
    for name in ('persp','front'):
        cmds.xform(name,worldSpace=True,translation=camera['position_cm'],rotation=(0,90,0))
        cmds.camera(name,edit=True,orthographic=name=='front',orthographicWidth=camera['width_cm'],
                    focalLength=camera['focal_length_mm'],horizontalFilmAperture=camera['horizontal_gate_mm']/25.4,
                    verticalFilmAperture=24/25.4,filmFit='horizontal',overscan=1.,
                    nearClipPlane=camera['near_cm'],farClipPlane=camera['far_cm'],centerOfInterest=camera['interest_cm'])
        cmds.setAttr(name+'Shape.tumblePivot',*camera['center_cm'],type='double3')
    for shape in cmds.ls(type='camera'):
        cmds.setAttr(shape+'.renderable',shape=='perspShape')
    cmds.select(clear=True)
    cmds.file(rename=str(scene)); cmds.file(save=True,type='mayaAscii',options='v=1;p=17',uiConfiguration=False)


def _vec(p):
    return [p.x,p.y,p.z]


def _camera_readback(cmds,om,name,plan,curve_rows):
    shape=name+'Shape'; dag=_dag(om,shape); cam=om.MFnCamera(dag); ortho=cam.isOrtho()
    direction=_vec(cam.viewDirection(om.MSpace.kWorld)); up=_vec(cam.upDirection(om.MSpace.kWorld))
    eye=_vec(cam.eyePoint(om.MSpace.kWorld)); interest=_vec(cam.centerOfInterestPoint(om.MSpace.kWorld))
    pivot=list(cmds.getAttr(shape+'.tumblePivot')[0]); near=cam.nearClippingPlane; far=cam.farClippingPlane
    require(ortho==(name=='front') and bool(cmds.getAttr(shape+'.orthographic'))==ortho
            and bool(cmds.getAttr(shape+'.renderable'))==(name=='persp')
            and math.dist(direction,[-1,0,0])<1e-6 and math.dist(up,[0,1,0])<1e-6
            and math.dist(eye,plan['position_cm'])<1e-5 and math.dist(interest,plan['center_cm'])<1e-5
            and math.dist(pivot,plan['center_cm'])<1e-5 and abs(cam.centerOfInterest-plan['interest_cm'])<1e-5
            and abs(cam.focalLength-plan['focal_length_mm'])<1e-4 and abs(near-plan['near_cm'])<1e-5
            and abs(far-plan['far_cm'])<1e-4 and (not ortho or abs(cam.orthoWidth-plan['width_cm'])<1e-5), 'FACE_CAMERA')
    # Testing the control hull also bounds every point of these nonrational cubic splines.
    inv=dag.inclusiveMatrixInverse()
    hull=[om.MPoint(*(v*100 for v in cv))*inv for row in curve_rows for cv in row['cvs_m'][:row['spans']]]
    require(all(near < -p.z < far for p in hull),'GUIDE_CAMERA_CLIPPING')
    ports=[]
    for width,height in ((900,900),(1200,900),(1600,900)):
        left,right,bottom,top=cam.getViewingFrustum(width/height)
        uv=[]
        for p in hull:
            scale=1. if ortho else near/(-p.z)
            uv.append(((p.x*scale-left)/(right-left),(p.y*scale-bottom)/(top-bottom)))
        us,vs=zip(*uv); bounds=[min(us),min(vs),max(us),max(vs)]
        margin=min(bounds[0],bounds[1],1-bounds[2],1-bounds[3]); require(margin>=.12,'GUIDE_CAMERA_MARGIN')
        port=dict(size_px=[width,height],guide_hull_bounds_01=bounds,minimum_margin_fraction=margin,
                  guide_hull_fill_fraction=max(bounds[2]-bounds[0],bounds[3]-bounds[1]))
        if not ortho:
            port['field_of_view_deg']=[math.degrees(x) for x in cam.getPortFieldOfView(width,height)]
        ports.append(port)
    return dict(shape=shape,orthographic=ortho,renderable=bool(cmds.getAttr(shape+'.renderable')),
                position_cm=eye,center_cm=interest,tumble_pivot_cm=pivot,interest_cm=cam.centerOfInterest,
                near_cm=near,far_cm=far,view_direction=direction,up_direction=up,viewports=ports,
                focal_length_mm=None if ortho else cam.focalLength,
                width_cm=cam.orthoWidth if ortho else (right-left)*cam.centerOfInterest/near)


def _snapshot(cmds, om, part, texture, material, curves, placement):
    require(cmds.currentUnit(q=True,linear=True)=='cm' and cmds.upAxis(q=True,axis=True)=='y', 'UNITS')
    require(not cmds.ls(type='script') and not cmds.ls(type='expression'), 'SCRIPT_FREE_SCENE')
    require(cmds.ls(type='mesh',long=True)==['|'+MODEL+'|'+MODEL+'Shape'] and not cmds.file(q=True,reference=True), 'MESH_INVENTORY')
    fn = om.MFnMesh(_dag(om,MODEL+'Shape')); counts, vertices = fn.getVertices()
    ids = [i for tri in part['triangles'] for i in tri]
    require(all(n==3 for n in counts) and list(vertices)==ids and fn.numVertices==len(part['positions']), 'TRIANGLE_IDENTITY')
    positions = fn.getPoints(om.MSpace.kWorld)
    pos_error = max(math.dist([v/100 for v in _vec(p)],q) for p,q in zip(positions,part['positions']))
    require(pos_error <= 2e-6, 'MODEL_POSITIONS')
    bbox=[min(p[i] for p in positions) for i in range(3)]+[max(p[i] for p in positions) for i in range(3)]
    bbox_error=max(abs(a-b) for a,b in zip(bbox,placement['resulting_bbox_cm']))
    require(bbox_error<=1e-3,'NATIVE_PLACEMENT')
    identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    curve_names=[NAMES[key] for key in curves]
    for transform in (MODEL,GROUP,*curve_names):
        require(max(abs(a-b) for a,b in zip(cmds.xform(transform,q=True,ws=True,matrix=True),identity))<1e-10
                and math.hypot(*cmds.xform(transform,q=True,ws=True,rotatePivot=True))<1e-10
                and math.hypot(*cmds.xform(transform,q=True,ws=True,scalePivot=True))<1e-10,'IDENTITY_TRANSFORMS')
    uvset=fn.currentUVSetName(); require(list(fn.getUVSetNames())==[uvset],'UV_SET')
    u,v = fn.getUVs(uvset); uvcounts,uvids=fn.getAssignedUVs(uvset)
    require(list(uvcounts)==list(counts) and list(uvids)==ids,'UV_CORNER_ORDER')
    uv_error=max(math.dist((u[ui],1-v[ui]),part['uvs'][vi]) for ui,vi in zip(uvids,ids)); require(uv_error<=2e-6,'UV_VALUES')
    normal_counts,normal_ids=fn.getNormalIds(); normals=fn.getNormals(om.MSpace.kWorld)
    require(list(normal_counts)==list(counts) and len(normal_ids)==len(ids),'CORNER_NORMALS')
    dot=min(sum(a*b for a,b in zip(_vec(normals[ni]),part['normals'][vi])) for ni,vi in zip(normal_ids,ids))
    require(dot>.99998,'NORMAL_VALUES')
    groups, slots = fn.getConnectedShaders(0)
    require(len(groups)==1 and om.MFnDependencyNode(groups[0]).name()==SG and len(slots)==len(counts)
            and all(int(i)==0 for i in slots) and cmds.nodeType(SHADER)=='standardSurface'
            and cmds.isConnected(SHADER+'.outColor', SG+'.surfaceShader') and cmds.isConnected(FILE+'.outColor',SHADER+'.baseColor')
            and cmds.isConnected(PLACE+'.outUV',FILE+'.uvCoord') and cmds.getAttr(FILE+'.colorSpace')=='sRGB'
            and cmds.ls(type='file')==[FILE] and cmds.getAttr(MODEL+'Shape.doubleSided')==material['double_sided']
            and abs(cmds.getAttr(SHADER+'.metalness')-material['metallic'])<1e-6
            and abs(cmds.getAttr(SHADER+'.specularRoughness')-material['roughness'])<1e-6,'MATERIAL_READBACK')
    from p05.seal import read
    resolved = _native_texture(FILE)
    require(resolved==local(texture) and digest(read(resolved,32<<20))==material['texture_sha256'], 'TEXTURE_READBACK')
    expected = {'|'+GROUP+'|'+name+'|'+name+'Shape' for name in curve_names}
    require(set(cmds.ls(type='nurbsCurve',long=True))==expected and set(cmds.listRelatives(GROUP,children=True) or [])==set(curve_names)
            and set(cmds.ls(type='camera'))=={'frontShape','sideShape','perspShape','topShape'}, 'DAG_INVENTORY')
    rows = []
    for key,controls in curves.items():
        name=NAMES[key]; curve=om.MFnNurbsCurve(_dag(om,name+'Shape')); n=len(controls)
        cv=[[_/100 for _ in _vec(p)] for p in curve.cvPositions(om.MSpace.kWorld)]
        require(curve.degree==3 and curve.form==om.MFnNurbsCurve.kPeriodic and curve.numSpans==n and curve.numCVs==n+3
                and list(curve.knots())==list(range(-2,n+3)) and tuple(curve.knotDomain)==(0,n)
                and max(math.dist(a,b) for a,b in zip(cv,controls+controls[:3]))<=2e-7, 'PERIODIC_CVS')
        params=[i/256 for i in range(n*256+1)]; samples=[[_/100 for _ in _vec(curve.getPointAtParam(t,om.MSpace.kWorld))] for t in params]
        pivot=cmds.xform(name,q=True,ws=True,rotatePivot=True); scale_pivot=cmds.xform(name,q=True,ws=True,scalePivot=True)
        require(math.hypot(*pivot)<1e-10 and math.dist(pivot,scale_pivot)<1e-10
                and math.dist(samples[0],samples[-1])<=2e-7 and cmds.getAttr(name+'Shape.overrideEnabled')
                and cmds.getAttr(name+'Shape.overrideRGBColors') and math.dist(cmds.getAttr(name+'Shape.overrideColorRGB')[0],COLORS[key])<1e-5
                and cmds.getAttr(name+'Shape.lineWidth')==3 and cmds.getAttr(name+'Shape.alwaysDrawOnTop')
                and cmds.getAttr(name+'Shape.dispGeometry') and not cmds.listConnections(name+'Shape.create',s=True,d=False), 'GUIDE_READBACK')
        rows.append(dict(id=key,name=name,degree=3,form='periodic',spans=n,domain=list(curve.knotDomain),knots=list(curve.knots()),
                         cvs_m=cv,parameters=params,samples_m=samples,native_samples_per_span=256,pivot_cm=pivot,editable=True,
                         always_draw_on_top=True,line_width=3,color=list(COLORS[key])))
    camera_plan=_camera_plan(part,curves)
    camera=_camera_readback(cmds,om,'persp',camera_plan,rows)
    inspection_camera=_camera_readback(cmds,om,'front',camera_plan,rows)
    return dict(maya_placement=dict(**placement,observed_bbox_cm=bbox,max_bbox_error_cm=bbox_error,identity_transforms_and_pivots=True),
                mesh=dict(vertices=fn.numVertices, triangles=fn.numPolygons, position_max_error_m=pos_error, uv_max_error=uv_error,
                          normal_min_dot=dot,index_order_exact=True,material=material,texture_sha256=material['texture_sha256'],
                          resolved_in_package=True,resolved_texture=resolved.name,shading_group=SG,colorspace='sRGB'),
                curves=rows,camera=camera,inspection_camera=inspection_camera)


def _remove_owned(path, identity):
    try:
        current=path.lstat()
    except FileNotFoundError:
        return
    if (current.st_dev,current.st_ino)==identity and not stat.S_ISLNK(current.st_mode):
        path.unlink()


def _exclusive(path,data):
    path=local(path,new=True); opened=path.open('xb')
    info=os.fstat(opened.fileno()); identity=(info.st_dev,info.st_ino)
    try:
        with opened:
            require(opened.write(data)==len(data),'SHORT_WRITE')
            opened.flush(); os.fsync(opened.fileno())
    except (Exception,KeyboardInterrupt):
        _remove_owned(path,identity)
        raise
    return path,identity


def _worker(args):
    root=local(args.qa_root); require(Path(sys.executable).name.lower()=='mayapy.exe' and sys.flags.isolated
            and local(Path.cwd())==root/'workspace' and local(os.environ['MAYA_APP_DIR'])==root/'profile'
            and os.environ['MAYA_SKIP_USERSETUP_PY']=='1', 'ISOLATED_PROCESS')
    prefix=local(args.p05_root); package=local(prefix/'p05')
    manifest=local(package/'manifest.json').read_bytes(); require(digest(manifest)==P05_PIN,'P05_PIN')
    manifest_files=json.loads(manifest)['files']
    for name in ('__init__.py','geometry_input.py','seal.py'):
        require(digest(local(package/name).read_bytes())==manifest_files[name],'P05_PIN')
    sys.path.insert(0,str(prefix))
    part,png,material,curves,proposal_sha,placement=inputs(args)
    out=local(args.out,new=args.build); report=local(args.report,new=True)
    require(out.suffix.lower()=='.ma' and report.suffix.lower()=='.json' and out!=report, 'OUTPUT_TYPE')
    name='BaseColor_'+digest(png)[:24]+'.png'; tex=out.parent/name
    if args.verify:
        raw=bound(out,args.scene_sha,160<<20); require(raw.startswith(b'//Maya ASCII') and digest(png)==digest(bound(tex,material['texture_sha256'],32<<20)), 'SCENE_SIGNATURE')
    else:
        local(tex,new=True)
    import maya.standalone
    maya.standalone.initialize(name='python')
    try:
        from maya import cmds
        from maya.api import OpenMaya as om
        require(cmds.about(batch=True) and cmds.about(apiVersion=True)==20260300
                and local(cmds.internalVar(userAppDir=True))==root/'profile'
                and not cmds.file(q=True,sceneName=True) and not cmds.ls(type='mesh'), 'FRESH_MAYA')
        cmds.workspace(str(root/'workspace'),openWorkspace=True)
        require(local(cmds.workspace(q=True,rootDirectory=True))==root/'workspace','PRIVATE_PROJECT')
        if args.build:
            # Author in a fresh scratch directory; publish only after native reopen and verification.
            stage=Path(tempfile.mkdtemp(prefix='scene-',dir=root)); stage_scene=stage/out.name; stage_tex=stage/name
            _exclusive(stage_tex,png)
            authored=stage/('native-'+out.name)
            _build(cmds,om,part,name,material,curves,authored)
            from p05.seal import read
            _exclusive(stage_scene,_clean_native_ascii(read(authored,160<<20)))
        else:
            stage_scene,stage_tex=out,tex
        from p05.seal import read
        with ExitStack() as locks:
            locks.enter_context(_read_lock(stage_scene)); locks.enter_context(_read_lock(stage_tex))
            sceneraw=read(stage_scene,160<<20); scene_sha=digest(sceneraw)
            require(args.build or scene_sha==args.scene_sha,'CHANGED_SCENE')
            require(digest(read(stage_tex,32<<20))==material['texture_sha256'],'TEXTURE_READBACK')
            cmds.file(new=True,force=True)
            cmds.file(str(stage_scene),open=True,force=True,executeScriptNodes=False,loadReferenceDepth='none')
            proof=_snapshot(cmds,om,part,stage_tex,material,curves,placement)
        # Check portable authored field too: the native file node can expand its value in memory on read.
        require(re.search(rb'setAttr\s+"\.(?:ftn|fileTextureName)"\s+-type\s+"string"\s+"'+re.escape(name.encode())+rb'";',sceneraw), 'RELATIVE_TEXTURE')
        require(not args.verify or scene_sha==args.scene_sha,'CHANGED_SCENE')
        bound(args.glb,args.source_sha,32<<20); bound(args.guides,args.guide_sha,16<<20)
        result=dict(schema='facial-guide-maya-native/v1',mode='build' if args.build else 'verify', units='cm',
                    maya_api=cmds.about(apiVersion=True),pid=os.getpid(),p05_module_sha256=P05_PIN,
                    source_sha256=args.source_sha,guide_sha256=args.guide_sha,proposal_sha256=proposal_sha,scene_sha256=scene_sha,**proof)
        created=[]
        try:
            if args.build:
                created.append(_exclusive(tex,png)); created.append(_exclusive(out,sceneraw))
            _exclusive(report,json.dumps(result,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode())
        except (Exception,KeyboardInterrupt):
            for path,identity in reversed(created):
                _remove_owned(path,identity)
            raise
    finally:
        maya.standalone.uninitialize()


def _configured_mayapy(explicit):
    if explicit is not None:
        return Path(explicit).absolute()
    configured=os.environ.get('P06B_MAYAPY')
    if configured:
        return Path(configured).absolute()
    location=os.environ.get('MAYA_LOCATION')
    require(location,'CONFIGURE_MAYAPY')
    return (Path(location)/'bin'/'mayapy.exe').absolute()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True); mode.add_argument('--build',action='store_true'); mode.add_argument('--verify',action='store_true')
    for key in ('qa-root','p05-root','glb','guides','out','report'):
        parser.add_argument('--'+key,type=Path,required=True)
    for key in ('source-sha','guide-sha','scene-sha'):
        parser.add_argument('--'+key,required=key!='scene-sha')
    parser.add_argument('--mayapy',type=Path,help='Maya 2026.3 interpreter; defaults to P06B_MAYAPY or MAYA_LOCATION/bin/mayapy.exe')
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    for path in ('qa_root','p05_root','glb','guides','out','report'):
        setattr(args,path,getattr(args,path).absolute())
    require(all(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) for v in
                ([args.source_sha,args.guide_sha,args.scene_sha] if args.verify else [args.source_sha,args.guide_sha])), 'PINS')
    if args.worker:
        _worker(args); return 0
    args.mayapy=_configured_mayapy(args.mayapy)
    require(os.name=='nt' and digest(local(args.mayapy).read_bytes())==MAYAPY_PIN
            and digest(local(args.mayapy.with_name('maya.exe')).read_bytes())==MAYA_PIN, 'MAYA_BINARY')
    root=local(args.qa_root,new=True); root.mkdir()
    for n in ('profile','local','roaming','temp','workspace'):
        (root/n).mkdir()
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','MAYA','MESHSCOUT','BLENDER','MTOA','ARNOLD','OCIO','QT_'))}
    env.update(MAYA_APP_DIR=str(root/'profile'),MAYA_SKIP_USERSETUP_PY='1',MAYA_DISABLE_CER='1',MAYA_DISABLE_CIP='1',
               MAYA_DISABLE_ADP='1',MAYA_PROJECT=str(root/'workspace'),LOCALAPPDATA=str(root/'local'),APPDATA=str(root/'roaming'),
               TMP=str(root/'temp'),TEMP=str(root/'temp'),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    cmd=[str(args.mayapy),'-I','-B',str(Path(__file__).resolve()),'--worker','--build' if args.build else '--verify']
    for key in ('qa_root','p05_root','glb','source_sha','guides','guide_sha','out','report','scene_sha'):
        value=getattr(args,key)
        if value is not None:
            cmd.extend(['--'+key.replace('_','-'),str(value)])
    with (root/'native.log').open('xb') as log:
        result=subprocess.run(cmd,env=env,cwd=root/'workspace',stdout=log,stderr=subprocess.STDOUT,
                              timeout=180,creationflags=subprocess.CREATE_NO_WINDOW)
    require(result.returncode==0 and args.report.is_file(),'NATIVE_WORKER_SEE_PRIVATE_LOG')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
