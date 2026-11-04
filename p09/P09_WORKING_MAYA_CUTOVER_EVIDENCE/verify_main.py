"""Independent actual Chrome->primary Maya receipt, native mesh and original GLB checks."""
import hashlib,json,struct,time
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parent
read=lambda p:json.loads(Path(p).read_text('utf-8'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
before=read(ROOT/'new/snapshot-main-baseline-b.json');delayed=read(ROOT/'new/snapshot-post-import-settled.json')
assert before['pid']==delayed['pid']==116340 and len(delayed['jobs'])==1
jid,receipt=next(iter(delayed['jobs'].items()))
terminal=read(ROOT/'new'/('job-'+jid+'.json'));after=delayed
assert all(terminal['scene'].get(k)==v for k,v in before['scene'].items()),'IMPORT_CHANGED_EXISTING_NODE'
for sample in (terminal,delayed):assert sample['modified'] is True and sample['named'] is False
navigation=read(ROOT/'private/owner-camera-navigation.json')
assert navigation['pid']==116340 and navigation['job_id']==jid and navigation['owner_confirmed_camera_navigation_after_import']
later_changed=[k for k,v in before['scene'].items() if delayed['scene'].get(k)!=v]
assert len(later_changed)==1 and before['scene'][later_changed[0]]['name']=='|persp'
assert all(delayed['scene'].get(k)==v for k,v in before['scene'].items() if k not in later_changed),'OLD_CHANGE_BEYOND_CONFIRMED_USER_CAMERA'
late_mesh_delta={}
for uid,value in terminal['scene'].items():
    if uid in before['scene']:continue
    measured=delayed['scene'][uid]
    if value['type']!='mesh':assert measured==value;continue
    assert {k:v for k,v in value.items() if k!='mesh'}=={k:v for k,v in measured.items() if k!='mesh'}
    for key,value_state in value['mesh'].items():
        actual_state=measured['mesh'][key]
        if key in ('points','normals'):
            assert len(value_state)==len(actual_state)
            delta=max(abs(x-y) for p,q in zip(value_state,actual_state) for x,y in zip(p,q));assert delta<1e-6,'SIGNIFICANT_NEW_MESH_CHANGE'
            late_mesh_delta[key]=delta
        else:assert value_state==actual_state,'TOPOLOGY_UV_OR_HARD_EDGE_CHANGED'
assert set(before['plugins'])==set(after['plugins']) and len(after['plugins'])==65
assert receipt['status']=='done' and receipt['clean_status']=='CLEAN_PASS' and receipt['clean_delivered'] is True
assert receipt['result']==receipt['fbx_fidelity']=='PARTIAL' and receipt['rollback']['status']=='NOT_REQUIRED'
cfg=read(ROOT/'private/controller-config.json');pairfile=Path(cfg['app_maya']).parent/'config/pair.json';pair=read(pairfile)
assert pair['origin']=='chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi'
request=Request('http://127.0.0.1:17556/v1/jobs/'+jid,method='POST',headers={'Origin':pair['origin'],'Authorization':'Bearer '+pair['token']})
with urlopen(request,timeout=5) as response:assert response.status==200;http=json.load(response)
assert http==receipt==terminal['jobs'][jid]
disk=Path(receipt['originals_dir'])/'receipt.json';assert read(disk)==receipt
info=receipt['clean_maya_receipt'];source=Path(receipt['model_path']);raw=source.read_bytes();assert sha(source)==info['source_asset_sha256']==info['source_glb_sha256']
assert raw[:4]==b'glTF';n=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+n]);binary=raw[28+n:]
images=[]
for image in doc['images']:
    view=doc['bufferViews'][image['bufferView']];at=view.get('byteOffset',0);png=binary[at:at+view['byteLength']]
    images.append({'sha256':hashlib.sha256(png).hexdigest(),'bytes':len(png),'mime':image['mimeType']})
assert len(images)==1 and images[0]['mime']=='image/png'
new={k:v for k,v in after['scene'].items() if k not in before['scene']}
assert len(new)==7 and len(after['scene'])==63
assert not any(v['type']=='camera' or 'MS_' in v['name'] for v in new.values())
assert sorted(v['type'] for v in new.values())==sorted(['transform','mesh','standardSurface','shadingEngine','file','place2dTexture','materialInfo'])
identity=[1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.]
root=next(v for v in new.values() if v['name']==info['root']);assert root['name'].endswith('_GEO') and root['local']==root['world']==identity
assert info['TRS']=={'translate':[0.,0.,0.],'rotate':[0.,0.,0.],'scale':[1.,1.,1.]}
assert info['rotatePivot']==info['scalePivot']==[0.,0.,0.]
mesh=next(v for v in new.values() if v['type']=='mesh');state=mesh['mesh'];metrics=state['metrics']
for key,want in {'vertices':8,'triangles':12,'faces':12,'connected_components':1,'uv_shells':6,'boundary_edges':0,'nonmanifold_edges':0}.items():assert metrics[key]==want
assert state['hard_edges']==12 and state['hard_normal_vertices']==8
points=state['points'];bbox=[min(p[k] for p in points) for k in range(3)]+[max(p[k] for p in points) for k in range(3)]
assert max(abs(x-y) for x,y in zip(bbox,info['resulting_bbox']))<1e-5
assert abs(bbox[1])<.001 and abs(bbox[0]+bbox[3])<.001 and abs(bbox[2]+bbox[5])<.001
graph=info['materials'][0];file=next(v for v in new.values() if v['type']=='file');shader=next(v for v in new.values() if v['type']=='standardSurface')
assert file['sha256']==sha(file['path'])==images[0]['sha256']==graph['png_sha256'] and file['colorSpace']=='sRGB'
assert shader['name'].endswith('_MAT') and shader['inputs']==[file['name']+'.outColor']
assert set(mesh['assignments'])=={graph['sg'].lstrip(':')}
sg=next(v for v in new.values() if v['type']=='shadingEngine');assert any(mesh['name'].rsplit('|',1)[-1] in x for x in sg['members'])
# Compare actual GPU buffer accessors with native final Maya corners, independent of receipt metrics.
def accessor(i):
    a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']];count={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    kind={5126:'f',5123:'H',5125:'I'}[a['componentType']];fmt='<'+kind*count;size=struct.calcsize(fmt);stride=v.get('byteStride',size);at=v.get('byteOffset',0)+a.get('byteOffset',0)
    return [list(struct.unpack_from(fmt,binary,at+k*stride)) for k in range(a['count'])]
