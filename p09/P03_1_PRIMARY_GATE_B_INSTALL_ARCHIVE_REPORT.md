# P03.1 PRIMARY GATE B — install and archive execution

**BLOCKED_WITH_EVIDENCE.** The approved twelve-file cold update passed actual primary-install and independent checks. Mesh Scout is enabled. The owner-operated archive page reached HOLD; archival and a new Preview are not accepted. No automatic retry, model Send, Bridge lifecycle operation, scene change, installer, merge or release was performed.

Execution date: 2026-11-06, owner timezone Asia/Krasnoyarsk (+07). Authority: [FRIDAY Gate B / owner GO](https://github.com/VladChok/mesh-scout/pull/27#issuecomment-6672603975). Target remains Draft PR #27, branch `codex/p03-1-historical-recovery`.

| Required result | Actual status |
|---|---|
| `12_FILE_INSTALL` | **PASS** |
| `SINGLE_SESSION_ARCHIVE` | **HOLD — owner readonly status shows `prepared`; whole-DB audit not yet reconciled** |
| `PRIMARY_UI` | **NOT_VERIFIED** for completed recovery/new Preview; extension On and recovery-page rendering are observed |
| `PRIMARY_MAYA_CLEAN_RAW` | **NOT_RUN** |

## Installed cohort and preservation

Product commit `a06a242fd3634ace53dff19d692c495a9658607b`; runtime cohort SHA-256 `858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619`. The source/report HEAD before execution was `02b2de347a7f9ce6af8283fd4dfb00e34f7fb603`.

The original primary extension had34 files. Six existing files were replaced and six absent files added, resulting in40. All12 candidate hashes matched immutable Git bytes. Existing ACLs were preserved; the six new files inherited the expected original-parent security. All28 neighbors retained their full snapshots and FileIDs. The14 protected Maya/userSetup/pairing/native-related files retained their snapshots. There was one installation journal, with exactly12 VERIFIED entries. The independent reviewer checked the actual installed tree, rather than relying on the updater's success message.

Fresh owner+SYSTEM-only backup covered all34 files, the candidate12 and the original3339-byte Review backup. Copy-only forward/rollback tests passed for six replacements/six additions, metadata/security restoration, collision refusal, and an untouched neighbor. No claim is made that rollback restores original FileIDs or that a multi-file filesystem update is power-loss atomic. Ambiguous filesystem failure would have left the extension Off, without retry or blind rollback; the actual installation completed successfully.

Installation completed at07:40:16 +07; independent actual-tree verification completed at07:40:55 +07. Actual Chrome accessibility state verified Off, the exact extension ID and root, and no active extension views before writing. After owner activation it verified On, enabled, matching root/ID, and a service worker. Only Mesh Scout was toggled.

See [twelve-file SHA manifest](evidence/p031-primary-gate-b/install12-sha-manifest.json), [updater result](evidence/p031-primary-gate-b/installed.json), [copy-only rollback](evidence/p031-primary-gate-b/scratch.json), and [independent actual40 check](evidence/p031-primary-gate-b/independent-install.json).

## Fresh browser and Receiver evidence

The real owner-operated Chrome exporter used a readonly IndexedDB transaction, refused schema upgrades, exported both stores with typed values/keys/schema, and recomputed graph hashes offline. Before update, DB SHA was `bed0b826278f80fb9399000cc7538514461546eeb8eda8d1f27360485bcae9de` and the protected row SHA was `9554f71e5dc9af39acaceee14c83767ec78d159511b7c33561e7c03e98baf645`. No capture/Preview or bridge activity was found. Settings SHA was `3b5600fae302fce55b35e34d363b7e4539ed14e6f09d5cec8dff114daacb71c8`.

The fresh current status envelope SHA was `f3f80722292bb4644c5934759b5c5d732cec771b57178b2bd2809163984fdb32`, and fresh full-export body SHA was `a94555f759ffc42db0dde390765f5d0e42c10818d4a5bc30f4e8643932db929c`. The immutable historical body `4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b` and historical status `6ccc2298a47ab27d364f2ee2129ebcc188b90a48d05fac0aa7f553da919f59b3` were retained as evidence, without resetting the current status to match history. Raw browser exports remain private.

The real owner-run Gate1 inspector read only already-loaded Receiver state. PID82988 owned the sole loopback listener17556. Uploads, queue, ready and active jobs were0; busy/pending werefalse; timer and HTTP thread weretrue. Process creation was pinned using native GetProcessTimes: `134383737983615319`.

An initial inspector rejected the same process because CIM datetime conversion produced `134383737983615310`, differing by nine100ns ticks (0.9microseconds). Independent Win32 and CIM queries established the precision mismatch. The inspector/updater guard was corrected to use the same native clock as the frozen signed probe; no process was restarted or silently rebaselined. The failed inspector performed no Receiver/scene/lifecycle action. See [precision reconciliation](evidence/p031-primary-gate-b/native-time-correction.json).

## Actual signed probe and stopped archive

The only approved target remained `fc90f416-1e6f-4eb9-a528-48b7774ccc6f`, payload SHA `c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911`, original phase `unconfirmed`, attempts `[clean]`. No search for an absent job UUID was repeated.

The owner supplied the challenge downloaded from the installed trusted recovery page. Its SHA was `2989af3040577f5e399a8405deecb43738f9266fd5ed9a3d58a93d681f146f4e`; all target, backup, DB/row, cohort/probe and current-status bindings matched. A private exact copy was retained. The generated one-shot wrapper checked exact PID/native creation, listener ownership, challenge bytes/expiry and installed probe SHA. It refused existing output or an earlier attempt marker before invoking the signer; an exclusive, fsynced attempt marker prevented a second signed probe.

One actual signed Receiver snapshot was created. Independent HMAC verification against unchanged protected pairing material passed, as did all challenge bindings. It recorded the same PID/listener and idle counters, timer/thread alive. This was a real Maya Receiver signature, not the TEST STUB used by earlier isolated source QA. Raw signature, nonce, challenge and pairing material are not published.

Attestation SHA: `71984ceaf1ae7d0a725007a9028392cb7dd9a66aacd7e2043c1449ace39a8287`. Its observedAt was `1793926510313`; the15-second signature window ended at `1793926525313`; the five-minute challenge ended at `1793926557696`. The signature was collected47.383seconds before challenge expiry. Both windows had expired when the owner-provided HOLD screenshot was investigated.

The screenshot shows `No file chosen` in the required attestation input, a disabled Apply button, and `HOLD · Результат неизвестен. Повтор заблокирован.` The UI uses that generic catch result for local file/JSON failures and unconfirmed transport outcomes. The screenshot alone does **not** establish whether a backend call or transaction occurred. Actual signing is proven; selection/upload/apply/commit are not. No repeat probe, Prepare, Apply, Abort or restore was executed.

After a requested readonly page reload, the owner supplied a second screenshot. The installed page reports `state: prepared`, original target/payload, `phase: unconfirmed`, `attempt: clean`, `reason: UNRESOLVED_HISTORICAL_IMPORT`, `hasNewWork: false`. This is actual owner-visible persisted status, not `active` or a successful archive. It does not substitute for a complete post-state export/HMAC reconciliation. No further owner operations are requested after this status was received.

![Owner-provided installed recovery HOLD](evidence/p031-primary-gate-b/owner-recovery-hold.png)

![Owner readonly page status: prepared](evidence/p031-primary-gate-b/owner-prepared-status.png)

## Tool and acceptance limits

The browser tool refused automated `chrome-extension:` navigation under its URL policy. It was not bypassed using native input, raw CDP, hidden-state evaluation or indirect commands. The owner opened and operated the actual recovery page manually. The resulting15-second file-selection/apply sequence was not completed with verifiable success.

No new Review was requested or deliberately created by this task after this HOLD; the whole-DB post-state remains pending. Creating a new Review would itself prohibit restore even without Send. No old-ID retry was attempted. A new primary Preview, selected-mesh admission and independent primary Download are not claimed PASS by this execution. Earlier isolated Download/source QA remains separate evidence. No tests/research were repeated to substitute for the missing primary result. The reviewed product cohort is unchanged, so the existing [Windows source CI PASS](https://github.com/VladChok/mesh-scout/actions/runs/42130470886) is retained; this evidence-only report does not claim a new product CI execution or a Maya Clean/Raw import.

The owner-visible persisted control is `prepared`. Under the frozen source, durable maintenance in `prepared`/`pending` blocks capture/native routes; expiry does not unlock them. Installation PASS therefore does not imply that primary Download or new Preview is currently usable. Complete forensic consistency of the persisted database remains to be reconciled.

## Exact next gate

Preserve the current Review state and all original/private evidence. Obtain one readonly whole-DB/current-status snapshot and independently verify control/evidence/archive/tombstone records and their HMAC/projections, without generic reset, job lookup or model Send. Distinguish `prepared`, `pending`, `active` and unknown honestly. A short page-status summary alone does not prove complete forensic consistency.

Do not renew the challenge, repeat the signed probe, retry Apply, Abort or restore under the exhausted/expired attempt. After the actual post-state is reconciled, FRIDAY/owner must define the next explicit recovery action. Keep the installed cohort, primary Maya/Receiver, pairing, settings and FORGE unchanged. Until then the final result is **BLOCKED_WITH_EVIDENCE**, with **installation PASS / archival HOLD**.

## Owner's final steering: remove manual countdown

The owner asked to automate the handshake and stop requiring timed inputs before going to sleep. No more manual steps are requested in this execution. The accepted source still needs a manual in-process Maya signature and a trusted UI file selection within15seconds; the installed implementation cannot honestly be described as automatic or usable yet.

FRIDAY's next source task should replace the human-timed handoff with one trusted recovery action that obtains the actual in-process signed idle witness, validates it and applies within the freshness bound. The user must not copy signatures, filenames or countdown commands. Preserve exact-target/full-backup/state-CAS/HMAC checks, no old retry, durable interruption handling, and honest success/HOLD. First reconcile the retained `prepared` state; qualify the automation in isolated Chrome/current-process Receiver tests before a new explicitly scoped adoption. Do not synthesize idle values, extend TTL to hide latency, weaken browser URL policy, or silently change the working Bridge to make the existing attempt pass. This report implements no new Receiver endpoint, lifecycle callback or live recovery workaround.
