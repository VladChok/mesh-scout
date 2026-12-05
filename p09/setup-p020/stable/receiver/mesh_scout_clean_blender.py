"""Opt-in working-mesh adaptation; called only in the isolated converter."""
import hashlib
import json
import math
from mesh_scout_clean_topology import seam_plan, metrics, filter_zero_area_triangles, TopologyHold


_PRESERVE_SEAM_REASONS = frozenset({
    'ZERO_AREA_FACE', 'INVALID_OR_DEGENERATE_FACE', 'SOURCE_NONMANIFOLD_EDGE',
    'SOURCE_INCONSISTENT_WINDING', 'SOURCE_NONMANIFOLD_VERTEX',
    'AMBIGUOUS_POSITION_CLUSTER', 'ZERO_LENGTH_BOUNDARY', 'AMBIGUOUS_BOUNDARY_EDGE',
    'NON_OPPOSITE_BOUNDARY_EDGE', 'INEXACT_EDGE_PAIR',
    'OPEN_BOUNDARY_WITH_SEAM_CANDIDATES', 'RESULT_NOT_CLOSED_VERTEX_MANIFOLD',
})


def _corner_colors(state):
    return {name:(color['values'] if color['domain']=='CORNER' else
                  [color['values'][v] for face in state['faces'] for v in face])
            for name,color in state['colors'].items()}


def _filtered_state(state, plan):
    """Align retained loops/face assignments; never mutate the source snapshot."""
    corners=sum(map(len,state['faces'])); vertices=len(state['points'])
    if len(state['normals'])!=corners or len(state['materials'])!=len(state['faces']):
        raise TopologyHold('CORNER_ATTRIBUTE_COUNT_MISMATCH')
    if any(len(values)!=corners for values in state['uvs'].values()):
        raise TopologyHold('UV_ATTRIBUTE_COUNT_MISMATCH')
    for color in state['colors'].values():
        if color['domain'] not in ('POINT','CORNER') or len(color['values'])!=(vertices if color['domain']=='POINT' else corners):
            raise TopologyHold('COLOR_ATTRIBUTE_COUNT_MISMATCH')
    for values,width in [(state['normals'],3),*[(v,2) for v in state['uvs'].values()],
                         *[(c['values'],4) for c in state['colors'].values()]]:
        if any(len(value)!=width or not all(math.isfinite(x) for x in value) for value in values):
            raise TopologyHold('NONFINITE_OR_INVALID_CORNER_ATTRIBUTE')
    if any(type(slot) is not int or slot<0 for slot in state['materials']):
        raise TopologyHold('INVALID_FACE_MATERIAL_INDEX')
    kept=plan['kept_corner_indices']; faces=plan['kept_face_indices']
    return {'points':state['points'],'faces':plan['faces'],
            'uvs':{name:[values[i] for i in kept] for name,values in state['uvs'].items()},
            'normals':[state['normals'][i] for i in kept],
            'materials':[state['materials'][i] for i in faces],
            'colors':{name:{'domain':color['domain'],'values':color['values'] if color['domain']=='POINT' else [color['values'][i] for i in kept]}
                      for name,color in state['colors'].items()}}


def plan_working_state(state):
    """Safe conversion may be PARTIAL; a refused seam is never called welded."""
    plan,filtered=filter_zero_area_triangles(state['points'],state['faces'])
    if plan is None:
        return None,None,dict(filtered,degenerate_filter=filtered),[filtered['reason']]
    try:
        retained=_filtered_state(state,plan)
    except (TopologyHold,KeyError,TypeError,IndexError) as error:
        reason=str(error) if isinstance(error,TopologyHold) else 'INVALID_CORNER_ATTRIBUTE_DATA'
        return None,None,{'status':'HOLD','reason':'CLEAN_ATTRIBUTE_FILTER_HOLD: '+reason,'degenerate_filter':filtered},['CLEAN_ATTRIBUTE_FILTER_HOLD: '+reason]
    mapping,report=seam_plan(retained['points'],retained['faces'])
    warnings=[];removed=filtered['removed_zero_area_triangles']
    if removed:
        warnings.append('ZERO_AREA_TRIANGLES_REMOVED: '+str(removed))
    report.update(degenerate_filter=filtered,weld_status=report['status'],
                  topology_status='PARTIAL' if removed else report['status'],preserved_without_weld=False)
    if mapping is None:
        reason=report.get('reason','')
        semantic=reason.removeprefix('TOPOLOGY_WELD_HOLD: ')
        # Finite/index validation and exact-zero removal succeeded above. A
        # semantic seam refusal may preserve *triangles* with identity mapping.
        # Never reuse a partially guessed weld, nor broaden invalid-data HOLD.
        if semantic not in _PRESERVE_SEAM_REASONS or not all(len(f)==3 for f in retained['faces']):
            return retained,None,report,warnings+[reason]
        mapping=list(range(len(retained['points'])))
        report.update(status='PASS',topology_status='PARTIAL',weld_status='HOLD',
                      weld_reason=reason,preserved_without_weld=True,merges=0,
                      adaptation='EXACT_ZERO_FILTER_PRESERVE_UNWELDED')
        warnings.append('TOPOLOGY_PRESERVED_UNWELDED: '+reason)
    return retained,mapping,report,warnings


