# P03 ACL reconciliation — independent final review

**BLOCKED_WITH_EVIDENCE.** Persistent security drift is independently confirmed. Scratch success does not authenticate the historical nested-directory policy or authorize a production ACL repair/install.

Scope: FRIDAY comment6663770535; exact29-object comparison (extension root plus28 known files), current40-file/protected-state checks, bounded original-provenance review, and one narrow ACL-only scratch run. No prior source/GPU/DCC QA or19-case deployment suite was rerun.

## Fresh independent proof

At2026-11-05T16:53:18Z, using the original installed-owner token with elevation false and without a new permission grant:

- Extension root and all28 file security descriptors still differ from the accepted original. Owner/group/control/protection are unchanged. Root security exactly matches the preceding HOLD observation.
- The root has two explicit inheritable Allow/Modify ACEs, followed by the four original inherited entries.24 files have five inherited entries; four vendor files have six inherited entries, including a third Modify principal absent from the extension root. Ordered masks/flags/type and stable principal-equality aliases are recorded in `INDEPENDENT_CURRENT_ACL_PROOF.json`.
- All40 raw content SHA and captured non-security metadata remain unchanged. USER6, APP mirror6 and their parent security remain original. Protected userSetup/pair/native-manifest/native-host snapshots remain unchanged; extension file-name inventory remains exactly28.
- Original40 security commitments/content SHA match the accepted preflight report. The original extension root plus28 full snapshots also match the older accepted P02 private post-install snapshot. These are authenticated originals, not a newly adopted security baseline.
- The preceding HOLD retained only raw root-role descriptors, not each current file descriptor. Matching24/4 patterns are therefore not represented as proof of exact per-file equality with that older observation.

The orchestrator's additional nested-parent read locates the third principal's source at `vendor/webglripper`: two explicit Modify ACEs plus five inherited entries. Intermediate `vendor` has inherited entries only. This explains why restoring only the root cannot be assumed to clean all28 file descriptors.

## Original nested-directory provenance

A bounded review of20 known historical QA deployment/ACL manifests covered P097 Gate B, original P01 adoption and accepted ACL recovery, P02 preflight/cutover and accepted P03 preflight records. No exact historical DACL record for the nested vendor directories was found in those records. Scene snapshots and unrelated profile locations were not inspected.

Absence from these known records is not proof that no original exists anywhere. It does mean the proposed `vendor/webglripper` target is currently **derived from parent inheritance**, not authenticated as the historical directory descriptor. The new principal's presence alone is not authority to remove it. Under this task's unknown-principal/original-policy HOLD rule, the plan cannot be described as ready for exact historical restoration.

## One independently executed scratch proof

Frozen helper SHA256 `db766aa1262d2237e4c3245ffd2cd7e9444068867f97182d57ebc1541e3c1973` was statically reviewed and executed once with the original non-admin owner token. Exit0; **12/12 PASS**. The prior version's empty-directory inventory gap was corrected before this one execution: all directories are enumerated and reparse points rejected.

The copy-only proof demonstrates:

- Root-only DACL correction restores24 original file descriptors, leaving four different.
- Two direct directory DACL writes restore all28 original file snapshots within a deliberately derived hierarchy. Propagation affects31 objects: root, intermediate directory, nested directory and28 files. This is not only two affected objects and uses no individual file DACL setter.
- Reverse guarded rollback returns the copies to their exact fresh drift state.
- Foreign bytes, file DACL, extra file, extra empty directory and tampered backup are refused.
- An injected same-process OSError after OS success and before VERIFIED leaves durable INTENT and stops; rollback is explicit. This is not a process-death/power-loss recovery claim.
- Owner/group/control/protection and source bytes/metadata remain preserved within the tested method. No production apply entry point exists.

Actual result: `INDEPENDENT_SCRATCH_V3.json`.

A fresh before/after bracket of all40 installed file snapshots, all five parent-directory snapshots (three roots plus two vendor directories), and protected4 was **exactly equal**. Evidence: `INDEPENDENT_SCRATCH_POSTCHECK.json`, observed16:59:02Z. Existing production drift was not repaired. Production writes0; new permission grants0; no GUI, Chrome, Maya, process, receiver HTTP, registry, FORGE or installation action occurred. SACL remains unverified without privilege changes.

## Report/plan review

The draft `P03_ACL_RECONCILIATION_REPORT.md` correctly retains BLOCKED, limits lifecycle claims to the inspected tools/CLI/docs, does not assert that no other revoke control exists, and treats tool-overlay causality as unproven. The new Maya PID/port observation is attributed to the orchestrator; profile/readiness/scene are not inferred and no second observer action was required here.

The proposed two-write/31-affected-object method is labelled NOT_EXECUTED/NOT_APPROVED. It distinguishes exact original root/file restoration from a derived nested policy, requires owner-token authority without new Modify grants, fresh closed-tree/FileID/predecessor guards, a new private current-state backup/journal, per-call propagation checks and explicit guarded rollback. Those conditions are appropriate; they do not cure the remaining provenance/authorization gap.

No factual correction is required to the reviewed draft beyond completing its independent-evidence links. Publish the public provenance variant (`INDEPENDENT_NESTED_ACL_PROVENANCE_PUBLIC.json`) rather than local manifest filenames. Raw SIDs, SDDL, absolute paths, token values and scene contents must remain private.

**Disposition:** retain ACL/cutover HOLD. A supported lifecycle would need fresh exact restoration proof; none was demonstrated here. Otherwise obtain a trusted original nested descriptor or a new explicit FRIDAY/owner decision approving the precisely derived nested policy and impact. Do not convert the scratch result into permission to change production security or resume installation.
