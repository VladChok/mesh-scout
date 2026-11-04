"""Opt-in static asset assembly. Only new import UUIDs may be cleaned up.

Rebuilds job-owned mesh data into identity transforms using world-space points,
face-corner UV indices/normals/colors and exact per-face shader assignments.
Never uses scene-wide weld, undo, namespace merge or global project settings.
"""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from mesh_scout_clean_topology import metrics


def slug(value):
    text=unicodedata.normalize('NFKD',str(value)).encode('ascii','ignore').decode()
    text=re.sub('[^A-Za-z0-9_]+','_',text).strip('_')[:48]
    if not text:
        text='Asset'
    if text[0].isdigit():
        text='Asset_'+text
    return text


def _fn(name):
    import maya.api.OpenMaya as om
    s=om.MSelectionList();s.add(name)
    return om.MFnMesh(s.getDagPath(0))


def _uuid(name):
    import maya.cmds as cmds
    return cmds.ls(name,uuid=True)[0]


def _node(uid):
    import maya.cmds as cmds
    found=cmds.ls(uid,long=True) or []
    if len(found)!=1:
        return None
    return found[0] if found[0].startswith('|') else ':'+found[0].lstrip(':')


def matrix_guard():
    import maya.cmds as cmds
    return {_uuid(n):{'local':cmds.xform(n,query=True,objectSpace=True,matrix=True),
                     'world':cmds.xform(n,query=True,worldSpace=True,matrix=True)}
            for n in cmds.ls(type='transform',long=True) or []}


def all_uuids():
    import maya.cmds as cmds
    # Resolve individually: ls(uuid=True) on a changing DG may return names
    # for recently-created shading nodes in Maya 2026.
    return {_uuid(n) for n in cmds.ls(long=True) or []}


def mesh_snapshot(name):
    import maya.api.OpenMaya as om
    fn=_fn(name)
    counts,indices=fn.getVertices()
    faces=[list(fn.getPolygonVertices(i)) for i in range(fn.numPolygons)]
    normal_table=fn.getNormals(om.MSpace.kWorld)
    _,normal_ids=fn.getNormalIds()
    uvs={}
    for uv in fn.getUVSetNames():
        u,v=fn.getUVs(uv); c,ids=fn.getAssignedUVs(uv)
        uvs[uv]={'u':list(u),'v':list(v),'counts':list(c),'ids':list(ids)}
    colors={}
    for color in fn.getColorSetNames():
        colors[color]={'values':[list(v) for v in fn.getFaceVertexColors(color)]}
    uv=next((value for value in uvs.values() if len(value['ids'])==len(indices)
             and value['counts']==list(counts)),None)
    corner_uv=[];at=0
    for c in counts:
        corner_uv.append([[uv['u'][i],uv['v'][i]] for i in uv['ids'][at:at+c]] if uv else [])
        at+=c
    points=[list(p)[:3] for p in fn.getPoints(om.MSpace.kWorld)]
    normals=[list(normal_table[i]) for i in normal_ids]
    hard={}
    for v,n in zip(indices,normals):
        hard.setdefault(v,set()).add(tuple(round(x,4) for x in n))
    return {'points':points,'faces':faces,'counts':list(counts),'indices':list(indices),'uvs':uvs,
            'normals':normals,'colors':colors,'metrics':metrics(points,faces,corner_uv if uv else None),
            'hard_edges':sum(not fn.isEdgeSmooth(i) for i in range(fn.numEdges)),
            'hard_normal_vertices':sum(len(v)>1 for v in hard.values())}


