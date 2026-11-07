import hashlib
import inspect
import json
from pathlib import Path
import sys
import tempfile
import unittest

P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04))
from ui.demo import verify_bundle
from process_tree import execute, Tree
from runner import PinnedForge


class OperatorDemoTests(unittest.TestCase):
    def test_product_runner_limits_remain_default_and_not_operator_wire_arguments(self):
        args=inspect.signature(execute).parameters
        self.assertEqual(args['memory_limit'].default,4*1024**3)
        self.assertEqual(args['process_limit'].default,8)
        self.assertNotIn('memory_limit',inspect.signature(PinnedForge).parameters)
        for kwargs in [dict(memory_limit=17*1024**3),dict(process_limit=33),dict(memory_limit=True)]:
            with self.assertRaisesRegex(ValueError,'HOLD_PROCESS_LIMITS'):
                Tree(None,**kwargs)

    def test_demo_rejects_unmanifested_and_mutated_source_before_any_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'repo').mkdir();source=root/'repo/source.py';source.write_text('# owned demo source')
            record={'schema':'mesh-scout-p04-operator-demo/v1','files':{'repo/source.py':hashlib.sha256(source.read_bytes()).hexdigest()}}
            manifest=root/'bundle.json';manifest.write_text(json.dumps(record));pin=hashlib.sha256(manifest.read_bytes()).hexdigest()
            extra=root/'repo/shadow.py';extra.write_text('raise RuntimeError()')
            with self.assertRaisesRegex(ValueError,'HOLD_DEMO_SOURCE_INVENTORY'):
                verify_bundle(root,pin)
            extra.unlink();source.write_text('# changed')
            with self.assertRaisesRegex(ValueError,'HOLD_DEMO_SOURCE_PIN'):
                verify_bundle(root,pin)
            with self.assertRaisesRegex(ValueError,'HOLD_DEMO_MANIFEST_PIN'):
                verify_bundle(root,'0'*64)
