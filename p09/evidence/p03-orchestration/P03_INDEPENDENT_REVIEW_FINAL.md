# P03 independent final source review

**Verdict: PASS_WITH_LIMITS for the reviewed source candidate. No remaining blocking finding was found in the reviewed scope.** Deployment, installed/primary application acceptance, public release and FORGE remain outside this approval.

Reviewed HEAD: `29685b7af73a33ddbeaa4c34f9c2a807d1259c99`.
Accepted P02 base: `3a1eb4b7e4303893a112c68ad8771041072507a5`.
The worktree was clean when the review started. Final documentation/evidence-only additions may follow; any changed product bytes require review of that delta.

## Independent checks actually run

- P03 Node suites: **21/21 PASS**. Includes the ISOLATED adapter protocol, extension-owned confirmation controller, prepared Bridge upload, wrong-context commands, document binding, chunk sequencing, SHA/job/session receipt association, explicit Raw acknowledgement, duplicate/concurrent requests, no automatic fallback, offline receiver and uncertain cancellation/restart behavior.
- Python `test_p03_metadata.py`: **4/4 PASS** under the installed Blender Python runtime, with bytecode writes disabled. Includes closed bounded provenance, contradictory Clean/Raw rejection, and mixed NORMAL/UV source HOLD.
- Syntax checks: every JavaScript file under the source extension **PASS**.
- `git diff --check`: **PASS**.
- Independent early cancellation repros were rerun after correction. An uncertain import remains `unconfirmed`; a stale staged snapshot observing a current import invokes cancellation and cannot report false `cancelled`.
- Read source for capture-bound routing, the existing viewer integration, ISOLATED adapter, IndexedDB persistence, trusted confirmation, receiver validation, Raw conversion/proof/rollback, and old-scene preservation. No repository or installed source files were edited by this reviewer.

These unit/repro checks use controlled doubles where stated. They are not alone the basis of the browser/native evidence findings below.

## Independently inspected real execution evidence

1. `work/p03/review-integration/run04/report.json` exercises the production source service worker, extension-origin IndexedDB and trusted UI in a disposable headed Chrome. Its HTTP receipts are explicitly **simulated artifact-sink receipts**. It demonstrates staging without DCC I/O, selected bytes unchanged across separate Clean HOLD and acknowledged Raw, real worker stop/IDB restore, source-reload rejection, cancellation and malformed oversized-chunk rejection. The long-review control advances a test logical clock by approximately121seconds; it is not a20minute wall-clock soak.
2. `work/p03/review-integration/native04-fresh-raw/report.json` and `p09/P03_NATIVE_QA_EVIDENCE/native-http-fresh-raw.json` agree on genuine job `73765080-c1b1-4e24-aa0b-4ad170cc882e`, source SHA `d4b860d72b5f6c15ce517d7385cd5b22bd2b8401b54b6fa58478c268887442bc`, selected index1, one selected mesh,12triangles, one texture, typed `RAW_IMPORTED_WITH_WARNINGS`, and `rollback:NOT_REQUIRED`. Browser downloads:0. Old synthetic sentinel scene preserved; no scene saved. The trusted terminal screenshot was visually inspected and matches the typed status and SHA.
3. This fresh run uses actual Chrome156, production receiver HTTP validation, Blender5.2.3 and Maya2026.3 mayapy in disposable roots. The service manually pumps the production main-thread handler; it does **not** prove GUI Maya or MTimerMessage firing. The endpoint/origin are ephemeral QA endpoints, Native Messaging is removed and fetch is fenced to owned local origins. The harness declares exactly three source-copy modifications: endpoint redirect, manifest restriction and background test clock/network fence. The test-only shadow reference locates the existing viewer controls; final confirmation uses the actual extension page.
4. Native source evidence preserves the earlier two-job service-lifetime failure: Raw imported and wrote a real backend receipt but the initial service closed before the final browser poll. Its `unconfirmed` UI result is not relabelled as PASS. The fresh one-job service with15second polling grace independently confirms the terminal Raw browser status, with a new session/job rather than a resend.
5. `p09/P03_NATIVE_QA_EVIDENCE/native-run.json` and native Maya receipts cover strict Clean PASS for the seam cube, strict HOLD for ambiguous overlapping topology, separate safe Raw import for touching/overlapping parts and the13,728triangle/two-PNG stress fixture, source SHA preservation, missing-attribute warnings, explicit mixed-attribute HOLD, tampered texture SHA, winding mismatch, and verified bounded rollback. Native P09.4/P09.6/P09.6C regression evidence records material mapping,16Clean cases and28rollback fault cases. These native suites were inspected, not rerun by this reviewer.
6. Programmatically compared every current extension file against the fresh native-browser cohort's recorded input SHA and every current Maya payload file against the native cohort's SHA. **No changed source file found.** Exact cohort hashes and receipt identity checks are saved in `P03_INDEPENDENT_REVIEW_FINAL_COHORT.json`.

## Findings resolved during independent review

- Cancellation cannot declare success before a receiver-confirmed cancellation; unknown outcomes remain blocked.
- Unresolved import/cancellation claims cannot be discarded by TTL or service-worker restart. New review/direct jobs are blocked until separately reconciled.
- Cancellation computes the current phase atomically inside the IDB transaction, including stale-snapshot and completed-job cases.
- Provenance is bounded before trusted Send and matches the receiver envelope.
- Viewer Enter handling respects the focused action, including the Maya staging button; the actual keyboard-control cohort is recorded by the viewer worker.
- Mixed authored NORMAL/UV availability conservatively HOLDs before import, so an absent attribute cannot disable validation of another part's authored data.
- Terminal prepared receipts bind the exact receiver job, uploaded payload SHA and private review session. Positive Raw requires explicit mode, delivered flag, terminal done and no-rollback-required status.
- Completed/disposed document identities are released so they cannot block the next legitimate capture indefinitely.

## Remaining limits

- Source QA acceptance is bounded to the tested fixtures and supported static triangle GLB envelope:32MiB,128 selected meshes,2million declared triangles,150 declared textures and bounded provenance. Main-world selection metadata remains untrusted; a page is not authenticated as the origin of GPU geometry merely because bytes have a SHA.
- Strict Clean continues to HOLD ambiguous topology. Raw does not weld, normalize placement, repair UV, promise standardSurface/full PBR, or become Clean PASS. FBX remains PARTIAL; numeric proof can conservatively HOLD at large scale. Supported quantization is documented; a preliminary75m control held and rolled back.
- Unknown delivery intentionally blocks automatic retry/new review indefinitely. Reconciliation requires a separate local procedure; the UI must not imply that closing or expiring a review repaired an unknown import.
- Actual primary Chrome, installed P02, user Maya/Bridge/MTimer integration and a new software installation were not exercised by this reviewer. No primary GUI/Send/listener17556/installer/reload/restart was used. FORGE is contract-only.
- Windows CI status must be verified separately by the root integration gate; this review does not invent a CI result or authorize merge/release.
