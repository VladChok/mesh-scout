import math
import unittest

import numpy as np

from p06.colors import BaseColor
from p06.projection import Camera, render
from p06_guides.surface import RaySurface, evaluate_periodic
from p06_quads.strip import assess_facets, build_strip, validate_annulus


def mesh(name, points, tris):
    return dict(id=name,positions=points,triangles=tris,material=None,uvs=None,normals=None)


MATERIALS={None:BaseColor(double_sided=True)}


def ring_fixture():
    camera=Camera("+Z",(-2.,-2.,2.,2.),240,240)
    ang=2*math.pi*np.arange(32)/32+.037
    radial=np.column_stack((np.cos(ang),np.sin(ang),np.zeros_like(ang)))
    points=np.concatenate((radial*1.45,radial*.55))
    faces=[]
    for i in range(32):
        j=(i+1)%32
        faces.extend(((i,j,j+32),(i,j+32,i+32)))
    part=mesh("owned",points.tolist(),faces)
    raster=render([part],MATERIALS,camera)
    # The P06 image has downward-positive Y, so clockwise screen progression uses decreasing world angle.
    ang=-2*math.pi*np.arange(16)/16
    cvs=np.column_stack((np.cos(ang),np.sin(ang),np.zeros_like(ang)))
    curve={"id":"eye_a","form":"periodic","degree":3,"cvs_m":cvs.tolist()}
    mark={"id":"eye_a","polygon":camera.project(radial*1.5)[:,:2].tolist(),
          "holes":[camera.project(radial*.50)[:,:2].tolist()]}
    scope={("owned",i) for i in range(len(faces))}
    return [part],MATERIALS,camera,raster,mark,curve,scope


