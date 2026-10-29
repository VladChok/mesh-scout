# P06_REPORT — Mesh Scout × 3D Extractor

Date: 2026-10-30. Task: [studio-context #3](https://github.com/VladChok/studio-context/issues/3). Full task: [P06 specification](https://github.com/VladChok/studio-context/blob/codex/3d-extractor-blender-p06-task/inbox/2026-10-30-3d-extractor-blender-p06.md).

**Overall: PARTIAL — verified One Click → Blender for the supported source formats; explicit HOLDs below.** Code is in PRIVATE `VladChok/mesh-scout`, branch `codex/one-click-blender-p06-20261030`, based on preserved `baseline/p05-v13`. No merge and no code committed to studio-context.

| Stage | Status | Verified result |
|---|---|---|
| P06-A unified bridge | PASS | Both real Chrome interfaces send through the same opt-in receiver; exact Origin/token, main-thread import, no product autosave. Windows port conflict fixed and regression-tested. |
| P06-B source transfer | PARTIAL | Original GLB (including embedded PNG and disguised `.bin`), glTF/BIN/PNG and OBJ/MTL/PNG transferred; persistent source hashes match. Orphan BIN rejected; actual referencing glTF accepted. Compressed codecs and WebP remain HOLD. |
| P06-C GPU fallback | PARTIAL | Real WebGL1/2 cube capture creates mesh, UV and linked PNG. Reconstructed data is labelled; unknown sampler and oversized readback produce visible warnings. No WebGPU/animation/skin certification. |
| P06-D Blender materials | PARTIAL | Real Shader Editor/UV evidence, hierarchy/world transforms, two UV sets per mesh, PBR image colorspaces and links. AO remains an unlinked glTF export-group input and is correctly reported PARTIAL. |
| P06-E QA and delivery | PASS for tested matrix | 41 Node + 24 Python tests; 19 headed Mesh Scout scenarios + 3 headed Extractor scenarios; 57 persistent files hash-verified. Installable ZIPs and source Draft PR provided. |

## Source audit

- Mesh Scout v0.5: original ZIP SHA-256 `bad32a8b55bd550afdd7684c3bddaac67638eaec87af1f05e5fe9cc68b7eb915`; all 74 source files preserved. Baseline 30 Node / 19 Python tests passed.
- 3DExtractor-BlenderBridge-v1.3.zip: 202,837 bytes; SHA-256 `33961fa999f050fd6f235e641371364bb9ce8d6881247f5f7d5a759d400a5071`; extracted separately with path/link/size checks. Baseline 8 JS / 5 Python tests passed. Its old 17554 receiver is not installed by P06.
- Original upstream RAR preserved; SHA-256 `0bee943125fb60ef1ddcfb256511c6a6bfb807305ad7b0233db6ec2e652426df`. It was not substituted for the supplied v1.3 archive.
- SID_2_DIRT.fbx original: SHA-256 `69b9459bf300cd296acfbde272b880c8f776caef0dcad0840cadeba282144b37`, unchanged. Native GUI import of a local copy: 10 meshes, 17,089 vertices, 4 UV layers. The separate preflight found 10 materials and no image textures. This is a native FBX import test, not a claim of FBX transport support.

## Real GUI evidence

Chrome **155.0.8059.85**, Blender **5.2.3 LTS**, Windows. The receiver was installed as an actual extension ZIP into separate GUI Blender sessions. Browser tests clicked real popup buttons; there was no fake bpy importer. Existing Camera/Cube/Light objects survived. Direct sends produced no Downloads files. The product left `bpy.data.filepath` empty; the QA harness explicitly saved a local proof `.blend` afterward.

An existing user Blender already owned port 17553. Initial failed GUI attempts exposed Windows socket reuse, which was fixed with exclusive binding. Final GUI tests used ignored copies with **only the endpoint port changed to 17555**, plus an explicit test receiver override. Shipped code remains on 17553. The user's unsaved Blender and its bridge were not stopped or modified. Those initial failures are not counted as passes.

Verified browser cases: unpaired/offline error, GLB, glTF, OBJ, v1.3 glTF fixture, disguised GLB, orphan BIN rejection, referenced BIN, BLOB, WebGL1/2 textured capture, unknown sampler, oversized readback, missing glTF/OBJ texture, reconnect and popup-close completion. Wrong token returns 403; website access fails Origin/CORS. Python tests additionally exercise malformed GLB, archive traversal/link/ratio limits, offsets/size caps, queue expiry, checksum, encoded Windows paths, accessor overrun, persistent receipts and occupied ports.

Extractor: embedded-image GLB PASS; PBR hierarchy fixture PARTIAL; orphan BIN rejected. PBR fixture has two meshes, a preserved parent, correct world translations `(2,-4,3)` and `(2,-4,5)`, four UV layers total, five loaded images and four linked to Material Output. Base/emissive use sRGB; normal/metal-rough/AO use Non-Color. Base Alpha, Normal Map, Separate Color → Metallic/Roughness and UV Map routing exist in the real graph. AO is retained without inventing a misleading shader connection.

![Real Shader Editor](docs/evidence/P06-pbr-material.png)
![Real UV Editor](docs/evidence/P06-pbr-uv.png)
![GPU capture material](docs/evidence/GPU-material.png)

Removing the last imported collection removed its three objects and preserved unrelated objects. Original source files remain in local job folders. The local evidence verifier checked 57 file hashes, raw GLB equality, original glTF/OBJ equality, BIN/PNG equality, security receipts and the FBX metrics.

A supplementary native Blender check reopened the actual saved GUI proof and asserted hierarchy, world transforms and both UV sets. A fresh native import with external-image packing disabled retained all five images through persistent local paths. This supplementary check is distinct from the headed button tests.

## Limits and HOLDs

Draco/meshopt/KTX2-BasisU direct import: **HOLD**, explicit errors instead of guessed geometry or silent texture loss. WebP: **HOLD**, PNG/JPEG only in the bounded validator. Arbitrary remote FBX: **HOLD**, external-file references are not validated; owner-supplied FBX native GUI test passed independently. GPU advanced features remain PARTIAL. Browser source policy is not DNS pinning; use trusted exact origins and see [setup](docs/P06_SETUP.md). No arbitrary-site or complete visual-fidelity guarantee is claimed.

## Deliverables

`MeshScout-v0.6-P06.zip`, `3DExtractor-P06.zip`, `mesh_scout_blender_bridge_addon.zip`, reproducible package builder, setup, protocol, tests, fixture sources and notices. Local `P06_TEST_ARTIFACTS` contains receipts, originals, screenshots, input-copy evidence, hashes and `P06_GUI_VERIFIED.blend`; user assets and credentials are not uploaded. `docs/evidence/P06_EVIDENCE_VERIFIED.json` is the sanitized verification summary. Technical acceptance is recorded here; final visual/product acceptance remains the owner's decision.
