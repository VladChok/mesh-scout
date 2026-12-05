"""Opt-in static asset assembly. Only new import UUIDs may be cleaned up.

Rebuilds job-owned mesh data into identity transforms using world-space points,
face-corner UV indices/normals/colors and exact per-face shader assignments.
Never uses scene-wide weld, undo, namespace merge or global project settings.
"""
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

from mesh_scout_clean_topology import metrics


def checkpoint(stage, journal):
    """Fixed local fault-injection seam; no input can select or execute code."""


def reason_code(value):
    code=str(value).split(':',1)[0].strip()
    allowed={'CLEAN_UNITS_HOLD','TOPOLOGY_WELD_HOLD','CLEAN_SOURCE_ATTRIBUTES_HOLD',
        'MATERIAL_HOLD','CLEAN_STATIC_ONLY_HOLD','CLEAN_MESH_HOLD','CLEAN_OWNERSHIP_HOLD',
        'CLEAN_VERIFY_HOLD','CLEAN_NAMING_HOLD','CLEAN_SCENE_PRESERVATION_HOLD'}
    return code if code in allowed else 'CLEAN_BUILD_ERROR'


def failure_job(job, outcome, reason, rollback):
    outcome=outcome if outcome in ('CLEAN_HOLD','CLEAN_ERROR') else 'CLEAN_ERROR'
    if rollback.get('status')!='PASS':outcome='CLEAN_ROLLBACK_HOLD'
    job.update(status='error',result='HOLD' if outcome!='CLEAN_ERROR' else 'ERROR',
        clean_status=outcome,clean_delivered=False,clean_reason=reason_code(reason),
        fbx_fidelity='PARTIAL',rollback=rollback,linked_images=0,meshes=0,
        vertices=0,uv_layers=0,uv=0,uv_coordinates=0,materials=0,images=0)
    job['error']='Требуется ручная проверка' if outcome=='CLEAN_ROLLBACK_HOLD' else 'Clean Maya Import не выполнен'
    return job


def preflight(doc, texture_root):
    import maya.cmds as cmds
    if cmds.currentUnit(query=True,linear=True)!='cm' or cmds.upAxis(query=True,axis=True)!='y':
        return 'CLEAN_UNITS_HOLD'
    topology=doc.get('clean_maya',{})
    if topology.get('status')!='PASS':
        return reason_code(next(iter(topology.get('warnings',[])),'TOPOLOGY_WELD_HOLD'))
    root=Path(texture_root).resolve()
    for item in doc.get('materials',[]):
        name=item.get('textures',{}).get('baseColor')
        file=(root/str(name)).resolve() if name else None
        image=next((i for i in doc.get('images',[]) if i.get('name')==name),None)
        if not file or not file.is_relative_to(root) or not file.is_file() or not image:
            return 'MATERIAL_HOLD'
        if hashlib.sha256(file.read_bytes()).hexdigest()!=image.get('sha256'):
            return 'MATERIAL_HOLD'
    return None


