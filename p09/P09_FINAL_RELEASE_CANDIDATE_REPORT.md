# Current P09.7 result — WORKING_MAYA_ACCEPT_WITH_LIMITS

2026-11-05 +07. [Primary cutover/E2E report](P09_WORKING_MAYA_CUTOVER_AND_E2E_REPORT.md) is now authoritative for installed runtime. The actual personalized main Maya116340 has the reviewed six-module cohort in both roots and matching extension, with65prior plugins/profile/workspace preserved. Exactly18cold installed changes, new private backup and copy-only rollback rehearsals, normal old74268exit/restart, genuine one Chrome WebGL Ripper cube job931cad50-73ec-4573-add8-80d61daf76b8 CLEAN_PASS. Native8v/12tri/1component/6UVshells, standardSurface/sRGB/source PNG SHA, origin/pivots/TRS and old56terminal records PASS. Actual GUI native viewport/Outliner attached; diagnostic observer detached, Bridge keeps ticking.

PRODUCT RELEASE HOLD. Full PBR PARTIAL; primary Basic/two-part, installer dialog/live-quarantine NOT_RUN.16normal Maya shutdown preference rewrites are separately disclosed;579opaque scripts/prefs exactly unchanged during cold writes and thereafter through cleanup. userSetup/pair/native untouched. R1 was QA-only; P09.7 now proves actual primary adoption. No merge/release.

## Historical R1/FINAL reports follow

# Current result — FINAL R1 / READY_FOR_OWNER_REVIEW

2026-11-05 +07. [Authoritative R1 report](P09_FINAL_R1_EXIT_AND_E2E_REPORT.md). R1 cold restart, real headed Chrome Advanced/Basic/two-part/direct-format transfer, actual native Maya numeric QA and native GUI capture now PASS within documented limits. The owner executed the guarded probe once; changing only QA_CAPTURE_CAMERA1 produced a real orange/blue textured-import viewport capture. All106 other nodes unchanged; old baseline retains its explained camera-only mismatch, never silently replaced. Autosave disabled, QA workspace confirmed. No new Send/reload/restart needed to resolve the prior visual blocker.

Production source49230729b91027947137b1f5c85141d7b43d15fb; source Windows CI41878580206 SUCCESS and prior report-head37f04fa CI41882329957 SUCCESS. The new viewport-evidence head CI is linked in the latest PR handoff. Primary88800 untouched;45 installed paths/native pointer unchanged. R1 candidate6,972,416bytes, SHA0dbbffafc4d3d07ef5824bd0a260873af143645e7bf724b6ba3761a3c865d876.

**PRODUCT RELEASE HOLD.** Combined viewport contains overlapping accumulated test jobs; isolated per-job beauty equivalence NOT_RUN. Full PBR PARTIAL; live quarantine UI injection and installer-dialog QA NOT_RUN; backend/renderer/engine checks PASS within the report's limits. READY_FOR_OWNER_REVIEW is acceptance of the bounded R1 recovery/transfer continuation, not a public release or permission to merge. All historical observations below remain labeled historical.

## Historical FINAL report — 2026-11-04 observations retained

# Mesh Scout FINAL · BLOCKED_WITH_EVIDENCE

