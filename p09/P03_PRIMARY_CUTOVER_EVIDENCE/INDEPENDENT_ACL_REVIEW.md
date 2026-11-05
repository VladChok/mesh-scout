# P03 primary cutover — independent ACL guard HOLD

**Verdict: BLOCKED_WITH_EVIDENCE. Do not apply, repair ACLs, rebaseline, activate Chrome or start Maya.**

Authority reviewed: FRIDAY comment6663272774, conditional17-target cold cutover from accepted source pin028e110. That authority requires stopping on unexplained security drift and does not permit an ACL reset or silent baseline change.

## Independently confirmed current drift

I re-read the current installed security/content snapshots and compared them with the accepted preflight manifest and the captured fresh guard failure:

- Extension parent:4→6ACEs. Only `sddl` and `aces` changed; owner, group, descriptor control and protection state remained the same.
- All28 extension files have changed security descriptors:24 changed4→5ACEs,4 changed4→6ACEs.
- Every one of the40 installed file SHA values remains unchanged. No captured file metadata/timestamp/attribute change was found.
- All6 USER Maya modules, all6 application-mirror modules and both corresponding parents remain unchanged.
- `userSetup.py`, pairing, Native Messaging manifest and native executable remain unchanged.

The two additional parent entries are explicit inheritable Allow ACEs with mask `0x1301bf` (Modify-class rights, including delete; no WRITE_DAC/WRITE_OWNER). Relative principal comparisons, without publishing raw SIDs:

1. The first principal already existed in the old extension descriptor with read/execute rights. Its new Modify ACE exactly matches an ACE in the old USER-script parent. It is not the installed owner or the QA foreign-owner fixture principal.
2. The second principal is absent from both the old extension descriptor and old USER-script parent. It is not the installed owner or QA foreign-owner fixture principal. A separate default-execution-token read shows this principal **is a group in the current sandbox execution token**. The default execution user itself matches the QA foreign-owner fixture owner.

These facts are structurally consistent with a tool permission overlay, but **do not establish the actor, exact application time, permanence or causal origin** of the ACL modification. No Security audit/privilege-enabling investigation was performed. Do not label the drift malicious or definitively tool-caused from these snapshots alone.

## Why this is a complete stop, not a partial deployment

The runner's `prepare()` order is:

`roots_guard → os_cold → full_guard → new approved backup directory creation → copies/staging`.

`full_guard` compares the captured root security through `same_security` and raises `ROOT_SECURITY_CHANGED` before the new approved backup directory is created. I confirmed that directory and its public prepared record are absent and that no installed `.meshscout-p03-stage-*` file is present. No candidate swap, new P03 payload file, automatic retry or rollback occurred.

Importing the runner/helper defines their functions; the relevant private-directory ACL setter is below the failed guard and was not reached. This static observation does not identify the external ACL-changing actor. The approved17-target transaction was **not executed**.

## Evidence and limits

Sanitized machine-readable evidence: `P03_CUTOVER_ACL_HOLD_INDEPENDENT.json`, including current per-role comparisons, added-ACE relative classifications, token-group association and production-runner SHA. Raw SIDs, installed absolute paths, config contents, scene contents and tokens are intentionally omitted.

This review performed installed reads and token metadata reads only. It did not touch installed files/ACLs, Chrome controls, Maya/process state, the receiver/port, registry, scene, pairing or FORGE. Earlier completed source/scratch QA was not rerun. SACL remains unverified without requesting privilege changes.

Continuation requires a separately evidenced reconciliation of the observed permission state. Restore or otherwise resolve the approved baseline through an explicitly reviewed permitted mechanism, then re-observe the exact root/file descriptors and fresh Off/idle/OS gates. Do not normalize all files, accept the wider descriptor by convenience, reuse a stale Off proof or start the transaction under the present mismatch. No primary UI or import acceptance can be claimed from this attempt.
