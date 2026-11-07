"""Audit native file and private source read-only. Public output contains aggregates only."""
import io
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from p05.geometry_input import read_parts
from p06_guides.review.audit_native import _blocks,_attribute,_glb_image,_scene_curves,_source_uv_and_mesh
from p06_guides.tests.test_independent import de_boor
from .oracle import SurfaceReference,topology,check_chart_in,_project,_cross,_tri_grid,_true_distance,_unit


def _inverse(xy,depth,camera):
    l,b,r,t=camera['bounds'];u=l+xy[:,0]*(r-l)/camera['width'];y=t-xy[:,1]*(t-b)/camera['height']
    if camera['direction']=='+X':return np.column_stack((depth,y,-u))
    if camera['direction']=='-X':return np.column_stack((-depth,y,u))
    if camera['direction']=='+Z':return np.column_stack((u,y,depth))
    return np.column_stack((-u,y,-depth))


def _depth(tris):
    """Rasterize already projected continuous triangles on a bounded local square."""
    size=384;buf=np.full((size,size),-np.inf)
    for tri in tris:
        low=np.maximum(0,np.ceil(tri[:,:2].min(axis=0)-.5).astype(int))
        hi=np.minimum(size-1,np.floor(tri[:,:2].max(axis=0)-.5).astype(int))
        if (hi<low).any():continue
        a,b,c=tri
        den=_cross(b[:2]-a[:2],c[:2]-a[:2])
        if abs(den)<1e-12:continue
        yy,xx=np.mgrid[low[1]:hi[1]+1,low[0]:hi[0]+1]
        pc=np.stack((xx+.5,yy+.5),axis=-1)
        w0=_cross(b[:2]-pc,c[:2]-pc)/den;w1=_cross(c[:2]-pc,a[:2]-pc)/den;w2=1-w0-w1
        inside=(w0>=-1e-10)&(w1>=-1e-10)&(w2>=-1e-10)
        dep=w0*a[2]+w1*b[2]+w2*c[2]
        sl=buf[low[1]:hi[1]+1,low[0]:hi[0]+1]
        np.maximum(sl,np.where(inside,dep,-np.inf),out=sl)
    return buf


def _comparisons(camera,fragments,all_triangles,actual_tris):
    ref=[];new=[]
    for poly,zsrc,zpatch in fragments:
        src=_inverse(poly,zsrc,camera);change=_inverse(poly,zpatch,camera)
        for i in range(1,len(poly)-1):
            ref.append(src[[0,i,i+1]]);new.append(change[[0,i,i+1]])
    ref=np.asarray(ref);new=np.asarray(new)
    metrics={}
    for angle in (0,45,90):
        rad=math.radians(angle);eye=np.array([math.cos(rad),0,math.sin(rad)])
        horizon=np.array([math.sin(rad),0,-math.cos(rad)])
        def proj(p):
            return np.stack((p@horizon,-p[...,1],p@eye),axis=-1)
        s=proj(ref);q=proj(new);native=proj(actual_tris);all_geometry=proj(all_triangles)
        ss=np.vstack((s[:,:,:2].reshape(-1,2),q[:,:,:2].reshape(-1,2)))
        low,high=ss.min(axis=0),ss.max(axis=0)
        extent=float(np.max(high-low))*1.26
        middle=(low+high)*.5
        def view(x):
            val=x.copy();val[:,:,:2]=(val[:,:,:2]-middle)*(384/extent)+192
            return val
        # The matched patch-specific support is compared in each angle; unchanged body cannot dilute the error.
        zref=_depth(view(s));zpatch=_depth(view(native))
        transformed=view(all_geometry)
        relevant=(transformed[:,:,:2].max(axis=1)>=0).all(axis=1)&(transformed[:,:,:2].min(axis=1)<384).all(axis=1)
        zfull=_depth(transformed[relevant]);m0=np.isfinite(zref);m1=np.isfinite(zpatch);full=np.isfinite(zfull)
        union=m0|m1;inter=m0&m1
        valid_ref=m0&(zref>=zfull-1e-5);valid_patch=m1&(zpatch>=zfull-1e-5)
        if m0.any() and m1.any():
            haus=float(max(distance_transform_edt(~m0)[m1].max(),distance_transform_edt(~m1)[m0].max()))
        else:haus=None
        metrics[str(angle)]={'angle_deg':angle,'window_resolution':384,'pixel_size_mm':extent/384*1000,
             'reference_support_px':int(m0.sum()),'patch_support_px':int(m1.sum()),
             'support_iou':float(inter.sum()/union.sum()) if union.any() else None,
             'support_mask_hausdorff_mm':None if haus is None else haus*extent/384*1000,
             'full_original_plus_patch_new_silhouette_pixels':int((m1&~full).sum()),
             'visible_reference_pixels_with_0_01mm_tolerance':int(valid_ref.sum()),
             'visible_patch_pixels_with_0_01mm_tolerance':int(valid_patch.sum()),
             'appearance_scope':'VISIBLE_SUPPORT' if valid_ref.any() and valid_patch.any() else 'OCCLUDED_OR_EDGE_ON'}
    return metrics


