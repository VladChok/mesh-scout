> **Latest provider incident, 2026-11-06 — DRIVER_SESSION_OR_CAPTURE_FAILURE / BLOCKED_WITH_EVIDENCE.** One source-reviewed disposable Qt control reproduced the same capture timeout outside primary Maya; it closed normally. Exact cause and supported repair remain UNKNOWN. No primary GUI retry or Timer probe ran. See the [focused incident report](P03_2_GUI_PROVIDER_INCIDENT_REPORT.md) and its independent evidence review. The records below are historical; their OS/process observations were not refreshed during this provider-only stage.

---

> **GUI follow-on — FRIDAY [#6686797016](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6686797016), 2026-11-06: GUI_ENTRY_UNAVAILABLE / owner visibility confirmed; supported capture still fails.** Maya is readable through the supported accessibility API, but the single supported input failed. The approved Timer pair has not executed.

## Latest actual result

| Gate | Result |
|---|---|
| GUI capability review | Complete; normal activation documented, no separate restore or user-idle API |
| Current OS identity | Same PID116564, native creation134384430084648976; owned127.0.0.1:17556 |
| Supported state reading | Initial accessibility read PASS; post-owner combined capture HOLD |
| Supported input | **HOLD**: Tabs click failed geometry; after owner visibility confirmation, fresh window capture timed out |
| Editor preservation | Existing nonempty Python text unchanged; no new text or Execute |
| PRIMARY_TIMER_PAIR | **NOT_RUN / ATTEMPT_UNCONSUMED** |
| MAYA_RUNTIME_READY | **HOLD**; external identity is not an in-process Timer/scene result |
| CHROME | Not activated; last accepted state OFF, no new Chrome observation |
| HISTORICAL_ARCHIVE / NEW_SEND | **NOT_RUN** |
| Owner action | Visibility/noninteraction confirmed; no further owner technical action requested |

Three existing agents actually participated: WORKER reviewed only official supported-driver documentation; DIAGNOSTIC rechecked the frozen probe/config and absent attempt markers; independent REVIEWER assessed the evidence and stop boundary. The reviewed probe and eight prior fake tests were **reused**, without edits or reruns. No new product investigation, installation or real-Maya QA occurred.

Fresh read-only Windows observation at **2026-11-06T14:14:23Z** confirmed the same process/native creation/listener. The supported driver then returned the real known window and its accessibility tree without an explicit activation call. The Script Editor contained an existing command; focus was in its search field. It was not safe to type there or overwrite that buffer.

One supported click on the observed **Tabs** menu was intended to expose a separate empty tab while preserving existing text. It failed with the exact geometry error above. The mandatory read-only refresh showed the original editor value and search focus, with no opened Tabs menu or new tab evidenced. No repeated click, alternative injection, set_value, text typing or Execute followed. This turn did not emit a new `user input detected` refusal; at that initial observation owner noninteraction had not yet been confirmed. Accessibility readability is not a supported-input PASS.

The official API exposes ordinary `activate_window`, but no distinct restore/minimized setter, idle query, input-guard override or documented cooldown. Prior minimized and user-input errors do not establish a locked desktop, Escape or Timer failure. No helper reverse engineering, forced focus, permission change, AHK, commandPort, DevTools, restart or installed diagnostics workaround was attempted.

Following FRIDAY's explicit fallback, the owner was asked **once** to make Maya with Script Editor visible and leave it untouched, and confirmed doing so. One fresh supported window enumeration again returned the same identity; get_window rehydrated it. The single combined screenshot/accessibility observation then failed: **window capture timed out: timed out waiting on channel**. No further GUI input or activation followed. The independent reviewer accepted **OWNER_VISIBLE_CONFIRMED_CAPTURE_HOLD**. No further owner technical copy/paste or visibility retry is requested. The remaining blocker is the supported GUI tool's capture/input capability; restoring that capability is necessary before the same authorized pair can run. No alternate driver, helper reset, new service, process injection or new scope was attempted.

Evidence: [capability review](evidence/p032-gui-resume/gui-capability-review.json), [frozen probe readiness](evidence/p032-gui-resume/probe-readiness.json), [OS identity](evidence/p032-gui-resume/os-identity.json), [actual entry observations](evidence/p032-gui-resume/entry-observations.json), [independent review](evidence/p032-gui-resume/independent-review.json). Probe SHA remains `436ca8af580628a04c8634cf02a01c6da3152dd4f10af1af654b15c7900def31`; private config SHA remains `f7c4eb07fcc30abb3536031c5afdff8068b55ddbb330844c9d9eab1bca85f3a5`; only config exists and no attempt/raw/outcome marker was found.

**ROOT_CAUSE_UNKNOWN remains unchanged.** Working scene, installed11+2 files, Bridge lifecycle, Receiver HTTP, IndexedDB/status, pairing/Native Messaging, ACL and FORGE remain untouched. No archive, Send, merge or release. The necessary next step concerns repair of supported GUI capture/input capability, not an installation or a new Timer design. Changing tools or scope needs a separate bounded decision; do not substitute another owner code-entry relay.

---

### Prior report retained below

> **Standing finish-loop update — 2026-11-06, FRIDAY [#6686170955](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6686170955): BLOCKED_WITH_EVIDENCE — supported primary GUI entry unavailable.** The earlier sections below are the retained retrospective diagnosis, not a new runtime claim.

## Current bounded result

| Gate | Actual result |
|---|---|
| PRIMARY_TIMER_PAIR | **NOT_RUN / ENTRY_HOLD**; no new probe text entered or executed, no attempt marker or raw pair |
| MAYA_RUNTIME_READY | **HOLD**; same process and OS listener confirmed, new in-process pair still unavailable |
| CHROME | **NOT_ACTIVATED** in this task; last accepted state OFF, no fresh Chrome UI attestation |
| HISTORICAL_ARCHIVE | **NOT_RUN**; owner native click and explicit confirmation still required |
| NEW_SEND | **NOT_RUN / HOLD** |
| OWNER_ACTION | No report transfer, Console, Python command, JSON or timer requested |
| NEXT NECESSARY OPERATION | Restore a supported GUI/main-thread entry, then consume the already-authorized single pair in the same process; changed process requires HOLD |

### What actually ran

Three existing subagents were used: DIAGNOSTIC prepared the new probe and eight narrow fake tests; REVIEWER reviewed its exact source independently; the evidence worker reconciled the retained log metadata. No invented parallel runtime or primary test claim.

Fresh read-only Windows checks confirmed Maya PID **116564**, native creation FILETIME **134384430084648976**, and **127.0.0.1:17556 owned by 116564**. WMI's rounded microsecond value ends in 970; the native process value ends in 976 and matches the accepted launch. This is precision loss, not evidence of a different process. No Receiver HTTP or signing call was made.

The supported Windows driver initially exposed Script Editor's Python field and execute controls. A previous Codex command remained there; it was neither replaced nor executed. The subsequent required fresh observation reported **window is minimized**. After rehydrating the same returned window, activation returned **user input was detected in this window; call get_window_state before continuing**. The required refresh again reported **window is minimized**. Earlier screenshot capture also failed with **FrameArrived timed out**. Input stopped; no unsupported bridge, process injection, port command or blind execution was attempted. These are tool failures, not proof of a Maya Timer defect, locked desktop or owner Escape.

Owner-private journal readback contains only the 707-byte config. The single-use attempt marker, raw sample files and result do not exist. Config SHA256: `f7c4eb07fcc30abb3536031c5afdff8068b55ddbb330844c9d9eab1bca85f3a5`. Thus no diagnostic callbacks were registered and the one permitted pair remains unconsumed.

### Minimal diagnostic correction prepared

Frozen [probe source](evidence/p032-standing-loop/primary_pair.py), SHA256 `436ca8af580628a04c8634cf02a01c6da3152dd4f10af1af654b15c7900def31`, is a workspace-only observer, not an installed component. It binds its own SHA and process/profile, protects an unknown modified scene, persists both raw points before freshness/runtime predicates, uses a nonblocking Receiver-lock snapshot, and returns to natural idle between two callbacks. Its finite diagnostic Qt object is parented to the existing QApplication and cleans itself up. There are no Bridge lifecycle calls, new Bridge MTimer, sleeps, event pumping, HTTP, scene writes or signatures.

Eight targeted fake cases PASS: healthy pair; stale sample0 still preserving sample1; generation change; last_error; new error events; diagnostics failure; runtime guard failure; capture-error cleanup. [Results](evidence/p032-standing-loop/source-fake-tests.json), SHA256 `0f1a75e739c8dc2f4f8b9b827e07ae289f179121954fed3f7243e203d5b95347`. These validate the new diagnostic code only; they do not prove primary runtime. Accepted product CI, 11+2 installation evidence and the one real isolated Maya matrix below were reused, not rerun. Neither the **2-second freshness bound** nor the **15-second witness TTL** changed.

[Independent review](evidence/p032-standing-loop/probe-source-review.json) and [entry evidence](evidence/p032-standing-loop/entry-evidence.json) bind the ready source and the actual HOLD. A future primary PASS still requires independent review of BOTH actual raw samples, including diagnostic consistency, relevant events, advancing ticks, unchanged generation, exact source guard and idle Receiver. A source PASS does not activate Chrome.

### Evidence correction and safe boundary

[Log provenance reconciliation](evidence/p032-standing-loop/log-evidence-reconciliation.json), SHA256 `f268c11b5d9b1cc90eaf6ea850e1aff1bb595d752d1723fe1c06cd87c4594261`: the retained log is **7,993 bytes**, SHA256 `2c2cc5494b38980fc1956c299251d7f37295970467ca3df431692d18dd79a2f1`. The prior “initial empty” metadata incorrectly reused that nonempty digest. The historical zero-byte listing has no verified byte digest; actual historical emptiness or flush causality remains unproven. Original evidence was preserved.

**ROOT_CAUSE_UNKNOWN remains unchanged.** No product defect was proven by this blocked entry. No installed files/ACL, primary scene, Bridge lifecycle, pairing, Native Messaging, IndexedDB/status, FORGE or other extensions were changed. No restart/reinstall, Chrome activation, archive, Send, merge or release. Private config/paths and raw source identities stay private.

The exact remaining blocker is supported agent input into the existing Maya, **not missing owner installation permission**. The report is delivered directly to PR #31. No owner technical copy/paste or new broad study is needed.

---

## Retained retrospective report (before standing GO)

# P03.2 G1 — bounded TIMER_NOT_RECENT diagnosis

**ROOT_CAUSE_UNKNOWN. Confirmed observer evidence-loss defect. Isolated timer-mechanism QA PASS.**

Authority: [FRIDAY #6685394862](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6685394862). This task examined retained primary evidence and ran **one disposable mayapy matrix**. No current primary Maya/Receiver/GUI/process queries, restart, callback registration, Chrome activation, HTTP, IndexedDB operation, archive, model Send, reinstall or working-file/ACL/settings change was performed. Existing source/Windows CI was reused. Installed product remains `2c1ca225cfcb4041444cc827578c14eb86602b79`.

## 1. What is known, and what is not

The accepted primary sample 0 recorded 6 ticks, age 0.594 s, real loaded source guard PASS, Receiver/thread/owned 17556 PASS and idle queues. Sample 1 saved identity, then raised `TIMER_NOT_RECENT`. It did not save a tick count, raw clock values, age, `last_error` or `events`.

**Confirmed cause of missing evidence:** the observer asserts freshness at line 41 **before** constructing/writing its result at lines 42–43. On failure it writes only a stop marker and traceback. This is a control-flow defect in the diagnostic observer, not proof of a failed Bridge callback or a failed disk write.

**Cause of the actual second freshness failure remains UNKNOWN.** Startup/plugin activity delaying idle callbacks is a supported hypothesis. Observer overhead is possible but unmeasured. A permanently stopped callback, a clock fault, and causality from the Windows path patch are not established.

## 2. Retained timing and execution order

The observer runs synchronously on Maya's main thread via Qt: initial `singleShot(10000)`, then `singleShot(1500)` **only after** sample 0's JSON write, flush and `fsync` complete. It has no `sleep`, wait/join loop, external process polling or explicit event pumping. External shell polling in the installation task was in another process and did not execute a sleep in Maya.

The callback performs Maya read queries, path/file reads, SHA, source compilation and runtime verification, native process/listener checks, a receiver-lock snapshot and synchronous disk writes. These operations can occupy the main thread; their primary durations were not instrumented. The observer never removes or replaces the Bridge callback.

Retained file-write timestamps, shown in the owner's timezone **UTC+07**:

| Evidence point | Time on 2026-11-06 | Meaning |
|---|---|---|
| identity 0 written | 19:50:24.298152 | After initial identity work; not callback entry |
| sample 0 captured/written | 19:50:24.315294 | Tick 6, age 0.594 s |
| identity 1 written | 19:50:37.888867 | Before the final code/listener/freshness checks |
| stopped marker written | 19:50:37.904869 | Failure path |

Identity writes are **13.590715 s apart**. Sample 0 capture to identity 1 write is approximately **13.573573 s**. Identity 1 to stopped write is approximately **16.002 ms**. These are wall-clock/file observation points, not measured monotonic callback intervals. We cannot allocate the gap among sample-0 fsync, timer registration delay, late Qt delivery, sample-1 prefix work or unrelated main-thread startup work. In particular, “Qt was 12 seconds late” and “the observer blocked for 13 seconds” are not proven.

A later retained read of the startup log contains **7,993 bytes**, SHA `2c2cc5494b38980fc1956c299251d7f37295970467ca3df431692d18dd79a2f1`; an earlier inspection recorded 0 bytes. Buffering/visibility timing and final log completeness are not established. Its existing local timestamps show V-Ray initialization at **19:50:24**, plugin loading completed at **19:50:37**, and Arnold initialization at **19:50:17** and **19:50:37**. This overlaps the sample gap. It establishes concurrent startup activity, **not** which thread blocked which callback or how long. Raw logs, host details and private paths remain private; only sanitized timing facts are published.

[Autodesk's Maya 2026 MTimerMessage documentation](https://help.autodesk.com/cloudhelp/2026/ENU/MAYA-API-REF/py_ref/class_open_maya_1_1_m_timer_message.html) states that timer work is queued for an idle cycle and delivery is not guaranteed on schedule. [Qt's timer documentation](https://doc.qt.io/qt-6/qtimer.html#accuracy-and-timer-resolution) likewise allows late delivery under load. A stored handle or a Qt callback firing does not by itself prove sustained Bridge dispatch.

## 3. Existing diagnostics and heartbeat semantics

Inspected exact source: [`mesh_scout_maya.py`](https://github.com/VladChok/mesh-scout/blob/2c1ca225cfcb4041444cc827578c14eb86602b79/p09/payload/maya/mesh_scout_maya.py#L539), SHA `300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c`.

- `diagnostics()` is a resource snapshot. It returns ticks, generation, stored timer/callback presence, enabled state, nullable last-tick age, safe `last_error` and the bounded events list. It does not sign a witness, dispatch work or repair a callback. This task did not execute it in primary Maya.
- Stored `timer_callback_owned` means a reference exists; it is not an API assertion that Maya still dispatches it.
- Valid `dispatch` increments `ticks` and sets `last_tick_at = time.monotonic()` **before** calling `_tick`. An `_tick` exception records a `timer_tick` event and HOLD status, while the heartbeat may still advance. Tick progress alone is therefore not an import-success assertion.
- Stale generation, disabled dispatch or a changed receiver identity return before the tick update. Startup resets ticks/last time; the original snapshot omitted generation and error/event history.
- `last_tick_age` uses the same monotonic clock and clamps a negative delta to zero. A future diagnostic must retain raw `last_tick_at` and capture time as well as the derived age; missing primary raw values do not justify a clock/threshold diagnosis.
- The old observer did not call/capture these diagnostic error fields. Empty job queues do not substitute for `last_error/events` evidence.

## 4. One isolated real-Maya matrix

One new hidden mayapy process, API **20260300**, PID **149004**, exited normally with code **0**. Its Maya profile, scripts, LOCALAPPDATA, imports and temporary directory were confined to the disposable QA root; userSetup was skipped. Exact three product source copies were used; only the QA process selected ephemeral port **59961** instead of 17556. No HTTP requests or primary process queries occurred. The disposable scene's UUID/modified snapshot remained unchanged. Only the QA callback was removed in the negative control and only its own Bridge was stopped at cleanup.

All samples saved `sample_id`, monotonic time, tick count, raw last-tick time/age, enabled/callback state, main-thread/phase state, generation, `last_error` and `events` **before verification**. The timer period remained **0.4 s**, freshness rule remained **<2 s**, and the **15 s** signature TTL/product code were unchanged.

| Controlled phase | Observed ticks / age | Result |
|---|---|---|
| Healthy event processing, Qt-scheduled pair | 3 → 6; 0.046 → 0.375 s | Fresh and advancing; requested 1.5 s, measured callback-entry delay 1.516 s |
| Deliberate 2.4 s main-thread sleep inside QA Qt callback | 6 → 6; 0.391 → 2.797 s | Same freshness failure with intact timer fields |
| Processing events resumes after that block | 11 ticks; age 0.047 s | Callback resumes; no repair/restart needed |
| Qt-only event processing control | 11 → 16; final age 0.391 s | Timer advanced in this setup; Qt-only processing is not inherently starvation |
| Deliberately remove only the QA callback; continue processing events | 20 → 20; 0.109 → 2.515 s | Truly non-dispatched callback also yields stale age despite stored handle/owned/enabled fields |

Observer-style identity/fsync/code/listener work took about **0.031 s** per healthy QA sample. This is not a bound on primary startup costs or a measurement of the original observer. The forced sleep/removal are explicit controls, not events observed in the primary. Standalone event processing does not recreate the full primary GUI/plugin startup schedule.

The matrix lasted **12.687 s** after Bridge startup. Result SHA: `07e45efa99d8e8130dd56130b455fc8fb4e459dfae8b16139b9a8aa0a900f302`. The independent reviewer accepted the mechanism evidence and the remaining causal limits; no test rerun was needed.

## 5. Decision and minimal solution

| Candidate diagnosis | Primary evidence verdict |
|---|---|
| TIMER_OBSERVER_STARVATION | Mechanism reproduced under deliberate QA blocking; actual primary observer-caused starvation not proven |
| TIMER_CALLBACK_STOPPED | Negative-control mechanism reproduced; sustained primary absence under known idle servicing not captured |
| TIMER_SAMPLE_CLOCK/THRESHOLD | No supporting raw primary clock evidence; do not raise the threshold |
| ROOT_CAUSE_UNKNOWN | **Current primary verdict**; startup/idle delay is compatible with retained log timing |

The confirmed defect needs a **diagnostic-only correction**, not a Bridge installation: capture raw values at callback entry and persist them before assertions; record scheduling/entry/exit and I/O durations; keep expensive source/identity work out of the timed pair where existing trusted identity permits. Do not sleep or wait on the Maya main thread. Failure must preserve the sample and error/event history and stop cleanly. The capture-first pattern has been implemented and exercised **only in disposable QA**; the original primary observer/evidence was preserved.

**One next necessary operation:** after separate owner GO, run one bounded two-point, read-only snapshot of the existing primary Bridge **after ordinary startup is complete**, with the capture-first fields above and measured timing. Use a supported main-thread integration, return to Maya's normal event loop between points, and stop after the pair. No new Bridge timer, restart/reload, event-loop forcing, signing/Receiver HTTP, scene change, Chrome On or database action. New temporary diagnostic scheduling is itself part of that future explicit permission; it was not registered now. If the supported execution path is unavailable, remain HOLD rather than asking the owner to transfer JSON or perform timed Console steps.

Acceptance remains actual tick advancement, freshness under the unchanged <2 s rule, owned/enabled callback and captured error/event state. A failed pair remains HOLD and must not be silently retried or labelled permanent timer failure. **Current owner action: none.**

## 6. Reuse beyond Mesh Scout

- OBSERVE → CAPTURE → VERIFY → REPORT: never let a failed assertion erase the evidence explaining it.
- Record requested delay, actual callback times and I/O duration separately; distinguish monotonic heartbeat time from file/wall timestamps.
- Distinguish “handle exists,” “callback dispatched,” “work completed,” and “event loop could run.”
- Pair a healthy case with both a recoverable blocked-loop control and a genuinely removed-callback control. Keep fault injection isolated and labelled.
- Preserve known/unknown boundaries and the original threshold. Startup overlap is a correlation until timing evidence establishes causality.

Supporting evidence is under `p09/evidence/p032-timer-diag/`. **MAYA_RUNTIME_READY=HOLD; CHROME remains under the existing OFF gate; ARCHIVE/SEND=NOT_RUN.** No live status refresh was performed during this read-only diagnosis. No product-source change, merge or public release.


