# Owned 4K texture capacity and Clean UV-index correction

**REAL_4K_CAPACITY_AND_UV_FIX_PASS_WITH_LIMITS — source and isolated QA only.**

One newly generated UV cube with a valid 4096×4096 RGBA PNG completed real Blender 5.2.3 LTS conversion and real Maya 2026.3 mayapy import. Blender decoded the texture and returned the four expected corner colors. Maya's MImage decoded the same 4096×4096 PNG, whose exact SHA remained `8119e6a55eadf5843fda651ed17f693936559fdab5a4048dee652076e73cab3c` through the final standardSurface BaseColor graph.

The capacity change raises only the per-image decoded RGBA budget from 16 MiB to the existing total budget of 64 MiB. The 4096-pixel axis limit, 64 MiB aggregate image budget, 8 MiB encoded image limit and 32 MiB upload limit remain unchanged. A valid second 4K image causes the two-image model to be rejected before conversion because it exceeds the aggregate budget. The original Tripo image dimensions remain unknown; this result does not claim that every Tripo capture will fit these limits.

The first native test exposed a separate UV indexing defect rather than an image failure. Maya reported three UV shells while the receipt's edge-adjacency metric reported six. Four UV indices were shared only at corners between otherwise disconnected UV islands. The source and working GLBs used 24 position/UV entries; the imported FBX/final Maya mesh contained 20 UV indices. Existing Clean code copied that table unchanged. The exact exporter-versus-importer location of deduplication was not separately measured.

The minimal Clean correction duplicates those indices across disconnected edge components. It never merges existing distinct UV indices, moves a UV coordinate, changes geometric vertices/faces, or changes normals/material assignments. Incomplete auxiliary UV sets are preserved without guessing. The rebuilt mesh is checked against the explicit target UV table, and an additional exact per-corner check ensures that the original coordinate values did not change.

Six targeted offline tests passed: the actual captured 20-index/three-shell case, idempotence and existing seams, independent coincident parts, connected triangles, incomplete auxiliary UV sets, and malformed-index rejection. After independent source review, one Maya-only acceptance run reused the unchanged FBX, PNG and Blender corner reference. It passed with:

- 8 vertices, 12 triangles, one connected component and zero boundary/nonmanifold edges.
- 24 UV indices and **six native Maya UV shells**, matching the receipt.
- All 12 faces / 36 corner UVs, normals and face-material assignments matching the independently saved Blender reference.
- All 58 pre-existing synthetic sentinel nodes preserved.
- Bottom center at world zero, zero pivots, Translate/Rotate zero and Scale one.
- One standardSurface, one linked existing sRGB PNG with the exact source SHA, and no extra imported cameras or compensation groups.

The failure history is retained. Blender PID 213428 exited 0. Initial mayapy PID 212056 exited 1 on the shell mismatch. A capture-first diagnostic mayapy PID 70072 recorded native three versus metric six before retaining HOLD. Fixed mayapy PID 80552 then exited 0 with six versus six. Blender conversion was not repeated. Each Maya process used a fresh owned profile, temp and import root, with userSetup skipped and a private port-0 Receiver. No primary Maya, Chrome, working Receiver, IndexedDB or installed file was changed.

The source candidates are:

- `repo/p09/payload/maya/mesh_scout_receiver.py`: SHA `5a8baef21cee5823d21775cfbec9eb5bb0e9a20d4890cf0e14d7d2a7abdcb9c7`. Reviewed prequeue error-receipt candidate plus the isolated 16→64 MiB per-image capacity change.
- `source-fix/mesh_scout_clean_maya.py`: SHA `5cd5da01cc62114eb852ebfdd4bba869dd5a185a7d7e26b3301c650931f581a9`. The UV-index-only correction; `uv-point-split.patch` contains the exact diff.

`capacity-result.json` contains the measured result; `evidence-manifest.json` binds all retained proofs and source files to SHA-256. The source GLB SHA is `6c2b8323fec1d91a03b09f520cfddcec76f59da5805ab8c044029ee15ea4f356`.

The minimum Maya-side runtime delta for these two fixes is those two Python files. This is **not an installation authorization or a complete deployment plan**: the separate browser receipt changes, existing recovery candidate/cohort compatibility and preservation of the current unknown session remain parent-owned gates. No new renderer, uploader or recovery architecture was introduced. Peak RAM ceilings, arbitrary assets, primary Chrome/viewport behavior and full PBR remain outside this narrow acceptance.
