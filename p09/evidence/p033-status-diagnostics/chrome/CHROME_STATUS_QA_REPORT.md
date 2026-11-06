# P03.3 status diagnostics — isolated Chrome QA

**ISOLATED_STATUS_CHROME_PASS_WITH_LIMITS.** Five cases passed in actual isolated Chrome `156.0.8078.80`, using fresh profiles and the exact frozen candidate cohort `7608c823645b354262a716da094eded852056f6e85c78d98c996b8f3b8ac122e`. The successful process exited zero.

The real extension `recovery.html` sent its normal STATUS message. The existing core `ownerAuthority` and Chrome `runtime.getContexts` were executed without replacement. A second read-only message from the same real extension page captured the returned diagnostic tuple. These requests did not invoke the recovery button, confirmation or retirement operation.

| Case | Actual status tuple | Button | Result |
|---|---|---|---|
| Valid retained synthetic target | ready / READY / READY | Enabled | PASS |
| Target has no bytes property | hold / TARGET / TARGET_PAYLOAD_ABSENT | Disabled, specific HOLD text | PASS |
| Payload digest mismatch | hold / TARGET / TARGET_PAYLOAD_SHA | Disabled, specific HOLD text | PASS |
| In-memory capture state busy | hold / LOCAL_IDLE / LOCAL_BUSY | Disabled, specific HOLD text | PASS |
| Unsupported existing grant | hold / GRANT / EXISTING_GRANT_HELD | Disabled, specific HOLD text | PASS |

Each case recorded one real top-level extension owner context and two genuine STATUS messages with matching extension ID, recovery page URL and a real document ID. No STATUS or owner-authority response was stubbed. Before/after hashes matched for the entire Review database, selected row, local/session settings and actual runtime owner/status function text. Object-store mutation counters, external fetch attempts and idle-witness attempts all remained zero. No RETIRE, archive or model Send message was emitted.

The existing `store.snapshot()` opens a readwrite transaction but performs no record mutations. These tests establish zero changes in the measured state; they do not relabel that implementation as the strict G0 readonly-IDB exporter.

Only the pre-existing exact synthetic prepared-history verifier seam was reused. The old graph, target bytes, malformed grant and capture-busy state were created in disposable test state. The active old-machine signature was constructed with the published synthetic QA key; there was no owner history, owner pairing key or live Receiver. The real current policy, target validation, cohort verification and page authority ran around that seam. Missing/unsupported transport response cases belong to the separately reported page-unit tests and are not claimed as real Chrome backend responses here.

The package had no Native Messaging permission and no host permissions. External extension fetches were denied; Chrome used a dead explicit proxy with loopback bypass disabled. This task made no calls to primary Chrome, primary IndexedDB, Maya, Receiver, port 17556 or FORGE. Test files and profiles were owned workspace copies. The installed extension and all candidate product source bytes remained unchanged throughout QA.

The first isolated attempt stopped with a harness TimeoutError: it waited only for nonempty result text, but the READY contract deliberately uses an empty label and enables the button. The initial harness and failed result are retained. A reviewed, parent-authorized follow-up changed only that wait predicate to “button enabled OR result text present,” captured the partial case before waiting, and used a new output/profile root. All five final tuple, safety and unchanged-state assertions remained intact. The original failure is not classified as a product failure and is not hidden.

Evidence:

- `matrix-v2/status-chrome-results.json`: complete measured before/after states and tuples; SHA-256 `b8215cbadf9ddfbf73379259cc76852fe9d8982272880ce57ee0b63edcfaa273`.
- Five actual screenshots: `ready.png`, `missing_bytes.png`, `bad_payload_sha.png`, `local_busy.png`, `unsupported_grant.png` under `matrix-v2/`.
- Final harness SHA-256 `a6e93be3bf110f6d604819cb39b7e7abb127d3f59a7b784c71bebbf22e11de8c`; setup seam SHA-256 `1479f5cd39959b8ec742a164f383f8d9b55bd9b66e0b5f1c8afb88bb68958908`.
- Initial harness retained as `run_status_chrome_first_attempt.py`, SHA-256 `6d9c0eba187614252955653e1bab193e7283d9a2b327e728c5eea69bad7666b6`; initial HOLD result SHA-256 `34a124101440481ed844b870faa1857cd1942ee28cfa0a3fc297df0d8a2d4d9b`.

The candidate changes exactly `review-retirement.js` (`d2ef2e28a1a337cceeb7cad650e332a513ea70f949b895f08ebe7c9d53e54f6a`), `recovery-ui.js` (`638dd87b02f2cd2cc4b14ff1bfc58f29299b8b9b67c01a3a8b1563751b3da3a4`) and the cohort JSON. All thirteen runtime cohort pins were checked; other copied files were verified against the accepted source. This result does not identify which condition currently affects the owner's protected row. That requires the separately authorized installed diagnostic observation after adoption.
