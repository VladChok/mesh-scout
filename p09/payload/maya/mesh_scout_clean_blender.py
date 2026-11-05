"""Opt-in working-mesh adaptation; called only in the isolated converter."""
import hashlib
import json
import os
from mesh_scout_clean_topology import seam_plan, metrics


def snapshot(mesh):
    return {'points':[list(v.co) for v in mesh.vertices],
        'faces':[list(p.vertices) for p in mesh.polygons],
        'uvs':{uv.name:[list(d.uv) for d in uv.data] for uv in mesh.uv_layers},
        'normals':[list(n.vector) for n in mesh.corner_normals],
        'materials':[p.material_index for p in mesh.polygons],
        'colors':{c.name:{'domain':c.domain,'values':[list(d.color) for d in c.data]}
                  for c in mesh.color_attributes if c.data_type in ('FLOAT_COLOR','BYTE_COLOR')}}


def apply(bpy):
    objects=sorted((o for o in bpy.data.objects if o.type=='MESH'),key=lambda o:o.name)
    if any(o.type=='ARMATURE' for o in bpy.data.objects) or any(
            o.constraints or o.animation_data or o.data.shape_keys for o in objects):
        return {'status':'HOLD','meshes':[],'warnings':['CLEAN_STATIC_ONLY_HOLD: RIG_ANIMATION_OR_CONSTRAINT']}
    plans=[]
    for obj in objects:
        state=snapshot(obj.data)
        mapping,report=seam_plan(state['points'],state['faces'])
        plans.append((obj,state,mapping,report))
    # All-object preflight prevents a half-repaired asset on ambiguity.
    if any(mapping is None for _,_,mapping,_ in plans):
        return {'status':'HOLD','meshes':[dict(report,source_object=obj.name) for obj,_,_,report in plans],
                'warnings':[r['reason'] for _,_,_,r in plans if r['status']=='HOLD']}
    # FORGE runs a private child process with this operator policy. Check every
    # object before the first working-mesh allocation or assignment.
    if os.environ.get('MESHSCOUT_FORGE_NO_WELD') == '1':
        for obj, state, mapping, report in plans:
            report['forge_weld_policy'] = 'IDENTITY_ONLY'
            if report['merges'] or mapping != list(range(len(state['points']))):
                return {'status':'HOLD','meshes':[dict(r,source_object=o.name) for o,_,_,r in plans],
                        'warnings':['TOPOLOGY_WELD_HOLD: FORGE_REQUIRES_IDENTITY']}
    reports=[]
    for obj,state,mapping,report in plans:
        if report['merges']:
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
            for name,color in state['colors'].items():
                layer=mesh.color_attributes.new(name=name,type='FLOAT_COLOR',domain='CORNER')
                values=color['values'] if color['domain']=='CORNER' else [color['values'][loop.vertex_index] for loop in old.loops]
                for dest,value in zip(layer.data,values):
                    dest.color=value
            obj.data=mesh
            if not old.users:
                bpy.data.meshes.remove(old)
        current=snapshot(obj.data)
        assert current['uvs']==state['uvs'] and current['materials']==state['materials'],'Corner data changed'
        # Blender may normalize custom normals by roundoff only.
        assert all(sum(a*b for a,b in zip(x,y))>.99999 for x,y in zip(current['normals'],state['normals']))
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
    return {'status':'PASS','meshes':reports,'warnings':[]}
