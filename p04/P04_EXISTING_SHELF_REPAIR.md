# Existing MeshScout_FORGE shelf · Maya 2026.3

**The owner-approved repair was applied in the working Maya 2026.3.** The existing shelf now contains FORGE followed by Disconnect. Maya kept the original Disconnect control and saved both buttons in the same shelf MEL. [Working-profile evidence](evidence/working-shelf-adoption.json)

![Native Maya shelf after a cold start in the isolated profile](evidence/existing-shelf-cold.png)

## Why Load Shelf failed and why the shelf can look empty

The installed Autodesk `loadNewShelf.mel:97` rejects an existing layout **before** sourcing the shelf file. In an actual Maya GUI the same call against an already-created empty fixture returned the owner's exact error and left zero children. A name collision neither populates a tab nor proves it has children.

The owner's saved shelf is a native MEL procedure containing both reviewed Python commands. Both controls were serialized with `style=iconOnly`, width **9**, no image and no overlay text. Native preferences register exactly one target (`shelfName25/shelfFile25`); it was marked loaded and selected. The native-saved procedure keeps both button tags but no longer sets a layout tag or contains the generator's deferred styling. Maya's `shelf.mel::loadShelf` calls the registered procedure for an empty layout; `setShelfStyle/shelfStyle` reapplies the chosen display style. This explains why the earlier test of an immediately loaded text-only shelf did not establish persistence. The identical saved presentation reproduced in isolated Maya.

During the first read-only audit the owner saw a blank tab. The UI provider timed out and the audit could not establish the live child count. All 26 shelf-folder files matched their initial hashes at the end of that audit. Once the owner authorized application, Maya's own UI API found one surviving, correctly tagged Disconnect with the original command and a width of 9 pixels.

## The prepared operation

[Repair script and two pinned label images](tools/shelf_repair/). The labels are wide PNGs, readable even when Maya reapplies its native icon-only style. They live with the staged tool; retain that folder in a stable private location. Both button **commands are byte-identical** to the accepted ones. The operation does not connect FORGE or trigger an import.

The drop handler checks the working profile, unique shelf registration, shelf and launcher SHA-256, both PNGs and ownership of each live button. An empty tab receives two controls. Existing controls keep their identities. If only Disconnect survives, the repair uses Maya's native Shelf Editor positioning operation to insert the new FORGE at position 1. On repeat, a healthy shelf needs zero changes. A foreign callback, unexpected order of two existing buttons, duplicate registration or unrecognized file stops the operation before mutation.

Only the existing shelf MEL is replaced. First save and verify its exact original bytes to an exclusive backup beside the private tool, then use a same-volume Windows replacement with destination ACL preservation and guarded readback. On error, revert only our changed/created controls and our recorded disk bytes; external changes are preserved, not overwritten. For a later owner-requested rollback, retain the backup and check that the current shelf still matches the repaired form before restoring this single MEL; stop on drift.

| Working-profile read-only artifact | SHA-256 |
| --- | --- |
| Native saved MEL (2,986 bytes) | `ae79e426b43a7a57eb1f11cf7ed7ed89e371cf369550618bc471ab6e732dd9bf` |
| Accepted operator entry | `5373b77da61e347224c63fadf0ace96af51b6490806d964b8ddda8b5800dd44d` |
| Native MEL after the working profile saved only Disconnect (1,563 bytes) | `0523a4de3db2aacee231b5ccd5046f402f2242167a72e16b7e49cc7f5b04b0ce` |
| Repair script including the independently reviewed one-button case | `d59bec236ce717666412f8ee1e9f3c2f84e984fdb9de4f631bcdf76dac482ca1` |
| Expected repaired MEL at the staged location | `c7255a7030285a6eb7c896482b0b61f0ce9b23b3fe6d010b710e4bd6a81fdec4` |

## Verification

| Test | Observed result |
| --- | --- |
| Existing blank-looking pair | 9 px, no images → two readable, enabled native QmayaShelfButton controls, each 111 × 34 px. Both original control identities preserved. |
| Existing genuinely empty tab | Duplicate native load → still zero children. Repair → exactly FORGE, Disconnect on the same layout. A second application changed nothing. |
| Native clicks | Each button received a real Qt mouse click and invoked its own sealed QA action exactly once. The working FORGE backend was not clicked; exact production callback bytes were checked separately offline. |
| Two fresh real GUI processes | One loaded the native re-saved MEL; one loaded the repair's original output. Both restored both readable controls and both repeats were no-ops. |
| Neighbor and scene protection | All other shelf controls/commands, tab identities and selection, QA scene node UUIDs/selection/name/dirty flag, and Receiver module presence stayed equal. No Bridge or network actions. |
| Negative paths and recovery | Refused changed entry/shelf, foreign control/command/visibility hook, shared shelf-file registration. Before/after-write failures restored disk/UI. Independent scratch-file tests covered interrupted backup and Windows partial-rename states, including foreign drift. |

[Sanitized native readback, SHA and review result](evidence/existing-shelf-qa.json) · [Focused GUI and file-transaction tests](qa/existing_shelf/) · [Previous operator integration QA](P04_OPERATOR_HOST_QA.md). No broad importer/receiver tests were repeated.

## Working profile follow-up

The first authorized run stopped at `HOLD_UNEXPECTED_ORDER` after identifying Disconnect as the only child. Maya subsequently restarted and persisted just that button. The file exactly matched the original, pinned native MEL with the FORGE block omitted. Both the full reference and this immediate predecessor were backed up and verified separately. A launcher scoped to the former process rejected the new PID, so the follow-up entry verifies the actual Maya profile, script directory and shelf file identity.

In a fresh isolated Maya the identical one-button case passed with the tab inactive as well as visible. FORGE was inserted before the same native Disconnect control, the current tab was preserved, and each click reached its sealed QA action. Failed positioning and a failure after commit restored the one-button file and its control. A later no-op wrote no file. An independent reviewer checked the exact revision and the two verified backups.

The working process returned `APPLIED` with one control created and one restyled. Native readback found the same shelf and Disconnect identities, both original commands, both expected images, and two enabled 111 × 34 controls. Windows accessibility also exposed both button names in the working shelf. At the instant of native readback Qt reported `isVisible=false` for both controls. The screenshot and the click tests above come from the isolated Maya.

An independent disk read matched the repaired MEL SHA shown above. Of the 26 working shelf files, only that MEL changed. All 26 ACLs, the Maya preferences file and the installed operator entry matched the pre-apply baseline for the current process. Before and after the operation, the scene name, dirty flag, node UUIDs and selection all compared equal. The two private backups retain the 2,986-byte complete reference and the 1,563-byte immediate predecessor for rollback.
