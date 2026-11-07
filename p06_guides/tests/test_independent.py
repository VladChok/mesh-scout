"""Independent source and curve checks. Inputs are synthetic unless an isolated native audit is explicitly invoked."""
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

GUIDES=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(GUIDES.parent))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def de_boor(cvs,degree,compact_knots,t):
    """Evaluate the recorded nonrational Maya curve with generic knot insertion."""
    cvs=np.asarray(cvs,dtype=float)
    compact=np.asarray(compact_knots,dtype=float)
    if len(compact)!=len(cvs)+degree-1 or np.any(np.diff(compact)<0):
        raise ValueError("invalid knot count/order")
    knots=np.r_[2*compact[0]-compact[1],compact,2*compact[-1]-compact[-2]]
    if not knots[degree]<=t<=knots[len(cvs)]:
        raise ValueError("outside curve domain")
    span=min(len(cvs)-1,int(np.searchsorted(knots,t,side="right")-1))
    work=cvs[span-degree:span+1].copy()
    for level in range(1,degree+1):
        for j in range(degree,level-1,-1):
            i=span-degree+j
            den=knots[i+degree-level+1]-knots[i]
            alpha=(t-knots[i])/den if den else 0.0
            work[j]=(1-alpha)*work[j-1]+alpha*work[j]
    return work[degree]


def periodic_oracle(cvs,steps):
    """Cyclic compact CVs as stored with a degree-three uniform Maya knot convention."""
    unique=np.asarray(cvs,dtype=float)
    full=np.concatenate((unique,unique[:3]),axis=0)
    knots=np.arange(-2,len(unique)+3)
    return np.stack([de_boor(full,3,knots,u) for u in np.arange(steps*len(unique))/steps])


