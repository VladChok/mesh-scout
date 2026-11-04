"""Receipt protocol checks; real ownership/fault tests run separately in mayapy."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'payload/maya'))
from mesh_scout_clean_maya import failure_job,reason_code


class RollbackOutcomeTest(unittest.TestCase):
    def test_hold_is_terminal_error_without_delivery_or_material_success(self):
        job={'linked_images':9,'meshes':3,'clean_delivered':True}
        failure_job(job,'CLEAN_HOLD','MATERIAL_HOLD',{'status':'PASS'})
        self.assertEqual((job['status'],job['clean_status'],job['clean_delivered']),('error','CLEAN_HOLD',False))
        self.assertEqual((job['linked_images'],job['meshes'],job['materials']),(0,0,0))
        self.assertEqual(job['fbx_fidelity'],'PARTIAL')

    def test_unexpected_error_is_separate_from_expected_hold(self):
        job={};failure_job(job,'CLEAN_ERROR','CLEAN_BUILD_ERROR',{'status':'PASS'})
        self.assertEqual(job['clean_status'],'CLEAN_ERROR');self.assertEqual(job['result'],'ERROR')

    def test_uncertain_cleanup_overrides_error_or_hold(self):
        for original in ('CLEAN_HOLD','CLEAN_ERROR'):
            job={};failure_job(job,original,'CLEAN_OWNERSHIP_HOLD',{'status':'HOLD'})
            self.assertEqual(job['clean_status'],'CLEAN_ROLLBACK_HOLD')
            self.assertEqual(job['error'],'Требуется ручная проверка')
            self.assertFalse(job['clean_delivered'])

    def test_reason_never_contains_exception_details_or_arbitrary_code(self):
        for text in ('C:/private/secret.scene','Bearer private','CLEAN_OK_UNREVIEWED',
                     'MATERIAL_HOLD_EXTRA','x'*2000):
            self.assertEqual(reason_code(text),'CLEAN_BUILD_ERROR')
        self.assertEqual(reason_code('MATERIAL_HOLD: private/path.png'),'MATERIAL_HOLD')

    def test_error_receipt_does_not_echo_exception_or_fidelity_success(self):
        job={};failure_job(job,'bogus','private path and secret',{'status':'PASS'})
        self.assertEqual(job['clean_status'],'CLEAN_ERROR')
        self.assertNotIn('private',str(job));self.assertNotIn('Импортировано',job['error'])


if __name__=='__main__':unittest.main()
