"""Real file transaction checks; every destination is a temporary directory."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from p04.operator_host.deploy import Transaction, canonical, safe


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class DeployTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.stage=self.root/'stage';self.stage.mkdir()
        self.target=self.root/'target';self.target.mkdir()
        (self.target/'existing.py').write_bytes(b'original')
        rows=[]
        for name,old in [('existing.py',b'original'),('new.py',None)]:
            raw=('new '+name).encode();(self.stage/name).write_bytes(raw)
            rows.append(dict(root='runtime',relative=name,source=name,old_sha256=digest(old) if old is not None else None,new_sha256=digest(raw)))
        self.cfg=dict(schema='mesh-scout-p04-file-deploy/v1',stage_root=str(self.stage),backup_root=str(self.root/'backup'),roots=dict(runtime=str(self.target)),files=rows)
        self.manifest=self.root/'manifest.json';self.save()

    def save(self):
        self.manifest.write_bytes(canonical(self.cfg));self.pin=digest(self.manifest.read_bytes())

    def tx(self):
        return Transaction(self.manifest,self.pin)

    def original(self):
        self.assertEqual((self.target/'existing.py').read_bytes(),b'original')
        self.assertFalse((self.target/'new.py').exists())

    def test_prepare_apply_restore_without_stage_sources(self):
        tx=self.tx();self.assertEqual(tx.prepare()['status'],'PREPARED');self.original()
        self.assertEqual(tx.apply()['status'],'INSTALLED_FILES_ONLY')
        (self.stage/'existing.py').unlink();(self.stage/'new.py').unlink()
        self.assertEqual(self.tx().rollback()['status'],'ROLLED_BACK_FILES_ONLY');self.original()

    def test_baseline_drift_never_written(self):
        tx=self.tx();tx.prepare();(self.target/'existing.py').write_bytes(b'user edit')
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_BASELINE'):tx.apply()
        self.assertEqual((self.target/'existing.py').read_bytes(),b'user edit')
        self.assertFalse((self.target/'new.py').exists())

    def test_partial_replace_failure_restores_prior_write(self):
        tx=self.tx();tx.prepare();real=tx._replace
        def fail(target,data):
            if target.name=='new.py':raise OSError('injected before write')
            return real(target,data)
        with patch.object(tx,'_replace',side_effect=fail):
            with self.assertRaisesRegex(OSError,'injected'):tx.apply()
        self.original()

    def test_error_after_replace_is_recoverable(self):
        tx=self.tx();tx.prepare();real=tx._replace;failed=False
        def fail(target,data):
            nonlocal failed
            real(target,data)
            if target.name=='new.py' and not failed:
                failed=True;raise OSError('injected after write')
        with patch.object(tx,'_replace',side_effect=fail):
            with self.assertRaisesRegex(OSError,'injected'):tx.apply()
        self.original()

    def test_later_edit_and_bad_backup_refuse_before_any_restore(self):
        tx=self.tx();tx.prepare();tx.apply()
        (self.root/'backup/0.original').write_bytes(b'damaged')
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_BACKUP_SHA'):tx.rollback()
        self.assertTrue((self.target/'new.py').exists())
        (self.root/'backup/0.original').write_bytes(b'original')
        (self.target/'new.py').write_bytes(b'user edit')
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_CHANGED_AFTER_INSTALL'):tx.rollback()
        self.assertEqual((self.target/'existing.py').read_bytes(),b'new existing.py')

    def test_manifest_pin_and_source_drift(self):
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_MANIFEST_SHA'):Transaction(self.manifest,'0'*64)
        tx=self.tx();(self.stage/'new.py').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_SOURCE_SHA'):tx.prepare()
        self.original()

    def test_stage_edit_after_baseline_is_never_installed(self):
        tx=self.tx();tx.prepare();real=tx._save_journal;writes=[]
        def change_source(status,done):
            real(status,done)
            if status=='APPLYING' and not done:(self.stage/'new.py').write_bytes(b'unapproved')
        replace=tx._replace
        def record(target,data):
            if target.parent==self.target:writes.append(data)
            return replace(target,data)
        with patch.object(tx,'_save_journal',side_effect=change_source),patch.object(tx,'_replace',side_effect=record):
            with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_SOURCE_SHA'):tx.apply()
        self.assertNotIn(b'unapproved',writes);self.original()

    def test_concurrent_edit_during_rollback_is_preserved(self):
        tx=self.tx();tx.prepare();tx.apply();unlink=Path.unlink
        def change_earlier(path,*args,**kwargs):
            result=unlink(path,*args,**kwargs)
            if path==self.target/'new.py':(self.target/'existing.py').write_bytes(b'late user edit')
            return result
        with patch.object(Path,'unlink',change_earlier):
            with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_CHANGED_AFTER_INSTALL'):tx.rollback()
        self.assertEqual((self.target/'existing.py').read_bytes(),b'late user edit')

    def test_path_alias_and_overlap_refused(self):
        for relative in ['../outside','CON:stream','trailing.','nested/../x','./new.py']:
            with self.subTest(relative=relative):
                self.cfg['files'][1]['relative']=relative;self.save()
                with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_PATH'):self.tx()
        self.cfg['files'][1]['relative']='EXISTING.py';self.save()
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_ALIAS'):self.tx()
        self.cfg['files'][1]['relative']='new.py';self.cfg['backup_root']=str(self.target/'backup');self.save()
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_OVERLAP'):self.tx()

    def test_dangling_symlink_refused_when_supported(self):
        link=self.root/'link'
        try:link.symlink_to(self.root/'missing',target_is_directory=True)
        except OSError:self.skipTest('Windows account has no symlink privilege')
        with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_REPARSE'):safe(link/'file',missing=True)

    def test_existing_permissions_mismatch_refused_before_replacement(self):
        tx=self.tx();target=self.target/'existing.py'
        with patch('p04.operator_host.deploy.security_descriptor',side_effect=[b'original ACL',b'different inherited ACL']):
            with self.assertRaisesRegex(ValueError,'HOLD_DEPLOY_SECURITY_DESCRIPTOR'):tx._replace(target,b'new')
        self.assertEqual(target.read_bytes(),b'original')
        self.assertEqual(list(self.target.glob('.p04-*.tmp')),[])


if __name__=='__main__':unittest.main()
