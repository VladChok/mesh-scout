"""Overlay preserves an explicitly pinned P03 installation snapshot."""
from pathlib import Path
import shutil
import tempfile
import unittest
from p04.build_overlay import BASE, build, inventory


class OperatorOverlayTests(unittest.TestCase):
    def test_current_snapshot_preserves_every_untouched_neighbor(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'installed';shutil.copytree(BASE,source)
            (source/'review-retirement.js').write_bytes(b'// accepted newer neighbor\r\n')
            before=inventory(source)
            result=build(root/'overlay',source_root=source,source_inventory=before,source_label='observed-p03-test')
            self.assertIsNone(result['base_commit'])
            self.assertEqual(result['observed_source_profile'],'observed-p03-test')
            after=inventory(root/'overlay')
            changed={name for name in before if before[name]!=after[name]}
            self.assertEqual(changed,{'background.js','review.html','vendor/webglripper/webglripper.js'})
            self.assertEqual(set(after)-set(before),{'forge-controller.js','forge-background.js','forge-ui.js','P04_Overlay.json'})
            self.assertEqual(inventory(source),before)
            self.assertEqual((root/'overlay/review-retirement.js').read_bytes(),b'// accepted newer neighbor\r\n')

    def test_missing_pin_drift_or_existing_overlay_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';shutil.copytree(BASE,source)
            for kwargs in [dict(source_root=source),dict(source_root=source,source_inventory={},source_label='drift')]:
                with self.assertRaisesRegex(ValueError,'HOLD_SOURCE_SNAPSHOT'):build(root/'out',**kwargs)
            (source/'forge-controller.js').write_bytes(b'existing')
            with self.assertRaisesRegex(ValueError,'HOLD_OVERLAY_ALREADY_PRESENT'):
                build(root/'out',source_root=source,source_inventory=inventory(source),source_label='existing')


if __name__=='__main__':unittest.main()
