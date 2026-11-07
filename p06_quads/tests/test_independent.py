"""Independent P06C.1 controls. All unit geometry and images are owned synthetic fixtures."""
import io
import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

PACKAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PACKAGE.parent))
from p06.colors import BaseColor
from p06.projection import Camera
from p06_guides.surface import RaySurface
from p06_quads.review.oracle import SurfaceReference,image_sample,topology
from p06_quads.strip import assess_facets,validate_annulus


def ring(rows=4,cols=24):
    t=np.arange(cols)*math.tau/cols
    u=np.column_stack((np.cos(t),np.sin(t)))
    xy=np.vstack([r*u for r in np.linspace(9,20,rows+1)])+[32,32]
    xyz=np.column_stack(((xy[:,0]-32)/1000,(32-xy[:,1])/1000,np.zeros(len(xy))))
    faces=[]
    for r in range(rows):
        for j in range(cols):
            k=(j+1)%cols
            faces.append([r*cols+j,r*cols+k,(r+1)*cols+k,(r+1)*cols+j])
    return xyz,np.asarray(faces),xy


def pmesh(pid,points,faces):
    return {'id':pid,'material':None,'positions':np.asarray(points,float).tolist(),
            'triangles':np.asarray(faces,int).tolist(),'uvs':None,'normals':None,'is_reflected':False}


class IndependentTopology(unittest.TestCase):
    def test_two_cycles_connected_winding_and_vertex_fans_under_arbitrary_index_names(self):
        points,faces,xy=ring()
        order=np.random.default_rng(12).permutation(len(points))
        remap=np.argsort(order)
        stats=topology(points[order],remap[faces],xy[order])
        self.assertEqual((stats['vertices'],stats['quads'],stats['boundary_cycle_lengths']),(120,96,[24,24]))
        self.assertEqual((stats['valence_3'],stats['valence_4']),(48,72))
        candidate=validate_annulus(points,faces,xy,4,24,np.array([32,32]))
        self.assertEqual(candidate['nonmanifold_edges'],0)

    def test_bad_face_order_branch_radial_fold_and_double_winding(self):
        p,f,xy=ring()
        cases=[]
        wrong=f.copy();wrong[0]=wrong[0][::-1];cases.append((p,wrong,xy))
        duplicate=f.copy();duplicate[-1]=duplicate[0];cases.append((p,duplicate,xy))
        fold=xy.copy();fold[[0,1]]=fold[[1,0]];cases.append((p,f,fold))
        double=xy.copy()
        for j in range(len(p)):
            delta=xy[j]-32;theta=math.atan2(delta[1],delta[0])
            double[j]=32+np.linalg.norm(delta)*np.array([math.cos(2*theta),math.sin(2*theta)])
        cases.append((p,f,double))
        for xyz,faces,projection in cases:
            with self.subTest(face=faces[0].tolist()),self.assertRaises(ValueError):
                topology(xyz,faces,projection)
            with self.assertRaises(ValueError):
                validate_annulus(xyz,faces,projection,4,24,np.array([32,32]))


