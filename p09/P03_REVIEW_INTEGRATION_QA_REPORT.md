# P03 full extension review/IDB/native integration QA

**PASS for source and isolated end-to-end scope. Installed P02 / primary Chrome / working Maya were not changed.**

The full source extension, production background controller, IndexedDB store and trusted `review.html` were exercised in headed Chrome 156 using disposable profiles and the authored two-part GPU fixture. Exactly one selected cube (index 1) was staged without downloads. A fresh trusted confirmation controlled each native import. Existing Preview and Bridge were reused.

## Final source cohort and declared instrumentation

Final Clean and simulated adverse-path runs use committed Git blob bytes from `29685b7af73a33ddbeaa4c34f9c2a807d1259c99`. Their per-file cohorts compare all 34 extension payload files: all 31 unchanged files are byte-identical to Git; three files have declared QA transformations. The final Raw run used the same product frontend from `f12efa761ac474d5c218da27ac3d55b89326865e` through its Windows checkout. All unchanged payload files match Git after LF normalization; raw-byte differences are documented rather than hidden. Its working-copy and tested-copy SHA values are recorded individually.

Only the disposable QA copies changed: manifest removes Native Messaging and restricts hosts to loopback, DirectBridge endpoints point to one ephemeral QA receiver, and background fetch is fenced to the fixture/receiver origins. The controller has a test-only logical clock offset to test a review lasting 121 seconds without consuming two minutes; production TTL values are unchanged. A test-only reference to the existing closed shadow root lets Playwright locate controls for real mouse input. Secrets and profile data are excluded from evidence. Pre-confirmation HTTP absence is measured by the simulated endpoint run; the browser harness does not observe request counters inside the separate native receiver. Native counter fields are null rather than inferred.

## Results

| Check | Result | Evidence |
|---|---|---|
| Popup → real GPU Preview → selected GLB → production IDB → trusted review | PASS | Final simulated and native reports, counts 1 / 12 / 1, SHA and names visible, zero downloads |
| Review beyond old 120 second transfer lifetime | PASS, logical clock | 121 second pre-stage review, no receiver HTTP activity until trusted confirmation |
| Actual MV3 worker stop/restart | PASS | CDP stops the service worker; ordinary trusted-page polling wakes it; staged IDB SHA/session survive without recapture |
| Wrong confirmation context / wrong SHA / Raw without acknowledgement | PASS | Rejected before upload |
| Clean HOLD → separate acknowledged Raw | PASS, simulated HTTP sink | Exactly two explicit operations, identical staged bytes and SHA, no fallback and no recapture |
| New Preview after successful completion | PASS | Confirmed-completion cleanup releases the document session; previously found lifecycle bug fixed |
| Staged cancel / source reload / oversize page chunk | PASS | Stored bytes cleared or session invalidated; zero new receiver jobs |
| Chrome → actual isolated Maya Clean | PASS | Typed `CLEAN_PASS`, genuine job ID, payload SHA and review provenance match, rollback `NOT_REQUIRED` |
| Chrome → actual isolated Maya Raw | PASS | Typed `RAW_IMPORTED_WITH_WARNINGS`, genuine job ID, payload SHA and provenance match, explicit acknowledgement |
| Source away / Back / Forward / Back | PASS | Final committed-payload Chrome run rejects stale confirmation after both returns; no new jobs or downloads |
| Focused Maya/Cancel keyboard Enter | PASS | Final committed-payload Chrome run verifies actual focused Maya Enter stages index 1 with SHA and zero downloads; focused Cancel Enter yields zero chunks, bytes, attempts and jobs |

Actual Maya checks use production Receiver bound to an ephemeral port and a headless Maya 2026.3 main-thread pump. They do not claim Maya GUI or MTimerMessage coverage. Backend-worker evidence separately checks resulting topology, UV, materials, PNG SHA, original transforms and sentinel preservation. The primary Bridge ports 17556/17553 were never targeted.

The first historical two-job native QA service stopped its listener immediately after Raw completed. Maya produced a genuine Raw DONE receipt, but Chrome correctly showed unconfirmed delivery because the final poll lost the endpoint. No automatic retry happened. A separately authorized fresh single-job service with 15-second terminal grace produced the final positive Raw UI result. A final fresh one-job Clean run established the exact committed-source cohort. See [historical boundary](evidence/p03-review-integration/historical-native-a-boundary.json).

## Final acceptance edges

A final simulated-endpoint headed Chrome run adds browser history and keyboard checks using exact committed Git payload bytes. All 34 payload SHA-256 values equal the final Clean Git cohort; only documentation/test HEAD moved. All 11 scenarios pass. The `focused-Maya-Enter` result is emitted only after positive IDB staging/SHA/selection assertions and zero-download checks. `focused-Cancel-Enter` verifies zero chunks and bytes after a real focused-control Enter. The history case performs away → Back → Forward → Back and submits the original trusted confirmation after both returns; both are rejected. Download remains an independent action covered in the existing viewer-only cohort; no download is triggered in this full-pipeline run.

## Evidence

- [Final acceptance-edge report](evidence/p03-review-integration/acceptance-edges/report.json), [exact Git cohort](evidence/p03-review-integration/acceptance-edges/git-byte-cohort.json), [cohort identity with final Clean](evidence/p03-review-integration/acceptance-edges/final-product-cohort-link.json).
- [Final Clean report](evidence/p03-review-integration/clean-native/report.json), [exact Git byte cohort](evidence/p03-review-integration/clean-native/git-byte-cohort.json).
- [Final Raw report](evidence/p03-review-integration/raw-native/report.json), [Git/working/tested byte comparison](evidence/p03-review-integration/raw-native/git-byte-cohort.json).
- [Simulated adverse-path report](evidence/p03-review-integration/simulated/report.json), [exact Git byte cohort](evidence/p03-review-integration/simulated/git-byte-cohort.json).
- Reproduction: `p09/tests/p03_review_integration_qa.py`; native mode requires a separately provisioned private ephemeral receiver control, with `--clean-only` or `--raw-only` to enforce one requested send.

![Actual native Clean result in trusted extension UI](evidence/p03-review-integration/clean-native/trusted-native-clean.png)

![Actual native Raw result in trusted extension UI](evidence/p03-review-integration/raw-native/trusted-native-raw.png)
