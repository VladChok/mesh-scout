# P03.1 independent source security review

**SOURCE_STATIC_SECURITY_REVIEW_PASS_PENDING_ISOLATED_QA_AND_CI**

Reviewed executable commit `67da3fd87e1903c0b35457a0978b94ca756cecae`; current reviewed HEAD `29889f28bd48755bfaf0322f013ebf962225c86e`, stacked on accepted P03 `2a9ad9930f52f8d86c06df0b365f4b3d844d417c`. The later test-only wait adjustment does not alter product bytes. Exact canonical Git and working-byte SHA-256 values are in the JSON companion. Vendor WebGL Ripper/viewer bytes are unchanged. Full-range git diff --check passes.

Two P2 findings were fixed: held-state text no longer promises Raw after an already attempted Raw; a new Raw claim no longer misidentifies the prior Clean job before fresh assignment. An awaited assignment callback persists the current receiver ID before the first upload POST.

STATUS/RESUME are trusted-popup-only. Metadata excludes source URLs, wire/document IDs, tokens and GLB bytes. Resume probes the original browser document/session, rechecks phase, verifies the extension Review URL before focusing, and preserves SHA/bytes/attempts. Protected and unknown states remain blocking despite TTL and are not implicitly cleared. No new popup cancellation, automatic import, download, receiver call, retry or fallback was added.

The three relevant Node suites passed 27/27. Independent actual-controller probes passed 9/9 for protected/unknown TTL, same-stage resume, expiry, probe-confirm race, MAIN denial and prior-job identity. Two VM probes against actual DirectBridge passed: pending persistence blocks upload POST; failed persistence permits no upload/commit I/O. These use mock browser/fetch surfaces and are not real Chrome authorization or native Maya evidence.

No remaining blocking static finding was identified for this cohort. Final acceptance requires actual isolated Chrome/native receipts, complex strict Clean HOLD/explicit Raw results, Windows CI and evidence review. This does not authorize primary deployment, repair old Clean proof limits or imply universal site support. The reviewer made no installed, ACL, browser, Maya, Bridge, scene or settings changes.
