# P03.3 — retirement STATUS diagnostics

**EXACT3_INSTALL_PASS / INDEPENDENT_POSTCHECK_PASS / PRIMARY_DIAGNOSIS_NOT_RUN.**

Source commit: `3983bc19d15cde7ea1834d1c99bb20430f4d6bc5`. The three-file diagnostic patch is now installed; activation and the current owner-state observation remain pending. It reports why the retirement button is unavailable without relaxing eligibility, changing recovery execution, archiving a row or retrying an old model.

The owner reported that the installed button was gray before any click and remained gray after one authorized extension Reload. No retirement operation or model Send followed. The retained **owner-triggered after-startup pair** recorded ticks **2346 → 2350**, ages **0.312 / 0.234 seconds**, and passed its runtime/Timer checks. This was separate from the original startup observation: its sample 0 recorded **5 ticks, age 7.734 seconds, HOLD**, and remains preserved. These are existing observations, not new measurements performed for this report. Neither identifies the current button's cause or authorizes clearing protected history.

## Change and exact update

STATUS now returns a bounded versioned capability and an allowlisted `state / stage / reason` tuple. The page distinguishes an unverified page context, source cohort, historical policy, missing or invalid retained bytes, an existing grant and local activity. Missing or malformed responses remain HOLD. It no longer infers that an operation previously began merely because a status read failed.

| Extension target | Candidate SHA-256 |
|---|---|
| `review-retirement.js` | `d2ef2e28a1a337cceeb7cad650e332a513ea70f949b895f08ebe7c9d53e54f6a` |
| `recovery-ui.js` | `638dd87b02f2cd2cc4b14ff1bfc58f29299b8b9b67c01a3a8b1563751b3da3a4` |
| `recovery-machine-cohort.json` | `7608c823645b354262a716da094eded852056f6e85c78d98c996b8f3b8ac122e` |

Only these three extension files change. Unchanged members of the thirteen-file runtime cohort were copied for portable source verification, not added to the installation scope. Maya modules, Receiver, native handshake, pairing, FORGE, execution guards and the protected Review remain outside this patch. The immutable `execute`, `inspect`, `rowIdentity` and remaining operative code retain their previous behavior.

## Evidence

