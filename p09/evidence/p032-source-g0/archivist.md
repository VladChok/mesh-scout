# P03.2 bounded reuse inventory

Read-only inventory for Issue29; no implementation, tests, browser, receiver, signatures or installed changes executed. Full Issue29 and its zero comments read through connected GitHub tools. G0 belongs to ORCHESTRATOR and is still required before implementation.

Source inspected: `mesh-scout-p03-review-maya/repo`, local HEAD `02b2de347a7f9ce6af8283fd4dfb00e34f7fb603`. Read-only `git diff --name-only a06a242fd3634ace53dff19d692c495a9658607b HEAD -- p09/payload/extension p09/native p09/payload/maya` returned no changed paths. Product remains `a06a242...`, runtime cohort `858d34e9...`; this is separate from report-only remote HEAD `2ccd8ee2...` in Issue29. No repository-root AGENTS.md exists at this source location; Structura tracking is not applicable to Mesh Scout.

## Exact reusable product symbols

All following paths are repository-relative.

| Path and line | Existing symbol / purpose | Boundary to preserve |
| --- | --- | --- |
| `p09/payload/extension/recovery-codec.js:2` | `createP031StateCodec()` returns `encode`, `decode`, `hash` (`encode:6`, `decode:32`, `hash:64`) | Typed graph preserves undefined, special numbers, BigInt, cycles/references, buffers/views, Blob, Date, RegExp, Map, Set, array holes and null-prototype objects. Reuse exact existing graph representation and hashes. |
| `p09/payload/extension/recovery-core.js:3` | `p031RecoveryCanonical` | JS/Python signing canonicalization already has golden-vector tests. |
| `recovery-core.js:11-20` | private `token`, `mac`, `signed`, `valid`, `schema`, `selected`, `cohort`, `backup` | Existing pairing HMAC domains, exact 3339-byte backup/body pin, row/full DB/status pins and source/probe cohort. No key export, bootstrap or re-signing. `valid` is private; there is no exported standalone full-current-state HMAC verifier. |
| `recovery-core.js:24` | private `owner(message,sender)` | Exact recovery.html URL, extension ID, non-incognito, live TAB document/context, frame 0 and ownerTabId. Preserve operator authority. |
| `recovery-core.js:26` | private `inspect(snapshot)`; exposed as `classify` and through `policy()` | Verifies signed metadata/evidence and retained forensic structures. Deliberately returns HOLD for prepared/pending/nonactive states. It does not supply an affirmative current-prepared compatibility verdict. |
| `recovery-core.js:38` | `gate(kind,fn)` / private `exclusive` | Serializes maintenance against capture and native requests; durable work marker precedes possible native I/O. |
| `recovery-core.js:39` | private `prepare` | Existing exact backup/row/full projection/status CAS, evidence retention, operation, nonce and durable prepared intent. Do not use it as a G0 inspection or silently replace current prepared evidence. |
| `recovery-core.js:50` | private `attestation(value,control)` | Strict two-field envelope, exact payload fields, HMAC, all challenge pins, 15s freshness, PID/creation format, listenerOwnerPid=pid, port17556, origin, all queue/activity/timer/thread criteria. |
| `recovery-core.js:51` | private `apply` | Existing two guarded IDB transactions, tombstone/archive/pending then postcheck/active, durable HOLD_AFTER_COMMIT and no automatic retry. Receiver/session are explicitly outside IDB atomicity. |
| `recovery-core.js:64` | `handle` / `P031_RECOVERY_STATUS` | STATUS is summary-only from `store.get(C)` and does not authenticate/reconcile complete state. Screenshot or STATUS cannot satisfy G0. |
| `recovery-core.js:66-68` | `abortPrepared`, `publicStatus`, permanent-ID policy | Existing forensic/no-retry and notice policy. No abort/restore invocation authorized here. |
| `p09/payload/extension/review-store.js:44` | `atomic(mutator)` snapshot/write/reread interfaces | Full schema, key and value read within same transaction; transaction timeout15s. `snapshot():55` calls atomic and opens a **readwrite** transaction, despite requesting no writes. Do not mistake this for least-permission G0 readonly export. `get/all` use readonly transactions. |
| `p09/payload/extension/review-controller.js:36,133,156-157` | `currentInfo`, `handle`, `busy`, `standaloneAllowed` | Recovery HOLD/no old-ID retry; standalone Preview currently refuses maintenance HOLD. Preview/Download during current prepared is not established by prior completed-archive evidence. |
| `p09/payload/extension/background.js:4-6,206,367,374` | Existing recovery wiring, captureIdle, restored promise and command gates | Recovery decisions wait for persisted capture restore. Reuse, do not add a second controller/lock. |
| `p09/payload/extension/recovery-ui.js:3-13` and `recovery.html` | Existing trusted operator document and trusted gesture/busy guards | Manual file/challenge/attestation pipeline is present here. No current machine transport. |

