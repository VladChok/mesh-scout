# Mesh Scout Popup P01 — source UI QA

**POPUP_P01=SOURCE_UI_QA_PASS · PERSONAL_MVP_INSTALLED=UNCHANGED · PUBLIC_RELEASE=HOLD.**

2026-11-05. Existing Draft PR #7, branch `codex/mesh-scout-popup-simplify-p01`.
FRIDAY brief: [comment 6642605745](https://github.com/VladChok/mesh-scout/pull/7#issuecomment-6642605745).
Accepted PR #6 baseline remains `df796cefd38dee5c47a167bd9cd37f6fa9c55d61`.
Reviewed production UI commit: `5b08ebec358f8e45c5821de58f9ef6ce150b1dee`.
Later changes contain QA harness capture-wait fixes, this report and evidence only.
The final documentation/evidence commit and its CI result are recorded in the PR handoff.

The popup keeps the artist path **Find 3D → choose model → Send to Maya**.
Exactly two prominent buttons are visible with tools collapsed. Clean remains opt-in,
retains its stored preference and disappears for Blender. Advanced/Basic, object pick,
preview, HTML, Network, source downloads, pairing, cancel and diagnostics remain available.

| Gate | Result | Evidence / boundary |
|---|---|---|
| Actual Chrome extension UI | PASS | Chrome 155.0.8059.85, stable extension ID, fresh disposable profiles; unpacked branch source |
| Full popup interaction smoke | PASS | 47/47 assertions, zero popup JS errors; [machine result](P09_POPUP_P01_EVIDENCE/chrome-results.json) |
| Real HTML discovery and Find reload | PASS | Native toolbar popup detects repository-owned `sample-triangle.glb`; Find actually reloads its owned HTTP tab |
| Real Network view | PASS | Owned GLB fetch appears in native popup Network tab after Find; [proof](P09_POPUP_P01_EVIDENCE/native-discovery.json) |
| Maya / Blender Send UI | PASS, fixture transport | Actual popup handlers and worker routing, with `DirectBridge.start/cancel/bootstrap` test doubles; no DCC uploads |
| Advanced / Basic | PASS, UI/routing | Engine changes invoke real worker and reload owned fixture; preview/pick/frame commands reached worker; no new GPU-to-Maya E2E claim |
| Clean PASS / HOLD / rollback HOLD | PASS, fixture receipts | Existing production receipt formatter; no successful delivery claimed for HOLD; raw clean warnings stay hidden |
| Pairing / origins | PASS, disposable storage | Short key and HTTP origins rejected; invented key stored, field cleared; main pairing not accessed or changed |
| Files / tools | PASS | Models, Textures, Network search/filter/promotion; per-file and batch download routes; ZIP collector, clipboard, guide, addon, JSON export, Stop and Clear |
| Keyboard / fit | PASS within tested states | Focus rings, labelled key input, scrollable focusable status, arrow/Home/End tab navigation; 370×600 and 370×420 |
| P09 Node | PASS | 34/34, including P09.3 receipt and P09.6C rollback guards; [log](P09_POPUP_P01_EVIDENCE/node-final.txt) |
| Legacy Node | PASS | 38/38; [log](P09_POPUP_P01_EVIDENCE/node-legacy.txt) |
| JS syntax | PASS | All 19 payload JS files checked |
| Windows CI | PASS | [Run 41921557346](https://github.com/VladChok/mesh-scout/actions/runs/41921557346), exact UI commit above |
| Installed working Maya / extension | UNCHANGED | No Maya commands, GUI actions, lifecycle calls or installed writes; seven installed extension file hashes identical before/after final smoke |
| New Maya E2E / installation / release | NOT_RUN / HOLD | Intentionally outside this source-only UI task; PR stays draft, no merge/release |

The isolated Chrome used the actual manifest, popup scripts/styles and background worker.
No popup HTML was rebuilt as a mock page. Most state screenshots render `popup.html?tab=…`
at the real extension origin in a 370px Chrome tab, allowing full-page inspection.
Screenshots 16–18 additionally capture Chrome's actual toolbar action popup, capped at
600px. Extended tools and long receipts use vertical scrolling; no horizontal scrolling
remains in the tested narrow state. The default closed tab render fits 600px. In the
native popup, the vertical scrollbar can wrap the tools caption and move the footer below
the fold; Find, selectors, Clean, Send and status remain reachable.

Safety fences replaced DCC/native calls before any popup opened; worker fetches were
blocked. The browser-smoke result records zero worker fetch attempts. Chrome downloads
and clipboard were captured by test doubles; JSON export was a real local browser download.
Fixture catalog injection exercises long names, multiple choices and status states.
The separate native proof exercises actual DOM discovery and actual webRequest recording,
without injected catalog entries. No screenshot here proves an import in Maya.

Concrete fixes from QA:

- Compact spacing, responsive width and visible form boundaries. The initial default
  render was about 700px; a vertical scrollbar also caused horizontal overflow at 420px.
- Lock recipient, model, Clean options and Send while a job is active. Reject duplicate
  pending clicks; re-enable after terminal receipt/error/cancellation. Cancel remains in tools.
- Preserve a rejected Send error when an older success receipt is still in session storage.
  A recipient switch does not display another recipient's terminal receipt.
- Refresh model names/formats even when the URL is unchanged.
- Pairing feedback follows the selected DCC; Advanced and Basic hints refer to existing
  buttons. The engine chip correctly says BASIC in Basic mode.
- Add focus rings, status keyboard scrolling, input label and accessible file-tab controls.

Four executable Node behavior regressions cover active/terminal locking and wrong-target
status, duplicate pending clicks and stale success, pairing feedback/validation, and
same-URL model-label updates with explicit multiple-model choice. The four initial static
P01 guards also pass: all legacy control IDs remain, with two added wrapper/chip IDs.

Representative contrast checks pass: secondary heading 5.62:1, Clean description 7.34:1,
status 7.30:1, CTA at its darkest gradient end 7.84:1; input and secondary-button boundaries
4.18:1 and 3.41:1. These are sampled token pairs, not a claim of a complete accessibility
audit. See [contrast data](P09_POPUP_P01_EVIDENCE/contrast.json).

Windows CI also passed 56 P09 Python tests, 19 legacy Python tests, native-host Go tests,
installer Go tests and unsigned candidate build. The candidate was **built only** in CI.
No installer was run locally. [CI metadata](P09_POPUP_P01_EVIDENCE/windows-ci.json).

Protected Maya/backend/native/security source paths have no diff from accepted PR #6:
[scope proof](P09_POPUP_P01_EVIDENCE/scope-boundary.json). Manifest, extension ID/permissions,
native transport, port routing, clean pipeline and pairing validation remain unchanged.
Draft PR #6 was not modified. No user's browser profile, scene, scripts or settings were used.

The design target was the existing PR #7 dark teal popup with mint Send accent and native
selectors. Refero returned `NO_SUBSCRIPTION`; bundled focus/form, color/contrast and visual-QA
references supplied the fallback. No external visual reference is claimed as reviewed.
[Reference lock](P09_POPUP_P01_EVIDENCE/reference-lock.md).

Final screenshots (all actual Chrome renders; success/HOLD are **fixtures**):

| Screenshot | State |
|---|---|
| [01](P09_POPUP_P01_EVIDENCE/01-empty.png) | Empty owned page, tools collapsed |
| [02](P09_POPUP_P01_EVIDENCE/02-detected-clean-off.png) | Fixture model found, Clean unchecked |
| [03](P09_POPUP_P01_EVIDENCE/03-clean-on.png) | Clean checked, optional asset name and focus |
| [04](P09_POPUP_P01_EVIDENCE/04-blender.png) | Blender target, Clean hidden |
| [05](P09_POPUP_P01_EVIDENCE/05-advanced-ripper.png) | Advanced Ripper tools expanded |
| [06](P09_POPUP_P01_EVIDENCE/06-basic.png) | Basic tools and frame action |
| [07](P09_POPUP_P01_EVIDENCE/07-network-tools.png) | Files group and per-model actions |
| [08](P09_POPUP_P01_EVIDENCE/08-sending.png) | Active fixture Send; controls locked |
| [09](P09_POPUP_P01_EVIDENCE/09-success-fixture.png) | Fixture CLEAN_PASS with fidelity caveat |
| [10](P09_POPUP_P01_EVIDENCE/10-clean-hold-fixture.png) | Fixture CLEAN_HOLD, verified rollback text |
| [11](P09_POPUP_P01_EVIDENCE/11-rollback-hold-fixture.png) | Fixture CLEAN_ROLLBACK_HOLD, manual review |
| [12](P09_POPUP_P01_EVIDENCE/12-long-filename.png) | Long Unicode filename fits selector |
| [13](P09_POPUP_P01_EVIDENCE/13-narrow-height.png) | 370×420 viewport |
| [14](P09_POPUP_P01_EVIDENCE/14-narrow-cancel.png) | Cancel reachable at narrow height; no horizontal scroll |
| [15](P09_POPUP_P01_EVIDENCE/15-rejected-send-fixture.png) | Rejected Send preserves error over stale success |
| [16](P09_POPUP_P01_EVIDENCE/16-native-action-popup.png) | Actual toolbar popup with fixture rollback HOLD |
| [17](P09_POPUP_P01_EVIDENCE/17-native-discovered.png) | Actual toolbar popup with real owned HTML discovery |
| [18](P09_POPUP_P01_EVIDENCE/18-native-network.png) | Actual native Network tab showing real owned GLB request |

Initial native capture was taken before select text finished painting; allowing 2 seconds
resolved it without changing popup markup or native styling. Transient notices were allowed
to expire before final expanded screenshots. The QA wait uses a selector rather than
`wait_for_function` string evaluation, keeping extension CSP unchanged.

Reproduction requires Windows Chrome, Python with Playwright importable, and a fresh output
directory. Run `python p09/tests/p01_popup_chrome_qa.py --out <private-QA-directory>` for the
47 assertions; `python p09/tests/p01_native_popup_qa.py --out <different-private-QA-directory>`
for real native discovery/Network. Output profiles contain only disposable test data and
must not be added to Git. Use the original manifest and never point either harness at an
owner Chrome profile. Runtime source SHA-256 values are in `chrome-results.json`; artifact
hashes are in [SHA256.json](P09_POPUP_P01_EVIDENCE/SHA256.json).

**Ready for owner review as a source-only popup change. Stop here; deployment requires a
separate owner decision.**
