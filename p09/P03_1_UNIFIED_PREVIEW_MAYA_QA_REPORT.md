# P03.1 · Unified Preview → Maya

**P03_1_SOURCE_QA_ACCEPT_WITH_LIMITS. PRIMARY_P03_1_DEPLOY=HOLD.**

Issue [#25](https://github.com/VladChok/mesh-scout/issues/25); new stacked Draft [PR #26](https://github.com/VladChok/mesh-scout/pull/26), based on accepted P03 [#22](https://github.com/VladChok/mesh-scout/pull/22) at `2a9ad9930f52f8d86c06df0b365f4b3d844d417c`. Product patch: `67da3fd87e1903c0b35457a0978b94ca756cecae`. Later commits change QA harnesses/evidence only. Final executable/harness CI cohort: `3354902326bae300afd19b54c22a26a8f9304ef6`.

## Cause and resulting behavior

Advanced «Предпросмотр GLB» previously requested legacy `RIPPER_TRIGGER preview`, which supplied no private `reviewRid`. The existing viewer correctly exposed Download only. The primary Maya/current-scene action already used `P03_REVIEW_START`.

Both Maya + Advanced Ripper + current-scene buttons now say **3D Preview → Maya** and call the same popup operation. One existing GPU capture opens the existing full viewer with **Отправить выбранное в Maya** and **Скачать GLB**. Selecting meshes stages their exact GLB in the existing document-bound P03 session. The existing trusted Review requires separate Clean or acknowledged Raw confirmation. No second capture or download is needed for Send.

P02 Quick Send, Basic, explicit Network-file import and non-Maya preview keep their existing routes. No vendor/viewer, Maya Python, Receiver, FORGE, manifest permissions, pairing or Native Messaging changes were made. Six extension files change; the optional DirectBridge callback merely persists the allocated receiver UUID before its first upload POST.

## REVIEW_BUSY contract

- Capturing/staged/held sessions expose **Вернуться к открытому Preview**. Resume checks the same session and browser-assigned source document; staged/held additionally checks the existing extension Review tab's exact URL/session. It retains bytes, SHA and attempted modes. It does not capture, import, cancel or create a session.
- Importing/cancelling/unconfirmed states remain HOLD. Lost worker ownership is displayed as unconfirmed, not successful cancellation. Receiver UUID is persisted before upload; a new Raw claim cannot inherit the preceding Clean job identity.
- Unknown phases remain retained even after TTL and navigation. They cannot be silently discarded or resumed. Multiple blocking rows also HOLD.
- Explicit cancellation remains in the existing trusted controls. No popup auto-cancel, IndexedDB clear, hidden retry, fake rollback or automatic Raw fallback was added.

Independent review found and resolved two P2 issues before QA: a misleading Clean-only HOLD hint and an old Clean job ID carried into a new Raw attempt. See [final independent review](evidence/p03-1-unified-preview/review/P031_FINAL_INDEPENDENT_REVIEW.md).

## Real isolated QA

Headed Chrome **156.0.8078.80**, NVIDIA **RTX 4070 Ti SUPER / D3D11**, Blender **5.2.3 LTS**, Maya API **20260300**. Fixtures are authored localhost controls. Browser profiles, receiver tokens, import roots and ports were disposable; primary ports 17556/17553 were never targeted. Native services exited normally.

| Check | Result | Evidence and precise scope |
|---|---|---|
| Advanced and primary aliases; same full viewer with both actions | PASS | Real UI clicks, one private capture/session, not a replacement viewer. [17-case browser report](evidence/p03-1-unified-preview/chrome-adverse/report.json) |
| One selected textured mesh out of two → trusted SHA → native Clean / Raw | PASS | Actual production HTTP Receiver, Blender and mayapy; separate explicit confirmations, zero Send downloads. [Browser](evidence/p03-1-unified-preview/chrome-native/report.json), [receipts](evidence/p03-1-unified-preview/native-cube-receipts.json) |
| Clean native result | PASS | 8 vertices / 12 triangles, connected closed cube, six UV shells, hard normals, standardSurface/BaseColor PNG, sRGB/SHA, normalized base/pivots/TRS, bounded job-owned cleanup |
| Raw native result | PASS WITH WARNINGS | 24 source vertices / 12 triangles; source geometry, corner UV/normals, placement and PNG SHA verified; no welding/normalization; never Clean PASS |
| Owned complex 13,728 triangles / 27,456 source vertices / two PNGs | PASS for expected HOLD + explicit Raw | Strict `TOPOLOGY_WELD_HOLD`, rollback PASS; separate acknowledged Raw imports the SAME session/SHA/bytes. [Browser](evidence/p03-1-unified-preview/chrome-complex/report.json), [real receipts](evidence/p03-1-unified-preview/native-complex-receipts.json) |
| Existing objects, scene save | PASS within native scope | Full synthetic sentinel snapshots preserved in both native cohorts; no scene saved. The complex service's aggregate status remains **HOLD**, correctly reflecting its expected first error receipt and second done receipt |
| Busy, prior HOLD, cancel during selection, expiry, navigation/history, stale Review tab, worker restart | PASS | Actual production controller/store in Chrome. Logical clocks exercise 121s/21min boundaries. Unknown/protected-state tests use explicit isolated IDB fault fixtures, not a real uncertain primary job |
| Viewer geometry / UV / normal / PNG-pixel oracle; separate Download | PASS | [Real GPU viewer report](evidence/p03-1-unified-preview/viewer-gpu-report.json); independent non-Maya legacy Preview Download also succeeds through the actual popup |
| P02 Quick Send / Basic / explicit file | PASS, browser UI with artifact-only receiver | Independent **8/8** actual popup/GPU cases. Receiver is deliberately simulated; this is not a native import claim. [Independent scope](evidence/p03-1-unified-preview/review/P031_INDEPENDENT_P02_CHROME_REGRESSION.json), [run](evidence/p03-1-unified-preview/p02-regression.json) |
| P09 / legacy regressions | PASS | **77 Node + 63 Python**, **38 legacy Node + 19 legacy Python**. Logs included. Existing backend P09.4/Clean/rollback qualification reused against byte-identical Python payload; [cohort](evidence/p03-1-unified-preview/reused-backend-regression-cohort.json) |
| Independent review | PASS WITH LIMITS | Read-only review, own controller/barrier probes, actual source-copy/receipt/SHA/privacy cross-check and independent P02 browser run |
| Windows CI | PASS | [Run 42101178100](https://github.com/VladChok/mesh-scout/actions/runs/42101178100), reviewed source/harness `3354902`; Python, JS/syntax, legacy, Go native/setup and unsigned candidate build all succeed. No installer was executed. [Recorded steps](evidence/p03-1-unified-preview/windows-ci.json) |
| Installed P03 preservation | PASS, read-only guard interval | All **34 files SHA/ACL unchanged**, zero installed writes/Reload/primary Maya actions. [Guard](evidence/p03-1-unified-preview/installed-preservation.json) |
| Primary deployment / primary P03.1 GUI import | HOLD, not performed | Owner approval required; no installed component was changed |

## Genuine receipt identities

| Case | Receiver job UUID | Exact selected GLB SHA-256 |
|---|---|---|
| Cube Clean | `5cbd211a-da39-4b7b-8b0e-c5068d91760a` | `6c3816ef65bd15c57dc2080aed13dc1815628d64a6f973bfa121be9082fdb588` |
| Cube Raw | `41c4e307-2ebe-4b51-aa08-958e5467114b` | `6b8a04e23e7b517d7b7431f1cd2e8cd143546680801cbc4567a70aa16e4a8ece` |
| Complex strict Clean HOLD | `e40844b0-3b98-439d-bb8b-75510d6fb704` | `3d5549f7060db38166c401e117acbb3f8247cb6431ee96d6ea7c6d12613186d9` |
| Complex explicit Raw | `269f2705-29f7-49ba-b6fc-4cae329bb196` | `3d5549f7060db38166c401e117acbb3f8247cb6431ee96d6ea7c6d12613186d9` |

The selected blue PNG is `77e8be07083adb42970ccae327a11d8a3abc88737da8f79fa6f1897962a4f5a8`; the complex control additionally retains `f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79`. Real receiver, original selected bytes and trusted Chrome result identities were compared independently.

## Source cohort, instrumentation and limitations

The exact [six-file deployment manifest](evidence/p03-1-unified-preview/deployment-cohort.json) records full candidate Git SHA-256, installed P03 SHA, base SHA and sizes. All product bytes are unchanged since `67da3fd`. Tests use committed Git blob bytes; each 34-file disposable cohort has 31 exact copies and only three declared changes: remove Native Messaging/restrict manifest hosts, redirect endpoints to one ephemeral receiver, add the owned-origin fetch fence/test clock in background. The closed-shadow test reference only permits targeting the existing viewer controls. No production TTL or safety limit is relaxed.

Native tests pump the isolated mayapy main thread. They do **not** establish interactive Maya GUI or MTimerMessage coverage. Popup screenshots show the actual extension `popup.html` UI opened in disposable Chrome; this is not a primary browser-toolbar adoption claim. Raw remains FBX/PBR PARTIAL with original available BaseColor. No universal arbitrary-site or complex-asset fidelity is claimed.

The first exploratory stress fixture had identical coincident vertex attributes, which the existing Advanced weld deduplicated before Clean; its CLEAN_PASS was not recorded as an ambiguity HOLD. Distinct UVs make the final owned ambiguity control preserve independent shells. Some exploratory QA profiles hit a long-path LevelDB storage failure before capture; a short fresh QA path passes with unchanged product bytes. Initial harness navigation and screenshot timing races were corrected. These intermediate runs remain private and are not substituted for final evidence. See [QA boundaries](evidence/p03-1-unified-preview/qa-boundaries.json).

Historical owner Clean receipt `66786171-2b16-4820-b98d-6273880b8484` and SHA `2652c3a93ba6933c5fffb411d1eb2fc34a402d1e9a173278b125e2ee1743a014` remain historical P03 evidence. **Primary owner GUI Raw is NOT_RUN.** No current primary scene was queried or modified during P03.1.

## Controlled deployment, next gate only

Prepared [small reversible deployment plan](docs/P03_1_CONTROLLED_PRIMARY_DEPLOYMENT_PLAN.md). Only six extension files are candidates: `popup.html`, `popup.js`, `direct-popup.js`, `review-controller.js`, `review-store.js`, `direct-bridge.js`. No Maya/Receiver/Native/pairing/manifest/vendor update is required. Backup, disable, write, Reload and primary smoke are **not executed** by this source task.

FRIDAY handoff: source and isolated QA accepted within these limits; **PRIMARY_P03_1_DEPLOY remains HOLD pending separate owner approval.** No merge, release or FORGE change.

![Advanced entry opens existing full viewer with Maya and Download](evidence/p03-1-unified-preview/screenshots/unified-viewer.png)

![Real native Clean terminal UI](evidence/p03-1-unified-preview/screenshots/native-clean.png)

![Owned complex strict HOLD before separate Raw](evidence/p03-1-unified-preview/screenshots/complex-clean-HOLD.png)
