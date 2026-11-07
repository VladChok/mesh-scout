# P06 · Facial markup and source-edge proposals

**P06_PROPOSE_AND_REVIEW_ACCEPT_WITH_LIMITS.** The next Mesh Scout stage can present local facial hypotheses against the original BaseColor, record an artist's exact choices and build a source-indexed proposal for loop placement. Execution on a copy is a future operation.

### Actual saved import

The operator inspected front and back BaseColor renders of the SHA-bound P04 asset, selected the frontal +X view in GLB world coordinates, and traced each visible eyelid band and the area surrounding the mouth independently. Internal polygons excluded the visible centers of the eyes and mouth. A source triangle qualified only when fully framed and sufficiently covered by unambiguously visible pixels inside the proposed band. Any of its visible samples inside an exclusion disqualified it.

| Proposed zone in the frontal image | Source triangles | Indexed P05 regions | Highlighted pixels in the 770 × 770 review |
|---|---:|---:|---:|
| Eyelids on the left | 74 | 2 | 4,603 |
| Eyelids on the right | 72 | 2 | 4,466 |
| Lips and mouth corners | 159 | 1 | 17,132 |

The three proposals share zero source triangles. Their masks, complete face references and rendered review page were compared to the preview presented to the owner. The final face references and pixels matched exactly. The ten original P04/P05 input files retained their SHA-256 values and last-write times. The private page opened in isolated, offline Chrome 156.0.8078.80. The original texture, three individual masks and composite switched correctly. Its initial state had three undecided areas, zero downloads and zero external requests.

These bands are operator proposals. Each contains complete captured triangles, so the border can be jagged around a curved eyelid or lip. A single view establishes sampled visibility on the front. The owner can decide separately whether each band is an appropriate starting point. Anatomical edge flow and deformation have not been established by these measurements.

### Owner-reviewed plan for this model

After inspecting the actual overlay, the owner explicitly accepted both eyelid regions and the mouth. The local reviewer recorded all 305 unique triangles in five component-scoped decision spans. The P06 command reproduced the accepted P05 plan and generated one semantic plan and one retopology proposal, with zero mirror approvals. The two artifact hashes and their source binding were checked. The reviewed image, face lists, decisions and output files remain private.

| Accepted area | Source open edges | Edges to adjacent faces outside the mask | Boundary components found |
|---|---:|---:|---|
| Image-left eyelids | 69 | 33 | 2 branched components |
| Image-right eyelids | 58 | 34 | 1 branched component and the 3 edges around one selected triangle |
| Mouth | 161 | 52 | 2 branched components and closed contours of 3, 5 and 10 edges |

The owner-approved region labels establish where to place guides. The observed source edges contain branches in all three areas. A closed boundary around an individual triangle supplies no independent evidence for an anatomical loop. A local comparison image shows the approved masks alongside visible measured edges. The next task is designing directed eyelid and lip guides on a separate copy. This stage generated planning documents and a visualization, with no changes to the working Maya scene or source mesh.

### Source and isolated acceptance

Verified release manifest SHA-256 `89c1f8692c499b06e373f0e4488b0508052a5fd55f1bd2e0e06d16615bf28fdd`. The module accepts the verified P05 release `7ecae54ec85f816adbbfac08371afeb2574e7d96cf40bb7804286345340a9e95`.

All 42 distinct Windows tests passed, including 22 independent controls. The synthetic browser-to-plan path exercised the neutral default, partial choices, explicit rejection, single download and plan reproduction. A separate source annulus with a known area of 12 m² produced eight boundary edges and two closed contours. Branches, open edges, attribute splits and protected areas remain explicit in the proposal. Source contours require artistic direction before they can specify an eyelid or lip loop.

The depth check tracks the nearest two layers, which avoids attributing a nearly tied pixel to a face purely because of draw order. The review step stages the P05 plan until the final sheet, evidence and decisions have been rechecked. Altering the sheet during reproduction prevented publication. A P06 receipt binds the exact view to the recorded plan. The [independent review](review/INDEPENDENT_REVIEW.md) and [machine-readable checks](review/checks.json) give the boundary cases. The [guide](README.md) covers the user-facing flow and the three offline commands.

Only source, synthetic fixtures and aggregate measurements are in this branch. The source GLB, texture, photographs, detailed masks, file paths, receipt identifiers and artist decisions stay local.
