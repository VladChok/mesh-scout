import os,tempfile,unittest
from pathlib import Path
import p01_windows_acl as acl

@unittest.skipUnless(os.name=='nt','real Windows DACL regression')
class WindowsPopupACL(unittest.TestCase):
    def test_supplied_template_does_not_gain_extra_principals(self):
        with tempfile.TemporaryDirectory(prefix='meshscout-acl-qa-') as temp:
            root=Path(temp);owner=acl.snapshot(root)['owner'];template=root/'template';template.mkdir()
            acl._set_dacl(template,'D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;'+owner+')(A;OICI;0x1200a9;;;AU)',True)
            file=template/'sample';file.write_bytes(b'owned ACL template')
            result=acl.scratch_case(root/'case',acl.snapshot(file))
            self.assertTrue(result['provided_template_exact_match'])

    def test_restricted_staging_and_guarded_dacl_repair(self):
        # These are synthetic files only. Never points at an installed extension.
        with tempfile.TemporaryDirectory(prefix='meshscout-acl-qa-') as temp:
            result=acl.scratch_case(Path(temp)/'case')
            self.assertEqual(result['DACL_only_repair'],'PASS')
            self.assertEqual(result['foreign_edit_guard'],'PASS')
            self.assertEqual(result['partial_failure_guard'],'PASS')
            self.assertEqual(result['safe_same_parent_stage'],'PASS')
            self.assertTrue(result['private_capture_before_write'])
            self.assertTrue(result['sibling_content_unchanged'])
    def test_ambiguous_parent_blocks_target(self):
        with tempfile.TemporaryDirectory(prefix='meshscout-acl-qa-') as temp:
            root=Path(temp);files=[]
            for name in ('one','two','three'):
                path=root/name;path.write_bytes(b'owned fixture');files.append(acl.snapshot(path))
            parent=acl.snapshot(root);parent['aces']=[]
            with self.assertRaisesRegex(acl.GuardError,'PARENT_SIBLING'):
                acl.prove_target(parent,files)

if __name__=='__main__':unittest.main()
