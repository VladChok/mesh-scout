# P02 primary Chrome adoption

**PRIMARY_P02_UI_ACCEPT_WITH_LIMITS** — exact three-file installation and actual primary Chrome no-Send UI smoke completed. A subsequent **owner-initiated primary smoke has a verified CLEAN_PASS receipt**. No Send was performed by the agent.

2026-11-05 · Draft [PR10](https://github.com/VladChok/mesh-scout/pull/10). [Original owner GO](https://github.com/VladChok/mesh-scout/pull/10#issuecomment-6658808253) and [FRIDAY Off-image acceptance / resume](https://github.com/VladChok/mesh-scout/pull/10#issuecomment-6659279093). Starting report HEAD `1a45461dfa492ee9e702d7f3fbbf4ac401dee6c2`; reviewed executable pin **`c918222343d44be03e2c769b8c227a753e334aea`**. The earlier blocked attempt is preserved in Git history and [its evidence](P02_PRIMARY_CUTOVER_EVIDENCE/); it made zero installed writes.

## Installation and activation

| Gate | Actual result |
|---|---|
| Off/quiescence | FRIDAY inspected the owner's actual screenshot: exactID, Off/gray-left toggle, No active views. Accepted as **FRIDAY's direct-image attestation**, not local capture or an image attached to GitHub. Owner explicitly instructed resume. Mesh Scout was not enabled before3/3. Windows accessibility subsequently also showed Off/No active views after the swap, before activation. |
| Fresh original28 / backup | PASS. New owner+SYSTEM-private backup **20261105-resume-cutover**: original3 bytes, per-file SDDL/DACL/owner/group/control, Win32 creation/write times/attributes, and candidate3. Older backups retained; fresh original28 and all backup/candidate hashes verified. |
| Exact3 replacement | PASS. Only background.js, direct-bridge.js, direct-popup.js. Same-parent actual-volume stages checked against each original target security/attributes and candidate SHA; durable INTENT before ReplaceFile, full postchecks before VERIFIED. No installed ACL setter/reset or private-stage ACL transfer. Creation times/attributes preserved, new write times/sizes recorded. |
| Full28 after activation | PASS. Exact3 candidateSHA/original security; protected25 **full snapshots unchanged**. Parent security preserved, no stages remain. No retry or rollback required. [Installed result](P02_PRIMARY_ADOPTION_EVIDENCE/installed-after.json) |
| Independent review | Actual child reviewed helper before execution, tested ReplaceFile creation/security behavior in own scratch, then read actual installed28/private journal/backup/candidate. File audit PASS. [Source review](P02_PRIMARY_ADOPTION_EVIDENCE/RESUME_SOURCE_REVIEW.md), [post-apply audit](P02_PRIMARY_ADOPTION_EVIDENCE/POST_APPLY_REVIEW.json) |
| On / code activation | Owner performed **Mesh Scout-only Off→On**, requested as a minimal workaround for unreliable native input. This cold activation loaded the new cohort. Actual native toolbar popup subsequently observed; **no separate Reload-button click claimed**. Chrome left with usable Mesh Scout enabled. |
| Actual native UI | PASS for observed no-Send scope. Exact extension popup URL; one found model yet default **current WebGL scene · WebGL Ripper**; target Maya2026, Clean option, Find/Send and auto-pair-ready status. Expanded modes show **WebGL Ripper · Better for textures** / **Advanced Ripper: idle**; expanded files/Network expose Network and GLB. [Native UI evidence](P02_PRIMARY_ADOPTION_EVIDENCE/ui-observation.json) |

## Verified installed SHA-256

| File | Installed SHA-256 |
|---|---|
| background.js | `dfcb757d5d0a387770e907462dbb406efb02efd9a3a810ec23b88a25ae3b7b05` |
| direct-bridge.js | `b473d94755a6d253c48e7e930edd23dd7c8cce68f2920614cd45e2666ef84b2c` |
| direct-popup.js | `bc5276a94129931744f9e720d0a72e565ca9a004dd125eed64751dce627edf37` |

These retain the exact previously tested Windows bytes; [canonical Git/EOL mapping](P02_PRIMARY_PREFLIGHT_EVIDENCE/cohort.json) is explicit. The executed helper SHA **02bec9d2b81c1dd03032d92ba5bfd7d1dbbcddcc09f9fb0afbac17a2a5b786bc** matches its [archived source](P02_PRIMARY_ADOPTION_EVIDENCE/executed-cutover-helper.py.txt). That archive records its original workspace execution context, is not an installed payload and is not a new deployment entry point. Raw backups/SDDL/SIDs/journal remain private. [Execution scope](P02_PRIMARY_ADOPTION_EVIDENCE/execution-scope.json)

## Limits

- Native Windows screenshot capture still times out. UI evidence is **actual primary-app accessibility text**, not a mock or synthesized image. No successful primary popup screenshot is claimed; the Off photo was supplied to FRIDAY and is not attached here.
- Primary smoke observed current selections and controls without Send/preview, engine/direct-file changes or recipient/preference cycling. Explicit Basic/direct-choice behavior reuses accepted P02 source/isolated Chrome QA; it was not re-exercised in primary. Clean is present; saved checked value was **not independently extracted**. No manual Chrome storage edits or token inspection.
- Auto-pair-ready visible alone does not establish Receiver/Timer health. The installation itself made no Maya command, scene query/reset/save, Bridge action/restart, registry/Native Messaging/config edit or automatic Send. Later owner delivery is separately recorded below; no independent post-import live-scene/GUI remeasurement is claimed.
- **SACL: UNVERIFIED_NO_PRIVILEGE_REQUEST**; no privileges or owner/group/SACL setters. All accessible original security checks passed. Version remains0.9.0; SHA/cold activation/current-scene default, not version alone, identify installed P02. Prior BaseColor/static/top-frame and PBR/FBX limits remain.

## Owner manual Maya test · receipt-confirmed success

The owned UV-cube was served at **http://127.0.0.1:59503/cube.html**, HTTP200/exact fixture SHA **1fc144d2aef7a90da4ef8951cffb3e35bb37c09c4236d95598293181b988f9a7**. [Handoff-time live check](P02_PRIMARY_ADOPTION_EVIDENCE/fixture-live.json). After terminal receipt verification the owned server PID65140 was gracefully stopped, exit0, and its port closed. This URL is now historical; do not treat it as a live new test link.

The test procedure provided to the owner was:

1. In Maya open an **empty/disposable scene**, preserving any valued existing work.
2. Open the cube in ordinary Chrome; in Mesh Scout click **«Найти на странице»** once and let the owned page reload.
3. Keep **«Текущая WebGL-сцена · WebGL Ripper»**, Maya2026, **Clean Maya Import** enabled; engine **WebGL Ripper · Лучше для текстур**.
4. Owner clicks **«Отправить в Maya» once**. Check the textured cube and report the final popup status. On error do not repeat Send.

The popup's top **OFF** means this tab's capture is not armed; it is **not** the Chrome extension-disabled state. Find arms its permitted hook. No Send occurred during the installation UI smoke; the owner subsequently reported «да сработало».

Read-only receipt/file verification found job **e9e5b034-374b-42ca-99d1-130cab7117ad**, `done / CLEAN_PASS / CLEAN_OK`, `clean_delivered=true`, rollback `NOT_REQUIRED`: **1 mesh, 8 vertices, 12 triangles, 1 closed component, 6 UV shells, 12 hard edges**, no boundary/nonmanifold edges; **1 linked image, 0 missing files**. Importer receipt records minY0, centered baseXZ, both pivots0 and TR0/S1, and reports `old_uuid_matrix_preserved=true`. These are actual saved importer measurements, not a new live scene inspection. Owner supplied the visual-success observation.

Original GLB SHA **925f8f1e7ce3a37a2ec938e385d1994d7d6005ca0296f458b17edf1e4e28c5b1** matches payload/source receipt fields, contains the exact current owned cube URL and a Ripper-tagged generator. Its embedded PNG SHA **f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79** matches the qualified pattern, receipt material sRGB record and an existing preserved PNG. Receipt SHA **b25da4e58b37e3372b24d4417482629e370d444e4720a47aea086d198276b981** binds the private original. [Sanitized actual result](P02_PRIMARY_ADOPTION_EVIDENCE/owner-manual-result.json), [owned captured GLB](P02_PRIMARY_ADOPTION_EVIDENCE/owner-cube.glb), [embedded PNG](P02_PRIMARY_ADOPTION_EVIDENCE/owner-cube-image.png). No private paths or Maya scene serialization are published.

**OWNER_PRIMARY_SMOKE_PASS_WITH_LIMITS**: owner visual confirmation plus actual receipt and byte identities. Full-PBR/FBX stays PARTIAL; independent post-import face-corner/scene-preservation GUI remeasurement remains NOT_RUN. No repeated Send, Maya command or scene modification was used to verify the report.

**FRIDAY handoff: PRIMARY_P02_UI_ACCEPT_WITH_LIMITS + OWNER_PRIMARY_SMOKE_PASS_WITH_LIMITS.** Three files installed, original security/protected25 preserved, independent file audit and [final observed-scope review](P02_PRIMARY_ADOPTION_EVIDENCE/FINAL_PRIMARY_UI_REVIEW.md) passed. Owner's subsequent primary delivery is receipt-confirmed; no agent Send or live scene remeasurement. No installer/uninstaller, merge, public release, Structura change or repeated source research.
