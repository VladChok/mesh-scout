"""Production-file transaction probes confined to disposable reviewer fixtures."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04.parent))
from p04.operator_host.deploy import Transaction,canonical

def digest(raw):return hashlib.sha256(raw).hexdigest()

class Deployment(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=P04/'review');self.root=Path(self.tmp.name).resolve()
        self.assertTrue(self.root.is_relative_to((P04/'review').resolve()))
        self.stage=self.root/'stage';self.stage.mkdir();self.target=self.root/'target';self.target.mkdir()
        self.old=b'preserve user original A';self.a=b'approved new A';self.b=b'approved new B'
        (self.target/'existing.py').write_bytes(self.old)
        (self.stage/'existing.py').write_bytes(self.a);(self.stage/'new.py').write_bytes(self.b)
        rows=[dict(root='runtime',relative='existing.py',source='existing.py',old_sha256=digest(self.old),new_sha256=digest(self.a)),dict(root='runtime',relative='new.py',source='new.py',old_sha256=None,new_sha256=digest(self.b))]
        cfg=dict(schema='mesh-scout-p04-file-deploy/v1',stage_root=str(self.stage),backup_root=str(self.root/'backup'),roots={'runtime':str(self.target)},files=rows)
        self.manifest=self.root/'manifest.json';self.manifest.write_bytes(canonical(cfg))
        self.tx=Transaction(self.manifest,digest(self.manifest.read_bytes()))
    def tearDown(self):self.tmp.cleanup()
    def test_stage_drift_after_initial_baseline_never_installs_unapproved_bytes(self):
        self.tx.prepare();real_save=self.tx._save_journal;real_replace=self.tx._replace;observed=[]
        def save(status,done):
            real_save(status,done)
            if status=='APPLYING' and done==[]:(self.stage/'new.py').write_bytes(b'UNAPPROVED')
        def replace(target,data):
            if target.parent==self.target:observed.append((target.name,data))
            return real_replace(target,data)
        with patch.object(self.tx,'_save_journal',side_effect=save),patch.object(self.tx,'_replace',side_effect=replace):
            with self.assertRaises(ValueError):self.tx.apply()
        self.assertNotIn(('new.py',b'UNAPPROVED'),observed,'Unapproved source bytes reached a live target before rollback')
        self.assertEqual((self.target/'existing.py').read_bytes(),self.old)
    def test_user_edit_between_rollback_rows_is_preserved(self):
        self.tx.prepare();self.tx.apply();real_unlink=Path.unlink;edited=[]
        def unlink(path,*args,**kwargs):
            result=real_unlink(path,*args,**kwargs)
            if path==self.target/'new.py':(self.target/'existing.py').write_bytes(b'LATER USER EDIT');edited.append(True)
            return result
        with patch.object(Path,'unlink',new=unlink):
            with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_CHANGED_AFTER_INSTALL'):self.tx.rollback()
        self.assertEqual(edited,[True]);self.assertEqual((self.target/'existing.py').read_bytes(),b'LATER USER EDIT')

if __name__=='__main__':unittest.main(verbosity=2)
