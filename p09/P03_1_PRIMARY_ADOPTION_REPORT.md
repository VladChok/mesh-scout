# P03.1 · Primary adoption attempt

**BLOCKED_WITH_EVIDENCE — stopped before disabling the extension or replacing files.**

Owner approved installation in the current chat after source QA acceptance. This report records the fresh controlled-deployment attempt; it does not revoke P03.1 source acceptance or claim a completed primary installation.

## Completed preflight and backup

- Accepted candidate remains the six exact Git blobs from `67da3fd87e1903c0b35457a0978b94ca756cecae`, documented in [deployment-cohort.json](evidence/p03-1-unified-preview/deployment-cohort.json). Draft PR #26 HEAD at preflight was `e33255d55730c5b5de0540db3cd137dda2d8b141`.
- Actual Chrome registration resolves to the expected installed extension root and ID `phnlbpccdjaoiekeaideeabkmfjpmlmi`. All34 installed files match the accepted P03 SHA/ACL baseline. No SHA/ACL drift was found.
- Fresh private backup of all six originals and exact candidate copies created under the ordinary original-owner token, without administrator privileges. Backup access is restricted to owner/SYSTEM; all backup SHA values verified. Old backups retained.
- On fresh QA copies, the bounded existing-file write method passed six-file update/full rollback and injected partial-write recovery. Original bytes, ACL, file identities and rollback file times were verified; an untouched neighbor stayed unchanged. No installed staging or writes occurred.
- Fourteen protected files, including Maya scripts, userSetup and pairing file, were snapshotted and rechecked unchanged. No Maya lifecycle/scene action, Native Messaging/registry write, Send or installer occurred.
- Authenticated health at 2026-11-05T20:55:41Z returned200/running=true with review/Raw capabilities. Fresh OS listener17556 belonged to primary Maya PID82988. This is a transport check, not timer/main-thread or scene-idle proof.

See [backup/scratch results](evidence/p03-1-primary-adoption/prepared.json), [health](evidence/p03-1-primary-adoption/receiver-health.json), [final unchanged guard](evidence/p03-1-primary-adoption/blocked-final-preservation.json).

## Exact gate blocker

The owner opened the actual primary popup. Native Windows accessibility showed Maya2026/current WebGL scene and the old primary button «Предпросмотр → Maya». The visible send status was:

> Результат отправки не подтверждён · Повторная отправка заблокирована

This contradicts the required verified-idle condition. It is evidence of a visible unconfirmed-result warning, **not proof that Maya is currently importing**. The popup exposes neither its owning session nor receiver job identity. Trusted Chrome review/transfer state was not extracted, so a stale display and a protected unconfirmed session cannot safely be distinguished.

Read-only job-status checks confirm that the historical owned Clean job `66786171-2b16-4820-b98d-6273880b8484` is still done with matching SHA `2652c3a93ba6933c5fffb411d1eb2fc34a402d1e9a173278b125e2ee1743a014`. Its disk receipt dates to19:04:59Z. No newer saved receipt was found in the standard originals location. This cannot bind or resolve the current Chrome warning; an error before upload/commit, a pending job without a saved receipt or a stale status remain possible. Exact cause is **UNKNOWN**.

Neither a successful health response nor an unrelated old DONE receipt proves that the unknown operation may be cleared. No cancel, IDB/storage cleanup, fake rollback, retry, hot reload or Send was attempted.

## GUI limitations and remaining conditions

The minimized test window was restored through the bundled Windows Computer Use API. Automated input then reported unavailable coordinate geometry; graphics capture timed out, and a keyboard attempt detected concurrent user input. The owner performed only the requested popup-open step. The popup text was read through actual native accessibility. No screenshot or GUI PASS is claimed for this attempt.

Resume requires a bounded read-only observation of the trusted extension session/phase/actual receiver UUID and current receiver job/upload/queue state, followed by explicit reconciliation of any protected or unknown job. A terminal receipt must match the **same** job/session/payload; the old cube receipt is insufficient. Do not clear an unconfirmed row simply to enable installation. Once the original verified-idle condition holds, recheck the fresh file/ACL guard and backup, disable only Mesh Scout and continue the existing [six-file plan](docs/P03_1_CONTROLLED_PRIMARY_DEPLOYMENT_PLAN.md). Owner installation approval is already recorded; this is a missing runtime-evidence gate, not a request to approve installation again.

Final outcome: installed P03 remains enabled and unchanged; all34 SHA/ACL and fourteen protected-file guards pass. P03.1 remains prepared but **NOT INSTALLED**. Primary Maya and its scene were not changed. No merge, release or FORGE operation.
