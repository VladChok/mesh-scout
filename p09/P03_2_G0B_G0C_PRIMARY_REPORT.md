# P03.2 primary G0B / G0C report

**G0B_INSTALL_PASS / G0B_INSTALLED_PASS. G0C_VERDICT: HOLD_MISSING_VOLATILE_STATUS.**

2026-11-06, Asia/Krasnoyarsk. Owner-authorized exact four-file deployment and one read-only diagnostic: [FRIDAY #6681486164](https://github.com/VladChok/mesh-scout/pull/30#issuecomment-6681486164). Product remains `0a6f54113c3d76bf4bbe99fbc7219464b0e87f0b`; this publication changes documentation/evidence only.

The actual primary extension was updated once while visibly Off. Independent original-owner verification accepted all41 installed files. The owner then enabled only Mesh Scout and clicked the trusted recovery diagnostic once. Its real prepared snapshot is cryptographically verified, but the current volatile directStatus own-property is absent. FRIDAY explicitly requires HOLD for absent status after restart; **snapshot consistency is not operational recovery acceptance**. No status was restored and no archival or model Send ran.

## Installed cohort and preservation

Four-file cohort SHA-256 `6f364480588fef85fae4fc7e3e7625b14439b1f80e0d53d1b07740bc4a215ec5`; deployment manifest SHA-256 `70328a9abf1a5432404427e47d455c9089bd3922fbadfaebd8109816bf5383df`.

| Action | File | Installed SHA-256 |
|---|---|---|
| Replace | background.js | 7c7619416099428880400d41328fbd5a045bfb489f000c2967141418dd580430 |
| Replace | recovery-ui.js | a4d2ebd504ccd0defbbd030ef89afb54022a80ea2b692b5898eaf3cbbd30d6b9 |
| Replace | recovery.html | 3cda04ef51bd870e0376af624f95ce3dcf209874a1447bcbf349f43928d81342 |
| Create only absent | recovery-diagnostics.js | 59b82a098b234055e07fa506be5e2df7859c47b5f6c0f08890ff63c36fb28724 |

- Fresh40 bytes, metadata, SHA/ACL/FileIDs and closed root/nested security matched the accepted prior generation. Exact extension ID/root and Off/no active views were read from the primary Chrome Extensions UI; the owner confirmed conditional idle/Off.
- New owner+SYSTEM-only private full40 backup, candidate4 and manifest were verified. Existing3339-byte private forensic evidence remains unchanged; its body SHA is `4f2ff7585ac0b3c65db76cd2adf143b2c1dbb3c167a33f63cd3030939ddc495b`.
- Exact4 scratch forward/rollback PASS, including restored3 bytes/metadata/security, removal of the new file on copies, untouched neighbor FileID and refused new-file collision. Original FileID rollback and multi-file power-loss atomicity are not claimed.
- One durable four-entry INTENT→VERIFIED update completed at09:49:10UTC (16:49:10 local). Independent actual41 verification at09:49:31UTC PASS: all four hashes/security;37 neighbors full snapshots+FileIDs; closed directories;14 protected files; Native Messaging manifest+host snapshots and the exact HKCU registration default/type unchanged. No installed ACL reset or new permission grant occurred.
- Exact backup, private manifests, identities and journal remain owner-private. Public evidence contains no raw DB, keys, SIDs, private paths or scene data. Existing rollback remains file-only, guarded under Off; it was tested on copies and was not applied to the installation.

## One actual G0C observation

Owner opened the real primary `recovery.html` and initiated exactly one diagnostic. Native accessibility readback observed the correct extension ID/page, the returned worker result and all legacy mutation/file/proof inputs disabled. The assistant did not click diagnostics, request a raw export, use Console, or repeat the action.

| Actual result | Value |
|---|---|
| State / integrity | prepared / VERIFIED |
| Code / reconciliation | DIAGNOSTIC_VERIFIED_UNRESOLVED / PREPARED_SNAPSHOT_VERIFIED |
| New work | false |
| directStatus own-property | **false** |
| Session rows / chunk rows / encoded bytes | 3 / 0 / 7968 |
| Transaction | readonly |
| Historical generation | 858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619 |
| DB SHA-256 | 0d44d140a8481cf57fd8ea9a468b2ca178eb02f29c40f30b2c293df14a378d99 |
| Schema SHA-256 | eee23715f17fe5f86461af7773b0ca715f088530472ef509dff93c2e9f9bfb35 |
| Status SHA-256 | f3f80722292bb4644c5934759b5c5d732cec771b57178b2bd2809163984fdb32 |
| Projection SHA-256 | 7814d0af8b06ce05e1957158b22687b53d68f4a6aa696a960ac7c870462307ae |
| Request start / UI readback, Unix | 1793958645.594 / 1793958658.955 |

The verifier accepted the historically signed absent-status binding. It did **not** emit `PREPARED_STATUS_BINDING_HOLD`; that code is not invented here. The separate owner operational gate stays **HOLD_MISSING_VOLATILE_STATUS**, because the approved command explicitly reserves absent volatile status as HOLD. `pointInTime=true`, `noStateLease=true`, `crossApiAtomic=false`, `liveAcceptance=false` remain explicit. This is not a Receiver-idle witness, a later-writer exclusion, successful import or authorization to archive. Primary mutation counters were not instrumented: read-only behavior is supported by the frozen implementation and actual transaction result, not a claim of no subsequent external writes.

Independent review accepted the file installation and separately read back this single UI result/provenance without another browser/DB/Receiver action. [Evidence index](evidence/p032-primary-adoption/evidence-sha256.json) pins the LF-normalized publication bytes; retained local evidence is untouched. Raw and canonical-LF readback digests are distinguished by the independent review.

## Reused QA, limits and next gate

Accepted source QA was reused without unchanged-code reruns: Node12/12, real isolated Chrome23 groups, independent security PASS, focused Windows CI [42191554338](https://github.com/VladChok/mesh-scout/actions/runs/42191554338) success on product0a6f541. Legacy broad CI was skipped and is not claimed PASS. No product source changed in this adoption.

Maya/Receiver/Bridge/userSetup/pairing/Native Messaging/FORGE/scenes were not modified or restarted. No model Send, signer endpoint, archive, Abort, Apply, restore, reprepare, TTL change, storage reset, installer/uninstaller, merge or public release occurred. Only the four authorized extension files were changed; diagnostic legacy mutation controls remain hard-HOLD.

**Next exact blocker:** FRIDAY must reconcile the observed historically bound absence of volatile status with the explicit operational gate, without inventing/restoring an old status. The next source candidate must safely support this exact preserved prepared state and separately review the automated Maya idle-signing/archival handshake. Any future Receiver/extension changes and live archival require their own exact reviewed scope/GO. No additional technical files, countdown or Console action is requested from the owner now.

**Handoff:** `OWNER_G0B=GO` · `G0B_INSTALL_PASS` · `G0C=HOLD_MISSING_VOLATILE_STATUS` · `LIVE_ARCHIVE=NOT_RUN` · `G1_AUTOMATION=NOT_AUTHORIZED_LIVE` · `MAYA_SEND=HOLD`.
