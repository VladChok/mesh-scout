"""Verify a real GUI receiver job against its pre-Send numeric scene snapshot."""
import argparse,hashlib,json,struct,time
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parent;QA=ROOT.parent/'final/private/live-qa';RUN=QA/'r1/cold-b'
p=argparse.ArgumentParser();p.add_argument('job');p.add_argument('--before',required=True);p.add_argument('--case',required=True);p.add_argument('--legacy',action='store_true');p.add_argument('--hold',action='store_true');a=p.parse_args()
before=json.loads((RUN/('snapshot-'+a.before+'.json')).read_text('utf-8'))
after=json.loads((RUN/('job-'+a.job+'.json')).read_text('utf-8'))
receipt=after['jobs'][a.job]
assert after['pid']==before['pid']==34592
assert all(after['scene'].get(k)==v for k,v in before['scene'].items()),'Existing scene changed'
assert not before['scene_named'] and not after['scene_named']
new={k:v for k,v in after['scene'].items() if k not in before['scene']}
pair=json.loads((QA/'local/MeshScout/config/pair.json').read_text('utf-8'))
req=Request('http://127.0.0.1:17556/v1/jobs/'+a.job,method='POST',headers={'Origin':pair['origin'],'Authorization':'Bearer '+pair['token']})
with urlopen(req,timeout=5) as response:
    assert response.status==200;http=json.load(response)
assert http==receipt,'Real authenticated receipt changed'
disk=Path(receipt['originals_dir'])/'receipt.json'
assert disk.is_file() and json.loads(disk.read_text('utf-8'))==receipt,'Disk receipt differs'
source=Path(receipt['model_path']);assert source.is_file()
source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
info=receipt.get('clean_maya_receipt',{})
images=[];doc=None;corner_check=None
if source.suffix.lower()=='.glb':
    raw=source.read_bytes();assert raw[:4]==b'glTF'
    size=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+size]);binary=raw[28+size:]
    for image in doc.get('images',[]):
        if 'bufferView' in image:
            view=doc['bufferViews'][image['bufferView']];at=view.get('byteOffset',0);png=binary[at:at+view['byteLength']]
            images.append({'sha256':hashlib.sha256(png).hexdigest(),'bytes':len(png),'mime':image.get('mimeType')})
files=[v for v in new.values() if v['type']=='file']
if a.hold:
    assert receipt['status']=='error' and receipt['clean_delivered'] is False
    assert receipt['rollback']['status']=='PASS' and not new,'HOLD left scene debris'
elif a.legacy:
    assert receipt['status']=='done' and receipt['result']=='PARTIAL'
    assert receipt['meshes']>=1 and receipt['linked_images']>=1 and receipt['missing_assets']==0
    native_meshes=[m for m in after['meshes'] if m['uuid'] in new]
    assert len(native_meshes)==1
    native=native_meshes[0]
    assert native['metrics']['vertices']==3 and native['metrics']['triangles']==1 and native['metrics']['uv_shells']==1
    uv=next(iter(native['state']['uvs'].values()))
    assert len(uv['ids'])==3 and len(uv['u'])==3
    source_png=ROOT.parent/'repo/demo/textures/albedo.png'
    expected=hashlib.sha256(source_png.read_bytes()).hexdigest()
    linked=[f for f in files if f['sha256']==expected]
    assert len(linked)==1 and linked[0]['colorSpace']=='sRGB'
    assert hashlib.sha256(Path(linked[0]['path']).read_bytes()).hexdigest()==expected
    shaders=[v for v in new.values() if linked[0]['name']+'.outColor' in v.get('inputs',[])]
    assert len(shaders)==1 and shaders[0]['type']=='phong'
    assert new[native['uuid']]['assignments']
    info={'meshes':[{'name':native['name'],**native['metrics']}], 'materials':[{'shader':shaders[0]['name'],'file':linked[0]['name'],'png_sha256':expected,'color_space':'sRGB'}]}
