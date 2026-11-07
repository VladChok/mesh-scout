"""Publish this review only after the separately audited final stage is frozen."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
P04 = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(prepared_name, shelf_name):
    prepared_path = HERE / prepared_name
    shelf_path = HERE / shelf_name
    prepared = json.loads(prepared_path.read_bytes())
    shelf = json.loads(shelf_path.read_bytes())
    assert prepared['status'] == 'PREPARED_NOT_INSTALLED'
    assert prepared['source_cohort_matches_current']
    assert shelf['status'] == 'PASS' and shelf['current_runtime14_match']
    sys.path.insert(0, str(P04))
    from operator_host.config import RUNTIME_FILES
    files = sorted(RUNTIME_FILES | {
        'operator_host/deploy.py', 'build_overlay.py',
        'extension/forge-background.js', 'extension/forge-controller.js',
        'extension/forge-ui.js',
    })
    source_pins = {'p04/' + name: sha(P04 / name) for name in files}
    style_note = ('Its style callback is cosmetic and restricted to the captured shelf path with the exact owned DocTag.'
                  if 'QTimer.singleShot' in (P04/'operator_host/prepare.py').read_text(encoding='utf8')
                  else 'Its native shelf presentation does not change the global shelf style or save preferences.')
    refs = [prepared_path, shelf_path, HERE/'production-browser-audit.json',
            HERE/'production-native-entry-audit.json',
            HERE/'production-acl-baseline-audit.json',
            HERE/'production-qa-baseline-comparison.json', HERE/'operator-focused.log']
    consolidated = P04.parent.parent/'p04-tests.json'
    suites = json.loads(consolidated.read_bytes())
    assert len(suites) == 4 and all(row['exit_code'] == 0 for row in suites)
    result = {
        'schema': 'p04-independent-operator-host-review/v1',
        'verdict': 'ACCEPT_PREPARED_WITH_LIMITS',
        'blocking_findings': [],
        'deployment_state': 'PREPARED_NOT_INSTALLED_NOT_ACTIVATED',
        'deployment_manifest_sha256': prepared['manifest_sha256'],
        'reviewed_source_sha256': source_pins,
        'runtime_files': 14,
        'prepared_files': 193,
        'existing_replacements': 3,
        'new_files': 190,
        'frozen_rc02_files': 167,
        'extension_neighbors_preserved': 41,
        'qa_primary_extension_comparison': {
            'files': 44, 'raw_byte_identical': 43,
            'only_raw_difference': 'popup.css: 75 CRLF changed to LF in disposable QA',
            'primary_popup_css_lf_sha_equals_qa': True,
            'executable_program_bytes_differ': False,
            'actual_primary_all44_equal_prepared_baseline': True,
        },
        'reviewer_executed_checks': {'new_operator_python': 12, 'status': 'PASS'},
        'consolidated_checks_observed': {
            'source_python': 61, 'source_node': 8,
            'reviewer_python': 51, 'reviewer_node': 7,
            'total_current_p04': 127, 'status': 'PASS',
            'record_sha256': sha(consolidated),
            'runner': 'ROOT_AGENT_NOT_THIS_REVIEW_TURN',
        },
        'evidence_sha256': {p.name: sha(p) for p in refs},
        'validated_boundaries': [
            'Exact primary profile; receiver 17556 and FORGE 17557 fixed; isolated QA identity cannot substitute.',
            'Existing receiver/origin/token/pair reused only after live handler/code/socket/generation checks; no bridge.start.',
            'Expected raw source symbols, globals, classes and imported dispatch aliases verified before activation and work.',
            'Whole approved P03 cohort, runtime14, frozen RC02 inventory, host/source and four executable pins.',
            'Fresh live terminal ledger only; all preactivation IDs excluded; inflight work refuses activation.',
            'Explicit inspect/cancel/status; exact active cancellation survives TTL/restart without permitting new work.',
            'Shelf entry SHA verified before raw execution; no ordinary-import/pyc trust or foreign module reload.',
            'Disconnect restores only owned state; no automatic scene import, repair, export, autoload or attributes from browser.',
            'All193 stage bytes and real destination baselines checked; three original backups and restore rehearsals exact.',
            'Source payload verified before write-ahead intent; rollback rechecks each row and refuses later user edits.',
            'Read-only OWNER/GROUP/DACL actual target/temp equality required before existing-file replacement; no ACL setter.',
        ],
        'limits': [
            'Reviewer made no primary writes, temporary target files, application reloads or Maya/Chrome launches.',
            'Primary live activation and an inspect through its production wrapper remain NOT_RUN; isolated shelf and browser evidence are distinct.',
            'Actual future target/temp security-descriptor equality is not pre-proven. Authorized apply must HOLD on mismatch; no permission fallback.',
            'SACL is not read, compared or promised; no privilege is enabled.',
            'Scene preservation is a controlled QA harness assertion, not an independent live observation of owner scenes.',
            'Native shelf evidence does not establish normal Maya exit code zero; containment cleanup and normal exit are distinct.',
            'Foreign cached modules or changed primary runtime must HOLD; never clear/reload modules or close unsaved scenes to bypass it.',
            'Diagnostic PASS does not grant asset/topology/artistic acceptance. Fixture scan reports two EXTERNAL_PIVOT issues.',
            'Prepared-source acceptance grants no installation, reload, auth/ACL/pairing or deployment authority.',
        ],
    }
    (HERE/'OPERATOR_HOST_REVIEW.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    text = f'''# Independent operator-host review

**ACCEPT_PREPARED_WITH_LIMITS.** No open blocking source finding in this frozen candidate. Files are prepared; primary installation and activation have not occurred. This review grants no additional deployment authority.

Deployment manifest SHA256: `{prepared['manifest_sha256']}`.

The independent read-only stage audit verified all 193 proposed files against named destination baselines: three existing extension replacements and 190 new files. It checked three original backups plus three byte-exact restore rehearsals, the unchanged 41 extension neighbors, all 14 current P04 runtime files, the approved whole P03.3 receiver cohort, four executable pins, host/config pins and the exact 167-file frozen RC02 inventory. No apply journal existed. Generated entry and shelf bytes reproduced exactly from the sealed configuration. Earlier v2/v3 stage audits are historical and do not authorize this candidate.

The bootstrap verifies actual loaded dispatch code, expected symbols/classes/globals and imported aliases, rather than accepting a status claim or matching disk SHA alone. The recovery attestor is raw-source pinned and independently checked before every use. It reuses the exact existing receiver 17556, origin/token and pairing without starting Bridge. FORGE 17557 has no fallback. Preactivation job IDs cannot acquire new authority, inflight work refuses attachment, and only a new observed terminal callback creates the ledger. Inspect is explicit; exact active cancel/status survive restart or expiry without allowing new work. Disconnect restores only its own hooks. There is no browser-directed scene path, repair, export, scene import or autoload.

The shelf verifies exact outer-entry bytes before executing raw source. {style_note} Final isolated native shelf evidence and its current 14-file source cohort were independently audited in `{shelf_path.name}`. Reviewer inspected artifacts; reviewer did not launch Maya or click its controls.

Reviewer directly ran 12 new operator checks, all PASS: cached-code positive and four substitution/deletion negatives; five fresh-ledger/inflight/restart/fixed-port cases; two deployment drift/rollback-edit cases. The separate consolidated root-run record reports 51 reviewer Python plus 7 reviewer Node checks and 61 source Python plus 8 source Node checks, all 127 PASS. That broader run was observed from its recorded results, not rerun in this final review. Historical six RC02 reviewer repeats are not distinct from the retained 184 RC02 checks.

Actual isolated current-P03.3 browser artifacts independently passed source/receipt byte hashes, local terminal provenance, store/state/host/report/manifest linkage, numeric summary recomputation, displayed proof hashes, and 31 PNGs for each Clean/Raw case. Both fixtures contain 24 vertices, 12 triangles and one texture; their scan has two `EXTERNAL_PIVOT` issues. Asset, topology and artistic acceptance remain `NOT_VERIFIED`. Historical native-entry evidence separately verifies preserved source/receipt bytes and its executed 14-file cohort, READY/disconnect/reattach and old-callback denial. Its old prepare.py pin is not presented as the final shelf cohort.

The final browser QA extension baseline is byte-identical to the actual installed 44-file baseline in 43 files. The sole raw difference is `popup.css`: its 75 CRLF sequences are LF in disposable QA; normalizing only CRLF to LF reproduces the recorded QA hash exactly. No executable program bytes differ. Reviewer re-read all 44 actual installed files and confirmed their exact agreement with the prepared baseline. Production and raw QA evidence bytes remain unchanged; this measured variation is recorded in `production-qa-baseline-comparison.json`.

The file deployer verifies source payload before its write-ahead intent, holds verified restore bytes and rechecks each rollback target immediately before mutation. Its Windows permission guard reads actual target and temporary-file **owner, group and DACL** with GetFileSecurityW and requires exact equality before replacement. It uses no ACL setters or permission fallback. The three existing destination descriptors were read only. Comparing a file to its parent does not prove a future temporary file descriptor; actual target/temp equality remains a mandatory apply-time gate. SACL is outside this claim. See [GetFileSecurityW](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getfilesecurityw).

Primary live activation and an Inspect through that production wrapper remain **NOT_RUN**. The isolated shelf proof and generic P03.3 browser-to-FORGE proof are distinct. Scene preservation is a controlled harness assertion, not independent observation of the owner's unsaved scenes. Changed live code, foreign module caches, occupied ports or permission mismatch must HOLD; they do not justify clearing modules, forcing scene closure, changing permissions or weakening pins.

Native shelf QA cleanup must not be described as normal Maya exit code zero: the parent observed its containment job empty, while the child exit-code field was null. This review makes no stronger process-exit claim.

Exact reviewed source pins, evidence hashes and remaining limits are in `OPERATOR_HOST_REVIEW.json`. All published paths are relative or descriptive; no private absolute roots, pairing secrets or security descriptors are published.
'''
    (HERE/'OPERATOR_HOST_REVIEW.md').write_text(text, encoding='utf8')
    print(json.dumps({'verdict': result['verdict'], 'manifest_sha256': prepared['manifest_sha256'], 'json_sha256':sha(HERE/'OPERATOR_HOST_REVIEW.json'), 'markdown_sha256':sha(HERE/'OPERATOR_HOST_REVIEW.md')}))


if __name__ == '__main__':
    main(*sys.argv[1:])
