**P03.3 — bounded 16 MiB embedded texture import**

Current result: **IMAGE16_SOURCE_QA_PASS_WITH_LIMITS / PRIMARY_NOT_UPDATED / WAITING_FOR_OWNER_COLD_WINDOW**. The owner requested increasing the import limit. The exact three-file candidate is ready; primary installation requires normal Maya closure with needed scene changes saved and extension Off/idle. No automatic Send, archive, database modification or primary Maya action occurred in this task.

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
| Primary update / new primary Send | NOT_RUN |

The isolated Clean test revealed a separate barrier: exactly two zero-area triangles already exist among18,243 source triangles, with no repeated vertex indices. The existing topology guard correctly rejects them. Maya rollback reports CLEAN_ROLLBACK_OK, removes job-owned nodes and preserves the isolated baseline in its declared comparison scope. No geometry repair, threshold change or Clean retry was performed.

A distinct isolated Raw test stopped before launching Maya because the whole downloaded GLB also contains one camera, which the accepted Raw static-mesh profile rejects. The converter starts an empty Blender scene; this is source content rather than factory-camera contamination. This whole-file test is not proof that a mesh-selected Preview export has the same bytes or camera. No automatic fallback or successful Raw import is claimed.

Exactly three replacements are proposed:

| Target | Candidate SHA-256 |
|---|---|
| Maya USER `mesh_scout_receiver.py` | `752711f551834e106ddab23574ff31643f82dd5d44f30cffc6f7f754294e32b7` |
| Extension `review-retirement.js` | `9d6855a07b1ff2c2eb3e228b26fb2126797059ce76e322a6c6dd8f8937bf90b3` |
| Extension `recovery-machine-cohort.json` | `6da74d7940d496b82ed70494c120c435332a75a223f339323978778a83510d3c` |

Manifest SHA: `50748a59b33e1e7a1be5f77ecdb8e8db2c9b80c34054ff7769be59085b85be40`.

The second file preserves the exact already-completed8f37 recovery grant under its original manifest, without rewriting history. Current runtime13-file validation remains mandatory first. Only authenticated active history is admitted; pending/unknown generations, altered rows/signatures/witnesses or status drift stayHOLD. New operations use current pins. Original two-witness/15-second/CAS/no-retry guards remain. This compatibility was authored by the review agent and separately reviewed by ORCHESTRATOR; the native one-line change received independent review from that agent.

Cold adoption helper is prepared and statically reviewed for backup and copy rehearsal, not approved to apply before actual frozen evidence exists. It requires owner Off/idle and normal closure plus OS zero Maya processes and no17556listener. It preserves all44 extension files with42 unchanged neighbors, all other fresh Maya USER files, protected settings/pairing/native artifacts, directory and file security. Only three existing files may be replaced. Fresh private backup3, forward/reverse rehearsal, independent frozen review and exact post-install readback precede normal startup. No installed ACL setters, forced termination, hot reload, installer/uninstaller, FORGE change, merge or release is permitted.

The next necessary technical step is the owner's normal scene-protected Maya closure and Mesh Scout Off/idle confirmation already requested in this chat. No extra authorization for the accepted limit change is requested. Increasing the limit alone does **not** make this downloaded asset Clean-compatible; its degenerate faces remain a distinct unresolved model-import limitation.
