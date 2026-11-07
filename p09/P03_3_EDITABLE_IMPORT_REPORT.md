**P03.3 — editable delivery of captured geometry**

**Result: EDITABLE_MODEL_READY_WITH_WARNINGS / SOURCE_QA_PASS_WITH_LIMITS / PRIMARY_PATCH_NOT_INSTALLED.** The owner's model has been delivered successfully in isolated Maya2026.3, saved to Maya ASCII, and imported again in a fresh isolated Maya process. A byte-identical private owner copy named `Model.ma` is ready for File → Import. No live Send or primary scene import was performed.

Owner direction: prioritize getting the captured model into Maya for manual editing; omit zero-area triangles instead of refusing the whole asset. Work is confined to source and isolated Blender/Maya. Installed files, primary Maya, Chrome, IndexedDB, Receiver lifecycle and FORGE remain unchanged.

Candidate behavior: filter only geometrically exact-zero triangles on a working copy, using exact arithmetic over the finite represented coordinates. Preserve the source GLB, all retained points and corner UV/normal/material/color data. Valid tiny triangles are not erased. If the existing conservative seam planner refuses the remaining valid triangles, preserve their topology with an identity remap and explicit PARTIAL warning, without a guessed weld. Invalid arrays, nonfinite values, size limits and an empty retained mesh remain HOLD. All prior seam functions are unchanged.

The exact source GLB SHA remains `53e18bea948e05c2eac130c0765dbf6a23a5dc5ebc168ba1233839c4a56f614d`. It has18,243 indexed triangles. The previously accepted Blender importer represents18,242, with one duplicate indexed triangle collapsed before this new filter. The new filter removes exactly2 zero-area faces from that representation, retaining18,240. Remaining source inconsistent winding and9 nonmanifold edges are explicitly preserved for editing, not described as repaired or fully welded.

The original PNG SHA remains `51dfeea4fc7a3a14d2afbeb8c6631335800ad461d7ddf172d9eb500bafc413bd`:4096×4096,16,049,024 encoded bytes. Neither model nor texture is published to GitHub.

Initial source tests:8 focused +6 independent adversarial PASS. Existing27 material identity, conservative seam, metadata and rollback outcome regressions PASS. The source-only reviewer approved the filter and explicit partial path, without claiming actual model delivery.

Actual candidate run1: Blender5.2.3 exit0; Maya2026.3 returned CLEAN_VERIFY_HOLD and rolled back. Native receipt confirmed no delivered mesh, rollbackPASS, no remaining owned nodes and preservation of58 old nodes in the declared snapshot scope. No export from this failed attempt is accepted.

A bounded Maya-only diagnostic reused the retained FBX; no Blender repeat was needed. It established the precise failure: NORMALS. Faces/UV/color arrays were exactly equal, with28,308 vertices,18,240 faces and54,720 corners, but44,399 corner normals differed; minimum dot0.8718459. This is not an index-reordering failure. Shared-normal-ID overwrite is not established. All previous guards remained active, and failed-run evidence is retained.

The scoped follow-up uses Maya's documented [face-vertex normal assignment API](https://help.autodesk.com/cloudhelp/2026/ENU/MAYA-API-REF/py_ref/class_open_maya_1_1_m_fn_mesh.html) only for explicitly partial, preserved topology and only when the original normal assignment fails its unchanged comparison. It may harden face boundaries: normal-sharing/edge-smoothing quality stays PARTIAL. Normal values, UV, geometry and scene-preservation guards remain active. Five additional independent normal-restoration tests passed.

The changed-source Maya-only run delivered the model: actual receipt CLEAN_PASS with result PARTIAL, standardSurface and the original PNG, identity TRS, origin/base/pivots at zero, and58 old nodes preserved in the snapshot scope. All18,240 oriented faces matched the retained Blender result; all54,720 corner UV values matched exactly, minimum normal dot0.999999865, zero normal mismatches, and maximum point-component difference1.63e-5cm. The independent reviewer recomputed these values from saved private arrays.

The older strict QA assertion comparing UV-shell counts still produced HOLD and is retained, not relabeled. Its cause is now proven:47 same-winding shared UV edges are excluded by the receipt's opposite-winding edge metric, giving6,985 components; native Maya and the UV-index graph both give6,943 shells. UV tables and corner IDs are unchanged. This known counter-definition difference on malformed winding does not mean measured UV coordinate loss. The acceptance here is editable delivery with warnings, not fully welded/manifold Clean QA.

A separate fresh mayapy process then imported the exported `.ma`: exit0,18,240 triangles/28,308 vertices, UV error7.45e-9, minimum normal dot0.99999985, verified4096×4096 PNG SHA and standardSurface, correct origin/pivots/TRS. Its55 baseline nodes remained unchanged; no script, expression, camera or unknown nodes were added. The exported `.ma` has SHA `da0762e100950ab909268f9828cab6a1550708bcb4410daff270bfc40934a4e4`,5,208,182 bytes. The private short-path owner copy has exactly these bytes. Its existing absolute PNG path was verified and retained; this is a local personal-use artifact, not a portable release package.

Windows source CI [42303310951](https://github.com/VladChok/mesh-scout/actions/runs/42303310951), job128186303958, passed all steps on source commit `789e0b21095fddb14cc230ac1fb5ceb370b588c6`:8 focused +11 independent tests and27 existing regressions. All10 source blobs were read back exactly. The five other existing PR workflows also completed successfully on this commit. Source-native tests and actual DCC evidence are separate; none is represented as live Chrome GUI QA.

Ready backend update, **not applied**:

| Maya USER file | Installed SHA-256 observed read-only | Candidate SHA-256 |
|---|---|---|
| mesh_scout_clean_topology.py | a6ecc5e45cc62be7e58d9c709c992247d29fc6f3678fb9eb3e41f5e02f049e59 | e4364d845d9254b8e96b6eae4053da6f64cd11d486943d258532d003fbc704bc |
| mesh_scout_clean_blender.py | d5f1199540fe55e976705980da39d1eb9103c2d49ff2ea034096548b9b9e6099 | 363ad7a490f7b17b26948d3f6154bf91ec67af25b6a3bb0b124d78aa502afbbb |
| mesh_scout_clean_maya.py | 5cd5da01cc62114eb852ebfdd4bba869dd5a185a7d7e26b3301c650931f581a9 | 70c83379eb417c5cbb421fcd78e33e6b0bd470f460dd34914fbc4b1adc6fb69d |

The first two installed files differ from the tested baseline only in line endings before this patch; normalized code matched exactly. Existing target ACLs are inherited. A later cold deployment must recheck hashes/idle state, protect the owner's scene, create a fresh private three-file backup, rehearse exact forward/reverse on copies, replace only these files while Maya is closed, preserve ACLs, and verify loaded candidate code after normal startup. It requires no extension, recovery cohort, Receiver, pairing or Native Messaging update. No hot reload or forced close is proposed. The ready `.ma` can be used immediately without that deployment.

Final independent acceptance: **ACCEPT_EDITABLE_MAYA_ARTIFACT_WITH_WARNINGS**, sanitized review SHA `9b1123a1a6cb3f4550e339bd37ca347415c6a8ee1855d1b2128d030d3e3b8b76`. The reviewer independently hashed the final owner copy and verified the retained native reimport evidence. No additional primary-app test is implied or required for this private file delivery. Mesh Scout's installed automated path still uses the previously accepted image16 build; the new three-file behavior remains a ready source candidate.
