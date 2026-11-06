# P03.2 automated recovery — bounded G0/source-boundary report

**BLOCKED_WITH_EVIDENCE**

Date: 2026-11-06, Asia/Krasnoyarsk. Task: [Issue #29](https://github.com/VladChok/mesh-scout/issues/29). Single blocker: **`CURRENT_TYPED_FORENSIC_SNAPSHOT_UNAVAILABLE_UNDER_SUPPORTED_ACCESS`**.

The mandatory first gate cannot be accepted: no available supported read-only route returns the complete current `prepared` IndexedDB graph and current status envelope for HMAC/full-state reconciliation. Source implementation is therefore queued, rather than presented as completed. No additional manual owner commands or timed handoff were requested.

## Actual task graph and verdicts

| Role/gate | Actual execution/result |
|---|---|
| ORCHESTRATOR / G0 | Bounded read-only capability/evidence check; **BLOCKED** |
| ARCHITECT | Independent context launched; existing transport and minimal capability design completed |
| ARCHIVIST | Independent context launched; reuse/source/test inventory completed |
| REVIEWER | Existing independent reviewer resumed; **G0 access-blocker review**, not product acceptance |
| WORKER / automatic handshake | **NOT_STARTED**, waiting for required G0 |
| Changed-boundary isolated QA | **NOT_RUN**, no product patch or reconciled current-state clone |
| New Windows CI | **NOT_RUN**, no changed product boundary to test |
| Deployment plan | Minimal boundary identified; **NOT_READY_FOR_INSTALL_APPROVAL**: no implemented/reviewed candidate or exact changed-file SHA manifest |

All agents owned separate report files and performed read-only source work. No source-edit worktree was created because no implementation passed its first gate; existing attached checkout was reused for bounded reads. There was no overlapping editing of product files. This is not `P03_2_SOURCE_ACCEPT_WITH_LIMITS`.

Independent artifacts: [ARCHITECT](evidence/p032-source-g0/architect.md), [ARCHIVIST](evidence/p032-source-g0/archivist.md), [REVIEWER G0 verdict](evidence/p032-source-g0/g0-review.md). These are bounded findings, not three new product QA runs.

## Evidence reused, without another QA campaign

Accepted product is `a06a242fd3634ace53dff19d692c495a9658607b`, runtime cohort `858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619`. The report-only accepted HEAD is `2ccd8ee2c23368639cab256fbf7d952472e4b44d`; the inspected local source HEAD `02b2de347a7f9ce6af8283fd4dfb00e34f7fb603` has the same product bytes. Existing source qualification,19 isolated Chrome groups,83 Node/3 Python and [Windows CI42130470886](https://github.com/VladChok/mesh-scout/actions/runs/42130470886) remain cached P03.1 evidence, **not P03.2 QA or a fresh CI PASS**.

[Previous primary execution report](P03_1_PRIMARY_GATE_B_INSTALL_ARCHIVE_REPORT.md) proves the twelve-file install and independent actual40/security/neighbors check, On observation and one real in-process idle signature. Its owner-provided readonly page screenshot reports `prepared`, `hasNewWork:false`. It explicitly lacks complete current post-state reconciliation. The signature and challenge expired; neither is a fresh witness or proof that no archive transaction occurred. This task did not repeat those operations or search for the absent historical job UUID.

The project [postmortem PR #28](https://github.com/VladChok/mesh-scout/pull/28) and [boundary/G8 lessons](https://github.com/VladChok/structura/pull/25) were consulted. Structura Coordinator remains Structura-only and was not used or changed for Mesh Scout. The new operational rule is retained: **a human must not race a security TTL**.

## G0: what was checked and why it does not pass

- No Mesh Scout/Maya/current-IDB connector was found in the actual tool inventory. Browser read-only DOM access is not hidden extension-storage access. The earlier explicit `chrome-extension:` URL-policy rejection was not retried or bypassed using native navigation, Console injection or raw CDP.
- A read-only native window inventory found no currently visible recovery-title window. No activation, navigation, reload, Console script, form input or browser toggle was attempted. This observation does not establish current DB contents.
- `recovery-core.js::handle(P031_RECOVERY_STATUS)` returns only `summary(await store.get(C))`; that view does not verify complete metadata HMAC, typed DB schema/keys/rows/chunks, projections or the current status envelope.
- The retained `readonly_export.js` performs a real readonly IDB transaction, but pins the original single unconfirmed row/full DB and refuses an open recovery page. It is incompatible with the current prepared metadata. It was not run. `verify_backup.cjs` verifies the original typed graph, not current recovery HMAC/projections.
- `review-store.js::snapshot()` goes through `atomic()` and a **readwrite** transaction, so it is not silently repurposed as the required least-permission G0 export. Raw Chrome LevelDB/profile access was not used.
- Native `main.go::handle()` accepts only `bootstrap`, not state export or in-process signing. Receiver health returns running/protocol/features, not browser state. Moreover, `Handler.dispatch()` invokes `owner.expire()` before routing, including health; no HTTP request was issued under a false claim that it is a pure observational G0 probe.
- Native DevTools visual inspection alone does not provide a complete typed structured-clone/schema/current-status export. No privileged Console injection, generic runtime evaluation or other policy workaround was used to manufacture that proof.

**No complete real-current-prepared clone exists in the available evidence.** Existing headless tests create prepared state from the original3339-byte backup using signed test stubs. They cannot be relabelled as tests of today's authenticated prepared records. HMAC/current row/full DB/status/new-work/audit consistency therefore remains **NOT_RECONCILED**. The primary state was not mutated to make it easier to inspect.

## Minimal integration identified for the next admitted source gate

The smallest legitimate transport is the existing fixed authenticated extension-service-worker → Maya Receiver loopback HTTP boundary. Native Messaging can remain bootstrap-only. An actual machine-owned signing capability does not currently exist and requires a separately reviewed **new narrow Receiver capability**, not another UI-only switch or reuse of a manual file wrapper.

Reuse `createP031StateCodec`, canonical HMAC domains, strict backup/pin validation, trusted recovery TAB/document/frame authority, `exclusive()/gate()`, `attestation()` and guarded IDB CAS. Reuse the frozen collector's exact native PID/FILETIME/listener and actual queue/busy/thread fields. Do not use a default-target/retrying direct bridge request or rotate credentials during recovery.

A proposed fixed endpoint such as `POST /v1/recovery/idle` must accept only a bounded exact historical challenge, exact Host/Origin/bearer authentication and strict schema. It must not accept code, paths, URLs, module names, subprocess/process-control or scene/model operations, expose the pairing key or call the existing upload-expiry mutation. A bounded request serviced by the existing Maya `_tick()` can supply a coherent main-thread witness; the HTTP waiter must release Receiver.lock to avoid deadlock. Pin the actual executed collector/Receiver/Maya generation. This endpoint/mailbox is a **design proposal only**, not implemented or installed.

After one plain-language confirmation the program must obtain a fresh real witness and validate/commit within the **unchanged15-second freshness bound**, without files/dialogs/pasted scripts/countdown. It must report a precise HOLD on timeout, duplicate, restart, rebind, drift, wrong signer or uncertain result; no automatic retry. A point-in-time signature is not a cross-system lease. Preserve or explicitly surface no-new-clients/no-restart conditions; a stronger admission fence would be a separately reviewed capability.

### Prepared-state compatibility is a separate required contract

The old prepared control binds the old candidate SHA, expired nonce/time and prior owner document. Changing recovery source invalidates the existing `apply()` cohort check. Silent re-Prepare or overwrite is not migration. Any reviewed compatibility transition must retain the original authenticated evidence/control, link exact prior digest/operation/pins and use complete state CAS for a single deliberate fresh operation. If that cannot be proved, preserve HOLD. No compatibility transition was performed here.

## Targeted QA and installation gates, not claims of completion

Once G0 and the compatibility design are accepted: one WORKER owns the source patch; seed isolation from the exact reconciled prepared graph and retained evidence pins. Test machine-owned signing/CAS, human delay longer thanTTL, duplicate/stale request, expiry, timer stall, PID/port/client/queue changes, HMAC failure, worker/browser/Receiver restart before/after CAS, partial results, durable audit, abort/restore limits and permanent old-ID no-replay. Exercise a real authorized **isolated** Maya/Receiver signer; distinguish stubs from actual in-process proof. Verify independent Preview/Download while Maya Send is HOLD. Reuse unchanged importer/Ripper qualification; run focused independent security review and targeted Windows CI only for changed paths.

Known prospective surfaces are recovery UI/core/cohort and the narrow Receiver/Maya collector integration; compatibility may require a store/controller adjustment. No exact file count/SHA is invented before implementation. Installed P03.1 should not be reinstalled wholesale. A future approval must name the exact reviewed extension and Receiver/Maya files, quiescence/scene protection, private backup/rollback, activation and negative-test evidence. No native host/registry/ACL/permission change is justified by the proposed minimal HTTP design.

## One next decision for FRIDAY

Provide or separately scope a **supported, genuinely readonly current-state export boundary for G0**, rather than asking the owner to paste more Console/PowerShell or race files. If that requires an extension diagnostic patch, qualify it on source copies first; only then request the exact narrowly scoped working-system change. No permission is requested now to install an unimplemented/unreviewed patch. After complete typed DB/current-status/HMAC reconciliation, resume the queued WORKER and the automated-handshake source task.

No working Chrome/IndexedDB/Maya/Receiver/Bridge/FORGE/pairing/ACL/registry change, signature, Apply, Abort, Restore, re-Prepare, retry, model Send, installer, merge or release was performed by P03.2. The final result of this bounded run is **BLOCKED_WITH_EVIDENCE**, not a promise that automatic recovery is already available.