class StripTests(unittest.TestCase):
    def test_editable_annulus_has_periodic_connectivity_true_surface_hits_and_two_boundaries(self):
        args=ring_fixture()
        made=build_strip(*args)
        rows,cols=made["rows"],made["columns"]
        self.assertGreaterEqual(rows,4)
        self.assertGreaterEqual(cols,48)
        self.assertEqual(len(made["positions_m"]),(rows+1)*cols)
        self.assertEqual(len(made["quads"]),rows*cols)
        self.assertEqual(made["quads"][cols-1],[cols-1,0,cols,2*cols-1])
        self.assertEqual(made["metrics"]["euler_characteristic"],0)
        self.assertEqual(made["metrics"]["uncovered_facets"],0)
        self.assertEqual(made["metrics"]["max_surface_depth_error_m"],0.)
        self.assertEqual(set(made["boundary_cycles"]),{"inner","outer"})
        self.assertEqual(made["metrics"]["normal_angle_max_deg"],0.)
        actual=np.asarray(made["positions_m"])
        targets=evaluate_periodic(args[5]["cvs_m"],made["column_parameters"])
        np.testing.assert_allclose(actual.reshape(rows+1,cols,3)[rows//2],targets,atol=2e-12)
        for xyz,hit in zip(actual,made["vertex_hits"]):
            e=hit["evidence"][0]
            self.assertIn((e["part"],e["face"]),args[-1])
            basis=np.asarray(args[0][0]["positions"])[e["vertex_indices"]]
            np.testing.assert_allclose(np.asarray(e["barycentric"])@basis,xyz,atol=1e-12)

    def test_intervening_unapproved_triangle_holds_even_if_every_vertex_hits_the_source(self):
        camera=Camera("+Z",(-2,-2,2,2),400,400)
        square=[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)]
        source=mesh("source",square,[(0,1,2),(0,2,3)])
        small=mesh("occluder",[(.1,-.1,.002),(.3,-.1,.002),(.1,.1,.002)],[(0,1,2)])
        surface=RaySurface([source,small],MATERIALS,camera)
        allowed={("source",0),("source",1)}
        self.assertTrue(all(surface.hit(p[:2],allowed)["status"]=="HIT" for p in camera.project(np.asarray(square))))
        result=assess_facets(surface,allowed,square,[[0,1,2,3]],diagonals=["02"],include_fragments=True)
        q=result["metrics"]
        self.assertAlmostEqual(q["visible_unapproved_area_px2"],200.,places=7)
        self.assertAlmostEqual(q["unapproved_occluding_approved_area_px2"],200.,places=7)
        self.assertEqual(q["uncovered_facets"],1)
        self.assertAlmostEqual(q["visible_approved_area_px2"],39800.,places=7)
        self.assertTrue(all(f["diagonal"]=="02" and f["source_ref"][0]=="source" for f in result["source_fragments"]))

    def test_upper_envelope_conservatively_quarantines_true_positive_area_depth_ties(self):
        camera=Camera("+Z",(-2,-2,2,2),400,400)
        pts=[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)]
        p=mesh("a",pts,[(0,1,2),(0,2,3)])
        q=mesh("coincident",pts,[(0,1,2),(0,2,3)])
        surface=RaySurface([p,q],MATERIALS,camera)
        quality=assess_facets(surface,{(k,i) for k in ("a","coincident") for i in (0,1)},pts,[[0,1,2,3]],
                              diagonals=["13"])["metrics"]
        self.assertEqual(quality["visible_approved_area_px2"],0.)
        self.assertEqual(quality["uncovered_facets"],2)
        self.assertAlmostEqual(quality["ambiguous_or_empty_area_px2"],40000.)

    def test_native_diagonal_changes_interior_error_with_identical_source_anchored_corners(self):
        camera=Camera("-X",(-2,-2,2,2),400,400)
        # Camera-facing is -X, x=depth variation. Increasing local (screen-right,world-up)
        # corresponds to +Z,+Y, whose ordered normal points along -X.
        points=[(0,-1,-1),(0,-1,1),(-.03,1,1),(0,1,-1)]
        part=mesh("saddle",points,[(0,1,2),(0,2,3)])
        ray=RaySurface([part],MATERIALS,camera)
        allowed={("saddle",0),("saddle",1)}
        get=lambda diag:assess_facets(ray,allowed,points,[[0,1,2,3]],diagonals=[diag],include_fragments=True)
        original=get("02")
        alternative=get("13")
        self.assertLess(original["metrics"]["max_surface_depth_error_m"],1e-12)
        self.assertAlmostEqual(alternative["metrics"]["max_surface_depth_error_m"],.015)
        for f in alternative["source_fragments"]:
            np.testing.assert_allclose(camera.project(np.asarray(f["source_m"]))[:,:2],f["view_px"])
            np.testing.assert_allclose(camera.project(np.asarray(f["patch_m"]))[:,:2],f["view_px"])

    def test_signed_normal_exposes_reversed_slopes_despite_small_depth_error(self):
        a=4e-5
        xy=[(-a,-a),(a,-a),(a,a),(-a,a)]
        source=[(x,y,-5*x) for x,y in xy]
        patch=[(x,y,5*x) for x,y in xy]
        cam=Camera("+Z",(-.0001,-.0001,.0001,.0001),200,200)
        ray=RaySurface([mesh("slope",source,[(0,1,2),(0,2,3)])],MATERIALS,cam)
        q=assess_facets(ray,{("slope",0),("slope",1)},patch,[[0,1,2,3]],diagonals=["02"])["metrics"]
        self.assertAlmostEqual(q["max_surface_depth_error_m"],.0004)
        self.assertAlmostEqual(q["normal_angle_max_deg"],math.degrees(math.acos(-24/26)))

    def test_invalid_connectivity_missing_scope_and_cancellation_are_held(self):
        args=ring_fixture()
        with self.assertRaisesRegex(ValueError,"HOLD_"):
            build_strip(*args[:-1],set())
        with self.assertRaises(TimeoutError):
            build_strip(*args,check=lambda:(_ for _ in ()).throw(TimeoutError()))
        with self.assertRaisesRegex(ValueError,"HOLD_"):
            validate_annulus([[0]*3]*8,[[0,1,2,3]]*4,[[0,0]]*8,1,4,[0,0])


if __name__=="__main__":
    unittest.main()
