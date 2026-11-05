# Popup P01 primary UI adoption — accepted with limits

**PRIMARY_POPUP_UI_ACCEPT_WITH_LIMITS · FOUR_UI_FILE_ACL_RECOVERY_PASS · PUBLIC_RELEASE=HOLD.**

2026-11-05. Draft PR #7, `codex/mesh-scout-popup-simplify-p01`.
Owner-approved [complete recovery task](https://github.com/VladChok/mesh-scout/pull/7#issuecomment-6654050606).
Pinned deployed UI bytes: `dd90483107438974a79a078370e43f98f4b61af6`.
Recovery regression source: `08cb07e69b33dbb93699bcf6d7bc898c02e36ec7`.

**The previous ACL blocker is resolved.** Exactly four installed file DACLs now match
the proven parent/unchanged-sibling inheritance template. All 28 content SHA remain correct.
The owner confirmed a Mesh Scout-only Reload. The actual primary popup was observed through
Windows accessibility at the correct extension ID with the new two-action layout.

The earlier missing-image blocker is resolved by two owner-supplied, actual installed
popup screenshots received after the confirmed primary Reload. They were visually reviewed,
copied byte-for-byte and hashed without retouching. The Maya panel shows the owned GLB,
checked Clean option and Maya Send label; the Blender panel hides Clean, changes Send and
status to Blender, and shows a clear focus ring. This accepts the installed core UI with
the explicit limits below. Expanded primary tools and the primary JS console were not
separately inspected; their source/fixture checks remain PASS for unchanged UI bytes.

Automatic capture/input failures remain documented as tooling limits, not unresolved ACL
or core rendering failures: `FrameArrived timed out` and `coordinate input geometry is
unavailable`. No blind retries or browser-policy bypass were used.

| Gate | Result | Evidence / limit |
|---|---|---|
| Fresh extension root, enabled/idle | OWNER RECONFIRMED | Owner said nothing had changed and the loaded path was the same; exact public ID checked from manifest |
| Current payload | PASS | All 28/28 SHA matched expected P01 four files and preserved other 24 |
| Original old-byte backup | PASS | Four old bytes still readable and SHA-identical; original backup was not overwritten |
| New security backup | PASS | Separate owner/SYSTEM-only journal saved raw current SDDL, owner/group, control flags, parent, all 28 file snapshots before mutation; raw data remains private |
| Conservative target | PASS | All 24 unaffected sibling DACLs equivalent, inherited, unprotected, same owner/group; their ordered effective ACEs match parent inheritance |
| Scratch validation | PASS | Reproduced restricted-stage replacement; DACL-only correction; byte/owner/group/file-metadata preservation; foreign-edit and partial-failure guards; same-parent safe staging |
| Installed corrections | PASS | Exactly four `SetNamedSecurityInfoW` calls, DACL-only plus UNPROTECTED_DACL; no owner/group/SACL setters or parent changes |
| After each correction | PASS | Candidate SHA unchanged; intended inherited ACEs matched; owner/group, creation/last-write/size/attributes unchanged; observable non-DACL controls preserved |
| Other 24 files and parent | PASS for observable fields | Content, owner/group/DACL, observed control flags and file metadata unchanged; SACL equality remains unverified |
| SACL | UNVERIFIED | Read access unavailable; no privilege enabling, elevation request or audit-setting change; mutation API receives no SACL pointer/security-information flag |
| Mesh Scout-only Reload | OWNER CONFIRMED | Owner replied “да сделал релоад”; no automated Chrome settings access or browser restart |
| Actual default installed popup | PASS, UIA + owner screenshots | Correct extension ID from UIA; two main actions and owned GLB; real Maya and Blender panels reviewed |
| Primary Maya/Blender states and layout | PASS for observed states | Maya Clean visible/checked; Blender Clean hidden; correct Send/status labels; no key-control horizontal clipping; vertical scrolling visible |
| Expanded tools / final preference restoration | PARTIAL, limit | Source-isolated tools QA PASS; primary expansion, return-to-Maya and capture-OFF not independently confirmed. Owner selections were not overwritten |
| Actual primary screenshots | PASS | Two owner-provided installed-panel images; original bytes preserved and SHA recorded; no isolated image substituted |
| Primary popup JS console errors | NOT_INDEPENDENTLY_INSPECTED | Source/fixture tests passed; this does not establish a clean primary console |
| Python / Node / syntax | PASS | Windows CI: 59 P09 Python, 34 P09 Node, 19 legacy Python, 38 legacy Node; 19 payload JS syntax checks |
| Source UI, Maya/Bridge, pairing/native | UNCHANGED BY RECOVERY | No production UI source edits, model Send, Maya/Bridge calls, userSetup edits, re-pairing, primary storage injection/reset, native configuration changes or other extension edits |
| Merge / release | NOT_RUN | PR #7 and PR #6 stay Draft; public release HOLD |

The actual popup accessibility observation showed `sample-triangle.glb · GLB`, target
`Maya 2026`, the Clean control, `Найти на странице` / `Отправить в Maya`, and
`Автосопряжение готово`. Together with the two owner images this proves the installed core Maya/Blender
rendering states, not an exhaustive primary interaction regression. The complete prior isolated Chrome 47/47 run remains valid for
the unchanged UI bytes, but is not relabelled primary Chrome QA.

The own HTTP fixture was reachable at `http://127.0.0.1:61314/` with 200 responses and the
628-byte repository-owned GLB. It contains no DCC commands. A new agent-owned HTTP tab was
also opened through the supported browser connector; no `chrome://` or extension-URL
navigation bypass was used. Further keyboard-driven native popup QA could not be safely
bound to a uniquely identified QA window, so no other window was inspected or operated.
No Send was clicked. After the supplied visual evidence was accepted, the agent-created QA
tab was closed and the owned fixture server stopped (no listener on 61314). No owner tab or
user application process was closed. See [cleanup](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/cleanup.json).

The reconstructed target has four inherited Allow entries: one existing redacted read/execute
principal (`0x1200a9`), SYSTEM FullControl, Administrators FullControl, and owner FullControl
(`0x1f01ff`). It is unprotected, with no new explicit ACEs. This is labelled
**TARGET_ACL_RECONSTRUCTED_FROM_PARENT_AND_SIBLINGS**. The unknown exact pre-cutover DACL
was not archived and is not claimed restored exactly.

The recovery method modifies only DACL security information. It never calls takeownership,
enables a privilege, grants Everyone access, changes parent permissions, runs recursive ACL
reset, or sets SACL. All raw descriptors, actual SID values and private paths stay in the
new protected recovery journal. Public evidence contains roles, masks, booleans and hashes.

Three real Windows regression tests now cover restricted staging with capture-before-write,
DACL repair and same-parent safe future staging; ambiguous parent/sibling refusal; and
preserving a supplied exact template without adding test-only principals. During initial
scratch preparation under the private backup, both scratch parents inherited the same two
ACEs; the fixture was corrected before installed repair to use an explicit analogous normal
parent. A later scratch-only replay strengthened the supplied-template check against the
exact installed four-ACE target. Actual installed corrections always used the independently
proven four-ACE target and each post-check matched it. No second installed repair was needed.
The old failed content-cutover harness's `apply()` entry now refuses further installed writes.

[Windows CI 42003263923](https://github.com/VladChok/mesh-scout/actions/runs/42003263923)
succeeded for exact source `08cb07e69b33dbb93699bcf6d7bc898c02e36ec7`, including the native-host
and installer source tests and unsigned build only. No installer was executed locally.
The supplied owner images provide the separate primary visual evidence; CI is source QA.

Machine-checkable evidence:

- [Recovery summary](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/recovery-summary.json)
- [Parent and 24-sibling target proof](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/target-proof.json)
- [Four file content/security checks](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/four-file-content-security.json)
- [Remaining 24 files and parent](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/protected-24.json)
- [Private backup and scratch summary](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/backup-scratch.json)
- [Exact-template replay](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/exact-template-replay.json)
- [Actual primary UI observations and driver limits](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/primary-ui-observations.json)
- [Maya installed popup](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/primary-installed-maya-clean.png)
- [Blender installed popup](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/primary-installed-blender.png)
- [Original screenshot hashes/provenance](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/primary-screenshot-provenance.json)
- [Windows CI](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/windows-ci.json)
- [Current acceptance](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/acceptance.json)
- [Artifact SHA](P09_POPUP_P01_ACL_RECOVERY_EVIDENCE/SHA256.json)

All four deployed content SHA remain identical before/after DACL repair:

| UI file | SHA-256 |
|---|---|
| `popup.html` | `469d8ac2d7a8c55b13b216c85d131d408a81f0ec57fb92f44b7986c29f29cd5c` |
| `popup.css` | `a94b94b3b623a061f7e5e399244520338d9b9470208753d1475ca04f9851bd0d` |
| `popup.js` | `83633ad0ec76005fcb9e502c2b2da2f05d45160b9661c706b76b5415395475f1` |
| `direct-popup.js` | `3b0be6ce7a85d8f32b17f191c4393513038106474d999b675e103aa432664920` |

The earlier [ACL incident evidence](P09_POPUP_P01_PRIMARY_UI_EVIDENCE/acceptance.json)
is historical and retained unchanged. Its ACL HOLD is superseded by this recovery PASS;
its missing primary screenshots are now superseded by the two supplied owner images,
not by generated or recycled isolated images.

**Final: PRIMARY_POPUP_UI_ACCEPT_WITH_LIMITS.** Four reviewed UI files are installed,
the four-file ACL reconstruction and protected cohort checks pass, the owner confirmed
Reload, and two real primary screenshots establish the core Maya/Blender UI states.

Limits: SACL equality remains unverified; exact unknown original DACL restoration is not
claimed; expanded primary tools and console were not independently inspected. Both images
show capture ON and the last supplied image has Blender selected. Final restoration to Maya
or capture OFF is not asserted, and the agent did not overwrite the owner's selections.
Pairing-ready text is not a Bridge-health probe or proof of a delivered import. No model
was sent to working Maya for this adoption; the earlier validated backend baseline remains
separate. No further installation, merge or public release is authorized by this acceptance.
