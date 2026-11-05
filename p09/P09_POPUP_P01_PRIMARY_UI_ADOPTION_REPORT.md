# Popup P01 primary Chrome adoption — BLOCKED_WITH_EVIDENCE

2026-11-05. Draft PR #7, branch `codex/mesh-scout-popup-simplify-p01`.
Owner-approved [FRIDAY task](https://github.com/VladChok/mesh-scout/pull/7#issuecomment-6652666968).
Pinned tested UI: `dd90483107438974a79a078370e43f98f4b61af6`.

**Installation stopped before Chrome reload because the post-copy Windows ACL preservation
check failed. Four reviewed UI files are now on disk with verified new bytes, but carry
the restricted staging DACL. Primary popup adoption is not accepted.**

No second installation, ACL repair, Chrome reload, main-popup GUI action or model Send
was attempted after this failed safety check. Working Maya and Bridge received no commands.
This follows the explicit technical-error STOP condition; a controlled ACL repair is a
separate next action, not presumed authorized continuation after this HOLD.

| Gate | Result | Evidence |
|---|---|---|
| PR/source identity | PASS | PR #7 still pointed to pinned `dd904831…`; all four working source files match the source-QA raw SHA and pinned Git contents with Git EOL normalization accounted for |
| Loaded root / enabled | PASS, owner confirmation | Owner confirmed the expected ID, enabled state and `%LOCALAPPDATA%/MeshScout/extension`; no broad Chrome profile/settings/tab access |
| No active transfer/capture | PASS, owner confirmation | Owner confirmed idle before first installed write; advised not to Send during cutover; no storage scraping |
| Baseline installed four SHA | PASS | Match accepted P09.7 installed evidence |
| Fresh private backup | PASS for bytes | Four actual old files, SHA inventory, source hashes and per-file journal; owner/SYSTEM-only private directory |
| Copy-only byte rollback test | PASS | Restored four old byte streams on private copies; foreign-edit fixture blocked restoration before first restore write |
| Original file ACL backup | PARTIAL | Pre-copy SDDL values were held only in the cutover shell and not persisted. Byte backup does not prove exact former DACL restoration |
| Four-file update | PASS for bytes | Atomic `ReplaceFileW`, fsynced staged bytes and journal, SHA check after each replacement and whole-cohort checks |
| Remaining 24 extension files | PASS | All 24 file SHA unchanged; includes manifest, background, direct bridge, GPU hook and vendor assets |
| Installed UI ACL preservation | HOLD | Post-copy SDDL equality check failed. New four files have two inherited FullControl entries (owner and SYSTEM); sampled unchanged files have four inherited entries |
| Mesh Scout reload | NOT_RUN | Stopped before requesting/performing reload |
| Primary popup screenshots / smoke | NOT_RUN | No real installed-interface screenshot is claimed; isolated P01 screenshots are not substituted |
| Pairing / Chrome preferences | NO_ACTIONS / NOT_INDEPENDENTLY_VERIFIED | No primary storage, token, pairing, permissions or unrelated extension access; runtime preservation was not tested after reload |
| Maya / Bridge / userSetup / Native Messaging | UNTOUCHED BY THIS RUN | Zero Maya/Bridge calls, no DCC endpoint requests, no installer/uninstaller; no files outside the four UI targets replaced |
| Source UI / merge / release | UNCHANGED / NOT_RUN | No changes to pinned popup source or PR #6; both PRs remain Draft; public release HOLD |

The owner answered the narrow required folder/idle question with “ла всё так”. This
confirmation was used only to establish the actual loaded root, enabled state and idle
condition. The agent did not bypass the browser tool's earlier `chrome://extensions`
restriction or inspect unrelated tabs/settings.

The replacement mechanism caused the ACL regression. Candidate files were staged in the
fresh owner/SYSTEM-restricted private directory. Their restrictive inherited DACL transferred
to the installed files during replacement rather than leaving each installed file's former
SDDL unchanged. The follow-up equality check stopped the operation before reload. Source
bytes and the entire remaining payload still passed read-only verification after HOLD.

This was an implementation mistake in the cutover mechanism, not a failed popup source QA
test. The test on private copies verified byte recovery and the foreign-edit guard; it did
not verify that the destination's original ACL survived replacement across directories.
No exact pre-cutover DACL inventory was saved, so this report does not claim metadata-complete
rollback readiness. The current owner and SYSTEM still have FullControl, but that is not
sufficient to accept preservation of Chrome/sandbox access.

Exact four-file SHA-256:

| File | Before / verified backup | Candidate / verified installed after |
|---|---|---|
| `popup.html` | `abc74f9dbe1b0ce029ad87f84df7b2b385e37024bd05b907349fad615f296822` | `469d8ac2d7a8c55b13b216c85d131d408a81f0ec57fb92f44b7986c29f29cd5c` |
| `popup.css` | `a842b458d35d394ecd558e1308911a34b4901fd0917b1c53eeba8ca563f5d532` | `a94b94b3b623a061f7e5e399244520338d9b9470208753d1475ca04f9851bd0d` |
| `popup.js` | `daebc567594a168d6a01d69ab44767d2104c5b6abb083c4ffd5d567aa72e0ba7` | `83633ad0ec76005fcb9e502c2b2da2f05d45160b9661c706b76b5415395475f1` |
| `direct-popup.js` | `2ab676fc2b34cb8686bb0b62dd5ec84cc9e2bede531b7939a50f35446955aa98` | `3b0be6ce7a85d8f32b17f191c4393513038106474d999b675e103aa432664920` |

Backup contents remain private in this task workspace, separate from earlier P09.7 backups.
Private inventory includes the actual path and journal; none of those private files or
owner SID values are uploaded. [Backup summary](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/preflight-backup.json),
[four hashes](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/four-file-sha256.json),
[protected cohort](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/protected-24-sha256.json),
[redacted journal](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/journal-redacted.json),
[ACL evidence](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/acl-hold-summary.json),
[acceptance status](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/acceptance.json).

Conditions for controlled recovery, prepared but not executed:

1. Keep the four-file cohort paused; reconfirm the loaded root and idle condition before
   any new write or reload. Recheck all 28 SHA and the intact private old-byte backup.
2. Review the parent extension directory ACL and unchanged cohort to establish the intended
   inherited file DACL. Since exact old per-file DACL is unavailable, do not silently label
   a reconstructed DACL an exact original restore. Record and approve that recovery target.
3. Preserve the current four-file DACL evidence before repair. Limit any approved ACL repair
   to these same four UI files. Copy original target ACL onto staging files before future
   replacement, or use target-directory staging with explicit ACL verification; test both
   byte rollback and DACL preservation on copies first.
4. Only after known byte hashes and accepted DACLs both pass, perform the supported one-extension
   reload (owner manual action if required), then actual primary popup screenshots/smoke.
   Restore any temporary UI preferences to their observed pre-test values. Do not re-pair,
   touch Maya or execute Send.

The owner may choose old-byte rollback instead of completing P01, but that must also address
the ACL HOLD. A byte-only rollback cannot by itself repair this permission regression.
Unknown third-party byte or ACL changes must block recovery rather than be overwritten.

**Final: BLOCKED_WITH_EVIDENCE.** Four-file content cutover completed; ACL acceptance,
reload and primary UI QA remain pending. No new primary Maya E2E or full PBR claim.
