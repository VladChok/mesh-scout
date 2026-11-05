# ARCHIVIST P02 — reuse audit

Independent `p02_archivist`, gpt-6-astra/xhigh, Issue #12. Read-only pinned GitHub inspection
at `b6601ec028e41129d5fbf89d44597b29c80ab963`; compared blobs to06ea26b4fe78ebb3be846f390267589211e29e06.
All six Maya modules and five inspected UI/bridge blobs match these pins. No runtime/apps
or local changes. Coordinator-condensed returned report.

| Area | Reuse / gap | Evidence / limits |
|---|---|---|
| Geometry weld | REUSE, historical PASS | clean_topology.py:seam_plan L116–194 pairs unique opposite boundary edges per object, complete coverage/manifold checks; ambiguous/open mixtures HOLD. Never global XYZ weld |
| UV/normals/material assignment | REUSE | clean_blender.py L7–69 preserves loops and polygon slots; clean_maya.py snapshot L285–313, assemble L440–489 restores UV IDs, edge-smoothing partitions and authored normals; archived36corner native oracle |
| Placement and material | REUSE | clean_maya.py L316–544: cm/Y-up, aggregate base center, identity transforms, collision-safe names, material ownership; SHA-checked file.outColor→standardSurface.baseColor sRGB. Full PBR/vertex colors remain PARTIAL |
| Rollback/security | DO NOT REWRITE | mesh_scout_maya.py L193–260 and clean_maya.ImportJournal L147–230 check exact owned UUIDs, foreign descendants/connections; ambiguity quarantine→CLEAN_ROLLBACK_HOLD; historical28 fault tests |
| Source selection | P02 default works statically | direct-popup.js L38–69 retains explicit URL; vanished URL visually resets to GPU as ORIGINAL SPEC requires. New re-selection lock would change that contract. Duplicate basenames remain visually ambiguous; raw option values contain URLs; BIN/FBX conditional legacy surface remains |
| Error attribution | GAP / PARTIAL | direct-bridge.js L22–51 and L201–256: health first, generic Clean catch; no SOURCE_URL_UNAVAILABLE code; timeout says Blender even for Maya |

Privileged commands require extension sender and extension-page URL (background.js L353–418).
Source fetch policy separates credentials, rejects redirects and validates origins; the receiver
validates loopback Host, configured Origin and constant-time bearer. Worker and receiver independently
enforce32MiB/chunk ordering/SHA and input validation. Preserve these security boundaries.

Page-visible capture rid/events and counters are not cryptographic provenance: during an armed
request same-page script can substitute response bytes. Idle DOM events cannot create privileged
uploads; pending tab/frame/rid/sequence/size are checked. SHA proves received bytes, so genuine GPU
claims also require a known owned shader run and independent byte/corner checks.

Agent rehashed the historical R1/P09.7 GLBs and embedded PNGs, confirming the hashes recorded in
SEARCHER's report. This is historical integrity verification, not fresh P02 E2E. Existing popup
Chrome harness stubs DirectBridge.start and proves UI routing only. Fresh captured artifacts and
native DCC results must be independently attributed to the two runtime workers.