| Check | Result | Limit |
|---|---|---|
| Focused status/UI tests | PASS — 12 | Isolated synthetic inputs; retained worker result |
| Operative regressions | PASS — 11 | Independently checked by orchestrator; no live operation |
| Actual isolated Chrome | PASS WITH LIMITS — 5 | Chrome 156.0.8078.80, fresh disposable profiles, exact candidate cohort |
| Independent final review | PASS | Final review record SHA-256 `07f486304738d513b359adc9f4cc5878b4303ad6ce2d3b69c5d44930f9b6850a` |
| Windows CI | PASS | [Run 42284861231](https://github.com/VladChok/mesh-scout/actions/runs/42284861231), job `128122930716`, exact source `3983bc19d15cde7ea1834d1c99bb20430f4d6bc5`; 12 focused +11 operative tests and all steps successful |
| Exact3 primary installation | PASS | One application, 3 replacements /0 new files; 44 total extension files, 41 neighbors preserved |
| Independent installed readback | PASS | Exact candidate SHA/security, directory and neighbor metadata/IDs, protected files, backup and journal independently verified |
| Chrome activation / current row diagnosis | PENDING / NOT_RUN | No current owner-row cause inferred from isolated QA or installed file hashes |
| Retirement / archive / model Send | NOT_RUN | No button, confirmation or live operation executed |

Two existing PR workflows also completed PASS: [42284861387](https://github.com/VladChok/mesh-scout/actions/runs/42284861387) and [42284861233](https://github.com/VladChok/mesh-scout/actions/runs/42284861233). They were automatically triggered by the PR history, not manually repeated QA runs.

Actual Chrome exercised the real extension page, runtime messaging, unchanged `ownerAuthority`, Chrome `getContexts` and actual STATUS implementation. READY enabled the button. Missing bytes returned `TARGET_PAYLOAD_ABSENT`; digest mismatch returned `TARGET_PAYLOAD_SHA`; capture-busy state returned `LOCAL_BUSY`; an unsupported grant returned `EXISTING_GRANT_HELD`. All four invalid cases disabled the button and displayed the specific HOLD reason.

Each case made two read-only STATUS observations: the normal UI request and one explicit request from that same extension page to record the returned tuple. There were no STATUS or owner-authority stubs. The exact synthetic old prepared-history verifier, seeded target data and capture state remained declared QA seams. These cases cannot prove which condition exists in the owner's current database.

Whole-database, target-row, local/session settings and runtime-function hashes remained unchanged in all five cases. Object-store record mutation counters, external fetch attempts and witness attempts were zero. The existing `store.snapshot()` uses a **readwrite transaction without record mutations**; this is not the strict G0 readonly-IDB exporter. The isolated package had no host or Native Messaging permissions, denied external fetches and used a dead proxy without loopback bypass.

The first Chrome attempt hit a harness-only wait error because READY intentionally has an empty status label. Its failure was retained. A reviewed follow-up changed only the wait condition, used a fresh profile/output root and passed all five original acceptance assertions. Product files were unchanged between attempts. No broad QA was repeated.

Chrome evidence: `CHROME_STATUS_QA_REPORT.md`, SHA-256 `110c4dfa89b527ff45885f0b3e9257fb43634204e871e5de4c6fb3280a2094f2`; final result SHA-256 `b8215cbadf9ddfbf73379259cc76852fe9d8982272880ce57ee0b63edcfaa273`; evidence manifest SHA-256 `1aa51dd71f6eaa1c498ab31e9cdce5e2465f55cec0c59bd295b0331a6c5fa490`. Five actual isolated screenshots are retained: READY, missing bytes, bad payload SHA, local busy and unsupported grant.

## Installation evidence

The owner reported extension Off and no active operations. These were **OWNER_REPORTED**, not browser- or OS-verified facts. A fresh private backup retained all three previous files. The exact helper and dependencies passed independent review before one bounded installation application.

| Installation evidence | Result / SHA-256 |
|---|---|
| Fresh private backup manifest identifier | `3738c0600b595c0b09ee6b0fdfc8ba2a6d2bdb62b5e0aaef434c667ceef6f3d2` |
| Exact3 helper | `338672c978c91be657f5af0dc60ddf72a1add7a534644b9239b90b4c9c0669a6` |
| Scratch forward/reverse | PASS; `29b705889f636a30379dd3a952a56ccbeeab6029985bab3c33829970d224bd3f` |
| Applied result | `PASS_EXACT3_EXTENSION_NOT_ACTIVATED`; 3 replaced, 0 created |
| Independent actual postcheck | `PASS_EXACT3_INDEPENDENT_READBACK`; evidence SHA-256 `81c47aa0a0512de694f7a00dd21a7d869d9497526916a7d6d30ea8787991b75a` |
| Installed after-snapshot identifier | `0e4cf37d6f3f7b7d702759b343870921bf312ef1df5dfda1426b4ee5e0fc7d07` |
| Measured installation scope | 44 extension files total; 41 unchanged neighbors; protected 15 files and Native Messaging state unchanged |
| Prohibited actions | Installed ACL setters 0; Maya actions 0; Chrome profile/database reads 0; archive and Send NOT_RUN |

The scratch reversal restored file bytes, ACL and owner metadata and preserved its neighbor. It does **not** claim restoration of the original FileID. For a known rollback, use the verified backups and reviewed bounded method with the extension Off, and restore only matching owned changes. Foreign drift is HOLD. No database restoration, mass ACL reset, old uninstaller, blanket directory replacement or automatic retry is permitted by this file rollback.

The independent actual postcheck at `2026-11-06T20:10:04.333275+00:00` confirmed all three candidate hashes, preserved security/creation attributes, recorded stage-to-target FileIDs, unchanged root/nested directory ACLs and IDs, and absence of all recorded stage files. All 41 other extension files retained their SHA, ACL, metadata and FileID. The protected 15 files, two Native Messaging files, recorded HKCU state and retained forensic evidence were unchanged. Three backups, three candidates, dependencies and the complete three-entry journal were independently verified. Journal SHA-256: `49891db347847b00df2989870c7776f1c37afcbcdfaf6034651f9fe7fa83b5f8`.

The reviewer made no installed writes, GUI actions, Maya calls, HTTP witness requests or Chrome profile/IndexedDB reads. The public prepared/scratch/installed/postcheck summaries, rather than private backup contents or raw owner data, support this report.

## Next operation

Final source review, exact-commit CI and independent installed readback are accepted. The owner has been asked to enable only Mesh Scout and open its recovery page to read the new diagnostic reason. Activation and that result are still pending in this report. No Maya restart, Receiver change or full reinstallation is needed.

Do not press the retirement button or Send during this observation. The displayed reason determines the next safe action. Until it exists, the primary cause remains **UNKNOWN** and the historical HOLD is preserved. Installation does not declare that HOLD cleared. No database mutation, automatic retry, merge or public release is part of this patch.

Publication should include this sanitized report, exact three-file manifest, source tests, final CI/review records and the isolated Chrome evidence. Exclude raw database rows, private owner paths, pairing/authentication material, scene contents and private backup records.
