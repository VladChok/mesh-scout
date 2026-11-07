# P06 · Editable facial guides on the owner’s model copy

The owner approved creating smooth eyelid and lip guides on a copy after accepting all 305 source faces in P06. The delivered Maya ASCII scene contains the full textured character and three editable degree-three periodic NURBS curves in `Facial_Guides_GRP`. A second, isolated Maya 2026.3 process opened the package in its new location. Native verification used `MFnNurbsCurve.getPointAtParam` on the curves read from that file.

| Guide (frontal image) | Independent CVs | Native evaluations including the closing endpoint | Maximum sampled ray separation | Conservative continuous distance bound from the native readback |
|---|---:|---:|---:|---:|
| Left eyelid | 16 | 4,097 | 0.3151 mm | 0.3381 mm |
| Right eyelid | 20 | 5,121 | 0.3950 mm | 0.4136 mm |
| Lips | 40 | 10,241 | 0.3894 mm | 0.4174 mm |

The three curves each wind once around the visible inner exclusion. Every evaluated point saw a front-facing approved source triangle along the original review ray. Positive angular velocity over all projected cubic spans and one winding establish a simple closed projected loop. The spatial bound covers the *whole curve* using the maximum sampled separation plus the maximum adjacent CV spacing divided by twice the samples per span. It measures distance **from the guide to the approved surface**. The fitting target was 0.5 mm. Signed depth can vary across a faceted model; native draw-on-top makes the guides visible for editing.

The fitter chose each contour independently using clearance within the reviewed band and the original eye or mouth exclusion. It allocated more spans where the 3D path changes direction. These are suggested artistic guides. The polygonal topology in this copy is the captured topology, including its existing cuts.

### Native model, placement and portability

- Cold readback recovered 10,400 vertices and 11,783 triangles in original index order. The maximum positional error was below 1.6 × 10⁻⁸ m, maximum face-corner UV error below 7.5 × 10⁻⁹ and minimum source/native normal dot product above 0.99999996. All 22 tracked P04–P06 input files retained both SHA-256 and last-write time.
- The source receipt supplied the real Clean placement. The saved Maya transforms and pivots were identity and the floor bounds matched to within 1.6 × 10⁻⁶ cm. The guide verification explicitly maps Maya world centimetres back into glTF world metres.
- The assigned standardSurface uses the exact embedded 2,048 × 2,048 BaseColor PNG in sRGB. The Maya file stores its relative basename. Maya’s native resolver found the byte-identical PNG next to the moved scene from a different, empty project. The final ZIP contains exactly the scene and its PNG and both archived files were read back and hashed.
- The default perspective camera is centered on the face for orbiting; the default front camera is an orthographic inspection view. Native camera data put the guide hull within frame at 1:1, 4:3 and 16:9, with at least 16% margin. The preview image is the original textured frontal projection with points measured from the reopened curves. No primary scene was opened or saved during production.

### Reproducibility

The normal command replays the approved P05/P06 sheet, semantic plan and retopology proposal before creating the new guide job. Late substitutions in visible review artifacts stop publication. A disposable Windows profile and empty Maya project were used for each native process. The final source manifest SHA-256 is `fa8fbfc228f09850f0f22d9b4d49ef5cd86e35b1cb9ae626ddf3a8495fe093e3`.

All 39 local Windows tests passed, including 17 independently authored controls and both native build/relocation tests. The independent reviewer parsed the final Maya ASCII, verified knot vectors, source-face evidence and exact PNG bytes, and evaluated 29,184 additional interleaved positions against the confirmed triangles. These checks are separate from the hosted Windows runner, where licensed Maya is unavailable. The project publishes source, synthetic tests and aggregate measurements. The owner’s GLB, Maya scene, image and artist data remain local.

[Artist instructions](README.md) · [Independent review](review/INDEPENDENT_REVIEW.md) · [Saved-copy audit](review/native-audit.json)
