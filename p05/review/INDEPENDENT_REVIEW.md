# Independent P05 source review

Verdict **P05_SOURCE_ACCEPT_WITH_LIMITS**. The reviewer verified all 13 runtime files against module manifest SHA-256 `7ecae54ec85f816adbbfac08371afeb2574e7d96cf40bb7804286345340a9e95`. No source findings remain open for that cohort.

The reviewer authored the independent tests and this report. The review uses owned synthetic geometry and disposable local jobs. The source contract is the [P04 architecture](https://github.com/VladChok/mesh-scout/blob/d12892ec197effd7b8ab6036813b319ea587c4cb/p04/FORGE_SEMANTIC_RETOPO_ARCHITECTURE.md) and the [owner's modular roadmap](https://github.com/VladChok/mesh-scout/issues/23#issuecomment-6706623268).

## Executed checks

Windows with Python 3.13.15 passed **44 reviewer-authored test methods** plus **35 existing methods independently rerun**, with zero failures, errors or skips. PowerShell 7.6.9 validated all four generated document types against the module's JSON Schema. It also rejected a plan claiming execution and a decision document with an added authority field. The machine receipt includes suite and schema digests. [Execution receipt](checks.json) · [Reviewer tests](../tests/test_independent.py)

- Reconstructed the GLB independently, verified world-space instance transforms and inverse-transpose normals, connected components, nonmanifold edge indices, UV splits, material discontinuities, exact triangle pairs and nonzero reflection RMS. An alternate diagonal yielded complete reciprocal position coverage and zero confirmable region pairs. Center-only samples established no bilateral pair.
- A translated bilateral body and an accessory millions of metres away recovered the secondary plane at X = 15 m. Six of nine off-plane positions matched. The three accessory positions remained unmatched and preserved. Above the position probe limit, all tested support counts were unknown.
- Exercised `analyze`, `analyze-forge-job` and `review-plan` through their CLI entries. Tested byte substitutions, a second sealed job with identical GLB bytes, a Windows junction, untrusted report URLs, operator pin mismatch, path traversal, protected output roots, output-only publication, concurrency, cancellation and timeout. Concurrent repeats produced distinct complete job directories with identical artifact bytes.
- Compared the rendered atlas's embedded triangle corners and face/region IDs to an independent numerical fixture. Verified the inline script digest against its Content Security Policy. The report, embedded viewer data and CLI output excluded the fixture's private label and scratch directory. Altered analysis, maps or review visuals cannot create a new plan by re-signing their local artifact manifest.
- Tested conflicting labels, local face scopes, intentional asymmetry, protected details and all eye, mouth, finger and joint loop constraints. Review plans bind the exact decision bytes and record zero geometry mutations.

## Findings resolved during implementation

1. A reviewer fixture confirmed that rejecting a misleading anatomical hypothesis and accepting a different label on the same face depended on the order of those decisions. The validator now checks conflicts by rejected label and positive assignments by surface. Both orders and actual contradictions have separate controls.
2. The initial plan verifier read the analysis and maps but did not open the atlas used to identify regions. The final verifier reconstructs the atlas from the bound source and checks the displayed bytes against the manifest and the reproduction. The independent controls replace the page, then replace both the page and its local manifest entry.
3. A rehashed synthetic receipt explicitly declaring Raw with only Clean terminal fields passed as Clean. The receipt's declared mode now participates in the terminal check. The test also verifies legacy Clean receipts that omit the mode. The allowlist on the terminal result blocks arbitrary receipt text from entering the shared snapshot projection.
4. The initial geometry output described materials per part without associating adjacent cross-primitive boundary edges. The implementation now records exact two-ended coincidence candidates, per-side material indices and observed UV/normal differences. The independent fixture preserves two separate indexed components at a material and UV discontinuity, and marks a three-way coincidence ambiguous.
5. A wholly degenerate surface offered no regions for the original atlas controls. The analyzer now holds before publication in this case. The atlas exposes region and symmetry rejection and checks picked triangle depth.

## Scope of review

The independent suite constructs glTF binary accessors and P04-shaped evidence locally. The detached entry requires trusted local operator and evidence pins. The observed output authenticates document bytes and source provenance within that trust boundary. Artist identity and anatomical truth require a separate human assessment.

Both symmetry methods test planes aligned to world X, Y or Z. The supplementary score measures distinct sampled positions. Continuous surface symmetry, arbitrarily rotated planes, UV overlap, deformation and original quad topology remain unverified. The optional browser click/download replay and private-model atlas are parent-operated evidence. The reviewer exercised its own synthetic artifacts and accessed no primary Maya or Chrome session, working asset or installed profile.
