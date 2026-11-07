# Independent P06 source review

Verdict **P06_PROPOSE_AND_REVIEW_ACCEPT_WITH_LIMITS**. Nine runtime and preview dependency files matched release manifest SHA-256 `89c1f8692c499b06e373f0e4488b0508052a5fd55f1bd2e0e06d16615bf28fdd`. The P05 module matched `7ecae54ec85f816adbbfac08371afeb2574e7d96cf40bb7804286345340a9e95` before and after the run. No source findings remain open for this cohort.

The review covers the offline facial proposal sheet, transfer of explicit artist decisions to the pinned P05 reviewer, and the source-bound retopology proposal. The reviewer used independently constructed geometry, authored synthetic receipts, temporary files and an isolated browser. The reviewer made no product edits.

## Executed checks

**22 reviewer-authored test methods and 20 existing methods passed** on Windows, with zero failures, errors or skips. The existing suite included its optional browser test. The reviewer also ran a separately authored offline browser replay. [Execution receipt](checks.json) · [Independent controls](../tests/test_independent.py)

- Exercised all three CLI entries. The review produced a P05 semantic plan plus a receipt binding the exact sheet, seeds, choices and plan. The standard-library-only proposal process reproduced the P05 analysis, atlas, maps and plan. Rehashed fabricated approvals, changed inputs, a mismatched preview, incomplete multi-component choices and swapped source faces were refused. A disabled preview dependency returned a bounded HOLD and left no new sheet.
- Recomputed projected source triangle coverage independently at pixel centers. Two intersecting depth planes preserved distinct owners even though both source faces had primitive-local ordinal zero. Hidden, tied, clipped and too-small samples supplied no selection. A single excluded interior sample vetoed an otherwise eligible whole triangle. The synthetic page's individual mask pixels, triangle IDs, embedded PNG hashes and RGB overlay matched the independent projection.
- The separate Chromium 151.0.7922.34 replay switched all views without creating a decision. After explicit selections there was exactly one local JSON download containing two confirmed spans for one eye and one rejected mouth span. The neutral eye was absent. The page made zero external requests and generated no automatic download.
- A triangulated annulus with a separate center patch supplied eight distinct mask-boundary edges, two closed contours and an area of 12 m² on a 16 m² source. The inner and outer source edges were both preserved. The proposal required an artist guide, preserved the protected or unconfirmed faces, and recorded zero mesh edits.

## Findings addressed during review

1. Three nearly coincident projected surfaces yielded different face selections when input order changed. A nearest surface 0.75 × 10⁻¹⁰ m in front of the next layer is within the raster's ambiguity tolerance. The final raster tracks the two largest depths. All six input permutations remain ambiguous and an additional well-separated foreground layer wins.
2. P05 can read a primitive carrying `COLOR_0`. Omitting its multiplier from an eye or mouth preview would change the visible color. P06 now holds affected active primitives before rendering a misleading BaseColor image.
3. An independent race test replaced the artist's HTML sheet during the P05 plan reproduction, after the selected choices had already been checked. The original handoff still published a plan. P06 now stages the P05 plan and review receipt privately, rechecks the exact sheet, manifest, seeds, original evidence and decision bytes, then publishes the bundle. The regression verifies that no completed job remains after substitution.

## Scope

Each checked mask refers to complete in-frame source triangles with enough visible confirming pixels. A visible pixel owned by the triangle inside an explicit iris or mouth exclusion vetoes that triangle. Coverage is sampled from one orthographic view. An accepted triangle can extend into an occluded or subpixel portion of the source surface. Neutral and rejected choices create no affirmative area.

The UI records the user's explicit selections into a decision document. The proposal records measured source-mask contours, protected details and requested guides. New eyelid or lip edge flow, deformation and mesh quality require later work on an explicitly authorized copy. The private working asset and the owner's visual or anatomical judgment were outside the independent synthetic review. Parent-operated measurements of the working asset are separate evidence.
