"""Read the saved Maya ASCII meshes/curves without opening Maya. No scene data is published."""
import hashlib
import json
import math
from pathlib import Path
import re
import struct

import numpy as np
from p05.geometry_input import read_parts
from p06_guides.tests.test_independent import de_boor, triangle_distances, winding


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _blocks(text, kind):
    pattern=r'(?ms)^createNode\s+'+kind+r'\b([^;]*);(.*?)(?=^createNode\s|\Z)'
    result={}
    for header,body in re.findall(pattern,text):
        named=re.search(r'\s-(?:n|name)\s+"([^"]+)"',header)
        if named:
            result[named[1]]=body
    return result


def _attribute(body,field,width):
    pattern=r'"\.(?:'+field+r')\[(\d+)(?::(\d+))?\]"\s*(?:-type\s+"[^"]+"\s*)?([^;]*);'
    rows=[]
    for low,high,values in re.findall(pattern,body):
        lo,hi=int(low),int(high or low)
        data=np.fromstring(values,sep=' ').reshape(-1,width)
        if lo!=len(rows) or len(data)!=hi+1-lo:
            raise ValueError("Maya ASCII indexed attribute gap or size mismatch")
        rows.extend(data)
    if not rows:
        raise ValueError("missing Maya ASCII indexed data")
    return np.asarray(rows)


def _scene_curves(text):
    result={}
    for name,block in _blocks(text,'nurbsCurve').items():
        serialized=re.findall(r'"\.(?:cc|cached)"\s+-type\s+"nurbsCurve"\s+([^;]+);',block)
        if len(serialized)!=1: raise ValueError("missing explicit native editable curve")
        values=serialized[0].split()
        degree,spans,form=map(int,values[:3])
        rational,dim=values[3],int(values[4])
        if (degree,form,rational,dim)!=(3,2,'no',3):
            raise ValueError("unexpected source curve form")
        nk=int(values[5]);knots=np.asarray(values[6:6+nk],float)
        ncv=int(values[6+nk]); controls=np.asarray(values[7+nk:],float).reshape(-1,3)
        if len(controls)!=ncv or ncv!=spans+3 or len(knots)!=ncv+2:
            raise ValueError("malformed Maya ASCII curve")
        result[name]={"spans":spans,"knots":knots,"controls_cm":controls}
    return result


def _source_uv_and_mesh(scene,part,offset_cm):
    block,=_blocks(scene,'mesh').values()
    xy=_attribute(block,r'vrts|vt',3).astype(float)/100+offset_cm/100
    edges=_attribute(block,r'edge|ed',3)[:,:2].astype(int)
    uv=_attribute(block,r'uvSet\[0\]\.uvSetPoints|uvst\[0\]\.uvsp',2)
    corners=[];uv_ids=[]
    for ids in re.findall(r'(?m)^\s*f\s+3\s+([-\d]+)\s+([-\d]+)\s+([-\d]+)\s*(?:;|$)',block):
        face=[int(v) for v in ids]
        corners.append([edges[e,0] if e>=0 else edges[-e-1,1] for e in face])
    for ids in re.findall(r'(?m)^\s*mu\s+0\s+3\s+(\d+)\s+(\d+)\s+(\d+)\s*(?:;|$)',block):
        uv_ids.append(list(map(int,ids)))
    if corners!=list(map(list,part['triangles'])) or corners!=uv_ids:
        raise ValueError("saved Maya face/UV ordering mismatch")
    expect=np.asarray(part['positions'])
    pos=float(np.linalg.norm(xy-expect,axis=1).max())
    uvs=uv.copy();uvs[:,1]=1-uvs[:,1]
    error=float(np.linalg.norm(uvs-np.asarray(part['uvs']),axis=1).max())
    if pos>2e-6 or error>2e-6:
        raise ValueError("saved Maya mesh exceeds tolerance")
    return {"source_vertices":len(xy),"source_triangles":len(corners),"max_world_position_error_m":pos,
            "max_uv_error":error,"minimum_scene_y_cm":float((xy*100-offset_cm)[:,1].min()),
            "maximum_scene_y_cm":float((xy*100-offset_cm)[:,1].max())}


