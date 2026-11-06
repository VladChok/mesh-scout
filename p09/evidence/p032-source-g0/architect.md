# P03.2 architecture findings

Verdict: BLOCKED_WITH_EVIDENCE. Read-only architecture review only; source implementation remains queued behind G0. No running/ready or current-primary signature claim is made.

Read full https://github.com/VladChok/mesh-scout/issues/29 and all comments (zero). Inspected accepted local source HEAD 02b2de347a7f9ce6af8283fd4dfb00e34f7fb603; task pins product a06a242 and remote report-only 2ccd8ee2c23368639cab256fbf7d952472e4b44d. Repository root has no AGENTS.md. No production Chrome, IDB, Maya, Receiver, Bridge, pairing, ACL, registry, native-host or source writes were performed. This report is the only output file.

## Existing boundaries

- `p09/native/main.go::handle()` accepts only bootstrap. Request has only Cmd; caller origin is checked against local pairing. It has no network or Maya process-observation capability. Native Messaging cannot currently return an in-process witness. Adding arbitrary run/eval/file/script commands is unacceptable.
- `p09/payload/extension/direct-bridge.js::bootstrap()` uses com.meshscout.bridge. `request()` already uses authenticated fixed-loopback transport but defaults to Blender without an explicit job and retries health after credential bootstrap. Recovery must not accidentally inherit the default target, credential rotation or retry.
- `p09/payload/extension/recovery-core.js::health()` already uses a fixed authenticated POST to Maya loopback `/v1/health`, without bootstrap. `owner()` checks extension id, exact recovery.html URL, document id, top-frame TAB context and non-incognito identity. `handle()/exclusive()` serialize with `gate()`. `prepare()/attestation()/apply()` provide exact pins, five-minute challenge lifetime, 15-second witness freshness, status binding, backup validation, DB/projection CAS and durable pending truth. Current apply checks the same attestation repeatedly but only unsigned health between transactions; that health cannot establish continued PID/process identity.
- `p09/payload/extension/background.js:206,367,374` gates capture/DCC starts and routes trusted recovery. Asynchronous capture/result/status callbacks remain outside cross-resource atomicity. The JS promise chain is not a Receiver lease.
- `p09/payload/extension/review-store.js::atomic()` supplies one kept-alive IDB readwrite transaction over chunks/sessions, with snapshot/write/reread. Chrome storage.session and HTTP/Maya state remain non-transactional.
- `p09/payload/extension/recovery-probe.py::collect_attestation()` is the existing in-process collector. `_listener_owner()`, `_process_created()`, `sign_idle()` provide listener PID, process creation and HMAC. It checks its own source hash, reads the already loaded Maya module and does not import/start/reload Bridge. `write_attestation()` is only the manual private-file wrapper; no installed transport invokes the collector.
- `p09/payload/maya/mesh_scout_receiver.py::Handler.dispatch()` authenticates exact Host/Origin/bearer token, takes owner.lock, calls owner.expire(), then routes. `Handler.route()` supports health/jobs/cancel/uploads/commit only. Health has no signed idle/PID/process/queue/timer witness. A future observational witness path must avoid the existing expire() mutation.
- `p09/payload/maya/mesh_scout_maya.py::_STATE`, `_tick()`, `diagnostics()` own Maya state. Diagnostics explicitly warns that timer-handle presence does not prove a firing timer. Current probe checks handle/callback/enabled; do not invent a stronger liveness claim from those fields.
- `p09/payload/extension/recovery-ui.js` exposes manual prepare/download/select/apply. `review-controller.js:136` independently blocks historical no-retry.

## Minimal legitimate new capability

Reuse extension-service-worker -> fixed authenticated Receiver loopback HTTP. Source transport does not require a new Native Messaging command or host permission. A narrowly scoped in-process Receiver witness endpoint is absent today and is required. This is a Receiver/Bridge capability expansion beyond the accepted extension cohort: separately reviewed source design and deployment gate are mandatory. Do not bypass browser URL policy if supported owner-context transport is unavailable.

Proposed endpoint name only: POST /v1/recovery/idle. Closed size-bounded exact challenge schema, archive-only old UUID/SHA/pins, exact Host/Origin/token, no wildcard CORS. Unknown fields/methods fail closed. No scripts, commands, paths, URLs, modules, imports/reloads, subprocesses, scene API, model operation or credential output. Never log private challenge, attestation, token or raw state.

