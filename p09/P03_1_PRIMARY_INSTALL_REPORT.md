# P03.1 · Preserving installation and historical import HOLD

Authority: [FRIDAY6670227162](https://github.com/VladChok/mesh-scout/pull/26#issuecomment-6670227162). This supersedes the earlier Case-C installation block without resolving the historical import. Draft PR26 remains unmerged.

**Overall acceptance: BLOCKED_WITH_EVIDENCE. The code installation and state-preservation gates passed; primary UI acceptance remains UI_NOT_VERIFIED, and new imports remain explicitly HOLD.**

## Separate verdicts

- **Six-file installation: PASS**, completed 2026-11-05 22:18:39 UTC.
- **Post-activation state: PASS_EXACT_PROTECTED_STATE**; primary popup/viewer **UI_NOT_VERIFIED**. No `P03_1_INSTALLED_UI_PASS_WITH_LIMITS` claim is made without actual UI evidence.
- **P03_1_IMPORT_GATE=HOLD_PROTECTED_UNKNOWN**. No new Send, Clean/Raw E2E, cancellation, TTL override or live archival.

## Actual installation

Exact accepted product pin: `67da3fd87e1903c0b35457a0978b94ca756cecae`. The owner disabled only Mesh Scout; native Chrome accessibility independently showed the exact extension identity, expected installed root and Off immediately before replacement. On resumption no apply journal existed; a read-only prewrite gate rejected the aged Off proof. After fresh observation and retention of the old proof, the full original-file guards passed and the bounded install completed with one six-entry journal. No file replacement was blindly repeated.

Six same-parent `ReplaceFileW` replacements verified candidate SHA and original ACL after each write. All six journal entries are VERIFIED. The remaining28 extension files retained full snapshots and file identities;14 protected Maya/userSetup/pairing files remained exact. Parent/nested directory security and directory sets were unchanged, with no leftover staging/reparse objects. No fresh filesystem grant or ACL repair was used.

| File | Installed SHA-256 |
|---|---|
| direct-bridge.js | 44120657b8fc59d7449891c2d61239a4aef888952ad9bae23f70cd9d4db9d5a3 |
| direct-popup.js | 809a5a1af798e88ade01e163ae53f177ebe50759e62d2a7e6d3ff95d9e806fa0 |
| popup.html | a87eb7cb63d6e8cb4acce0ae8eb13d832db46a6c6350cd068a46995bf88d635a |
| popup.js | 27695b0261a794928369176485b1c3d803e673c430753e501dfc8d7b03f802e6 |
| review-controller.js | 2d9b340fad8d09a576591101c23e8bd1577f68aa64f92de33e8c0784e7cb7470 |
| review-store.js | f47c3072ea04d47d6cbda8d21a3c6dcbc0eea5fb275c5409054adf86f661f536 |

Independent reviewer checked the installed files directly at22:19:38 UTC: [postinstall proof](evidence/p03-1-preserve-install/independent-postinstall.json). This is independent filesystem evidence, not an inferred GUI/import result. [Installer result](evidence/p03-1-preserve-install/installed.json).

## Complete private state and rollback

The complete current Review database and relevant `directStatus` were exported to an owner-private3339-byte snapshot. Owner-Console-computed body SHA matches saved bytes. Original row identities, own-property/undefined distinctions, schema, keys and indexes were included. Actual stored state contains one session and zero chunks; `bytes` is present with value undefined. **The historical GLB is already absent; this backup does not reconstruct it.**

| Evidence | SHA-256 |
|---|---|
| Private complete snapshot file | 4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b |
| Complete typed database graph | bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de |
| Protected whole row | 9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645 |
| Original directStatus envelope | 6ccc2298a47ab27d364f2ee2129ebcc188b90a48d05fac0aa7f553da919f59b3 |
| Own local settings | 3b5600fae302fce55b35e34d363b7e4539ed14e6f09d5cec8dff114daacb71c8 |

[Backup binding](evidence/p03-1-preserve-install/complete-state-backup.json). Raw database/status backup, local paths, source origins, secrets and payloads stay private. Previous P02/P03 backups were retained.

A real disposable Chrome156 restored the complete actual data shape with exact database/status hashes. Accepted candidate STATUS/GET/RESUME/START neither consumed nor mutated the protected row; RESUME returned HOLD and START returned REVIEW_BUSY. No native permission, network fetch or Send was available in that profile. Clone-only modeled loss of volatile status was restored exactly under writer quiescence. This is **not** a native atomic status CAS, nor a proven browser debug reload lifecycle: the debug adapter reload test was not verified. [Clone proof](evidence/p03-1-preserve-install/clone-restore.json).

Chrome clears `storage.session` on extension disable/update/reload ([official documentation](https://developer.chrome.com/docs/extensions/reference/api/storage#session)). The approved post-On method checks exact database/row/settings fingerprints and no capture/Preview/transfer, restores only an absent original `directStatus`, then verifies its exact hash. It never clears a status or overwrites a different/new status. Any drift stops without repair. Post-On observation is recorded separately below.

The initial backup sink served export source with an ephemeral nonce over localhost. That sink was stopped; this backup's integrity was independently bound by the owner's Console-computed full-file SHA. This is a compensating check for this run, not approval to reuse an unauthenticated nonce-serving design. A failed `eval` attempt was blocked by Chrome CSP; no policy was relaxed or bypassed. Later Console direct paste performed the backup successfully.

File rollback was previously proven on copies: exact originals/security, six forward replacements, partial-failure recovery and untouched neighbors. The private originals remain SHA-verified. Live rollback is guarded recovery only, never an automatic response to an unrelated UI warning.

## Receiver and historical session

Fresh prewrite evidence: primary Maya PID82988 matched the OS listener17556; HTTP thread alive, busy=false, pending=false, uploads=[], queue=0, ready=0; only terminal historical entries. Native Maya and scene were neither inspected nor changed by the installer. The pre-Off browser proof showed DirectBridge idle and no reported capture/Preview; that earlier detector did not include the subsequently hardened Basic `armed` check. Actual extension Off was the strong current writer-quiescence boundary. Post-On uses the hardened detector and fails closed on unknown capture statuses.

Protected session `fc90f416-1e6f-4eb9-a528-48b7774ccc6f` remains `unconfirmed`, attempts `[clean]`, source SHA `c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911`, without a correlatable Receiver UUID. Its terminal result remains UNKNOWN. The existing successful cube has a different identity; the sole historical error lacks provenance. Neither is guessed to resolve this session. No further UUID search was performed.

## Post-On state and installed UI

The owner activated only Mesh Scout. Fresh native Chrome accessibility confirmed On, expected extension ID and installed root. The owner then executed the reviewed hardened checker in the extension's own worker Console. At Unix1793917511.491 the complete database, whole protected row and local settings hashes exactly matched the pre-Off backup. DirectBridge was idle, active capture/Preview count0, sessions1, chunks0, IDB mutations0.

Chrome had cleared volatile `directStatus`. Under the checked quiescent boundary the script restored only that absent value to the exact original hash; `restored_only_absent_directStatus=true`. The old warning was retained, not dismissed or reclassified. This operation wrote only the absent session-status envelope; there was no IndexedDB write, local-settings/pairing change, retry or inferred receipt. [Actual post-On result](evidence/p03-1-preserve-install/post-on-preserve.json). This is owner-executed Console evidence, not a separate direct runtime observation by the reviewer.

Primary popup and both Preview aliases are **UI_NOT_VERIFIED**. The owner reported opening the popup; the native observation after returning to the chat did not show it or establish the installed popup contents. A persistent installed `popup.html` page was requested as a simpler alternative. Before it could be observed, the GUI tool reported the owner's physical Escape. All further computer use stopped; no GUI action followed Escape. No actual primary popup screenshot or viewer UI acceptance is claimed. [UI boundary](evidence/p03-1-preserve-install/installed-ui-boundary.json).

New Maya-mode viewer sessions remain blocked by the protected Review. Candidate no-consume behavior is proven on the clone, not falsely represented as new primary viewer testing. The accepted source UI/GPU/native/Windows CI results remain historical source qualification; they do not substitute for this missing installed UI check. No new Clean/Raw E2E was attempted.

## Source-only one-session recovery preparation

**ISOLATED_PROTOTYPE_TEST_PASS / FUTURE_LIVE_GATE_B_HOLD.** The [source-only experiment](experiments/p031_single_session_archive/README.md) authenticates the exact complete private backup, hard-fences itself to fresh clone database names and targets only the exact old UUID/SHA/phase/whole-row identity. It cannot open the production database name. No changes were made to the accepted six-file product payload.

The forward transition uses a bounded readwrite transaction across both existing stores and full-state CAS; it replaces the exact row with an identifiable `UNRESOLVED_HISTORICAL_IMPORT` tombstone, retaining linked chunks and appending audit evidence. It does not label the attempt done/cancelled/expired. A separately pinned valid tombstone/witness is nonblocking and non-GC **only in the experimental policy**. Old-ID confirm/chunk/cancel/replay/create remain denied. Forged or changed evidence remains blocking. The installed production controller still blocks these experimental phases; a live quarantine alone would **not** unlock P03.1.

Reverse CAS requires the exact post-archive database and status boundary. It restores the original row and chunks while retaining two audit rows. Thus original row SHA, attempts, unconfirmed phase and non-retry behavior are restored; the final whole DB intentionally differs by append-only audit history. New work, foreign/chunk drift or status drift refuse restoration rather than overwriting newer state. No cross-API atomic CAS between IndexedDB and session storage is claimed; precommit drift aborts, postcommit drift yields HOLD and cannot grant new-work admission or automatic recovery.

Real headless Chrome156 on Windows passed **11 test groups** against a true data-shape clone: exact original backup/restore, row/chunk/foreign state changes, forged pins and witnesses, old-ID reuse, unrelated new identity, new-work reverse HOLD, orphan-chunk admission guard, before/pre/postcommit status changes, primary-name hard fence and synthetic binary/typed/undefined distinctions. [Results](experiments/p031_single_session_archive/TEST_RESULTS.json) · [frozen SHA manifest](experiments/p031_single_session_archive/FROZEN_FILES_SHA256.json). Final core SHA `75b1b0ebe9a795dab1594c547ec99249bc0a653cfaa7618747ea2a3beb30510f`; test result SHA `43b2ab46eed133439f892af1abe7eed88bb222335acddcf54b17467467daa644`.

Independent review found and corrected narrow admission issues: audit witnesses must not misidentify unrelated new IDs, a failed postcommit boundary cannot issue a nonblocking grant, and one-new-work admission must compare the entire post-archive database including orphan chunks. [Final frozen review](evidence/p03-1-preserve-install/archive-prototype-independent-review.json): **PASS_ISOLATED_ARCHIVE_PROTOTYPE_PREPARATION_LIVE_GATE_B_HOLD**. The reviewer independently checked source/evidence and did not rerun the browser. This is **source preparation, NOT DEPLOYABLE live recovery**: production policy wiring, authenticated caller/pin acquisition, a trusted operational entry point and fresh enforced quiescence still require a concrete future candidate and review. The synthetic test bypass must never be exposed in live recovery. No live archival is authorized or applied. No visible GUI/primary browser/DCC activity occurred during the isolated headless tests.

## Next gate

The installation approval is consumed; do not request it again. The exact next unlock step is **FRIDAY review of the isolated archive experiment, then preparation of narrowly validated product policy/operational wiring and a separate owner Gate-B approval for only the old session**. Current installed unknown-phase blocking must not be generically weakened. The clone-only prototype must not be copied into the live worker or used as an already approved mutation command.

Import remains HOLD until that separately approved exact one-session archival/reconciliation operation. It must preserve identifiable private `UNRESOLVED_HISTORICAL_IMPORT` evidence, forbid retry of the old attempt, reject state drift and prove reversible restoration. Only after a fresh idle Receiver check and separate owner approval may one **new**, distinct Review be started in an acknowledged disposable Maya scene. Do not repeat the old GLB or infer delivery/rollback. GUI work additionally waits for new explicit permission after Escape; no further user Console commands or test sends are requested in this handoff.

Product source remains byte-identical to the accepted candidate; existing [Windows source CI qualification](https://github.com/VladChok/mesh-scout/actions/runs/42101178100) is retained rather than relabelled as new primary QA. Only the bounded archive prototype received new isolated tests. The normal push-triggered source workflow remains enabled; its checks do not supply missing primary UI or live-archive acceptance.

No Maya/Receiver/FORGE changes, model Send, installer, broad duplicate research, merge or public release occurred. The temporary preservation-script server was stopped after the post-On proof; private backups and prior P02/P03 backups remain intact. GUI stays stopped after Escape.
