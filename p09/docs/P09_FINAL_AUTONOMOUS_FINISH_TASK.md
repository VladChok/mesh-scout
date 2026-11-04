# 🟣 FRIDAY → CODEX · MESH SCOUT · FINAL INTEGRATION / AUTONOMOUS QA

**Mode:** OWNED-QA EXECUTION / ITERATIVE FIX→TEST→REVIEW / STOP ON SAFETY CONFLICT
**Priority:** P0 to reach tested usable Windows release candidate
**Repository:** VladChok/mesh-scout
**Branch / PR:** codex/p09-windows-qa-20261103 / existing Draft PR #6
**Baseline verified before issuing:** 1a1c8d4e1aa7406315f0a85f3b3ea105b42a29b2 (RECHECK CURRENT HEAD BEFORE TOUCHING CODE)
**Source acceptance:** P09.6C 54/54 Python, 23/23 Node, 8/8 P09.4 real DCC, 10 successful clean imports, six expected safe HOLD, 28 fault cases; latest report-head CI was SUCCESS.
**Installed state:** older Maya Bridge and older Chrome extension; no real Clean Import deployed. P09.5E was HELD_BEFORE_START because Maya scene_modified=true, and start() call count remained zero. Last observed Maya PID 88800 / 17556 not listening are HISTORICAL, not current guarantees.
**Final deployment to production or merge:** NOT AUTHORIZED. Controlled QA and reversible development deployments are authorized under the detailed guardrails below.

## 0 · New owner authorization & scope

The owner explicitly said the **currently open Maya scene is empty and disposable, opened for testing**, and asked to hand Codex a larger, autonomous, iterative end-to-end finishing task rather than stopping after every tiny phase.

Within this scope Codex MAY:
- Work across the existing repository and the project's dedicated Codex/QA workspace; make bounded code fixes, test, commit, push to Draft PR #6 and run CI repeatedly.
- Run actual isolated Blender 5.2.3, Maya 2026.3 mayapy, locally served owned WebGL fixture pages, Chrome in an ISOLATED QA profile, and diagnostic scripts/GUI automation **in those dedicated QA instances only**.
- Inspect current Maya non-destructively and, once it is POSITIVELY identified as the disposable test scene described by the owner and contains NO user data/references, perform a **documented, reversible, single controlled scene transition/close without saving**. A dirty flag alone must not be forcibly cleared. If the scene is not verifiably disposable, preserve it or STOP.
- Back up the current installed Mesh Scout files and prepare/test a consistent cold cutover for owned QA, including six Python modules and the matching Chrome extension. A replacement must be cold, fully hashed, and rollback-capable. Do not install half a cohort.
- Repeat small, explained fix→test loops autonomously until hard acceptance gates pass or a real blocker is reached. No repeated requests for approval for each ordinary test inside this explicitly granted QA scope.

The authorization does NOT include: overwriting/deleting valuable Maya scene files, non-QA user preferences, modifying unrelated apps, rotating the user's real pairing key, uploading private models, capturing third-party websites without permission, bypassing Windows security protections, deleting unknown DAG/DG objects, force-killing Maya with unsaved work, running the OLD P09 uninstaller, or merging PR #6 into main/releasing publicly. If a needed operation crosses these boundaries, STOP at that exact gate and document the single approval needed.

**Interpretation of P09.5E:** The old manual-start experiment had ZERO start calls, so it is not a failed runtime init. Do not waste the remainder of the task replaying old snapshots; establish a fresh test baseline and proceed to testing current source as soon as safely possible. Keep historical autostart root cause UNKNOWN unless directly proven.

## 1 · Mandatory read-first material

Read (do not recreate) all:
- p09/P09.6C_CLEAN_HOLD_ROLLBACK_QA_REPORT.md
- p09/P09.6_CLEAN_MAYA_BACKEND_QA_REPORT.md
- p09/P09.6_UV_SEAM_TOPOLOGY_RESEARCH.md
- p09/docs/P09.6_CLEAN_MAYA_IMPORT_ACCEPTANCE.md
- p09/docs/P09.5_SAFE_DEPLOYMENT_PLAN.md (six-module cohort amendment is authoritative, supersedes old 3-file design)
- p09/P09.5E_ONE_START_REPORT.md and P09.5D_STARTUP_STATUS_REPORT.md
- p09/P09.4_MATERIAL_REMAP_QA_REPORT.md, P09.1_BRIDGE_RECOVERY_REPORT.md
- p09/payload/maya/{mesh_scout_maya.py,mesh_scout_receiver.py,maya_convert.py,mesh_scout_clean_topology.py,mesh_scout_clean_blender.py,mesh_scout_clean_maya.py}
- p09/payload/extension/ + current vendored WebGL Ripper + manifest/native bridge and tests
- Existing P09.6C sanitized evidence / source-cohort SHA; do not mistake source-only QA for Chrome/GPU E2E.

