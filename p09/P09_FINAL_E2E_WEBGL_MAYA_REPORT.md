# Current E2E result — FINAL R1

2026-11-05 +07. [R1 report and seven real job IDs](P09_FINAL_R1_EXIT_AND_E2E_REPORT.md) supersede the earlier NOT_RUN transfer state below. Actual GUI Maya34592 receives real headed Chrome155 captures. Advanced cube, corrected Basic cube and Advanced two-part/two-PNG are CLEAN_PASS/done/PARTIAL with native standardSurface+sRGB source PNG SHA,8v/12tri/1component/6UVshell/12hardedge cubes, zeroed transforms/pivots and retained existing scene. Exact GLB accessor-to-native Maya position/UV/normal corner checks pass. Direct GLTF/BIN/PNG and OBJ/MTL/PNG deliver in legacy mode; Basic before correction and missing-PNG negative cases safely HOLD, zero debris.

Browser DOM/screenshots and native Maya Qt Outliner capture PASS. Native viewport capture exists but shows the wrong-camera sentinel, so imported-asset appearance HOLD. One guarded owner-executed QA viewport probe pending; primary Maya not touched, no blind GUI input. Full result BLOCKED_WITH_EVIDENCE until that visual gate is completed. Real cold restart and auth/timer/port PASS. See [R1 evidence](P09_FINAL_R1_TEST_ARTIFACTS/README.md).

## Historical FINAL E2E report — 2026-11-04 observations retained

# FINAL · Chrome / WebGL / Maya · PARTIAL, E2E HOLD

2026-11-04, +07. Source `c6138fa717d7b41477c2b5ea8db34b85bbdeca31`, Draft PR #6. **No Chrome→Maya model Send was executed. There are no live model job IDs/receipts or final imported-asset screenshots to claim.**

| Actual runtime step | Status |
|---|---|
| Owner scene read-only inspection | PASS: PID88800, 0 meshes/references, only standard camera DAG; dirty unnamed scene preserved |
| Separate headed installed Chrome | PASS:155.0.8059.85, owned QA user-data directory |
| Real MV3 extension load | PASS:0.9.0, `phnlbpccdjaoiekeaideeabkmfjpmlmi` |
| Native bootstrap | PARTIAL: accepted in real extension; recorded result is paired/source=saved after initial popup bootstrap. No Chrome→receiver authenticated transfer proof |
| Owned local WebGL page | PASS: served at127.0.0.1, actual position/normal/UV buffers, PNG pixel sources and animation loop; fixture SHA recorded |
| Advanced early hook | PASS for ready state only; no capture issued |
| Real source Maya Bridge | PASS: PID78448, single loopback17556, six runtime module SHAs, Receiver/thread/socket, real timer dispatch and200/403/403 health |
| QA cold quit/restart | HOLD: window/listener closed; process remained alive without a window; restart not attempted |
| Advanced capture→Maya | NOT_RUN |
| Basic capture→Maya | NOT_RUN |
| Two independent draw objects / two readback PNGs | NOT_RUN |
| Direct GLTF/BIN/PNG; OBJ/MTL/PNG through popup | NOT_RUN |
| Visible browser HOLD/quarantine after real upload | NOT_RUN |
| Maya viewport / Outliner / shader screenshots | UNAVAILABLE: Windows capture timeout. No fabricated or headless screenshot substitute |

The separate profile used the installed Chrome binary through Playwright and the documented [Extensions.loadUnpacked](https://chromedevtools.github.io/devtools-protocol/tot/Extensions/) testing route. It did not use the owner's primary Chrome tabs, clone credentials, alter Chrome policies, or fake chrome.runtime APIs. Chrome-branded command-line extension loading has changed; see the [Chrome team's announcement](https://groups.google.com/a/chromium.org/g/chromium-extensions/c/1-g8EFx2BBY/m/my-groups). The scoped testing flag was used only for this disposable browser launch. The QA browser was closed through its own automation context at the stop gate.

The owner-assistance/profile-guard sequence and transient ordinary-profile PID113156 are recorded in [GUI observations](P09_FINAL_TEST_ARTIFACTS/gui-observations.json). The agent did not stop that ordinary receiver, import into it, or discard its uninspected scene. Its later exit is an external observation.

## What the real backend does prove

Blender5.2.3 LTS `e13b728c6880`, Maya2026.3 mayapy API20260300, FBX2020.3.9. Separate workspace profiles, factory/background converters and disabled autoexec; QA receivers use ephemeral ports. These are real DCC tests with synthetic fixture/writer inputs, **not actual GPU capture**.

- 15 Blender conversions; final Maya:10 clean deliveries +6 expected HOLD. Cube8vertices/12triangles/1geometric component/6UVshells/12hardedges. Touching parts remain two objects; two PNGs and per-face materials remain distinct. Offset geometry is bottom-centered, identity root TRS and zero rotate/scale pivots. Unicode/colliding labels, source camera removal and scene-owned cleanup are covered.
- Native standardSurface BaseColor/sRGB paths exist and PNG SHAs match. Original GLB/PNG bytes are unchanged; working GLB has its own SHA and is not promised to round-trip connected topology.
- 28 fault scenarios:11 CLEAN_ERROR,5 CLEAN_HOLD,12 CLEAN_ROLLBACK_HOLD, plus an explicit subsequent good job. HTTP/disk receipts agree; unknown/shared nodes are quarantined rather than deleted. Chrome formatter tests are real source code with mocked transport, not a browser delivery PASS.
- P09.4:8 real Blender→FBX→Maya cases,12 albedo links, exact old synthetic scene preservation. Actual Chrome format import remains unverified.

Evidence: [Maya Clean](P09_FINAL_TEST_ARTIFACTS/maya-clean.json), [rollback](P09_FINAL_TEST_ARTIFACTS/maya-rollback.json), [P09.4](P09_FINAL_TEST_ARTIFACTS/p094-maya.json), [startup](P09_FINAL_TEST_ARTIFACTS/live-startup.json), [health](P09_FINAL_TEST_ARTIFACTS/live-health.json), [pre-import camera delta](P09_FINAL_TEST_ARTIFACTS/preimport-camera-delta.json).

The early live QA baseline changed only the default `persp` local/world matrix before any import. This is not a scene-safety PASS and does not explain the historical owner-scene matrix change. A future live transfer needs two stable settled snapshots first. **FULL_PBR=PARTIAL; LIVE_CLEAN_ACCEPTANCE=HOLD; PRODUCT_RELEASE=HOLD.**
