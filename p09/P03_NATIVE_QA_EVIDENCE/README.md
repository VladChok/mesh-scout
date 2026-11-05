# P03 explicit Raw backend — isolated native QA

Status: **SOURCE_QA_PASS_WITH_LIMITS / PRODUCT_RELEASE_HOLD**.

This evidence covers the source backend and disposable native processes. It does
not claim an installed extension cutover, GUI Maya or firing MTimerMessage.
The first cohort imports exact handed-off Chrome/GPU artifacts separately.
An additional isolated Chrome-to-production-HTTP-to-Blender-to-mayapy cohort is
recorded below; its manual main-thread pump is not a GUI/timer substitute.

## Implemented contract

- Existing strict `clean_maya:true` behavior is unchanged. Explicit Raw is
  `maya_mode:"raw_preserve"`; contradictory Clean+Raw is rejected at upload.
- Updated receiver health advertises `maya_raw_preserve_v1` and
  `review_provenance_v1`. Older installed receivers do not advertise Raw.
- Closed review provenance is limited to 8 KiB, 128 unique selected rows, bounded
  names and counts; controls and path separators are rejected. It is copied to
  the job/receipt as **untrusted selection metadata, not authorization**.
- Raw accepts static triangle GLB only, and preserves its exact original bytes,
  SHA, separate mesh parts and original node placement metadata. There is no
  welding, world normalization, derivative GLB, scene reset/save, or broad cleanup.
- The trusted Blender adapter records pre-FBX world corner positions, UVs,
  normals, material aliases and winding. Maya compares the actual imported
  triangle tuples per mesh, including vertex/part counts. Conservative numeric
  mismatches hold. Quantization: position 0.001 cm, normal 0.0001, UV 0.00001.
- Available encoded textures are checked by SHA before import and connected
  through the existing namespace-scoped stable material mapper. Raw preserves
  FBX materials; it does **not** claim standardSurface or full PBR fidelity.
- ImportJournal command-return ownership and native shading support witnesses
  bound all cleanup. Raw additionally verifies old UUIDs, transform matrices,
  mesh data, face assignments, shader/file/camera values and DG connections.
  Only exact append-only Maya shader-registration links are excluded from that
  equality check; old registration links remain checked. Unknown owned types,
  SHA mismatches or unsafe dependencies hold and use verified bounded rollback.
- Successful Raw is `RAW_IMPORTED_WITH_WARNINGS`, `raw_delivered:true`,
  `result:PARTIAL`, `fbx_fidelity:PARTIAL`; never `CLEAN_PASS`. Missing original
  UV/normals/images are explicit warnings, never fabricated source guarantees.

## Native results

Actual Blender **5.2.3 LTS**, build **e13b728c6880**; actual Maya API
**20260300**, FBX **2020.3.9**. Dedicated P03 cohort constructs no HTTP receiver
and binds no port. It invokes production preservation/write_receipt methods on
an uninitialized transport object. Every successful receipt matches its on-disk
receipt; originals remain and temporary upload folders are released.

`native-run.json`, `native-maya.json` and `native-mayapy.txt`: **PASS**.
Twenty mode/case combinations (including two converter rejections) plus three
negative import checks:

| Case | Strict Clean | Raw |
| --- | --- | --- |
| Owned UV-seam cube | PASS | IMPORTED_WITH_WARNINGS |
| Baked offset geometry | regression PASS | IMPORTED_WITH_WARNINGS |
| Node translation + nonuniform scale | — | IMPORTED_WITH_WARNINGS; source placement retained |
| Two touching independent parts | regression PASS | IMPORTED_WITH_WARNINGS; two parts retained |
| Unicode material, two PNG/materials | regression PASS | IMPORTED_WITH_WARNINGS; original PNG SHA retained |
| Overlapping ambiguous shell | HOLD | IMPORTED_WITH_WARNINGS; no welding |
| Overlap in one mesh with two PNG/materials | HOLD | IMPORTED_WITH_WARNINGS; disconnected shells retained |
| 13,728 triangles / coincident independent shells / two PNG/materials | HOLD | IMPORTED_WITH_WARNINGS; 27,456 vertices and all triangles retained |
| Missing UV / missing PNG / missing normals | regression HOLD | IMPORTED_WITH_WARNINGS with explicit absence |
| Two parts with mixed authored NORMAL / UV0 availability | — | RAW_MIXED_SOURCE_ATTRIBUTES_HOLD; no Maya import |
| Exact headed-Chrome GPU cube artifact | PASS | IMPORTED_WITH_WARNINGS |
| Exact headed-Chrome selected second-part artifact | — | IMPORTED_WITH_WARNINGS |
| Tampered image SHA | — | RAW_TEXTURE_SHA_HOLD; no import started |
| Injected failure after FBX import | — | RAW_INJECTED_QA_HOLD; rollback PASS |
| Reversed reference triangle winding | — | RAW_GEOMETRY_UV_NORMAL_MATERIAL_HOLD; rollback PASS |

GPU cube source SHA:
`74586296122a6aaaa8d65cec7fa30d75c63c3bb038736c2f531cbcf0b0e097b4`.
Other exact source and payload SHA values are in `native-run.json`.
All old synthetic sentinel objects, material connections, geometry, camera,
UUIDs and matrices were preserved. No scene files were created.

