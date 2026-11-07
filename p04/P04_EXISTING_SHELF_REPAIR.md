# Existing MeshScout_FORGE shelf · Maya 2026.3

**Isolated repair: PASS. Working Maya: tab exists, owner reports no visible buttons; repair not run.** The prepared action reuses the existing tab. No working scene, shelf, settings, receiver, pairing, FORGE runtime or original asset was changed.

![Native Maya shelf after a cold start in the isolated profile](evidence/existing-shelf-cold.png)

## Why Load Shelf failed and why the shelf can look empty

The installed Autodesk `loadNewShelf.mel:97` rejects an existing layout **before** sourcing the shelf file. In an actual Maya GUI the same call against an already-created empty fixture returned the owner's exact error and left zero children. A name collision neither populates a tab nor proves it has children.

The owner's saved shelf is a native MEL procedure containing both reviewed Python commands. Both controls were serialized with `style=iconOnly`, width **9**, no image and no overlay text. Native preferences register exactly one target (`shelfName25/shelfFile25`); it was marked loaded and selected. The native-saved procedure keeps both button tags but no longer sets a layout tag or contains the generator's deferred styling. Maya's `shelf.mel::loadShelf` calls the registered procedure for an empty layout; `setShelfStyle/shelfStyle` reapplies the chosen display style. This explains why the earlier test of an immediately loaded text-only shelf did not establish persistence. The identical saved presentation reproduced in isolated Maya.

**Primary evidence limit:** the owner observed a selected, visually empty tab. The supported UI provider did not supply the primary live child array, layout tag or a usable frame (capture timeout). Whether that particular live layout had zero children, two visually blank children, or another guarded state is unknown. File contents are not live readback. All 26 files in the working shelves folder matched their initial SHA-256 at completion.

## The prepared operation

[Repair script and two pinned label images](tools/shelf_repair/). The labels are wide PNGs, readable even when Maya reapplies its native icon-only style. They live with the staged tool; retain that folder in a stable private location. Both button **commands are byte-identical** to the accepted ones. The operation does not connect FORGE or trigger an import.

The entry performs no action on import. Its native Maya drop handler checks the current profile, the unique tab/registration, the original shelf SHA, launcher SHA, both image SHAs, and ownership of every live child; it confirms with Cancel as the default and repeats the checks before writing. No new tab, global style, startup hook or preference registration. Empty → create exactly two controls; recognized existing buttons → update their presentation in place; healthy repeat → no file write and no new controls. A sole FORGE can be completed; a sole Disconnect, unexpected order, foreign or duplicate child, foreign callback/tag, second registration or changed source is a HOLD before mutation.

Only the existing shelf MEL is replaced. First save and verify its exact original bytes to an exclusive backup beside the private tool, then use a same-volume Windows replacement with destination ACL preservation and guarded readback. On error, revert only our changed/created controls and our recorded disk bytes; external changes are preserved, not overwritten. For a later owner-requested rollback, retain the backup and check that the current shelf still matches the repaired form before restoring this single MEL; stop on drift.

| Working-profile read-only artifact | SHA-256 |
| --- | --- |
| Native saved MEL (2,986 bytes) | `ae79e426b43a7a57eb1f11cf7ed7ed89e371cf369550618bc471ab6e732dd9bf` |
| Accepted operator entry | `5373b77da61e347224c63fadf0ace96af51b6490806d964b8ddda8b5800dd44d` |
| Prepared repair script (independently reviewed) | `de972d9cadfcd50e37d71ed24868ad13e70bac94ab9ff7ede7177abaa9e42bbe` |
| Prospective MEL for the staged paths; not written | `c7255a7030285a6eb7c896482b0b61f0ce9b23b3fe6d010b710e4bd6a81fdec4` |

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

**Next owner decision:** authorize once to repair the two controls in the *existing* working shelf and save only that shelf MEL with its verified backup. No restart, repeated Load Shelf or typed Python. Working UI acceptance still requires seeing both labels in that Maya.