## 2 · Hard PASS goal (real end-to-end)

An owner clicking once in the reviewed installed/QA-profile Chrome extension on an OWNED local WebGL page should produce a usable static asset in **already running Maya 2026.3**:

- **Actual WebGL Ripper Advanced GPU capture**, and separately **Basic GPU**, through the real extension, not just offline writer arrays. Preserve genuine GLB capture provenance, job ID and receiver receipt.
- **Single connected geometric surface across UV seams**, with UV islands unsewn and hard normals preserved. Canonical cube must measure **8 verts, 12 triangles, 1 connected geometric component and 6 UV shells** inside FINAL Maya. Independent contacting source objects remain independent; never weld unrelated draw objects based on XYZ proximity alone. If ambiguous, explicit HOLD, not an unsafe guessed reconstruction.
- **Clean Outliner**: clear AssetName_GEO or AssetName_GRP with meaningful _GEO children, no abandoned FBX duplicates, cameras, orphaned shading/placement objects or accidental namespaces.
- **Pivot and origin**: Maya Y-up / cm, bbox minY=0, bbox centerXZ=0, root translate/rotate=(0,0,0), scale=(1,1,1), world rotate/scale pivots=(0,0,0). Preserve relative part layout.
- **Material**: correctly assigned native standardSurface + SG, valid original-source or GPU-reconstructed BaseColor PNG path, sRGB, file.outColor→standardSurface.baseColor, verified image SHA-256 and correct per-face/part assignments. Report FULL_PBR=PARTIAL if normal/ORM/roughness/AO etc. remain unsupported.
- **Safety**: pre-existing QA objects keep all UUIDs, parent, numerical local/world matrices, UV/face data, material/file/shader graph. No autosave or scene reset during transfer; no unrelated file/registry changes.
- **HOLD behavior**: no false success in Chrome. Clean failed attempts either perform proven UUID-owned rollback (zero job-owned debris) or visibly quarantine with CLEAN_ROLLBACK_HOLD, no blind scene-wide deletion. Original asset bytes always preserved.
- **Security/stability**: listener only at 127.0.0.1:17556 owned by expected Maya; exact Chrome extension origin and token authenticated; unauthorized website Origin rejected, no secrets in reports; MTimerMessage actually dispatches and receiver survives normal controlled startup/restart in a QA environment. Never infer timer dispatch from handle alone.
- **Install UX**: a clean Windows candidate is buildable and has a complete safe repair/rollback path. Test in a disposable QA user/profile if feasible; do not run the old installed P09 uninstaller on the primary host.

## 3 · Phase A · Safety snapshot / disposable scene determination

1. Fetch current PR head, verify it matches expected accepted source cohort; verify final Windows CI and pinned SHA for six Maya modules + matching extension. Working tree clean or explain changes.
2. Passive OS inventory: actual Maya PID+creation, port 17556, current loaded Bridge root and SHA, startup state/queued work, current Maya scene modified/named, scene content count (mesh, references, unknown user nodes). Never log scene paths or credentials.
3. Owner has designated the open scene disposable; still confirm this exact currently open scene is a throwaway QA scene, NOT a user project with valuable nodes or external references. If verified, mark QA_DISPOSABLE and record a read-only baseline. Do not use cmds.file(modified=False) to sneak past a guard. If the current scene may contain meaningful work, preserve it, STOP with SCENE_OWNERSHIP_HOLD.
4. Never fight a listener already owned by a different process; investigate port owner and STOP rather than kill/takeover.
5. Do not spend multiple cycles on the legacy 0-start incident. If the old Bridge can be started exactly once safely, collect outcome; if not, prioritize a controlled fresh-profile cold-start of accepted P09.6C source. Historical startup cause remains UNKNOWN unless evidence proves it.

## 4 · Phase B · Reversible coherent QA deployment

