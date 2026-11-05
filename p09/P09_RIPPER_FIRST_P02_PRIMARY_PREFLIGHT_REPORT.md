# P02 primary adoption · read-only preflight

**READY_FOR_OWNER_P02_CUTOVER_APPROVAL** — preparation only, no production cutover.

2026-11-05 · Draft [PR10](https://github.com/VladChok/mesh-scout/pull/10). Authority: [FRIDAY preflight GO](https://github.com/VladChok/mesh-scout/pull/10#issuecomment-6658205271), with [scope and next gate](https://github.com/VladChok/mesh-scout/pull/10#issuecomment-6658147626). Reviewed executable source remains **`c918222343d44be03e2c769b8c227a753e334aea`**; starting/report-only HEAD **`a1789697565d18288467dbbe3f99ee4b496616c5`**, clean and equal to remote after fetch. No accepted P02 GPU/DCC research was repeated.

## Gate results

| Check | Result | Evidence |
|---|---|---|
| Loaded owner extension and idle | PASS — fresh owner confirmation | Owner confirmed enabled, same `%LOCALAPPDATA%/MeshScout/extension` root, no Send or capture. Manifest-derived ID **phnlbpccdjaoiekeaideeabkmfjpmlmi** matches. No other Chrome profiles/tabs or token storage inspected. |
| Fresh installed cohort | PASS | **28/28** SHA match accepted installed P01; final content/security/metadata inventory exactly equals both preflight baseline and accepted P01 recovery snapshot. Original per-file SDDL, owner/group, ACE/control/protection, attributes, creation/write times captured privately. [Inventory](P02_PRIMARY_PREFLIGHT_EVIDENCE/inventory.json), [security commitments](P02_PRIMARY_PREFLIGHT_EVIDENCE/security-commitments.json) |
| Exact replacement scope | PASS | Three files only, below. Current source blobs equal reviewed c9182223; staged bytes equal the exact archived Windows runtime tested in real P02 Chrome. [Cohort](P02_PRIMARY_PREFLIGHT_EVIDENCE/cohort.json) |
| Protected25 | PASS | All25 original raw SHA/security states unchanged. Source files also match frozen runtime hashes and pinned Git blobs; installed content is equivalent with explicit LF/CRLF accounting. Manifest/pair/native and Maya source require no changes. [Protected25](P02_PRIMARY_PREFLIGHT_EVIDENCE/protected-25.json) |
| New private backup | PASS | Actual original bytes of all3, original per-file security/metadata manifest, and exact candidate3 retained privately. Root/backup/candidate children restricted to current owner+SYSTEM; owner equals installed owner and current Windows user. Serialized manifest and SHA verified, then reverified after scratch and final read-only checks. Prior P01 backup retained. |
| Scratch update and reverse rollback | PASS | Real three backup payloads and their **original** full snapshots cloned before testing. All3 swaps then reverse3 restore returned exact original bytes, SDDL/owner/group/control, Win32 creation/write times and attributes. Same-parent, actual-volume identity and unchanged neighbor verified. [Scratch results](P02_PRIMARY_PREFLIGHT_EVIDENCE/scratch.json) |
| Failure controls | PASS | Foreign target bytes/ACL, parent ACL, cohort change, missing/tampered backup, partial completion and injected OS-success-then-exception all stop without foreign overwrite, blind retry or automatic rollback. Historical restricted-stage DACL incident reproduced on copies; safe alternative passes. Four negative destination/traversal cases rejected before mkdir. |
| Independent review | PASS | One real child `/root/p02_preflight_review` independently reran actual-backup scratch, containment and privacy checks. No installed reads/writes beyond invalid-path ancestor stat. [Review](P02_PRIMARY_PREFLIGHT_EVIDENCE/INDEPENDENT_PREFLIGHT_REVIEW.md), [machine result](P02_PRIMARY_PREFLIGHT_EVIDENCE/review-result.json) |
| Owned future WebGL fixture | PREPARED / HTTP PASS | Local `/cube.html` returned200 with exact previously qualified shader/geometry fixture SHA. Bounded validation server shut down and its port closed. No Chrome/GPU capture or Maya Send. [Fixture](P02_PRIMARY_PREFLIGHT_EVIDENCE/fixture.json) |
| Primary Maya runtime | PASSIVE OBSERVATION ONLY | Existing loopback17556 belongs to `maya.exe`, PID36828, creation2026-11-05T09:54:02.5153960Z. No HTTP request, scene/module read or Bridge action. This does **not** prove profile, Receiver/Timer health or scene disposability. Those remain fresh future gates. |

## Three-file source cohort

Deployment bytes deliberately retain the tested Windows line endings. The cohort evidence separately records canonical Git-blob byte hashes, so LF/CRLF is never silently substituted. The raw hashes below match the accepted real-GPU and UI source manifests.

| File | Installed P01 SHA-256 | Prepared P02 SHA-256 |
|---|---|---|
| background.js | `d41acda5483d8fc51c43606376093ac4594de45929eebec666c57b0f6579fa0b` | `dfcb757d5d0a387770e907462dbb406efb02efd9a3a810ec23b88a25ae3b7b05` |
| direct-bridge.js | `c90ceead27229e683999bd20f552310e8ebf738a2d43ecebd24b4f15820db388` | `b473d94755a6d253c48e7e930edd23dd7c8cce68f2920614cd45e2666ef84b2c` |
| direct-popup.js | `3b0be6ce7a85d8f32b17f191c4393513038106474d999b675e103aa432664920` | `bc5276a94129931744f9e720d0a72e565ca9a004dd125eed64751dce627edf37` |

The staged files and raw security backup are **private**, not committed. Private backup identifier: `20261105-preflight-final`; local QA workspace retains its pointer. Only sanitized hashes/results are published. [Final observations](P02_PRIMARY_PREFLIGHT_EVIDENCE/final-observations.json)

## Prepared safe sequence after separate approval

1. FRIDAY reviews this report and owner approves the exact three-file cutover. Refresh loaded ID/root, idle/quiescence and every28 SHA/security record. Expired evidence or changed bytes/owner/ACL means STOP and a new preflight/backup, never overwrite.
2. Quiesce only Mesh Scout under approved controls before its background-module cohort changes. Closed popup and idle alone must not be treated as proof against worker wake. If mixed-generation loading cannot be excluded, HOLD for an explicitly approved extension-only disable/re-enable procedure; do not close the owner's whole Chrome or touch unrelated extensions.
3. Reverify the private original-byte/security backup; retain it and P01's older backup. Create each unique stage **beside its destination on the same actual volume** from candidate bytes. Never move a private-ACL backup/candidate file into the installed folder. Require each stage's owner/group/DACL/control to match that target's captured original, not just a generic reconstructed sibling ACL.
4. Guard current full cohort, record durable INTENT, replace one file, verify candidate SHA and per-file security plus all25 neighbors. Continue only after verified success. No code reload until3/3 and the complete aftercheck. An uncertain filesystem result stops for observation/journal reconciliation; no blind repeat or unguarded rollback.
5. A rollback reads verified original backup bytes into new same-parent stages, restores original per-file security/protection and creation/write/attribute metadata, and verifies original full snapshots. It only restores known owned changes; foreign edits/unknown partial state require HOLD. The prepared helper has **no production apply/rollback entry point**. Do not execute the retired P01 tool or any uninstaller.
6. After3/3 success and approval, reload **only Mesh Scout**, then inspect actual native popup on an owned new tab without Send: current-scene/Ripper default, explicit Basic/direct selections, saved Clean/recipient preferences and status safety. No token dump, Native Messaging, userSetup, Maya scripts or settings changes.

## Prepared one-Send E2E

[Complete acceptance checklist](P02_PRIMARY_PREFLIGHT_EVIDENCE/E2E_ACCEPTANCE_CHECKLIST.md). It is a plan, not an executed primary test.

The existing owned textured UV-seam cube is reused. HTML SHA **`1fc144d2aef7a90da4ef8951cffb3e35bb37c09c4236d95598293181b988f9a7`**. Start a fresh ephemeral server only for the approved test and keep it live through the receipt and measurements; the preflight endpoint is stopped. Do not use old61314 or a geometry-only direct triangle as a Clean-material fixture.

An actual Send requires explicit owner GO and a new PID/creation/profile/Receiver/thread/Timer/queue check, plus current scene/old-UUID snapshots and owner acceptance of that exact scene. Historical blank-scene approval is insufficient. Exactly one Advanced current-scene → Maya Clean Send: actual source/job SHA and `CLEAN_PASS`, 8v/12tri/1component/6UVshells/12hardedges, all36 corners/normals/UV/winding, minY/baseXZ/pivots0, TR0/S1, clean names, standardSurface+sRGB+existing BaseColor PNG SHA, no temporary FBX/camera/group nodes, old UUID/matrix/material preservation. No automatic save/reset or repeat Send; first error stops. Real screenshots and diagnostic observer cleanup belong to that later authorized job.

## Review and limits

Review improved the draft before final acceptance: real backup bytes and original metadata replaced synthetic baselines; parent/security/backup-child guards and protected-source25 proofs were added; actual post-OS-success exception injection and strict path containment replaced weaker examples. The reviewer caught a lexical traversal issue and independently confirmed its fix. An initial reviewer-only harness assumed its sandbox directory owner matched the backup owner; corrected identity checks and the final run passed. The first HTTP readiness assertion used an absent uppercase normal label; it was corrected to the fixture's actual shader text, without changing the fixture. Earlier scratch backups remain private; none caused installed changes.

SACL is **UNVERIFIED_NO_PRIVILEGE_REQUEST**; no privilege enabling or owner/group/SACL setter was used. Unexpected future security requirements are a STOP. Primary runtime health, saved Chrome preference behavior and real primary E2E are deliberately NOT_RUN at this preflight. Pairing/native are untouched, not newly exercised. Accepted source QA and source CI are reused; added code is prepare/scratch/HTTP validation only. [Helper hashes](P02_PRIMARY_PREFLIGHT_EVIDENCE/helper-sha256.json), [evidence byte manifest](P02_PRIMARY_PREFLIGHT_EVIDENCE/SHA256.json)

**FRIDAY handoff: READY_FOR_OWNER_P02_CUTOVER_APPROVAL.** Fresh identity/idle and28-file afterchecks, original backup, exact3 candidate bytes, full recovery scratch proof, owned fixture and independent review are ready. Required next decision: approve the exact3 replacement/reload scope; optionally also authorize one primary Send conditioned on fresh disposable-scene proof. No production file/ACL change, Chrome/Maya GUI, Reload, Send, installer, Bridge operation, Structura change, merge or release occurred. Stop here for FRIDAY/owner decision.
