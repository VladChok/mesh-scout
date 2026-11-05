# 🟣 FRIDAY · P02 MULTI-AGENT DISPATCH · WEBGL RIPPER → CLEAN MAYA

**Issued:** 2026-11-05 · **Owner request:** run several agents concurrently, no artificial token-budget constraint, finish P02 rather than serial microtasks.
**Repository:** `VladChok/mesh-scout`
**Integration branch / Draft PR:** `codex/mesh-scout-ripper-first-p02` / [#10](https://github.com/VladChok/mesh-scout/pull/10)
**Frozen dispatch start SHA:** `06ea26b4fe78ebb3be846f390267589211e29e06` (recheck current HEAD before any integration).
**Installed baseline:** Accepted P09.7 personal Maya Clean Import in [PR #6](https://github.com/VladChok/mesh-scout/pull/6); installed P01 UI in [PR #7](https://github.com/VladChok/mesh-scout/pull/7). Both installed snapshots are protected; **no primary app changes, hot reload, installer, merge or release** in P02 source stage.

## A. Role and task board

| Role | GitHub issue | Parallel scope | File writes |
|---|---|---|---|
| 🔵 SEARCHER | [#11](https://github.com/VladChok/mesh-scout/issues/11) | Actual Ripper capture, missing UV/PNG, source server, failure evidence | **READ ONLY / TAKE=0** |
| 🟪 ARCHIVIST | [#12](https://github.com/VladChok/mesh-scout/issues/12) | Reuse topology, material, Bridge security, no duplicated code | **READ ONLY / TAKE=0** |
| 🟠 ARCHITECT | [#13](https://github.com/VladChok/mesh-scout/issues/13) | Capture source contract, UI state transitions and PASS/HOLD | **READ ONLY (design)** |
| 🟠 WORKER · UI | [#14](https://github.com/VladChok/mesh-scout/issues/14) | WebGL source dropdown and browser tests | `codex/p02-worker-ui` only |
| 🟠 WORKER · RIPPER | [#15](https://github.com/VladChok/mesh-scout/issues/15) | Owned real WebGL capture, GPU fixture/limited Ripper tests | `codex/p02-worker-ripper` only |
| 🟢 WORKER · MAYA QA | [#16](https://github.com/VladChok/mesh-scout/issues/16) | Blender→Maya isolated QA and receipt provenance | `codex/p02-worker-maya-qa` only |
| 🟡 REVIEWER | [#17](https://github.com/VladChok/mesh-scout/issues/17) | Independent code/QA/safety review after workers finish | READ ONLY |
| 🟣 FRIDAY (coordinator) | [Draft PR #10](https://github.com/VladChok/mesh-scout/pull/10) | Schedules, compares evidence, owns integration/CI decisions | PR #10 branch only |

### Immediately parallel
Spawn **SEARCHER, ARCHIVIST, ARCHITECT and UI WORKER simultaneously** if subagents are available. Add RIPPER WORKER and MAYA QA WORKER as runtime resources permit. All agents work on independent context; READ-ONLY agents return their reports to FRIDAY for publishing. No manual wait between independent source tasks.

The UI, RIPPER and MAYA QA branches have been **created from the same pinned parent**. Agents must use **separate git worktrees or separate executor workspaces**, never different agents editing one checkout concurrently. Do not allow workers to cherry-pick or merge themselves; FRIDAY reviews and integrates into PR #10.

### File ownership / collision prevention
- **UI Worker:** `p09/payload/extension/direct-popup.js`, `p09/tests/test_p01_popup_behavior.cjs`, `p09/tests/p01_popup_chrome_qa.py`, new UI tests only. Do not modify background/GPU/Maya.
- **Ripper Worker:** owned WebGL fixture, capture QA harness; `ripper-bridge.js`, `gpu-hook.js`, `background.js` only when a reproduced bug demands and only in their own branch. No direct-popup.js.
- **Maya QA Worker:** independent DCC test harness `p09/tests/p02_*_qa.py`, dedicated QA evidence/doc. No backend production patch without FRIDAY's distinct approval and reproduced failing asset.
- **Research/Audit/Architecture:** no repo changes, no install, no dedicated mutable branch. Report to coordinator only.

### Shared runtime resource gate
Chrome QA profiles may run separately if scoped; **real Maya GUI / `127.0.0.1:17556` is single-owner**. FRIDAY grants an exclusive runtime lease to one worker at a time, confirming PID+creation, profile, pending jobs and free/expected listener. MAYA QA Worker can prepare fixtures and run isolated mayapy in parallel without the shared port, but real Chrome→Maya GUI interaction must wait until the Ripper capture agent has finished and handed over captured GLB+PNG. No second active receiver, no force-ending Maya, no primary user scene modifications.

### Main implementation choices
- Already patched in PR #10: **current WebGL scene (Advanced Ripper) selected by default**, no automatic single-GLB selection; direct-file GLB/GLTF/OBJ only explicit. When user selected Basic engine, label shows Basic. This is already code, not just a design idea.
- Do **not** make all network files pass through Ripper; a file may never be rendered by WebGL. Do not silently substitute Basic/direct file when Advanced can't capture.
- Reuse *accepted* P09.6 Clean Maya: unique edge-aware geometry weld, UV islands preserved, hard normals, bottom-center pivot, clean names, standardSurface + sRGB PNG SHA. Do not rewrite the receiver or create a new converter.
- Source model can be unavailable after a fixture HTTP server stops; report `SOURCE_URL_UNAVAILABLE` rather than falsely attributing error to Maya.
- Test only owned localhost WebGL pages or explicitly permitted sources. Do not collect proprietary third-party assets, credentials or private page URLs.
- No requests for fresh per-step owner approval inside **isolated source QA**. Any production Maya/main Chrome install/reload or real owner scene modification is outside this scope and requires separate owner approval.

## B. Execution and completion gates

**WAVE 1: parallel research + source implementation** (SEARCHER / ARCHIVIST / ARCHITECT / UI WORKER / RIPPER WORKER prepare), then FRIDAY compares evidence. No GPU/Maya GUI collision.

**WAVE 2: owned real browser capture**: run active WebGL Ripper Advanced on a live owned textured UV cube; SHA raw GLB and PNG, inspect actual GPU buffers/accessors/UV/normals; also exercise explicit direct GLB and stale-server failure separately. Real images not fabricated; record capture status and actual-source provenance.

**WAVE 3: isolated DCC integration**: use *the actual captured Ripper GLB* through existing Blender/Maya Clean. Verify 8v/12tri/1 component/6 UV shells/12 hard edges, bottom minY=0, world center/pivots0, root TR0/S1; SHA-verified existing sRGB BaseColor PNG→standardSurface; no extraneous FBX nodes; old synthetic scene UUID/matrix/materials remain intact. If GUI evidence unavailable, mark only source+DCC PASS and label real browser→Maya as NOT_RUN.

**WAVE 4: REVIEWER + FRIDAY**: review three worker SHAs, original code/data provenance, CLI logs and security. Integrate non-conflicting changes into PR #10 using separate commits; run full P09 Node/Python, legacy tests, JS syntax/Go and Windows CI as available. If one hypothesis fails twice without new evidence, record HOLD rather than unlimited blind reruns.

**Final required report:** `p09/P09_RIPPER_FIRST_P02_QA_REPORT.md` with a green/yellow/red gate matrix, actual Chrome images and source/capture/test SHA, limitations and owner action if needed. Record `RIPPER_FIRST_P02_SOURCE_QA_PASS`, `PARTIAL` or `HOLD` honestly; **no installed primary P02 deployment** without separate owner approval.

## C. Codex execution instructions

Use the strongest **available** coding/reasoning model; set High/Extra High if available and useful. User permits larger compute budgets, but safety gates and shared-state serialization remain mandatory. **If your Codex session supports subagents**, create dedicated workers for the issues above and run independent tasks in parallel; if not supported, do not falsely claim they ran: run issues in independent Codex sessions/worktrees or execute source tasks serially with exact attribution. A GitHub issue alone does not auto-start Codex.

**FRIDAY is the sole authority to move outputs into the integration branch and to decide a future real primary Chrome/Maya deployment.** Do not merge PRs #6/#7/#10 or change the production system in this task.
