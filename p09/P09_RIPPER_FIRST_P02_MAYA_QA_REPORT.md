# P02 Maya QA · fresh Ripper captures

**Isolated DCC gate: PASS.** On 2026-11-05 the four fresh Advanced Ripper captures from the owned WebGL fixture produced two successful Clean imports and two expected HOLD receipts. The worker used Blender 5.2.3 LTS build `e13b728c6880`, Maya 2026.3 standalone (API `20260300`, Python 3.11.9) and FBX plugin 2020.3.9. The four Blender processes and the one mayapy process all exited 0. [Process logs and hashes](P02_MAYA_QA_EVIDENCE/capture/run.json) · [Maya measurements](P02_MAYA_QA_EVIDENCE/capture/maya.json)

| Fresh capture | Actual receipt | Mesh and material checks | Old UUIDs preserved | New scene nodes |
|---|---|---|---:|---:|
| Textured cube | `CLEAN_PASS` | 8 vertices, 12 triangles, 1 component, 6 UV shells, 12 hard edges, 1 linked PNG | 60/60 | 7 |
| Two textured parts | `CLEAN_PASS` | Each part met the same cube counts. All 24 triangles had the correct one of 2 distinct PNGs | 67/67 | 15 |
| Missing UV | `CLEAN_HOLD / CLEAN_SOURCE_ATTRIBUTES_HOLD` | UV0 absent, PNG present. Rolled back, 0 linked images | 82/82 | 0 |
| Missing texture | `CLEAN_HOLD / MATERIAL_HOLD` | UV0 present, embedded images absent. Rolled back, 0 linked images | 82/82 | 0 |

## Capture bytes and conversion

Ripper worker commit `14b816784c6e1531c26e73577a1aa75bf1ca123c` supplies the raw GLBs, extracted PNGs and browser traces. Capture timestamps in the GLBs span 11:36:17–11:36:22 UTC. The driver checked the GLB SHA against the worker trace and each PNG file SHA against the exact image bufferView bytes. It copied the source to its private input directory and verified the copy again after conversion and import. The six production Python files came from `06ea26b4fe78ebb3be846f390267589211e29e06`. [Capture traces and originals](P02_RIPPER_QA_EVIDENCE/) · [Raw, working GLB, FBX, PNG, manifest, weld and payload byte hashes](P02_MAYA_QA_EVIDENCE/capture/run.json)

| Input | Raw Ripper GLB SHA-256 |
|---|---|
| Cube | `c3c7c24335115f08e4df8d2847ca670db0dfb8b4ed069a8f62a86ab9a8189261` |
| Two parts | `2c9b545648f6e2ade0c6c3d79ab4572bdc611fed4d2200c7b9a88d44cd835ae7` |
| Missing UV | `40edf6fdd493a4c03f5b7c211cac768b14cfdd8ad68fd85c1f2e34fe4596659d` |
| Missing texture | `5a0156fe02691138977837158050a68199fdcf2c96cce1d82e65ab3eb141a7f1` |

The converter welded each positive cube from 24 vertices across 6 disconnected face islands to 8 vertices in one closed component. It recorded 12 paired edges, 16 merges and 0 final boundary/nonmanifold edges. The archived working GLBs are geometry-only Blender derivatives. [Cube weld](P02_MAYA_QA_EVIDENCE/capture/cube-weld.json) · [Two-part weld](P02_MAYA_QA_EVIDENCE/capture/two-parts-weld.json) · [Cube derivative](P02_MAYA_QA_EVIDENCE/capture/cube-working.glb) · [Two-part derivative](P02_MAYA_QA_EVIDENCE/capture/two-parts-working.glb)

## Maya observations

The corner check matched each source GLB triangle to a final MFnMesh triangle by its three bottom-centered world-space positions and verified cyclic winding. It checked all **36** cube corners and **72** two-part corners. In centimetres the maximum position error was `0.00003258414` (tolerance `0.001`). Maya UVs matched `(gltf.U, 1 - gltf.V)` with maximum error `0.0` (tolerance `1e-5`). The minimum normalized normal dot product was `0.999999999999984` (threshold `>0.9999`). Every triangle was consumed exactly once. [Measured mesh results](P02_MAYA_QA_EVIDENCE/capture/maya.json)