class ImportJournal:
    """Creation witness is NOT ownership. Only exact command returns or bounded
    Maya-native support associations may enter the deletion allowlist.
    MObjectHandles survive the UUID replacement performed during file import.
    """
    COMMAND_PHASES={'import','build_shader_create','build_sg_create','build_file_create',
        'build_place_create','build_transform_create','build_mesh_create','build_shader_link','build_assignment','delete'}
    def __init__(self, job_id, namespace):
        import maya.cmds as cmds
        import maya.api.OpenMaya as om
        self.job_id=job_id;self.namespace=namespace;self.phase='preflight'
        self.before=all_uuids();self.matrices=matrix_guard()
        self.modified_before=bool(cmds.file(query=True,modified=True))
        self.namespace_owned=not cmds.namespace(exists=':'+namespace)
        self.defaults={_uuid(n) for n in cmds.ls(defaultNodes=True,long=True) or []}
        # Maya's lightLinker is not necessarily in ls(defaultNodes=True).
        # Pin only the pre-existing canonical registration hubs and types.
        hubs={'defaultShaderList1':'defaultShaderList','defaultTextureList1':'defaultTextureList',
            'defaultRenderUtilityList1':'defaultRenderUtilityList','renderPartition':'partition',
            'lightLinker1':'lightLinker','initialShadingGroup':'shadingEngine',
            'defaultColorMgtGlobals':'colorManagementGlobals'}
        self.registration_hubs={_uuid(':'+name) for name,kind in hubs.items()
            if cmds.objExists(':'+name) and cmds.nodeType(':'+name)==kind}
        self.events=[];self.owned={};self.deleted=set();self.blocks=[];self.uncertain=set()
        self.callback=om.MDGMessage.addNodeAddedCallback(self._added,'dependNode')

    def _added(self, obj, _data):
        import maya.api.OpenMaya as om
        self.events.append((om.MObjectHandle(obj),self.phase))

    def call(self, phase, function, *args, **kwargs):
        previous=self.phase;self.phase=phase
        try:return function(*args,**kwargs)
        finally:self.phase=previous

    def witnessed(self):
        import maya.api.OpenMaya as om
        result={}
        for handle,phase in self.events:
            if handle.isValid() and handle.isAlive():
                try:result[om.MFnDependencyNode(handle.object()).uuid().asString()]=phase
                except RuntimeError:pass
        return result

    def claim(self, node, proof, scoped=True):
        uid=_uuid(node)
        if uid in self.before or uid not in self.witnessed():
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: NOT_NEW_COMMAND_RETURN')
        if scoped and not node.rsplit('|',1)[-1].lstrip(':').startswith(self.namespace+':'):
            self.uncertain.add(uid)
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: FOREIGN_NAMESPACE')
        self.owned[uid]=proof
        return uid

    def namespace_nodes(self):
        import maya.cmds as cmds
        if not self.namespace_owned or not cmds.namespace(exists=':'+self.namespace):return set()
        return {_uuid(n) for n in cmds.namespaceInfo(':'+self.namespace,
            listOnlyDependencyNodes=True,recurse=True) or []}

    def adopt_native(self):
        import maya.cmds as cmds
        # Only newly witnessed support created by the bounded import/build
        # phase, with exclusively verified job-owned connections. Never a
        # whole-scene difference, never ownership from a name alone.
        pending={uid for uid,phase in self.witnessed().items() if phase in ('import','build_sg_create','build_shader_link','build_assignment','legacy')
            and uid not in self.owned and uid not in self.before and _node(uid)
            and cmds.nodeType(_node(uid)) in ('materialInfo','groupId')}
        for uid in pending:
            connected={_uuid(n) for n in cmds.listConnections(_node(uid)) or []}
            if connected.intersection(self.owned) and connected.issubset(set(self.owned)|pending):
                self.owned[uid]='native_shading_association'

    def _registration(self, node, plug, other, other_plug):
        import maya.cmds as cmds
        if _uuid(other) not in self.registration_hubs:return False
        name=other.rsplit('|',1)[-1].lstrip(':');attr=other_plug.split('.',1)[-1]
        own=plug.split('.',1)[-1]
        allowed={'defaultShaderList1':('shaders[',),'defaultTextureList1':('textures[',),
            'defaultRenderUtilityList1':('utilities[',),'renderPartition':('sets[',),
            'lightLinker1':('link[','shadowLink[')}
        cm={'colorManagementEnabled':'cmEnabled','colorManagementConfigFileEnabled':'configFileEnabled',
            'colorManagementConfigFilePath':'configFilePath','workingSpace':'workingSpaceName'}
        if name=='defaultColorMgtGlobals' and cmds.nodeType(node)=='file':
            return cm.get(own)==attr and cmds.isConnected(other_plug,plug)
        if name in allowed and attr.startswith(allowed[name]):
            return own=='message' or (cmds.nodeType(node)=='shadingEngine' and own=='partition')
        return name=='initialShadingGroup' and attr.startswith('dagSetMembers[') and own.startswith('instObjGroups')

    def verify_delete(self, targets):
        import maya.cmds as cmds
        if not set(targets).issubset(self.owned) or set(targets).intersection(self.before):
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: DELETE_ALLOWLIST')
        for uid in targets:
            node=_node(uid)
            if not node:continue
            if cmds.referenceQuery(node,isNodeReferenced=True) or cmds.lockNode(node,query=True,lock=True)[0]:
                raise RuntimeError('CLEAN_OWNERSHIP_HOLD: LOCKED_OR_REFERENCED')
            if cmds.objectType(node,isAType='dagNode'):
                children=cmds.listRelatives(node,allDescendents=True,fullPath=True) or []
                if any(_uuid(n) not in targets for n in children):
                    raise RuntimeError('CLEAN_OWNERSHIP_HOLD: FOREIGN_DAG_CHILD')
            pairs=cmds.listConnections(node,connections=True,plugs=True,source=True,destination=True) or []
            for plug,other_plug in zip(pairs[::2],pairs[1::2]):
                other=other_plug.split('.',1)[0]
                if _uuid(other) in targets or self._registration(node,plug,other,other_plug):continue
                # Do not generally exempt incoming connections: deleting a
                # shape can also remove upstream construction history. Only
                # the pinned native registration/input roles above are safe.
                self.blocks.append({'owned_uuid':uid,'outside_uuid':_uuid(other),
                    'outside_type':cmds.nodeType(other),'owned_attribute':plug.split('.',1)[-1],
                    'outside_attribute':other_plug.split('.',1)[-1]})
                raise RuntimeError('CLEAN_OWNERSHIP_HOLD: EXTERNAL_DEPENDENCY')

    def delete_exact(self, targets, stage):
        import maya.cmds as cmds
        targets=set(targets);self.verify_delete(targets)
        # Delete DG first, then deepest DAG nodes. No implicit foreign child
        # removal: verify the remaining allowlist again before every command.
        ordered=sorted(targets,key=lambda uid:(_node(uid) or '').count('|'),reverse=True)
        for index,uid in enumerate(ordered):
            node=_node(uid)
            if not node:continue
            self.verify_delete({u for u in targets if _node(u)})
            self.call('delete',cmds.delete,node);self.deleted.add(uid)
            checkpoint(stage+'_delete',self)
        if any(_node(uid) for uid in targets):
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: DELETE_INCOMPLETE')

    def check_unknown(self):
        unknown=(self.namespace_nodes()-set(self.owned))|{u for u in self.uncertain if _node(u)}|self.unattributed_commands()
        if unknown:raise RuntimeError('CLEAN_OWNERSHIP_HOLD: UNATTRIBUTED_NAMESPACE_NODES')

    def unattributed_commands(self):
        return {u for u,phase in self.witnessed().items() if phase in self.COMMAND_PHASES
                and u not in self.owned and u not in self.before and _node(u)}

    def remove_empty_namespace(self):
        import maya.cmds as cmds
        if self.namespace_owned and cmds.namespace(exists=':'+self.namespace):
            if self.namespace_nodes():raise RuntimeError('CLEAN_OWNERSHIP_HOLD: NAMESPACE_NOT_EMPTY')
            cmds.namespace(removeNamespace=':'+self.namespace)

    def preserved(self):
        after=matrix_guard()
        return self.before.issubset(all_uuids()) and all(after.get(u)==m for u,m in self.matrices.items())

    def rollback(self):
        import maya.cmds as cmds
        self.phase='rollback'
        reason='CLEAN_ROLLBACK_OK'
        try:
            self.adopt_native();self.check_unknown()
            self.delete_exact(set(self.owned),'rollback')
            self.remove_empty_namespace()
            if not self.preserved():raise RuntimeError('CLEAN_SCENE_PRESERVATION_HOLD')
            status='PASS'
        except Exception as exc:
            # Quarantine in place, no retry, no rename/reparent of uncertain
            # nodes. Surviving UUIDs and namespace make manual review explicit.
            status='HOLD'
            detail=str(exc).split(':',1)[-1].strip()
            allowed={'DELETE_ALLOWLIST','LOCKED_OR_REFERENCED','FOREIGN_DAG_CHILD',
                'EXTERNAL_DEPENDENCY','DELETE_INCOMPLETE','UNATTRIBUTED_NAMESPACE_NODES','NAMESPACE_NOT_EMPTY'}
            reason='CLEAN_ROLLBACK_'+(detail if detail in allowed else 'DELETE_OR_VERIFY_EXCEPTION')
        return {'status':status,'reason':reason,'remaining_owned_uuids':sorted(u for u in self.owned if _node(u)),
            'unattributed_namespace_count':len(self.namespace_nodes()-set(self.owned)),
            'uncertain_return_count':sum(bool(_node(u)) for u in self.uncertain),
            'unattributed_command_count':len(self.unattributed_commands()),
            'quarantine_mode':'in_place_no_further_mutation' if status=='HOLD' else None,
            'namespace':self.namespace,'old_uuid_matrix_preserved':self.preserved(),
            'scene_modified_before':self.modified_before,'scene_modified_after':bool(cmds.file(query=True,modified=True)),
            'modified_flag_policy':'record_only_never_reset'}

    def summary(self):
        return {'job_id':self.job_id,'namespace':self.namespace,'owned':dict(self.owned),
            'deleted_uuids':sorted(self.deleted),'outside_dependencies':self.blocks}

    def close(self):
        import maya.api.OpenMaya as om
        if self.callback is not None:
            om.MMessage.removeCallback(self.callback);self.callback=None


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


