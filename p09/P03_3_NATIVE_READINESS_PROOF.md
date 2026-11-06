# P03.3 native readiness proof — 2026-11-06

**P03_3_PRIMARY_TIMER_PAIR = PASS_WITH_LIMITS.** One owner-executed native read-only pair in the current primary Maya 2026.3, PID `195916`, recorded real ticks **1656 → 1660**, ages **0.328 / 0.203 seconds**, a stable owned callback and an idle Receiver on port `17556`. Both raw samples were persisted before verification; runtime/source guards passed and the finite observer stopped. **Historical archive and new model Send remain NOT_RUN.** No installed component or product source was changed for this primary check.

Authority: [Issue #33](https://github.com/VladChok/mesh-scout/issues/33), [Phase B decision](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6689044890), and the owner's later explicit chat authorization to use the current Maya after the old process guard refused entry. The owner requested a simple manual MEL command after file-picker difficulty, then executed it once and reported completion. [Binding handoff](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6689434414) records this scope change. The original source/isolated report is retained at commit `2ca0eabd6d44bd132d0bb0d31c669214e31b4bb9`; accepted installed source remains `2c1ca225cfcb4041444cc827578c14eb86602b79`.

## Minimal source decision

No Bridge, Receiver, recovery state machine or installed UI patch is needed. The new [entry builder](tools/p033_native_entry.py) creates a local owner-private `.mel` file with literal bindings. Before invoking the frozen probe it verifies Windows, main thread, exact PID/native creation, probe SHA, private-config SHA and absence of the one-use attempt marker. A wrong process or duplicate entry is refused before another pair can start. It does not refresh identity or silently rebind a changed process.

This is a local native script, not a remote execution endpoint. Autodesk documents [Source Script](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Scripting/files/GUID-B66020CC-1BBE-4EA1-B1DE-A288B044DD80.htm) and the [MEL Python command](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/Commands/python.html). The actual primary entry used the owner's manual MEL `source` command in Script Editor. A successful File menu selection or automated GUI operation is **not** claimed.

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

Both raw files were persisted before verification at monotonic `116929.781`. Runtime source/line-table/physical-file guard passed. Receiver thread and socket ownership were valid for the QA process. Scene UUID set/aggregates were unchanged. Recovery epoch/seen/attempt/phases/mailbox remained `0/0/null/[]/0`; no historical witness was consumed. The observer stopped/disconnected its own Qt timer and requested deferred deletion; the isolated process exited normally with code 0. WORKER retained raw local evidence; REVIEWER independently checked the raw files, timing math, guards, source pins, normal-exit provenance and owner wrapper. See [focused proof](evidence/p033-native-readiness/proof.json) and [independent review](evidence/p033-native-readiness/independent-review.json).

No broad CI, previous provider capture test, old Timer matrix or import QA was repeated. This isolated test covers the native entry and its two new refusal boundaries. The separate primary evidence below does not turn this into GUI-provider PASS, a full product audit or real GLB import PASS.

The [exact isolated harness](evidence/p033-native-readiness/isolated_runner.py) is retained as execution evidence. It expects the recorded disposable workspace layout and pinned baseline/probe; it is not an owner command or an installed component. Private launcher paths and complete raw records stay local.

## Actual primary entry and preserved old refusal

The old PID `116564` entry was attempted by the owner and refused with `P033_WRONG_PROCESS_HOLD` before `runpy` or an attempt marker. Earlier language-tab syntax errors also preceded probe execution. The old pair never ran. Its original probe/config/MEL remain unchanged; no reason for the process replacement is inferred.

Fresh external read-only evidence then found sole Maya PID `195916`, native creation FILETIME `134384541282788520`, the expected physical executable and sole loopback listener `127.0.0.1:17556` owned by that process. The owner explicitly approved using this current Maya for the same one read-only pair. A separate private candidate/output namespace changed only the top-level PID/creation assertion and three corresponding config values; all collector functions, port, freshness threshold, profile/API/source/scene guards remained unchanged. [Independent binding review](evidence/p033-native-readiness/current-195916-binding-review.json) passed before execution. This is not a silent automatic rebind of the old authorization.

| Bound artifact | SHA-256 |
| --- | --- |
| Current probe | `5ff3625f3bfaf183476e32c31d1d3daee3d7d43acfc77d73a3018b087a01844a` |
| Current private config | `1fe0d4e73bfa583353424c70948c77bd58888373f99c8d781fe38a211db96960` |
| Current owner MEL | `60bb01f6329899f7424c3805bf611d13f5780823f79c8bac441d1b5fe7e24719` |
| Old retained MEL | `308175b2a0c0f16463f69e48d060823f3750af788e3f4208cef416d3f145018a` |

The owner executed the current bound MEL once in the MEL tab and reported completion. Agent and reviewer then read saved files only. There was no second primary pair, agent GUI/input operation or HTTP request. Wrapper identity/hash/main-thread guards passed; the collector checked the expected profile/API/module roots and unmodified scene before scheduling its own finite Qt observer. Compiled-code/line-table/physical-source and listener checks ran **after** both raw captures, not before them.

| Captured field | Primary sample 0 | Primary sample 1 |
| --- | --- | --- |
| monotonic_time | 118676.687 | 118678.187 |
| tick_count | 1656 | 1660 |
| raw last_tick_at | 118676.359 | 118677.984 |
| last_tick_age, seconds | 0.328 | 0.203 |
| generation | 1 | 1 |
| timer enabled / owned callback / main thread | true / true / true | true / true / true |
| last_error / error events | none / none | none / none |
| queue / ready / uploads / active jobs | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 |
| busy / pending Receiver / cleanup pending | false / false / false | false / false / false |
| Receiver thread / same Receiver instance | alive / true | alive / true |
| scene named / modified / meshes / references | false / false / 0 / 0 | false / false / 0 / 0 |

Both ages independently recompute from the raw monotonic timestamps and remain below the unchanged 2-second predicate. The 1.5-second interval shows four real Bridge ticks, with matching `diagnostics()` values and stable generation. A stored callback handle alone does not prove dispatch; advancing ticks and accepted runtime ownership provide the additional evidence. The probe did not pump idle or sleep inside the callbacks. Maya's entire idle queue was not instrumented.

The runtime guard accepted these installed and loaded sources:

| File | SHA-256 |
| --- | --- |
| `mesh_scout_maya.py` | `300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c` |
| `mesh_scout_receiver.py` | `1b9be5f3ba9490ed54bd5b670e4e53967bdce4293b79c1c93b1a558e5064cbda` |
| `mesh_scout_recovery.py` | `200c1858a62f205c519ea3f11f56cc7dce860e952ff23e727526cae2e87c5809` |

The diagnostic observer stopped and disconnected its own timer and requested deferred deletion; no further diagnostic callback was scheduled. A live Qt object inventory was not queried. No Bridge lifecycle, scene save/reset/write, installed-file/ACL change, Chrome toggle, IDB mutation, signing/archive or model Send was performed. Scene preservation here means unchanged captured aggregate fields; this is not an object-by-object scene audit. Recovery-state preservation is supported by source/action scope, not a fresh before/after live IndexedDB comparison. The result is a bounded readiness observation, not a Receiver lease or a promise that the process stays idle indefinitely.

See [sanitized primary readback](evidence/p033-native-readiness/current-primary-pair-readback.json) and [independent raw-result review](evidence/p033-native-readiness/independent-current-runtime-review.json). Full raw samples/config/bound entry remain private. Their SHA bindings are retained. Existing isolated QA is reused; no repeated full QA or installation was needed.

**TIMER_NOT_RECENT did not reproduce in this current authorized pair.** No timer patch or relaxed threshold is justified by these measurements. They do not reconstruct missing values from the historical failed sample or prove its root cause. Computer Use remains externally held; supported owner-native entry supplied the evidence needed here.

## Concrete first-model fixture and remaining gates

One new owned GLB is ready: [P03.3 first cube](demo/p033-first-cube.glb), fixture UUID `d8196e49-2fe1-4b66-997f-8c6fe5426f49`, asset `P033_FirstCube_d8196e49`. It contains one cube, 24 UV vertices representing eight geometric positions, 12 outward triangles, one material and one embedded 2x2 PNG; no external resource URI. [Binary readback](evidence/p033-native-readiness/fixture-check.json) checked GLB structure, indices, winding, PNG CRC and SHA. This fixture has not been imported or sent.

| Artifact | SHA-256 |
| --- | --- |
| GLB, 2336 bytes | `6010b1ff3ea1a0ceda5fc1dace677db1946c49b57788ef375b15e0751d96836d` |
| Embedded/source PNG, 79 bytes | `528e722d7bf8c96896b12097b3c41b310dacc0b96a69b6b272212e266eb69218` |

The next decision is now concrete: **separately authorize Chrome activation and the installed automatic recovery action for historical UUID `fc90f416-1e6f-4eb9-a528-48b7774ccc6f`, payload SHA `c482332344389764c55c97f77f8f8c2b6868d2bf6f9ac2d0e458d2a4c86cf911`, using the genuine owner button and confirmation.** The existing signed Receiver handshake must run freshly within that operation; this diagnostic pair cannot substitute for it. Preserve the old evidence and permanent no-retry; do not clear IndexedDB or replay the old upload. Verify the resulting `active/archived_unresolved` state before requesting the separate one-new-GLB Send. No manual JSON, PowerShell or countdown is required by the installed recovery design.

The working Maya was read by the explicitly authorized finite observer; its product state and scene were not written. Installed modules, Chrome state, old session/IndexedDB, pairing, Native Messaging, ACL and FORGE were not changed. Chrome remains last-confirmed OFF, not a fresh browser attestation. Archive and Send remain separate owner gates under the linked Phase B decision. No merge or release.

Public evidence uses sanitized fields and SHA bindings; owner-private paths/config/raw records and the generated bound MEL file are not published. See [source manifest](evidence/p033-native-readiness/source-manifest.json), [entry manifest](evidence/p033-native-readiness/entry-manifest.json) and [publication hashes](evidence/p033-native-readiness/sha256.json). No merge or release.
