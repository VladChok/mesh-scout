"""Two actual vendor encoders; no rewrite of captured or receiver GLBs."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
P04=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P04))
from build_overlay import build

class ProducerCompatibility(unittest.TestCase):
    def test_actual_writer_preserves_all_binary_and_nonmetadata_fields(self):
        original=P04.parent/'p09/payload/extension/vendor/webglripper/webglripper.js'
        before=hashlib.sha256(original.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory(dir=P04/'review') as tmp:
            overlay=Path(tmp)/'overlay';record=build(overlay)
            self.assertEqual(record['producer_metadata_profile'],'p04-scene-provenance/v1')
            result=subprocess.run(['node',str(P04/'review/producer_probe.js'),str(original),str(overlay/'vendor/webglripper/webglripper.js'),str(P04.parent/'demo/textures/albedo.png')],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('PAIRED_REAL_WRITER_METADATA_ONLY_PASS',result.stdout)
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),before)

if __name__=='__main__':unittest.main(verbosity=2)
