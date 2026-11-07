# P05 · Analysis of a completed Mesh Scout → FORGE import

**P05_SOURCE_ACCEPT_WITH_LIMITS.** All 79 distinct Windows tests passed, including 44 written by the independent reviewer; the final review has no open source findings. The analyzer was run on the actual completed P04 job, with the saved operator and evidence SHA supplied independently. No integration was installed into the working Maya/Chrome/FORGE. The owner has not yet labelled the real model or approved retopology.

| Check | Observed result |
|---|---|
| Snapshot / source identity | PASS. The saved P04 evidence, receipt copy, original receiver receipt, GLB, inspection and diagnostic remained byte-identical, with unchanged last-write times, across the real run. The CLI verified the terminal job, source, receipt, report and material pins; asset acceptance remains NOT_VERIFIED. |
| Indexed structure | 1 primitive instance, 10,400 source vertices, 11,783 triangles, 236 indexed components and 876 sets of coincident positions with differing UV values. 0 excluded degenerate triangles on this input. A component or coincident group is not an anatomical or authored-part label. |
| Shape | 6,109 distinct positions on the valid surface. For the candidate plane **Z=0 in GLB coordinates**, 5,382 of 5,926 off-plane positions had a unique reciprocal opposite-side point within **1.291 mm** (90.82%). Center-slab points are excluded from the denominator. This is sampled positional support, not a continuous reflection or index mapping. |
| Indexed mirror | 1,396 directed local triangle matches on Z; 0 complete reciprocal region pairs on X, Y or Z. The plan cannot promote the sampled 90.82% to a mirror pair. All unmatched or ambiguous details remain protected from automatic changes. |
| Semantics / original topology | No supported anatomical name hints on the real asset. Face/hand/joint labels and intentional asymmetry require artist input. No inferred original quads, deformation result, created geometry or P06 action. The upstream UV-intersection resource limit remains unresolved. |
| Real offline browser | PASS in a new local Chrome context with network disabled. Real atlas showed all 11,783 triangles and 236 components. Edge and Z overlays, component selection and isolate were exercised: no page errors or external page requests. No decisions were generated for the owner model. |
| Artist workflow | Separate **owned synthetic** model in local Chrome: hit-test a triangle, isolate, toggle edges and axes, undo, reject a label, accept two labelled regions with loop constraints, accept a measured pair, download the decisions, validate against the original source and produce a plan. No model writes or execution authority. |

### What the independent suite checks

Malformed binary geometry, wrong roots/pins, stale jobs, duplicated JSON keys, nonfinite values, poisoned metadata/locators, transforms and component identity, mirrored coordinates versus mirrored triangles, misleading labels, near-coincident ambiguity, material interfaces, one-sided unique details, substituted reports/maps/artist atlas, cancelled jobs, competing writes and forbidden plan fields. The plan verifier reproduces the actual atlas as well as the numerical analysis. See the [review](review/INDEPENDENT_REVIEW.md), [Windows evidence](evidence/windows-qa.json), [module pins](manifest.json) and [user guide](README.md).

The saved GLB, path and job IDs, detailed reports, screenshots, original names, the model atlas and any artist decisions are kept locally. No real model or derived mesh data is in this PR. The decision to proceed to P06 is separate; the next useful input is an artist selection of the regions that must keep their shape or need directed loops.
