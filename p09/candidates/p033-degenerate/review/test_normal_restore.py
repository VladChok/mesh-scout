"""Independent normal-restoration helper checks with a recording fake MFnMesh only."""
from pathlib import Path
from types import SimpleNamespace
import copy, importlib.util,sys,unittest
S=Path(__file__).resolve().parents[1]/'source';sys.path.insert(0,str(S))
spec=importlib.util.spec_from_file_location('review_normal_candidate',S/'mesh_scout_clean_maya.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Fn:
 def __init__(self):self.calls=[]
 def setFaceVertexNormals(self,*args):self.calls.append(args)
om=SimpleNamespace(MVector=lambda *v:tuple(v),MSpace=SimpleNamespace(kObject='object-space'))
def value():
 return {'points':[[0,0,0],[1,0,0],[0,1,0],[1,1,0]],'faces':[[2,0,1],[1,3,2]],'counts':[3,3],'indices':[2,0,1,1,3,2],'normals':[[0.,0.,1.],[0.,1.,0.],[1.,0.,0.],[0.,0.,-1.],[0.,-1.,0.],[-1.,0.,0.]]}
def report():return {'status':'PASS','topology_status':'PARTIAL','meshes':[{'status':'PASS','topology_status':'PARTIAL','weld_status':'HOLD','preserved_without_weld':True,'merges':0}]}
class ReviewNormalTests(unittest.TestCase):
 def test_correct_original_corner_face_vertex_addressing(self):
  state=value();before=copy.deepcopy(state);fn=Fn();bad={'normals':[[1.,0.,0.]]*6}
  self.assertTrue(m._partial_unwelded_normal_restore(fn,om,state,bad,report(),1));self.assertEqual(state,before);self.assertEqual(len(fn.calls),1)
  normals,faces,vertices,space=fn.calls[0];self.assertEqual(normals,[tuple(v) for v in state['normals']]);self.assertEqual(faces,[0,0,0,1,1,1]);self.assertEqual(vertices,state['indices']);self.assertEqual(space,'object-space')
 def test_old_good_normal_sharing_is_never_reassigned(self):
  state=value();fn=Fn();self.assertFalse(m._partial_unwelded_normal_restore(fn,om,state,{'normals':state['normals']},report(),1));self.assertEqual(fn.calls,[])
 def test_welded_unknown_mixed_and_count_drift_do_not_enable_restore(self):
  for change in [lambda r:r.update(topology_status='PASS'),lambda r:r.update(status='HOLD'),lambda r:r['meshes'][0].update(merges=1),lambda r:r['meshes'][0].update(weld_status='PASS'),lambda r:r['meshes'][0].update(preserved_without_weld=False),lambda r:r['meshes'].append(dict(r['meshes'][0]))]:
   r=report();change(r);fn=Fn();self.assertFalse(m._partial_unwelded_normal_restore(fn,om,value(),{'normals':[[1.,0.,0.]]*6},r,1));self.assertEqual(fn.calls,[])
 def test_invalid_normal_or_triangle_mapping_never_calls_setter(self):
  changes=[lambda s:s['normals'].pop(),lambda s:s['normals'][0].__setitem__(0,float('nan')),lambda s:s['normals'].__setitem__(0,[0.,0.,2.]),lambda s:s['indices'].__setitem__(0,False),lambda s:s['faces'].__setitem__(0,[0,0,1]),lambda s:s['counts'].__setitem__(0,4)]
  for change in changes:
   s=value();change(s);fn=Fn();self.assertFalse(m._partial_unwelded_normal_restore(fn,om,s,{'normals':[[1.,0.,0.]]*6},report(),1));self.assertEqual(fn.calls,[])
 def test_final_matching_still_rejects_count_nonfinite_or_wrong_direction(self):
  n=value()['normals'];self.assertTrue(m._corner_normals_match(n,n));self.assertFalse(m._corner_normals_match(n,n[:-1]));bad=copy.deepcopy(n);bad[0]=[float('inf'),0,1];self.assertFalse(m._corner_normals_match(n,bad));bad=copy.deepcopy(n);bad[0]=[1,0,0];self.assertFalse(m._corner_normals_match(n,bad))
if __name__=='__main__':unittest.main(verbosity=2)
