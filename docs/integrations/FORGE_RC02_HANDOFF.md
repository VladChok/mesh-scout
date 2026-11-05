# Mesh Scout ↔ FORGE RC02 · Reuse Hand-off

# FORGE RC02 · Permanent Tool Record
**Decision:** RC02_ACCEPTED_WITH_LIMITS / READY_FOR_QA_INTEGRATION (2026-11-06).
**Not authorized:** merge, working-Maya installation, production release for arbitrary assets, unrestricted artistic repair.

## Canonical implementation and evidence
Maya Toolkit [integration candidate PR #23](https://github.com/VladChok/maya-toolkit/pull/23), exact SHA `97c1770a46f659db17b545872b1072d490d6a5e1`; [operator workflow PR #24](https://github.com/VladChok/maya-toolkit/pull/24). Mesh Scout [FORGE intake PR #18](https://github.com/VladChok/mesh-scout/pull/18) and [new browser route PR #22](https://github.com/VladChok/mesh-scout/pull/22). The P12 QA Chrome E2E used a copy of the **installed older extension**, not PR #22. Re-test PR #22 on its exact SHA before adoption.

FORGE reuses MAYA-024 mirrored texture transfer, MAYA-025 UV conflict inspection, MAYA-026 technical inspector, MAYA-027 contract/digest-governed planner, MAYA-028 reproducible visual capture; Mesh Scout authenticated receipt, Clean/PRESERVE import, original GLB/PNG SHA; portable Maya-scene delivery, independent readback, safe HOLD/rollback. Public CLI `python -m maya_toolkit.forge` and external artist launcher. Scope Windows/Maya 2026.3 isolated QA. Tested: ForgeBrackets approved pivot repair, Avocado PBR PRESERVE 682 triangles, SID Elbow 168 faces BaseColor, SID Head static 20,000-face two-material COLOR_0 diagnostic, TwoParts and LGS calibration. P12 184 Toolkit/release tests, 87 Mesh Scout tests, 19 safety checks; actual Chrome→QA receiver→FORGE→Maya verified on calibration. Diagnostic pass is not artist/rig acceptance.

## Development logic to preserve
1. Began with an actual painted Squid leg problem: mirror BaseColor → real conflicting UV texels → MAYA-024/025 and source-protection.
2. Generalized evidence-led fixes into MAYA-026/027, refused unsafe vertex weld, UV rewrite and stale plan approvals. Only registered tools on copies.
3. Added MAYA-028 six cameras × five passes plus UV; fixed nondeterministic temporary shading group membership instead of hiding pixel differences with thresholds.
4. Independent security audits found interrupted publication, swapped textures/packages, UNC/path traversal, PNG CRC/IEND, corrupt-FBX dry-run. Fail closed; verify hashes, final report, cleanup, exact digest and rollback.
5. Joined Mesh Scout through original GLB receipt and sealed native Maya scene after raw FBX lost materials/coordinate identity. Keep full source→shader→face/UV mapping.
6. Split CLEAN_STRICT (verified normalized shapes) and explicit PRESERVE (authored geometry/materials untouched). Duck authored normals + indexed PNG and Avocado UV/PBR were pivotal proofs. WaterBottle tangents remain HOLD.
7. Producer feedback: FORGE P07 diagnosed SID elbow export omission, SID P08 baked neutral material; P09 public FORGE confirmed. LGS source originally had no UV/texture; report upstream rather than fabricating art. SID head two-material COLOR_0 uses opt-in static diagnostic; Roblox R6 Studio test remains NOT_RUN.
8. RC01→RC02 artist launcher + external QA install; leave working Maya Mesh Scout Bridge intact.

**Stage gates:** SOURCE SHA → IMPORT/representation proof → INSPECT → VISUAL EVIDENCE → REGISTERED PLAN → EXACT OPERATOR APPROVAL → COPY-ONLY REPAIR → INDEPENDENT MAYA REOPEN → SEALED PORTABLE DELIVERY → ARTIST REVIEW. Each gate reports PASS/HOLD/NOT_RUN/NOT_VERIFIED separately. Do not turn a successful test or 31 screenshots into global production approval.

**Known limitations:** original Squid FBX materials, Duck UV repair, WaterBottle PBR/tangent, Roblox R6 fit, live rig/animation, generic FBX, visual-AI art decisions, arbitrary sites and working-Maya bridge cutover. Code remains in Draft PRs. Updated Mesh Scout PR #22 needs independent browser E2E.

**Reuse boundary:** Mesh Scout owns browser intake; FORGE owns inspection/authorized technical repair; LGS/SID own generation/material authoring; Roblox owns R6/Studio verification; Maya Asset Library can later index sealed outputs but has no proven integration. Do not recreate the engines in downstream repos.

**Role boundary:** owner decides meaning/release, FRIDAY strategic acceptance, ORCHESTRATOR manages implementation and independent QA. [Structura permanent tools](https://github.com/VladChok/structura/blob/main/docs/roles/PERMANENT-TOOLS.md) currently does not grant cross-project task tracking or merge rights.


## Local consumer rule
Use the authenticated selected-GLB/receipt, pin original bytes and texture identities. Browser metadata cannot authorize command execution. P12 was on the installed extension copy; PR #22 raw-preview/selection path must pass its own headed Chrome → exact selected GLB → QA receiver → FORGE images/scene → independent readback on actual SHA. CLEAN strict and explicit PRESERVE are separate. Preserve the existing installed bridge until owner grants cutover. `RAW_IMPORTED_WITH_WARNINGS` is not CLEAN PASS.