1. Prefer a fully isolated QA Maya profile and isolated Chrome profile with the same tested extension and pairing configuration, while ensuring the runtime genuinely supports that isolation. DO NOT assume MAYA_APP_DIR or a second Maya alone isolates the app's hardcoded 17556 or global %LOCALAPPDATA% pairing.
2. If a host-level cold cutover is required for the real-port E2E: first prepare a **private restricted-permissions backup bundle** of the currently installed Maya scripts in BOTH roots, the exact extension directory, userSetup.py and relevant baseline hashes/registry pointers. Pair tokens may be backed up securely on the owner's local machine if necessary but never committed, echoed or uploaded. Back up absent clean-helper files as "did not exist" to allow exact restore.
3. Compare every current file SHA with the snapshot before editing. Ensure Maya is closed *gracefully* after verifying the disposable scene and no pending jobs; verify all old receiver listeners closed and port 17556 free. Do not kill process to evade state.
4. Stage **six matching Maya scripts plus matching extension** from ONE pinned tested cohort; use per-file atomic replace with a journal and SHA checks. Do not mix new extension and old receiver. Do not edit userSetup.py, Chrome main profile or Native Messaging/Blender/pair globals unless the QA contract specifically proves it essential; if essential and not safely reversible, STOP.
5. Verify every staged SHA and module's actual runtime loaded path. Startup opens the single intended loopback listener; measure timer ticks/delivery, not merely a handle. If fault, rollback the staged cohort only when old and candidate SHA guard proves it safe; leave unknown external edits untouched. Do not use the old uninstaller.
6. Before live E2E, prove one controlled **cold restart** and reopen in the disposable QA profile with a stable receiver, no duplicate sockets/timers, correct authorized health; restart again only for a specific failure hypothesis, never indefinitely.

## 5 · Phase C · Real Chrome + WebGL Ripper smoke

Serve ONLY synthetic owned static pages/fixtures from 127.0.0.1 (existing P09.6 owned-webgl.html; cube, cylinder, touching objects, two-materials/two PNGs, offset object). Never capture unrelated third-party websites.

A. Chrome with review-matched extension loaded in isolated QA profile: capture an OWNED cube using Advanced WebGL Ripper. Verify user/agent-initiated capture is routed through extension → receiver → already-running QA Maya and that the job receipt & actual scene match.

B. Repeat the same owned cube through Basic GPU capture. Compare input capture GLB and final Maya topology: real capture/readback is required for this phase; offline writer fixtures alone do NOT count.

C. Capture an owned 2-part/2-material fixture and validate two SGs, per-part PNG SHAs, source object separation and no spurious welding.

D. Also smoke direct GLTF+BIN+PNG and OBJ+MTL+PNG downloads through Chrome → Maya to protect the historical P09.3 name/texture failure and regression. Choose explicit model in popup, not current WebGL scene, when appropriate.

For each case record: Chrome/extension version, source-page fixture SHA, exact job ID, receiver phase sequence, terminal receipt and result, original/working GLB SHA, final Maya mesh/component count, UV shell count/hard edges, root TRS/pivot/bbox, shader/file path/sRGB/SHA, source namespace/cleanup, old-scene numerical fingerprint, screenshot of viewport + Outliner/Hypershade when allowed. Screenshot is supplemental, numerical checks are authoritative.

**GUI automation:** Only in verified disposable QA app/profile. Do NOT take over the owner's unrelated Chrome tabs or default Maya project workspace. If automation cannot operate screen geometry (known coordinate input geometry unavailable), stop using that broken mechanism, try a documented supported automation route or ask the owner for the MINIMUM one-time manual click; keep all non-GUI verification automated. Do not claim real browser QA PASS from a pure HTTP upload harness or mayapy run.

## 6 · Phase D · Failure UX, setup, regression, packaging

1. Trigger one safe missing texture/HOLD case in owned fixtures: verify Chrome visibly reports "Clean Maya Import не выполнен"; does not append raw warnings; receipt clean_delivered=false; verified rollback leaves zero new nodes. Trigger a controlled quarantine in isolated QA and ensure manual review is displayed without silently deleting unknown data.
2. Re-run current P09.6C negative/fault QA (28), P09.6B (10 positives/six HOLDS), P09.4 (8), Python >=54, Node >=23, Go native/setup, secure transport and standalone Maya bridge lifecycle; check original P06/P07 tests independently, do not hide their known older regression gaps.
3. Test Windows setup/repair and conditional rollback IN DISPOSABLE QA profile only: install coherent Maya+extension cohort, preserve pair/native host and existing Blender when migrating. Confirm no credential leakage, no unintended 0.0.0.0 binding, stable Chrome ID, one clear "Send to Maya" flow. Do not execute prior vulnerable P09 uninstaller on the primary host.
4. Build self-contained unsigned Windows installer candidate and record PE hash, full embedded payload SHA and exact version. "Built" is not "installed/GUI verified". A public signed release is NOT required and must not be claimed.
5. Test clean setup from a fresh disposable profile and controlled repair from earlier QA snapshot, with rollback both on success and injected failure. Never modify unrelated HKCU software/Chrome policies.
6. Validate interface labels in Russian, minimal controls, clear optional vs recommended Clean default for Maya, progress and error states. Preserve legacy opt-out and do not silently break Blender.

