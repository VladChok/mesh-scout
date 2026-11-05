# P02 primary preflight · independent review

**PASS for preparation and scratch recovery proof. Production cutover remains NOT_AUTHORIZED.**

Reviewed the prepare-only helper and independently executed its scratch transaction on the three actual owner-private backup/candidate byte payloads. Final reviewed helper byte SHA-256: `875db2aaea9bf7c91ea3b7dc5c9f9496de6c13efc9b03d5bf6ece22c4ff6ea6d`. Source provenance remains reviewed P02 executable commit `c918222343d44be03e2c769b8c227a753e334aea`; this review concerns new deployment preparation, not a repeated P02 GPU/DCC acceptance run.

## Independent observations

- Four containment negatives—traversal in private work/output and attempted installed-root work/output—were rejected before any mkdir. The current helper rejects `..`, validates existing ancestor reparse status, resolves destinations and enforces explicit workspace roots. No production apply/rollback entry exists.
- Read the privately captured originals and verified all three backup hashes against both the manifest and original inventory; candidate hashes match that manifest. Verified owner+SYSTEM-only ACL principals and allow entries on the private root, manifest, backup/candidate directories and their children. The original target owner also equals the current Windows token user.
- Created only a new isolated reviewer scratch subtree. It cloned the **actual three original byte payloads**, original SDDL/owner/group/control/ACE records, original Win32 creation/write ticks and attributes. Each initial cloned snapshot had to equal the captured original before replacement.
- Performed all three candidate swaps using same-parent/same-volume stages and reversed all three from saved backup bytes. The resulting snapshots exactly equalled originals, including bytes, security and captured creation/mtime/attributes. The protected neighbor remained unchanged.
- Independently passed foreign content, target-security, parent-security and cohort guards; missing/tampered backup guard; stop after a partial change; and injected `OSError` immediately after successful Windows replacement. The uncertain operation remains an INTENT, never a verified success; no automatic retry/rollback occurred.
- Reproduced the historical restricted-stage DACL transfer regression entirely on copies, verified the safe same-parent alternative, and left the three actual private backups unchanged after the test.

## Review findings resolved before PASS

The first draft had insufficient destination containment, synthetic `OLD:filename` baselines rather than actual backup data/metadata, no protected-source25 comparison, incomplete child-backup privacy checks and a non-injected uncertain-write example. Root corrected these. A subsequent lexical `Path.absolute` / `is_relative_to` traversal gap was also corrected and independently negative-tested.

The reviewer's first own harness run incorrectly assumed its sandbox-created scratch-directory owner was the same as the escalated backup owner. It stopped before the transaction. The harness was corrected to the captured backup owner, which independently equals the current execution token user; only reviewer-owned scratch permissions were restored. The corrected independent run passed. This was a reviewer harness issue, not an installed change.

## Limits and disposition

SACL remains **UNVERIFIED_NO_PRIVILEGE_REQUEST**. No owner/group/SACL setter or privilege enabling was used. The policy is to stop on a future identity/ACL ambiguity, not to repair the installed cohort automatically. Review did not read installed-file content or ACLs; invalid-destination validation may stat existing ancestor directories. Fresh installed28 inventory, browser-loaded root/enabled/idle confirmation and final source/backup recheck remain root's acceptance evidence.

No Chrome/Maya GUI, reload, Send, installer, receiver request, registry operation, Structura action or integration-repository edit was performed by the reviewer. No source deployment permission is implied. Root must keep cutover gated on fresh owner/FRIDAY authorization and a disposable-scene check for any later one-Send test.

Evidence: `review-result.json` contains the sanitized independent execution result; `review_preflight.py` reproduces the reviewer procedure using the private prepared backup. Raw SIDs, SDDL and private backup paths are intentionally excluded here.