2026-11-04, +07. [FRIDAY task](https://github.com/VladChok/mesh-scout/pull/6#issuecomment-6634630842), existing Draft PR #6. Reviewed starting HEAD: `ede76dd735b3606a77c594ef08f0b93a370ac228`. Final production-source commit: **`c6138fa717d7b41477c2b5ea8db34b85bbdeca31`**. Subsequent commits change legacy test portability and evidence/reports only. **PRODUCT RELEASE HOLD. No merge or public release.**

The task advanced through backup, source fixes, real isolated DCC regressions, installer-engine installation/repair/rollback and a live QA Maya Bridge start. It did **not** reach Chrome→Maya model delivery. The controlled QA quit closed its window and listener but left Maya PID78448 alive without a window. No force-kill or second overlapping QA Maya was used to bypass that state. Cold restart and all transfer gates remain HOLD.

## Gate matrix

| Gate | Status | Evidence / limit |
|---|---|---|
| Current owner scene classified | PASS | Owner-executed read-only probe: PID88800, unnamed, dirty, 0 meshes/references; DAG contains only four standard cameras, no unknown/custom assets. Scene preserved, never reset or saved by agent. |
| Private backup and conditional restore rehearsal | PASS | 38 existing files, 7 explicit absences; both Maya roots, userSetup, extension, native binary/pointers/config. ACL-restricted backup remains local. Forty cohort paths round-tripped on copies; six absent helpers restored; one injected foreign edit preserved. |
| Coherent QA staging | PASS | Six modules + matching extension in a new isolated tree. No installed-file writes. Runtime module SHAs match staging. |
| Live source Bridge startup | PASS | Maya2026.3 PID78448; 127.0.0.1:17556 owned by that PID; Receiver/thread/socket/callback enabled; actual MTimerMessage ticks increased. |
| Live receiver authentication | PASS | QA token/exact extension Origin: 200; wrong token:403; website Origin:403. This is direct health QA, not a Chrome transfer. |
| Controlled cold restart | **HOLD** | Window closed/listener gone after QA quit, but PID78448 persisted with MainWindowHandle=0. Restart was withheld. Exact shutdown cause UNKNOWN. |
| Installed Chrome155 + real extension | PARTIAL | Headed isolated QA Chrome, stable ID, native bootstrap accepted, Advanced hook ready on owned localhost. No token values published. Actual receiver authentication from Chrome is unproven. |
| Advanced / Basic GPU → running Maya | **NOT_RUN / HOLD** | Zero Send clicks/jobs. Offline writer and mayapy receipts are not browser E2E evidence. |
| Two GPU objects / two GPU PNGs | NOT_RUN | Preserved by backend fixtures; no genuine browser capture in this task. |
| Direct GLTF/BIN/PNG and OBJ/MTL/PNG through Chrome | NOT_RUN | Real backend P09.4 regression PASS; live browser delivery not attempted. |
| Clean topology/UV/origin/pivot/Outliner/BaseColor | PASS — isolated backend only | 10 positive assets, 6 expected HOLD. Cube8v/12tris/1component/6UVshells/12hardedges; native standardSurface, sRGB, real PNG SHA. |
| Old synthetic scene safety / fault rollback | PASS — isolated backend only | Numeric UUID/matrix/UV/normal/material/file checks; 28 fault cases + explicit successful subsequent job. Live transfer preservation NOT_RUN. |
| Full PBR / vertex-color shader multiplication | PARTIAL | BaseColor only is verified. No universal original topology/rig/animation claim. |
| Windows setup engine / real Blender CLI | PASS — disposable profiles | Fresh local repository creation, install, repair, exact previous preferences/pair/startup/legacy script restoration and injected late failure rollback. Dummy HKCU only. Setup main/dialog UX NOT_RUN. |
| Regression | PASS | P09 Python56, Node23; independent legacy Python19/Node38; Go native3, setup6 unit groups plus opt-in real-engine integration group; Blender5.2.3 / Maya2026.3 mayapy. |
| Final Windows CI | Pending final exact-head verification | CI eventually exposed a legacy test comparing Windows8.3 and resolved long paths. The assertion now checks one delivered file with samefile, retaining duplicate-delivery checks. Final run/result is linked in PR handoff. |
| Unsigned candidate | PASS — build/inspection only | PE, embedded ZIP CRC and exact source payload checked. Candidate and source-matched extension attached to this PR; installation dialogs not exercised. |

## Changes and measured fix cycles

- `8a3e046`: interrupted setup could not restore writes before finishRollback. Reproduced FAIL, then persisted each expected write hash before replacement; removed delete-before-rename fallback. Finalization refuses to adopt later external edits. Two new regression tests cover disk-journal recovery and foreign-edit preservation. Existing userSetup hook-only behavior remains covered.
- The same commit repairs two independent older test harness defects: wrong extractor path and implicit Windows text decoding. Legacy suites now pass and run separately in Windows CI.
- `cf09eed`: trusted absolute `MESHSCOUT_MAYA_IMPORT_ROOT` isolates QA asset storage; default location unchanged. Separate process tests prove LOCALAPPDATA pairing and import-root isolation; relative override rejected before startup.
- `c6138fa`: real fresh-profile Blender CLI found only a read-only `system` repository; install-file to missing `user_default` failed. Setup now lists first, adds only the missing local target without clearing repositories, explicitly uses background/disable-autoexec, and journals bounded official-CLI writes. Real install→repair→restore and interrupted-stage restore pass. Valid preexisting Blender preferences are restored byte-for-byte.

One early Go setup suite hit a temporary directory cleanup error after its assertions; retained logs distinguish that harness/environment event from the later reproducible fresh-repository failure and final passing assertions. Power-loss/journal-corruption recovery and concurrent external Blender preference edits during the CLI operation are not proven.

## Runtime observations and stop decision

The first QA Maya PID97444 opened but its `-script` bootstrap produced no completion evidence. Windows screenshots timed out; UIA input returned `coordinate input geometry is unavailable`. A minimum owner-assisted bootstrap was attempted: a typo stopped at syntax, then a profile guard stopped before changes. The identifying probe showed PID113156, a separately opened **ordinary-profile** Maya, not the intended QA process. That process temporarily owned17556; no models were sent and no listener takeover occurred. Both additional processes subsequently disappeared without agent termination; the cause of those closures was not established.

One explained new QA launch used an instrumented `-command`/run_path bootstrap. PID78448 proved the isolated roots and successful source startup. Before any import, the standard QA `persp` matrices changed after the early startup baseline; no UUIDs or other nodes changed. This is retained as a **pre-import** observation, not attributed to Mesh Scout import and not used to explain historical P09.3.

A controlled quit was issued only to this agent-created QA scene (one synthetic sentinel, no references/named scene/jobs). Listener/window closed, but OS checks still found PID78448 alive without a window through23:22:35+07. No force termination, overlapping restart, or transfer followed. **The current hard blocker is the incomplete QA process exit and unavailable reliable Maya GUI capture/input.** The earlier non-QA port conflict is historical, not falsely reported as a currently occupied port. [Final OS/preservation checks](P09_FINAL_TEST_ARTIFACTS/os-runtime-final.json) show the original PID88800 still open, no17556 listener, zero installed path changes and the unchanged native pointer.

Initial GitHub API snapshots showed failed runs with queued jobs and no logs. Later [CI41867170403](https://github.com/VladChok/mesh-scout/actions/runs/41867170403) exposed the actual legacy failure: Windows TEMP used RUNNER~1 while discover() correctly resolved runneradmin; a string/Path equality assertion rejected the same file. The test now requires exactly one delivered file and samefile identity, then still asserts no subsequent duplicate. Production watcher code is unchanged. This corrects the initial incomplete CI observation; it is not attributed to billing or an infrastructure outage. Final exact-head CI is recorded in the handoff.

## Evidence and continuation conditions

[E2E report](P09_FINAL_E2E_WEBGL_MAYA_REPORT.md), [setup/rollback report](P09_FINAL_SETUP_ROLLBACK_REPORT.md), [Russian guide](P09_FINAL_USER_GUIDE_RU.md), [sanitized evidence](P09_FINAL_TEST_ARTIFACTS/README.md), [candidate hashes](P09_FINAL_TEST_ARTIFACTS/candidate-verification.json).

Resume only after the no-window QA process is safely resolved, with fresh PID/port ownership, a cold QA start/restart that completes normally, two stable pre-import numeric snapshots and a usable screenshot/input route (or the minimum owner click). Then run the genuine Advanced, Basic, two-part/two-PNG, direct-format and visible HOLD/quarantine tests. No additional product permission is invented here; these are unpassed technical/safety gates within the authorized QA scope. Source/installer QA success does not waive them. Historical autostart cause remains **UNKNOWN**; P09.5E had **zero** initializer calls.
