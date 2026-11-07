"""Focused pure topology/attribute planning; no bpy, Maya or primary state."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import ast,copy,hashlib,json,sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
import mesh_scout_clean_topology as topo
import mesh_scout_clean_blender as blend


def state(points=None,faces=None):
    points=points or [[0.,0.,0.],[1.,0.,0.],[0.,1.,0.],[2.,0.,0.],[0.,0.,1.]]
    faces=faces or [[0,1,2],[0,1,3],[0,2,4]]
    corners=sum(map(len,faces))
    return {'points':copy.deepcopy(points),'faces':copy.deepcopy(faces),
            'uvs':{'UV0':[[i*.03125,i*.0625] for i in range(corners)],
                   'UV1':[[i*.015625,.5] for i in range(corners)]},
            'normals':[[0.,0.,1.] for _ in range(corners)],
            'materials':[i%2 for i in range(len(faces))],
            'colors':{'corner':{'domain':'CORNER','values':[[i*.03125,.25,.5,1.] for i in range(corners)]},
                      'point':{'domain':'POINT','values':[[i*.0625,.5,.75,1.] for i in range(len(points))]}}}


class Cases(unittest.TestCase):
    def test_exact_filter_maps_and_source_preservation(self):
        value=state();before=copy.deepcopy(value)
        plan,report=topo.filter_zero_area_triangles(value['points'],value['faces'])
        self.assertEqual(report['removed_face_indices'],[1])
        self.assertEqual((report['original_triangles'],report['removed_zero_area_triangles'],report['retained_triangles']),(3,1,2))
        self.assertEqual(plan['kept_face_indices'],[0,2])
        self.assertEqual(plan['kept_corner_indices'],[0,1,2,6,7,8])
        self.assertEqual(value,before)

    def test_tiny_underflow_and_large_finite_nonzero_are_not_erased(self):
        for scale in (1e-200,1e200):
            points=[[0.,0.,0.],[scale,0.,0.],[0.,scale,0.]]
            plan,report=topo.filter_zero_area_triangles(points,[[0,1,2]])
            self.assertIsNotNone(plan);self.assertEqual(report['removed_zero_area_triangles'],0)
        plan,report=topo.filter_zero_area_triangles([[0.,0.,0.],[1e200,1e200,0.],[2e200,2e200,0.]],[[0,1,2]])
        self.assertIsNone(plan);self.assertIn('NO_RETAINED_FACES',report['reason'])

    def test_bad_indices_nonfinite_allzero_and_ngon_hold(self):
        cases=[state(faces=[[0,1,3],[0,1,99]]),state(faces=[[0,1,3],[True,1,2]])]
        invalid=state();invalid['points'][4][0]=float('nan');cases.append(invalid)
        for value in cases:
            retained,mapping,report,_=blend.plan_working_state(value)
            self.assertIsNone(mapping);self.assertEqual(report['status'],'HOLD')
        self.assertIsNone(blend.plan_working_state(state(faces=[[0,1,3]]))[1])
        self.assertIsNone(blend.plan_working_state(state(points=[[0.,0.,0.],[1.,0.,0.],[2.,0.,0.],[3.,0.,0.]],faces=[[0,1,2,3]]))[1])

    def test_retained_corner_uv_normal_material_and_both_color_domains(self):
        value=state();plan,_=topo.filter_zero_area_triangles(value['points'],value['faces'])
        retained=blend._filtered_state(value,plan);keep=[0,1,2,6,7,8]
        self.assertEqual(retained['points'],value['points'])
        self.assertEqual(retained['materials'],[0,0])
        for name in value['uvs']:
            self.assertEqual(retained['uvs'][name],[value['uvs'][name][i] for i in keep])
        self.assertEqual(retained['normals'],[value['normals'][i] for i in keep])
        colors=blend._corner_colors(retained)
        self.assertEqual(colors['corner'],[value['colors']['corner']['values'][i] for i in keep])
        self.assertEqual(colors['point'],[value['colors']['point']['values'][i] for i in [0,1,2,0,2,4]])

    def test_semantic_winding_hold_preserves_identity_and_explicit_partial(self):
        value=state(faces=[[0,1,2],[0,1,4]])
        strict_mapping,strict=topo.seam_plan(value['points'],value['faces'])
        self.assertIsNone(strict_mapping);self.assertIn('SOURCE_INCONSISTENT_WINDING',strict['reason'])
        retained,mapping,report,warnings=blend.plan_working_state(value)
        self.assertEqual(mapping,list(range(len(value['points']))))
        self.assertEqual(retained,value)
        self.assertEqual((report['status'],report['topology_status'],report['weld_status']),('PASS','PARTIAL','HOLD'))
        self.assertTrue(report['preserved_without_weld']);self.assertEqual(report['merges'],0)
        self.assertEqual(report['weld_reason'],strict['reason'])
        self.assertTrue(any('TOPOLOGY_PRESERVED_UNWELDED' in v for v in warnings))

    def test_tiny_valid_faces_are_partial_preserved_without_weld(self):
        value=state(points=[[0.,0.,0.],[1e-100,0.,0.],[0.,1e-100,0.]],faces=[[0,1,2]])
        retained,mapping,report,_=blend.plan_working_state(value)
        self.assertEqual(retained['faces'],[[0,1,2]])
        self.assertEqual(mapping,[0,1,2]);self.assertEqual(report['degenerate_filter']['removed_zero_area_triangles'],0)
        self.assertEqual(report['weld_status'],'HOLD');self.assertIn('ZERO_AREA_FACE',report['weld_reason'])

    def test_attribute_invalidity_never_uses_partial_fallback(self):
        for field in ('uvs','normals','materials','corner','point'):
            value=state()
            if field=='uvs':value['uvs']['UV0'].pop()
            elif field in ('normals','materials'):value[field].pop()
            else:value['colors'][field]['values'].pop()
            self.assertIsNone(blend.plan_working_state(value)[1])
        for field in ('uv','normal','color'):
            value=state()
            target=value['uvs']['UV0'] if field=='uv' else value['normals'] if field=='normal' else value['colors']['point']['values']
            target[0][0]=float('inf')
            self.assertIsNone(blend.plan_working_state(value)[1])

    def test_all_objects_preflight_before_any_working_mesh_mutation(self):
        valid=state();invalid=state();invalid['points'][0][0]=float('nan')
        old1=SimpleNamespace(shape_keys=None);old2=SimpleNamespace(shape_keys=None)
        first=SimpleNamespace(type='MESH',name='A',data=old1,constraints=[],animation_data=None)
        second=SimpleNamespace(type='MESH',name='B',data=old2,constraints=[],animation_data=None)
        def forbidden(*_):raise AssertionError('WORKING_MUTATION_BEFORE_PREFLIGHT')
        bpy=SimpleNamespace(data=SimpleNamespace(objects=[first,second],meshes=SimpleNamespace(new=forbidden,remove=forbidden)))
        with patch.object(blend,'snapshot',side_effect=lambda mesh:valid if mesh is old1 else invalid):
            report=blend.apply(bpy)
        self.assertEqual(report['status'],'HOLD');self.assertIs(first.data,old1);self.assertIs(second.data,old2)


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
    report={'status':'PASS' if result.wasSuccessful() else 'FAIL','cases':result.testsRun,
            'failures':len(result.failures),'errors':len(result.errors),
            'sourceSHA256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'source').glob('*.py'))},
            'BlenderCalls':0,'MayaCalls':0,'installedWrites':0}
    (ROOT/'worker-test-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