def _glb_image(raw,part):
    n=struct.unpack_from('<I',raw,12)[0]
    d=json.loads(raw[20:20+n]);binary=raw[28+n:]
    mat=d['materials'][part['material']]
    tex=d['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]
    image=d['images'][tex['source']];view=d['bufferViews'][image['bufferView']]
    off=view.get('byteOffset',0)
    return binary[off:off+view['byteLength']]

def _project(points,camera):
    xyz=np.asarray(points)
    x,y,z=xyz[...,0],xyz[...,1],xyz[...,2]
    u,depth={'+X':(-z,x),'-X':(z,-x),'+Z':(x,z),'-Z':(-x,-z)}[camera['direction']]
    x0,y0,x1,y1=camera['bounds']
    return np.stack(((u-x0)*camera['width']/(x1-x0),(y1-y)*camera['height']/(y1-y0),depth),axis=-1)


class _FrontAudit:
    """Independent floating-point row-indexed front intersection over every source face."""
    def __init__(self,part,material,camera):
        self.camera=camera
        all_points=_project(part['positions'],camera)
        self.tri=all_points[np.asarray(part['triangles'])]
        a,b,c=self.tri[:,0,:2],self.tri[:,1,:2],self.tri[:,2,:2]
        self.det=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0])
        drawable=np.abs(self.det)>1e-12
        if not material.get('doubleSided',False):
            drawable &= ((self.det>0)==bool(part.get('is_reflected',False)))
        self.lo=self.tri[:,:,:2].min(axis=1)
        self.hi=self.tri[:,:,:2].max(axis=1)
        self.rows={}
        for row in range(math.ceil(camera['height']/4)+1):
            self.rows[row]=np.flatnonzero(drawable&(self.lo[:,1]<=4*(row+1)+1e-10)&(self.hi[:,1]>=4*row-1e-10))

    def offsets(self,samples,approved):
        points=_project(samples,self.camera)
        # Work one scan-row group at a time; the exact geometric query remains continuous within each row.
        offsets=[]; owners=set()
        for x,y,z in points:
            ix=self.rows.get(int(y//4),np.array([],int))
            ix=ix[(self.lo[ix,0]<=x+1e-10)&(self.hi[ix,0]>=x-1e-10)&
                  (self.lo[ix,1]<=y+1e-10)&(self.hi[ix,1]>=y-1e-10)]
            tri=self.tri[ix]
            a,b,c=tri[:,0],tri[:,1],tri[:,2]
            alpha=((b[:,1]-c[:,1])*(x-c[:,0])+(c[:,0]-b[:,0])*(y-c[:,1]))/self.det[ix]
            beta=((c[:,1]-a[:,1])*(x-c[:,0])+(a[:,0]-c[:,0])*(y-c[:,1]))/self.det[ix]
            gamma=1-alpha-beta
            inside=(alpha>=-1e-10)&(beta>=-1e-10)&(gamma>=-1e-10)
            depths=(alpha*a[:,2]+beta*b[:,2]+gamma*c[:,2])[inside]
            if not len(depths):
                raise ValueError("independently sampled guide left visible source")
            front=depths.max()
            nearest=ix[inside][front-depths <= 1e-10+2e-14*max(1.,abs(front))]
            if any(int(i) not in approved for i in nearest):
                raise ValueError("independently sampled guide left approved front face")
            owners.update(map(int,nearest))
            offsets.append(float(z-front))
        return np.asarray(offsets),owners


def _camera_audit(ascii_curves,verify):
    hull=np.vstack([row['controls_cm'] for row in ascii_curves.values()])
    summary={}
    for key,expected in [('camera','perspShape'),('inspection_camera','frontShape')]:
        cam=verify[key];ortho=expected=='frontShape'
        assert cam['shape']==expected and cam['orthographic'] is ortho and cam['renderable'] is (not ortho)
        assert np.linalg.norm(np.asarray(cam['view_direction'])-[-1,0,0])<1e-6
        assert np.linalg.norm(np.asarray(cam['up_direction'])-[0,1,0])<1e-6
        assert np.linalg.norm(np.asarray(cam['center_cm'])-cam['tumble_pivot_cm'])<1e-5
        delta=hull-np.asarray(cam['position_cm'])
        x,y,z=-delta[:,2],delta[:,1],-delta[:,0]
        assert np.all(z>cam['near_cm']) and np.all(z<cam['far_cm'])
        margins=[]
        for port in cam['viewports']:
            width,height=port['size_px']
            if ortho:
                u=.5+x/cam['width_cm'];v=.5+y/(cam['width_cm']*height/width)
            else:
                hf,vf=np.deg2rad(port['field_of_view_deg'])/2
                u=.5+x/(2*z*np.tan(hf));v=.5+y/(2*z*np.tan(vf))
            bounds=np.array([u.min(),v.min(),u.max(),v.max()])
            assert np.linalg.norm(bounds-np.asarray(port['guide_hull_bounds_01']))<1e-8
            margin=float(min(bounds[0],bounds[1],1-bounds[2],1-bounds[3]))
            assert margin>=.12
            margins.append(margin)
        assert len(margins)==3
        summary[expected]={'orthographic':ortho,'renderable':cam['renderable'],
                           'tested_aspect_ratios':['1:1','4:3','16:9'],
                           'minimum_guide_hull_margin_fraction':min(margins)}
    return summary


def audit_copy(scene_path,glb_path,guide_path,build_path,verify_path,candidates_path,plan_path,seeds_path):
    paths=[scene_path,glb_path,guide_path,build_path,verify_path,candidates_path,plan_path,seeds_path]
    scene,glb,guide_bytes,build,verify,props,plan,seeds=[Path(p).read_bytes() for p in paths]
    guide=json.loads(guide_bytes)
    build,verify,props,plan,seeds=map(json.loads,[build,verify,props,plan,seeds])
    job=Path(guide_path).parent
    evidence=(job/'witnesses.json').read_bytes()
    witness=json.loads(evidence)
    source_manifest=json.loads((job/'manifest.json').read_bytes())
    assert source_manifest['files']=={'source.glb':digest(glb),'guides.json':digest(guide_bytes),'witnesses.json':digest(evidence)}
    assert guide['source_sha256']==witness['source_sha256']==digest(glb)
    assert guide['semantic_plan_sha256']==digest(Path(plan_path).read_bytes())
    assert guide['witnesses_sha256']==digest(evidence)
    assert guide['scope']=='COPY_GUIDES_ONLY' and guide['status']=='GUIDES_VERIFIED'
    assert guide['proposal_sha256']==witness['proposal_sha256']==build['proposal_sha256']==verify['proposal_sha256']
    assert guide['sheet_sha256']==digest((Path(candidates_path).parent/'manifest.json').read_bytes())
    assert props['seeds_sha256']==digest(Path(seeds_path).read_bytes())
    assert build['mode']=='build' and verify['mode']=='verify' and build['pid']!=verify['pid']
    assert build['scene_sha256']==verify['scene_sha256']==digest(scene)
    assert build['source_sha256']==verify['source_sha256']==props['source_glb_sha256']==digest(glb)
    assert build['guide_sha256']==verify['guide_sha256']==digest(guide_bytes)
    assert build['units']==verify['units']=='cm' and verify['maya_api']==20260300
    assert props['snapshot_sha256']==plan['snapshot_sha256']==seeds['snapshot_sha256']
    part,=read_parts(glb)
    body=scene.decode('utf8')
    ascii_curves=_scene_curves(body)
    offset=np.asarray(verify['maya_placement']['normalization_offset_cm'],float)
    assert np.allclose(offset,build['maya_placement']['normalization_offset_cm'])
    assert np.array_equal(offset,guide['maya_placement']['normalization_offset_cm'])
    assert verify['maya_placement']['sample_coordinates']=='MAYA_WORLD_METRES'
    assert verify['maya_placement']['identity_transforms_and_pivots'] and verify['maya_placement']['max_bbox_error_cm']<=1e-3
    mesh_audit=_source_uv_and_mesh(body,part,offset)
    njson=struct.unpack_from('<I',glb,12)[0]
    gltf=json.loads(glb[20:20+njson])
    material=gltf['materials'][part['material']]
    extracted=_glb_image(glb,part)
    texnames=re.findall(r'setAttr\s+"\.(?:ftn|fileTextureName)"\s+-type\s+"string"\s+"([^"]+)";',body)
    assert len(texnames)==1 and re.fullmatch(r'BaseColor_[a-f0-9]{24}\.png',texnames[0])
    assert (Path(scene_path).parent/texnames[0]).read_bytes()==extracted
    assert verify['mesh']['resolved_in_package'] and verify['mesh']['texture_sha256']==digest(extracted)
    dimensions=list(struct.unpack_from('>II',extracted,16))
    assert dimensions==verify['mesh']['material']['dimensions']
    assert verify['mesh']['index_order_exact'] and verify['mesh']['normal_min_dot']>.99998
    assert verify['mesh']['vertices']==mesh_audit['source_vertices'] and verify['mesh']['triangles']==mesh_audit['source_triangles']
    approved={}
    scope=part['id']
    for candidate in props['candidates']:
        refs=set()
        for span in candidate['regions']:
            assert span['region'].rsplit(':c',1)[0]==scope
            assert any(d['region']==span['region'] and d['faces']==span['faces'] and d['label']==candidate['label'] and
                       d['decision']=='confirm' and not d['protect'] and not d['intentional_asymmetry'] for d in plan['regions'])
            refs.update(span['faces'])
        assert refs
        approved[candidate['id']]=refs
    assert len(approved)==3 and len(set.union(*approved.values()))==sum(map(len,approved.values()))
    by_id={v['id']:v for v in guide['curves']}
    screen=_FrontAudit(part,material,seeds['camera'])
    marks={v['id']:v for v in seeds['marks']}
    results=[]
    assert len(ascii_curves)==len(by_id)==len(verify['curves'])==3
    for native in verify['curves']:
        key=native['id']; curve=by_id[key]; shape=ascii_curves[native['name']+'Shape']
        controls=shape['controls_cm']/100.
        n=shape['spans']; knots=shape['knots']
        assert native['degree']==3 and native['form']=='periodic' and native['editable'] and native['spans']==n
        assert np.array_equal(knots,np.arange(-2,n+3)) and np.array_equal(knots,native['knots'])
        assert np.max(np.linalg.norm(controls[-3:]-controls[:3],axis=1))<2e-7
        assert np.max(np.linalg.norm(controls[:n]+offset/100.-np.array(curve['cvs_m']),axis=1))<2e-7
        assert np.max(np.linalg.norm(controls-np.array(native['cvs_m']),axis=1))<2e-7
        native_t=np.asarray(native['parameters']); actual=np.asarray(native['samples_m'])
        assert len(native_t)==len(actual) and len(actual)>=n*128+1 and native_t[-1]==n and native_t[0]==0
        assert np.all(np.diff(native_t)>0) and np.array_equal(native['domain'],[0,n])
        rebuilt=np.stack([de_boor(controls,3,knots,t) for t in native_t])
        discrepancy=float(np.linalg.norm(rebuilt-actual,axis=1).max())
        assert discrepancy<2e-7
        source=actual[:-1]+offset/100.
        ray,picked=screen.offsets(source,approved[key])
        step=384
        between=np.stack([de_boor(controls,3,knots,t) for t in (np.arange(n*step)+.5)/step])+offset/100.
        triangles=np.asarray(part['positions'])[np.asarray(part['triangles'])[sorted(approved[key])]]
        euclid=triangle_distances(between,triangles)
        ray2,picked2=screen.offsets(between,approved[key])
        normalizer=np.asarray(marks[key]['holes'][0])
        center=(normalizer.min(axis=0)+normalizer.max(axis=0))*.5
        projected=_project(between,seeds['camera'])
        turns=winding(projected[:,:2],center)
        assert abs(turns-1)<1e-8
        assert max(abs(ray).max(),abs(ray2).max(),euclid.max())<.00050001
        speed=float(np.linalg.norm(np.roll(controls[:n],-1,axis=0)-controls[:n],axis=1).max())
        bound=float(euclid.max()+speed/(2*step))
        assert bound<.00050001
        results.append({'id':key,'periodic_cubic_spans':n,'native_evaluations':len(actual),
                        'independent_interleaved_evaluations':len(between),'approved_faces':len(approved[key]),
                        'sampled_front_faces':len(picked|picked2),'native_vs_deboor_max_m':discrepancy,
                        'minimum_sampled_front_standoff_mm':float(min(ray.min(),ray2.min())*1000),
                        'maximum_sampled_front_standoff_mm':float(max(ray.max(),ray2.max())*1000),
                        'maximum_independent_nearest_surface_mm':float(euclid.max()*1000),
                        'continuous_curve_to_approved_surface_upper_mm':float(bound*1000),'winding':round(turns,8)})
        stored=witness['samples'][key]
        grid=curve['profile']['samples_per_span']
        assert len(stored)==n*grid==curve['verification']['samples']
        control_samples=source[::int((len(actual)-1)/len(stored))]
        assert len(control_samples)==len(stored)
        witness_errors=[];signed=[]
        triangles=np.array(part['triangles']);positions=np.array(part['positions'])
        for j,(witness_row,point) in enumerate(zip(stored,control_samples)):
            assert abs(witness_row['parameter']-j/grid)<1e-12 and witness_row['evidence']
            for e in witness_row['evidence']:
                face=e['face'];bary=np.asarray(e['barycentric'])
                assert (e['approved'] is True and e['part']==part['id'] and face in approved[key]
                        and np.array_equal(triangles[face],e['vertex_indices']) and np.min(bary)>=-1e-12
                        and abs(bary.sum()-1)<1e-12)
                hit=bary@positions[triangles[face]]
                witness_errors.append(float(np.linalg.norm(hit-e['world_m'])))
                projected=_project(np.stack([hit,point]),seeds['camera'])
                assert np.linalg.norm(projected[1,:2]-projected[0,:2])<1e-5
                assert abs(projected[0,2]-e['depth_m'])<1e-10
                if e is witness_row['evidence'][0]:
                    signed.append(projected[1,2]-projected[0,2])
        fit_worst=float(np.max(np.abs(signed)))
        producer_bound=curve['verification']['continuous_one_sided_distance_upper_m']
        assert max(witness_errors)<1e-10
        assert abs(fit_worst-curve['verification']['max_sample_m'])<2e-7
        assert abs(producer_bound-(fit_worst+speed/(2*grid)))<2e-7
        assert 0<producer_bound<=.0005
        results[-1].update(stored_source_witness_samples_checked=len(stored),
                           max_witness_barycentric_residual_m=max(witness_errors),
                           producer_continuous_upper_mm=producer_bound*1000)
    return {'schema':'facial-guides-independent-native-audit/v1','actual_source_scene_guide_hashes_matched':True,
            'embedded_and_relocated_texture_bytes_identical':True,'texture_dimensions_px':dimensions,'distinct_native_processes':True,
            'saved_mesh':mesh_audit,'curves':results,'native_api':verify['maya_api'],'cameras':_camera_audit(ascii_curves,verify),
            'scope':'saved Maya ASCII independently parsed; interleaved dense cubic, true point-triangle distances and front visibility. Private asset hashes and coordinates omitted.'}


if __name__=='__main__':
    import argparse
    if not __debug__:
        raise SystemExit("Use Python without -O to enable all independent assertions")
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('scene','glb','guides','build','verify','candidates','plan','seeds'):
        parser.add_argument('--'+key,required=True,type=Path)
    args=parser.parse_args()
    print(json.dumps(audit_copy(args.scene,args.glb,args.guides,args.build,args.verify,args.candidates,args.plan,args.seeds),
                     indent=2,sort_keys=True))


