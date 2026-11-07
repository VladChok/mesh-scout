# Editable Mesh Scout import in primary Maya 2026.3

The owner approved installation after opening the prepared character in Maya and confirming the textured result. The owner closed Maya normally. A fresh OS check found zero Maya processes and no listener on port 17556 before file replacement.

Three backend files from source commit `789e0b21095fddb14cc230ac1fb5ceb370b588c6` are installed in the working profile. The owner-private backup covered all three originals. Scratch replacements and reversals restored all three original file hashes, security descriptors and checked timestamps. The fresh manifest SHA-256 is `43283ff0f04619cf43409f7ba5c1271bb2af44932b821c54a5ba6152ccd21b74`.

| Installed file | SHA-256 |
|---|---|
| `mesh_scout_clean_topology.py` | `e4364d845d9254b8e96b6eae4053da6f64cd11d486943d258532d003fbc704bc` |
| `mesh_scout_clean_blender.py` | `363ad7a490f7b17b26948d3f6154bf91ec67af25b6a3bb0b124d78aa502afbbb` |
| `mesh_scout_clean_maya.py` | `70c83379eb417c5cbb421fcd78e33e6b0bd470f460dd34914fbc4b1adc6fb69d` |

Readback verified all three installed hashes and security descriptors. The inventory matched for 508 other files in the Maya scripts directory. The private post-install inventory SHA-256 is `e35fd7ee36e92ab9a5d4f87a5270099505f7f65a98000e8e7bb4d5fb48acfe35`.

Primary Maya started normally in the existing profile. Both startup samples verified code anchors for the active Bridge and ownership of `127.0.0.1:17556` by PID 209544. Timer ticks advanced from 14 to 18. The last tick was 0.297 s and 0.313 s old. The observer verified the installed backend hashes, module resolution and the route to the Blender converter. The Clean modules load on demand during an import. The diagnostic timer detached. Maya reported an empty, unmodified scene and idle queues.

## Primary button test

PASS_WITH_LIMITS

The new WebGL Ripper selection produced a terminal Clean receipt with verified source and texture bytes. Maya delivered 1 mesh(es) with 18240 triangles. The new filter omitted 2 exact zero-area triangle(s). The converter and Maya agree on topology status `PARTIAL`. Geometry, UV counts, BaseColor, normalization and original-node preservation are recorded in the accompanying receipt summary.

Source and isolated native verification are documented in the [editable import report](P03_3_EDITABLE_IMPORT_REPORT.md). Source commit [Windows CI](https://github.com/VladChok/mesh-scout/actions/runs/42303310951) passed. The converter may preserve unwelded or nonmanifold geometry with a warning so the model remains editable. Independent data for this deployment are in [primary-result.json](evidence/p033-degenerate/primary-result.json).
