"""Produce the independent review from observed checks and completed artifact audit."""
import hashlib
import json
from pathlib import Path
from datetime import datetime,timezone

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

checks=json.loads((HERE/'checks.json').read_bytes())
native=json.loads((HERE/'native-artifacts-final-report.json').read_bytes())
native_dir=REPO.parent/'native-final-report'
cohort=json.loads((native_dir/'source-cohort.json').read_bytes())
assert checks['all_pass'] and not checks['tracked_p09_diff']
assert all(sha(REPO/name)==pin for name,pin in checks['source_sha256'].items())
assert all(sha(REPO/name)==pin for name,pin in cohort.items())
assert len(native['cases'])==4
assert [(c['status'],c.get('images')) for c in native['cases']]==[('PASS',31),('PASS',31),('HOLD',None),('HOLD',None)]
assert all(c.get('stale_hold_reason') is None for c in native['cases'])
assert all(c.get('summary_matches_actual_bound_report') is True for c in native['cases'] if c['status']=='PASS')
report=dict(schema='mesh-scout-p04-independent-review/v1',utc=datetime.now(timezone.utc).isoformat(),
    verdict='P04_SOURCE_QA_ACCEPT_WITH_LIMITS',reviewer_role='INDEPENDENT_OF_IMPLEMENTING_WORKER',
    source_base='05b11c68058aa7dd78a948417041cc1b5f502fda',open_findings=[],
    fixed_findings=[
      dict(id='P04-REV-01',priority='P2',problem='Active inspect could not be cancelled after receipt expiry',reproduction='Observe at1 ttl20; start at20; advance to22; cancel returned HOLD_EXPIRED_RECEIPT without setting event',verification='test_active_cancel_remains_possible_after_receipt_expiry PASS; only active exact-binding status/cancel bypass expiry; new inspect/final PASS remain ledger-gated'),
      dict(id='P04-REV-02',priority='P2',problem='Successful PASS retained stale HOLD_FORGE_UNCONFIRMED reason and UI displayed both',reproduction='Observed native-attempt-03 supported Clean/Raw JSON; reproduced test_verified_mapping_never_retains_hold_reason',verification='Focused regression PASS; final native Clean/Raw reason absent')],
    tests=dict(reviewer_owned=33,reviewer_python=26,reviewer_node=7,independently_executed_existing_RC02=6,total_executed_by_reviewer=39,all_pass=True),
    checks_sha256=sha(HERE/'checks.json'),source_sha256=checks['source_sha256'],
    native_final_source_cohort_sha256=sha(native_dir/'source-cohort.json'),native_final_cohort_matches_reviewed_source=True,
    native_audit_sha256=sha(HERE/'native-artifacts-final-report.json'),native_audit=native,
    authority_review=dict(local_live_receiver_ledger=True,sha_is_not_authentication=True,extension_owned_explicit_action=True,closed_wire=True,original_and_exact_receipt_bytes=True,selected_metadata_declarative=True,terminal_clean_raw_partial_distinct=True,read_only_diagnose_only=True,repair_export_routes=False,rc02_unmodified_and_exact_inventory_verified=True,summary_bound_to_actual_report_bytes=True,unknown_metrics_not_zero=True,published_logs_sanitized=True),
    limits=[
      'No actual Chrome/browser button E2E run or primary installation: NOT_RUN/BLOCKED for browser E2E acceptance.',
      'Native runs were performed by parent harness; reviewer independently read and verified actual persisted artifacts, never launched Maya/Blender.',
      'Scene preservation and primary applications untouched are harness assertions plus inspected isolation code; reviewer did not independently snapshot Maya scene state.',
      'Missing-image native fixture HOLD_UNSUPPORTED_FIELDS proves fail-closed for that fixture, not a separately isolated missing-texture diagnostic.',
      'Clean and Raw both retain import_result PARTIAL; diagnostic PASS is not asset/topology/artistic acceptance.',
      'Synthetic receipt/runner fixtures test gates and mapping only; they are not native success evidence.',
      'No production authorization, deployment, install, merge/release or repair/export is granted by this review.'])
