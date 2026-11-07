"""Source fixtures only: no browser, IDB, app, native host or actual history."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from p04.build_overlay import BASE,build,inventory
from p04.qa.preview_compat import approved_manifest,rebuild,REQUIRED,ADDONS,SUFFIX,ROUTE,FOLD,sha

P04=Path(__file__).resolve().parents[1]
APPROVED=P04.parent/'p09/candidates/p033-image16/integration/extension'


def approved_source(destination):
    shutil.copytree(BASE,destination)
    for path in APPROVED.iterdir():
        if path.is_file():shutil.copyfile(path,destination/path.name)
    return destination


def overlay_before_repair(source,destination):
    shutil.copytree(source,destination)
    for name in ADDONS:shutil.copyfile(P04/'extension'/name,destination/name)
    bg=(destination/'background.js').read_text(encoding='utf8')
    anchor='  if (sender.id!==chrome.runtime.id) return false;'
    assert bg.count(anchor)==1
    (destination/'background.js').write_text(bg.replace(anchor,anchor+ROUTE)+SUFFIX,encoding='utf8',newline='\n')
    html=(destination/'review.html').read_text(encoding='utf8')
    (destination/'review.html').write_text(html.replace('</body>','<script src="forge-ui.js"></script></body>'),encoding='utf8',newline='\n')
    return destination


class PreviewCompatibility(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='p04-preview-source-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source=approved_source(self.root/'source')

    def test_closed13_folds_known_code_without_changing_core_or_inert_neighbors(self):
        old=inventory(self.source)
        record=build(self.root/'fixed',source_root=self.source,source_inventory=old,source_label='approved-image16-source-fixture')
        self.assertEqual(record['historySupport'],'VERIFIED_IMAGE16_COMPLETED_HISTORY')
        fixed=self.root/'fixed';manifest=json.loads((fixed/'recovery-machine-cohort.json').read_bytes())
        self.assertEqual(tuple(manifest['extensionFiles']),REQUIRED)
        self.assertEqual(manifest['receiverFiles'],approved_manifest()['receiverFiles'])
        for name in REQUIRED:self.assertEqual(sha((fixed/name).read_bytes()),manifest['extensionFiles'][name])
        for name in ['recovery-machine.js','review-retirement.js','recovery-core.js','review-controller.js','review-store.js']:
            self.assertEqual((fixed/name).read_bytes(),(self.source/name).read_bytes())
        for name in ADDONS:self.assertEqual((fixed/name).read_bytes(),(P04/'extension'/name).read_bytes())
        bg=(fixed/'background.js').read_bytes();review=(fixed/'review-ui.js').read_bytes()
        self.assertNotIn(SUFFIX.encode(),bg);self.assertIn((fixed/'forge-controller.js').read_bytes(),bg)
        self.assertIn((fixed/'forge-background.js').read_bytes(),bg);self.assertIn((fixed/'forge-ui.js').read_bytes(),review)
        self.assertNotIn(b'<script src="forge-ui.js">',(fixed/'review.html').read_bytes())
        self.assertEqual(inventory(self.source),old)

    def test_current_v4_repair_changes_exactly_five_files_and_retains_all_other_bytes(self):
        bad=overlay_before_repair(self.source,self.root/'v4')
        before=inventory(bad);report=rebuild(bad);after=inventory(bad)
        self.assertEqual({name for name in before if before[name]!=after[name]},set(report['changed_files']))
        self.assertEqual(set(report['changed_files']),{'background.js','review-ui.js','direct-popup.js','review.html','recovery-machine-cohort.json'})
        self.assertEqual(set(before),set(after));self.assertFalse(report['core_verifiers_changed']);self.assertFalse(report['history_migration'])

    def test_modified_required_source_cannot_self_seal_with_matching_caller_inventory(self):
        p=self.source/'recovery-core.js';p.write_bytes(p.read_bytes()+b'\n// unknown source\n')
        with self.assertRaisesRegex(ValueError,'HOLD_PREVIEW_CURRENT_SOURCE'):
            build(self.root/'bad',source_root=self.source,source_inventory=inventory(self.source),source_label='self-sealed-unknown')

    def test_rehashed_tamper_extra_keys_and_receiver_drift_are_unknown_cohorts(self):
        original=(self.source/'recovery-machine-cohort.json').read_bytes()
        for mutation in [lambda d:d['extensionFiles'].update({'recovery-core.js':'a'*64}),
                         lambda d:d['extensionFiles'].update({'extra.js':'a'*64}),
                         lambda d:d['receiverFiles'].update({'mesh_scout_receiver.py':'a'*64})]:
            data=json.loads(original);mutation(data)
            (self.source/'recovery-machine-cohort.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,'HOLD_PREVIEW_UNKNOWN_COHORT'):
                build(self.root/('bad-'+str(len(list(self.root.iterdir())))),source_root=self.source,source_inventory=inventory(self.source),source_label='unapproved')
        (self.source/'recovery-machine-cohort.json').write_bytes(original)

    def test_unapproved_addition_code_is_not_folded_or_blessed(self):
        bad=overlay_before_repair(self.source,self.root/'v4')
        target=bad/'forge-controller.js';target.write_bytes(target.read_bytes()+b'\n// unknown\n')
        before=inventory(bad)
        with self.assertRaisesRegex(ValueError,'HOLD_PREVIEW_P04_SOURCE'):rebuild(bad)
        self.assertEqual(inventory(bad),before)

    def test_legacy9_remains_explicit_empty_history_only(self):
        record=build(self.root/'legacy')
        self.assertEqual(record['historySupport'],'ISOLATED_EMPTY_HISTORY_ONLY')
        self.assertEqual(len(json.loads((self.root/'legacy/recovery-machine-cohort.json').read_bytes())['extensionFiles']),9)
        self.assertIn(SUFFIX.encode(),(self.root/'legacy/background.js').read_bytes())