## 7 · Iterative autonomous loop

Run this loop until every in-scope gate has PASS evidence or a **real safety/environment blocker**:
1. Record reproducible failing fixture/log and exact source SHA; identify failure stage, choose ONE bounded hypothesis.
2. Make smallest coherent patch in branch (not installed user's source). Unit tests → isolated DCC → live QA only if preceding gates PASS. Commit with focused message; record before/after hashes and avoid force push.
3. Re-run specific failing case, then full regression and Windows CI. If another regression, roll back or fix before proceeding. Record root cause in running report.
4. If the same failure repeats twice without a **new testable hypothesis**, STOP that avenue as BLOCKED, do not blindly re-run. Never bypass ownership guards, allowlist restrictions or screenshot evidence requirements to get green.
5. Continue to next gate automatically when previous gate PASS within approved QA scope. Avoid separate tiny handoffs after every step. No paid external provider calls, no unapproved purchases, no excessive stress load on user's PC.

**Done means:** Chrome→running Maya real owned-WebGL capture with correct welded UV seam geometry, zero origin/pivot, clean named scene + assigned BaseColor, safe rollback on failure, installer/repair confidence and reproducible CI. If anything cannot be proven, status must be PARTIAL/HOLD with exact blocker, not invented PASS. Leave all evidence reproducible.

## 8 · Final handoff / status taxonomy

Produce in the existing PR:
- p09/P09_FINAL_RELEASE_CANDIDATE_REPORT.md — clear gate matrix with exact PASS/PARTIAL/HOLD/NOT_RUN and evidence; iteration history, source SHA, actual runtime vs mock distinctions; list all remaining blockers.
- p09/P09_FINAL_E2E_WEBGL_MAYA_REPORT.md — actual Chrome/Advanced+Basic capture receipts + Maya scene snapshots/screenshots. If real capture cannot be run, this is explicitly NOT_RUN, not a simulated substitute.
- p09/P09_FINAL_SETUP_ROLLBACK_REPORT.md — backup/restore manifest (redacted), tested installer/repair/rollback and SHA.
- p09/P09_FINAL_USER_GUIDE_RU.md — short installation and one-click usage, Clean Import checkbox/default, troubleshooting and known PARTIAL PBR limitations.
- Pinned source/installer build artifacts and source-matched extension; exclude any credentials, user Maya scenes, unrestricted private paths and proprietary captures.
- Keep all source and generated evidence in existing Draft PR #6, update PR body, run final CI at final HEAD. No merge, no force push and no public release. Handoff a single final FRIDAY comment with READY_FOR_OWNER_REVIEW or BLOCKED_WITH_EVIDENCE.

**Owner's final signoff (merge/public release) is OUTSIDE this QA authorization.** Do not claim that P09.5E historical startup root cause was fixed if only the current clean QA cold-start passed; disclose remaining historical UNKNOWN.

## 9 · Strict STOP conditions (non-negotiable)

- Current Maya scene has meaningful user assets/references or cannot be positively classified as disposable.
- Port 17556 owner uncertain or a non-QA receiver/process is active.
- Inability to restore installed scripts/extension from verified backups, unknown file SHA or partially failed cutover.
- Data destruction risk, unknown DAG ownership, CLEAN_ROLLBACK_HOLD involving user-owned objects, or unauthorized registry/pairing changes.
- Unexpected persistence of private user data/tokens in logs/PR, or unsafe third-party capture.
- Broken GUI automation requiring unrestricted control of primary desktop.
- A final gate cannot be made to PASS safely; report BLOCKED and preserve all evidence instead of cycling forever.

**FRIDAY acceptance:** P09 source QA was previously accepted. This task is for real runtime integration and candidate finish; the owner allows maximal *controlled QA iteration*, not unlimited authority over personal Windows projects.