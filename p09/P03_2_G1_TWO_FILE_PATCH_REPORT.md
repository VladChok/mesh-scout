# P03.2 G1 — primary Windows path patch, actual result

**PATCH=PASS / MAYA_RUNTIME_READY=HOLD / CHROME=OFF / ARCHIVE=NOT_RUN / NEW_SEND=NOT_RUN**

The Windows path correction passed against the real code loaded by primary Maya. Overall readiness is held because the second bounded observation failed `TIMER_NOT_RECENT`. Chrome was therefore not enabled. No automatic retry, second restart, rollback, archive or model Send was performed.

Authority: [owner GO / FRIDAY #6685002397](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6685002397). Frozen installed source: `2c1ca225cfcb4041444cc827578c14eb86602b79`. Previously accepted source review and CI were reused, not rerun.

## PATCH — PASS

The owner handled protection and normal closure of the modified Maya scene, and confirmed Mesh Scout Off. Fresh OS checks found no Maya process or listener 17556. The scoped Chrome registration confirmed the existing extension ID/root and disabled reason `[1]`.

Fresh owner-private backup contains exactly two originals, their SHA/security/metadata and the guarded journal. All previous backups/forensic evidence were retained. One forward/reverse rehearsal on two copies passed with restored SHA, owner, DACL and metadata. Independent frozen-helper review passed before production writes.

Exactly two existing files were replaced using guarded same-parent staging/ReplaceFileW. No new runtime files or installed ACL setters were used.

| Target | Verified before SHA-256 | Verified after SHA-256 |
|---|---|---|
| Active USER `mesh_scout_recovery.py` | `ddf0a470f743d15405990b3f6f9f41b80f834dbd63126f2e50fb012506f3defe` | `200c1858a62f205c519ea3f11f56cc7dce860e952ff23e727526cae2e87c5809` |
| Extension `recovery-machine-cohort.json` | `8f4146da6ce211201fef9d712bd0e36190045d7bcd356065a4e78ae88c6d6a3d` | `330c0d9968f0bd24f6522d65f14f064598c3c9a1736b4a2c64c6bfd3386090ad` |

Independent actual readback passed: both targets' original owner/DACL/inheritance/attributes/creation metadata; 43 extension files with 42 unchanged neighbors and FileIDs; all 510 other USER files in the fresh cold baseline; roots/directories; protected14 including APP mirror six, pairing and userSetup; Native Messaging files and registration. Only the two replaced targets acquired their staging FileIDs. Expected CPython caches from the preceding normal startup were explicitly identified in the initial audit; their security remained checked. No cache deletion or blanket drift exception was used.

Backup manifest SHA: `f7bf360c71f47a8b694edac8032f3a9aca23ad1d245ab036f93c641321d2988f`.
Post-install manifest SHA: `2eecec1abc7c2009176ef51426ef91648fa5965c800dcea0cdde139bf1f22d6a`.

## MAYA — path guard PASS; runtime readiness HOLD

One normal launch used the unchanged primary profile and executable, without a scene-file argument. Process PID `116564`, native creation FILETIME `134384430084648976`, Maya API `20260300`. No hot reload or Bridge lifecycle command was issued by the observer; existing startup ran normally.

The first completed read-only sample proved:

- all three real loaded USER modules matched the cohort, including recovery helper SHA `200c1858…`;
- the actual code, line tables and physical-source guard passed;
- Receiver, HTTP thread, owned enabled timer/callback and loopback `17556` ownership passed;
- timer ticks `6`, last tick age `0.594 s`, queues/uploads/active jobs all zero;
- unnamed, unmodified scene with zero meshes/references; no observer scene write.

The second observation passed its identity checks but stopped at the freshness predicate:

```text
AssertionError: TIMER_NOT_RECENT
last_tick_at is not None and monotonic() - last_tick_at < 2
```

The exact second tick age/value and tick count were not recorded. There is no completed sample 1 or success-detached marker. Sustained timer advancement and scene equality across both samples are therefore **not proven**. The stopped-on-error marker confirms zero remaining diagnostic timers and no retry. This evidence does not prove permanent timer failure or that the path correction caused the problem. Cause: **UNKNOWN**.

Independent review of these retained results agrees: real Windows path guard PASS, overall runtime readiness HOLD. No new runtime probe was run by the reviewer.

## CHROME — safely OFF

Final read-only OS/registration checks still found PID `116564` owning `127.0.0.1:17556`, both installed candidate SHA values intact, protected14/Native Messaging unchanged, and Mesh Scout disabled (`[1]`) at its original root. Activation and operator-UI QA were not attempted because the runtime gate failed.

No working IndexedDB or directStatus operation was issued. Retained forensic files remained preserved; this report does not claim a new semantic full-database/status snapshot. FORGE, pairing, other extensions and unrelated runtime files were not edited. No merge or public release.

## REMAINING

The sole activation blocker is the failed second timer-freshness check. Next work should be one bounded read-only diagnosis of the current timer/main-thread state and startup timing, preserving the stopped observer evidence. No reinstallation, blind restart/reload, cache clearing or callback repair is indicated by the present evidence. Keep Mesh Scout Off until runtime readiness is established.

No owner Console/JSON/countdown action is requested now. Historical archival still requires a separate genuine owner button/confirmation after runtime readiness; installation did not authorize or perform it.

Sanitized supporting artifacts are under `p09/evidence/p032-path-patch/`: `installation.json`, `independent-postcheck.json`, `runtime-result.json`, and `final-os-chrome-state.json`. Private originals, full ACL/metadata, journals and traceback stay in the owner-private QA backup.
