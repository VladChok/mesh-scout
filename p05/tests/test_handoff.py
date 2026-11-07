import json
from pathlib import Path
import tempfile
import unittest
from p05.forge_handoff import analyze_forge_job
from p05.seal import encode, sha
from p05.tests.fixture import fixture


class HandoffTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="p05-bridge-test-")
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        r,orig,reports,_,self.out=fixture(root,raw=True)
        self.name="p04-"+"a"*32
        self.r=r.rename(r.parent/self.name)
        self.evidence=self.r/"evidence.json"
        e=json.loads(self.evidence.read_bytes())
        # The untrusted prefix is unrelated to the trusted source. Only the locator component may be used.
        e["forge"]["diagnostic"]=str(root/"DO_NOT_OPEN"/reports.name/"untrusted-filename.exe")
        self.evidence.write_bytes(encode(e))
        self.host=root/"host"
        self.host.mkdir()
        self.op=self.host/"operator.json"
        self.op.write_bytes(encode(dict(schema="mesh-scout-forge-operator-host/v1",output_root=str(self.r.parent),
            import_root=str(orig.parent),jobs_root=str(reports.parents[2]),scripts_root=str(root/"scripts"),
            pair_path=str(root/"NEVER_READ_OR_CREATE"))))
        self.base=[self.op,sha(self.op.read_bytes()),self.name,sha(self.evidence.read_bytes()),self.out]

    def test_pinned_handoff_raw_original_is_untouched(self):
        got=analyze_forge_job(*self.base)
        a=json.loads((got/"analysis.json").read_bytes())
        self.assertEqual(a["snapshot"]["mode"],"raw_preserve")
        self.assertEqual(a["structure"]["regions"][0]["anatomy"],"UNKNOWN")
        self.assertTrue((got/"atlas.html").is_file())

    def test_untrusted_locator_cannot_change_input_roots_or_output(self):
        for idx,val,code in ((1,"a"*64,"OPERATOR_PIN"),(2,"../"+self.name,"OPERATOR_JOB"),
                             (3,"b"*64,"EVIDENCE_PIN"),(4,self.host,"OUTPUT_OVERLAPS_INPUT")):
            args=list(self.base);args[idx]=val
            with self.subTest(code=code),self.assertRaisesRegex(ValueError,"HOLD_"+code):
                analyze_forge_job(*args)
        self.assertEqual(list(self.out.iterdir()),[])

    def test_no_disk_scan_or_latest_job_fallback(self):
        e=json.loads(self.evidence.read_bytes())
        e["forge"]["diagnostic"]="wrong.json"
        self.evidence.write_bytes(encode(e))
        self.base[3]=sha(self.evidence.read_bytes())
        with self.assertRaisesRegex(ValueError,"HOLD_FORGE_LOCATOR"):
            analyze_forge_job(*self.base)
        self.assertEqual(list(self.out.iterdir()),[])
