"""Independent adversarial filter tests; no DCC/model/primary reads."""
from pathlib import Path
import copy, importlib.util, math, unittest
from fractions import Fraction
P=Path(__file__).resolve().parents[1]/'source/mesh_scout_clean_topology.py'
spec=importlib.util.spec_from_file_location('independent_degenerate_topology',P)
t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)

def exact_zero(points,face):
 p,q,r=([Fraction(v) for v in points[i]] for i in face)
 a=[x-y for x,y in zip(q,p)];b=[x-y for x,y in zip(r,p)]
 return all(x==0 for x in (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]))

class ReviewCases(unittest.TestCase):
 def test_kept_maps_exact_corner_and_face_alignment(self):
  p=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.),(0.,0.,1.)];faces=[[0,1,2],[0,0,1],[1,0,3],[0,1,1],[2,1,3]];before=copy.deepcopy((p,faces))
  plan,report=t.filter_zero_area_triangles(p,faces)
  self.assertEqual(plan['kept_face_indices'],[0,2,4]);self.assertEqual(plan['kept_corner_indices'],[0,1,2,6,7,8,12,13,14]);self.assertEqual(plan['faces'],[faces[i] for i in [0,2,4]])
  self.assertEqual((p,faces),before);self.assertEqual(report['removed_zero_area_triangles'],2)
  uv=list(range(15));normal=[(i,-i,i+1) for i in range(15)];material=[4,8,12,16,20]
  self.assertEqual([uv[i] for i in plan['kept_corner_indices']],[0,1,2,6,7,8,12,13,14]);self.assertEqual([material[i] for i in plan['kept_face_indices']],[4,12,20]);self.assertEqual(len([normal[i] for i in plan['kept_corner_indices']]),9)
 def test_tiny_valid_faces_survive_underflow_and_existing_seam_guard_stays_conservative(self):
  for scale in [1e-200,1e-150,1e-20]:
   p=[(0.,0.,0.),(scale,0.,0.),(0.,scale,0.)];plan,report=t.filter_zero_area_triangles(p,[[0,1,2]])
   self.assertIsNotNone(plan);self.assertEqual(report['removed_zero_area_triangles'],0);self.assertFalse(exact_zero(p,[0,1,2]))
   mapping,seam=t.seam_plan(p,plan['faces']);self.assertIsNone(mapping);self.assertEqual(seam['status'],'HOLD')
 def test_invalid_later_index_and_unused_nonfinite_position_prevent_any_plan(self):
  for p,faces in [([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],[[0,0,0],[0,1,3]]), ([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.),(math.nan,0.,0.)],[[0,1,2]]), ([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],[[0,0,0],[False,1,2]])]:
   before=copy.deepcopy(faces);plan,r=t.filter_zero_area_triangles(p,faces);self.assertIsNone(plan);self.assertEqual(r['status'],'HOLD');self.assertEqual(faces,before)
 def test_allzero_has_no_empty_success_and_ngons_are_not_removed(self):
  p=[(0.,0.,0.),(1.,0.,0.),(2.,0.,0.),(3.,0.,0.)]
  plan,r=t.filter_zero_area_triangles(p,[[0,1,2],[1,2,3]]);self.assertIsNone(plan);self.assertIn('NO_RETAINED_FACES',r['reason'])
  plan,r=t.filter_zero_area_triangles(p,[[0,1,2,3]]);self.assertIsNotNone(plan);self.assertEqual(r['removed_zero_area_triangles'],0)
 def test_removed_subset_is_exact_even_for_extreme_finite_floats(self):
  for v in [1e-300,1e-200,1e-100,1.,1e100,1e200,1e300]:
   points=[(0.,0.,0.),(v,0.,0.),(0.,v,0.),(v,v,0.)];faces=[[0,1,2],[0,1,1],[0,1,3]];plan,r=t.filter_zero_area_triangles(points,faces)
   self.assertIsNotNone(plan);kept=set(plan['kept_face_indices'])
   for i,f in enumerate(faces):
    if i not in kept:self.assertTrue(exact_zero(points,f))
   self.assertIn(0,kept);self.assertIn(2,kept)
 def test_filter_idempotent_on_retained_faces(self):
  p=[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)];one,r=t.filter_zero_area_triangles(p,[[0,0,0],[0,1,2]])
  two,r2=t.filter_zero_area_triangles(p,one['faces']);self.assertEqual(two['faces'],one['faces']);self.assertEqual(r2['removed_zero_area_triangles'],0)

if __name__=='__main__':unittest.main(verbosity=2)