def snapshot_scene(journal=None):
    """Raw transaction guard: old geometry, assignments, shader/file/camera
    values, transforms and connections. Registration hubs legitimately gain
    new owned shaders; their append-only bookkeeping is journal-validated.
    Returns private observations; receipts contain only the equality result.
    """
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    result = {}
    hubs = {'defaultShaderList1','defaultTextureList1','defaultRenderUtilityList1',
            'renderPartition','lightLinker1','defaultColorMgtGlobals','defaultLightSet'}
    def new_light_slot(plug):
        match = re.fullmatch(r'lightLinker1\.(link|shadowLink)\[(\d+)\]\.(?:light|shadowLight)',plug)
        if not journal or not match:return False
        attribute='object' if match[1]=='link' else 'shadowObject'
        linked=cmds.listConnections('lightLinker1.'+match[1]+'['+match[2]+'].'+attribute,
                                    source=True,destination=False) or []
        return len(linked)==1 and _uuid(linked[0]) in journal.owned and cmds.nodeType(linked[0])=='shadingEngine'
    for node in cmds.ls(long=True) or []:
        kind = cmds.nodeType(node)
        item = {'name':node,'type':kind}
        if kind == 'transform':
            item.update(local=cmds.xform(node,q=True,objectSpace=True,matrix=True),
                        world=cmds.xform(node,q=True,worldSpace=True,matrix=True),
                        parent=cmds.listRelatives(node,parent=True,fullPath=True) or [])
        if kind == 'mesh':
            item['mesh'] = mesh_snapshot(node)
            sets, ids = _fn(node).getConnectedShaders(0)
            item['assignments'] = [om.MFnDependencyNode(sets[i]).uuid().asString() if i >= 0 else None for i in ids]
        if kind == 'shadingEngine':
            item['members'] = sorted(cmds.sets(node,q=True) or [])
        pairs=cmds.listConnections(node,connections=True,plugs=True) or []
        connections=[]
        for plug,other_plug in zip(pairs[::2],pairs[1::2]):
            other=other_plug.split('.',1)[0]
            if journal and node.lstrip(':') in hubs:
                if _uuid(other) in journal.owned and journal._registration(other,other_plug,node,plug):continue
                if node.lstrip(':')=='defaultLightSet' and plug=='defaultLightSet.message' and new_light_slot(other_plug):continue
                if node.lstrip(':')=='lightLinker1' and other_plug=='defaultLightSet.message' and new_light_slot(plug):continue
            connections.append((plug,other_plug))
        item['connections']=sorted(connections)
        if kind in ('standardSurface','phong','lambert','file','place2dTexture','camera'):
            values = {}
            for attr in cmds.listAttr(node,scalar=True,read=True,write=True) or []:
                try:
                    value = cmds.getAttr(node+'.'+attr)
                    json.dumps(value,allow_nan=False)
                    values[attr] = value
                except (RuntimeError,TypeError,ValueError):
                    continue
            item['values'] = values
        result[_uuid(node)] = item
    return result