class IndependentFacetAudit(unittest.TestCase):
    def setUp(self):
        self.cam=Camera('+Z',(-.001,-.001,.001,.001),96,96)
        self.materials={None:BaseColor(double_sided=True)}
        self.quad=np.array([[0,1,2,3]])
        self.base=np.array([[-.00015,-.00015,0],[.00015,-.00015,0],[.00015,.00015,0],[-.00015,.00015,0]])
        self.indices=np.array([[0,1,2],[0,2,3]])

    def independent(self,positions,faces,quads,patch,allowed):
        c={'direction':'+Z','bounds':self.cam.bounds,'width':self.cam.width,'height':self.cam.height}
        ref=SurfaceReference(positions,faces,c)
        ts=np.vstack((quads[:,[0,1,2]],quads[:,[0,2,3]],quads[:,[0,1,3]],quads[:,[1,2,3]]))
        return ref.bounds(patch,ts,set(allowed))

    def test_center_ridge_touches_all_four_vertices_but_bad_interior(self):
        source=np.vstack((self.base,[0,0,.0008]))
        faces=np.array([[i,(i+1)%4,4] for i in range(4)])
        p=pmesh('n0:m0:p0',source,faces);allowed={(p['id'],i) for i in range(4)}
        exact=self.independent(source,faces,self.quad,self.base,range(4))
        actual=assess_facets(RaySurface([p],self.materials,self.cam),allowed,self.base,self.quad)['metrics']
        self.assertAlmostEqual(exact['analytic_max_ray_distance_mm'],.8,places=8)
        self.assertAlmostEqual(actual['max_surface_depth_error_m']*1000,.8,places=8)
        self.assertEqual(actual['uncovered_facets'],0)

    def test_close_but_opposite_visible_surface_normals_fail_the_normal_gate(self):
        patch=self.base.copy();patch[:,0]*=.25;patch[:,2]=5*patch[:,0]
        source=patch.copy();source[:,2]=-5*source[:,0]
        p=pmesh('n0:m0:p0',source,self.indices);allowed={(p['id'],0),(p['id'],1)}
        oracle=self.independent(source,self.indices,self.quad,patch,(0,1))
        actual=assess_facets(RaySurface([p],self.materials,self.cam),allowed,patch,self.quad)['metrics']
        self.assertLess(actual['max_surface_depth_error_m'],.0005)
        self.assertLess(oracle['minimum_visible_normal_dot'],0)
        expected=math.degrees(math.acos(-24/26))
        self.assertAlmostEqual(oracle['normal_area_p95_deg'],expected,places=7)
        self.assertAlmostEqual(actual['normal_angle_area_p95_deg'],expected,places=6)

    def test_subpixel_foreign_occluder_and_stacked_duplicate_coverage(self):
        little=np.array([[.000017,.000023,.0002],[.000023,.000024,.0002],[.000019,.00003,.0002]])
        source=np.vstack((self.base,little));faces=np.vstack((self.indices,[4,5,6]))
        p=pmesh('n0:m0:p0',source,faces);allowed={(p['id'],0),(p['id'],1)}
        ref=self.independent(source,faces,self.quad,self.base,(0,1))
        m=assess_facets(RaySurface([p],self.materials,self.cam),allowed,self.base,self.quad)['metrics']
        self.assertGreater(m['uncovered_facets'],0)
        self.assertGreater(m['unapproved_occluding_approved_area_px2'],0)
        self.assertLess(ref['fraction_approved_front'],.99999)
        self.assertAlmostEqual(ref['fraction_approved_front'],m['visible_approved_area_px2']/m['tested_area_px2'],places=8)
        duplicate=pmesh('n1:m1:p0',self.base,self.indices)
        m=assess_facets(RaySurface([p,duplicate],self.materials,self.cam),allowed,self.base,self.quad)['metrics']
        self.assertGreater(m['uncovered_facets'],0)


class IndependentStrip(unittest.TestCase):
    def test_build_creates_new_closed_topology_from_reviewed_guide_and_holds_on_broken_ring(self):
        from p06.projection import render
        from p06_quads.strip import build_strip
        cam=Camera('+Z',(-.032,-.032,.032,.032),64,64)
        points=np.array([[-.03081,-.031,0],[.031,-.031,0],[.03117,.031,0],[-.031,.031,0]])
        faces=np.array([[0,1,2],[0,2,3]])
        part=pmesh('n0:m0:p0',points,faces);mat={None:BaseColor(double_sided=True)}
        raster=render([part],mat,cam)
        ts=np.arange(32)*math.tau/32
        contour=lambda radius:(32+np.column_stack((np.cos(ts),np.sin(ts)))*radius).tolist()
        mark={'id':'eye_a','polygon':contour(25),'holes':[contour(9)]}
        a=np.arange(12)*math.tau/12
        curve={'id':'eye_a','degree':3,'form':'periodic',
               'cvs_m':np.column_stack((.017*np.cos(a),-.017*np.sin(a),np.zeros_like(a))).tolist()}
        allowed={(part['id'],0),(part['id'],1)}
        result=build_strip([part],mat,cam,raster,mark,curve,allowed)
        out=np.array(result['positions_m']);quads=np.array(result['quads']);proj=np.array(result['view_px'])
        metrics=topology(out,quads,proj)
        self.assertEqual(metrics['euler_characteristic'],0)
        self.assertEqual(metrics['quads'],result['rows']*result['columns'])
        self.assertGreater(result['rows'],1)
        for v in out:
            self.assertGreater(np.linalg.norm(points-v,axis=1).min(),.001)
        self.assertAlmostEqual(result['metrics']['max_surface_depth_error_m'],0)
        with self.assertRaisesRegex(ValueError,'HOLD_'):
            build_strip([part],mat,cam,raster,mark,curve,{(part['id'],0)})