(HERE/'INDEPENDENT_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
text='''# Independent P04 review

Verdict: **P04_SOURCE_QA_ACCEPT_WITH_LIMITS**. No open code findings in the recorded byte cohort. The reviewer did not implement the companion and changed only `p04/review/`.

The review covers Issue #23 and owner comment 6706623268, accepted P03 base `05b11c68058aa7dd78a948417041cc1b5f502fda`, and the exact frozen FORGE RC02 release. `checks.json` records source SHA-256 values and logs. `native-final-report/source-cohort.json` matches the reviewed source, including its seven P03 Maya dependency files; tracked `p09/` diff against the base is empty. The installed applications were outside review execution. This review supersedes the earlier review before the bound structured report was added. Published logs replace local absolute paths; raw logs are not saved and their original hashes are recorded separately.

## Independently executed checks

- **33 reviewer-owned checks passed:** 26 Python and 7 Node. They cover raw receipt-byte hash changes, source/UUID/session/selection substitution, untrusted wire fields, terminal Clean/Raw/PARTIAL, no disk adoption, expiry, duplicate sessions, single-flight/cancel/no hidden retry, actual Windows junction rejection, extra runtime Python file/code/manifest tamper, exact HTTP Origin/Host/bearer/duplicate-header rejection, extension sender/terminal/action boundaries, actual bound report projection, missing mandatory summary, altered report bytes/source/manifest, malicious or non-finite summary values, safe issue-code projection, and unknown metrics distinct from measured zero. Two UI checks execute the display script against a simulated DOM; they are not a browser run.
- Cancellation and timeout tests actually started a nested Python descendant, observed its startup, then verified that containment killed it before a delayed write. No existing process was targeted.
- **6 existing pinned RC02 project-boundary regressions independently rerun and passed:** source pin, forged native success, foreign conversion/visual substitution, missing-UV/image tamper, fixed host paths, no repair/export. These six are existing RC02 tests, distinct from the 33 reviewer-authored checks.

## Actual native artifacts inspected

The reviewer independently audited final persisted files through `audit_native_artifacts.py`, not the worker's success claim. The native run itself was performed by the parent in a new standalone Maya API 20260300, with no browser or listener. The final report SHA is `'''+native['report_sha256']+'''`.

| Owned case | Terminal P03 result | FORGE result | Actual image validation |
|---|---|---|---|
| supported-clean | CLEAN_PASS / PARTIAL | PASS, read-only diagnostic | 31 PNGs decoded |
| supported-raw | RAW_IMPORTED_WITH_WARNINGS / PARTIAL | PASS, read-only diagnostic | 31 PNGs decoded |
| unsupported-multi-raw | RAW_IMPORTED_WITH_WARNINGS / PARTIAL | HOLD_UNSUPPORTED_FIELDS | No diagnostic PASS |
| missing-image-raw | RAW_IMPORTED_WITH_WARNINGS / PARTIAL | HOLD_UNSUPPORTED_FIELDS | No diagnostic PASS |

For each supported case the audit rehashed the actual preserved original and exact receipt bytes, checked the source path and SHA against the FORGE INSPECT_ONLY job, verified all committed state pins, decoded the visual package, matched report/diagnostic/manifest byte hashes and package/source/model bindings, and checked distinct native producer/reader PIDs. It independently recomputed the summary from those actual report bytes and matched the returned summary exactly: 24 vertices, 12 triangles, 1 texture, VERIFIED_CORNERS UV, world-corner error about 1.6292e-5 cm, UV error about 1.1176e-8, normal dot 1, and an actual measured empty issue array. Details and SHA values are in `native-artifacts-final-report.json`.

## Findings corrected before acceptance

1. **P2: expired receipt blocked cancellation of an already running inspect.** Reproduced independently with a controlled clock. Exact active-bound status/cancel now remain available while new dispatch and final PASS require current ledger authority. Regression passed.
2. **P2: PASS retained HOLD_FORGE_UNCONFIRMED reason.** Observed in actual attempt-03 artifacts and reproduced in a reviewer test. Source now clears the stale reason; regression and final native mapping passed. Historical attempt-03 artifacts remain unchanged.

## Trust and scope

Authority comes from the live local receiver ledger plus private extension session/tab/document association, not a SHA or MAIN-world fields. The adapter requires terminal delivery and hashes original bytes and actual receipt bytes; browser wire contains only fixed identity pins. RC02 is verified before import using the exact manifest, Build_Lock and complete file inventory, rejecting extra executable/bytecode files. The fixed native entry uses existing RC02 read-only `inspect_asset`/`evidence`; no repair/export route or approval is exposed. Source and receipt are rechecked after work. Single-flight and process-tree teardown remain fail-closed. The new display projection rechecks actual report-file SHA and source/report/manifest binding, permits only bounded numeric metrics and safe issue codes, and is mandatory for a PASS. Missing metrics stay absent and an unknown scan is NOT_VERIFIED, never a fabricated zero. UI output uses textContent and exposes no report file paths or arbitrary report text. It adds no analyzer, repair logic or FORGE core.

## Limits

Actual Chrome/button E2E remains **NOT_RUN / BLOCKED** for browser acceptance. This verdict covers source plus isolated owned-fixture native diagnostics. Reviewer native launches: zero. Scene preservation was asserted by the native harness and reviewed in code; it was not independently reobserved through a live Maya snapshot. The missing-image fixture fails at the unsupported-fields gate, so it does not isolate a dedicated missing-texture diagnostic. Both native import modes remain PARTIAL, and asset, topology and artistic acceptance remain NOT_VERIFIED. Synthetic fixtures do not count as native proof. Production installation, primary profiles, user assets, permissions, repair/export, merge and release remain outside this review.
'''
(HERE/'INDEPENDENT_REVIEW.md').write_text(text,encoding='utf8')
print(json.dumps(dict(verdict=report['verdict'],open_findings=0,total_tests=39,report_sha256=sha(HERE/'INDEPENDENT_REVIEW.json')),indent=2))
