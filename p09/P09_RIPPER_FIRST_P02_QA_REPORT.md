# P02 · Ripper-first capture → Clean Maya · final QA

**RIPPER_FIRST_P02_SOURCE_QA_PASS. RIPPER_FIRST_SOURCE_UI_QA_PASS.**

Date: 2026-11-05. Draft [PR #10](https://github.com/VladChok/mesh-scout/pull/10), branch `codex/mesh-scout-ripper-first-p02`. Final executable source pin: **`c918222343d44be03e2c769b8c227a753e334aea`**. Original P02 pin `06ea26b4fe78ebb3be846f390267589211e29e06`; dispatch `b6601ec028e41129d5fbf89d44597b29c80ab963`.

Fresh real Chrome GPU captures passed through the existing production Clean converter in isolated Blender 5.2.3 and Maya 2026.3 mayapy. Independent REVIEW passed after two cancellation races and a status privacy issue were reproduced and fixed. [Windows CI passed on the final executable source](https://github.com/VladChok/mesh-scout/actions/runs/42022896778). The evidence commit containing this report adds documentation/artifacts only.

**PRIMARY_WEBGL_E2E: NOT_RUN in P02. INSTALLED_P02_ADOPTION / PUBLIC_RELEASE: HOLD.** The browser transport saved actual captured bytes into an isolated artifact sink. Native DCC tests consumed those exact files separately. This is stage-by-stage source QA, not a new live Chrome → primary Maya delivery claim. Historical P09.7 delivery remains a separate result.

## Acceptance gates

| Gate | Status | Evidence |
|---|---|---|
| Default current WebGL scene with zero/one/multiple files; manual direct file retained through polling, disappeared file resets without sending | PASS | Final Chrome **63/63**, real native toolbar discovery/Find/Network, no popup errors. [UI receipt](P02_FINAL_QA_EVIDENCE/ui/receipt.json), [native DOM](P02_FINAL_QA_EVIDENCE/ui/native/dom.json) |
| Advanced default, explicit Basic retained, no silent capture/file fallback | PASS | **8/8** real acquisition scenarios; **6/6** real service-worker eviction/restoration cases. [GPU run](P02_FINAL_QA_EVIDENCE/gpu/run.json), [restore](P02_FINAL_QA_EVIDENCE/gpu/restore-live.json) |
| Actual GPU geometry, authored normals, UVs and patterned BaseColor | PASS | Bound buffer/shader/sampler data compared with every 36 indexed corners per part and all 16 RGBA pixels per texture. [Cube trace](P02_FINAL_QA_EVIDENCE/gpu/cube.json), [two-part trace](P02_FINAL_QA_EVIDENCE/gpu/two-parts.json) |
| Native topology, UV shells, hard normals, placement/pivots, material and texture identity | PASS | Two positive native cases: cube and independent two-part asset. [Maya measurements](P02_FINAL_QA_EVIDENCE/dcc/maya.json), [processes/input/output hashes](P02_FINAL_QA_EVIDENCE/dcc/run.json) |
| Missing source, UV or PNG | PASS | No-context → `CAPTURE_SOURCE_UNAVAILABLE`; stopped direct URL → `SOURCE_URL_UNAVAILABLE`, both at `source_acquisition` after healthy sink, zero uploads/fallback. Missing UV → `CLEAN_SOURCE_ATTRIBUTES_HOLD`; missing PNG → `MATERIAL_HOLD`; both rollback PASS and zero added nodes. |
| Cancellation and private-data status | PASS | Rejecting cancellation never becomes green “cancelled”; late old result cannot overwrite a newer job; producer remains aborted. Both upload/poll orderings tested. Non-Clean errors and asset warnings cannot display raw origins/paths. [Independent review](P02_FINAL_QA_EVIDENCE/reviewer/REVIEWER_P02_ACCEPTANCE.md) |
| Source regression and build | PASS | P09 Python **59/59**, legacy Python **19/19**, P09 Node **48/48**, legacy Node **38/38**, **19** JS syntax checks, Go native and setup tests; Windows CI succeeded. [Local summary/logs](P02_FINAL_QA_EVIDENCE/regression/local-summary.json) |
| Primary installation preservation | PASS within read-only evidence | All **28** installed P01 files matched the accepted recovery snapshot, including accessible security/metadata. No installed writes/reload or primary app actions. SACL equality is not asserted. |
| Primary GUI send / universal website capture / full PBR fidelity | NOT_RUN / HOLD / PARTIAL | No primary GUI receiver lease or port17556 request/bind. Only owned top-frame WebGL1 fixture and BaseColor were qualified. |

## Actual multi-agent execution

All seven roles were real independent runtime agents using `gpt-6-astra`, xhigh reasoning and no task token cap. Runtime capacity was four including coordinator: the three research roles ran first, three workers then ran in parallel, reviewer started after their artifacts arrived. No task remains waiting for a slot.

| Role / issue | Final state | Result / lineage |
|---|---|---|
| SEARCHER [#11](https://github.com/VladChok/mesh-scout/issues/11) | COMPLETED | [Failure/provenance map](P02_MULTIAGENT_EVIDENCE/SEARCHER_P02_RIPPER_FAILURE_MAP.md) |
| ARCHIVIST [#12](https://github.com/VladChok/mesh-scout/issues/12) | COMPLETED | [Reuse and security audit](P02_MULTIAGENT_EVIDENCE/ARCHIVIST_P02_REUSE_AUDIT.md) |
| ARCHITECT [#13](https://github.com/VladChok/mesh-scout/issues/13) | COMPLETED | [Source contract](P02_MULTIAGENT_EVIDENCE/ARCHITECT_P02_SOURCE_CONTRACT.md) |
| WORKER UI [#14](https://github.com/VladChok/mesh-scout/issues/14) | COMPLETED | Worker `4405af92…` → integrated `a7727e00…`; exact final candidate rerun [receipt](P02_FINAL_QA_EVIDENCE/ui/receipt.json) |
| WORKER RIPPER [#15](https://github.com/VladChok/mesh-scout/issues/15) | COMPLETED | `14b81678…` → `ae308cc3…`; engine fix `16e6ffd8…` → `507c6b09…`; harness `46f1c8c7…` → `a182ac43…` |
| WORKER MAYA QA [#16](https://github.com/VladChok/mesh-scout/issues/16) | COMPLETED | `22510aaa…` → `7c28e992…`; [worker native report](P09_RIPPER_FIRST_P02_MAYA_QA_REPORT.md). Coordinator reran all four final captures through actual DCC. |
| REVIEWER [#17](https://github.com/VladChok/mesh-scout/issues/17) | COMPLETED / PASS | Independently reran Node48+38, Chrome63, numeric source→Maya oracle, cancellation and 32MiB/spoofing boundaries. [Signed-off source pin and evidence](P02_FINAL_QA_EVIDENCE/reviewer/REVIEWER_P02_ACCEPTANCE.md) |

The managed worktree service did not provision usable worktrees: one request stalled/cancelled without an operation result and another aborted before dispatch. Workers therefore used **separate local Git clones**, as the dispatch's “separate executor workspaces” fallback permits. Research roles read pinned GitHub sources and had no write checkout. Reviewer used its own detached clone. File sets were disjoint; only the coordinator cherry-picked into PR10. Worker branches were published; no merge was performed.

## Implemented corrections

The initial P02 selection patch already removed sole-file auto-selection. Worker QA proved it in the actual popup. A reproduced restored-session bug remained: a snapshot with missing/invalid engine silently became Basic. `normalizeState` now defaults those snapshots to Ripper while preserving **explicit** Basic. Six actual MV3 restart/GET_STATE cases confirm it.

Coordinator commit `3bff9d82…` added bounded source-acquisition codes/stages to existing direct status; the baseline's generic Clean error obscured stopped source servers and absent WebGL. The final `c9182223…` correction addresses independent review findings: cancellation has one authoritative promise, holds ownership until acknowledgement and producer completion, keeps its original abort signal, and only confirms an explicit receiver `cancelled` receipt. Error display uses an allowlist for both Clean and non-Clean, and raw asset-supplied warnings are reduced to counts in the direct popup. No source URL/token is copied into those user-facing diagnostics.

These are narrow extension source changes in **`background.js`, `direct-bridge.js`, `direct-popup.js`** beyond the original P02 pin. They do not change fixed endpoints, authorization, origin/size checks, manifest, native pairing or vendored GPU capture. The six production Maya Python files have unchanged Git blobs; checkout LF/CRLF explains four byte-hash differences between worker clones and integration. Runtime byte hashes are recorded per run. **Future adoption must cover this reviewed source cohort; merely copying the former four P01 UI files would omit the engine/diagnostic fixes.** Installation needs a separate approved plan.

## Exact final capture → Maya evidence

Actual headed Chrome **156.0.8078.80**, NVIDIA RTX4070 Ti SUPER via ANGLE/D3D11; Blender **5.2.3 LTS**, build `e13b728c6880`; Maya API **20260300**, FBX **2020.3.9**. The browser's disposable copy restricts host access/removes Native Messaging and replaces DCC endpoints with a fenced in-memory sink. Its source and transformed-copy hashes are recorded; the sink validates uploaded offsets/SHA and returns an explicitly synthetic error, never a fake Maya success. [Source copy manifest](P02_FINAL_QA_EVIDENCE/gpu/candidate-source.json)

| Final captured GLB | SHA-256 | Actual native outcome |
|---|---|---|
| Cube, 2376 bytes | `c19183b8283ba275512dbcd43b40fcf5d23b4a3b7696ffe097052cb3625941a0` | CLEAN_PASS; 60 old nodes preserved, 7 expected new nodes |
| Two parts, 4308 bytes | `b279885925d150993c05890d347ed3ec064b7607749f431deb5f4d81165a1744` | CLEAN_PASS; 67 old nodes preserved, 15 expected new nodes |
| Missing UV | `91dc1baa4d691e45d8cbf7e8c599afbc76edae2953d15a509283ad8b20e28aca` | CLEAN_HOLD; rollback PASS, all82 old nodes, 0 new |
| Missing PNG | `0f7aae3d1667efad8c91a91b2f55835e71d741b8c05f47507c13243697bb1b15` | CLEAN_HOLD; rollback PASS, all82 old nodes, 0 new |

The two patterned PNG SHA-256 identities are `f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79` and `77e8be07083adb42970ccae327a11d8a3abc88737da8f79fa6f1897962a4f5a8`. These are encoded **GPU readback** images; the fixture directly supplied RGBA arrays, not a downloaded source PNG. Raw originals were never rewritten. Final Advanced raw GLBs differ from the first cohort only by `capturedAt`; both BIN chunks and all other JSON match, and Basic is byte-identical. [Comparison](P02_FINAL_QA_EVIDENCE/gpu/comparison.json)

Native measurements independently confirm each positive part has **8 vertices / 12 triangles / 1 closed geometric component / 6 UV shells / 12 hard edges**. All36 cube and72 two-part corners preserve winding, UVs and hard normals: maximum point error **0.00003258414cm**, UV error **0**, minimum normal dot **0.999999999999984**. Two pieces retain separate material/image identity. Bottom Y and base center X/Z are zero, both pivots zero, root world identity, TR0/S1. Clean names, standardSurface, sRGB, existing correct PNG bytes and expected node types were queried in Maya. No extra cameras, temporary FBX nodes or remaining job namespace. Each disk receipt matches the terminal in-memory job. [Native receipts and measurements](P02_FINAL_QA_EVIDENCE/dcc/maya.json)

Old synthetic UUID records compare transforms, mesh data, face materials, texture bytes, shading links, cameras and namespace. They match after each transaction. No user scenes were queried or changed. All four Blender processes and mayapy exited0. The older worker cohort also passed three offline P09.6 controls. The coordinator repeated the complete four-case native transaction on the **final raw SHA cohort**, and the reviewer independently reconstructed its numeric oracle.

## Real screenshots

Real Chrome renders, no compositing. Popup success/HOLD images are explicitly fixture receipt states; they do not show Maya delivery.

| Current scene stays default despite detected files | Actual owned rendered WebGL source |
|---|---|
| ![Final popup default](P02_FINAL_QA_EVIDENCE/ui/popup/17-multiple-default.png) | ![Actual GPU fixture](P02_FINAL_QA_EVIDENCE/gpu/cube-scene.png) |

[Native toolbar discovery](P02_FINAL_QA_EVIDENCE/ui/native/popup-surface-True.png) · [Advanced tools](P02_FINAL_QA_EVIDENCE/ui/popup/05-advanced-ripper.png) · [Basic](P02_FINAL_QA_EVIDENCE/ui/popup/20-basic-source.png) · [Source unavailable](P02_FINAL_QA_EVIDENCE/gpu/stopped-direct-popup.png) · [No context](P02_FINAL_QA_EVIDENCE/gpu/no-context-popup.png) · [Privacy status](P02_FINAL_QA_EVIDENCE/ui/privacy/maya-non-clean.png).

All final UI images are370px wide. One final Chrome document was616px at a600px viewport, so the footer needed16px native scrolling; Find/Send/status/Advanced remained visible. Independent reviewer had600px and also passed63/63. No CSS change was required.

## Regression exceptions and safety disposition

The first local Python59 run had one `WinError10054` in isolated lifecycle health on an ephemeral test port. Focused12 and full59 rechecks passed without source changes; the original failure log is retained. Initial Go setup tests were denied access to their **synthetic** HKCU QA key inside the sandbox. The same existing suite passed with scoped sandbox permission, temporary roots and the dummy key. This did not run the installer main/UI or an installed uninstaller. Windows CI independently passed Python, Node, native/setup and an unsigned build. [Logs and summary](P02_FINAL_QA_EVIDENCE/regression/)

CI built, but did not install, the unsigned Windows candidate: **5535744 bytes**, SHA-256 `af416d39a2a6adcb133d337e996bc4bfe2d299d6dd7c57160fac535f93bd8344`. This identifies that CI build, not a published release. [CI step results](P02_FINAL_QA_EVIDENCE/regression/windows-ci.json)

No primary Maya/Chrome automation, main-profile storage mutation, installed file/ACL change, primary Bridge start/stop/reload, installer execution, merge or release occurred. The only fixture server was gracefully stopped after all consumers finished; its process exited0 and its own port closed. [Shutdown receipt](P02_FINAL_QA_EVIDENCE/gpu/shutdown.json). Saved localhost pages are evidence, not currently live owner-test links.

Limitations: current capture dispatch targets frame0; iframe/worker/WebGPU and arbitrary shaders/sites remain unqualified. Page-world event data is observable/spoofable during an armed capture; stream routing/size/SHA checks are not cryptographic origin proof. Tests use owned buffers/shaders and byte/pixel oracles. Only static BaseColor material fidelity was qualified; full PBR/FBX remains PARTIAL. No new primary Send or adoption is needed to finish this source gate; any installed P02 test requires separate owner approval.

## FRIDAY handoff

**READY_FOR_SOURCE_REVIEW — RIPPER_FIRST_P02_SOURCE_QA_PASS.** All seven roles completed, no remaining source blocker, candidate CI passed. Reports, code, tests, raw captures, measured native receipts, real screenshots and independent review are in this Draft PR. [Final evidence SHA manifest](P02_FINAL_QA_EVIDENCE/SHA256.json). Primary deployment and public release remain HOLD; FRIDAY owns the next adoption decision. Do not merge automatically.
