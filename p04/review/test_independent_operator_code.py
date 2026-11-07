"""No Maya execution: actual pinned-source cache/dispatch substitution probes."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

P04=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(P04),str(P04.parent)]
from p04.operator_host import bootstrap,config,prepare

def module_from_source(name):
    path=P04/(name+'.py');module=types.ModuleType(name);module.__file__=str(path)
    exec(compile(path.read_bytes(),str(path),'exec',dont_inherit=True,optimize=0),module.__dict__)
    return module

class LiveCode(unittest.TestCase):
    def checkers(self):
        with tempfile.TemporaryDirectory(dir=P04/'review') as tmp:
            cfg=Path(tmp)/'config.json';cfg.write_text(json.dumps({'scripts_root':str(Path(tmp)/'scripts')}),encoding='utf8')
            pins={name:hashlib.sha256((P04/name).read_bytes()).hexdigest() for name in config.RUNTIME_FILES}
            source=prepare.render(cfg,hashlib.sha256(cfg.read_bytes()).hexdigest(),P04,pins)['mesh_scout_forge_p04.py']
            ns={'__name__':'review_generated_operator_entry'}
            exec(compile(source,str(Path(tmp)/'entry.py'),'exec'),ns)
            graph={}
            for relative in config.RUNTIME_FILES:
                name=relative[:-3].replace('/','.')
                if name.endswith('.__init__'):name=name[:-9]
                graph[name]=(P04/relative,(P04/relative).read_bytes(),relative.endswith('/__init__.py'))
            yield lambda:config.verify_loaded_runtime({'runtime_root':str(P04)})
            yield lambda:ns['_check_cache'](graph)

    def test_matching_cached_modules_are_accepted(self):
        for check in self.checkers():
            with patch.dict(sys.modules,{'runner':module_from_source('runner'),'server':module_from_source('server')}):check()

    def test_replaced_imported_dispatch_alias_is_rejected(self):
        for check in self.checkers():
            fake=module_from_source('runner');foreign=lambda *a,**k:None
            fake.execute=foreign
            self.assertIs(fake.PinnedForge.__call__.__globals__['execute'],foreign)
            with self.subTest(check=check),patch.dict(sys.modules,{'runner':fake}):
                with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_'):check()

    def test_missing_expected_class_is_rejected(self):
        for check in self.checkers():
            fake=module_from_source('runner');del fake.PinnedForge
            with self.subTest(check=check),patch.dict(sys.modules,{'runner':fake}):
                with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_'):check()

    def test_foreign_service_class_is_rejected(self):
        for check in self.checkers():
            fake=module_from_source('server');fake.Service=type('ForeignService',(),{})
            with self.subTest(check=check),patch.dict(sys.modules,{'server':fake}):
                with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_'):check()

    def test_postactivation_attestor_replacement_is_rejected_before_call(self):
        path=P04.parent/'p09/payload/maya/mesh_scout_recovery.py'
        cfg={'scripts_root':str(path.parent),'receiver_code':{path.name:hashlib.sha256(path.read_bytes()).hexdigest()},'receiver_cohort':'P03_BASE_05b11'}
        with patch.dict(sys.modules,{'mesh_scout_recovery':None}):
            helper=bootstrap.verified_helper(cfg)
            self.assertIs(bootstrap.verified_helper(cfg),helper)
            calls=[];helper._verify_loaded_code=lambda *args:calls.append(args)
            guard=bootstrap.LiveGuard.__new__(bootstrap.LiveGuard)
            guard.cfg=cfg;guard.helper=helper;guard.bridge=types.SimpleNamespace(_STATE={});guard.receiver=object();guard.check=lambda:True
            with patch.object(config,'verify_files'),patch.object(config,'verify_loaded_runtime'):
                with self.assertRaisesRegex(ValueError,'HOLD_OPERATOR_LOADED_CODE'):guard.full_check()
            self.assertEqual(calls,[])

if __name__=='__main__':unittest.main(verbosity=2)
