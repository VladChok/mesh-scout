# P03 primary adoption — independent preflight/security review

**INDEPENDENT_PREFLIGHT_REVIEW: SOURCE_READY_WITH_LIMITS.**
**PRIMARY_DEPLOYMENT: HOLD until a fresh, explicit owner authorization.**

Scope: FRIDAY comment6662055781, accepted P03 source pin `028e110080eef83ca7e88087b5dd52cf533de56f`, accepted P02 base `3a1eb4b7e4303893a112c68ad8771041072507a5`. This was one bounded inventory/compatibility/security review and one independent fresh scratch execution. Completed source/GPU/DCC research and regression cohorts were not rerun.

## Independent observations

- Verified all40 fresh private backup files:28 extension files,6 active-user Maya modules and6 application-mirror modules. Every raw SHA matches its captured installed snapshot. Backup children permit only owner and SYSTEM.
- Verified all17 prepared candidate files against canonical Git LF bytes at the accepted P03 pin. Exact scope is7 replaced extension files,6 new extension files and4 replaced active-user Maya modules. No binary/ZIP change is proposed. The21 existing unchanged extension neighbors plus2 unchanged user Maya dependencies are EOL-normalized source-equivalent to the same pin, while their installed raw bytes remain preserved.
- Both installed Maya roots currently contain the same six source hashes. The owner's completed read-only inspector proves the four loaded Mesh Scout modules originate in `MAYA_USER_SCRIPTS`, the converter path points there, and all six ordinary module candidates are only in that root at sys.path index40. The application mirror is not a current candidate. Thus the bounded17 physical-target mapping is supported for the current profile; the six mirror files remain protected P02 fallback data, not silently updated P03 files.
- The owner snapshot identifies primary Maya PID50436 with matching creation time/API20260300, seven selected compiled-disk/runtime anchor matches, matching receiver class, live thread/socket/port17556, owned timer callback, enabled receiver and recent ticks. Busy/pending false; queue/ready/uploads0. These observations establish coherent current P02 state, not full runtime identity of every code object or future startup guarantees.
- Current scene is unnamed and modified, with0meshes/0references, cm/Y-up. **No discard, reset, save or disposable-scene inference is authorized by those counts.** A later cutover must obtain the owner's scene-protection decision and recheck fresh state.

## One actual independent scratch run

Frozen helper SHA-256:
`9e5f010e53ebe6671adf33a18bafac912327cf8bbd488aa332a574f72aeac518`.

Executed the helper once with `-B`, the approved private manifest, a newly generated QA run directory, a QA different-owner fixture, and a new review result path. Exit0; **19/19 cases PASS**. Evidence: `independent-scratch.json`.

The cases prove complete17-file forward/reverse roundtrip, restoration of the original40 full snapshots and six original absences, real child-process exit after a filesystem swap before VERIFIED, durable INTENT reconciliation in a fresh object with forward replay forbidden, first/second-domain failures, partial/uncertain outcomes, foreign bytes/DACL/parent changes, new-file collisions, cleanup refusal after foreign new-file bytes/DACL changes, expected and actual different-owner rejection, private-stage ACL regression rejection, workspace/output/path allowlists, and missing/tampered backup/candidate refusal before destination creation.

The actual-parent inheritance model is material: the user-script parent has6ACEs, but Windows naturally produces5 on a new child, matching the existing files. Extension and mirror parents produce4→4. This resolves the initially suspected parent-versus-neighbor gap through measurement. Final policy requires exact natural stage security and HOLDs on a mismatch; no stage DACL alignment, protection/inheritance toggle or owner/group setter was used. Stage DACL copy count0; installed DACL setter count0.

The crash test covers the recorded first replacement boundary. It is not a claim that arbitrary filesystem faults or every rollback-interruption phase recover automatically. Unexpected journal phases, changed identities/security or foreign content must HOLD for fresh observation. The helper has no production apply entry point.

## Findings resolved before the independent run

1. Workspace/output validation now precedes mutation; exact role/file/status/pin allowlists eliminate manifest traversal and out-of-scope destinations.
2. Private backups/candidates are checked before creating the target scratch cohort.
3. Crash proof now uses a genuinely exited child and durable INTENT, not the original in-memory transaction state.
4. Scratch inheritance now derives from the captured actual parent, rather than inferring it from an existing file template.

## Installed-state postcheck

After the independent run I re-read all28 extension and both sets of6 Maya files, all three parents and protected `userSetup.py`, pairing, Native Messaging manifest and native executable. All raw SHA, security/owner/group/control, creation/write times and captured attributes match their original snapshots. No installed write occurred. Evidence: `P03_PREFLIGHT_POSTCHECK_INDEPENDENT.json`.

No GUI, Chrome Off/On/Reload, HTTP receiver request, Bridge lifecycle call, live Maya command, scene change, registry action, installer, FORGE action, merge or release occurred in this review. SACL remains unverified because it is not readable with current privileges; no privilege-enabling workaround was used.

## Conditions for later owner approval

- Approval must cover the complete17-file P03 cohort and a coordinated cold switch, not the previous P02 three-file permission. Protect/save the dirty scene or obtain the owner's explicit decision for that exact scene; never close it by inference.
- Recheck process creation identity, authoritative module paths, receiver queues/uploads and extension idle state immediately before action. Quiesce both consumers: the extension must be inactive and Maya must exit normally before replacement; no hot reload or forced termination.
- Files across two directories are not a single atomic filesystem transaction. Safety comes from the **activation barrier**: both consumers remain inactive throughout staging, guarded writes, full generation verification and any explicitly authorized rollback. Start the unchanged primary Maya profile first, prove the new USER modules/receiver/timer/port ownership, then activate the complete extension cohort. Keep the mirror and protected files unchanged.
- P03 Preview requires receiver capabilities and otherwise HOLDs before upload. Do not interpret that guard as permission to operate with partially updated extension files or mixed in-memory Maya modules. Any unexpected path/SHA/security/owner/process/scene state stops the switch.
- Future smoke requires separately approved own fixtures and a disposable scene: exactly one Clean and one explicitly acknowledged Raw, checking real terminal receipt job/session/payload SHA, PNG SHA, geometry/UV/material/pivot as applicable and old-object preservation. Those smokes were not performed here.
- Rollback restores the P02 file cohort/metadata and removes only proven own newly created files with matching identity/content/security. It does not undo a successful model import, erase receipts or clear Chrome IndexedDB/preferences/pairing. Unknown delivery remains a reconciliation HOLD, not an automatic resend or cleanup.
- The frozen APP mirror remains latent P02 fallback. If future startup/Repair changes module precedence, this17-target plan no longer suffices; obtain a separately reviewed scope rather than modifying userSetup or silently expanding targets.

No remaining blocking flaw was found in the reviewed manifest or final scratch-only helper. The outcome supports requesting owner cutover approval; it does not authorize or claim P03 installation or primary end-to-end success.
