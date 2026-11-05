# P03.1 · Historical-session recovery and independent Download QA

Date: 2026-11-06 (Asia/Krasnoyarsk). Source-only task under [FRIDAY6671406035](https://github.com/VladChok/mesh-scout/pull/26#issuecomment-6671406035) and [urgent clarification6671518000](https://github.com/VladChok/mesh-scout/pull/26#issuecomment-6671518000). New narrowly stacked candidate on accepted P03.1 `99b47ab5e66361fff2c77ffb7143ba7fe0da8e57`; installed P03.1 is not reinstalled or patched by this task.

## Verdicts

- **DOWNLOAD_ONLY_PREVIEW_AVAILABLE_SOURCE_QA** on the owned textured-cube fixture in real isolated Chrome156 / NVIDIA RTX4070TiSUPER, with the genuine protected Review present.
- **READY_FOR_OWNER_SINGLE_SESSION_ARCHIVE_APPROVAL**. No live archival or new primary Maya Send is authorized or performed.
- **PRIMARY_UI=NOT_RETESTED_AFTER_ESCAPE**. All new browser work is headless, in owner-private disposable profiles. No primary Chrome GUI operation follows Escape.

## Working Download path in the installed P03.1

The existing candidate's legacy fallback works independently of the historical Review block:

1. Select recipient **Blender** in Mesh Scout; this selects a preview route, not an import.
2. Open **Дополнительные инструменты → Режимы WebGL-захвата → Предпросмотр GLB**.
3. Select meshes in the existing WebGL Ripper viewer and use **Download**. Do not click any DCC Send.

This path was verified on an exact Git99b47ab source copy in isolated Chrome, with the genuine one-row/zero-chunk database restored from the private snapshot. A deliberately attempted Maya Review start returned HOLD. Switching the disposable popup to Blender then using Advanced Preview produced one real GLB download. The legacy viewer contained **no Maya action**. Native Messaging was removed from the disposable manifest and every worker fetch was fenced/observed: zero DCC/network attempts. This is actual source-fixture proof; it is not a claim about every WebGL site or a new primary profile test.

The protected DB SHA stayed `bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de`; directStatus stayed `6ccc2298a47ab27d364f2ee2129ebcc188b90a48d05fac0aa7f553da919f59b3`. No Review row was added/removed and no Maya/Blender job was created.

## Minimal popup candidate

The new source adds a separate secondary **Смотреть / Скачать GLB** button. It invokes only existing `RIPPER_TRIGGER {action:'preview'}`, without changing the DCC target or creating a P03 Review claim. Its status has its own DOM region and cannot overwrite Maya HOLD. Existing Maya Preview routing and protected-state policy remain separate. Basic/disabled/unsupported-page gating is preserved; no Ripper vendor code is modified.

The new path passed the same genuine-clone GPU/download test while the recipient stayed Maya and its HOLD remained visible. A future authenticated archival may change only the presentation of its exactly bound historical status: a worker-curated `historicalArchived && historicalNoticeAllowed` flag is required, with idle state/no active job. Different or new errors remain visible. No status is cleared or generically reset.

UI reference lock: current popup layout, teal secondary-button style, typography and controls remain the product target. FRIDAY's required distinction between Download and Maya HOLD owns the new labels; the Refero copywriting guide's action/object and factual-error rules informed only this small state-copy change. No visual redesign or repeated external design research was performed.

## Download artifact checks

The independently decoded GLB contains one mesh,12triangles/36indices,24position/normal/UV rows representing8unique cube positions. Across all36 authored corners, position/normal error=0 and UV error≈1.12e-8. One embedded4×4 PNG matched every authored pixel after the existing flip convention, SHA `f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79`. The legacy preview intentionally grounds its export toY=0; that source-derived translation was accounted for and is not a Clean Maya result.

Baseline downloaded GLB SHA `fd6ef78c91defae68e3c177934c07c378766212db4978b472a4f7022253ffc41`; initial three-file UI overlay SHA `52cde87263a85ed7d8dab3b026157256d5b330035490cb943c76818ae9a321bc`. Different authored loopback origins/metadata mean these two whole GLBs are not claimed identical. Final full-candidate evidence is recorded below.

Harness corrections are disclosed: initial relative CDP extension path prevented loading, a subsequent navigation wait used a destroyed document, and the initial positional oracle omitted legacy grounding. These were QA harness corrections; none was classified as a Ripper defect. Failed private runs remain retained and are not PASS evidence.



## Backend/candidate scope

This section describes the concrete source candidate, not a live operation. Installed P03.1, the protected original record, primary Chrome, Maya, Receiver, pairing, Native Messaging, ACLs and FORGE were not modified. After Escape all browser work was **isolated HEADLESS**. Final acceptance is consolidated by ORCHESTRATOR with the independent review and Windows CI; the worker exact-Git recovery rehearsal is now PASS.

Runtime recovery cohort: `858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619` (SHA-256 of `recovery-cohort.json`). Its eight mandatory files are background, Review store/controller, recovery codec/core/UI, trusted HTML and read-only Python probe. The complete future deployment is **12 files**: those eight, `recovery-cohort.json`, `popup.html`, `popup.js`, `direct-popup.js`. Six replace existing extension files; six are new. All other extension neighbors and all protected Maya/native files remain outside this candidate deployment. Runtime hashes are strict raw-byte hashes; a CRLF-rewritten checkout must not be passed off as the approved Git-blob package.

## Exact authority and durable policy

Only `chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi/recovery.html` can request recovery. The service worker verifies the sender's Chrome document ID against its live extension TAB context and claimed tab ID. The static packaged UI requires an actual trusted gesture, exact target phrase and a separate no-restart/no-other-client quiescence acknowledgement. MAIN, content scripts, Review Start and other extension pages receive no archive authority. `runtime.getContexts` is supported by the existing minimum Chrome version; no new permission is requested. [Chrome runtime API](https://developer.chrome.com/docs/extensions/reference/api/runtime#method-getContexts).

The only target is `fc90f416-1e6f-4eb9-a528-48b7774ccc6f`, declared payload SHA `c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911`, original phase `unconfirmed`, attempt `[clean]`. Original source GLB and receiver job identity remain missing; no result is inferred.

The original owner-private backup is authenticated by exact 3339-byte body SHA `4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b`, original DB SHA `bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de`, row SHA `9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645`, forensic status SHA `6ccc2298a47ab27d364f2ee2129ebcc188b90a48d05fac0aa7f553da919f59b3`. The original backup is not rewritten. Its full typed original evidence is also retained privately in the extension-origin evidence record, never in UI text or public logs.

No schema migration is needed: signed control/evidence/audit records use the existing sessions store. HMAC authority uses the existing persisted pairing key with distinct record/idle domains, without writing, exporting, resetting or rotating that key. Lost/rotated pairing fails closed; no automatic re-signing occurs. The exact original row becomes an authenticated `archived_unresolved` / `UNRESOLVED_HISTORICAL_IMPORT` tombstone, never done/cancelled/expired. Forensic records have a separate validated non-GC class; malformed records and every other unknown/protected Review remain blocking.

The prepared maintenance intent is durable before health checks. All extension DCC commands and actual Basic/Ripper capture commands are serialized against it. A SW-owned capture latch is persisted before arm and is not released by MAIN status or Clear: trusted Stop plus Chrome navigation completion (or closing that tab) is required before recovery preparation. Persisted capture state restoration is awaited before any idle decision.

A single IDB transaction validates exact original/full prepared state and writes the tombstone, audit and pending control. Only successful post-checks grant signed active state. Interrupted pending states never auto-activate or resend. A fresh trusted operator can abort untouched prepared intent without Receiver I/O. Restore preparation and postcommit-pending finalization survive real browser restart through explicit fresh owner actions and exact projection checks. Successful restore releases only maintenance, restores the exact original unconfirmed row, retains archive/restore audit and still forbids all old-ID operations. It is not a whole-DB rollback or a successful/cancelled import.

Every new distinct Review is admitted atomically with an irreversible signed work epoch. Legacy native attempts record that work occurred before potential I/O; that marker is not a terminal receipt. Restore permanently refuses after such work, including after normal Review GC. Normal historical authorization IDs are pruned with disposed normal sessions; 132 sequential cycles were tested without a 128-session lifetime cap. No forensic record is pruned. There is no generic clear/reset endpoint.

## Receiver and status limits

The existing authenticated `/v1/health` has no queue, upload count or PID fields. The candidate does **not** pretend it does. A separate frozen owner-executed read-only probe reads the already-loaded Maya module, Receiver queues/uploads/job states, ready/busy state, timer ownership presence and thread state; it reads Windows process creation and verifies that process owns the loopback listener. Unknown job statuses are not idle. It imports no Bridge, starts/reloads nothing and changes no scene or pairing. It creates a new signed private output file, never overwriting an existing file. The probe checks its own source SHA from the candidate challenge.

The signed idle snapshot binds nonce, operation, candidate/probe SHA, exact target/backup/row/DB/forensic status, separately bound **current** status, PID/creation/port/origin and zero activity. It expires after 15 seconds; future/unsafe/extra fields are rejected. Health is a separate bounded authenticated fixed-loopback request with no bootstrap/retry/config write. This is a point-in-time observation, **not a Receiver lease**. Health cannot prove same-instance continuity across a same-key restart, nor exclude privileged external clients. The operator must explicitly guarantee no restart and no other clients through completion; otherwise HOLD.

There is no joint atomic transaction with storage.session or Receiver state. Cold extension/browser lifecycle may remove volatile directStatus. The old 6ccc status remains forensic evidence; a fresh operator challenge binds the exact current envelope, including true property absence. Subsequent drift causes HOLD without status clear/rehydration. A history notice may replace presentation only for the unchanged original status or bound own-property absence, with valid active archive and no later work. An unrelated present error/receipt is never hidden.

## Bounded evidence so far

- All current JavaScript P09 tests: **83 PASS**.
- Python probe tests: **3 PASS**: actual own-process Windows creation-time API, own ephemeral listener PID (not port17556), Python/JS signing vector, unknown Receiver status rejection (within three grouped cases).
- Final production candidate headless rehearsal: **19 grouped checks PASS** using exact Git blobs at `a06a242fd3634ace53dff19d692c495a9658607b`; all eight critical runtime file hashes equal the frozen recovery cohort. It uses the exact private original state and real Chrome IDB/runtime/trusted UI, actual browser process restarts, status drift, forged witness, orphan/foreign delta, concurrent work, replay denial, 132 GC cycles and explicit restore/finalization paths.
- Receiver health and idle signatures in that rehearsal are explicitly **TEST STUBS, NOT actual Maya/Receiver idle QA**. No model import or real receiver request occurred.
- The original private backup and profiles/challenges/attestations are excluded from public evidence; only hashes, safe counters and source-rehearsal screenshots may be published.

## Worker final exact-Git evidence

- [Headless recovery report](evidence/p031-historical-recovery/headless-recovery.json): 19 PASS groups, genuine private-profile browser process restarts, production background/store/controller/operator UI; no actual Maya or Receiver execution.
- [Exact Git cohort](evidence/p031-historical-recovery/exact-git-cohort.json): 40 Git payload files copied, all eight critical files byte-identical to runtime pins. Only the disposable QA manifest removes Native Messaging and host permissions. Health is intercepted in service-worker test memory, never by modifying frozen product code.
- [Trusted operator source-rehearsal screenshot](evidence/p031-historical-recovery/trusted-operator-source-rehearsal.png): isolated headless test UI only, not primary Chrome acceptance.
- One harness-only environment issue occurred before Chrome launch: Windows PowerShell 5 could not autoload its ACL module under the inherited Codex module path. The harness selects the available PowerShell 7 host and re-verifies protected owner+SYSTEM-only ACLs; no ACLs were weakened and no product bytes changed.
- Focused source tests remain 83 Node PASS / 3 Python PASS. Windows process creation and listener-owner API checks used only the test process and its own ephemeral socket. The signed idle fixture PID/queue values in Chrome are explicit test data.

## Future operator flow

Concrete owner flow is the trusted `recovery.html`: choose the authenticated private backup, Prepare, save its challenge, use the frozen probe manually to write a new owner-private attestation, upload it within 15 seconds, tick `#quiescence`, enter the exact displayed `ARCHIVE <UUID> <SHA>` and click once. There is no imaginary ready command or automatic live operation in this report. No current owner GO for live archive has been inferred.



## Final candidate, exact-Git evidence and independent review

Product candidate: **`a06a242fd3634ace53dff19d692c495a9658607b`**, runtime cohort SHA **`858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619`**. [Exact12-file deployment manifest](evidence/p031-historical-recovery/deployment-cohort.json) records six replacements/six additions; no current deployment occurred. Scoped root `.gitattributes` ensures only these12 text files retain identical LF bytes on Windows. Independent Git checkout-filter checks under `autocrlf=true`/`eol=crlf` reproduced all12 original hashes; no runtime byte was changed by this packaging rule.

- [19 actual isolated Chrome runtime/IDB checks](evidence/p031-historical-recovery/headless-recovery.json), [all40 Git payload bytes and QA changes](evidence/p031-historical-recovery/exact-git-cohort.json): only the disposable manifest changes. Source health/idle are signed TEST STUBS, never current Maya.
- [Final full-candidate Download](evidence/p031-historical-recovery/download/download-final/report.json): one real GPU/GLB download, no Maya viewer action, no Review mutation; DB/status stay exactly original. GLB SHA `78bede06ffdfe2d7a2697a7592ddca36e366536a91d44d3494154cbadbc72cd3`.
- [Full candidate recovery → new GPU selection STAGED](evidence/p031-historical-recovery/download/new-review-staged/report.json): real trusted operator UI on exact clone, signed idle/health TEST STUB, then actual popup/controller/Ripper capture with a distinct new session. Selected cube reached the existing confirmation UI; Clean enabled, Raw acknowledgement required. Neither confirmation was clicked; actual DCC upload requests=0. Prepared GLB SHA `2904cf532ec46b5599971f3753c965cc4df24e5b7bcad682adbaa6e4091b44cb`, same authored PNG `f43c1424…`. This proves source admission/staging, not a new actual Maya import.
- [Independent final source review](evidence/p031-historical-recovery/review/P031_RECOVERY_FINAL_INDEPENDENT_REVIEW.json): PASS with explicit live limits, all7 concrete findings resolved. Reviewer independently decoded both final GLBs/PNG and checked the source/byte cohort. No primary GUI action was used.
- [Ending installed guard](evidence/p031-historical-recovery/review/P031_ENDING_INSTALLED_PRESERVATION.json): all34 installed file SHA/security/FileIDs, parent/nested security and14 protected snapshots unchanged. Original-owner non-admin read-only check; no new filesystem grant or working ACL change. Working Review IndexedDB was not opened or mutated by this task.

The Download/staging harness uses a passive in-memory message observer and a worker fetch fence; package-file reads remain real, health is explicitly mocked, all other worker network is blocked. Native Messaging is removed in the disposable manifest. An exploratory staging run that prepended instrumentation to background.js correctly failed the candidate's own byte guard; the harness was corrected to leave every runtime file unmodified. This was not a product-code bypass. All final critical files match the exact reviewed Git bytes. Raw snapshots, profiles, nonces, signed attestations and private paths are excluded from published evidence.

Screenshots are actual **headless source QA**, not primary installed UI:

![Download remains separate from Maya HOLD](evidence/p031-historical-recovery/download/download-final/dual-status.png)

![New source Review reaches Clean/Raw confirmation without Send](evidence/p031-historical-recovery/download/new-review-staged/new-staged-Clean-Raw-no-Send.png)

## Windows CI and final disposition

**Windows CI PASS** on qualification head `e15680ae982bea10d2ac8d35d24cb8c477a04017`: [run42130470886](https://github.com/VladChok/mesh-scout/actions/runs/42130470886), [machine-readable result](evidence/p031-historical-recovery/windows-ci.json). This head contains the exact reviewed12 product hashes plus final test harness/packaging/evidence. Final report-only updates preserve all source/test/workflow bytes and skip a duplicate CI run; this is source qualification, not a claim that a later documentation-only HEAD was separately executed. [GitHub skip-run semantics](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs). The existing source-only Windows workflow is enabled for this narrow stacked branch; no new infrastructure or repeated Ripper/Maya research was created. Local83 Node /3 Python, independent5 Node, real-GPU checks and exact19-group Chrome rehearsal passed. The workflow also passed normal legacy/native/installer **build-only/source** checks; no installer is run on the owner's computer.

**Working installation code remains unchanged:** last owner/FRIDAY state was P03.1 On/protected HOLD; it was not re-observed through primary GUI in this source task; no live archival, primary UI retest, Maya import, installer/uninstaller, restart/reload Bridge, pairing/native/settings change, FORGE edit, merge or public release. This report prepares a concrete gate; it does not execute it.

## Concise exact owner Gate-B statement

Windows CI and independent source review passed. The concrete separate request is:

> Разрешаю точечно обновить только12 файлов проверенного кандидата `a06a242fd3634ace53dff19d692c495a9658607b` по приложенному SHA-манифесту, runtime cohort `858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619`, с сохранением ACL, соседних файлов, pairing и настроек. Отдельно разрешаю GUI Chrome после Escape и один ручной read-only подписанный снимок открытой Maya. Разрешаю одно guarded-архивирование **только** сессии `fc90f416-1e6f-4eb9-a528-48b7774ccc6f`, SHA модели `c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911`, phase `unconfirmed`, attempts `[clean]`, при точном совпадении исходного backup `4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b`, DB `bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de`, row `9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645`, текущего status-envelope и свежей signed idle-проверки. До завершения операции Maya/Receiver не перезапускаются, другие клиенты ничего не отправляют. Оригинальное неизвестное состояние и audit сохраняются; ошибка/неизвестный результат = HOLD без повтора. Это **не** разрешение повторять старую модель, отправлять новую модель, запускать installer/uninstaller, перезапускать Bridge, делать merge/release или менять FORGE. Restore — отдельное явное решение и запрещён после новой работы/дрейфа.

Before any future Prepare, close/stop earlier captures using trusted **Остановить** and wait for that tab's navigation to complete (or close the capture tab). Merely closing the viewer does not release the SW-owned capture latch. Obtain the owner-private input/probe fresh within the actual operation; no real Maya idle signature has been collected by this source task. The current live record remains protected until this separate exact approval and fresh guards succeed.
