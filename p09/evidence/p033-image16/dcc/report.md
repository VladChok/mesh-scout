# Actual downloaded model: bounded isolated DCC result

**CLEAN_HOLD / rollback PASS. RAW whole-file HOLD before Maya.** No editable model delivery is claimed.

The unchanged original GLB has SHA-256 `53e18bea948e05c2eac130c0765dbf6a23a5dc5ebc168ba1233839c4a56f614d` and 17,066,252 bytes. Its embedded PNG is 4096 × 4096, 16,049,024 encoded bytes, SHA-256 `51dfeea4fc7a3a14d2afbeb8c6631335800ad461d7ddf172d9eb500bafc413bd`. Blender actually decoded it; extracted and converted texture bytes retain the original SHA. The original file and both isolated copies still match after the two distinct attempts.

| Attempt | Actual execution | Outcome |
| --- | --- | --- |
| Clean | Blender 5.2.3 PID 144004 exit 0; Maya 2026.3 mayapy PID 203432 exit 1 | `CLEAN_HOLD`, `TOPOLOGY_WELD_HOLD: ZERO_AREA_FACE` |
| Raw, distinct whole-file test | Blender 5.2.3 PID 218316 exit 1; Maya not started | `RAW_STATIC_TRIANGLES_HOLD` |

Original indexed positions contain 18,243 triangles, including **two exact zero-area triangles**, with no repeated vertex index. Clean correctly held before delivering geometry. Its actual Maya receipt records `CLEAN_ROLLBACK_OK`, zero remaining owned nodes, old UUID/matrix preservation, and the dirty flag left unchanged. Final imported geometry/UV/normals/material fidelity was not reached. Receipt SHA-256: `21aabe08f0ac116cff268d97855bf6fc801b6b68ae91585ab93593eca75fe346`.

The original GLB also contains one camera node. Raw conversion starts with `read_factory_settings(use_empty=True)`, then imports the file and rejects any object outside MESH/EMPTY or with modifiers. The retained traceback stops at that guard. This is an actual file camera, not a default factory-scene camera. No runtime object inventory was retained before the guard, so modifiers are unmeasured. This whole downloaded GLB has **not** been proven identical to selected-mesh Preview bytes; the result must not be generalized to every Preview Raw send.

The reviewed encoded-image limit increase to 16 MiB addresses the separate 8 MiB rejection. It does not relax geometry, camera or modifier guards. There was no Clean retry, automatic production fallback, repair, camera removal, working Maya/Receiver/Chrome access, installation, Send or FORGE run. The distinct Raw test was explicitly authorized and stopped before Maya. Native mayapy startup attempted a hardcoded Autodesk CER log write outside the isolated profile; Windows denied it.

Full owner assets and native evidence remain private. `result.json` and `evidence-sha256.json` contain only aggregate findings, source pins and evidence hashes. No more DCC tests are needed for this bounded capacity-change report.
