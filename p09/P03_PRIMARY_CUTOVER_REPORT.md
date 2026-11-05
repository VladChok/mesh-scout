# P03 PRIMARY COLD CUTOVER

**BLOCKED_WITH_EVIDENCE** — fresh ACL guard failed before backup/staging/payload writes. P03 is **not installed**. The installed P02 contents remain unchanged; its security descriptors cannot be described as unchanged.

Authority: [FRIDAY INSTALL GO 6663272774](https://github.com/VladChok/mesh-scout/pull/22#issuecomment-6663272774). Accepted preflight HEAD `40f849001a61fcda6bfe5454e7909d3e2f15e225`; unchanged source pin `028e110080eef83ca7e88087b5dd52cf533de56f`. This report supersedes the previous readiness disposition for this execution attempt. Completed P03 source/GPU/Blender/mayapy QA and the accepted 19/19 rollback scratch results were reused, not rerun.

## Observed result

| Gate | Status and evidence |
| --- | --- |
| Owner-closed Maya | PASS at 2026-11-05T16:30:06.1389420Z: OS saw zero maya.exe processes and zero listeners on 17556; former PID50436 absent. No process was closed or started by the agent. The former modified scene's save state is UNKNOWN; no preservation claim is made. |
| Chrome identity and idle | PARTIAL: native Chrome UI identified the expected extension ID `phnlbpccdjaoiekeaideeabkmfjpmlmi`, accepted extension folder and On state. Owner confirmed no Send/capture/Preview. A fresh Off state was not obtained; the UI driver reported minimization/user-input interference. A requested manual Off step was subsequently suspended when the ACL guard failed. No reliable activation/Off claim is made. |
| Fresh security guard | HOLD: `prepare` returned `P03_CUTOVER_HOLD GuardError ROOT_SECURITY_CHANGED`. Extension parent DACL entries changed **4→6**; owner/group/control unchanged. All28 extension files have security drift:24 changed4→5 ACEs and4 changed4→6. Their contents and captured non-security metadata are unchanged. |
| Other installed/protected state | PASS at independent read-only snapshot16:40:34Z: SHA unchanged for all40 files; USER6 and APP mirror6 security/metadata and both parents unchanged. userSetup, pairing, Native Messaging manifest and host snapshots unchanged. Registry writes0; registry was not newly audited. |
| Exact17 update and backup | HOLD before execution:13 extension targets (7 replacements/6 creates) +4 USER replacements remain prepared in accepted preflight storage. Fresh approved-job backup directory, prepared proof, installed stages and cutover journal are absent. The previous private backup is retained. No filesystem swap was attempted, so rollback was not executed. |
| Startup/Receiver/Timer/UI | HOLD / NOT_RUN: no Maya startup, Bridge lifecycle call, hot reload, extension Reload/activation, P03 Preview smoke or model Send occurred. No primary P03 acceptance or E2E PASS is claimed. |

## ACL attribution and limits

Before the failed guard, the orchestrator requested turn-scoped filesystem write access for the installed extension and USER script locations through the environment permission tool. That grant preceded the observed ACL drift. Independent inspection found one added extension-parent Allow ACE matching a pre-existing USER-parent ACE; the second added principal is new relative to both accepted parents and is a group in the current sandbox execution token. Both grants have OI/CI flags and mask `0x1301bf`.

This is structurally consistent with a tool permission overlay, **an inference rather than proof of actor or application time**. Snapshot evidence does not establish causality. The orchestrator's permission request may have triggered the drift; this report does not claim the execution environment left installed ACLs untouched. No explicit installed ACL setter, ACL reset, ownership change, rebaseline or repair was executed by the cutover runner or reviewer. No supported lease-revocation tool was identified. Automatic expiry/restoration is not assumed.

Raw SIDs, full private paths, ACL descriptors, user profile data, token/pair values and scene contents are retained privately and excluded here. SACL remains `UNVERIFIED_NO_PRIVILEGE_REQUEST`.

## Independent review and disposition

Existing security reviewer `/root/p03_security_review` independently repeated the narrow read-only comparison. It confirmed40/40 unchanged content SHA,28 security changes confined to extension files, protected4 unchanged, zero installed stages and no new prepared backup. Static inspection confirmed the parent security guard precedes fresh backup creation, staging and payload writes. This is a review of the stop decision, not approval of the unexecuted production helper or a substitute for activation QA.

Evidence: [fresh guard](P03_PRIMARY_CUTOVER_EVIDENCE/FRESH_GUARD_HOLD.json), [independent review](P03_PRIMARY_CUTOVER_EVIDENCE/INDEPENDENT_ACL_REVIEW.json), [17 target before/candidate SHA; NOT APPLIED](P03_PRIMARY_CUTOVER_EVIDENCE/NOT_APPLIED_17_TARGET_SHA.json). Existing source QA/Windows CI remain historical evidence; no duplicate source test run was needed for this documentation-only change.

**FRIDAY handoff:** installation is stopped under GO's explicit “Abort on foreign edits/ACL/identity divergence” condition. First reconcile the tool-related permission grant and current security state without a generic ACL reset. An unknown new principal must not become an accepted baseline implicitly. Resume only when original accepted security is demonstrably restored through a supported permission lifecycle, or FRIDAY/owner explicitly approves a reviewed, narrowly scoped reconciliation. Do not assume the existing GO authorizes changing ACLs. Then repeat fresh identity/SHA/security/process/idle guards, obtain actual Off proof, create and verify a new private backup, and execute the exact17 cold switch. Maya startup and extension activation remain behind complete-generation verification; no automatic Send.

PR22 remains Draft. FORGE, installer, merge and public release remain HOLD. No further deployment action is running.