class IndependentTexture(unittest.TestCase):
    def test_srgb_center_filter_and_asymmetric_orientation(self):
        tex=np.array([[[255,0,0],[0,255,0]],[[0,0,255],[255,255,255]]],np.uint8)
        sampled=image_sample(tex,[[.25,.25],[.75,.25],[.25,.75],[.75,.75],[.5,.5]],repeat=False)
        np.testing.assert_allclose(sampled[:4],tex.reshape(-1,3),atol=1e-7)
        np.testing.assert_allclose(sampled[4],np.full(3,187.51603),atol=.01)
        wrapped=image_sample(tex,[[1.25,-.75]],repeat=True)
        np.testing.assert_allclose(wrapped[0],[255,0,0],atol=1e-7)

    def test_bake_reconstructs_source_uv_seam_and_chart_orientation(self):
        from p06_quads.bake import bake
        from p06_quads.review.oracle import check_chart_in
        from p06_guides.surface import RaySurface
        p,q,xy=ring(2,24)
        source=np.array([[-.031,-.031,0],[.031,-.031,0],[.031,.031,0],
                         [-.031,-.031,0],[.031,.031,0],[-.031,.031,0]])
        faces=np.arange(6).reshape(2,3);part=pmesh("n0:m0:p0",source,faces)
        y,x=np.mgrid[0:48,0:48]
        tex=np.stack((4*x+y,3*y+2*x,2*x+y),axis=-1).astype(np.uint8)
        suv=np.column_stack((.12+(.032+source[:,0])/.064*.7,.12+(.032-source[:,1])/.064*.7))
        suv[3:,0]+=.023
        part.update(material=0,uvs=suv.tolist())
        materials={0:BaseColor(texture=tex,double_sided=True)}
        cam=Camera('+Z',(-.032,-.032,.032,.032),64,64)
        allowed={(part['id'],0),(part['id'],1)}
        uvs,chart,raw,_=bake([part],materials,cam,RaySurface([part],materials,cam),allowed,p,q,resolution=256)
        baked=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))
        camera={'direction':'+Z','width':64,'height':64,'bounds':cam.bounds}
        reference=SurfaceReference(source,faces,camera)
        result=check_chart_in(reference,suv,tex,xy,q,np.asarray(uvs),chart,baked,{0,1},24)
        self.assertGreater(result['near_source_uv_seam']['probes'],0)
        self.assertEqual(result['active_source_faces_with_uv_seam'],2)
        self.assertLessEqual(result['subtexel_interiors']['p95_peak'],3)
        with self.assertRaisesRegex(ValueError,'UV mapping'):
            bad=np.array(uvs);bad[:,1]=1-bad[:,1]
            check_chart_in(reference,suv,tex,xy,q,bad,chart,baked,{0,1},24)