The body of each positive receipt identifies a clean delivery. The final root had identity world matrix, zero translation/rotation, unit scale, zero world rotate and scale pivots, bottom Y = 0 and centered X/Z. The calling scene already had a `CapturedAsset_GEO` and `CapturedAsset_MAT`. Maya delivered `|CapturedAsset_002_GEO` for the cube and `|CapturedAsset_003_GRP` for the two-part assembly. The UUID delta contained only the mesh transforms/shapes and named standardSurface, shadingEngine, file, place2dTexture and materialInfo nodes. The job namespaces were gone after import. [Cube receipt](P02_MAYA_QA_EVIDENCE/capture/cube-receipt.json) · [Two-part receipt](P02_MAYA_QA_EVIDENCE/capture/two-parts-receipt.json)

The final shading groups and incoming shader plugs were queried in Maya. Each standardSurface BaseColor connection pointed to the expected sRGB file node and to an existing PNG under that case's private texture directory. The cube and the first part used `f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79`. The second part used `77e8be07083adb42970ccae327a11d8a3abc88737da8f79fa6f1897962a4f5a8`. These hashes matched the GLB material → texture → image assigned to each source face. [Material graphs, file hashes and per-mesh assignments](P02_MAYA_QA_EVIDENCE/capture/maya.json)

The synthetic pre-existing scene included a nonuniformly scaled and rotated cube, assigned material with sRGB texture, camera and active namespace. For each import the harness compared every pre-existing UUID record from the accepted P09.6 scene snapshot, including local/world transform matrices, mesh points/face-corners, per-face shading assignments, material inputs, texture bytes, shading-group memberships and camera focal lengths. It compared the original snapshots before redacting private paths. The public baselines and matching post-import subset digests are linked per case in the measurements. Both HOLDs reported rollback PASS and left the same 82-node scene. [Scene checks](P02_MAYA_QA_EVIDENCE/capture/maya.json) · [Missing UV receipt](P02_MAYA_QA_EVIDENCE/capture/missing-uv-receipt.json) · [Missing texture receipt](P02_MAYA_QA_EVIDENCE/capture/missing-texture-receipt.json)

## Scope and reproduction

The DCC harness uses the production Clean converter and import transaction. It supplies job storage and the production disk receipt method locally, with no socket. Each disk receipt matched the in-memory terminal job before path redaction. Maya ran in a new unnamed standalone scene with disposable user, script, module, project, receipt, app-data and temporary directories. No Maya scene files were produced. Browser-to-Maya GUI transport and the primary installed session are **NOT_RUN** in this milestone. The production receipt marks full PBR and FBX fidelity **PARTIAL**. [Launch and isolation checks](tests/p02_dcc_driver.py) · [Transaction and measurements](tests/p02_maya_capture_qa.py)

From the checkout root, run the following with paths to the two DCC executables and unused private scratch directories. The handoff folder contains the four Ripper worker manifests and corresponding GLBs/PNGs.

```powershell
python -B p09/tests/p02_dcc_driver.py --blender $blenderExe --mayapy $mayapyExe --work $newCaptureScratch --handoff p09/P02_RIPPER_QA_EVIDENCE
python -B p09/tests/p02_dcc_driver.py --blender $blenderExe --mayapy $mayapyExe --work $newControlScratch --fixtures
```

The separate offline P09.6 controls passed 3/3 using the final measurement logic. Node, three Blender processes and mayapy all exited 0. The two-part control passed 72 corners. Missing UV and missing image both held with rollback PASS. An earlier control run exited 1 because the harness compared the current namespace to a literal leading-colon spelling. The corrected check compares Maya's before/after namespace and FBX mode and validates the intended namespace name independently. The isolated Maya process also logged a Windows known-folder lookup warning. Its queried Maya app directory resolved under the private scratch root and the four fresh captures completed successfully. [Offline control process logs](P02_MAYA_QA_EVIDENCE/controls/run.json) · [Measurements](P02_MAYA_QA_EVIDENCE/controls/maya.json) · [Initial control failure](P02_MAYA_QA_EVIDENCE/initial-control-mayapy-exit-1.txt)
