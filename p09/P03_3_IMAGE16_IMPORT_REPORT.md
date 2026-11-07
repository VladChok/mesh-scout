**P03.3 — bounded 16 MiB embedded texture import**

Current result: **IMAGE16_INSTALL_PASS / MAYA_AFTER_STARTUP_PAIR_PASS / CHROME_ON_OWNER_CONFIRMED / MODEL_CLEAN_HOLD**. The owner confirmed normal Maya closure and Mesh Scout Off/idle. Exactly three files are installed and independently verified. Maya was started normally once with the original profile; the first startup Timer sample was stale and the second passed. A separately prepared owner-triggered after-startup pair passed both samples and independent review. The owner then confirmed activation of only Mesh Scout. No automatic Send, archive, database modification, primary scene save/reset or explicit diagnostic Bridge lifecycle call occurred.

Source commit: `9ecdb5c71a3c08e103f9c9c1010d6c4f867bf8a5`. [Windows CI 42295771415](https://github.com/VladChok/mesh-scout/actions/runs/42295771415), job128160478378: **PASS**. All28 published source blobs were read back exactly.

The actual downloaded GLB has SHA `53e18bea948e05c2eac130c0765dbf6a23a5dc5ebc168ba1233839c4a56f614d`, size17,066,252 bytes, one mesh/primitive/material, and one embedded4096×4096 PNG of16,049,024 bytes. PNG SHA: `51dfeea4fc7a3a14d2afbeb8c6631335800ad461d7ddf172d9eb500bafc413bd`. Its conservative decoded RGBA size is64MiB. Original bytes remain unchanged and are not published.

Accepted native code reproduced `Embedded image size limit` on this file; candidate validation passes. The product change is exactly one integer: embedded image maximum **8→16MiB**. Whole-upload32MiB, axis4096, individual/aggregate decoded64MiB, chunk256KiB, typed prequeue refusal and all provenance/runtime checks remain unchanged. This does not promise arbitrary model compatibility or bounded total Blender/Maya process memory.

The screenshot's generic source-data error is not independently bound to this downloaded file or a new Receiver receipt. The owner said Preview opens and the error occurs after Clean. The prefix is emitted by the direct acquisition catch, while a verified prepared-Review image refusal has a more specific message. A stale popup status or another path remains possible; neither is asserted as the actual cause. The downloaded file's encoded-image incompatibility is independently proven.

| Check | Result |
|---|---|
| Pure image-boundary tests | PASS6/6; independently repeated |
| Actual downloaded GLB pure validation | Previous8MiB refusal → candidatePASS; source SHA unchanged |
| Completed recovery generation compatibility | PASS7/7, independently reviewed/rerun by parent |
| Existing operative regressions with new retirement module | PASS11/11 |
| Current13 extension and3 native cohort pins | PASS |
| Windows CI on exact source | PASS |
| Actual isolated Blender5.2.3 Clean conversion | Ran once, exit0; reported topologyHOLD |
| Actual isolated Maya2026.3 Clean | CLEAN_HOLD / TOPOLOGY_WELD_HOLD, rollbackPASS |
| Whole downloaded file Raw | Blender stopped before Maya at RAW_STATIC_TRIANGLES_HOLD; no Raw delivery |
| Primary update | PASS exact3; independent SHA/ACL/full-neighbor readback |
| Primary startup | One normal launch, loaded-code/listener PASS; original strict startup pair remains HOLD |
| Owner-triggered after-startup pair | PASS both samples, ticks621→625, ages0.390s→0.312s; independent review PASS |
| Chrome activation | OWNER_CONFIRMED On; no independent new GUI or live-history acceptance claimed |
| New primary Send | NOT_RUN |

The isolated Clean test revealed a separate barrier: exactly two zero-area triangles already exist among18,243 source triangles, with no repeated vertex indices. The existing topology guard correctly rejects them. Maya rollback reports CLEAN_ROLLBACK_OK, removes job-owned nodes and preserves the isolated baseline in its declared comparison scope. No geometry repair, threshold change or Clean retry was performed.

A distinct isolated Raw test stopped before launching Maya because the whole downloaded GLB also contains one camera, which the accepted Raw static-mesh profile rejects. The converter starts an empty Blender scene; this is source content rather than factory-camera contamination. This whole-file test is not proof that a mesh-selected Preview export has the same bytes or camera. No automatic fallback or successful Raw import is claimed.

Exactly three replacements were installed:

| Target | Candidate SHA-256 |
|---|---|
| Maya USER `mesh_scout_receiver.py` | `752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7` |
| Extension `review-retirement.js` | `9d6855a07b1ff2c2eb3e228b26fb2126797059ce76e322a6c6dd8f8937bf90b3` |
| Extension `recovery-machine-cohort.json` | `6da74d7940d496b82ed70494c120c435332a75a223f339323978778a83510d3c` |

Manifest SHA: `50748a59b33e1e7a1be5f77ecdb8e8db2c9b80c34054ff7769be59085b85be40`.

The second file preserves the exact already-completed8f37 recovery grant under its original manifest, without rewriting history. Current runtime13-file validation remains mandatory first. Only authenticated active history is admitted; pending/unknown generations, altered rows/signatures/witnesses or status drift stayHOLD. New operations use current pins. Original two-witness/15-second/CAS/no-retry guards remain. This compatibility was authored by the review agent and separately reviewed by ORCHESTRATOR; the native one-line change received independent review from that agent.

Cold adoption completed after the genuine owner confirmation, OS zero Maya/no17556listener, fresh owner-private backup3, forward/reverse3 on test copies and independent frozen approval. The single apply replaced only the three listed files. Independent readback verified44 extension files with42 unchanged neighbors,511 Maya USER files with510 unchanged neighbors, full SHA/ACL/FileID snapshots, directories,14 unchanged protected records plus the expected Receiver replacement, native/settings and retained forensic evidence. Installed ACL setters0. Backup manifest SHA `86c6bba64788dcfcce243378b9b8e91a596223c95e9b87d66f662f62c7c14a23`; after snapshot `d2999435419332e2c1150d46ad1913722b23551c1aaca58354b2ec21bdfeb068`; independent readback `f2effe1e9b30f0c9fe18fd05940b6b17c1da855f80cbb9f29ef8367c50a11c3e`. Off/idle remains OWNER_REPORTED, not independent browser proof.

After full cold verify and independent readback, the accepted one-start launcher opened primary Maya PID190544, native creation134384746842869190, with the existing profile and no old scene filename. Actual USER code pins and compiled runtime anchors matched, including the new Receiver. Fresh OS readback confirmed sole Maya and listener127.0.0.1:17556 ownership. Startup samples captured before assertions show ticks5→8 and ages7.484s→1.015s: sample0 TIMER_NOT_RECENT, sample1 PASS. Receiver/generation/callback stayed stable, no callback errors/new events appeared, coarse empty scene state stayed equal, and the diagnostic Qt timer was destroyed. This strict pair remains HOLD; it is not evidence of a broken Timer or an established startup-delay cause. The initial evidence is retained unchanged.

The owner then executed the reviewed single-use after-startup entry exactly once in the same process. The unchanged observer captured sample0 ticks621/age0.390s and sample1 ticks625/age0.312s, both below the unchanged2s freshness threshold. last_tick_at advanced138720.406→138722.031; wall-clock sample interval1.544s. Both samples verified current loaded-code anchors and listener ownership, stable Receiver/generation/callback, a live HTTP thread, enabled Timer and empty queues/jobs/uploads. last_error remained null; the sole retained event was normal startup, with no new events or callback errors. The coarse scene remained unnamed, unmodified, zero meshes/references. The own diagnostic timer stopped and its detached marker exists. Clean Maya remains lazy/unloaded: its disk pin is verified, not an execution proof. The original startup HOLD is preserved and its cause remains UNKNOWN; the later pair establishes current readiness without restart or relaxed thresholds.

Independent after-startup review: `PASS_OWNER_TRIGGERED_AFTER_STARTUP_RUNTIME_WITH_LIMITS`, evidence SHA `b681108efa8dfd07bc0f8e0a6951ab18f120001bf44afa06fc34aa14232429f7`. It binds the source, configuration, wrapper, MEL entry, single-use marker and both saved samples to this exact process; fresh OS readback confirmed the sole primary Maya and listener owner. The reused result literal includes AUTOSTART, but this second pair is explicitly an OWNER_TRIGGERED_AFTER_STARTUP measurement. No new measurement was performed by the reviewer.

The owner replied «включил» to the single activation request after runtime acceptance. Activation is OWNER_CONFIRMED, not an independent browser/IndexedDB observation. No further installation or Maya command is required for this limit change. Increasing the limit alone does **not** make this downloaded asset Clean-compatible; its two degenerate faces remain a distinct unresolved model-import limitation. The next engineering step for that asset is a separately scoped source-only decision on safe handling of zero-area faces, preserving UV, normals and materials, before any new live test. No geometry removal was implemented here. Any later selected-mesh test must be user-triggered; no automatic Send or retry is authorized by this report.