assert all(node.get('matrix',identity)==identity and not any(key in node for key in ('translation','rotation','scale')) for node in doc['nodes'] if 'mesh' in node)
primitives=[p for m in doc['meshes'] for p in m['primitives']];sourcepoints=[v for p in primitives for v in accessor(p['attributes']['POSITION'])]
low=[min(p[k] for p in sourcepoints)*100 for k in range(3)];high=[max(p[k] for p in sourcepoints)*100 for k in range(3)];offset=[(low[0]+high[0])/2,low[1],(low[2]+high[2])/2]
key=lambda p:tuple(round(x,3) for x in p)
expected={}
for p in primitives:
    position=accessor(p['attributes']['POSITION']);uv=accessor(p['attributes']['TEXCOORD_0']);normal=accessor(p['attributes']['NORMAL']);ids=[x[0] for x in accessor(p['indices'])]
    for at in range(0,len(ids),3):
        corners={key([position[i][k]*100-offset[k] for k in range(3)]):{'uv':uv[i],'normal':normal[i]} for i in ids[at:at+3]};fkey=tuple(sorted(corners));assert fkey not in expected;expected[fkey]=corners
uv=next(iter(state['uvs'].values()));matches={'identity':True,'v_flipped':True};at=0;corners_count=0
for face in state['faces']:
    corners={key(state['points'][i]):{'uv':[uv['u'][uv['ids'][at+j]],uv['v'][uv['ids'][at+j]]],'normal':state['normals'][at+j]} for j,i in enumerate(face)}
    reference=expected[tuple(sorted(corners))]
    for vertex,value in reference.items():
        measured=corners[vertex];assert sum(x*y for x,y in zip(value['normal'],measured['normal']))>.9999
        for mode in matches:
            wanted=value['uv'] if mode=='identity' else [value['uv'][0],1-value['uv'][1]]
            matches[mode]&=max(abs(x-y) for x,y in zip(wanted,measured['uv']))<1e-5
        corners_count+=1
    at+=len(face)
assert corners_count==36 and any(matches.values())
oldsubset={k:terminal['scene'][k] for k in before['scene']}
oldhash=lambda d:hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
assert oldhash(before['scene'])==oldhash(oldsubset)
out={'at':time.time(),'result':'PASS','pid':116340,'job_id':jid,'receipt_http_disk_native_equal':True,'status':receipt['status'],'clean_status':receipt['clean_status'],'clean_delivered':True,'fbx_fidelity':'PARTIAL',
 'asset_name':receipt.get('asset_name'),'mesh_metrics':metrics,'hard_edges':12,'hard_normal_vertices':8,'bbox_cm':bbox,'TRS':info['TRS'],'rotatePivot':info['rotatePivot'],'scalePivot':info['scalePivot'],
 'root':info['root'],'shader_type':'standardSurface','shader':shader['name'],'assigned_sg':graph['sg'],'basecolor_connected':True,'png_exists':True,'png_sha256':file['sha256'],'color_space':file['colorSpace'],
 'captured_glb_sha256':sha(source),'working_glb_sha256':info['working_glb_sha256'],'source_generator':doc.get('asset',{}).get('generator'),
 'old_nodes_preserved_count':len(before['scene']),'old_numeric_graph_sha256_before':oldhash(before['scene']),'old_numeric_graph_sha256_after':oldhash(oldsubset),
 'terminal_old_56_records_exactly_preserved':True,'delayed_old_preserved_except_owner_navigation_count':55,'delayed_owner_camera_navigation_confirmed':True,'later_camera_move_seconds_after_terminal':delayed['time']-terminal['time'],
 'original_baseline_replaced_or_camera_reset':False,'new_node_count':7,'no_new_camera_namespace_or_FBX_debris':True,'deleted_job_owned_debris_count':info['deleted_job_owned_debris_count'],
 'new_mesh_late_numeric_delta':late_mesh_delta,'new_mesh_late_comparison_tolerance':1e-6,'topology_UV_graphs_exact_between_terminal_and_delayed':True,
 'raw_gpu_to_native_corners_checked':36,'raw_gpu_normal_dot_gt':.9999,'raw_gpu_uv_tolerance':1e-5,'uv_conventions':[k for k,v in matches.items() if v],
 'scene_named':False,'startup_modified_flag_retained':True,'plugin_set_equal_old':True,'plugin_count':65,'model_job_count':1,'no_repeat_send':True,'full_pbr':'PARTIAL'}
(ROOT/'verified-primary-import.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out))