else:
    assert receipt['status']=='done' and receipt['clean_status']=='CLEAN_PASS' and receipt['clean_delivered'] is True
    assert receipt['rollback']['status']=='NOT_REQUIRED'
    assert source_sha==info['source_asset_sha256']
    assert info['TRS']=={'translate':[0.,0.,0.],'rotate':[0.,0.,0.],'scale':[1.,1.,1.]}
    assert max(map(abs,info['rotatePivot']+info['scalePivot']))<.001
    bbox=info['resulting_bbox'];assert abs(bbox[1])<.001 and abs(bbox[0]+bbox[3])<.002 and abs(bbox[2]+bbox[5])<.002
    for mesh in info['meshes']:
        assert mesh['vertices']==8 and mesh['triangles']==12 and mesh['connected_components']==1 and mesh['uv_shells']==6 and mesh['hard_edges']==12
        actual=next(m for m in after['meshes'] if m['name']==mesh['name'])
        assert all(actual['metrics'][k]==mesh[k] for k in ('vertices','triangles','faces','connected_components','uv_shells'))
        assert actual['state']['hard_edges']==12
        assert actual['transform']['translate']==[[0.,0.,0.]] and actual['transform']['rotate']==[[0.,0.,0.]] and actual['transform']['scale']==[[1.,1.,1.]]
    root=next(v for v in new.values() if v['name']==info['root'])
    identity=[1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.]
    assert root['local']==root['world']==identity
    assert len(files)==len(info['materials']) and not any(v['type']=='camera' for v in new.values())
    assert all(not v['name'].startswith('MS_') and 'MS_' not in v['name'] for v in new.values()),'Temporary namespace retained'
    for graph in info['materials']:
        file=next(v for v in files if v['name'].lstrip(':')==graph['file'].lstrip(':'))
        assert file['sha256']==graph['png_sha256'] and file['colorSpace']=='sRGB'
        assert graph['png_sha256'] in {i['sha256'] for i in images},'Linked PNG differs from actual GPU source PNG'
        assert Path(file['path']).is_file() and hashlib.sha256(Path(file['path']).read_bytes()).hexdigest()==file['sha256']
        shader=next(v for v in new.values() if v['name'].lstrip(':')==graph['shader'].lstrip(':'))
        assert shader['type']=='standardSurface' and shader['inputs']==[file['name']+'.outColor']
    assert len(info['meshes'])==(2 if a.case=='two-parts' else 1)
    if a.case=='two-parts':
        assert len({g['png_sha256'] for g in info['materials']})==2
        source_order=sorted(doc['meshes'],key=lambda m:sum(doc['accessors'][m['primitives'][0]['attributes']['POSITION']][k][0] for k in ('min','max')))
        actual_order=sorted((m for m in after['meshes'] if m['name'] in {v['name'] for v in info['meshes']}),key=lambda m:m['bbox'][0]+m['bbox'][3])
        for source_mesh,actual_mesh in zip(source_order,actual_order):
            material=doc['materials'][source_mesh['primitives'][0]['material']]
            texture=doc['textures'][material['pbrMetallicRoughness']['baseColorTexture']['index']]
            expected_sha=images[texture['source']]['sha256']
            native=next(v for v in new.values() if v['name']==actual_mesh['name'])
            assigned=set(native['assignments']);assert len(assigned)==1
            graph=next(g for g in info['materials'] if g['sg'].lstrip(':')==next(iter(assigned)).lstrip(':'))
            assert graph['png_sha256']==expected_sha,'Per-part GPU PNG assignment swapped'
    # Independent raw capture accessor -> final live MFnMesh face/corner check.
    def accessor(index):
        item=doc['accessors'][index];view=doc['bufferViews'][item['bufferView']]
        count={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[item['type']]
        kind={5126:'f',5123:'H',5125:'I'}[item['componentType']]
        fmt='<'+kind*count;step=struct.calcsize(fmt);stride=view.get('byteStride',step)
        at=view.get('byteOffset',0)+item.get('byteOffset',0)
        return [list(struct.unpack_from(fmt,binary,at+i*stride)) for i in range(item['count'])]
    identity_matrix=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    assert all(n.get('matrix',identity_matrix)==identity_matrix and not any(k in n for k in ('translation','rotation','scale')) for n in doc['nodes'] if 'mesh' in n),'Fixture transforms need an explicit reference adapter'
    primitives=[p for m in doc['meshes'] for p in m['primitives']]
    points=[v for p in primitives for v in accessor(p['attributes']['POSITION'])]
    low=[min(p[k] for p in points)*100 for k in range(3)];high=[max(p[k] for p in points)*100 for k in range(3)]
    offset=[(low[0]+high[0])/2,low[1],(low[2]+high[2])/2]
    point_key=lambda p:tuple(round(x,3) for x in p)
    expected={}
    for primitive in primitives:
        positions=accessor(primitive['attributes']['POSITION']);uvs=accessor(primitive['attributes']['TEXCOORD_0']);normals=accessor(primitive['attributes']['NORMAL'])
        indices=[v[0] for v in accessor(primitive['indices'])]
        for at in range(0,len(indices),3):
            corners={point_key([positions[v][k]*100-offset[k] for k in range(3)]):{'uv':uvs[v],'normal':normals[v]} for v in indices[at:at+3]}
            key=tuple(sorted(corners));assert key not in expected;expected[key]=corners
    matches={'identity':True,'v_flipped':True};measured=0
    for mesh in after['meshes']:
        if mesh['name'] not in {v['name'] for v in info['meshes']}:continue
        state=mesh['state'];uv=next(iter(state['uvs'].values()));at=0
        for face in state['faces']:
            corners={point_key(state['points'][v]):{'uv':[uv['u'][uv['ids'][at+j]],uv['v'][uv['ids'][at+j]]],'normal':state['normals'][at+j]} for j,v in enumerate(face)}
            key=tuple(sorted(corners));assert key in expected
            for point,reference in expected[key].items():
                actual=corners[point];assert sum(x*y for x,y in zip(actual['normal'],reference['normal']))>.9999
                for mode in matches:
                    want=reference['uv'] if mode=='identity' else [reference['uv'][0],1-reference['uv'][1]]
                    matches[mode] &= max(abs(x-y) for x,y in zip(actual['uv'],want))<1e-5
                measured+=1
            at+=len(face)
    conventions=[mode for mode,ok in matches.items() if ok];assert conventions,'Raw captured UV corners changed beyond format V convention'
    assert measured==len(expected)*3
    corner_check={'corners':measured,'triangles':len(expected),'normals_dot_gt':.9999,'uv_tolerance':1e-5,'uv_convention':conventions,'position_tolerance_cm':.001,'reference':'actual captured GLB accessors -> final GUI Maya mesh, no Blender snapshot dependency'}
assert not list((QA/'maya-profile').rglob('*.ma')) and not list((QA/'maya-profile').rglob('*.mb')),'Unexpected Maya scene file'
out={'case':a.case,'job_id':a.job,'time':time.time(),'pid':after['pid'],'receipt_status':receipt['status'],'clean_status':receipt.get('clean_status'),
     'old_scene_preserved':True,'old_uuid_count':len(before['scene']),'new_node_count':len(new),'scene_named':after['scene_named'],
     'actual_http_and_disk_receipt_equal':True,'source_sha256':source_sha,'gpu_source_images':images,
     'linked_images':receipt.get('linked_images'),'meshes':info.get('meshes',[]),'graphs':info.get('materials',[]),'result':'PASS',
     'mode':'legacy-direct' if a.legacy else 'expected-HOLD' if a.hold else 'real-GPU-clean','raw_gpu_corner_check':corner_check}
(RUN/('verified-'+a.case+'.json')).write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('case','job_id','old_scene_preserved','new_node_count','result')}))
