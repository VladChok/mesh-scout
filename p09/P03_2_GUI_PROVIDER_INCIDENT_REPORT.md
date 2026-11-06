# P03.2 GUI provider incident — 2026-11-06

**BLOCKED_WITH_EVIDENCE / DRIVER_SESSION_OR_CAPTURE_FAILURE.** One supported capture of a separate synthetic Qt window reproduced the timeout previously seen on working Maya. The underlying cause remains **UNKNOWN**; no provider-supported exact repair was established. This is a GUI entry blocker, not proof that Maya's Timer or Mesh Scout failed.

Authority: [FRIDAY #6687186704](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6687186704). Prior baseline: PR31 `d4dbeee0908a6c2863ff4cfbd9617dd88f7b5f2f`; accepted installed source `2c1ca225cfcb4041444cc827578c14eb86602b79`. This publication adds documentation and isolated diagnostic evidence only.

| Gate | Result |
| --- | --- |
| Bounded metadata/documentation triage | COMPLETE; exact cause/repair UNKNOWN |
| Disposable control source review | PASS WITH LIMITS before execution |
| Actual supported control capture | HOLD; same timeout outside primary Maya |
| Independent evidence review | Completed; classification and stop boundary confirmed |
| Primary read-only Timer pair | NOT_RUN / ATTEMPT_UNCONSUMED |
| Maya runtime readiness | HOLD; no new primary measurements |
| Chrome | NOT_ACTIVATED; last accepted state OFF, not freshly queried |
| Historical archive / new Send | NOT_RUN |

## Evidence and interpretation

Retained primary-window evidence showed accessibility-only reads working, followed by `coordinate input geometry is unavailable` on a supported menu click. After the owner made Maya visible and stopped interacting, one supported capture returned `window capture timed out: timed out waiting on channel`. Those attempts belong to the [previous report](P03_2_TIMER_READONLY_DIAG_REPORT.md); they were not repeated here.

SEARCHER/DIAGNOSTIC inspected targeted metadata and existing official documentation. Windows reports Windows 10 Pro 22H2 build 19045.4957; current-user Codex package is 26.1027.3384.0; Computer Use plugin is 26.1027.30824. The native helper binary was not inspected. No relevant explicit Computer Use overrides were present in the user config; this does **not** prove effective policy, permission denial or disabled capability. The bounded metadata-only log survey did not resolve a relevant Windows capture-provider log. It does not establish that no such log exists. No session transcripts, raw editor contents or authentication data were used.

The [official Computer Use documentation](https://learn.chatgpt.com/docs/computer-use) describes active-desktop/foreground requirements and avoiding concurrent user interaction. The [official troubleshooting guide](https://learn.chatgpt.com/docs/reference/troubleshooting) provides feedback/reporting guidance and cautions about sharing logs. Neither supplied a verified remedy for these exact errors in the bounded lookup. No settings change, permission expansion, installation, session reset or restart was treated as a proven fix.

WORKER prepared a minimal static Qt control; REVIEWER checked it before root ran it once. Existing mayapy was used only as an interpreter with PySide6, with isolated writable environment directories, `-I -B`, and userSetup disabled. No Maya SDK, Bridge or Mesh Scout imports occurred. The fixture had synthetic text only, no input controls, no focus request, and its own 60-second normal exit. No new service or alternative capture mechanism was used.

| Actual control observation | Value |
| --- | --- |
| UTC interval | 2026-11-06 14:45:23 to 14:46:23 |
| Fixture PID / returned window ID | 180160 / 1580142 |
| Toolkit / size | Qt 6.5.3 / 420 x 180 |
| First paint / visible / exposed | true / true / true |
| Minimized / active | false / false |
| Supported selection | One `sky.list_windows`; exact unique synthetic title |
| Supported capture | One `sky.get_window_state`, screenshot + text |
| Actual result | `window capture timed out: timed out waiting on channel` |
| Screenshot returned / input actions | false / 0 |
| Normal teardown | Own exit code 0 after 60.0 seconds |

The same capture failure beyond primary Maya supports **DRIVER_SESSION_OR_CAPTURE_FAILURE** as an observed-boundary classification. It does not isolate a backend bug, GPU, OS compatibility, permissions or session root cause. The intentionally inactive control was not a foreground-input test. One Qt window is not a cross-toolkit/monitor/DPI/renderer matrix. Additional Maya-specific geometry issues cannot be ruled out. No further capture or primary input retry is justified by this result.

REVIEWER independently read the frozen source and retained readiness, capture result and normal-exit evidence. Root was the only supported-tool actor; the reviewer did not independently rerun the tool or inspect primary state. Hashes bind the actual evidence. Prior `UNRESOLVED_PROVIDER_CAPABILITY` in the diagnostic artifact is explicitly the pre-control finding; `NOT_RUN` in the source plan is its pre-execution state, not the final outcome.

## Preservation and remaining gate

This incident made zero targeted primary Maya GUI calls, Timer probe executions, Receiver HTTP calls, Chrome activation, archive/IDB/Send actions, or installed-file/settings/ACL changes. No forced focus, hidden input, AHK, process injection, commandPort, alternate capture, provider reset, restart, merge or release occurred. Preservation here is the execution boundary and action evidence, not a newly repeated full live-state audit.

The existing authorized one-use probe remains frozen at SHA-256 `436ca8af580628a04c8634cf02a01c6da3152dd4f10af1af654b15c7900def31`. It was not executed. Prior isolated Timer/source QA remains accepted; no full QA or installation was repeated. `TIMER_NOT_RECENT` root cause remains UNKNOWN.

**One necessary next operation:** provider triage of the prepared sanitized [incident packet](evidence/p032-driver-incident/provider-repro.md), to obtain a supported remedy for capture/input on this host. The packet is prepared, **not submitted to an external provider**; this report is handed directly to FRIDAY in PR31. No new owner permission was needed for this approved diagnostic. No concrete safe repair is known to request approval for yet. Any newly proposed host/tool/permission change must be specifically scoped and authorized before execution.

Until supported GUI entry is genuinely restored, production E2E stays HOLD. Do not ask the owner again to expose Maya or copy technical commands. After restoration, only the same one authorized capture-first pair may run, subject to fresh matching process/source/scene guards and independent readback. Chrome activation, archive and Send do not follow automatically from this incident.

## Reusable result

For other projects: preserve the first tool error, separate accessibility from capture/input capability, use one source-reviewed synthetic control without application imports, save readiness/result/normal teardown before classification, and distinguish observed failure from exact root cause. A provider failure should not trigger application reinstallation or a weakened runtime guard.

Evidence: [diagnostic findings](evidence/p032-driver-incident/diagnostic-findings.json), [source plan](evidence/p032-driver-incident/selfcheck-plan.json), [source review](evidence/p032-driver-incident/selfcheck-source-review.json), [actual capture result](evidence/p032-driver-incident/capture-result.json), [independent final review](evidence/p032-driver-incident/independent-review.json), and [publication SHA-256 manifest](evidence/p032-driver-incident/sha256.json). The manifest distinguishes raw-local SHA values in review from any LF-normalized public text. No private paths, tokens, scene contents or screenshot of the user's applications are included.