def verify_unchanged(before,journal=None):
    after = snapshot_scene(journal)
    return all(after.get(uid) == item for uid,item in before.items())


def _raw_normal_roundoff_match(expected, actual, epsilon=1e-6):
    """Bounded numeric comparison after the existing geometry/UV/material key.

    No data is repaired. Only cyclic triangle rotations are considered. Normal
    vectors must remain finite/unit and within epsilon Euclidean distance.
    Duplicate triangles use bounded bipartite matching, never greedy removal.
    """
    from collections import defaultdict
    if epsilon!=1e-6 or len(expected)!=len(actual) or len(expected)>2_000_000:
        return False
    def grouped(triangles):
        groups=defaultdict(list)
        for tri in triangles:
            corners=tri['corners'];material=tri['material']
            if len(corners)!=3 or (material is not None and not isinstance(material,str)):
                raise ValueError('invalid triangle')
            geometry=[];normals=[]
            for c in corners:
                if (len(c['p'])!=3 or len(c['n'])!=3 or
                    (c['uv'] is not None and len(c['uv'])!=2) or
                    any(type(v) not in (int,float) or not math.isfinite(v)
                        for v in [*c['p'],*c['n'],*(c['uv'] or [])]) or
                    any(abs(v)>1.001 for v in c['n']) or
                    abs(sum(v*v for v in c['n'])-1)>1e-5):
                    raise ValueError('invalid corner')
                geometry.append(tuple(round(float(v),3) for v in c['p'])+
                                (tuple(round(float(v),5) for v in c['uv']) if c['uv'] is not None else ()))
                normals.append(tuple(c['n']))
            geometry=tuple(geometry);normal=tuple(normals)
            rotations=[geometry[i:]+geometry[:i] for i in range(3)];key=min(rotations)
            groups[(material,key)].append(tuple(normal[i:]+normal[:i] for i in range(3) if rotations[i]==key))
        return groups
    try:
        left,right=grouped(expected),grouped(actual)
        if left.keys()!=right.keys():return False
        comparisons=0
        for key,rows in left.items():
            candidates=right[key];size=len(rows)
            if size!=len(candidates) or size>64:return False
            adjacency=[]
            for rotations in rows:
                edges=[]
                for j,other in enumerate(candidates):
                    comparisons+=1
                    if comparisons>max(200_000,2*len(expected)):return False
                    if any(all(sum((x-y)**2 for x,y in zip(a,b))<=epsilon*epsilon
                               for a,b in zip(first,second)) for first in rotations for second in other):
                        edges.append(j)
                if not edges:return False
                adjacency.append(edges)
            matched={}
            def augment(i,seen):
                for j in adjacency[i]:
                    if j in seen:continue
                    seen.add(j)
                    if j not in matched or augment(matched[j],seen):matched[j]=i;return True
                return False
            if not all(augment(i,set()) for i in range(size)):return False
        return True
    except (KeyError,TypeError,ValueError,OverflowError):
        return False