def triangle_distances(points,triangles):
    """Minimum true Euclidean distance to the given closed triangle soup."""
    triangles=np.asarray(triangles,dtype=float)
    if np.ndim(triangles)!=3 or triangles.shape[1:]!=(3,3) or not len(triangles):
        raise ValueError("no target triangle surface")
    a,b,c=triangles[:,0],triangles[:,1],triangles[:,2]
    ab,ac=b-a,c-a
    normal=np.cross(ab,ac)
    nn=np.einsum("ij,ij->i",normal,normal)
    distances=[]
    for chunk in np.array_split(np.asarray(points,dtype=float),max(1,(len(points)+63)//64)):
        p=chunk[:,None,:]
        delta=p-a
        height=np.einsum("bfi,fi->bf",delta,normal)
        projection=p-height[:,:,None]*normal/np.where(nn,nn,1)[None,:,None]
        def halfspace(u,v):
            return np.einsum("bfi,fi->bf",np.cross(v-u,projection-u),normal)
        inside=(nn[None,:]>0) & (halfspace(a,b)>=-1e-18)&(halfspace(b,c)>=-1e-18)&(halfspace(c,a)>=-1e-18)
        d2=np.where(inside,height*height/np.where(nn,nn,1),np.inf)
        for u,v in ((a,b),(b,c),(c,a)):
            edge=v-u
            den=np.einsum("fi,fi->f",edge,edge)
            alpha=np.clip(np.einsum("bfi,fi->bf",p-u,edge)/np.where(den,den,1),0,1)
            diff=(p-u)-alpha[:,:,None]*edge
            d2=np.minimum(d2,np.einsum("bfi,bfi->bf",diff,diff))
        distances.extend(np.sqrt(d2.min(axis=1)).tolist())
    return np.asarray(distances)


def winding(polygon,origin):
    shifted=np.asarray(polygon,dtype=float)-np.asarray(origin)
    previous=np.roll(shifted,1,axis=0)
    cross=previous[:,0]*shifted[:,1]-previous[:,1]*shifted[:,0]
    dot=(previous*shifted).sum(axis=1)
    return float(np.arctan2(cross,dot).sum()/(2*math.pi))


def cyclic_resample(samples,n):
    path=np.asarray(samples,dtype=float)
    closed=np.concatenate([path,path[:1]])
    lengths=np.r_[0,np.cumsum(np.linalg.norm(np.diff(closed,axis=0),axis=1))]
    if lengths[-1]<=0 or np.any(np.diff(lengths)<=0):
        raise ValueError("degenerate loop")
    grid=np.arange(n)/n*lengths[-1]
    return np.column_stack([np.interp(grid,lengths,closed[:,i]) for i in range(path.shape[1])])


from p06.projection import Camera
from p06.colors import BaseColor
from p06_guides.surface import RaySurface, evaluate_periodic, fit_periodic, verify_periodic


def mesh(pid,points,triangles):
    return {"id":pid,"positions":[tuple(p) for p in points],"triangles":[tuple(t) for t in triangles],
            "material":None,"uvs":None,"normals":None,"is_reflected":False}


def surface(parts):
    return RaySurface(parts,{None:BaseColor(double_sided=True)},Camera("+Z",(-5,-5,5,5),200,200))


def pixel(x,y):
    return ((x+5)*20,(5-y)*20)


def ring(n=12,z=0.):
    t=np.arange(n)*2*math.pi/n
    return np.column_stack((np.cos(t),.6*np.sin(t),np.full(n,z)))


class IndependentSpline(unittest.TestCase):
    def test_generic_de_boor_rational_free_native_basis_matches_production(self):
        cvs=np.array([(0.,-.008,.002),(.005,-.004,.003),(.01,.003,-.002),(.002,.008,.001),
                      (-.007,.005,.002),(-.01,-.003,-.006),(-.004,-.01,.003)])
        n=len(cvs); full=np.r_[cvs,cvs[:3]]; native_knots=np.arange(-2,n+3)
        t=np.array([0,.001,.33,1,1.43,2.50,3.13,4.87,5.29,6.5,n-1e-8,n])
        true=np.stack([de_boor(full,3,native_knots,v) for v in t])
        actual=evaluate_periodic(cvs,t)
        np.testing.assert_allclose(actual,true,atol=1e-13,rtol=1e-11)
        h=1e-4
        for param in (0.,.23,1.,3.17,n-1e-4):
            at=lambda u: de_boor(full,3,native_knots,u%n)
            d1=(at(param-2*h)-8*at(param-h)+8*at(param+h)-at(param+2*h))/(12*h)
            d2=(at(param+h)-2*at(param)+at(param-h))/(h*h)
            np.testing.assert_allclose(evaluate_periodic(cvs,[param],derivative=1)[0],d1,rtol=1e-6,atol=1e-9)
            np.testing.assert_allclose(evaluate_periodic(cvs,[param],derivative=2)[0],d2,rtol=1e-3,atol=1e-6)
        np.testing.assert_allclose(actual[0],actual[-1],atol=1e-14)

    def test_known_periodic_data_refits_its_control_net(self):
        cvs=ring(12)*.02
        target=periodic_oracle(cvs,8)
        n=len(cvs)
        result=fit_periodic(target,n,parameters=np.arange(len(target))/8,regularization=0)
        np.testing.assert_allclose(result,cvs,rtol=1e-7,atol=1e-9)
        true=periodic_oracle(result,64)
        self.assertAlmostEqual(abs(winding(true[:,:2],(0,0))),1.)
        self.assertGreater(np.min(np.linalg.norm(true[:,:2],axis=1)),.008)

    def test_sampled_distance_against_planar_oracle_and_off_surface_rejection(self):
        p=mesh("n0:m0:p0",[(-4,-3,0),(4,-3,0),(0,4,0)],[(0,1,2)])
        s=surface([p]); approved={(p["id"],0)}
        good=ring(12,0.)
        self.assertEqual(verify_periodic(s,good,approved,samples_per_span=16,max_distance_m=1e-6)["status"],"PASS")
        lifted=ring(12,.001)
        report=verify_periodic(s,lifted,approved,samples_per_span=16,max_distance_m=.0005)
        self.assertEqual(report["status"],"HOLD")
        actual=triangle_distances(periodic_oracle(lifted,64),[p['positions']])
        np.testing.assert_allclose(actual,.001,rtol=1e-10,atol=1e-12)


class IndependentVisibility(unittest.TestCase):
    def test_exact_continuous_ray_barycentric_with_source_face_zero_in_each_part(self):
        coords=[(-2.,-2.),(2.,-2.),(0.,2.)]
        a=mesh("n0:m0:p0",[(x,y,2*x+3*y+.4) for x,y in coords],[(0,1,2)])
        b=mesh("n1:m1:p0",[(x,y,-2) for x,y in coords],[(0,1,2)])
        for order in ([a,b],[b,a]):
            s=surface(order); q=(-.151,.127)
            exact=s.hit(pixel(*q),{(a["id"],0)})
            self.assertEqual(exact["status"],"HIT")
            z=2*q[0]+3*q[1]+.4
            np.testing.assert_allclose(exact["world_m"],[*q,z],atol=1e-12)
            witness,=exact["evidence"]
            self.assertEqual((witness["part"],witness["face"]),(a["id"],0))
            weighted=np.array(witness["barycentric"])@np.array(a["positions"])
            np.testing.assert_allclose(weighted,[*q,z],atol=1e-12)
            self.assertEqual(s.hit(pixel(*q),{(b["id"],0)})["status"],"UNAPPROVED")

    def test_shared_edge_acceptance_requires_both_real_adjacent_faces(self):
        square=mesh("n0:m0:p0",[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[(0,1,2),(0,2,3)])
        s=surface([square]); pid=square["id"]; all_faces={(pid,0),(pid,1)}
        result=s.hit(pixel(.123,.123),all_faces)
        self.assertEqual(result["status"],"HIT")
        self.assertEqual({(e['part'],e['face']) for e in result['evidence']},all_faces)
        self.assertEqual(s.hit(pixel(.123,.123),{(pid,0)})["status"],"UNAPPROVED")
        duplicate=mesh("n1:m1:p0",square["positions"][:3],[(0,1,2)])
        ambiguous=surface([square,duplicate]).hit(pixel(.4,0),all_faces|{(duplicate["id"],0)})
        self.assertEqual(ambiguous["status"],"AMBIGUOUS_DEPTH")

    def test_empty_and_disconnected_regions_cannot_make_a_full_verified_ring(self):
        a=mesh("n0:m0:p0",[(-2,-2,0),(-.3,-2,0),(-.3,2,0)],[(0,1,2)])
        b=mesh("n1:m1:p0",[(.3,-2,0),(2,-2,0),(.3,2,0)],[(0,1,2)])
        s=surface([a,b]); approved={(a["id"],0),(b["id"],0)}
        self.assertNotEqual(s.hit(pixel(0,0),approved)["status"],"HIT")
        self.assertEqual(verify_periodic(s,ring(),approved,samples_per_span=32,max_distance_m=.01)["status"],"HOLD")


class IndependentPaths(unittest.TestCase):
    def setUp(self):
        from p06.projection import Raster
        self.raster_type=Raster
        y,x=np.indices((128,128))
        self.radius=np.hypot(x+.5-64,y+.5-64)
        self.inner=(self.radius>16)&(self.radius<23)
        self.outer=(self.radius>30)&(self.radius<46)
        self.bridge=(x>=82)&(x<=101)&(abs(y+.5-64)<1.5)
        def circle(rad):
            ts=np.arange(48)*2*math.pi/48
            return np.column_stack((64+rad*np.cos(ts),64+rad*np.sin(ts))).tolist()
        self.mark={"polygon":circle(48),"holes":[circle(10)]}

    def raster(self,members):
        ids=np.full(self.radius.shape,-1,np.int32)
        refs=[]
        for i,mask in enumerate(members):
            ids[mask]=i
            refs.append(("n0:m0:p0",i))
        return self.raster_type(None,ids,refs,[0]*len(refs),[True]*len(refs)),set(refs)

    def test_single_annular_corridor_has_one_winding_and_known_size(self):
        from p06_guides.path import band_path,pixel_margin

        r,good=self.raster([self.outer])
        trace,center,distance=band_path(r,good,self.mark)
        rads=np.linalg.norm(trace-center,axis=1)
        self.assertGreater(rads.min(),34.)
        self.assertLess(rads.max(),42.)
        self.assertGreater(pixel_margin(distance,trace),4.)
        self.assertAlmostEqual(winding(trace,center),1.)
        with self.assertRaisesRegex(ValueError,"HOLD_APPROVED_SOURCE_FACES"):
            band_path(r,good|{("missing:part",317)},self.mark)

    def test_two_nested_corridors_fail_with_or_without_a_short_bridge(self):
        from p06_guides.path import band_path

        for shape in ([self.inner,self.outer],[self.inner,self.outer,self.bridge]):
            r,good=self.raster(shape)
            with self.subTest(bridged=len(shape)==3),self.assertRaisesRegex(ValueError,"HOLD_"):
                band_path(r,good,self.mark)

    def test_margin_never_overstates_distance_to_viewport_edge(self):
        from scipy import ndimage
        from p06_guides.path import pixel_margin

        mask=np.zeros((12,12),bool);mask[:,2:]=True
        query=np.array([[11.90,5.5]])
        self.assertLessEqual(pixel_margin(ndimage.distance_transform_edt(mask),query),.100000001)

    def test_only_a_verified_shared_approved_edge_can_reconnect_an_ambiguous_pixel_cut(self):
        from p06_guides.path import band_path
        r,good=self.raster([self.outer])
        cut=(np.indices(self.radius.shape)[1]==64)&(np.indices(self.radius.shape)[0]<64)&self.outer
        r.ids[cut]=-2
        for status,seam in (("AMBIGUOUS_DEPTH",False),("UNAPPROVED",True),("HIT",False)):
            with self.subTest(status=status,seam=seam),self.assertRaisesRegex(ValueError,"HOLD_"):
                band_path(r,good,self.mark,surface=SimpleNamespace(hit=lambda *a,**kw:{"status":status,"shared_edge":seam}))
        trace,c,_=band_path(r,good,self.mark,surface=SimpleNamespace(hit=lambda *a,**kw:{"status":"HIT","shared_edge":True}))
        self.assertAlmostEqual(winding(trace,c),1.)


class IndependentFittedGuide(unittest.TestCase):
    def test_continuous_winding_certificate_and_inner_turn_rejection(self):
        from p06_guides.fit import simple_periodic_outline
        t=2*math.pi*np.arange(18)/18
        xy=np.column_stack((35*np.cos(t),17*np.sin(t)))
        proof=simple_periodic_outline(xy,np.zeros(2))
        n=len(xy);full=np.r_[xy,xy[:3]];knots=np.arange(-2,n+3)
        for u in (np.arange(n*20)+.5)/20:
            dt=1e-5
            value=de_boor(full,3,knots,u)
            velocity=(de_boor(full,3,knots,u+dt)-de_boor(full,3,knots,u-dt))/(2*dt)
            exact=value[0]*velocity[1]-value[1]*velocity[0]
            self.assertGreaterEqual(exact+1e-7,proof["positive_angular_cross_lower_px2_per_span"])
        self.assertEqual(proof["winding"],1)
        self.assertIsNone(simple_periodic_outline(xy[::-1],np.zeros(2)))
        twice=np.column_stack((35*np.cos(2*t),17*np.sin(2*t)))
        self.assertIsNone(simple_periodic_outline(twice,np.zeros(2)))

    def test_curved_approved_surface_meets_reported_distance_and_encloses_exclusion(self):
        from p06.projection import pick,render
        from p06_guides.fit import fit_band
        from p06_guides.surface import RaySurface

        camera=Camera("+Z",(-.02,-.02,.02,.02),128,128)
        points=[];faces=[]
        cells=28
        for j in range(cells+1):
            for i in range(cells+1):
                x=-.02037+i*.041/cells
                y=-.02013+j*.041/cells
                points.append((x,y,.3+2.3*x*x+.65*y*y+.17*x*y))
        for j in range(cells):
            for i in range(cells):
                a=j*(cells+1)+i;b=a+1;d=a+cells+1;c=d+1
                faces.extend([(a,b,c),(a,c,d)])
        p=mesh("n0:m0:p0",points,faces)
        mats={None:BaseColor(double_sided=True)}
        scene=RaySurface([p],mats,camera)
        raster=render([p],mats,camera)
        angles=np.arange(48)*2*math.pi/48
        def oval(a,b):
            return np.column_stack((64+a*np.cos(angles),64+b*np.sin(angles))).tolist()
        mark={"id":"eye_a","polygon":oval(46.,35.),"holes":[oval(21.,12.)]}
        selected=pick(raster,mark["polygon"],holes=mark["holes"])
        self.assertGreater(len(selected),30)
        fitted=fit_band(scene,camera,raster,mark,selected,max_distance_m=.00050)
        self.assertEqual(fitted["degree"],3)
        self.assertEqual(fitted["form"],"periodic")
        cvs=np.asarray(fitted["cvs_m"])
        sample=periodic_oracle(cvs,256)
        triangles=np.asarray(points)[np.asarray([faces[i] for _,i in sorted(selected)])]
        measured=triangle_distances(sample,triangles)
        maximum=fitted["verification"]["continuous_one_sided_distance_upper_m"]
        self.assertLessEqual(measured.max(),maximum+1e-10)
        self.assertLessEqual(maximum,.00050)
        projected=camera.project(sample)
        self.assertAlmostEqual(winding(projected[:,:2],(64,64)),1.,places=9)
        self.assertGreater(np.min(np.linalg.norm((projected[:,:2]-64)/[21,12],axis=1)),1.)
        self.assertLess(np.max(np.linalg.norm((projected[:,:2]-64)/[46,35],axis=1)),1.)
        for witness in fitted["witnesses"]:
            for ref in witness["evidence"]:
                self.assertIn((ref["part"],ref["face"]),selected)


class IndependentNativeInputs(unittest.TestCase):
    def setUp(self):
        from p06_guides.tests.test_maya_scene_input import fixture
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.raw,self.docs,self.png=fixture()
        self.source=self.root/"owned.glb";self.source.write_bytes(self.raw)
        self.guide=self.root/"guide.json"

    def read(self,doc,*,source_sha=None,guide_sha=None):
        from p06_guides.maya_scene import inputs
        self.guide.write_text(json.dumps(doc),encoding="utf8")
        return inputs(SimpleNamespace(glb=self.source,guides=self.guide,source_sha=source_sha or sha(self.source.read_bytes()),
                                      guide_sha=guide_sha or sha(self.guide.read_bytes())))

    def test_independently_pinned_other_valid_glb_does_not_match_original_guide(self):
        import struct
        n=struct.unpack_from("<I",self.raw,12)[0]
        doc=json.loads(self.raw[20:20+n])
        doc["asset"]["extras"]={"review_fixture":"independently valid second file"}
        header=json.dumps(doc).encode();header+=b" "*(-len(header)%4)
        tail=self.raw[20+n:]
        second=struct.pack("<4sIII4s",b"glTF",2,20+len(header)+len(tail),len(header),b"JSON")+header+tail
        self.source.write_bytes(second)
        with self.assertRaisesRegex(ValueError,"HOLD_GUIDE_GUIDE_BINDING"):
            self.read(self.docs)


        with self.assertRaisesRegex(ValueError,"HOLD_GUIDE_INPUT_SHA"):
            self.read(self.docs,source_sha=sha(self.raw))
        self.source.write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError,"HOLD_GUIDE_INPUT_SHA"):
            self.read(self.docs,guide_sha="0"*64)

    def test_pin_bound_shape_and_floor_placement(self):
        src=self.docs["curves"][0]["cvs_m"]
        self.docs["maya_placement"]={"mode":"bottom_center_static_cm_Y_up","normalization_offset_cm":[0,-100,0],
                                    "resulting_bbox_cm":[0,0,-100,0,200,100]}
        part,png,_,curves,_,rule=self.read(self.docs)
        self.assertEqual(png,self.png)
        self.assertEqual(rule["sample_coordinates"],"MAYA_WORLD_METRES")
        self.assertEqual(min(r[1] for r in part["positions"]),0)
        self.assertEqual(max(r[1] for r in part["positions"]),2)
        np.testing.assert_allclose(np.array(curves["eye_a"])+[0,-1,0],src,atol=1e-12)
        self.docs["maya_placement"]["normalization_offset_cm"]=[0,-70,0]
        with self.assertRaisesRegex(ValueError,"HOLD_GUIDE_PLACEMENT_OFFSET"):
            self.read(self.docs)


def synthetic_review(root):
    """A sealed local test chain with three uniquely identifiable textured annuli."""
    import io
    from unittest.mock import patch
    from PIL import Image
    from p05.tests.fixture import fixture
    from p05.tests.test_independent import sample_document,pack_glb
    from p05.pipeline import analyze
    from p06.sheet import prepare,review_from_sheet
    from p06.proposal import propose

    centers=[('eye_a','EYE',(38.31,38.67)),('eye_b','EYE',(109.07,39.13)),('mouth','MOUTH',(75.78,109.42))]
    angles=np.arange(24)*math.tau/24+.143
    points=[];faces=[];marks=[]
    def contour(center,r):
        return np.array(center)+np.column_stack((np.cos(angles),np.sin(angles)))*r
    for name,label,center in centers:
        start=len(points)
        for radius in (11.,23.):
            for x,y in contour(center,radius):
                wx=(x-74)*.0004;wy=(74-y)*.0004
                points.append((wx,wy,.15+wx*wx+wy*wy))
        for i in range(24):
            j=(i+1)%24
            faces.extend([(start+i,start+j+24,start+i+24),(start+i,start+j,start+j+24)])
        marks.append({'id':name,'title':name,'label':label,'polygon':contour(center,26.).tolist(),
                      'holes':[contour(center,8.).tolist()],'min_fraction':.60})
    doc,binary=sample_document(positions=points,faces=faces)
    img=io.BytesIO();Image.new('RGB',(2,2),(102,132,190)).save(img,format='PNG');data=img.getvalue()
    binary+=b'\0'*(-len(binary)%4)
    view=len(doc['bufferViews'])
    doc['bufferViews'].append({'buffer':0,'byteOffset':len(binary),'byteLength':len(data)})
    binary+=data;doc['buffers'][0]['byteLength']=len(binary)
    doc['materials']=[{'doubleSided':True,'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':1}}]
    doc['textures']=[{'source':0}];doc['images']=[{'mimeType':'image/png','bufferView':view}]
    doc['meshes'][0]['primitives'][0]['material']=0
    raw=pack_glb(doc,binary)
    with patch('p05.tests.fixture.model',return_value=raw):
        common=fixture(root,raw=True)
    analysis=analyze(*common)
    ab=(analysis/'analysis.json').read_bytes()
    analysis_sha=sha(ab);snapshot=json.loads(ab)['snapshot_sha256']
    seed=root/'seeds.json'
    camera={'direction':'+Z','bounds':[-.0296,-.0296,.0296,.0296],'width':148,'height':148}
    seed.write_text(json.dumps({'schema':'facial-projection-seeds/v1','analysis_sha256':analysis_sha,
                               'snapshot_sha256':snapshot,'camera':camera,'marks':marks}),encoding='utf8')
    sheet=prepare(*common,analysis,analysis_sha,seed)
    sheet_sha=sha((sheet/'manifest.json').read_bytes())
    candidates=json.loads((sheet/'proposals.json').read_bytes())['candidates']
    choices=root/'choices.json'
    rows=[{**s,'label':c['label'],'decision':'confirm','protect':False,'intentional_asymmetry':False,
           'loops':['eye_loop' if c['label']=='EYE' else 'mouth_loop']} for c in candidates for s in c['regions']]
    choices.write_text(json.dumps({'schema':'semantic-decisions/v1','analysis_sha256':analysis_sha,
                                  'snapshot_sha256':snapshot,'symmetry':[],'regions':rows}),encoding='utf8')
    semantic=review_from_sheet(*common,analysis,analysis_sha,seed,sheet,sheet_sha,choices)
    semantic_sha=sha((semantic/'plan.json').read_bytes())
    proposal=propose(*common,analysis,analysis_sha,choices,semantic,semantic_sha)
    return {'run':common[0],'original':common[1],'reports':common[2],'evidence_sha':common[3],'out_root':common[4],
            'analysis':analysis,'analysis_sha':analysis_sha,'seeds':seed,'sheet':sheet,'sheet_sha':sheet_sha,
            'decisions':choices,'semantic':semantic,'semantic_sha':semantic_sha,'proposal':proposal,
            'proposal_sha':sha((proposal/'proposal.json').read_bytes())}


class IndependentGuideJob(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.args=synthetic_review(Path(cls.scratch.name))

    def test_normal_command_builds_only_authorized_source_copies_and_reproducible_witnesses(self):
        import subprocess
        args=[sys.executable,'-B','-m','p06_guides']
        for key,value in self.args.items():
            args.extend(['--'+key.replace('_','-'),str(value)])
        original=self.args['original']/'payload.glb'
        source_pin=sha(original.read_bytes())
        process=subprocess.run(args,cwd=GUIDES.parent,capture_output=True,text=True,timeout=65)
        self.assertEqual(process.returncode,0,process.stdout+process.stderr)
        receipt=json.loads(process.stdout)
        folder=self.args['out_root']/receipt['job']
        mh=(folder/'manifest.json').read_bytes()
        self.assertEqual(sha(mh),receipt['manifest_sha256'])
        hashes=json.loads(mh)['files']
        self.assertEqual(set(hashes),{'source.glb','guides.json','witnesses.json'})
        self.assertEqual(hashes,{n:sha((folder/n).read_bytes()) for n in hashes})
        self.assertEqual(hashes['source.glb'],source_pin)
        self.assertEqual(original.read_bytes(),(folder/'source.glb').read_bytes())
        guide=json.loads((folder/'guides.json').read_bytes())
        witnesses=json.loads((folder/'witnesses.json').read_bytes())
        self.assertEqual(guide['scope'],'COPY_GUIDES_ONLY')
        self.assertEqual(guide['witnesses_sha256'],hashes['witnesses.json'])
        self.assertEqual(guide['proposal_sha256'],self.args['proposal_sha'])
        for row in guide['curves']:
            self.assertEqual(row['form'],'periodic')
            self.assertEqual(row['degree'],3)
            self.assertEqual(len(witnesses['samples'][row['id']]),row['verification']['samples'])
            self.assertLessEqual(row['verification']['continuous_one_sided_distance_upper_m'],.0005)

    def test_rehashed_malformed_proposal_cannot_authorize_guides(self):
        from p06_guides.job import generate
        source=self.args['proposal']/'proposal.json'
        original=source.read_bytes()
        fake=json.loads(original);fake['authorizes_execution']=True
        raw=json.dumps(fake,sort_keys=True).encode()
        before=set(self.args['out_root'].iterdir())
        source.write_bytes(raw)
        try:
            with self.assertRaisesRegex(ValueError,'HOLD_'):
                generate(**{**self.args,'proposal_sha':sha(raw)})
        finally:
            source.write_bytes(original)
        self.assertEqual(set(self.args['out_root'].iterdir()),before)

    def test_view_changed_after_verified_reproduction_refuses_publication(self):
        from unittest.mock import patch
        from p06_guides import job
        page=self.args['sheet']/'review.html'
        saved=page.read_bytes()
        initial=set(self.args['out_root'].iterdir())
        original=job.fit_band
        changed=False
        def edit_when_new_curves_start(*a,**kw):
            nonlocal changed
            if not changed:
                page.write_bytes(saved+b'<!--new visual-->')
                changed=True
            return original(*a,**kw)
        try:
            with patch.object(job,'fit_band',side_effect=edit_when_new_curves_start), self.assertRaisesRegex(ValueError,'HOLD_'):
                job.generate(**self.args)
        finally:
            page.write_bytes(saved)
        self.assertTrue(changed)
        self.assertEqual(set(self.args['out_root'].iterdir()),initial)
