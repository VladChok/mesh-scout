# Windows Computer Use: readable accessibility, unavailable input geometry and capture timeout

Prepared for provider triage; **not submitted**. No private paths, session transcript, editor text, scene content or credentials are included.

Environment metadata: Windows 10 Pro 22H2, build 19045.4957; desktop package `OpenAI.Codex` 26.1027.3384.0; installed `computer-use` plugin 26.1027.30824, documented `@oai/sky` Window2 API. Native helper binary version was not inspected. The target was Maya 2026.3.

Retained reproduction sequence (not rerun for this report):

1. Select the existing application window from `sky.list_windows()` and rehydrate the returned identity with `sky.get_window()`.
2. `sky.get_window_state({include_screenshot:false, include_text:true})` succeeds and exposes the editor's controls.
3. A single `sky.click()` on a freshly observed menu element returns `coordinate input geometry is unavailable`.
4. Required accessibility refresh succeeds; no submenu or text change is evidenced. No click retry or alternate input follows.
5. Owner makes the application visible and reports not interacting with it.
6. Fresh window enumeration and rehydration succeed. One combined screenshot/accessibility observation returns `window capture timed out: timed out waiting on channel`.
7. Stop. No command was pasted or executed. No additional capture, activation, scene action or product patch was performed.

Expected: the supported client either supplies usable fresh input geometry/capture for the owner-visible window or gives a documented actionable capability reason. Observed: accessibility can be readable while menu input geometry and screenshot capture are unavailable.

Earlier separate attempts also returned `FrameArrived timed out`, and one activation was refused with `user input was detected in this window`. These are distinct observations; this report does not infer that the user-input guard caused the later timeout. No override was used.

Classification before the disposable control: **UNRESOLVED_PROVIDER_CAPABILITY**. At that stage the retained primary-window evidence alone did not distinguish provider/session capture failure from Maya-specific geometry. This was not evidence of a failed Maya timer or Mesh Scout runtime defect.

One subsequent approved disposable control ran on 2026-11-06, 14:45:23-14:46:23 UTC. An existing interpreter hosted a static PySide6/Qt 6.5.3 widget with synthetic content only; it did not import Maya or Mesh Scout. Its first-paint record showed visible/exposed, not minimized, inactive, 420x180. The supported provider returned one matching window. Exactly one combined `sky.get_window_state` screenshot/accessibility call returned the same `window capture timed out: timed out waiting on channel`; no screenshot was returned. The window remained inactive and closed itself normally after 60 seconds with exit code 0. No activation, input, capture retry or forced teardown was used.

Final observed-boundary classification: **DRIVER_SESSION_OR_CAPTURE_FAILURE**. The capture timeout reproduces beyond the working Maya window. The exact provider/session/graphics cause remains **UNKNOWN**, and input capability was not tested on the control. This deliberately inactive control was not a foreground-input test or a matrix of toolkits, monitors, renderers or environments. No primary Maya retry followed.

Targeted user configuration has no explicit `computer_use`/`computer_use.windows` table or relevant computer/cua/browser feature override. That does not establish effective app approval or managed policy. A bounded metadata-only survey did not resolve a relevant Windows provider log; unrelated login log contents, session transcripts and raw editor data were excluded.

The [official troubleshooting page](https://learn.chatgpt.com/docs/reference/troubleshooting) documents feedback and issue reporting, and warns to inspect logs before sharing. No documented repair for these exact error strings was established. The [official Computer Use page](https://learn.chatgpt.com/docs/computer-use) describes normal foreground/active-desktop operation; satisfying those requirements is not a guaranteed fix for this incident.

Provider questions: which supported diagnostic identifies missing coordinate geometry when accessibility is available; where can Windows capture-provider logs be obtained safely; and is this app/plugin/OS combination affected by a known capture defect? No settings change, helper repair, permission expansion, tool installation or restart has been attempted. Production testing remains HOLD until supported input is restored.