def raw_geometry_proof(meshes, report, material_aliases):
    """Compare per-part world triangle/corner tuples after the real Maya FBX
    import. A conservative numeric mismatch is HOLD, never a guessed repair.
    UV/normal absence is explicit and never asserted as source fidelity.
    """
    from collections import Counter
    import maya.api.OpenMaya as om
    use_normals = report.get('source_has_normals') is True
    def signature(corners, material):
        values=tuple(tuple(round(float(x),3) for x in c['p']) +
            (tuple(round(float(x),4) for x in c['n']) if use_normals else ()) +
            (tuple(round(float(x),5) for x in c['uv']) if c['uv'] is not None else ())
            for c in corners)
        # Allow only cyclic starting-corner changes, never reversed winding.
        return (material,min(values[i:]+values[:i] for i in range(len(values))))
    expected = []
    for mesh in report['meshes']:
        faces = Counter(signature(t['corners'],t['material']) for t in mesh['triangles'])
        expected.append((mesh['vertices'],faces,mesh['triangles']))
    remaining = list(expected)
    roundoff_used=False
    for node in meshes:
        fn = _fn(node)
        counts, indices = fn.getVertices()
        if any(n != 3 for n in counts):
            raise RuntimeError('RAW_GEOMETRY_HOLD')
        points = fn.getPoints(om.MSpace.kWorld)
        sets, assigned = fn.getConnectedShaders(0)
        materials = []
        import maya.cmds as cmds
        for sg in sets:
            shader = cmds.listConnections(om.MFnDependencyNode(sg).name()+'.surfaceShader',source=True,destination=False) or []
            materials.append(material_aliases.get(shader[0]) if len(shader)==1 else None)
        uvs = fn.getUVSetNames()
        use_uv = report.get('source_has_uv0') is True
        if use_uv and not uvs:
            raise RuntimeError('RAW_UV_HOLD')
        actual = Counter();actual_triangles=[]
        for face in range(fn.numPolygons):
            corners = []
            for local, vertex in enumerate(fn.getPolygonVertices(face)):
                corners.append({'p':list(points[vertex])[:3],
                    'n':list(fn.getFaceVertexNormal(face,vertex,om.MSpace.kWorld)),
                    'uv':list(fn.getPolygonUV(face,local,uvs[0])) if use_uv else None})
            material = materials[assigned[face]] if assigned[face] >= 0 else None
            actual[signature(corners,material)] += 1
            actual_triangles.append({'corners':corners,'material':material})
        match = next((i for i,(vertices,faces,_) in enumerate(remaining) if vertices == fn.numVertices and faces == actual),None)
        if match is None and use_normals:
            match=next((i for i,(vertices,_,triangles) in enumerate(remaining)
                        if vertices==fn.numVertices and _raw_normal_roundoff_match(triangles,actual_triangles)),None)
            if match is not None:roundoff_used=True
        if match is None:
            raise RuntimeError('RAW_GEOMETRY_UV_NORMAL_MATERIAL_HOLD')
        remaining.pop(match)
    if remaining:
        raise RuntimeError('RAW_PARTS_HOLD')
    return {'parts_preserved':True,'world_corner_positions_preserved':True,
        'normal_comparison':'BOUNDED_VECTOR_ROUNDOFF' if roundoff_used else 'LEGACY_ROUNDED_SIGNATURE',
        'normal_roundoff_epsilon':1e-6 if roundoff_used else None,
        'normals_preserved':True if use_normals else 'SOURCE_NORMALS_ABSENT_NOT_PROVEN',
        'uv_preserved':True if report.get('source_has_uv0') else 'SOURCE_UV0_ABSENT',
        'material_assignments_preserved':True,'no_weld_no_world_normalization':True,
        'triangle_winding_preserved':True,
        'source_placement':report.get('source_placement',[]),
        'numeric_comparison':'positions 0.001cm; normals 0.0001; UV 0.00001 rounded tuples'}


def _editable_position_match(expected, actual, epsilon=1e-4):
    if epsilon!=1e-4:return False
    return _bounded_position_match(expected,actual,epsilon)


def _float32_position_bound(expected):
    """Four float32 coordinate ULPs, with the existing 0.0001cm floor.
    Derived only from source coordinates; never supplied by web/job metadata.
    FBX vertex/matrix roundoff at large coordinates is not a topology change.
    """
    maximum=1.0
    try:
        if not expected or len(expected)>2_000_000:return None
        for triangle in expected:
            if len(triangle)!=3:return None
            for point in triangle:
                if len(point)!=3:return None
                for value in point:
                    if type(value) not in (int,float) or not math.isfinite(value) or abs(value)>3.4028234663852886e38:return None
                    maximum=max(maximum,abs(value))
        _fraction,exponent=math.frexp(maximum)
        return max(1e-4,4*math.ldexp(1.0,exponent-24))
    except (TypeError,ValueError,OverflowError):return None


def _editable_float32_position_match(expected, actual):
    bound=_float32_position_bound(expected)
    return bound is not None and _bounded_position_match(expected,actual,bound)


def _bounded_position_match(expected, actual, epsilon):
    """Fixed centimetre bound, cyclic winding, complete one-to-one matching.
    Spatial buckets are candidates only; final distances never use rounding.
    """
    from itertools import product
    from collections import defaultdict,deque
    if not expected or len(expected)!=len(actual) or len(expected)>2_000_000:
        return False
    def valid(rows):
        return all(len(t)==3 and all(len(p)==3 and all(type(v) in (int,float) and math.isfinite(v) for v in p) for p in t) for t in rows)
    if not valid(expected) or not valid(actual):return False
    def cell(p):return tuple(math.floor(v/epsilon) for v in p)
    cells=defaultdict(list)
    for i,t in enumerate(expected):cells[cell(t[0])].append(i)
    work=0;budget=max(200_000,128*len(expected));graph=[]
    for triangle in actual:
        matches=set()
        for shift in range(3):
            t=triangle[shift:]+triangle[:shift];key=cell(t[0])
            for delta in product((-1,0,1),repeat=3):
                for i in cells.get(tuple(v+d for v,d in zip(key,delta)),()):
                    work+=1
                    if work>budget:return False
                    if all(sum((x-y)**2 for x,y in zip(a,b))<=epsilon**2 for a,b in zip(expected[i],t)):
                        matches.add(i)
        if not matches:return False
        graph.append(matches)
    # Iterative augmenting paths avoid recursion limits for large real meshes.
    assigned={};row_to_col={}
    for start in range(len(graph)):
        pending=deque([start]);seen_rows={start};seen_cols=set();parents={};free=None
        while pending and free is None:
            row=pending.popleft()
            for col in graph[row]-seen_cols:
                work+=1
                if work>budget:return False
                seen_cols.add(col);parents[col]=row
                if col not in assigned:free=col;break
                following=assigned[col]
                if following not in seen_rows:seen_rows.add(following);pending.append(following)
        if free is None:return False
        while True:
            row=parents[free]
            previous=row_to_col.get(row)
            assigned[free]=row;row_to_col[row]=free
            if row==start:break
            free=previous
    return True


