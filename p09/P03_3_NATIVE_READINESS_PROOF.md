# P03.3 native readiness proof — 2026-11-06

**PASS_SOURCE_AND_ISOLATED_NATIVE_ENTRY_WITH_LIMITS.** A supported Maya-native entry now has focused proof: select one local MEL file using **Script Editor → File → Source Script**. It runs the existing guarded two-point probe without Computer Use, pasted commands, JSON transfers or an HTTP health request. **Primary readiness, historical archive and real model Send remain NOT_RUN.**

Authority: [Issue #33, Phase A](https://github.com/VladChok/mesh-scout/issues/33). Actual source inspected at PR31 HEAD `f29f998b5bd02a1b7b7ac7ee226c5eb7d574f269`; accepted installed source remains `2c1ca225cfcb4041444cc827578c14eb86602b79`.

## Minimal source decision

No Bridge, Receiver, recovery state machine or installed UI patch is needed. The new [entry builder](tools/p033_native_entry.py) creates a local owner-private `.mel` file with literal bindings. Before invoking the frozen probe it verifies Windows, main thread, exact PID/native creation, probe SHA, private-config SHA and absence of the one-use attempt marker. A wrong process or duplicate entry is refused before another pair can start. It does not refresh identity or silently rebind a changed process.

This is a normal owner-selected local script, not a remote execution endpoint. Autodesk documents [Source Script](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Scripting/files/GUID-B66020CC-1BBE-4EA1-B1DE-A288B044DD80.htm) and the [MEL Python command](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/Commands/python.html). Source Script executes the file without using Load Script to replace the editor buffer. The actual owner menu gesture has not been performed or verified by automation.

The original probe remains byte-for-byte SHA-256 `436ca8af580628a04c8634cf02a01c6da3152dd4f10af1af654b15c7900def31`. Its existing eight tests are reused. It reads raw values first, persists both samples with fsync before resource/freshness predicates, and then verifies source/runtime identity. It only schedules its finite own Qt timer; it neither starts/stops the working Bridge nor pumps Maya idle inside the callbacks. No persistent callback, service, commandPort, AHK or input injection is added.

Actual source inspection confirms why alternatives were rejected: ordinary Receiver dispatch increments `recovery_activity_epoch` and calls `expire()` before routing health; `idle-witness` consumes the signed archival attempt/phase/nonce machinery. Neither is used as a passive readiness probe. The existing 15-second witness lifetime, authentication, full-state CAS and permanent historical no-retry remain unchanged. Installed `recovery.html` was read as a file only; its SHA matches the inspected HEAD. Chrome was not opened or toggled.

## One focused real isolated test

WORKER ran one Maya 2026.3 standalone process, API `20260300`, PID `193792`, with separate profile/application-data/import/temp directories and a QA-only pairing value. The exact accepted three Maya modules were copied into its isolated user-script directory. Only its own Bridge was started, on ephemeral port `53370`; no connection to working port 17556 or HTTP request occurred.

Actual MEL `source` exercised three boundaries: wrong-PID refusal before consuming a marker, one healthy two-point pair, then duplicate refusal with evidence unchanged. Only QA process identity, ephemeral port and private output/config locations differ from the frozen primary probe. Function AST equivalence after port substitution was checked. The outer standalone harness pumped Qt/Maya idle; the diagnostic callbacks did not. This is not proof of natural idle behavior in the user's open Maya.

| Captured field | Sample 0 | Sample 1 |
| --- | --- | --- |
| monotonic_time | 116928.265 | 116929.765 |
| tick_count | 3 | 6 |
| raw last_tick_at | 116928.203 | 116929.437 |
| last_tick_age, seconds | 0.062 | 0.328 |
| generation | 1 | 1 |
| enabled / callable owned callback / main thread | true / true / true | true / true / true |
| last_error / new error events | none / none | none / none |
| queue / ready / uploads / active jobs | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| scene named / modified / meshes / references | false / false / 0 / 0 | false / false / 0 / 0 |

Both raw files were persisted before verification at monotonic `116929.781`. Runtime source/line-table/physical-file guard passed. Receiver thread and socket ownership were valid for the QA process. Scene UUID set/aggregates were unchanged. Recovery epoch/seen/attempt/phases/mailbox remained `0/0/null/[]/0`; no historical witness was consumed. The observer removed its own Qt timer, and the isolated process exited normally with code 0. WORKER retained raw local evidence; REVIEWER independently checked the raw files, timing math, guards, source pins, normal-exit provenance and owner wrapper. See [focused proof](evidence/p033-native-readiness/proof.json) and [independent review](evidence/p033-native-readiness/independent-review.json).

No broad CI, previous provider capture test, old Timer matrix or import QA was repeated. This new test covers the native entry and its two new refusal boundaries. It is not primary GUI PASS, a full product audit or real GLB import PASS.

The [exact isolated harness](evidence/p033-native-readiness/isolated_runner.py) is retained as execution evidence. It expects the recorded disposable workspace layout and pinned baseline/probe; it is not an owner command or an installed component. Private launcher paths and complete raw records stay local.

## Prepared owner action

The local file **`P03_3_CHECK_MAYA_READONLY.mel`** is prepared in the owner's QA outputs folder and has **not been executed**. SHA-256: `308175b2a0c0f16463f69e48d060823f3750af788e3f4208cef416d3f145018a`.

It binds retained PID `116564`, native creation `134384430084648976`, the unchanged probe above and private config SHA `f7c4eb07fcc30abb3536031c5afdff8068b55ddbb330844c9d9eab1bca85f3a5`. The private config was not read or edited in this phase. Current primary identity and scene have **not** been freshly verified. If identity changed, this file will HOLD before consuming the pair; it must not be silently edited or retried.

**One next owner authorization:** permit one guarded read-only native check in the working Maya, including fresh external identity/source checks and private result readback. Once those checks match, the owner selects this file once via **Script Editor → File → Source Script**. Do not use File → Open Scene. No code, Console, PowerShell, JSON copying, countdown, install or restart is required. If it reports HOLD, stop; do not repeat or erase evidence. Issue #33 reserves this working-Maya execution for Phase B, so source/isolated acceptance does not execute it automatically.

No installed component was changed, so no installed-file rollback is needed. The wrapper has no archive/reset/restore/delete operation. Removing the unused local candidate is not a reason to change the protected session, original one-use marker or recovery evidence.

## Concrete first-model fixture and remaining gates

One new owned GLB is ready: [P03.3 first cube](demo/p033-first-cube.glb), fixture UUID `d8196e49-2fe1-4b66-997f-8c6fe5426f49`, asset `P033_FirstCube_d8196e49`. It contains one cube, 24 UV vertices representing eight geometric positions, 12 outward triangles, one material and one embedded 2x2 PNG; no external resource URI. [Binary readback](evidence/p033-native-readiness/fixture-check.json) checked GLB structure, bounds, indices, winding, PNG CRC and SHA. This fixture has not been imported or sent.

| Artifact | SHA-256 |
| --- | --- |
| GLB, 2336 bytes | `6010b1ff3ea1a0ceda5fc1dace677db1946c49b57788ef375b15e0751d96836d` |
| Embedded/source PNG, 79 bytes | `528e722d7bf8c96896b12097b3c41b310dacc0b96a69b6b272212e266eb69218` |

The safe sequence remains explicit: **native readiness PASS → separately approved owner archive button and genuine confirmation for the old UUID → independently verified `active/archived_unresolved` → separately approved one new GLB Send with fresh receipt and in-scene proof.** No source change bypasses the protected `prepared` gate, and the old upload must never be replayed. Readiness alone does not authorize or perform archive/Send.

Working Maya/Receiver, scene, installed modules, Chrome state, old session/IndexedDB, pairing, Native Messaging, ACL and FORGE were not changed. Chrome remains last-confirmed OFF, not a new live attestation. Computer Use remains an external provider HOLD; this supported owner-native route does not repair or bypass its driver.

Public evidence uses sanitized fields and SHA bindings; owner-private paths/config/raw records and the generated bound MEL file are not published. See [source manifest](evidence/p033-native-readiness/source-manifest.json), [entry manifest](evidence/p033-native-readiness/entry-manifest.json) and [publication hashes](evidence/p033-native-readiness/sha256.json). No merge or release.