def assemble(namespace, objects, owned, doc, asset_label, match_material):
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    topology=doc.get('clean_maya',{})
    def hold(reason):
        return {'status':'HOLD','reason':reason,'warnings':[reason]}
    # API mesh coordinates are centimetres. Never change a user's scene units
    # or up axis implicitly; this first static clean mode supports cm/Y-up.
    if cmds.currentUnit(query=True,linear=True)!='cm' or cmds.upAxis(query=True,axis=True)!='y':
        return hold('CLEAN_UNITS_HOLD: REQUIRES_CM_Y_UP')
    if topology.get('status')!='PASS':
        return hold('; '.join(topology.get('warnings') or ['TOPOLOGY_WELD_HOLD: MISSING_CONVERTER_PROOF']))
    meshes=[o for o in objects if cmds.objExists(o) and cmds.nodeType(o)=='mesh' and
            not cmds.getAttr(o+'.intermediateObject')]
    if not meshes:
        return hold('CLEAN_MESH_HOLD: NO_MESH')
    if any(cmds.ls(cmds.listHistory(m) or [],type='skinCluster') for m in meshes):
        return hold('CLEAN_STATIC_ONLY_HOLD: SKIN')
    for uid in owned:
        node=_node(uid)
        if node and cmds.referenceQuery(node,isNodeReferenced=True):
            return hold('CLEAN_OWNERSHIP_HOLD: REFERENCE')
    material_nodes=cmds.ls(materials=True) or []
    material_map={};claimed=set()
    for item in doc.get('materials',[]):
        node=match_material(material_nodes,namespace,item,claimed)
        if not node or _uuid(node) not in owned:
            return hold('MATERIAL_HOLD: AMBIGUOUS_JOB_MATERIAL')
        claimed.add(node);material_map[node]=item
    captures=[];used=set()
    for mesh in meshes:
        if _uuid(mesh) not in owned:
            return hold('CLEAN_OWNERSHIP_HOLD: MESH')
        fn=_fn(mesh); shaders,assignments=fn.getConnectedShaders(0)
        slots=[]
        for shader in shaders:
            sg=om.MFnDependencyNode(shader).name()
            if _uuid(sg) not in owned:
                return hold('MATERIAL_HOLD: EXTERNAL_SG')
            source=cmds.listConnections(sg+'.surfaceShader',source=True,destination=False) or []
            if len(source)!=1 or source[0] not in material_map:
                return hold('MATERIAL_HOLD: SHADER_ASSIGNMENT')
            slots.append(source[0]);used.add(source[0])
        if not slots or any(i<0 or i>=len(slots) for i in assignments):
            return hold('MATERIAL_HOLD: UNASSIGNED_FACE')
        captures.append((mesh,mesh_snapshot(mesh),[slots[i] for i in assignments]))
    # Validate actual stable image files and manifest SHA before replacing shaders.
    texture_root=Path(doc['_texture_root']).resolve();textures={}
    for node in sorted(used):
        item=material_map[node];name=item.get('textures',{}).get('baseColor')
        file=(texture_root / str(name)).resolve() if name else None
        image=next((i for i in doc.get('images',[]) if i.get('name')==name),None)
        if not file or not file.is_relative_to(texture_root) or not file.is_file() or not image:
            return hold('MATERIAL_HOLD: MISSING_BASECOLOR')
        actual=hashlib.sha256(file.read_bytes()).hexdigest()
        if actual!=image.get('sha256'):
            return hold('MATERIAL_HOLD: IMAGE_SHA_MISMATCH')
        textures[node]=(file,actual)
    points=[p for _,s,_ in captures for p in s['points']]
    if not points:
        return hold('CLEAN_MESH_HOLD: EMPTY')
    lo=[min(p[k] for p in points) for k in range(3)];hi=[max(p[k] for p in points) for k in range(3)]
    offset=[(lo[0]+hi[0])/2,lo[1],(lo[2]+hi[2])/2]
    base=slug(asset_label or Path(doc.get('source','Asset')).stem)
    existing={n.rsplit('|',1)[-1].casefold() for n in cmds.ls(long=True) or []}
    prefix=base;index=2
    while any(n.startswith(prefix.casefold()+'_') for n in existing):
        prefix=base+'_'+str(index).zfill(3);index+=1
    created={};targets={};new_meshes=[];new_shaders={};graphs=[]
    creation_baseline=all_uuids()
    def remember(node,target):
        uid=_uuid(node);created[uid]=node;targets[uid]=target;return uid
    def create(kind,name,**kwargs):
        node=cmds.createNode(kind,name=':'+namespace+':'+name,**kwargs)
        return remember(node,name)
    root_uid=None
    if len(captures)>1:
        root_uid=create('transform',prefix+'_GRP')
    for index,old in enumerate(sorted(used),1):
        label=prefix if len(used)==1 else prefix+'_'+str(index).zfill(2)
        shader=cmds.shadingNode('standardSurface',asShader=True,name=':'+namespace+':'+label+'_MAT')
        suid=remember(shader,label+'_MAT')
        sg=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name=':'+namespace+':'+label+'_SG')
        sguid=remember(sg,label+'_SG')
        cmds.connectAttr(shader+'.outColor',sg+'.surfaceShader')
        node=cmds.shadingNode('file',asTexture=True,name=':'+namespace+':'+label+'_BaseColor_FILE')
        fuid=remember(node,label+'_BaseColor_FILE')
        place=cmds.shadingNode('place2dTexture',asUtility=True,name=':'+namespace+':'+label+'_BaseColor_UV')
        puid=remember(place,label+'_BaseColor_UV')
        cmds.connectAttr(place+'.outUV',node+'.uvCoord')
        cmds.connectAttr(place+'.outUvFilterSize',node+'.uvFilterSize')
        file,digest=textures[old]
        cmds.setAttr(node+'.fileTextureName',str(file),type='string')
        cmds.setAttr(node+'.colorSpace','sRGB',type='string')
        cmds.setAttr(shader+'.base',1)
        cmds.connectAttr(node+'.outColor',shader+'.baseColor')
        new_shaders[old]=sguid
        graphs.append({'shader_uuid':suid,'sg_uuid':sguid,'file_uuid':fuid,'place_uuid':puid,
                       'png_sha256':digest,'png_exists':True,'color_space':'sRGB',
                       'source_material':material_map[old]['name']})
    part_labels=set()
    for index,(old,state,face_materials) in enumerate(captures,1):
        part=(cmds.listRelatives(old,parent=True,fullPath=True) or ['Part'+str(index)])[0].rsplit(':',1)[-1].rsplit('|',1)[-1]
        part=slug(part)
        if re.fullmatch(r'(Mesh_?\d*|Cube(_\d+)?)',part,re.I):
            part='Part'+str(index).zfill(2)
        label=prefix if len(captures)==1 else prefix+'_'+part
        if label in part_labels:
            label+='_'+str(index).zfill(2)
        part_labels.add(label)
        transform=create('transform',label+'_GEO',**({'parent':_node(root_uid)} if root_uid else {}))
        selection=om.MSelectionList();selection.add(_node(transform));parent=selection.getDependNode(0)
        normalized=[om.MPoint(*(v-o for v,o in zip(p,offset))) for p in state['points']]
        fn=om.MFnMesh();shape=fn.create(normalized,state['counts'],state['indices'],parent=parent)
        shape_name=om.MFnDagNode(shape).fullPathName()
        cmds.rename(shape_name,':'+namespace+':'+label+'_GEOShape')
        shape_uid=remember(om.MFnDagNode(shape).fullPathName(),label+'_GEOShape')
        if state['uvs'] and 'map1' not in state['uvs']:
            fn.renameUVSet('map1',next(iter(state['uvs'])))
        for name,uv in state['uvs'].items():
            if name not in fn.getUVSetNames():
                fn.createUVSet(name)
            fn.setUVs(uv['u'],uv['v'],name);fn.assignUVs(uv['counts'],uv['ids'],name)
        if state['uvs']:
            fn.setCurrentUVSetName(next(iter(state['uvs'])))
        face_ids=[i for i,c in enumerate(state['counts']) for _ in range(c)]
        normals_by_face=[];at=0
        for face in state['faces']:
            normals_by_face.append({v:state['normals'][at+i] for i,v in enumerate(face)});at+=len(face)
        from mesh_scout_clean_topology import edges
        edge_normals=edges(state['faces'])
        iterator=om.MItMeshEdge(shape)
        while not iterator.isDone():
            a,b=iterator.vertexId(0),iterator.vertexId(1)
            connected=edge_normals[tuple(sorted((a,b)))]
            smooth=len(connected)==2 and all(
                sum((x-y)**2 for x,y in zip(normals_by_face[connected[0][0]][v],normals_by_face[connected[1][0]][v]))<1e-10
                for v in (a,b))
            fn.setEdgeSmoothing(iterator.index(),smooth);iterator.next()
        fn.cleanupEdgeSmoothing()
        # Keep Maya's shared normal IDs from the smooth/hard partition.
        # setFaceVertexNormals/lockFaceVertexNormals harden even coplanar
        # triangulation edges in Maya 2026; setNormals retains the partition.
        _,normal_ids=fn.getNormalIds()
        normal_values=list(fn.getNormals(om.MSpace.kObject))
        for normal_id,normal in zip(normal_ids,state['normals']):
            normal_values[normal_id]=om.MFloatVector(*normal)
        fn.setNormals(normal_values,om.MSpace.kObject)
        for name,c in state['colors'].items():
            fn.createColorSet(name,False)
            fn.setCurrentColorSetName(name)
            fn.setFaceVertexColors([om.MColor(v) for v in c['values']],face_ids,state['indices'])
        for old_shader,sguid in new_shaders.items():
            members=[_node(shape_uid)+'.f['+str(i)+']' for i,mat in enumerate(face_materials) if mat==old_shader]
            if members:
                cmds.sets(_node(shape_uid) if len(members)==len(face_materials) else members,
                          edit=True,forceElement=_node(sguid))
        measured=mesh_snapshot(_node(shape_uid))
        if measured['uvs']!=state['uvs'] or measured['faces']!=state['faces']:
            raise RuntimeError('CLEAN_VERIFY_HOLD: UV_OR_TOPOLOGY')
        if not all(sum(a*b for a,b in zip(x,y))>.9999 for x,y in zip(state['normals'],measured['normals'])):
            raise RuntimeError('CLEAN_VERIFY_HOLD: NORMALS')
        if measured['colors']!=state['colors']:
            raise RuntimeError('CLEAN_VERIFY_HOLD: COLORS')
        new_meshes.append(shape_uid)
        if not root_uid:
            root_uid=transform
    # Maya creates native set/cache support while assigning shaders. These are
    # required graph members, not abandoned FBX intermediates; name them too.
    native_support=[]
    extras=all_uuids()-creation_baseline-set(created)
    for i,uid in enumerate(sorted(extras),1):
        node=_node(uid);kind=cmds.nodeType(node)
        connected=cmds.listConnections(node) or []
        connected_ids={_uuid(n) for n in connected}
        if kind not in ('materialInfo','groupId') or not connected_ids.intersection(created) or not connected_ids.issubset(set(created)|extras):
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: UNEXPECTED_NATIVE_NODE '+kind)
        target=prefix+('_MaterialInfo_' if kind=='materialInfo' else '_FaceAssignment_ID_')+str(i).zfill(2)
        remember(node,target);native_support.append(uid)
    # UUID-scoped cleanup. Pre-existing UUIDs are absent from this allowlist.
    removed=[uid for uid in owned if _node(uid)]
    for uid in owned:
        node=_node(uid)
        if node:
            cmds.delete(node)
    if any(_node(uid) for uid in owned):
        raise RuntimeError('CLEAN_OWNERSHIP_HOLD: DEBRIS_REMAINS')
    for uid,target in targets.items():
        node=_node(uid)
        if not node:
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: NEW_NODE_LOST')
        cmds.rename(node,':'+target)
        if _node(uid).rsplit('|',1)[-1].lstrip(':')!=target:
            raise RuntimeError('CLEAN_NAMING_HOLD: COLLISION')
    if cmds.namespace(exists=':'+namespace) and not (cmds.namespaceInfo(':'+namespace,listOnlyDependencyNodes=True,recurse=True) or []):
        cmds.namespace(removeNamespace=':'+namespace)
    root=_node(root_uid)
    mesh_rows=[]
    for uid in new_meshes:
        node=_node(uid);s=mesh_snapshot(node)
        mesh_rows.append({'name':node,**s['metrics'],'uv_sets':list(s['uvs']),
                         'hard_normal_vertices':s['hard_normal_vertices'],'color_sets':list(s['colors']),
                         'hard_edges':s['hard_edges'],
                         'face_corner_data_sha256':hashlib.sha256(json.dumps(s,sort_keys=True).encode()).hexdigest()})
    for g in graphs:
        for role in ('shader','sg','file','place'):
            g[role]=_node(g.pop(role+'_uuid'))
    bbox=cmds.exactWorldBoundingBox([_node(uid) for uid in new_meshes])
    return {'status':'SOURCE_QA_PASS','asset_name':prefix,'normalization_mode':'bottom_center_static_cm_Y_up',
        'source_glb_sha256':doc.get('source_sha256') if doc.get('source_format')=='.glb' else None,
        'source_asset_sha256':doc.get('source_sha256'),'working_glb_sha256':doc.get('working_glb_sha256'),
        'working_glb_stage':doc.get('working_glb_stage'),'original_bbox':lo+hi,'resulting_bbox':bbox,
        'normalization_offset_cm':offset,'world_origin':[0,0,0],'root':root,
        'rotatePivot':cmds.xform(root,query=True,worldSpace=True,rotatePivot=True),
        'scalePivot':cmds.xform(root,query=True,worldSpace=True,scalePivot=True),
        'TRS':{k:list(cmds.getAttr(root+'.'+k)[0]) for k in ('translate','rotate','scale')},
        'meshes':mesh_rows,'materials':graphs,'deleted_job_owned_debris_count':len(removed),
        'native_shading_support':[_node(uid) for uid in native_support],
        'job_owned_cleanup':True,
        'basecolor':'PASS','full_pbr':'PARTIAL','warnings':['FULL_PBR_PARTIAL: only verified BaseColor; numeric/PBR factors not adapted']+
        (['VERTEX_COLOR_SHADING_PARTIAL: colors preserved on mesh, not multiplied in shader'] if any(m['color_sets'] for m in mesh_rows) else [])}