def editable_geometry_proof(meshes, report, material_aliases):
    """Editing-first Raw: attribute/vertex-splitting quality is advisory.

    Still require the complete same set of world-space oriented triangles.
    Source/texture bytes, ownership and old-scene checks remain at the caller.
    """
    try:
        result=raw_geometry_proof(meshes,report,material_aliases)
        result['warnings']=[]
        return result
    except RuntimeError as error:
        code=str(error)
        if code not in {'RAW_UV_HOLD','RAW_GEOMETRY_UV_NORMAL_MATERIAL_HOLD'}:
            raise
    from collections import Counter
    import maya.api.OpenMaya as om
    def signature(points):
        if len(points)!=3 or any(len(p)!=3 or any(not math.isfinite(float(x)) for x in p) for p in points):
            raise RuntimeError('RAW_GEOMETRY_HOLD')
        values=tuple(tuple(round(float(x),3) for x in p) for p in points)
        return min(values[i:]+values[:i] for i in range(3))
    remaining=[[[c['p'] for c in t['corners']] for t in part['triangles']] for part in report['meshes']]
    float32_bounds=[]
    for node in meshes:
        fn=_fn(node);points=fn.getPoints(om.MSpace.kWorld)
        counts,_=fn.getVertices()
        if any(n!=3 for n in counts):raise RuntimeError('RAW_GEOMETRY_HOLD')
        triangles=[[list(points[v])[:3] for v in fn.getPolygonVertices(i)] for i in range(fn.numPolygons)]
        actual=Counter(signature(t) for t in triangles)
        match=next((i for i,expected in enumerate(remaining) if Counter(signature(t) for t in expected)==actual or _editable_position_match(expected,triangles)),None)
        if match is None:
            match=next((i for i,expected in enumerate(remaining) if _editable_float32_position_match(expected,triangles)),None)
            if match is not None:float32_bounds.append(_float32_position_bound(remaining[match]))
        if match is None:raise RuntimeError('RAW_GEOMETRY_HOLD')
        remaining.pop(match)
    if remaining:raise RuntimeError('RAW_PARTS_HOLD')
    return {'parts_preserved':True,'world_corner_positions_preserved':True,
        'triangle_winding_preserved':True,'normals_preserved':'NOT_VERIFIED',
        'uv_preserved':'NOT_VERIFIED','material_assignments_preserved':'NOT_VERIFIED',
        'no_weld_no_world_normalization':True,'normal_comparison':'EDITABLE_ATTRIBUTE_WARNINGS',
        'numeric_comparison':'complete oriented triangle multiset; legacy rounding, 0.0001cm floor, or four source-coordinate float32 ULPs',
        'position_comparison':'BOUNDED_FLOAT32_SCALE' if float32_bounds else 'LEGACY_OR_FIXED_BOUND',
        'position_tolerance_cm':max(float32_bounds) if float32_bounds else 1e-4,
        'warnings':['EDITABLE_ATTRIBUTES_PARTIAL: '+code+'; mesh retained for manual Maya editing']+
            (['RAW_FLOAT32_POSITION_PRECISION_PARTIAL: large source coordinates require a scale-derived FBX roundoff bound; placement was not normalized'] if float32_bounds else [])}


def all_uuids():
    import maya.cmds as cmds
    # Resolve individually: ls(uuid=True) on a changing DG may return names
    # for recently-created shading nodes in Maya 2026.
    return {_uuid(n) for n in cmds.ls(long=True) or []}


def split_point_only_uv_joins(state):
    """Split UV indices shared only at island corners; never merge or move UVs.

    FBX can reuse the same UV index on disconnected edge-based islands when a
    geometric vertex and UV coordinate coincide. Maya treats that point-only
    contact as one shell. Keep each existing edge connection and duplicate only
    the shared index across disconnected face components.
    """
    result={}
    for name,uv in state['uvs'].items():
        if uv['counts']!=state['counts'] or len(uv['ids'])!=sum(state['counts']):
            result[name]=uv  # Preserve incomplete/auxiliary sets without guessing.
            continue
        if len(uv['u'])!=len(uv['v']) or any(type(i) is not int or i<0 or i>=len(uv['u']) for i in uv['ids']):
            raise RuntimeError('CLEAN_VERIFY_HOLD: UV_INDICES')
        parent=list(range(len(state['faces'])))
        def find(i):
            while parent[i]!=i:
                parent[i]=parent[parent[i]];i=parent[i]
            return i
        edges={};at=0
        for face_id,face in enumerate(state['faces']):
            ids=uv['ids'][at:at+len(face)];at+=len(face)
            for j,a in enumerate(face):
                b=face[(j+1)%len(face)];u,v=ids[j],ids[(j+1)%len(face)]
                key=(a,b) if a<b else (b,a)
                ends=(u,v) if a<b else (v,u)
                edges.setdefault(key,[]).append((face_id,ends))
        for sides in edges.values():
            if len(sides)==2 and sides[0][1]==sides[1][1]:
                parent[find(sides[0][0])]=find(sides[1][0])
        u=list(uv['u']);v=list(uv['v']);new_ids=[];owners={};copies={};at=0
        for face_id,count in enumerate(state['counts']):
            component=find(face_id)
            for old_id in uv['ids'][at:at+count]:
                owner=owners.setdefault(old_id,component)
                if owner==component:
                    new_id=old_id
                else:
                    key=(old_id,component)
                    if key not in copies:
                        copies[key]=len(u);u.append(uv['u'][old_id]);v.append(uv['v'][old_id])
                    new_id=copies[key]
                new_ids.append(new_id)
            at+=count
        fixed={**uv,'u':u,'v':v,'ids':new_ids}
        if any((uv['u'][a],uv['v'][a])!=(u[b],v[b]) for a,b in zip(uv['ids'],new_ids)):
            raise RuntimeError('CLEAN_VERIFY_HOLD: UV_CORNER_COORDINATES')
        result[name]=fixed
    return result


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


