# P03.2 G1 automated recovery handshake — source QA

**P03_2_SOURCE_ACCEPT_WITH_LIMITS. G1 LIVE DEPLOY / PRIMARY ARCHIVE / MAYA SEND: HOLD.**

2026-11-06, Asia/Krasnoyarsk. [Issue #29](https://github.com/VladChok/mesh-scout/issues/29) · [FRIDAY source GO #6682269511](https://github.com/VladChok/mesh-scout/issues/29#issuecomment-6682269511) · [Draft PR #31](https://github.com/VladChok/mesh-scout/pull/31).

G1 implements one trusted button and one plain-language confirmation. The program obtains fresh Maya signatures, verifies the complete preserved prepared state, and archives only the pinned historical unknown attempt. There is no operator JSON transfer, Console/PowerShell step, file picker or15-second race. The machine owns the unchanged15-second bound. On uncertainty it reports HOLD and never retries automatically.

The diagnostic G0B update remains installed and accepted. Its actual G0C structural proof and authentically bound absent status were reused; neither installation nor primary diagnostics was repeated. **This task changed source and disposable QA environments only.** Working Chrome/IDB/Maya/Receiver/Bridge/scenes/pairing/ACL/native host/registry/FORGE were untouched. Live historical archival is still NOT_RUN.

## Frozen candidate and exact future scope

- Product and focused-CI candidate: **`e3eaaf3bd46627e088bd20ab9345d19f8e05cfbd`**. Source-only corrections after6320dad persist observed operational drift; the final runtime files are frozen.
- New G1 runtime manifest SHA-256: **`8f4146da6ce211201fef9d712bd0e36190045d7bcd356065a4e78ae88c6d6a3d`**. It pins9 critical extension files and3 Receiver/Maya files. Historical manifest `858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619` is unchanged.
- [Exact eleven-target deployment proposal](evidence/p032-machine-recovery/deployment-cohort.json), SHA-256 **`a52e6886772e06c86ebcfb1ced1f1c4019fdeac650316c86a5b25ae9cd836120`**. Before hashes come from retained accepted G0B snapshots, **not a fresh primary preflight**. All new names require a future actual absence check.

| Root / files | Future actions |
|---|---|
| Existing extension: background.js, recovery-core.js, recovery-diagnostics.js, recovery-ui.js, recovery.html, review-controller.js | Replace6 |
| Existing extension: recovery-machine.js, recovery-machine-cohort.json | Add2 only if absent;41→43 files,35 original neighbors unchanged |
| Active Maya USER scripts: mesh_scout_maya.py, mesh_scout_receiver.py | Replace2 |
| Active Maya USER scripts: mesh_scout_recovery.py | Add1 only if absent |

This is **11 physical targets:8 replacements +3 creates**. The inactive APP mirror6 scripts stay unchanged; they are not a second deployment root. Other Maya scripts, userSetup.py, importer/converter/clean geometry modules, Chrome manifest/permissions/settings, Native Messaging, pairing and FORGE are outside scope. No new native host command or browser permission is needed. The new narrow Receiver capability still requires separate explicit deployment approval.

## Implemented safety boundary

The original signed prepared control/evidence/target and operation are authenticated and retained. Signed status own-property absence is a distinct valid binding; current own-property and digest are rechecked before/after critical steps. The program never fabricates, rehydrates or clears directStatus and never calls legacy Prepare/Apply/Abort/Restore. Original import outcome stays UNKNOWN.

A new signed machine-attempt record contains the exact prior typed prepared graph/hash, original-control hash, preserved operation, fresh attempt/nonce and current binding. Durable transitions are **requesting → pending → finalizing → active**, guarded by exact row/full-projection CAS and signed audit. The old UUID remains permanently nonretryable and audit records remain non-GC. A requesting/pending/finalizing restart returns HOLD; it does not sign or replay a lost request. A healthy active archive admits a new distinct tracked Review without replaying the old attempt.

Two bounded `POST /v1/recovery/idle-witness` calls reuse the fixed authenticated loopback transport. Exact Host/Origin/token, method, closed bounded schema, target/payload/evidence pins and actual Receiver/source generation are checked. The endpoint family rejects query/suffix variants before legacy expiry routing; it accepts no commands, code, paths, URLs, imports, reloads or scene operations. One bounded mailbox is serviced first by the owned existing Maya main-thread `_tick`; its witness tick performs no import or expiry. Loaded Receiver/Handler/Maya/collector code anchors and disk pins must agree. Signatures bind actual PID/creation/listener owner/instance/generation/activityEpoch, queues/uploads/jobs, owned timer and live HTTP thread. Other authenticated receiver operations advance activityEpoch, so drift between signatures is rejected.

**A signature is a point-in-time observation, not an exclusive Receiver lease.** One confirmation explicitly requires no other clients and no Maya/Receiver restart until the result. Chrome maintenance gates serialize this extension's operations; they do not create a transaction across Receiver, IDB and storage.session. The source does not claim unobserved transient changes can be detected or that a later writer is excluded.

The final regression fix persists an **operationally observed** active/no-work status mismatch in a separately signed machine_drift audit with exact prior-machine graph/hash and whole-state CAS, then holds the machine state. That HOLD survives status clearing and browser restart. A failed outer transaction cannot erase the latch; writes occur after that transaction completes/aborts. Pure G0 classification/diagnostics stays read-only and only reports its point-in-time result; it does not promise a durable latch from a passive observation.

The normal UI hides the obsolete technical operator fields. It shows one archive button, one native confirmation and either completion or one HOLD reason. Independent Preview/Download permission remains distinct from Maya Send: the verified prepared download/controller lane is admitted while native Send stays HOLD; ordinary profiles retain their previous download policy. New GPU/exporter fidelity was not retested because those bytes were unchanged.

## Actual qualification

| Evidence | Result / actual scope |
|---|---|
| Focused Node | **21/21 PASS**, including G0 authority, witness binding, duplicate/no-retry, bounded stream and operational latch ordering |
| Focused Python on Windows CI | **29/29 PASS**:6 Receiver;8 existing tick/cancel/HTTP regressions;12 lifecycle;3 legacy probe |
| Real isolated Chrome / canonical Git package | **19 groups PASS**: one button/confirm, cancellation/synthetic refusal, original C/E preservation, signed absent status, wrong MAC/queue/expiry/status/PID/epoch, initial/final timeouts, actual browser restarts, no old replay, normal Download |
| Narrow actual-browser supplement | **7 groups PASS**: prepared Download/Send separation; finalizing restart; foreign writer after first witness; durable operational drift after real restart; forged/missing drift audit; healthy distinct new Review |
| Genuine isolated Chrome → mayapy2026.3 | **PASS**, one real confirmation,2 actual HTTP/main-thread signatures, guarded archive active in **0.863s**; API20260300,20 actual MTimer ticks, scene aggregate unchanged,0 meshes/Send/save actions |
| Real isolated Receiver negatives | **PASS**, unchanged final3 backend pins: authenticated other-client epoch change; wrong source pin; actual main-thread stall rejected in3.014s with no late retry |
| Independent source/security/evidence review | **PASS_SOURCE_REVIEW_WITH_LIMITS**, all6 blocking findings closed; exact Git/cohort/QA/CI/deployment bindings independently checked |
| Focused Windows CI | **PASS**, [run42204510300](https://github.com/VladChok/mesh-scout/actions/runs/42204510300), job127847665024 at exacte3eaaf3; broad installer/importer and duplicate G0 jobs **SKIPPED** |
| Primary G1 install / current DB archive / new model Send | **NOT_RUN / NOT_RUN / NOT_RUN** |

[Canonical-LF evidence index](evidence/p032-machine-recovery/evidence-sha256.json) · [19 Chrome groups](evidence/p032-machine-recovery/headless-machine.json) · [7 edge groups](evidence/p032-machine-recovery/activation-edges.json) · [real machine chain](evidence/p032-machine-recovery/real-machine-chain.json) · [independent review](evidence/p032-machine-recovery/independent-review.json).

The signed test-stub Chrome suite and the genuine Maya chain are separate proofs. Maya payload files in the genuine chain are exact Git bytes and their runtime anchors are checked. To avoid touching primary17556, the new QA Maya uses a private ephemeral port; only the private extension copy's two fixed-port literals and its recomputed QA cohort are adapted. Those deltas are recorded. **Exact production17556 end-to-end and primary in-process signature are NOT_VERIFIED.** The primary process was not contacted or restarted.

The fixture uses the retained authenticated3339-byte original evidence and frozen P03.1 code to construct QA-key-signed prepared state with an expired old challenge,3 session rows/0 chunks and bound status absence. It is production-shaped and transferred losslessly to a fresh candidate profile; **it is not a byte-identical raw clone of today's primary prepared graph**. No new primary export/diagnostic or manual owner handoff was requested. Raw records, keys, source URLs and browser profiles stay private.

The actual pre-fix browser counterexample is retained as [historical regression evidence](evidence/p032-machine-recovery/pre-fix-drift-counterexample.json), not a final PASS. Final7-case evidence proves the corrected durable behavior. Existing P03/P03.1 importer/Ripper/Blender suites were reused, not rerun or relabelled as new G1 passes. The final isolated audit supplement adds two tampering assertions after the product commit; its published canonical harness digest is recorded. Runtime and focused-CI test bytes remain those ofe3eaaf3.

Actual isolated trusted UI after real machine-to-machine completion:

![One confirmation, real isolated Chrome and Maya signer](evidence/p032-machine-recovery/one-confirmation-success.png)

Actual isolated uncertain-result UI, with durable pending and no retry:

![Pending HOLD, no timed owner steps](evidence/p032-machine-recovery/pending-no-retry.png)

## Concrete future deployment and rollback gate — NOT EXECUTED

1. Obtain explicit GO for only the11 manifest targets and the normal cold restart needed for the3 active USER Maya scripts. Separately authorize one historical archive through the new UI if desired. This source GO does not authorize either action or a model Send.
2. Freshly verify exact primary extension ID/root/idle, closed installed41 generation/SHA/ACL/FileIDs, all3 genuine new-file absences, active Maya USER module root, PID/creation/listener/queues and valuable-scene protection. Check the retained before hashes against actual files; unknown process, drift, active work or new permission need means HOLD. Do not treat this cached proposal as current state.
3. Take a new private backup of replaced files plus closed extension/MeshScout-Maya inventories, source/security/metadata/FileIDs and unchanged protected components. Preserve complete existing forensic DB/control/evidence/status without resetting it. Test the exact11-target forward/rollback on copies first. No broad ACL change, raw profile scrape or old uninstaller.
4. Under actual Mesh Scout Off and ordinary owner/non-admin token, after safe normal Maya closure, perform one journaled same-parent staged11-file cold update with no-overwrite creates. Preserve parent/existing ACL. Independently verify43 extension files,35 unchanged extension neighbors,3 USER Maya source pins and all other USER/APP/native/pairing/userSetup/settings unchanged. No hot reload or forced termination.
5. Start the same primary profile normally; verify the loaded USER source/Receiver/Timer/PID/creation/17556 owner. Enable only Mesh Scout. A trusted user action plus one confirmation can then perform the separately approved archive; the machine owns the signatures/timing. Unknown/different/prepared drift stops before mutation, and requesting/pending/finalizing/held states never auto-retry. No automatic model Send.
6. **Before a recovery attempt**, file-only rollback under Off/closed Maya may restore the8 replaced originals and remove the3 new files only when candidate SHA/identity still match, then reverify the original generation/security. This procedure restores bytes/metadata/security, not original FileIDs or multi-file power-loss atomicity.
7. **After any machine attempt/audit exists**, file rollback is not an IDB rollback and cannot undo an archive or restore the old session. Keep all new forensic records; reverting source may intentionally leave the old version in HOLD because it cannot classify the new machine schema. Do not clear, re-Prepare, restore a database or retry to make it green. Reconciliation would require a separately reviewed explicit state-aware plan. Any ambiguous partial file update stays Off with journal/evidence and no blind replay.

**Handoff:** `G0B=REUSED_ACCEPTED` · `G0C_STRUCTURAL=REUSED_ACCEPTED` · `P03_2_SOURCE_ACCEPT_WITH_LIMITS` · `EXACT_11_TARGET_PROPOSAL_READY` · `G1_LIVE_DEPLOY=WAIT_SEPARATE_GO` · `PRIMARY_ARCHIVE=NOT_RUN` · `MAYA_SEND=HOLD`. No merge or public release.
