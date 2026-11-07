"""Normal artist-review → guide job, including source preservation and a mid-fit substitution."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from p05.pipeline import analyze
from p05.seal import decode,encode,sha
from p05.tests.fixture import fixture
from p05.tests.test_geometry_input import glb
from p06.proposal import propose
from p06.sheet import prepare,review_from_sheet
from p06.tests.test_proposal import annulus_glb
from p06_guides.job import generate


def small_ring():
    raw=annulus_glb()
    size=struct.unpack_from("<I",raw,12)[0]
    doc=json.loads(raw[20:20+size])
    doc["nodes"][0]["scale"]=[.01,.01,.01]
    return glb(doc,raw[28+size:])


class ConfirmedGuideHandoff(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="p06b-flow-")
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        with patch("p05.tests.fixture.model",small_ring):
            base=fixture(root,raw=True)
        analysis=analyze(*base)
        ab=(analysis/"analysis.json").read_bytes()
        snap=decode(ab)["snapshot_sha256"]
        seed=root/"marks.json"
        seed.write_bytes(encode({"schema":"facial-projection-seeds/v1","analysis_sha256":sha(ab),"snapshot_sha256":snap,
             "camera":{"direction":"+Z","bounds":[-.024,-.024,.024,.024],"width":192,"height":192},
             "marks":[{"id":"eye_a","title":"First ring","label":"EYE","min_fraction":.60,
                       "polygon":[[12,12],[180,12],[180,180],[12,180]],"holes":[[[64,64],[128,64],[128,128],[64,128]]]}]}))
        sheet=prepare(*base,analysis,sha(ab),seed)
        sh=sha((sheet/"manifest.json").read_bytes())
        candidate,=decode((sheet/"proposals.json").read_bytes())["candidates"]
        choice=root/"decisions.json"
        choice.write_bytes(encode({"schema":"semantic-decisions/v1","analysis_sha256":sha(ab),"snapshot_sha256":snap,
            "regions":[dict(**s,label="EYE",decision="confirm",protect=False,intentional_asymmetry=False,
                            loops=["eye_loop"]) for s in candidate["regions"]],"symmetry":[]}))
        semantic=review_from_sheet(*base,analysis,sha(ab),seed,sheet,sh,choice)
        se=sha((semantic/"plan.json").read_bytes())
        pr=propose(*base,analysis,sha(ab),choice,semantic,se)
        h=sha((pr/"proposal.json").read_bytes())
        self.args=(*base,analysis,sha(ab),seed,sheet,sh,choice,semantic,se,pr,h)
        self.baseline={p:p.read_bytes() for p in (base[0]/"evidence.json",base[1]/"payload.glb",base[1]/"receipt.json",
                      analysis/"analysis.json",sheet/"review.html",choice,semantic/"plan.json",pr/"proposal.json")}

    def test_normal_cli_emits_only_confirmed_periodic_guide_and_immutable_copy(self):
        keys=("run","original","reports","evidence-sha","out-root","analysis","analysis-sha","seeds","sheet",
              "sheet-sha","decisions","semantic","semantic-sha","proposal","proposal-sha")
        cmd=[sys.executable,"-B","-m","p06_guides"]
        for key,value in zip(keys,self.args):cmd.extend(["--"+key,str(value)])
        ran=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
        self.assertEqual(ran.returncode,0,ran.stderr)
        result=json.loads(ran.stdout)
        sub=self.args[4]/result["job"]
        man=(sub/"manifest.json").read_bytes()
        self.assertEqual(result["manifest_sha256"],sha(man))
        for name,digest in decode(man)["files"].items():
            self.assertEqual(sha((sub/name).read_bytes()),digest)
        guide=decode((sub/"guides.json").read_bytes())
        eye,=guide["curves"]
        self.assertEqual((eye["id"],eye["degree"],eye["form"]),("eye_a",3,"periodic"))
        self.assertEqual(eye["verification"]["winding"],1)
        self.assertLess(eye["verification"]["continuous_one_sided_distance_upper_m"],.0005)
        self.assertEqual(sha((sub/"witnesses.json").read_bytes()),guide["witnesses_sha256"])
        self.assertEqual((sub/"source.glb").read_bytes(),self.baseline[self.args[1]/"payload.glb"])
        for path,raw in self.baseline.items():self.assertEqual(path.read_bytes(),raw)

    def test_late_visual_substitution_yields_no_new_job(self):
        from p06_guides.fit import fit_band
        image=self.args[8]/"preview.png"
        before=set(self.args[4].iterdir())
        def swap(*args,**kwargs):
            result=fit_band(*args,**kwargs)
            image.write_bytes(image.read_bytes()+b"changed")
            return result
        with patch("p06_guides.job.fit_band",side_effect=swap),self.assertRaisesRegex(ValueError,"HOLD_INPUT_PIN"):
            generate(*self.args)
        self.assertEqual(set(self.args[4].iterdir()),before)

    def test_different_proposal_pin_yields_no_new_job(self):
        before=set(self.args[4].iterdir())
        with self.assertRaisesRegex(ValueError,"HOLD_INPUT_PIN"):
            generate(*self.args[:-1],"0"*64)
        self.assertEqual(set(self.args[4].iterdir()),before)