Established native regressions: **PASS**. `regression-run.json` and sanitized
logs show P09.4 material mapping, P09.6 Clean (**16 cases**) and P09.6C rollback
(**28 fault cases**). These established tests use their own ephemeral port-0
receivers in disposable mayapy, never the installed receiver or port 17556.
Python regression suite: **54 PASS**; new provenance/mixed-attribute suite: **4 PASS**.

## Real isolated Chrome → production receiver → mayapy

`native-http.json`: **PASS** for two genuine jobs, production HTTP validation,
trusted Blender conversion, real Maya import and on-disk receipt preservation.
The worker used its own Chrome profile with the source extension and an ephemeral
receiver port; neither primary Chrome nor Maya was touched. All pre-existing
synthetic sentinel nodes remained unchanged. No scene was saved, no MTimerMessage
was registered, and the disposable receiver shut down normally (exit0).

- Clean job `312fc025-98c8-4e56-af0a-553fed8f8663`: `done/CLEAN_PASS`, one mesh,
  eight connected vertices. Uploaded source SHA
  `596ec401553d54513d5887d2f0206b483e4b02f32cc0ad06fdae4faca96e8224`.
- Raw selected second-part job `54d886a1-6ae6-48dd-8085-4e9e358e6176`:
  `done/RAW_IMPORTED_WITH_WARNINGS`, one mesh, 24 source vertices, source SHA
  `ebe16ad1fb33a23eef07112b32db76ef927de3a6fb8a58acbb8d914310ba2ab1`.

**UI limit:** the Raw backend finished and persisted its real receipt, but the
initial service harness stopped as soon as both jobs were terminal, before the
browser's final poll. The browser therefore recorded Raw `unconfirmed`. This
is not a successful final Raw UI status claim. No job was resent to that service.
The QA-only service now supports one/two owned jobs and a fifteen-second terminal
polling grace. Its random token/control JSON is private and untracked.

**Fresh one-job verification:** `native-http-fresh-raw.json` is **PASS** for a new
isolated Chrome capture/session, new service/root/token and one Raw job only.
The viewer worker independently observed trusted Chrome UI terminal `done` /
`RAW_IMPORTED_WITH_WARNINGS`, including a real MV3 service-worker stop/IDB restore
before Send. This was a new owned test, not a resend of an unknown job. Genuine
native job `73765080-c1b1-4e24-aa0b-4ad170cc882e`, source SHA
`d4b860d72b5f6c15ce517d7385cd5b22bd2b8401b54b6fa58478c268887442bc`,
one mesh/24 vertices, old sentinel scene preserved, no scene saved, normal
service exit0. The earlier two-job UI-poll limitation remains recorded above;
the fresh test confirms it is resolved in this QA harness. Actual browser
evidence belongs to the parent viewer cohort `native04-fresh-raw/report.json`.

**Final-candidate Clean verification:** `native-http-final-clean.json` is **PASS**
for one new isolated Clean job, executed directly from the final managed source
checkout at `29685b7af73a33ddbeaa4c34f9c2a807d1259c99`. The viewer worker used
the committed Git blob bytes of that revision and observed trusted Chrome UI
terminal `done/CLEAN_PASS`; browser evidence is `native05-final-clean/report.json`.
Native job `35c50eeb-df23-4575-bef0-f9df19f89ebf`, source SHA
`9c9d467e93b3b000ebd539f40f01a643827c7ba1cf157840f275d25574f2c218`,
one mesh/eight connected vertices, unchanged old sentinel graph, no scene saved,
normal service exit0. `native-final-source-proof.json` records physical SHA for
all six product Python modules and five harness/dependency files, their committed
Git blob SHA, explicit CRLF/LF equivalence, and equality again after the job.
Physical backend line endings are recorded honestly; no source was rewritten.

Reproduction commands are the two dedicated drivers in `p09/tests`:
`p03_dcc_driver.py` (optional `--gpu-handoff` directory containing cube.glb,
two-parts.glb and report.json), and `p03_regression_driver.py`. Both require a
fresh `--work`, the trusted Blender executable and trusted `--mayapy`.

## Limits and pending gates

Raw deliberately retains the FBX/PBR warning, does not join seams, does not clean
names/pivots, and does not normalize position. Unsupported animation, skin,
morphs, cameras/non-mesh data, scene units/axis, geometry/material mismatch or
unknown ownership yield HOLD. Mixed source UV/normal availability explicitly
yields HOLD, so missing normals in one part cannot disable validation elsewhere.
The 13,728-triangle owned stress control consists of 572 spatially distributed
coincident cube pairs in a roughly 75cm extent, two original PNG/materials and
one mesh with independent shells. It verifies this synthetic ambiguity case;
it is not evidence that every complex model is safe. A preliminary 75m-extent
variant conservatively held on quantized geometry proof and rolled back PASS;
numeric mismatches are not silently repaired or declared imported.
Installed P02 and the owner's live Maya/Chrome/Bridge remain untouched. FORGE is
not implemented. Final integrated trusted extension review, independent review
and CI belong to the parent integration gate.
