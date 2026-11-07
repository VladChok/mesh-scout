"""Working-host source tests. No working Maya, listener17556/17557 or primary files."""
import copy
import hashlib
import json
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch

P04=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(P04),str(Path(__file__).resolve().parent)]
from adapter import attach as actual_attach, digest
from operator_host import config,bootstrap,prepare
from test_adapter import Fixture


class Configuration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='p04-operator-source-');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.runtime=self.root/'runtime';self.profile=self.root/'profile'
        self.scripts=self.profile/'2026/scripts'
        for name in ['runtime','profile/2026/scripts','originals','diagnostics/jobs','bin','deps']:(self.root/name).mkdir(parents=True,exist_ok=True)
        for relative in config.RUNTIME_FILES:
            target=self.runtime/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(P04/relative,target)
        for source in (P04.parent/'p09/payload/maya').glob('*.py'):shutil.copyfile(source,self.scripts/source.name)
        for name in ['python.exe','mayapy.exe','maya.exe','blender.exe']:(self.root/'bin'/name).write_bytes(('TEST_ONLY_'+name).encode())
        self.pair=self.root/'pair.json';self.pair.write_text(json.dumps({'origin':'chrome-extension://'+'a'*32,'token':'s'*40}))
        sha=lambda p:digest(p.read_bytes())
        release=P04.parents[1]/'rc02-verified'
        self.cfg=dict(schema=config.SCHEMA,mode='PRIMARY_PROFILE',profile_root=str(self.profile),scripts_root=str(self.scripts),
            import_root=str(self.root/'originals'),runtime_root=str(self.runtime),runtime_code={p:sha(self.runtime/p) for p in config.RUNTIME_FILES},
            receiver_code={p:sha(self.scripts/p) for p in config.RECEIVER_LF_PINS},receiver_cohort='P03_BASE_05b11',
            pair_path=str(self.pair),pair_sha256=sha(self.pair),extension_origin='chrome-extension://'+'a'*32,receiver_port=17556,forge_port=17557,
            release_root=str(release),forge_config=str(self.root/'forge-host.json'),forge_config_sha256='0'*64,
            output_root=str(self.root/'diagnostics'),jobs_root=str(self.root/'diagnostics/jobs'),dependencies=str(self.root/'deps'))
        for name in ['python','mayapy','maya_exe','blender']:
            path=self.root/'bin'/('maya.exe' if name=='maya_exe' else name+'.exe');self.cfg[name]=str(path);self.cfg[name+'_sha256']=sha(path)
        host={key:self.cfg[key] for key in ['mayapy','mayapy_sha256','maya_exe_sha256','blender','blender_sha256','dependencies']}
        host.update(jobs=self.cfg['jobs_root'],mesh_scout=str(release/'mesh-scout'))
        Path(self.cfg['forge_config']).write_text(json.dumps(host));self.cfg['forge_config_sha256']=sha(Path(self.cfg['forge_config']))

    def load(self,cfg=None):
        path=self.root/'operator.json';path.write_text(json.dumps(cfg or self.cfg));return config.load(path,digest(path.read_bytes()))

    def verified(self,cfg=None):
        with patch.dict(sys.modules,{name[:-3]:None for name in config.RECEIVER_LF_PINS}):
            return config.verify_files(cfg or self.cfg)

    def test_closed_profile_ports_roots_and_whole_approved_cohort(self):
        self.assertEqual(self.load(),self.cfg);self.assertEqual(self.verified()['origin'],self.cfg['extension_origin'])
        for change in [{'mode':'ISOLATED_QA'},{'forge_port':0},{'receiver_port':17553},{'repair':True},
                       {'scripts_root':str(self.runtime)},{'receiver_cohort':'seal-current-unknown'}]:
            with self.subTest(change=change),self.assertRaises(ValueError):self.load({**self.cfg,**change})

    def test_accepted_image16_plus789e0b_source_cohort_and_unknown_mix_hold(self):
        for source in (P04.parent/'p09/candidates/p033-image16/integration/maya').glob('*.py'):
            shutil.copyfile(source,self.scripts/source.name)
        for source in (P04.parent/'p09/candidates/p033-degenerate/source').glob('*.py'):
            shutil.copyfile(source,self.scripts/source.name)
        self.cfg['receiver_code']={p:digest((self.scripts/p).read_bytes()) for p in config.RECEIVER_LF_PINS}
        self.cfg['receiver_cohort']='P03_3_IMAGE16_AND_789e0b'
        self.verified()
        self.cfg['receiver_cohort']='P03_BASE_05b11'
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_P03_PROVENANCE'):self.verified()

    def test_unknown_code_cannot_self_seal_and_source_drift_is_rechecked(self):
        target=self.scripts/'mesh_scout_receiver.py';target.write_bytes(target.read_bytes()+b'\n# unknown patch\n')
        self.cfg['receiver_code'][target.name]=digest(target.read_bytes())
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_P03_PROVENANCE'):self.verified()
        target=self.runtime/'worker.py';target.write_bytes(target.read_bytes()+b'\n# drift\n')
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_RUNTIME_PIN'):self.verified()

    def test_extra_shadow_and_bytecode_hold_before_runtime_import(self):
        for name in ['copy.py','worker.pyc']:
            path=self.runtime/name;path.write_bytes(b'not imported')
            with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_RUNTIME_INVENTORY'):self.verified()
            path.unlink()

    def test_generated_entry_raw_loader_holds_foreign_cache_and_changes_no_global_settings(self):
        cfg_path=self.root/'operator.json';cfg_path.write_text(json.dumps(self.cfg));pin=digest(cfg_path.read_bytes())
        files=prepare.render(cfg_path,pin,self.runtime,self.cfg['runtime_code'])
        script=self.root/'mesh_scout_forge_p04.py';script.write_bytes(files[script.name])
        program=r'''import sys,os,importlib.util,types
from pathlib import Path
p=Path(sys.argv[1]);spec=importlib.util.spec_from_file_location('entry',p);entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
path=list(sys.path);meta=list(sys.meta_path);flag=sys.dont_write_bytecode;env=dict(os.environ)
try:entry._invoke('invalid')
except ValueError as exc:assert str(exc)=='HOLD_OPERATOR_OPERATION',str(exc)
else:raise AssertionError('unknown operation ran')
assert sys.path==path and sys.meta_path==meta and sys.dont_write_bytecode==flag and dict(os.environ)==env
policy=sys.modules['operator_host.config'];policy.verify_loaded_runtime({'runtime_root':entry.RUNTIME})
def denied(expected):
 for check in (lambda:entry._check_cache(entry._source_graph()),lambda:policy.verify_loaded_runtime({'runtime_root':entry.RUNTIME})):
  try:check()
  except ValueError as exc:assert str(exc)==expected,str(exc)
  else:raise AssertionError('modified cache accepted')
runner=sys.modules['runner'];saved=runner.execute;runner.execute=lambda *a,**k:None
denied('HOLD_OPERATOR_LOADED_ALIAS');runner.execute=saved
server=sys.modules['server'];saved=server.Service;server.Service=type('Foreign',(),{})
denied('HOLD_OPERATOR_LOADED_CODE');server.Service=saved
saved=policy.verify_module_code;del policy.verify_module_code
try:entry._check_cache(entry._source_graph())
except ValueError as exc:assert str(exc)=='HOLD_OPERATOR_LOADED_CODE',str(exc)
else:raise AssertionError('deleted expected symbol accepted')
policy.verify_module_code=saved
sys.modules['server']=types.SimpleNamespace(__file__=str(p))
try:entry._invoke('invalid')
except ValueError as exc:assert str(exc)=='HOLD_OPERATOR_MODULE_COLLISION',str(exc)
else:raise AssertionError('foreign cache accepted')
print('RAW_SOURCE_LOADER_NO_MAYA_PASS')'''
        result=subprocess.run([sys.executable,'-I','-B','-c',program,str(script)],capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr);self.assertIn('RAW_SOURCE_LOADER_NO_MAYA_PASS',result.stdout)
        self.assertNotIn(b'allow_isolated',files[script.name]);self.assertNotIn(b'bridge.start',files[script.name])
        self.assertIn(digest(files[script.name]).encode(),files['shelf_MeshScout_FORGE.mel'])
        self.assertNotIn(b'import mesh_scout_forge_p04',files['shelf_MeshScout_FORGE.mel'])
        self.assertEqual(files['shelf_MeshScout_FORGE.mel'].count(b'-style "textOnly" -width 100 -height 32'),2)
        self.assertIn(b'QtCore.QTimer.singleShot(0, _apply)',files['shelf_MeshScout_FORGE.mel'])
        self.assertIn(b'string $p04Shelf = `setParent -query`',files['shelf_MeshScout_FORGE.mel'])
        self.assertIn(b'docTag=True) == tag',files['shelf_MeshScout_FORGE.mel'])
        self.assertNotIn(b'setShelfStyle',files['shelf_MeshScout_FORGE.mel'])

    def test_render_future_destinations_uses_only_exact_reviewed_config_bytes(self):
        future=self.root/'not-installed/operator.json';raw=json.dumps(self.cfg).encode();pin=digest(raw)
        files=prepare.render(future,pin,self.runtime,self.cfg['runtime_code'],config_bytes=raw)
        self.assertFalse(future.exists());self.assertIn('mesh_scout_forge_p04.py',files)
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_GENERATOR_CONFIG'):
            prepare.render(future,pin,self.runtime,self.cfg['runtime_code'],config_bytes=raw+b'\n')

    def test_verified_helper_loads_raw_and_refuses_foreign_attestation_code(self):
        with patch.dict(sys.modules,{'mesh_scout_recovery':None}):
            sys.modules.pop('mesh_scout_recovery',None)
            helper=bootstrap.verified_helper(self.cfg)
            self.assertEqual(Path(helper.__file__),self.scripts/'mesh_scout_recovery.py')
            helper._verify_loaded_code=lambda *_:None
            with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_LOADED_CODE'):
                bootstrap.verified_helper(self.cfg)

    def test_full_dispatch_guard_rechecks_helper_after_activation(self):
        with patch.dict(sys.modules,{'mesh_scout_recovery':None}):
            sys.modules.pop('mesh_scout_recovery',None)
            helper=bootstrap.verified_helper(self.cfg)
            guard=bootstrap.LiveGuard.__new__(bootstrap.LiveGuard)
            guard.cfg=self.cfg;guard.helper=helper;guard.bridge=types.SimpleNamespace(_STATE={});guard.receiver=None;guard.check=lambda:True
            helper._verify_loaded_code=lambda *_:None
            with patch.object(config,'verify_files',lambda _:None),patch.object(config,'verify_loaded_runtime',lambda _:None),self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_LOADED_CODE'):
                guard.full_check()

    def test_wrong_actual_profile_facts_hold_and_missing_existing_receiver_never_starts(self):
        facts={'profile':self.profile,'scripts':self.scripts,'exe':Path(self.cfg['maya_exe'])}
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_PROFILE'):
            bootstrap.validate_existing(self.cfg,{**facts,'profile':self.root})
        with patch.dict(sys.modules,{'mesh_scout_maya':None,'mesh_scout_receiver':None}),self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_START_EXISTING_RECEIVER'):
            bootstrap.validate_existing(self.cfg,facts)

    def test_actual_accepted_live_code_verifier_positive_and_patched_handler_negative(self):
        # New interpreter + ephemeral listener only; no Maya initialization/start.
        program=r'''import sys,tempfile,types,json
from pathlib import Path
sys.path.insert(0,sys.argv[1]);import mesh_scout_maya as bridge,mesh_scout_receiver as native,mesh_scout_recovery as proof
def cell(value):return (lambda:value).__closure__[0]
with tempfile.TemporaryDirectory() as tmp:
 rec=native.Receiver('chrome-extension://'+'a'*32,'s'*40,port=0,import_root=tmp)
 try:
  code=proof._code_at(compile(Path(bridge.__file__).read_bytes(),str(Path(bridge.__file__).resolve()),'exec',dont_inherit=True,optimize=0),('start','dispatch'))
  values={'generation':1,'rec':rec};callback=types.FunctionType(code,bridge.__dict__,closure=tuple(cell(values[n]) for n in code.co_freevars))
  state={'timer_callback':callback};proof._verify_loaded_code(state,rec)
  rec.server.RequestHandlerClass.do_POST=lambda self:None
  try:proof._verify_loaded_code(state,rec)
  except ValueError:pass
  else:raise AssertionError('modified actual handler accepted')
 finally:rec.server.shutdown();rec.server.server_close()
print('LIVE_P03_CODE_PROOF_SOURCE_PASS_NO_MAYA')'''
        result=subprocess.run([sys.executable,'-I','-B','-c',program,str(P04.parent/'p09/payload/maya')],capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)