def _corner_normals_match(expected, measured):
    if len(expected)!=len(measured):
        return False
    try:
        return all(len(x)==len(y)==3 and all(math.isfinite(v) for v in [*x,*y]) and
                   sum(a*b for a,b in zip(x,y))>.9999 for x,y in zip(expected,measured))
    except (TypeError,ValueError):
        return False


def _partial_unwelded_normal_restore(fn, om, state, measured, topology, capture_count):
    """One explicit corner-normal assignment, only for proved partial inputs.

    This may harden face boundaries. It does not promise preservation of shared
    normal IDs or edge smoothing; the caller must re-read all corner guards.
    Mixed welded/unwelded assets stay conservative because FBX part association
    alone is not sufficient to select a relaxed normal-sharing policy per part.
    """
    if _corner_normals_match(state['normals'],measured['normals']):
        return False
    reports=topology.get('meshes',[])
    if (topology.get('status')!='PASS' or topology.get('topology_status')!='PARTIAL' or
        type(capture_count) is not int or capture_count<1 or len(reports)!=capture_count or
        any(r.get('status')!='PASS' or r.get('topology_status')!='PARTIAL' or
            r.get('weld_status')!='HOLD' or r.get('preserved_without_weld') is not True or
            r.get('merges')!=0 for r in reports)):
        return False
    counts=state['counts'];indices=state['indices'];faces=state['faces'];normals=state['normals']
    if (counts!=[3]*len(faces) or not faces or indices!=[v for face in faces for v in face] or
        any(len(face)!=3 or len(set(face))!=3 for face in faces) or
        any(type(v) is not int or v<0 or v>=len(state['points']) for v in indices) or
        len(normals)!=len(indices)):
        return False
    try:
        if any(len(n)!=3 or not all(math.isfinite(v) for v in n) or
               not .9999<sum(v*v for v in n)<1.0001 for n in normals):
            return False
    except (TypeError,ValueError):
        return False
    face_ids=[i for i,count in enumerate(counts) for _ in range(count)]
    fn.setFaceVertexNormals([om.MVector(*normal) for normal in normals],
                            face_ids,indices,om.MSpace.kObject)
    return True