## Transport and signed witness

- `p09/native/main.go:35 handle` accepts only `cmd="bootstrap"` (`:45`), verifies caller origin/pair config, and returns the existing token. It explicitly has no network access or DCC process control. `maxMessage=4096`. **It is not an already-supported attestation adapter.** `direct-bridge.js:21 bootstrap` only invokes `{cmd:'bootstrap'}`. Adding attestation here or a new Bridge endpoint is a separately reviewed capability/deployment change, not activation of existing support.
- `p09/payload/maya/mesh_scout_receiver.py:386 Handler.route` offers health, jobs, cancel, uploads and commit. Health returns running/protocol/features only, with no queue/PID/signature. No recovery/attestation endpoint or arbitrary code endpoint exists in the inspected router.
- `mesh_scout_receiver.py:347 Handler.dispatch` checks exact Host, Origin and bearer token, then calls `owner.expire()` under lock before all routes. **Even health is not a pure read-only state export**; do not use it for G0.
- `p09/payload/extension/recovery-probe.py:8 _listener_owner`, `:23 _process_created`, `:33 sign_idle`, `:36 collect_attestation`, `:55 write_attestation` provide the reusable witness. They inspect the already-loaded Maya module and Receiver under its lock; no Bridge import/start/reload or scene changes. Witness binds all existing challenge pins, actual Windows listener PID and exact FILETIME string. `write_attestation` is a manual file writer using exclusive-create; it is not a transport. Snapshot remains point-in-time, not an exclusive lease.
- Local `work/p031-gate-b/prepare_signed_step.py` is an old one-shot wrapper generator, not a supported reusable host. It pins the past PID/creation/challenge and emits an owner-run script. Do not execute or regenerate it for P03.2.

## Existing local exporter/checker (read only inspected)

- `work/p031-gate-b/readonly_export.js`: true `db.transaction(names,'readonly')`, full key/schema/value snapshot and existing codec; checks capture activity and busy, refuses open Review/recovery pages. **Hardcodes one original unconfirmed row and original full DB hash**, so cannot export current prepared metadata as written. It posts original evidence to a one-shot private sink. Reuse snapshot structure only after G0 access is approved; do not run this old helper against prepared state.
- `work/p031-gate-b/verify_backup.cjs`: offline decode/hash crosscheck of original `dbGraph`/`sessionGraph` and one protected row. It does not verify recovery HMAC metadata or exact current prepared projection.
- `work/p031-gate-b/manual_stage.py`: old manual clipboard/console and local sink pipeline; not acceptable final UX and not current-prepared clone infrastructure. Not executed.
- `work/p031-gate-b/review/P031_ACTUAL_SIGNED_IDLE_RECONCILIATION.json`: retained original signature already independently HMAC-checked against unchanged key. Explicitly expired and explicitly does not prove browser file selection/RPC/IDB commit. Its verdict is archive-outcome-unknown HOLD. Do not reuse as fresh proof.
- No exact real-current-prepared-state clone/export/verifier was located in this bounded inventory. Original private evidence storage was not opened or enumerated; access-denied directories were left alone.

