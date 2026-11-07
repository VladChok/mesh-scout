"""Native-diagonal evidence, silhouette sensitivity, atlas thin cells and interrupted publication."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
from p06.projection import Camera
from p06_quads.bake import _bounded_atlas, chart_for, coverage
from p06_quads.job import _publish, require_fitted_surface
from p06_quads.views import boundary_error, native_diagonals, rotate, triangle_mask


class MeasurementTests(unittest.TestCase):
    def test_both_maya_diagonals_and_reject_unrelated_native_triangle(self):
        q=[[4,5,6,7],[0,1,2,3]]
        self.assertEqual(native_diagonals(q,[[[4,5,6],[6,7,4]],[[1,2,3],[3,0,1]]]),["02","13"])
        with self.assertRaises(ValueError):
            native_diagonals(q,[[[4,5,6],[6,7,8]],[[1,2,3],[3,0,1]]])

    def test_equal_front_projection_different_side_surface(self):
        cam=Camera("+Z",(-1.,-1.,1.,1.),64,64)
        source=np.array([[.02,-.4,-.5],[.20,.4,-.4],[.16,.12,.55]])
        patch=source+np.array([.125,0,0])
        def mask(a,yaw):
            return triangle_mask(rotate(a,yaw)[None,:,:],cam)
        front=boundary_error(mask(source,0),mask(patch,0),2/64)
        profile=boundary_error(mask(source,90),mask(patch,90),2/64)
        self.assertEqual(front["changed_pixels"],0)
        self.assertGreater(profile["changed_pixels"],0)
        self.assertGreater(profile["bidirectional_boundary_max_mm"],100.)

    def test_edge_on_profile_records_absence_of_measurable_area(self):
        cam=Camera("+Z",(-1.,-1.,1.,1.),64,64)
        flat=rotate([[0,-.4,-.5],[0,.4,-.4],[0,.12,.55]],90)
        mask=triangle_mask([flat],cam)
        result=boundary_error(mask,mask,2/64)
        self.assertEqual(result["status"],"EDGE_ON_OR_SUBPIXEL")
        self.assertIsNone(result["bidirectional_boundary_max_mm"])

    def test_prioritizes_source_coverage_over_average_distance(self):
        good=dict(facets_tested=2,visible_fragments=3,uncovered_facets=0,max_surface_depth_error_m=.00048,
                  normal_angle_area_p95_deg=9.,normal_angle_max_deg=65.)
        require_fitted_surface(good)
        for delta in ({"uncovered_facets":1},{"normal_angle_max_deg":98.},{"normal_angle_area_p95_deg":40.},
                      {"max_surface_depth_error_m":float("nan")},{"max_surface_depth_error_m":.00051}):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                require_fitted_surface({**good,**delta})

    def test_thin_quad_keeps_interior_texels_on_refined_chart(self):
        cam=Camera("+Z",(0.,0.,150.,150.),256,256)
        xy=[[0,0],[1,0],[1,.08],[0,.08],[100,100],[104,100],[104,104],[100,104]]
        quads=[[0,1,2,3],[4,5,6,7]]
        uvs,chart=chart_for(xy,cam,128)
        with self.assertRaises(ValueError):
            coverage(uvs,quads,*chart["dimensions"])
        _,larger,_,counts=_bounded_atlas(xy,cam,quads,128,lambda:None)
        self.assertGreater(min(counts),0)
        self.assertGreater(max(larger["dimensions"]),128)


class JobPublicationTests(unittest.TestCase):
    def test_interrupted_and_changed_inputs_publish_nothing_then_retry_is_separate(self):
        content={"patch.json":b"new faces","bake.png":b"baked color","witnesses.json":b"evidence"}
        def noop(): pass
        def stale(): raise ValueError("HOLD_CHANGED_INPUT")
        def cancel(): raise KeyboardInterrupt
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            with self.assertRaises(KeyboardInterrupt):_publish(out,"a"*64,content,cancel,noop)
            with self.assertRaisesRegex(ValueError,"CHANGED_INPUT"):_publish(out,"a"*64,content,noop,stale)
            self.assertEqual(list(out.iterdir()),[])
            first=_publish(out,"a"*64,content,noop,noop)
            marker=first/"manifest.json"
            before=(marker.stat().st_mtime_ns,marker.read_bytes())
            second=_publish(out,"a"*64,content,noop,noop)
            self.assertNotEqual(first,second)
            self.assertEqual(before,(marker.stat().st_mtime_ns,marker.read_bytes()))
            self.assertEqual(marker.read_bytes(),(second/"manifest.json").read_bytes())
