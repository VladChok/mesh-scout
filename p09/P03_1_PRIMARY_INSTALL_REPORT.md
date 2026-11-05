# P03.1 · Final runtime reconciliation and installation gate

**BLOCKED_WITH_EVIDENCE — Case C: PROTECTED_UNKNOWN. Owner GO remains recorded. No installed writes.**

Executed the bounded correlation requested in [FRIDAY comment6669622882](https://github.com/VladChok/mesh-scout/pull/26#issuecomment-6669622882). The warning is **not proven display-only stale**: a protected authoritative Review record exists. No additional source investigation, duplicate CI/native qualification, model Send, cancellation or state reset was performed.

## Actual Chrome state

The owner opened Mesh Scout's own service-worker DevTools. One successful read-only inspector projected only approved status/session metadata. A prior paste contained unrelated text and produced a SyntaxError before any inspector execution. No browser security barrier was bypassed.

- `DirectBridge.busy() = false`.
- `directStatus.code = TRANSFER_RESULT_UNCONFIRMED`, `stage = upload_and_import`, target Maya, error=true, receipt absent.
- IndexedDB `mesh-scout-review-v1` contains one protected record: session **`fc90f416-1e6f-4eb9-a528-48b7774ccc6f`**, phase **unconfirmed**, attempts `[clean]`, expiry `9007199254740991`, code `REVIEW_IMPORT_UNCONFIRMED`.
- Exact selected GLB SHA: **`c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911`**.
- `receiverJobId` and a result job UUID are absent. No GLB bytes, selection names, origins, token or other browser storage were exported.

See [actual projected Chrome metadata](evidence/p03-1-primary-final/chrome-readonly.json).

## Actual Receiver state

A fresh OS check identified the listener as primary Maya PID82988. The owner executed one prepared read-only inspector of the already-loaded Receiver; it performed no Maya scene queries or lifecycle calls. PID agrees with the OS listener; HTTP thread is alive. Receiver busy=false, pending_receiver=false, uploads=[], queue=0, ready=0, active receiving/queued/importing jobs=0.

There are two Receiver job entries:

| Receiver UUID | State | Available identity |
|---|---|---|
| `66786171-2b16-4820-b98d-6273880b8484` | done / CLEAN_PASS | Historical source SHA `2652c3a93ba6933c5fffb411d1eb2fc34a402d1e9a173278b125e2ee1743a014`, session `724c794f-b5d6-455c-a38a-471b119ccf25`; **does not match** protected Review |
| `7a752723-8d58-4215-84b5-497748342e05` | error | Payload SHA and Review provenance absent; **cannot be exactly bound** to the protected Review |

An exact-ID/SHA search of existing Mesh Scout QA evidence found the historical error job but no record binding the protected session or its SHA. No broad Chrome-profile scrape or raw CDP was used. Receiver idleness alone does not establish the outcome of this particular Review. See [Receiver metadata](evidence/p03-1-primary-final/receiver-readonly.json) and [classification](evidence/p03-1-primary-final/classification.json).

## Single blocker and disposition

**Missing exact outcome identity:** protected Review `fc90f416…` has no Receiver UUID; the error job has no session/SHA. There is no matching terminal receipt or proven pre-I/O failure for this Review. The historical successful cube and the mere absence of active uploads cannot supply that missing binding.

This is FRIDAY's explicit **Case C / PROTECTED_UNKNOWN**, rather than a stale presentation string. `SAFE_QUIESCENT_FOR_UPDATE` was not granted. Consequently no `directStatus` cleanup, IDB mutation/expiry override, hidden retry, force-cancel or new Send occurred. Installation was stopped before Off/Reload or file replacement. An audited exact job/session/outcome binding is required; do not request installation permission again or treat this report as permission to discard the unknown record.

## Prepared installation remains intact

The accepted six-file candidate and fresh private backup remain SHA-verified. The requested same-parent staging / `ReplaceFileW` method passed a fresh bounded test on copies: six-file forward update, exact metadata/ACL rollback, recovery after OS-success-before-journal and untouched-neighbor preservation. See [atomic test](evidence/p03-1-primary-final/atomic-scratch.json). No working ACL was changed and no extra filesystem grants were requested.

Final read-only guard confirms all34 installed files and ACL, plus14 protected Maya/userSetup/pairing files, unchanged. P03.1 is **prepared, NOT INSTALLED**. Neither Preview alias nor primary Maya Send was tested on a purported new installation; no GUI/primary import PASS is claimed. FORGE, Receiver, Maya scene and other components remain untouched. PR #26 remains Draft; no merge/public release.
