"""Independent projection tests: exact bytes, binding, bounded data and unknowns."""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04))
import summary

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
class Summary(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=P04/'review');self.root=Path(self.temp.name)
        self.inspection={'status':'INSPECTION_ONLY','actions':[],'inputs':{'project_source':'a'*64},'issues_before':[]}
        self.diagnostic={'schema':'forge-project-diagnostic/1','status':'DIAGNOSTIC_VERIFIED','source_sha256':'a'*64,
            'manifest_sha256':'b'*64,'actions':[],'source':{'vertices':24,'triangles':12,'texture_count':1},
            'comparison':{'world_corner_error_cm':0.001,'min_normal_dot':0.999,'uv':'VERIFIED_CORNERS'}}
        self.write()
    def tearDown(self):self.temp.cleanup()
    def write(self):
        inspection=self.root/'Agent_Report.json';inspection.write_text(json.dumps(self.inspection),encoding='utf8')
        self.diagnostic['report_sha256']=sha(inspection)
        diagnostic=self.root/'Project_Diagnostic.json';diagnostic.write_text(json.dumps(self.diagnostic),encoding='utf8')
        self.proof={'diagnostic':str(diagnostic),'inspection':str(inspection),'source_sha256':'a'*64,'manifest_sha256':'b'*64,'diagnostic_sha256':sha(diagnostic),'inspection_sha256':sha(inspection)}
    def test_actual_final_artifact_projection(self):
        attempt=P04.parents[1]/'native-final';work=Path((attempt/'private-root.txt').read_text())
        native=json.loads((attempt/'native-result.json').read_bytes());result=native['cases'][0]['forge']
        job=work/'forge/jobs'/result['forge_job_id'];state=json.loads((job/'state.json').read_bytes())
        proof={key:result[key] for key in ('diagnostic_sha256','inspection_sha256','manifest_sha256')}
        proof.update(source_sha256=native['cases'][0]['source_sha256'],diagnostic=str(job/state['artifacts']['diagnostic']),inspection=str(job/state['artifacts']['inspection']))
        projected=summary.from_reports(proof)
        self.assertEqual(projected['source'],{'vertices':24,'triangles':12,'texture_count':1})
        self.assertEqual(projected['issues'],{'count':0,'codes':[],'codes_complete':True})
        self.assertGreater(projected['comparison']['world_corner_error_cm'],0)
        self.assertNotIn('maya',projected)
    def test_changed_report_bytes_fail_even_when_json_equal(self):
        for key in ('diagnostic','inspection'):
            path=Path(self.proof[key]);original=path.read_bytes();path.write_bytes(original+b'\n')
            with self.assertRaisesRegex(ValueError,'HOLD_REPORT_BYTES'):summary.from_reports(self.proof)
            path.write_bytes(original)
    def test_foreign_source_or_manifest_never_relabels(self):
        for key in ('source_sha256','manifest_sha256'):
            proof=dict(self.proof,**{key:'f'*64})
            with self.assertRaisesRegex(ValueError,'HOLD_REPORT_BINDING'):summary.from_reports(proof)
        self.inspection['inputs']['project_source']='f'*64;self.write()
        with self.assertRaisesRegex(ValueError,'HOLD_REPORT_BINDING'):summary.from_reports(self.proof)
    def test_missing_metrics_and_scan_stay_unknown(self):
        self.diagnostic['comparison']={};self.inspection.pop('issues_before');self.write()
        projected=summary.from_reports(self.proof)
        self.assertEqual(projected['comparison'],{})
        self.assertNotIn('issues',projected)
        self.assertNotIn('max_uv_error',projected['comparison'])
    def test_unsafe_issue_text_is_never_projected_as_code(self):
        self.inspection['issues_before']=[{'code':'NORMALS_MISMATCH','path':'C:/private/scene.mb'},{'code':'<script>SECRET</script>'},{'message':'Bearer SECRET'}];self.write()
        projected=summary.from_reports(self.proof)
        self.assertEqual(projected['issues'],{'count':3,'codes':['NORMALS_MISMATCH'],'codes_complete':False})
        self.assertNotIn('SECRET',json.dumps(projected));self.assertNotIn('private',json.dumps(projected))
    def test_malicious_or_nonfinite_summary_is_closed(self):
        good=summary.from_reports(self.proof)
        bad=[None,dict(good,path='C:/private'),dict(good,source={'vertices':True}),dict(good,comparison={'max_uv_error':math.nan}),dict(good,comparison={'world_corner_error_cm':math.inf}),dict(good,comparison={'min_normal_dot':2}),dict(good,issues={'count':1,'codes':['C:/private'],'codes_complete':True})]
        for value in bad:
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'HOLD_REPORT_SUMMARY'):summary.validate_summary(value)
    def test_unknown_scan_is_distinct_from_measured_empty_scan(self):
        self.inspection.pop('issues_before');self.write()
        self.assertNotIn('issues',summary.from_reports(self.proof))
        self.inspection['model_scan']={'issues':[]};self.write()
        self.assertEqual(summary.from_reports(self.proof)['issues']['count'],0)

if __name__=='__main__':unittest.main(verbosity=2)
