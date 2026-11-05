# P03 · selected Ripper Preview → Maya

**P03_SOURCE_QA_ACCEPT_WITH_LIMITS. PRODUCT DEPLOYMENT / PUBLIC RELEASE HOLD.**

Issue [#21](https://github.com/VladChok/mesh-scout/issues/21), new Draft [PR #22](https://github.com/VladChok/mesh-scout/pull/22). Accepted P02 base `3a1eb4b7e4303893a112c68ad8771041072507a5`; independently reviewed and native-tested product commit `29685b7af73a33ddbeaa4c34f9c2a807d1259c99`. Subsequent commits add QA harnesses/evidence/reports and remove one trailing blank line from viewer.js and two harness files. Executable content of all40 product files is unchanged; that final raw-byte delta is explicitly reviewed below. [Tested Git/Windows SHA cohort](evidence/p03-orchestration/cohort-and-checks.json).

## Delivered behavior

Maya/current Ripper scene now defaults to **Предпросмотр → Maya**. The existing MIT WebGL Ripper1.3.2 viewer captures once; its All/None/Invert/individual selection chooses the exact exported GLB. **Отправить выбранное в Maya** stages that GLB without download or recapture. Separate Download GLB and Cancel remain. An extension-origin page displays mesh/triangle/texture counts, names and SHA, then requires an explicit **Clean** or separately acknowledged **Raw** confirmation. P02 quick send, Basic and manually selected Network GLB/GLTF/OBJ paths remain available.

MAIN page events cannot authorize DCC I/O. An extension-started private session binds Chrome tab/frame/document, sequential bounded chunks and immutable SHA in extension-origin IndexedDB. No DCC session is held while the user reviews. Navigation, stale/replayed chunks, wrong SHA/context and concurrent confirmation are rejected. Terminal receipt identity must match the actual receiver UUID, uploaded SHA and private review session. Unknown delivery/cancellation survives service-worker restart and TTL and blocks retries; it is never reported as successful cancellation.

Clean keeps strict topology/UV/material/scene checks and intentional `TOPOLOGY_WELD_HOLD`. Raw is explicit `maya_mode:raw_preserve`, requires advertised receiver capabilities, validates static input, preserves source GLB/SHA/parts/placement/UV/normals/available BaseColor and verifies the actual Maya result. Raw does no seam welding, normalization, UV fabrication or broad cleanup; its positive status is **RAW_IMPORTED_WITH_WARNINGS**, never Clean PASS. Older installed receivers HOLD before upload.

## Actual execution and proof

Real headed Chrome **156.0.8078.80**, NVIDIA RTX4070Ti SUPER GPU; Blender **5.2.3 LTS e13b728c6880**; Maya API **20260300** / FBX **2020.3.9**. All models are authored localhost/synthetic fixtures. No third-party model was captured.

| Gate | Result | Evidence / scope |
| --- | --- | --- |
| Existing Preview selection, None/Invert, separate download/cancel | PASS | Actual GPU geometry/corner UV/normal/PNG-pixel oracle; one chosen mesh of two, zero downloads on Send. [Viewer evidence](P03_VIEWER_SOURCE_QA_REPORT.md) |
| Full popup → Preview → IDB → trusted confirmation | PASS | Real production source service worker; genuine MV3 stop/recovery without recapture. [Integration report](P03_REVIEW_INTEGRATION_QA_REPORT.md) |
| Focused Maya/Cancel Enter; reload and back/forward | PASS | Actual final committed-byte Chrome cohort: Maya Enter stages selected index1 without download; Cancel Enter leaves zero chunks/bytes/jobs; away→Back→Forward→Back cannot revive the old session. [11-case acceptance edges](evidence/p03-review-integration/acceptance-edges/report.json) |
| Final Chrome → production Receiver → Blender → Maya Clean | PASS | One selected cube:8v/12tri,1 connected component,0 boundary/nonmanifold edges,6 UV shells,12 hard edges, standardSurface/BaseColor PNG SHA, sRGB, bottom/pivot/world zero and identity TRS; old synthetic graph preserved |
| Final Chrome → production Receiver → Blender → Maya Raw | PASS WITH WARNINGS | One selected second part:24 original vertices/12tri; world corner positions/UV/normals/winding/material assignment and PNG SHA preserved; old synthetic graph preserved |
| Complex ambiguity control | PASS | Owned13,728tri/27,456v, two PNG/materials, coincident independent shells: strict Clean HOLD; separate Raw verified. This is a synthetic stress control, not proof for every complex model |
| Missing data / failure handling | PASS | Raw missing UV/normals/PNG is explicitly warned; mixed attribute availability, tampered PNG SHA and winding mismatch HOLD; bounded rollback verified. Strict Clean remains strict |
| Sender/SHA/replay/concurrency/cancel/restart/size/lifetime | PASS within stated methods | Node adversarial tests, actual browser/IDB adverse paths, native rollback cases. Long review uses a121s logical-clock control, not a20min wall-clock soak. Aggregate32MiB cap is source/unit-verified; actual page test rejects an oversized chunk |
| P09.4 / Clean / rollback / P02 regressions | PASS | Native material remap,16 Clean cases,28 rollback faults; actual headed P02 Advanced/Basic cohort; unit/legacy suites |
| Independent source/security review | PASS WITH LIMITS | [Read-only review](evidence/p03-orchestration/P03_INDEPENDENT_REVIEW_FINAL.md);21 P03 Node +4 Python checks independently rerun, source/receipt SHA cohorts independently compared |
| Windows CI on reviewed product commit | PASS | [Run42051996796](https://github.com/VladChok/mesh-scout/actions/runs/42051996796), all steps successful, including standard Go setup tests in the disposable Windows runner; real-Blender installer integration is opt-in and skipped |
| Installed P02 preservation | PASS | Read-only28-file SHA/ACL/metadata guard before and after;25 protected file snapshots unchanged. [Final guard](evidence/p03-orchestration/installed-p02-final.txt) |
| Primary Maya GUI / MTimerMessage / P03 installation | HOLD — out of scope | No primary Chrome/Maya/Bridge replacement, Reload, Send, start/restart or GUI automation occurred |
| FORGE | HOLD — next gate | [Minimal P04 contract only](docs/P03_REVIEW_TRUST_AND_P04_FORGE_CONTRACT.md); no maya-toolkit edit or FORGE invocation |

Final native receiver identities, cross-checked with trusted Chrome results and preserved source artifacts:

| Mode | Genuine job UUID | Original selected GLB SHA-256 |
| --- | --- | --- |
| Clean | `35c50eeb-df23-4575-bef0-f9df19f89ebf` | `9c9d467e93b3b000ebd539f40f01a643827c7ba1cf157840f275d25574f2c218` |
| Raw | `73765080-c1b1-4e24-aa0b-4ad170cc882e` | `d4b860d72b5f6c15ce517d7385cd5b22bd2b8401b54b6fa58478c268887442bc` |

Detailed real receipts: [final Clean](P03_NATIVE_QA_EVIDENCE/native-http-final-clean.json), [final Raw](P03_NATIVE_QA_EVIDENCE/native-http-fresh-raw.json), [native source QA](P03_NATIVE_QA_EVIDENCE/README.md). Both receivers used ephemeral QA ports with manually pumped mayapy main-thread handlers, isolated profiles/roots/tokens and old sentinel objects. They exited normally and saved no scene. This proves the native source path; it does **not** prove GUI Maya or MTimerMessage firing.

Browser QA changed exactly three files in disposable copies: manifest restriction/removal of Native Messaging, ephemeral endpoint redirect and background-owned-origin network fence/test clock. Final Clean uses committed Git blob bytes, with31 unmodified extension files byte-identical to the tested Git commit. Raw's Windows checkout SHA and explicit CRLF/LF comparison are retained. After QA, one EOF blank line was removed from viewer.js; its final raw SHA therefore differs while its executable content remains identical. [Independent final-format addendum](evidence/p03-orchestration/P03_INDEPENDENT_REVIEW_FORMAT_ADDENDUM.md) records that delta; all other product Git blobs remain unchanged. These are isolated-source tests, never primary E2E claims. Simulated HTTP-sink receipts used for adverse cases are labelled separately; their measured pre-confirm zero-HTTP counts are not invented native-server measurements.

## Fixes and limits

Independent review and real QA exposed and resolved mutable capture-route overwrite, uncertain/stale cancellation and TTL races, mixed-normal verification, focused Enter incorrectly downloading, stage/document lifetime mismatch and completed-session identity blocking a new Preview. Tests retain these cases.

The first two-job QA service shut its listener before Chrome's final Raw poll: Maya had a real DONE receipt, Chrome correctly showed unconfirmed. The report preserves that result. After a QA-harness-only15s terminal grace, a **new isolated one-job** Raw test confirmed its typed browser receipt, then a final committed-cohort Clean test passed. No unknown job was retried and no automatic fallback occurred. [Historical boundary](evidence/p03-review-integration/historical-native-a-boundary.json).

Local checks: **63 P09 Python,70 P09 Node,19 legacy Python,38 legacy Node PASS**, all extension JS syntax and diff whitespace PASS; Go native PASS. Local setup tests:5 PASS, real-Blender installer integration opt-in SKIP, real-HKCU test excluded after sandbox AccessDenied. Standard setup tests including the dummy-HKCU test then passed in Windows CI; the opt-in installer integration remains SKIP there too. An unsigned build was made only in a disposable source copy (`GOFLAGS=-buildvcs=false`); its executable was never run or published. Logs are under [orchestration evidence](evidence/p03-orchestration/).

Limits:32MiB GLB,128 selected rows,2m declared triangles,150 declared textures and bounded provenance; supported static triangle geometry only. Raw retains FBX/PBR PARTIAL, original placement and namespace names; it does not promise Clean pivots/names/standardSurface. Quantized geometric proof may conservatively HOLD very large-scale input (the preliminary75m stress variant held and rolled back). Main-world metadata remains untrusted. Unknown outcomes require separate local reconciliation; closing the review cannot clear that protection.

Four real subagents were used: bounded reuse/security audit, viewer/Chrome worker, Maya/native-QA worker, independent reviewer. Workers used separate contexts/checkouts and new P03 branches with disjoint file ownership; integration used the new managed P03 worktree. Peak active team size was4 including ORCHESTRATOR. All results are integrated; no agent task is left waiting for resources.

## Owner boundary

The installed P02 remains functional and unchanged. User scripts, userSetup.py, pairing, Native Messaging, primary scenes/settings and other extensions were outside write scope. No merge, public release or installed P03 cutover occurred. FRIDAY/owner review and separate deployment approval are required before product adoption; FORGE remains P04.

![Real isolated trusted UI — native Clean](evidence/p03-review-integration/clean-native/trusted-native-clean.png)

![Real isolated trusted UI — native Raw](evidence/p03-review-integration/raw-native/trusted-native-raw.png)