## Existing tests and saved results; none rerun

- `p09/tests/test_p031_recovery.cjs`: authority/no-I/O refusals; exact backup/live owner; permanent old-ID rejection; cross-language HMAC golden vector; restored-capture-state ordering.
- `p09/tests/test_p031_recovery_probe.py`: same HMAC vector; own-process Windows FILETIME/ephemeral-listener PID; unknown Receiver job fails idle. Does not exercise real Maya or primary17556.
- `p09/tests/p031_recovery_headless_qa.py`: original exact3339-byte backup -> isolated production-shaped Chrome extension with private profile, genuine IDB/UI/SW, real browser process restarts. Its health and signed idle are explicit test stubs; manifest removes nativeMessaging and host permissions. `seed():32` restores original DB/status, then `prepare():43` creates QA prepared. **Not a fixture imported from current real prepared state.**
- Saved `p09/evidence/p031-historical-recovery/headless-recovery.json`: 19 groups PASS, source `a06a242...`, Chrome156 headless, real_Maya_probe_executed=false, native bootstrap0. Covers prepared/browser restart, abort and restore lifecycle, postcommit restore_pending, stale/nonce/DB/status/activity/extra-field witness failures, foreign row/orphan chunk, status drift, capture/native maintenance fences, forged archive, concurrent work,132 GC cycles, notice policy, capture latch, abort bound and native attempt marker.
- `p09/P03_1_HISTORICAL_SESSION_RECOVERY_QA_REPORT.md` records83 Node/3 Python PASS and distinguishes stub proof from actual Maya proof. Independent `.../review/P031_RECOVERY_FINAL_INDEPENDENT_REVIEW.json` accepts exact cohort with stated limits; no new primary signed path acceptance.
- Saved `p09/evidence/p031-historical-recovery/windows-ci.json`: PASS run42130470886, tested report head `e15680ae...`, unchanged product `a06a242...`, cohort858d34e9. This is existing evidence, not a new P03.2 result.
- Existing `.github/workflows/p09-regression.yml` is windows-latest source-only, push-filtered to listed branches including historical-recovery; broad Python/JS/legacy/Go/build/setup checks. No focused P03.2 job or workflow_dispatch is present. Reuse runner/runtime and existing tests when a changed boundary exists; no need to repeat full DCC QA for unchanged importer/Ripper.
- `p09/native/main_test.go`: `TestBootstrapAuthorized`, `TestRefuseWebsiteAndOtherCommands`, `TestMessageBounds`; baseline protects bootstrap-only command surface.

## Minimal new QA delta after G0 and separate transport design acceptance

1. Seed isolated QA from the exact reviewed current prepared graph, unchanged private evidence pins, authenticated metadata and exact current status; assert no evidence overwrite/re-Prepare/auto-resume and fail-closed compatibility. Existing original-backup harness remains reusable scaffolding, not proof of this case.
2. Test only the new trusted machine transport/orchestration: nonce/signer/full pin/15s delays and expiry, wrong PID/rebind/queue/client/restart drift; duplicate click/stale request/partial result; worker/browser restart before/after CAS; no arbitrary commands/scripts/file dialog/manual transfer, no old-send replay. Preserve explicit no-other-client/no-restart precondition unless a real lease is separately implemented/reviewed.
3. Exercise real signed in-process path only against owner-authorized isolated Maya/Receiver. Any unexecuted in-process signature remains NOT_VERIFIED. Reuse existing stub19 and source results where unchanged; targeted Windows CI for changed symbols plus focused independent security review.
4. Independently prove read-only Preview/Download accessible while current prepared/Maya Send HOLD. Existing completed-archive Preview PASS does not answer that case.

Practical gate conclusion: existing guards/codec/probe/controller are reusable; **ready installed machine attestation transport and independently reconciled real-current-prepared fixture are absent from the located implementations**. No implementation should be claimed accepted before these two boundaries are resolved.
