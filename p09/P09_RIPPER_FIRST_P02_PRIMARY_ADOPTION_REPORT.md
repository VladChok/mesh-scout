# P02 primary cutover · safety stop

**BLOCKED_WITH_EVIDENCE — extension-only quiescence could not be independently confirmed. No installed file replacement was attempted.**

Authority: [Owner-approved FRIDAY GO](https://github.com/VladChok/mesh-scout/pull/10#issuecomment-6658808253), 2026-11-05. Starting Draft PR10 HEAD **`f1b8b810367716c0e20874fbb059633de341272d`**; reviewed executable source **`c918222343d44be03e2c769b8c227a753e334aea`**. The existing three-file candidate, private recovery evidence and source acceptance were reused; no new P02 GPU/DCC research.

## Actual result

| Gate | Observation / result |
|---|---|
| Initial primary Chrome target | Real Windows accessibility showed Mesh Scout ID **phnlbpccdjaoiekeaideeabkmfjpmlmi**, expected unpacked `%LOCALAPPDATA%/MeshScout/extension`, `On, extension enabled`, and a visible service-worker inspect link. A new task window/owned cube tab was used; unrelated tabs/extensions were not modified. |
| Fresh original28 guard | **PASS** after the safety stop: every installed SHA, original owner/group/DACL/control/protection and captured metadata equals the accepted private preflight snapshot. Existing original backup3 and candidate3 hashes also match. [Full28 unchanged result](P02_PRIMARY_CUTOVER_EVIDENCE/unchanged-installed.json) |
| Quiescence | **NOT CONFIRMED**. Owner reported idle and Off twice. Tool readback did not establish a stable target-bound current Off state: it first still exposed On/service worker, then observed the owned cube tab instead. The two matching internal manager tabs could not be read through the browser connector. Current enabled/disabled state is **UNKNOWN**, not claimed On or Off. |
| Native UI control/capture | Click failed with `coordinate input geometry is unavailable`; screenshot capture timed out; repeated keyboard operations were stopped by the driver's user-input conflict check. Fresh accessibility recovery/target rebinding did not establish the required Off proof. No blind clicks, lower-level input or hidden profile-preference edits were used. |
| Browser connector | Bound the exact owned cube tab successfully. A focused lookup found two Mesh Scout manager tabs in the selected Chrome browser; claiming the owner-created internal tab was rejected: `Chrome internal tab cannot be claimed`. No raw CDP or profile-file workaround was attempted. [Scoped blocker evidence](P02_PRIMARY_CUTOVER_EVIDENCE/quiescence-blocker.json) |
| Exact3 replacement / after-install SHA | **NOT_ATTEMPTED**. The known P01 originals remain installed. No destination stages, new production backup or apply script was created after the quiescence gate failed. Prior private backups remain intact. |
| Mesh Scout Reload / final primary popup UI | **NOT_RUN**. No false installed-P02 UI PASS. No successful screenshot of the native extension popup or Off control was obtained. |
| Maya / model Send | **NOT_RUN**. No scene, Bridge, receiver, Timer, pairing, Native Messaging or registry actions. No automatic Send. |
| Cleanup | Owned fixture PID6032 exited0 via its stop marker; its port50437 closed. Only the owned temporary cube tab was closed. User-created manager tabs were left alone. No process was forcibly ended. |

## Why this is a STOP

FRIDAY explicitly requires proven Mesh Scout-only quiescence before the first file write to exclude mixed-generation service-worker wake. Owner GO authorizes the cutover but does not remove that safety gate. Repeated owner Off reports were preserved as evidence; they do not resolve conflicting/unavailable target-bound tool readback. Asking for the same confirmation a third time would not fix the technical limitation.

The stop occurred before mutation, so **no installed rollback is needed**. The exact current original-byte/security state remains intact. The SACL limitation is unchanged: **UNVERIFIED_NO_PRIVILEGE_REQUEST**. It is not the newly encountered blocker.

## Minimum recovery and owner testing

Resume only when one unambiguous manager surface in the intended owner Chrome profile yields a reliable fresh readback showing Mesh Scout disabled, with the exact ID/root and no active transfer. A reliable native screenshot/accessible Off state or a directly supplied clear owner screenshot can resolve the visual-state ambiguity; an unsupported internal-tab API must not be bypassed. Then refresh all28 guards and private backup, complete the same approved three-file sequence, enable/reload only Mesh Scout, and inspect the actual installed popup without Send. Existing Owner GO remains recorded; it is not necessary to repeat the approved scope unless scope changes.

**Do not start a P02 owner smoke on the basis of this report: P02 was not installed.** When the control problem is resolved and UI installation actually passes, provide a fresh live owned cube address and short owner-only instructions for a disposable Maya scene and one manual Advanced → Clean Send. The fixture from this failed attempt is stopped; old61314 and stopped50437 are not valid test links. The agent must not reset/save a scene or Send automatically.

Because files remain P01, the owner may return only Mesh Scout to On if they want to keep using that existing version. This report does not claim it was re-enabled or restored by automation.

**FRIDAY handoff: BLOCKED_WITH_EVIDENCE.** One independent reviewer checked the safety disposition and unchanged-install evidence. No primary source/ACL replacement, extension Reload, Maya Send, installer, permissions reset, Structura change, merge or release. Stop for the exact GUI/quiescence recovery above; do not repeat accepted P02 research.