def _indexed_native_quad(body):
    xyz=_attribute(body,r'vrts|vt',3)
    edges=_attribute(body,r'edge|ed',3)[:,:2].astype(int)
    uv=_attribute(body,r'uvSet\[0\]\.uvSetPoints|uvst\[0\]\.uvsp',2)
    fs=[];uvfaces=[]
    for raw in re.findall(r'(?m)^\s*f\s+(\d+\s+[^;\n]+)',body):
        row=[int(v) for v in raw.split()]
        if row[0]!=4 or len(row)!=5:raise ValueError("saved patch contains non-quad")
        fs.append([edges[id,0] if id>=0 else edges[-id-1,1] for id in row[1:]])
    for raw in re.findall(r'(?m)^\s*mu\s+0\s+(\d+\s+[^;\n]+)',body):
        row=[int(v) for v in raw.split()]
        if row[0]!=4 or len(row)!=5:raise ValueError("saved patch lacks four UV corners")
        uvfaces.append(row[1:])
    return xyz,np.asarray(fs,int),uv,np.asarray(uvfaces,int)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def shape_spacing(points,xy,rows,columns):
    xyz=np.asarray(points).reshape(rows+1,columns,3);xy=np.asarray(xy).reshape(rows+1,columns,2)
    center=xy[rows//2]
    travel=np.linalg.norm(np.roll(center,-1,axis=0)-center,axis=1)
    def turns(loop):
        direction=_unit(np.roll(loop,-1,axis=0)-loop)
        previous=np.roll(direction,1,axis=0)
        return np.degrees(np.arctan2(_cross(previous,direction),(previous*direction).sum(axis=1)))
    def boundary(bound):
        w=np.linalg.norm(bound-center,axis=1)
        prev=np.roll(travel,1);smooth=(np.roll(w,1)*travel+np.roll(w,-1)*prev)/(prev+travel)
        return {'maximum_width_jump_per_center_arc_px':float((np.abs(np.roll(w,-1)-w)/travel).max()),
                'maximum_single_column_excursion_px':float(np.max(np.abs(w-smooth))),
                'maximum_extra_turn_over_center_deg':float(np.max(np.abs(turns(bound))-np.abs(turns(center))))}
    longitudinal=np.linalg.norm(np.roll(xyz,-1,axis=1)-xyz,axis=2)
    radial=np.linalg.norm(np.diff(xyz,axis=0),axis=2)
    lengths=np.stack((longitudinal[:-1],longitudinal[1:],radial,np.roll(radial,-1,axis=1)))
    ratio=lengths.max(axis=0)/lengths.min(axis=0)
    return {'native_quad_edge_ratio_p95':float(np.quantile(ratio,.95)),'native_quad_edge_ratio_max':float(ratio.max()),
            'inner_boundary':boundary(xy[0]),'outer_boundary':boundary(xy[-1]),
            'center_column_world_arc_chord_min_mm':float(longitudinal[rows//2].min()*1000),
            'center_column_world_arc_chord_max_mm':float(longitudinal[rows//2].max()*1000)}


def _json(path):
    return json.loads(Path(path).read_bytes())


def delivery_files(result,scene,archive,comparison):
    import zipfile
    path=Path(scene)
    with zipfile.ZipFile(archive) as zip_file:
        entries={Path(x.filename).name:x for x in zip_file.infolist() if not x.is_dir()}
        assert len(entries)==3 and path.name in entries
        assert sum(n.lower().endswith('.png') for n in entries)==2
        assert all((path.parent/n).read_bytes()==zip_file.read(x) for n,x in entries.items())
    result["archive_exact_native_scene_and_two_texture_files"]=True
    frame=np.asarray(Image.open(comparison).convert('RGB'))
    height,width=frame.shape[:2]
    pw=(width-56)//2;ph=(height-96)//3-34
    assert 2*pw+56==width and 3*(ph+34)+96==height
    panels=[]
    for i,angle in enumerate((0,45,90)):
        y=108+i*(ph+34)
        left=frame[y:y+ph,22:22+pw]
        right=frame[y:y+ph,pw+34:2*pw+34]
        original=int(np.count_nonzero(np.all(left==[255,205,117],axis=2)))
        rebuilt=int(np.count_nonzero(np.all(right==[78,244,223],axis=2)))
        different=int(np.count_nonzero(np.any(left!=right,axis=2)))
        if result["independent_views"][str(angle)]["appearance_scope"]=="VISIBLE_SUPPORT":assert min(original,rebuilt,different)>0
        panels.append({'angle_deg':angle,'original_wire_pixels':original,'new_quad_wire_pixels':rebuilt,
                       'different_before_after_pixels':different})
    result["comparison_png"]={'dimensions':[width,height],'panels':panels}


def audit(scene,source_glb,base_scene,guide_file,seed_file,patch_folder,build_path,verify_path,approval_file):
    scene=Path(scene);folder=Path(patch_folder);base=Path(base_scene)
    source=Path(source_glb).read_bytes();old=base.read_bytes();new=scene.read_bytes()
    patch_raw=(folder/'patch.json').read_bytes();patch=json.loads(patch_raw);baked=(folder/'bake.png').read_bytes()
    build=_json(build_path);native=_json(verify_path);guide=_json(guide_file);spec=_json(seed_file);zones=_json(approval_file)
    assert build['mode']=='build' and native['mode']=='verify' and build['pid']!=native['pid'] and native['maya_api']==20260300
    for result in (build,native):
        assert result['scene_sha256']==_hash(new) and result['base_scene_sha256']==_hash(old)
        assert result['source_sha256']==_hash(source) and result['patch_sha256']==_hash(patch_raw)
        assert result['bake_sha256']==_hash(baked) and result['guide_sha256']==_hash(Path(guide_file).read_bytes())
        assert result['separate_mesh'] and not result['stitched'] and result['original_native_state_identical']
    packet=_json(folder/'manifest.json')
    assert all(_hash((folder/n).read_bytes())==v for n,v in packet['files'].items())
    witness=_json(folder/'witnesses.json')
    assert _hash((folder/'witnesses.json').read_bytes())==patch['witnesses_sha256']
    assert patch['id']=='eye_a' and not patch['mirrored'] and patch['sewn_to_head']=='NOT_VERIFIED'
    src,=read_parts(source);src_xyz=np.asarray(src['positions']);src_fs=np.asarray(src['triangles']);source_uv=src['uvs']
    norm_offset=np.asarray(native['maya_placement']['normalization_offset_cm'])
    if patch['maya_placement']['normalization_offset_cm']!=list(norm_offset):raise ValueError("placement mismatch")
    text=new.decode('utf8');shapes=_blocks(text,'mesh')
    saved=native['patch'];name=saved['shape'].split('|')[-1]
    assert set(shapes)=={'Captured_ModelShape',name} and saved['identity_transform'] and saved['locked_normals']==0
    assert saved['interior_edges_smooth'] and saved['all_faces_assigned']
    original_shape='createNode mesh -name "Captured_ModelShape";\n'+shapes['Captured_ModelShape']
    original_mesh=_source_uv_and_mesh(original_shape,src,norm_offset)
    before=_scene_curves(old.decode('utf8'));after=_scene_curves(text)
    assert len(before)==3 and before.keys()==after.keys()
    for key,item in before.items():
        assert np.array_equal(item['knots'],after[key]['knots']) and np.array_equal(item['controls_cm'],after[key]['controls_cm'])
    scene_cm,faces,uv_maya,uv_ids=_indexed_native_quad(shapes[name])
    p=(scene_cm+norm_offset)/100
    assert np.array_equal(faces,patch['quads']) and np.array_equal(faces,saved['quads']) and np.array_equal(uv_ids,saved['uv_ids_per_face'])
    assert np.array_equal(uv_ids,faces) and np.max(np.linalg.norm(p-np.asarray(patch['positions_m']),axis=1))<2e-6
    uv_maya[:,1]=1-uv_maya[:,1]
    assert np.max(np.abs(uv_maya-saved['uvs_gltf']))<2e-6
    texnames=re.findall(r'setAttr\s+"\.(?:ftn|fileTextureName)"\s+-type\s+"string"\s+"([^"]+)";',text)
    assert len(texnames)==2 and len(set(texnames))==2 and all(Path(n).name==n for n in texnames)
    actual_source_png=_glb_image(source,src);textures={(scene.parent/n).read_bytes() for n in texnames}
    assert textures=={actual_source_png,baked}
    raw_len=int.from_bytes(source[12:16],'little');doc=json.loads(source[20:20+raw_len])
    mat=doc['materials'][src['material']];factor=mat.get('pbrMetallicRoughness',{}).get('baseColorFactor',[1]*4)[:3]
    original_image=np.asarray(Image.open(io.BytesIO(actual_source_png)).convert('RGB'))
    baked_image=np.asarray(Image.open(io.BytesIO(baked)).convert('RGB'))
    rows,cols=patch['rows'],patch['columns'];camera=spec['camera']
    view=_project(p,camera)[:,:2];mesh=topology(p,faces,view)
    assert mesh['boundary_cycle_lengths']==[cols,cols] and len(faces)==rows*cols and rows>=2
    assert np.max(np.linalg.norm(view-np.asarray(patch['view_px']),axis=1))<.01
    approved_zone,=[c for c in zones['candidates'] if c['id']=='eye_a'];assert approved_zone['label']=='EYE'
    allowed={i for span in approved_zone['regions'] for i in span['faces']}
    assert {(pid,i) for pid,i in witness['approved_faces']}=={(src['id'],i) for i in allowed}
    assert len(allowed)==len(set(allowed))
    for idx,hit in enumerate(witness['vertex_hits']):
        assert hit['status']=='HIT' and hit['evidence']
        for e in hit['evidence']:
            face=e['face'];b=np.array(e['barycentric'])
            assert e['part']==src['id'] and face in allowed and min(b)>=-1e-10 and abs(b.sum()-1)<1e-10
            observed=b@src_xyz[src_fs[face]]
            assert np.linalg.norm(observed-p[idx])<2e-6
    curve,=[c for c in guide['curves'] if c['id']=='eye_a']
    cvs=np.asarray(curve['cvs_m']);n=len(cvs);parameters=np.asarray(patch['column_parameters'])
    assert len(parameters)==cols and np.all(np.diff(parameters)>0) and 0<=parameters[0]<parameters[-1]<n
    reference=np.stack([de_boor(np.r_[cvs,cvs[:3]],3,np.arange(-2,n+3),t) for t in parameters])
    center=p.reshape(rows+1,cols,3)[rows//2];center_error=float(np.linalg.norm(center-reference,axis=1).max())
    assert center_error<=.0005 and np.max(np.linalg.norm(_project(center,camera)[:,:2]-_project(reference,camera)[:,:2],axis=1))<.01
    target=SurfaceReference(src_xyz,src_fs,camera,two_sided=mat.get('doubleSided',False),reflected=src['is_reflected'])
    native_tris=np.array(saved['triangles_by_quad'],int).reshape(-1,3)
    assert native_tris.shape==(2*len(faces),3)
    native_choice=[]
    for q,ts in zip(faces,native_tris.reshape(-1,2,3)):
        shared=set(map(int,ts[0]))&set(map(int,ts[1]))
        assert set(q)==set(ts.ravel()) and (shared==set(q[[0,2]]) or shared==set(q[[1,3]]))
        native_choice.append('02' if shared==set(q[[0,2]]) else '13')
    direction=np.asarray(target.source_direction)
    facet_normals=_unit(np.cross(p[native_tris[:,1]]-p[native_tris[:,0]],p[native_tris[:,2]]-p[native_tris[:,0]]))
    assert np.min(facet_normals@direction)>0
    maya_normals=np.asarray(saved['normals'])
    assert np.max(np.abs(np.linalg.norm(maya_normals,axis=1)-1))<1e-4
    face_normals=np.asarray(saved['geometric_face_normals'])
    dots=np.sum(maya_normals[np.asarray(saved['corner_normal_ids'])]*face_normals[:,None,:],axis=2)
    assert np.min(dots)>0 and abs(dots.min()-saved['minimum_corner_face_normal_dot'])<1e-6
    both=np.vstack((faces[:,[0,1,2]],faces[:,[0,2,3]],faces[:,[0,1,3]],faces[:,[1,2,3]]))
    every=target.bounds(p,both,allowed);chosen,frags=target.bounds(p,native_tris,allowed,with_fragments=True)
    for metrics in (every,chosen):
        assert metrics['fraction_approved_front']>=1-2e-7 and metrics['maximum_uncovered_triangle_area_px2']<2e-5
        assert metrics['analytic_max_ray_distance_mm']<=.50001 and metrics['minimum_visible_normal_dot']>0
        assert metrics['normal_area_p95_deg']<=35.01 and metrics['normal_worst_deg']<=75.01
    sample=np.einsum('tk,fki->fti',_tri_grid(8),p[native_tris]).reshape(-1,3)
    observed=_true_distance(sample,src_xyz[src_fs[sorted(allowed)]])*1000
    assert observed.max()<=chosen['analytic_max_ray_distance_mm']+1e-5
    raw_distance=cKDTree(src_xyz).query(p)[0]
    new_count=int(np.sum(raw_distance>2e-6));assert new_count>.9*len(p)
    uv=check_chart_in(target,source_uv,original_image,view,faces,uv_maya,patch['uv_chart'],baked_image,allowed,cols,source_factor=factor)
    value=uv['subtexel_interiors']
    assert value['mean_channel_error']<=3 and value['p95_peak']<=12 and value['p99_peak']<=32
    cmp=_comparisons(camera,frags,src_xyz[src_fs],p[native_tris])
    return {'schema':'eyelid-independent-saved-copy/v1','private_hash_bindings_verified':True,'relocated_reopen_distinct_process':True,
        'source_mesh':original_mesh,'base_nurbs_curves_preserved':3,'source_texture_bytes_preserved':True,'bake_bytes_preserved':True,
        'source_color_size_px':list(original_image.shape[:2][::-1]),'baked_color_size_px':list(baked_image.shape[:2][::-1]),
        'separate_patch':True,'stitched':False,'mirrored':False,'approved_input_faces':len(allowed),'quad_bands':rows,'columns':cols,
        'new_vertices_over_2_microns_from_any_original':new_count,
        'new_vertices_over_10_microns_from_any_original':int(np.sum(raw_distance>1e-5)),
        'nearest_original_vertex_min_mm':float(raw_distance.min()*1000),
        'max_native_center_guide_distance_mm':center_error*1000,
        'topology':mesh,'flow_spacing':shape_spacing(p,view,rows,cols),'both_diagonals':every,'native_diagonals':chosen,
        'native_face_corner_minimum_smooth_geometric_normal_dot':float(dots.min()),
        'shortest_distance_probe_count':len(sample),'largest_sampled_true_surface_distance_mm':float(observed.max()),
        'native_diagonal_counts':{
            '02':native_choice.count('02'),'13':native_choice.count('13')},'texture_comparison':uv,'independent_views':cmp}


if __name__=='__main__':
    import argparse
    if not __debug__:
        raise SystemExit('Run without -O to enable the independent audit checks.')
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('scene','source_glb','base_scene','guide_file','seed_file','patch_folder','build_path','verify_path','approval_file'):
        parser.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    parser.add_argument('--archive',type=Path)
    parser.add_argument('--comparison',type=Path)
    args=vars(parser.parse_args())
    archive=args.pop('archive');comparison=args.pop('comparison')
    if (archive is None)!=(comparison is None):parser.error('Supply archive and comparison together.')
    result=audit(**args)
    if archive is not None:delivery_files(result,args['scene'],archive,comparison)
    print(json.dumps(result,indent=2,sort_keys=True))

