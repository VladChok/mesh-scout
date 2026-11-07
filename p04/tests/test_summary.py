"""Projection of actual report bytes, not a second topology analyzer."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

P04 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P04))
from adapter import digest
from summary import SCHEMA, from_reports, validate_summary


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='p04-summary-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inspection = dict(status='INSPECTION_ONLY', actions=[], inputs={'project_source':'1'*64},
                               issues_before=[], model_scan={'issues':[]})
        self.diagnostic = dict(schema='forge-project-diagnostic/1', status='DIAGNOSTIC_VERIFIED', actions=[],
            source_sha256='1'*64, manifest_sha256='2'*64,
            source={'vertices':24,'triangles':12,'texture_count':1,'node':'|private|node'},
            comparison={'uv':'VERIFIED_CORNERS','max_uv_error':1.1175870895385742e-8,
                        'world_corner_error_cm':1.6292069290102518e-5,'min_normal_dot':1.0})

    def files(self):
        inspection = self.root/'Agent_Report.json'
        inspection.write_text(json.dumps(self.inspection),encoding='utf8')
        self.diagnostic['report_sha256'] = digest(inspection.read_bytes())
        diagnostic = self.root/'Project_Diagnostic.json'
        diagnostic.write_text(json.dumps(self.diagnostic),encoding='utf8')
        return dict(inspection=str(inspection), diagnostic=str(diagnostic),
                    inspection_sha256=digest(inspection.read_bytes()), diagnostic_sha256=digest(diagnostic.read_bytes()),
                    manifest_sha256='2'*64, source_sha256='1'*64)

    def test_actual_values_and_measured_zero_issues_preserved_without_private_names(self):
        summary = from_reports(self.files())
        self.assertEqual(summary['source'], {'vertices':24,'triangles':12,'texture_count':1})
        self.assertEqual(summary['comparison'], self.diagnostic['comparison'])
        self.assertEqual(summary['issues'], {'count':0,'codes':[],'codes_complete':True})
        self.assertNotIn('private',json.dumps(summary))

    def test_missing_metrics_remain_absent_not_invented_zero(self):
        self.diagnostic['source'] = {}; self.diagnostic['comparison'] = {'uv':'ABSENT_IN_SOURCE_AND_MAYA'}
        self.inspection.pop('issues_before'); self.inspection.pop('model_scan')
        summary = from_reports(self.files())
        self.assertEqual(summary['source'], {})
        self.assertEqual(summary['comparison'], {'uv':'ABSENT_IN_SOURCE_AND_MAYA'})
        self.assertNotIn('issues',summary)
        self.assertNotIn('max_uv_error',summary['comparison'])

    def test_only_bounded_safe_issue_codes_forwarded_count_remains_actual(self):
        self.inspection['issues_before'] = [dict(code='UV_STACK_REVIEW',subject='C:/private'),
            dict(code='C:/private/token'),dict(code='<script>')]
        summary = from_reports(self.files())
        self.assertEqual(summary['issues'], {'count':3,'codes':['UV_STACK_REVIEW'],'codes_complete':False})
        self.assertNotIn('private',json.dumps(summary))
        self.assertNotIn('<script>',json.dumps(summary))

    def test_changed_report_bytes_or_source_association_hold(self):
        proof = self.files()
        path = Path(proof['inspection']); path.write_bytes(path.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError,'HOLD_REPORT_BYTES'):
            from_reports(proof)
        proof = self.files(); proof['source_sha256'] = 'f'*64
        with self.assertRaisesRegex(ValueError,'HOLD_REPORT_BINDING'):
            from_reports(proof)

    def test_missing_malicious_unknown_or_nonfinite_summary_rejected(self):
        for value in [None,{},dict(schema=SCHEMA,source={'vertices':True},comparison={}),
            dict(schema=SCHEMA,source={},comparison={'min_normal_dot':float('nan')}),
            dict(schema=SCHEMA,source={},comparison={'max_uv_error':-1}),
            dict(schema=SCHEMA,source={},comparison={},path='C:/private'),
            dict(schema=SCHEMA,source={'node':'secret'},comparison={}),
            dict(schema=SCHEMA,source={},comparison={},issues={'count':1,'codes':['C:/secret'],'codes_complete':True})]:
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'HOLD_REPORT_SUMMARY'):
                validate_summary(value)


if __name__ == '__main__':
    unittest.main()
