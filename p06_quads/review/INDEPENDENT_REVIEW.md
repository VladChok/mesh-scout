# Independent P06C.1 eyelid patch review

**P06C.1_SOURCE_AND_NATIVE_ACCEPT_WITH_LIMITS · ARTIST_REVIEW_PENDING.** Eight runtime and dependency files matched release manifest SHA-256 `58727cfa85c43bf77050f548878203619145ba2bd8934dc52f679d3064be0b49`. Eleven reviewer-authored test methods and fourteen other in-process methods passed independently, including the normal CLI rejection of an unauthorized eye. The separate optional native build/relocation test belongs to producer execution. The reviewer independently checked the actual extracted Maya scene and the producer's isolated cold reopen. No source findings remain open. [Execution receipt](checks.json)

This review covers one detached patch on the artist-approved image-left eyelid region. The reviewer owns the tests and audit under this directory and has made no implementation edits. Source, texture, scene and facial coordinate data remain in the local artist package. The public audit reports aggregate measurements.

## Delivered Maya geometry

The new editable mesh has **492 four-corner polygons in six bands**, seven closed vertex loops of 82 vertices each, and 1,066 indexed edges. All 574 vertices lie more than 10 µm from every original vertex. The saved polygon records give two simple boundary cycles with 164 valence-three vertices and 410 valence-four interior vertices. All tested face orientations were consistent and the approved-view projection had zero self-intersections. Maya internally split 190 quads on one diagonal and 302 on the other. The original 10,400 vertices, 11,783 triangles, UV assignments, 2,048 × 2,048 texture and three guide shapes survive as separate reference data. The archive contained the same Maya scene and two image files that passed the cold reopen. [Saved-copy audit](native-audit.json)

| Measurement | Independent result |
|---|---:|
| Maximum depth difference over both possible diagonals | 0.42121 mm |
| Maximum depth difference for Maya's actual diagonals | 0.38726 mm |
| Largest shortest surface distance among 44,280 native triangle probes | 0.27504 mm |
| Maximum centre-row distance from the 16-span guide | 0.31718 mm |
| Native front-oriented normal deviation, projected-area median / p95 / worst | 0.64° / 19.60° / 74.77° |

The analysis tested the complete footprint of each new facet against the allowed set of 74 source triangles. No unapproved or uncovered fragment exceeded floating-point area tolerance. The measured depth maxima bound distance in the front-view ray direction. The 44,280 Euclidean probes measure shortest distances at specified points. At the steepest local feature the native normal approaches the preset 75° limit. About 0.0883% of projected area exceeds 60°. The narrow corners also produce elongated cells, with a maximum edge-length ratio of about 29. Those corners remain an artist review point.

## Texture and silhouettes

The 1,024 × 640 sRGB bake used a new top-left planar UV chart. All **161,994 covered texel centres** agreed with independently recomputed, rounded source BaseColor. At 31,488 additional subtexel probes, mean absolute channel error was 0.095 on the 8-bit scale and the maximum was one level. The 384 cyclic-closure probes also had a one-level maximum. This approved cohort had no internal indexed-source UV discontinuity between participating source faces; the separate synthetic discontinuity fixture passed.

Independent 384-pixel local viewing windows yielded clipped-source/patch area IoUs of 1.0000 from the front, 0.9975 at 45° and 0.9849 in exact profile. The retained character gained zero exterior silhouette pixels in all three windows. The final 1,296 × 1,128 comparison contains distinct original and new wireframes in all six panels. The software comparison isolates the topology for viewing; points behind intact skin in the actual overlaid scene can be occluded. Fresh Maya readback established editability and portable texture resolution.

## Checks

- Reconstruct manifold incidence, oriented edge use and vertex links directly from the saved quadrilaterals. Verify a single annulus with two simple boundaries, interior valence four, boundary valence three, convex consistent faces and absence of projected edge intersections. Compare the middle ring with the periodic guide using generic de Boor knot insertion.
- Rebuild front-visible source ownership by clipping against every opaque source triangle that covers each patch facet. Remove closer, competing and ambiguous surfaces. On each remaining convex fragment the orthographic source depth and patch depth are affine, so the largest absolute difference occurs on a fragment vertex. Test both diagonal choices and Maya's actual triangulation. Independently sample shortest Euclidean distances to the approved source triangles.
- Compare front-oriented geometric normals with a signed dot product. A synthetic pair of steep, oppositely sloped faces stays within the distance tolerance while differing by 157.38°. Folding the normal comparison to an unsigned angle incorrectly reports 22.62°. The corrected test detects the discrepancy. Subpixel foreign occluders and a ridge that touches all four patch corners are separate controls.
- Verify the new top-left UV chart, UV face corners, gutter, texel coverage and continuous-color sampling against the original source mapping. Reconstruct linear-light bilinear filtering and compare in 8-bit sRGB. Exercise cyclic closure and a stepped source UV mapping. A synthetic control checks vertical orientation. The initial bake passed NumPy scalar bounds to a strict upstream camera constructor; the normal bake path now converts them to ordinary floats.
- Verify explicit first-eye authority and the saved native cubic's form, compact knots, repeated CVs and measured fit. Wrong source/region/eye, protected faces, altered knots or tail and an invalid signed fit limit are covered by the independent tests.

The frozen native file and both texture sidecars matched their private source bindings. The one-eye patch remains a separate mesh. Stitching, opposite-eye retopology, full-head edge flow, rigging, deformation and normal-map transfer remain outside this result. [Independent topology and sampling oracles](oracle.py) · [Native/visual auditor](audit_copy.py)