def bound_fixture():
    from p05.seal import encode,sha
    from p06_quads.job import INPUT_MIB,prerequisite
    pins={key:sha(key.encode()) for key in INPUT_MIB}
    gp=prerequisite();pos=ring(1,8)[0][:8].tolist()
    placement={'mode':'source_world','normalization_offset_cm':[0.,0.,0.]}
    snapshot={'source_glb_sha256':pins['source_glb']}; ss=sha(encode(snapshot))
    rid='n0:m0:p0:c0'; camera={'direction':'+Z','bounds':[-1,-1,1,1],'width':64,'height':64}
    scopes=[{'region':rid,'faces':[2,4]}]
    label={'id':'eye_a','label':'EYE','regions':scopes}
    g={'id':'eye_a','cvs_m':pos,'degree':3,'form':'periodic','verification':{'winding':1,'approved_faces':2,
       'continuous_one_sided_distance_upper_m':.0001,'max_sample_m':.00008}}
    n={'id':'eye_a','degree':3,'form':'periodic','editable':True,'spans':8,'domain':[0,8],'knots':list(range(-2,11)),
       'cvs_m':pos+pos[:3]}
    sem={'schema':'semantic-plan/v1','status':'ARTIST_DECISIONS_RECORDED','analysis_sha256':pins['analysis'],
         'maps_sha256':pins['maps'],'snapshot_sha256':ss,'decisions_sha256':sha(b'choices'),'regions':[
             {**scopes[0],'label':'EYE','decision':'confirm','loops':['eye_loop'],'protect':False,'intentional_asymmetry':False}]}
    region={'id':rid,'confirmed_areas':[{'face_indices':[2,4],'label':'EYE','requested_loops':['eye_loop'],
                                         'protect':False,'intentional_asymmetry':False}]}
    return {
        'guides':{'schema':'facial-guide-curves/v1','scope':'COPY_GUIDES_ONLY','status':'GUIDES_VERIFIED',
                  'module_pins':gp,'source_sha256':pins['source_glb'],'proposal_sha256':pins['proposal'],
                  'sheet_sha256':pins['sheet_manifest'],'witnesses_sha256':pins['guide_witnesses'],
                  'semantic_plan_sha256':pins['semantic_plan'],'snapshot_sha256':ss,'maya_placement':placement,
                  'review_camera':camera,'curves':[g]},
        'native_readback':{'schema':'facial-guide-maya-native/v1','mode':'verify','maya_api':20260300,
                'scene_sha256':pins['native_scene'],'guide_sha256':pins['guides'],'source_sha256':pins['source_glb'],
                'proposal_sha256':pins['proposal'],'mesh':{'resolved_in_package':True,'texture_sha256':pins['original_texture']},
                'maya_placement':placement,'curves':[n]},
        'semantic_plan':sem,'guide_manifest':{'schema':'facial-guide-job/v1','files':{
            'source.glb':pins['source_glb'],'guides.json':pins['guides'],'witnesses.json':pins['guide_witnesses']}},
        'maps':{'snapshot_sha256':ss,'regions':{rid:{'part':'n0:m0:p0'}}},
        'analysis':{'schema':'semantic-analysis/v1','snapshot':snapshot,'snapshot_sha256':ss,'maps_sha256':pins['maps']},
        'sheet_manifest':{'schema':'facial-review-artifacts/v1','files':{'proposals.json':pins['candidates']}},
        'candidates':{'schema':'facial-review-proposals/v1','source_glb_sha256':pins['source_glb'],
          'analysis_sha256':pins['analysis'],'snapshot_sha256':ss,'seeds_sha256':pins['seeds'],'candidates':[label]},
        'seeds':{'camera':camera,'analysis_sha256':pins['analysis'],'snapshot_sha256':ss,'marks':[{'id':'eye_a','label':'EYE'}]},
        'sheet_receipt':{'schema':'facial-review-receipt/v1','sheet_manifest_sha256':pins['sheet_manifest'],
              'semantic_plan_sha256':pins['semantic_plan'],'decisions_sha256':sem['decisions_sha256'],'seeds_sha256':pins['seeds']},
        'proposal':{'schema':'retopo-plan/v1','status':'PROPOSAL_REVIEW_REQUIRED','snapshot':snapshot,
             'authorizes_execution':False,'regions':[region],'input_pins':{'semantic_plan_sha256':pins['semantic_plan'],
              'analysis_sha256':pins['analysis'],'maps_sha256':pins['maps'],'source_glb_sha256':pins['source_glb'],
              'decisions_sha256':sem['decisions_sha256']}}},pins


