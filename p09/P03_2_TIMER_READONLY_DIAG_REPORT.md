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