def snapshot(mesh):
    return {'points':[list(v.co) for v in mesh.vertices],
        'faces':[list(p.vertices) for p in mesh.polygons],
        'uvs':{uv.name:[list(d.uv) for d in uv.data] for uv in mesh.uv_layers},
        'normals':[list(n.vector) for n in mesh.corner_normals],
        'materials':[p.material_index for p in mesh.polygons],
        'colors':{c.name:{'domain':c.domain,'values':[list(d.color) for d in c.data]}
                  for c in mesh.color_attributes if c.data_type in ('FLOAT_COLOR','BYTE_COLOR')}}


def matching_corner_normals(actual, expected):
    # Keep the existing angular threshold, including the corner-count check.
    return len(actual)==len(expected) and all(
        sum(a*b for a,b in zip(x,y))>.99999 for x,y in zip(actual,expected))


def apply(bpy):
    objects=sorted((o for o in bpy.data.objects if o.type=='MESH'),key=lambda o:o.name)
    if any(o.type=='ARMATURE' for o in bpy.data.objects) or any(
            o.constraints or o.animation_data or o.data.shape_keys for o in objects):
        return {'status':'HOLD','meshes':[],'warnings':['CLEAN_STATIC_ONLY_HOLD: RIG_ANIMATION_OR_CONSTRAINT']}
    plans=[]
    for obj in objects:
        state=snapshot(obj.data)
        retained,mapping,report,warnings=plan_working_state(state)
        plans.append((obj,retained,mapping,report,warnings))
    # All-object preflight prevents a half-repaired asset on ambiguity.
    if any(mapping is None for _,_,mapping,_,_ in plans):
        return {'status':'HOLD','meshes':[dict(report,source_object=obj.name) for obj,_,_,report,_ in plans],
                'warnings':[warning for _,_,_,_,warnings in plans for warning in warnings]}
    reports=[];all_warnings=[]
    for obj,state,mapping,report,warnings in plans:
        all_warnings.extend(warnings)
        removed=report['degenerate_filter']['removed_zero_area_triangles']
        if report['merges'] or removed:
            old=obj.data
            representatives=sorted(set(mapping)); index={v:i for i,v in enumerate(representatives)}
            faces=[[index[mapping[v]] for v in f] for f in state['faces']]
            mesh=bpy.data.meshes.new('MeshScoutWorking')
            mesh.from_pydata([state['points'][v] for v in representatives],[],faces)
            mesh.update()
            for name,uvs in state['uvs'].items():
                layer=mesh.uv_layers.new(name=name)
                for loop,uv in zip(layer.data,uvs):
                    loop.uv=uv
            for mat in old.materials:
                mesh.materials.append(mat)
            for polygon,slot in zip(mesh.polygons,state['materials']):
                polygon.material_index=slot; polygon.use_smooth=True
            mesh.normals_split_custom_set(state['normals'])
            for name,values in _corner_colors(state).items():
                layer=mesh.color_attributes.new(name=name,type='FLOAT_COLOR',domain='CORNER')
                for dest,value in zip(layer.data,values):
                    dest.color=value
            current=snapshot(mesh)
            if not matching_corner_normals(current['normals'],state['normals']) and not removed:
                bpy.data.meshes.remove(mesh)
                # The original mesh is still intact. Cancel this weld rather
                # than accepting drift or rejecting otherwise editable parts.
                reason='CLEAN_WELD_NORMALS_CHANGED'
                report.update(merges=0,topology_status='PARTIAL',weld_status='HOLD',
                              weld_reason=reason,preserved_without_weld=True,
                              adaptation='PRESERVE_SOURCE_CORNER_NORMALS')
                all_warnings.append('TOPOLOGY_PRESERVED_UNWELDED: '+reason)
            else:
                obj.data=mesh
                if not old.users:
                    bpy.data.meshes.remove(old)
        current=snapshot(obj.data)
        assert current['uvs']==state['uvs'] and current['materials']==state['materials'],'Corner data changed'
        assert _corner_colors(current)==_corner_colors(state),'Corner colors changed'
        if not matching_corner_normals(current['normals'],state['normals']):
            raise RuntimeError('Clean corner normal preservation failed')
        uv=next(iter(current['uvs'].values()),None)
        corners=[]; at=0
        for face in current['faces']:
            corners.append(uv[at:at+len(face)] if uv else []);at+=len(face)
        measured=metrics(current['points'],current['faces'],corners if uv else None)
        report.update(source_object=obj.name,after=measured,corner_uv_materials_preserved=True,
                      corner_normals_preserved=True,color_sets=list(current['colors']),
                      source_matrix=[list(row) for row in obj.matrix_world],
                      working_mesh_sha256=hashlib.sha256(json.dumps(current,sort_keys=True).encode()).hexdigest())
        reports.append(report)
    return {'status':'PASS','topology_status':'PARTIAL' if any(r['topology_status']=='PARTIAL' for r in reports) else 'PASS',
            'meshes':reports,'warnings':all_warnings}