Execute the pinned fixed collector in the actual loaded Maya process. Bind nonce/operation/cohort/probe/session/payload/row/DB/status/backup and actual listener PID/process creation to the HMAC. Read actual uploads/queue/ready/jobs/busy/pending/thread/timer; retain 15-second freshness. Health is not a substitute. Pin actual executed endpoint/collector source, not merely the historical runpy probe file.

For coherent Maya-owned state and a current timer witness, use a bounded one-request mailbox serviced by existing _tick() on the Maya main thread, with timeout and generation/receiver-identity checks. HTTP waiting must release Receiver.lock; collector takes it only during bounded observation/signature. No generic execute-on-main-thread facility is needed. Timeout/stall/restart returns HOLD once.

The signature remains a point-in-time observation, not an exclusive lease. Minimal confirmation must explicitly surface no-other-clients/no-Bridge-restart preconditions. Signed pre/post checks detect drift but cannot close every observation-to-CAS gap or create a transaction across IDB/storage.session/Receiver. If stronger exclusion is required, separately review a Receiver admission fence covering uploads/commit/cancel and Maya dispatch; do not imply that fence exists.

## Compatibility and G0 blockers

Current prepared/hasNewWork=false is task-provided historical evidence, not this agent's live reconciliation. Parent reports no current full DB + status/HMAC export through the installed trusted route; old exporter rejects the three prepared rows; new read-only diagnostic capability is not installed. G0 cannot be inferred from a status summary or screenshot. It requires complete authenticated control/evidence/audit, exact original row and full DB/projection, current storage.session binding, actual phase and absence of foreign rows/chunks/new work. Pending/active/mismatch/unknown remains HOLD.

Existing prepared control binds old candidateSHA, expired nonce/created and owner document. New source cohort fails existing apply() cohort validation. Re-Prepare is not compatibility. A separately reviewed adoption must preserve the original authenticated control/evidence and link exact prior digest, operation, old candidate/pins and full-state CAS to a one-use fresh request. No silent overwrite or reset. If unprovable, retain candidate separately and HOLD.

## Next source gate, not implementation authority

After independently established G0 PASS: review the explicit prepared-state compatibility contract first, then implement source copies and isolated QA. Keep owner interaction to one intentional action plus one plain-language confirmation; worker owns fresh nonce/witness/CAS timing. No file dialog, challenge download, pasted command or caller-supplied attestation. Retained evidence may supply backup only after exact private backup/evidence validation.

Preserve prepared/pending after error/restart and prohibit automatic retry. Success requires valid final active audit; uncertain outcome reports one precise HOLD. Keep old import UNKNOWN, exact UNRESOLVED_HISTORICAL_IMPORT transition, retained non-GC audit and permanent no old-send replay. Preview/Download needs a narrow read-only permission path while Send is HOLD, without opening capture/clear/Send through maintenance.

Known change surfaces are recovery-ui.js/recovery.html, recovery-core.js and its pin manifest; Receiver route and fixed collector/Maya integration; possibly background routing and store/codec compatibility if the approved schema requires it. No exact changed-file count or future cohort SHA is claimed before implementation. Native host should remain unchanged for the minimal HTTP design. Existing accepted cohort checks are retained and repinned only after actual source changes.

G2 must test exact production-shaped prepared clone with unchanged private evidence pins, then owner-authorized isolated real Maya/Receiver path. Cover duplicate/stale request, wrong/late signer, HMAC, 15s expiry, timer stall, process change/rebind, extra clients/queue drift, worker/browser restart before/after CAS, partial result, audit preservation, abort/restore boundaries, no replay and separate Preview/Download. Actual primary in-process signature remains NOT_VERIFIED. Focus independent security review and targeted Windows CI; do not repeat old Ripper/Maya QA.

Current gate decision: stop at bounded findings. No Apply, Abort, Restore, re-Prepare, retry, Send, reset, Reload or primary installation. No owner commands requested. Once a concrete verified candidate and deployment plan exist, the separate approval must name exact extension/Receiver changes; old Gate-B is not blanket native automation authority.
