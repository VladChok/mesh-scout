# P03.3 — new Tripo WebGL attempt

Current status: **IMAGE_VALIDATION_REJECTION_CONFIRMED / SOURCE_CANDIDATE_QA_PASS_WITH_LIMITS / PRIMARY_ADOPTION_HOLD**. This is a new incident after the successful direct-GLB fixture. That fixture does not establish WebGL Ripper compatibility with other models.

## Actual owner-native result

The owner executed the reviewed one-use MEL entry. The retained result for the exact job is `status=error`, `error="Image dimension/memory limit"`. Receiver has no upload for this job; queue and ready counts are0, busy/pending false, aggregate jobs1done/1error. Same native PID/creation; ticks14313, last-tick age0.407s at this single observation. This is not another two-point readiness test or a liveness lease.

Accepted Receiver source places this specific validation error before preserve/enqueue/import. Its minimal legacy error record lacks payload SHA, returned job identity and Review provenance. The inspector's expected session is configuration, **not recovered provenance**. Independent review confirms the rejection diagnosis with these binding limits. Raw snapshot SHA `7c657339a7482f67b9ea5d14d05da1cbd5b5027e19a356ff55c03765f0556562`; private paths remain local.

The per-image check rejects zero/unknown dimensions, an axis above4096, or estimated RGBA bytes above16MiB. A2048-square RGBA image is16MiB; a4096-square one is64MiB. **Actual Tripo dimensions are unknown**; no4K, decoder-allocation failure or browser timeout is inferred as the exact subcondition.

## Candidate and focused proof

Four logical source files are prepared separately in `p09/candidates/p033-image-rejection/`; accepted `p09/payload`, working installation, cohort and IndexedDB are unchanged.

- Receiver returns a closed typed image refusal only after full-upload SHA verification and receiving/owned-upload/not-queued checks, before preservation/enqueue. It binds job, payload SHA, Review session and requested mode. It asserts job-scoped import-not-started; no rollback PASS is fabricated.
- Client verifies all those bindings at commit/poll and again against the persisted Review row. Verified future refusals use the existing held phase with a clear reason; both Clean and Raw are blocked for that source. Closure is explicit and local. Network, legacy HTTP errors, mismatches and interrupted operations remain unconfirmed.
- Independent review found a delayed-probe race that could otherwise permit Raw after a rejection; the final candidate rechecks inside the atomic claim, with a focused negative test. Private server error text is not rendered.
- **25 Node checks PASS**:9new proof/transport/controller/UI-fake cases and16related existing controller security regressions. **8 Python checks PASS** on one real owned ephemeral-port Receiver, no Maya/Chrome or primary ports. Independent final review PASS with limits. No real Chrome rendering, Blender/Maya decoding or target-site capture is claimed.
- A separate unapplied4K capacity diff changes16→64MiB/image while retaining the64MiB aggregate,4096axes,8MiB embedded and32MiB upload limits. A separate in-memory validator accepts one4K, rejects two by aggregate and rejects4097-axis input. This is an optional capacity proposal, not proof that the unknown-dimension Tripo asset will import.

Focused Windows CI configuration is included for this candidate; final run status is recorded in the PR handoff. Local Windows tests are not relabeled GitHub CI.

## Concrete remaining gate

This is **not an install-ready bundle**. Receiver/controller changes affect pinned runtime-cohort identity while the existing active recovery record retains the prior candidate identity. Simply copying files or regenerating pins can reintroduce HOLD. The next necessary source operation is a narrowly reviewed generation-compatibility and preservation plan, including the current legacy unconfirmed row. Do not rewrite signed historical machine/witness/baseline records or fabricate a new receipt for it.

No owner technical action is needed now. The current Tripo row remains protected; no retry, archive, Send, restart, reinstallation, ACL/pairing/FORGE change, scene action, merge or release was performed. FRIDAY receives this report directly in PR31. The first direct-GLB success remains valid and separate.

## Earlier investigation record (before owner entry)

### Initial observed evidence

- Owner's actual popup shows `unconfirmed` for session `1b1555f2-95d5-4916-b56f-f2b1f83145bd`, job `f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235`. The owner identified Tripo Studio as the source; its private workspace URL is not included here.
- Screenshot SHA-256: `21c82e5b33ec21265365f37b6ff23a39a053bf73b71fbc44ea1d5239635d73be`.
- OS observation at 2026-11-06T17:17:10.8653409Z: primary Maya PID195916, unchanged creation time, listener127.0.0.1:17556 owned by that PID. Listener presence is not proof of an accepted import or current Timer health.
- No directory for this exact job was found under the previously established originals root or existing `mesh-scout-bridge-*` temporary roots. Originals storage totals74,554,308bytes, below the source's2GiB aggregate budget. No claim is made about free space or an unknown runtime override.
- No new HTTP request, Chrome-state read/write, Send, archive, restart, lifecycle call or scene action was performed by the investigation.

### Initial source trace

The extension generates and durably stores `receiverJobId` **before** the first upload POST. Thus a job number in the popup does not prove Receiver acceptance.

The prepared-send catch and Review catch discard the specific transport/HTTP/validation exception in favour of `TRANSFER_RESULT_UNCONFIRMED` / `REVIEW_IMPORT_UNCONFIRMED`. The visible message cannot distinguish metadata rejection, payload validation rejection, upload timeout, worker interruption or an import whose result could not be retrieved.

Receiver commit validation failures can leave an in-memory `status=error` and error text while removing the temporary payload, without creating an originals directory or disk receipt. Ordinary `/health` and `/jobs` requests also advance recovery activity and expire uploads; they were not used as passive forensics.

Source-review files are `work/p033-tripo-investigation/worker-trace.md` and `reviewer-trace.md`. Both independently establish these limitations. No candidate cause has yet been promoted to the actual incident cause.

### Reviewed native entry (subsequently executed once above)

Read the already loaded Receiver's entry for this exact job in the same Maya process, using a narrowly guarded native read-only snapshot. Capture the bounded error privately, plus aggregate queues and uploads; do not read or change the scene. This is not a new Send or Timer-pair test.

The inspector had three focused fake checks PASS (no mutation, nonblocking lock-busy handling, wrong PID before native-time access or writing) and independent source/entry review PASS. The MEL wrapper was decoded and its Python body compiled without execution; it pins the exact Python SHA and uses `runpy` so `__file__` is defined. The entry guards PID, native process creation, main thread, already loaded Receiver class and17556. The owner was given one MEL `source` command, with no file picker or report transfer, and then executed it once as recorded above.

- Python SHA: `3fddd42ac4855e8ec35a072e1c65a47f01a38d042f2e8d277a6fb0d1a512a14e`
- MEL SHA: `f0549923da0218c84c2a9c61d0dc17d4136b61c87e832964cbded11a2070c3dd`
- Independent review SHA: `bcb8088227134c1afc04cbab1146bfb7dc084498864fd8a308186eac52fc5733`

`SAVED_READONLY` will mean only that evidence was saved, not that the job passed or may be retried.

If the entry is absent, that absence must remain inconclusive; do not clear the protected Review row. The original `fc90…` archive operation is hard-pinned to a different historical attempt and must not be reused here. No automatic retry or force-cancel is authorized by an unknown result.

Installed bytes, primary Maya, pairing, ACL, FORGE and IndexedDB are preserved. No merge or release.