class IndependentBinding(unittest.TestCase):
    def test_valid_scope_and_native_or_decision_substitution(self):
        import copy
        from p06_quads.job import bind
        clean,pins=bound_fixture()
        _,_,accepted=bind(clean,pins)
        self.assertEqual(accepted,{('n0:m0:p0',2),('n0:m0:p0',4)})
        def foreign(data):data['semantic_plan']['regions'][0]['region']='n1:m0:p0:c0'
        def protected(data):data['semantic_plan']['regions'][0]['protect']=True
        def wrong_eye(data):data['guides']['curves'][0]['id']='eye_b'
        def wrong_source(data):data['guides']['source_sha256']='0'*64
        def wrong_form(data):data['native_readback']['curves'][0]['form']='open'
        def wrong_knots(data):data['native_readback']['curves'][0]['knots'][2]=.132
        def wrong_tail(data):data['native_readback']['curves'][0]['cvs_m'][-1]=[9,7,3]
        def short(data):data['native_readback']['curves'][0]['cvs_m']=data['native_readback']['curves'][0]['cvs_m'][:8]
        def negative(data):data['guides']['curves'][0]['verification']['continuous_one_sided_distance_upper_m']=-.1
        for mutate in (foreign,protected,wrong_eye,wrong_source,wrong_form,wrong_knots,wrong_tail,short,negative):
            d=copy.deepcopy(clean);mutate(d)
            with self.subTest(mutation=mutate.__name__),self.assertRaises(ValueError):
                bind(d,pins)

    def test_no_implicit_other_eye_execution_request(self):
        import subprocess
        from tempfile import TemporaryDirectory
        from p05.seal import sha
        from p06_quads.job import read_request
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'request.json';p.write_text(json.dumps({'schema':'quad-authoring-request/v1','feature':'eye_b','inputs':{}}))
            with self.assertRaisesRegex(ValueError,'HOLD_FEATURE'):
                read_request(p,sha(p.read_bytes()))
            with self.assertRaisesRegex(ValueError,'HOLD_REQUEST_PIN'):
                read_request(p,'0'*64)
            out=Path(tmp)/'out';out.mkdir()
            cli=subprocess.run([sys.executable,'-B','-m','p06_quads','--request',str(p),
                                '--request-sha',sha(p.read_bytes()),'--out',str(out)],
                               cwd=PACKAGE.parent,capture_output=True,text=True,check=False,timeout=20)
            self.assertEqual(cli.returncode,2)
            self.assertEqual(json.loads(cli.stderr),{'status':'HOLD','reason':'HOLD_FEATURE'})
            self.assertEqual(list(out.iterdir()),[])


class IndependentViews(unittest.TestCase):
    def test_empty_masks_and_true_occlusion_are_explicit(self):
        from p06_quads.views import boundary_error,compare
        empty=np.zeros((9,9),bool);one=empty.copy();one[4,4]=True
        self.assertEqual(boundary_error(empty,empty,.0003)['status'],'EDGE_ON_OR_SUBPIXEL')
        missing=boundary_error(empty,one,.0003)
        self.assertEqual(missing['status'],'ONE_MASK_EMPTY')
        self.assertIsNone(missing['bidirectional_boundary_max_mm'])
        pts=np.array([[0,-1,-1],[0,-1,1],[0,1,1],[0,1,-1]],float)
        t=[[0,1,2],[0,2,3]]
        source=pmesh('n0:m0:p0',pts,t)
        occluder=pmesh('n1:m1:p0',pts*[1,2,2]+[.3,0,0],t)
        cold={'positions_m':pts.tolist(),'quads':[[0,1,2,3]],'triangles_by_quad':[t],
              'uvs_gltf':[[0,0],[1,0],[1,1],[0,1]]}
        _,records=compare([source,occluder],{None:BaseColor(double_sided=True)},
            {(source['id'],0),(source['id'],1)},cold,np.ones((8,8,3),np.uint8)*128,
            [{'source_m':pts.tolist()}],size=(96,72))
        front,_,profile=records['views']
        self.assertEqual(front['context_visibility'],'OCCLUDED')
        self.assertEqual(front['patch_visible_pixels_in_context'],0)
        self.assertEqual(profile['context_visibility'],'EDGE_ON_OR_SUBPIXEL')
        self.assertIsNone(profile['visible_fraction_of_projected_patch'])


