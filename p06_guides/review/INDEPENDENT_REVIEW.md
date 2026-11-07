# Independent facial guide copy review

Verdict **P06B_EDITABLE_GUIDE_COPY_ACCEPT_WITH_LIMITS**. Eight runtime and dependency files matched release manifest SHA-256 `fa8fbfc228f09850f0f22d9b4d49ef5cd86e35b1cb9ae626ddf3a8495fe093e3`. The accepted P05 and P06 prerequisite pins were checked before and after the source test run. No source findings remain open for this cohort. [Execution receipt](checks.json)

The reviewer checked the three approved source-face sets, the saved Maya ASCII geometry, linked private digests and cold native reopen evidence. The shareable results contain counts and numerical errors. Private asset hashes, model coordinates, guide controls, samples and texture contents stay local.

Seventeen reviewer-authored methods passed, including the complete three-feature CLI handoff and a substitution during fitting. Twenty other in-process methods passed on independent replay. The separate three-feature and mouth-only Maya launch tests belong to producer evidence. For the delivered package, the reviewer inspected the saved production copy and both producer readbacks without launching a primary Maya process. [Reviewer controls](../tests/test_independent.py) · [Saved-file auditor](audit_native.py)

## Saved artist package

The saved Maya 2026.3 scene contains three editable, degree-three periodic NURBS curves. A separate isolated Maya process reopened the physically relocated file and resolved its adjacent 2048 × 2048 BaseColor texture. An independent ASCII reader matched that PNG byte for byte to the original embedded image, checked the knots and control vertices as serialized, and recovered all 10,400 mesh positions, 11,783 triangle index triples and face-corner UV assignments. After reversing the verified Clean placement, maximum vertex error was 1.58 × 10⁻⁸ m and maximum UV error was 7.03 × 10⁻⁹. The floor and top measured 0.00000158 cm and 99.95117188 cm, respectively. [Native and geometric audit](native-audit.json)

The renderable `persp` camera uses perspective and tumbles around the face. The default `front` camera supplies the orthographic reference. The reviewer projected the saved control hull independently using native lens and view parameters. Both cameras retained at least 16% frame margin at 1:1, 4:3 and 16:9.

| Guide | Approved faces | Spans | Maya evaluations | Additional interleaved evaluations | Largest sampled true distance | Independent continuous upper bound |
|---|---:|---:|---:|---:|---:|---:|
| Image-left eye | 74 | 16 | 4,097 | 6,144 | 0.305 mm | 0.320 mm |
| Image-right eye | 72 | 20 | 5,121 | 7,680 | 0.382 mm | 0.394 mm |
| Mouth | 159 | 40 | 10,241 | 15,360 | 0.364 mm | 0.383 mm |

All 9,728 stored source witnesses reproduced from triangle vertices and barycentric coordinates. Independent knot insertion agreed with all 19,459 native Maya samples within 4.46 × 10⁻¹⁶ m. Each projected curve encircled its approved exclusion once, and every tested visible sample hit an approved face. For every parameter between samples, distance to the union of approved triangles is bounded by the largest sampled nearest distance plus half the sample spacing times the largest adjacent control-vertex separation. The three bounds meet the preset 0.5 mm tolerance.

The fit uses a two-sided depth error. The observed signed range was approximately −0.395 to +0.393 mm. The bounds certify proximity to approved triangles. Visibility and signed depth were sampled, and anatomical correctness still depends on the approved mask. The new scene retains the captured triangle topology and the verified Clean placement. Rigging, deformation and quad reconstruction are outside the guide operation.

## Findings corrected during review

- A two-pixel bridge between two nested complete annuli made them a single connected component. The earlier selection silently chose the wider ring, with over six pixels of clearance and a valid winding number. The current selector detects the additional enclosed corridor. Separate and connected competing rings both hold in the independent fixtures.
- The distance transform overestimated the clearance of supported pixels touching the frame. At a sample 0.10 pixels from the viewport edge it previously reported 8.89 pixels. The viewport now bounds this clearance.
- The native builder previously accepted independently pinned guide and model files without checking that the guide named the same model. It now checks the embedded source SHA, copy-only scope, degree, periodic form and validated fit fields. A second valid GLB with identical geometry and different bytes holds. The test also checks floor placement and rejects a substituted offset.
- The guide job now rechecks the entire artist-view and semantic packet before publishing a completed copy. A test replaces the HTML only after review reproduction, while curves are being fitted. It returns HOLD and leaves the prior jobs intact.

## Independent methods

The spline check uses general de Boor knot insertion on Maya's recorded knot vector. The distance check projects each point onto every approved triangle and tests its three closed edges. A separate front-visibility implementation intersects the projected samples with all eligible source triangles. Both the native grid and an interleaved denser grid are compared to the approved surface. The saved ASCII reader checks native curves, world units, indexed vertices, face order and face-corner UVs, and extracts the original embedded texture bytes independently.
