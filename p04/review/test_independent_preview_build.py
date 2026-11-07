"""Independent source closure checks; temporary copies only, no browser/DB/DCC."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
IMAGE16 = REPO/'p09/candidates/p033-image16/integration/extension'
sys.path.insert(0, str(REPO))
from p04 import build_overlay
from p04.qa import preview_compat as compat


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ClosedPreviewBuild(unittest.TestCase):
    def accepted_base(self, destination):
        # IMAGE16 integration is a 14-file accepted overlay, not a full vendor
        # distribution. Reconstruct its full source from repository references.
        shutil.copytree(build_overlay.BASE, destination)
        for path in destination.rglob('*'):
            if path.is_file() and path.suffix != '.zip':
                path.write_bytes(path.read_bytes().replace(b'\r\n',b'\n'))
        for path in IMAGE16.iterdir():
            if path.is_file():
                shutil.copyfile(path, destination/path.name)
        return destination

    def temporary(self):
        # Every recursively cleaned temporary target is our own child of review.
        temp = tempfile.TemporaryDirectory(prefix='preview-review-', dir=HERE)
        self.assertTrue(Path(temp.name).resolve().is_relative_to(HERE.resolve()))
        self.addCleanup(temp.cleanup)
        return Path(temp.name)

    def test_approved_image16_build_folds_exact_source_and_closes_all_thirteen(self):
        root = self.temporary()
        base = self.accepted_base(root/'accepted')
        original = build_overlay.inventory(base)
        out = root/'out'
        record = build_overlay.build(out, source_root=base, source_inventory=original, source_label='REVIEW_SYNTHETIC_BUILD_FROM_APPROVED_IMAGE16')
        self.assertEqual(build_overlay.inventory(base), original)
        self.assertEqual(record['recovery_compatibility'], 'IMAGE16_CLOSED13_P04')
        proof = record['recovery_proof']
        self.assertEqual(proof['changed_files'], sorted(['background.js','review-ui.js','direct-popup.js','review.html','recovery-machine-cohort.json']))
        self.assertFalse(proof['core_verifiers_changed'])
        self.assertFalse(proof['history_migration'])
        manifest = json.loads((out/'recovery-machine-cohort.json').read_bytes())
        self.assertEqual(set(manifest['extensionFiles']), set(compat.REQUIRED))
        self.assertTrue(all(sha(out/name) == pin for name, pin in manifest['extensionFiles'].items()))
        for name in ['recovery-core.js','recovery-machine.js','review-retirement.js']:
            self.assertEqual((out/name).read_bytes(), (IMAGE16/name).read_bytes())
        self.assertEqual(manifest['receiverFiles'], json.loads((IMAGE16/'recovery-machine-cohort.json').read_bytes())['receiverFiles'])
        bg = (out/'background.js').read_bytes()
        ui = (out/'review-ui.js').read_bytes()
        for name in ['forge-controller.js','forge-background.js']:
            self.assertIn((REPO/'p04/extension'/name).read_bytes(), bg)
            self.assertEqual(sha(out/name), sha(REPO/'p04/extension'/name))
        self.assertIn((REPO/'p04/extension/forge-ui.js').read_bytes(), ui)
        self.assertNotIn(compat.SUFFIX.encode(), bg)
        self.assertNotIn(compat.TAG, (out/'review.html').read_text(encoding='utf8'))
        for name in ['background.js','review-ui.js','direct-popup.js']:
            subprocess.run(['node','--check',str(out/name)],check=True,capture_output=True)

    def test_unknown_required_source_is_not_recognized_by_matching_caller_inventory(self):
        root = self.temporary()
        for i, name in enumerate(compat.REQUIRED):
            with self.subTest(file=name):
                source = root/('source'+str(i))
                self.accepted_base(source)
                with (source/name).open('ab') as file:
                    file.write(b'\n/* unknown reviewer fixture */\n')
                # A caller's matching observed hash is not approval of new code.
                with self.assertRaisesRegex(ValueError, 'HOLD_PREVIEW_'):
                    build_overlay.build(root/('out'+str(i)), source_root=source,
                                        source_inventory=build_overlay.inventory(source), source_label='UNKNOWN_HASH_IS_NOT_AUTHORITY')

    def test_unknown_cohort_with_self_consistent_replacement_pin_is_rejected(self):
        root = self.temporary()
        source = root/'source'
        self.accepted_base(source)
        with (source/'recovery-machine.js').open('ab') as file:
            file.write(b'\n/* unknown but self-consistently hashed */\n')
        cohort = json.loads((source/'recovery-machine-cohort.json').read_bytes())
        cohort['extensionFiles']['recovery-machine.js'] = sha(source/'recovery-machine.js')
        (source/'recovery-machine-cohort.json').write_text(json.dumps(cohort,indent=2)+'\n',encoding='utf8')
        with self.assertRaisesRegex(ValueError, 'HOLD_PREVIEW_UNKNOWN_COHORT'):
            build_overlay.build(root/'out', source_root=source,
                                source_inventory=build_overlay.inventory(source), source_label='SELF_SEALED_TAMPER')


if __name__ == '__main__':
    unittest.main()