class OperatorContext(Fixture):
    def setup_context(self,runner=None):
        self.receiver.write_receipt=lambda jid:self.write(jid)
        self.receiver.uploads={};self.receiver.queue=queue.Queue()
        bridge=types.SimpleNamespace(_STATE={'ready':queue.Queue(),'busy':None,'pending_receiver':None})
        guard=types.SimpleNamespace(receiver=self.receiver,bridge=bridge,observer=None,check=lambda:True,live=lambda:True,full_check=lambda:True)
        def test_attach(rec,run,port):
            self.assertEqual(port,17557)
            return actual_attach(rec,run,port=0)
        with patch.object(bootstrap,'attach',test_attach):
            context=bootstrap.Context({},guard,runner or (lambda b,c:self.proof(b['source_glb_sha256'])))
        self.addCleanup(lambda:self.close_context(context))
        return context

    def close_context(self,context):
        if context.closed:return
        until=time.monotonic()+3
        if context.companion.active:context.companion.active['cancel'].set()
        while (context.controller.working or context.companion.active is not None) and time.monotonic()<until:time.sleep(.01)
        with patch('ui.maya_panel.close_all',lambda:None):context.close()

    def test_preactivation_terminal_callback_never_adopts_old_job(self):
        old=self.job();context=self.setup_context()
        self.receiver.write_receipt(old['job_uuid'])
        with self.assertRaisesRegex(ValueError,'HOLD_NO_LOCAL_LEDGER'):context.companion.handle('status',old)
        new=self.job();self.receiver.write_receipt(new['job_uuid'])
        self.assertEqual(context.companion.handle('status',new)['status'],'READY')

    def test_inflight_activation_hold_and_fixed_occupied_port_no_fallback(self):
        self.job(status='queued')
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_RECEIVER_BUSY'):self.setup_context()
        self.receiver.jobs={}
        with patch.object(bootstrap,'attach',side_effect=OSError('occupied')):
            self.receiver.write_receipt=lambda _:None;self.receiver.uploads={};self.receiver.queue=queue.Queue()
            guard=types.SimpleNamespace(receiver=self.receiver,bridge=types.SimpleNamespace(_STATE={'ready':queue.Queue(),'busy':None,'pending_receiver':None}),check=lambda:True)
            with self.assertRaises(OSError):bootstrap.Context({},guard,lambda *_:None)
        self.assertFalse(hasattr(self.receiver,'_p04_companion'))

    def test_before_child_source_guard_hold_and_restart_blocks_status_without_losing_cancel(self):
        called=[];context=self.setup_context(lambda b,c:called.append(True))
        new=self.job();self.receiver.write_receipt(new['job_uuid'])
        ready=context.companion.handle('status',new)
        context.guard.full_check=lambda:(_ for _ in ()).throw(ValueError('HOLD_OPERATOR_RUNTIME_PIN'))
        context.companion.handle('inspect',{**new,'receipt_sha256':ready['receipt_sha256']});self.wait(context.companion)
        self.assertEqual(called,[]);self.assertEqual(context.companion.results[new['job_uuid']]['reason'],'HOLD_OPERATOR_RUNTIME_PIN')
        context.guard.check=lambda:(_ for _ in ()).throw(ValueError('HOLD_OPERATOR_RECEIVER_RESTARTED'))
        with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_RECEIVER_RESTARTED'):context.companion.handle('status',new)

    def test_disconnect_reattach_drops_ledger_and_preserves_original_writer(self):
        context=self.setup_context();new=self.job();self.receiver.write_receipt(new['job_uuid'])
        self.assertEqual(context.companion.handle('status',new)['status'],'READY');self.close_context(context)
        self.assertFalse(hasattr(self.receiver,'_p04_companion'))
        again=self.setup_context();self.receiver.write_receipt(new['job_uuid'])
        with self.assertRaisesRegex(ValueError,'HOLD_NO_LOCAL_LEDGER'):again.companion.handle('status',new)

    def test_expiry_no_reobserve_and_exact_active_cancel_after_restart(self):
        def runner(binding,cancel):cancel.wait(2);return self.proof(binding['source_glb_sha256'])
        context=self.setup_context(runner);context.companion.ledger.now=lambda:self.clock[0];context.companion.ledger.ttl=20
        new=self.job();self.receiver.write_receipt(new['job_uuid'])
        ready=context.companion.handle('status',new)
        context.companion.handle('inspect',{**new,'receipt_sha256':ready['receipt_sha256']})
        self.clock[0]=100
        context.guard.check=lambda:(_ for _ in ()).throw(ValueError('HOLD_OPERATOR_RECEIVER_RESTARTED'))
        self.assertEqual(context.companion.handle('status',new)['status'],'RUNNING')
        context.companion.handle('cancel',{**new,'receipt_sha256':ready['receipt_sha256']});self.wait(context.companion)
        self.assertEqual(context.companion.results[new['job_uuid']]['status'],'HOLD')
