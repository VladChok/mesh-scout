# P03 ACL RECONCILIATION Р’В· READ-ONLY / SCRATCH-ONLY

**BLOCKED_WITH_EVIDENCE** Р’В· production ACL writes0 Р’В· P03 NOT INSTALLED.

Decision: the extra ACEs persist. A two-directory correction and rollback work on isolated copies, but the historical DACL of `vendor/webglripper` is not captured in the accepted originals. Its proposed target is derived from inheritance, not an authenticated historical descriptor. Therefore this is **not** `ACL_RESTORED_BY_SUPPORTED_LIFECYCLE_VERIFIED` or `READY_FOR_OWNER_NARROW_ACL_RESTORE_APPROVAL` under the current exact-original restoration requirement. No production correction or cutover was executed.

Authority: [FRIDAY6663770535](https://github.com/VladChok/mesh-scout/pull/22#issuecomment-6663770535), following the accepted blocked report at `908e682838b7385114a2454ad40561bb4eca461f`. Source pin remains `028e110080eef83ca7e88087b5dd52cf533de56f`.

## Supported permission lifecycle

The actual prior control was the exposed `request_permissions` tool, which granted additional filesystem write access with scope `turn`. This audit made **no new filesystem permission grant**. The active tool is additive and exposes no revoke argument. Installed CLI0.160.0 help (`--help`, `sandbox --help`, `debug --help`, `app-server --help`) exposes no filesystem-grant revocation command. Its generated static protocol confirms grant scopes `turn`/`session`, default `turn`, and no filesystem-revoke request. `remoteControl/client/revoke` concerns remote clients, not filesystem permissions. No daemon was connected, permission RPC attempted, configuration changed, logout performed or app restarted.

Official [Windows sandbox documentation](https://learn.chatgpt.com/docs/windows/windows-sandbox) describes ACL-based legacy Windows isolation. [Permissions](https://learn.chatgpt.com/docs/permission-modes) and [agent approvals/security](https://learn.chatgpt.com/docs/agent-approvals-security) distinguish sandbox permissions and approval policy. These inspected pages do not document a control that removes this on-disk grant or guarantee that turn expiry removes ACEs. Static CLI0.160.0 protocol is evidence about that installed CLI, not proof of all desktop internals. No supported revoke action was found on the inspected surface; none was executed. The absence of a new grant does not prove physical revocation of a prior grant.

Fresh snapshots in this later turn still differ. Thus an ended turn is **not evidence of ACL restoration**. Token-group association and prior grant timing remain consistent with a tool overlay, but do not establish actor, causality, persistence mechanism or application time. No unrelated profile/log/security database was queried to infer those facts.

## Exact current comparison

Primary read-only snapshot: **2026-11-05T16:52:52Z** (23:52:52 +07). Original owner token, non-admin. Original private manifest SHA256 `c0fcc4ca7ad1daeb485acb2e6cd334775bdf493ba794e8e099c37e44035222d6`; all40 original backup bytes match their recorded SHA. Independent review also compares the accepted security commitments and older P02 snapshots; this is not a new security baseline.

| Object/state | Result |
| --- | --- |
| Extension root | HOLD:4РІвЂ вЂ™6 ordered ACEs, two explicit inheritable Allow/Modify entries (`0x1301bf`, flags`0x03`); owner/group/control33796 and unprotected inheritance unchanged |
| 24 root-level files | HOLD:4РІвЂ вЂ™5 ACEs, all inherited (`0x10`), including merged wider rights for an existing read principal and a new principal |
| Four vendor files | HOLD:4РІвЂ вЂ™6 ACEs, all inherited; an additional third Modify principal is absent from the extension-root ACEs |
| `vendor` directory | Five inherited entries, no explicit entries; additional diagnostic read only |
| `vendor/webglripper` directory | Seven entries: two explicit inheritable Modify entries plus five inherited entries. Explains why root-only correction leaves four files different |
| All40 installed files | PASS: SHA and captured non-security metadata unchanged; extension inventory exactly28, P03 new six files absent |
| USER6 / APP mirror6 / protected4 | PASS: unchanged security/metadata/bytes, including userSetup, pairing, native manifest and native host. No registry writes or new registry audit |
| Maya/port | Changed since the old closure proof: fresh OS read16:53:20Z saw Maya PID64148, creation16:37:05.813947Z, expected executable, owning loopback17556. Profile, scene, loaded modules and readiness are **not inferred**. No process/HTTP/GUI action was performed |
| Chrome | Owner's preceding Off reply retained as historical confirmation. No new Off/On/Reload/Preview/Send or profile read was performed |

[Per-object evidence](P03_ACL_RECONCILIATION_EVIDENCE/CURRENT_DACL_DIFF.json) contains exactly root+28 ordered before/current DACLs with stable pseudonyms, masks, type/flags, inherited/explicit classification, owner/group equality, control flags and descriptor commitments. The private alias map retains exact SIDs/SDDL; raw identities, absolute private paths, tokens and scene contents are excluded. Root descriptor still matches the previous HOLD. Earlier per-file raw current descriptors were not captured, so matching count patterns are not claimed as complete per-file equality with that older observation.

## Minimal candidate plan Р’В· NOT EXECUTED / NOT APPROVED

The smallest tested correction uses **two direct DACL writes**: (1) extension root to the accepted original DACL; (2) `vendor/webglripper` to its parent's inherited policy, removing its two explicit Modify entries. Windows propagation also changes the intermediate `vendor` directory and28 file DACLs: **31 objects affected**, not only two. No individual file DACL setter or content replacement is needed in the tested closed tree. Root-only restoration restores24 files and leaves four different.

The original root and28 original file descriptors are authenticated. The bounded search of known accepted QA backups found no historical nested-directory descriptor. Consequently operation2 would establish a **reviewed derived directory policy**, which cannot silently be called exact historical restoration. The new nested principal is not authority to remove it. This provenance/policy gap is the remaining approval blocker even though propagation tests pass.

Before any future approved action:

1. Resolve that gap: obtain a trustworthy original nested-directory DACL, or have FRIDAY/owner explicitly review and approve the precise derived nested policy and its impact. If only exact historical restoration is acceptable, remain HOLD. Also reconcile the permission mechanism with supported product controls/support; do not assume no active component can re-add grants.
2. Use an ordinary owner-run, non-admin action whose token equals the installed owner and already has the needed DACL authority. Never use a foreign sandbox token plus newly granted Modify rights, enable privileges, expand permissions, change owner/group/SACL/protection, or reset ACLs recursively. No production repair entry point was produced by this task.
3. Refresh the complete closed tree (root, exactly two known subdirectories,28 files, no extra empty directories/reparse points), FileIDs and exact predecessor descriptors, all40 SHA/metadata and protected4. Verify fresh consumer/idle state. PID64148 is new relative to the prior closure evidence; a later install requires its own authorized process/profile/scene/exit proof. Chrome Off is not assumed from old evidence.
4. Create a new private owner+SYSTEM backup of the **current pre-repair**31 descriptors and40 bytes/metadata, plus original evidence, target descriptors, aliases and explicit six P03 absences. Verify backup bytes/security/commitments and a restoration drill on new copies before any production write. Preserve existing backups.
5. Journal each intended directory DACL change privately with durable INTENT, exact before/target descriptor commitments and FileID. Use DACL_SECURITY_INFORMATION only; owner/group/SACL pointers NULL and no protection-flag change. After each call read the full closed tree, verify the predicted propagation, all content/metadata and protected neighbors, then VERIFIED. This is not a multi-object atomic transaction. Any unexpected principal, file/directory, identity or state is HOLD.
6. On an error/uncertain result, stop without retry or automatic rollback. Reconcile current state read-only with the durable INTENT. A separately approved guarded rollback restores the **fresh pre-repair security**, in reverse order: nested directory then root, with exact predecessor checks and full afterchecks. Never use a stale before snapshot to erase a foreign edit. Repair and P03 payload installation remain separate gates.

## Scratch evidence and independent review

New narrow ACL simulations, not a rerun of accepted19 deployment tests or source QA: **12/12 PASS**. A closed scratch clone reproduces all28 actual current security/file snapshots; root-only24/28 restoration, two-setter28/28 restoration, exact reverse rollback, foreign bytes/DACL/extra file/empty-directory refusal, tampered backup-descriptor commitment refusal and actual injected `OSError` after OS success but before VERIFIED are covered. The injected failure leaves durable INTENT and stops; guarded rollback is explicit. It is a same-process fault test, **not a process-death or power-loss test**. Owner/group/control/protection and original28 content/metadata match after the simulated correction. The nested policy remains labelled DERIVED.

Scratch helper private SHA256 `db766aa1262d2237e4c3245ffd2cd7e9444068867f97182d57ebc1541e3c1973`; no installed destination or production-apply mode. [Root scratch evidence](P03_ACL_RECONCILIATION_EVIDENCE/SCRATCH_ACL_RECONCILIATION_V3.json). Independent reviewer executed the final helper once: **12/12 PASS**, then confirmed all40 current file snapshots, all five captured parents and protected4 exactly equal their fresh pre-test state. Existing drift was not repaired. Final report/plan/privacy review required no factual correction. See [independent review](P03_ACL_RECONCILIATION_EVIDENCE/INDEPENDENT_ACL_RECONCILIATION_REVIEW.md), [original provenance and ordered independent diff](P03_ACL_RECONCILIATION_EVIDENCE/INDEPENDENT_CURRENT_ACL_PROOF.json), [bounded nested provenance search](P03_ACL_RECONCILIATION_EVIDENCE/INDEPENDENT_NESTED_ACL_PROVENANCE_PUBLIC.json), [independent scratch](P03_ACL_RECONCILIATION_EVIDENCE/INDEPENDENT_SCRATCH_V3.json), [postcheck](P03_ACL_RECONCILIATION_EVIDENCE/INDEPENDENT_SCRATCH_POSTCHECK.json), and [permission lifecycle inspection](P03_ACL_RECONCILIATION_EVIDENCE/PERMISSION_LIFECYCLE_INSPECTION.json).

**FRIDAY decision required:** retain `P03_DEPLOYMENT=HOLD`; distinguish a new, explicitly approved derived nested ACL policy from exact historical restoration. Current evidence authorizes neither production repair nor installation. No automatic Send, Maya lifecycle change, Chrome activation, source-QA rerun, FORGE work, installer, merge or public release occurred.
