"""Targeted offline tests of the actual captured UV-shell mismatch."""
from pathlib import Path
import copy,hashlib,importlib.util,json,sys,unittest
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('clean_uv_candidate',ROOT/'mesh_scout_clean_maya.py')
clean=importlib.util.module_from_spec(spec);spec.loader.exec_module(clean)
ACTUAL=json.loads((ROOT/'uv-fixture.json').read_text())[0]['snapshot']

def components_by_shared_uv(state,uv):
    parent=list(range(len(state['faces'])));used={};at=0
    def find(i):
        while parent[i]!=i:i=parent[i]
        return i
    for face,count in enumerate(state['counts']):
        for uid in uv['ids'][at:at+count]:
            if uid in used:parent[find(face)]=find(used[uid])
            else:used[uid]=face
        at+=count
    return len({find(i) for i in range(len(parent))})

class Tests(unittest.TestCase):
    def test_actual_twenty_indices_three_shells_become_twentyfour_six(self):
        before=copy.deepcopy(ACTUAL);original=ACTUAL['uvs']['UVMap']
        self.assertEqual(components_by_shared_uv(ACTUAL,original),3)
        result=clean.split_point_only_uv_joins(ACTUAL)['UVMap']
        self.assertEqual(len(result['u']),24)
        self.assertEqual(components_by_shared_uv(ACTUAL,result),6)
        self.assertEqual(ACTUAL,before)
        self.assertEqual([(original['u'][i],original['v'][i]) for i in original['ids']],
                         [(result['u'][i],result['v'][i]) for i in result['ids']])

    def test_idempotent_and_existing_complete_uv_seams_never_merged(self):
        fixed=copy.deepcopy(ACTUAL);fixed['uvs']=clean.split_point_only_uv_joins(fixed)
        self.assertEqual(clean.split_point_only_uv_joins(fixed),fixed['uvs'])
        state={'faces':[[0,1,2],[2,1,3]],'counts':[3,3],
               'uvs':{'UV':{'u':[0,1,0,0,1,1],'v':[0,0,1,1,0,1],'counts':[3,3],'ids':[0,1,2,3,4,5]}}}
        self.assertEqual(clean.split_point_only_uv_joins(state),state['uvs'])

    def test_independent_parts_share_coordinates_not_geometry(self):
        state={'faces':[[0,1,2],[3,4,5]],'counts':[3,3],
               'points':[[0,0,0],[1,0,0],[0,1,0]]*2,
               'uvs':{'UV':{'u':[0,1,0],'v':[0,0,1],'counts':[3,3],'ids':[0,1,2,0,1,2]}}}
        before=copy.deepcopy(state);result=clean.split_point_only_uv_joins(state)['UV']
        self.assertEqual(state,before)
        self.assertEqual(components_by_shared_uv(state,result),2)
        self.assertEqual(len(result['u']),6)

    def test_connected_triangles_stay_one_uv_island(self):
        state={'faces':[[0,1,2],[2,1,3]],'counts':[3,3],
               'uvs':{'UV':{'u':[0,1,0,1],'v':[0,0,1,1],'counts':[3,3],'ids':[0,1,2,2,1,3]}}}
        self.assertEqual(clean.split_point_only_uv_joins(state),state['uvs'])

    def test_incomplete_auxiliary_set_preserved(self):
        state=copy.deepcopy(ACTUAL);state['uvs']['aux']={'u':[0.],'v':[0.],'counts':[0]*len(state['counts']),'ids':[]}
        self.assertEqual(clean.split_point_only_uv_joins(state)['aux'],state['uvs']['aux'])

    def test_malformed_complete_indices_fail_closed(self):
        for bad in (-1,999,True):
            state=copy.deepcopy(ACTUAL);state['uvs']['UVMap']['ids'][0]=bad
            with self.assertRaisesRegex(RuntimeError,'CLEAN_VERIFY_HOLD: UV_INDICES'):
                clean.split_point_only_uv_joins(state)

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    (ROOT/'unit-results.json').write_text(json.dumps({'status':'PASS' if result.wasSuccessful() else 'FAIL',
        'cases':result.testsRun,'source_SHA256':hashlib.sha256((ROOT/'mesh_scout_clean_maya.py').read_bytes()).hexdigest(),
        'actual_captured_state_used':True,'live_calls':0},indent=2),encoding='utf8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