def assemble(namespace, objects, owned, doc, asset_label, match_material, journal=None):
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
    if journal is None:
        return hold('CLEAN_OWNERSHIP_HOLD: JOURNAL_REQUIRED')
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
    build_baseline=set(journal.owned)
    def remember(node,target,scoped=True):
        uid=_uuid(node)
        if uid not in journal.owned:journal.claim(node,'explicit_build_return',scoped=scoped)
        created[uid]=node;targets[uid]=target;return uid
    def create(kind,name,**kwargs):
        node=journal.call('build_transform_create',cmds.createNode,kind,name=':'+namespace+':'+name,**kwargs)
        return remember(node,name)
    root_uid=None
    if len(captures)>1:
        root_uid=create('transform',prefix+'_GRP')
    for index,old in enumerate(sorted(used),1):
        label=prefix if len(used)==1 else prefix+'_'+str(index).zfill(2)
        shader=journal.call('build_shader_create',cmds.shadingNode,'standardSurface',asShader=True,name=':'+namespace+':'+label+'_MAT')
        suid=remember(shader,label+'_MAT')
        checkpoint('after_shader',journal)
        sg=journal.call('build_sg_create',cmds.sets,renderable=True,noSurfaceShader=True,empty=True,name=':'+namespace+':'+label+'_SG')
        sguid=remember(sg,label+'_SG')
        checkpoint('after_sg',journal)
        journal.call('build_shader_link',cmds.connectAttr,shader+'.outColor',sg+'.surfaceShader')
        node=journal.call('build_file_create',cmds.shadingNode,'file',asTexture=True,name=':'+namespace+':'+label+'_BaseColor_FILE')
        fuid=remember(node,label+'_BaseColor_FILE')
        checkpoint('after_file',journal)
        place=journal.call('build_place_create',cmds.shadingNode,'place2dTexture',asUtility=True,name=':'+namespace+':'+label+'_BaseColor_UV')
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
    part_labels=set();normal_policies={}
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
        fn=om.MFnMesh();shape=journal.call('build_mesh_create',fn.create,normalized,state['counts'],state['indices'],parent=parent)
        shape_name=om.MFnDagNode(shape).fullPathName()
        shape_uid=remember(shape_name,label+'_GEOShape',scoped=False)
        cmds.rename(shape_name,':'+namespace+':'+label+'_GEOShape')
        target_uvs=split_point_only_uv_joins(state)
        if target_uvs and 'map1' not in target_uvs:
            fn.renameUVSet('map1',next(iter(target_uvs)))
        for name,uv in target_uvs.items():
            if name not in fn.getUVSetNames():
                fn.createUVSet(name)
            fn.setUVs(uv['u'],uv['v'],name);fn.assignUVs(uv['counts'],uv['ids'],name)
        if target_uvs:
            fn.setCurrentUVSetName(next(iter(target_uvs)))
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
                journal.phase='build_assignment'
                try:
                    cmds.sets(_node(shape_uid) if len(members)==len(face_materials) else members,
                              edit=True,forceElement=_node(sguid))
                finally:journal.phase='build'
        measured=mesh_snapshot(_node(shape_uid))
        if measured['uvs']!=target_uvs or measured['faces']!=state['faces']:
            raise RuntimeError('CLEAN_VERIFY_HOLD: UV_OR_TOPOLOGY')
        normal_policy='SHARED_SMOOTH_HARD_PARTITION'
        if _partial_unwelded_normal_restore(fn,om,state,measured,topology,len(captures)):
            normal_policy='EXPLICIT_FACE_VERTEX_PARTIAL_UNWELDED'
            measured=mesh_snapshot(_node(shape_uid))
            if measured['uvs']!=target_uvs or measured['faces']!=state['faces']:
                raise RuntimeError('CLEAN_VERIFY_HOLD: UV_OR_TOPOLOGY')
        if not _corner_normals_match(state['normals'],measured['normals']):
            raise RuntimeError('CLEAN_VERIFY_HOLD: NORMALS')
        if measured['colors']!=state['colors']:
            raise RuntimeError('CLEAN_VERIFY_HOLD: COLORS')
        normal_policies[shape_uid]=normal_policy
        new_meshes.append(shape_uid)
        if not root_uid:
            root_uid=transform
    # Maya creates native set/cache support while assigning shaders. These are
    # required graph members, not abandoned FBX intermediates; name them too.
    native_support=[]
    journal.adopt_native()
    extras=set(journal.owned)-build_baseline-set(created)
    for i,uid in enumerate(sorted(extras),1):
        node=_node(uid);kind=cmds.nodeType(node)
        connected=cmds.listConnections(node) or []
        connected_ids={_uuid(n) for n in connected}
        if kind not in ('materialInfo','groupId') or not connected_ids.intersection(created) or not connected_ids.issubset(set(created)|extras):
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: UNEXPECTED_NATIVE_NODE '+kind)
        target=prefix+('_MaterialInfo_' if kind=='materialInfo' else '_FaceAssignment_ID_')+str(i).zfill(2)
        remember(node,target);native_support.append(uid)
    # UUID-scoped cleanup. Pre-existing UUIDs are absent from this allowlist.
    journal.check_unknown()
    removed=[uid for uid in owned if _node(uid)]
    checkpoint('before_source_cleanup',journal)
    journal.delete_exact(owned,'source_cleanup')
    for uid,target in targets.items():
        node=_node(uid)
        if not node:
            raise RuntimeError('CLEAN_OWNERSHIP_HOLD: NEW_NODE_LOST')
        cmds.rename(node,':'+target)
        checkpoint('after_rename',journal)
        if _node(uid).rsplit('|',1)[-1].lstrip(':')!=target:
            raise RuntimeError('CLEAN_NAMING_HOLD: COLLISION')
    journal.remove_empty_namespace()
    root=_node(root_uid)
    mesh_rows=[]
    for uid in new_meshes:
        node=_node(uid);s=mesh_snapshot(node)
        mesh_rows.append({'name':node,**s['metrics'],'uv_sets':list(s['uvs']),
                         'hard_normal_vertices':s['hard_normal_vertices'],'color_sets':list(s['colors']),
                         'hard_edges':s['hard_edges'],
                         'normal_assignment_policy':normal_policies[uid],
                         'normal_sharing_preserved':False if normal_policies[uid]=='EXPLICIT_FACE_VERTEX_PARTIAL_UNWELDED' else 'EXISTING_PARTITION_POLICY',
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
        # Successful assembly is separate from optional seam-weld quality.
        'topology_status':topology.get('topology_status','PASS'),
        'topology_report':topology,
        'basecolor':'PASS','full_pbr':'PARTIAL','warnings':list(topology.get('warnings',[]))+['FULL_PBR_PARTIAL: only verified BaseColor; numeric/PBR factors not adapted']+
        (['NORMAL_SHARING_PARTIAL: explicit face-vertex normals restored; face boundaries may be hardened'] if 'EXPLICIT_FACE_VERTEX_PARTIAL_UNWELDED' in normal_policies.values() else [])+
        (['VERTEX_COLOR_SHADING_PARTIAL: colors preserved on mesh, not multiplied in shader'] if any(m['color_sets'] for m in mesh_rows) else [])}
