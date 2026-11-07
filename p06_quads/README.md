# P06C semantic eyelid retopology

P06C builds an editable annulus from the owner-approved image-left eyelid and its periodic cubic guide. Each column crosses the guide. Each circumferential row closes at the corner with shared vertex indices. The inner and outer boundaries remain available for subsequent adjustment or transition topology.

## Open the artist copy

Unzip the private package into a folder and open `Eyelid_Image_Left_Retopo.ma` in Maya 2026.3. Keep both adjacent PNGs beside the scene. The starting view frames the eye. Pick `Eyelid_Image_Left_Retopo_GEO` in the Outliner for component editing. `Eyelid_Retopo_LYR` shows its wires over the source. Toggle that layer to compare with the captured surface. For a shaded isolated inspection, hide `Reference_Source_LYR` and enable Shading on the retopo layer. The original guide curves are available under `Facial_Guides_GRP`.

## Offline command

From a checkout of this branch with Python 3.13 and the pinned requirements installed, run:

```text
python -B p06_quads/tools/pin.py
python -B -m p06_quads --request request.private.json --request-sha <trusted_sha256> --out <existing_empty_jobs_directory>
```

The operator supplies a `quad-authoring-request/v1` JSON object with `feature` set to `eye_a`. Each entry of `inputs` has an absolute local `path` and a trusted `sha256`. The exact roles are listed in `job.INPUT_MIB`. They cover the copied GLB, original BaseColor, P05 analysis and region map, P06 seeds, reviewed sheet, artist decisions and proposal, P06B curves, witnesses, previous Maya copy and its cold-read receipt. All inputs are rechecked before publication. A successful run publishes a new private directory containing patch topology, projected vertex witnesses, a baked PNG and a SHA manifest. An interruption or validation failure leaves no published partial job. A successful retry yields a fresh directory.

The Maya writer runs independently:

```text
python -B p06_quads/maya_patch.py --help
```

Use `--build` with the accepted base scene, source GLB, guides, sealed patch, bake, pins, fresh output and private QA root. Use `--verify` in a separate fresh Maya profile after moving the three-file package. Supply the saved scene SHA. Both runs require the pinned Maya 2026.3 binaries. Each fresh process returns an operator-private native receipt. The working session and its preferences are outside the execution path.

## What is measured

The authoring step redistributes columns along the periodic guide, constrains sharp surface transitions, and reprojects each new vertex to the visible approved source. Two nested closed boundary cycles and oriented convex projected cells establish a non-overlapping annulus. Interior valence is four. Every triangle of both possible quad tessellations is clipped against visible source triangles. Within each overlap cell the two depths are affine, so the maximum along the reference view ray is attained at a corner. Coverage, strength and direction of normal changes, and worst depth are recorded. The maximum same-ray budget is 0.5 mm. The signed source-facing geometric normal budgets are 35° area-weighted p95 and 75° maximum.

The patch gets its own continuous UV chart and baked sRGB BaseColor. Full-surface samples use the original triangle UVs and materials, including at source UV cuts. Subtexel probes and the closed row transition check the transferred color. Fresh Maya read-back checks the actual four-corner polygons, triangulation, UV indices, unlocked normals and assigned shader and verifies both relative texture paths.

The review compares the same cameras at 0°, 45° and 90°. The source and new wires are depth tested against the rest of the face. The local silhouette compares the patch to the corresponding clipped part of the original surface. The separate whole-character silhouette includes the preserved head. These are software comparisons from actual Maya-read geometry. Private model data, scene files and artist images stay in the local delivery.

P06C.1 covers one separate eyelid mesh, with artist review pending at delivery. Stitching to the head, the second eye, lips, hands, character-wide topology and deformation have their own review stages. Import, FORGE and the existing P05/P06 modules have no dependency on this package.
