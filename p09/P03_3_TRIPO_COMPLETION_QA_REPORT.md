# P03.3 — bounded image import, UV islands and protected Review closure

Final status: **P03_3_SOURCE_QA_PASS_WITH_LIMITS / READY_FOR_CONTROLLED_ADOPTION / PRIMARY_UNCHANGED**. Independent final review and exact-source Windows CI PASS. Nothing in this report declares the owner's current Review resolved or a primary model retested.

Frozen source commit: `bb82d4c4472ab8ca00a1eeb3316e8493e1b0dbd5`. Cohort SHA-256: `79a874b3b52b3b011ba14fcec2eca1c0477dcfefaa9a8a480603ec2894451dac`. Adoption manifest SHA-256: `1780ea446093d0933afbc0842fabd161f994d65f78aae1e058b32f6cf466b31b`. All 15 published target blobs and the workflow were independently read back against the frozen publication index.

The owner asked to fix the failure on additional models. Three agents worked independently: native/cohort worker, actual Blender/Maya worker, and security/evidence reviewer. The orchestrator composed the candidate and prepared the exact adoption and rollback plan.

## Confirmed causes and corrections

1. The actual owner's Receiver job `f5afdacb-45bb-4ca9-9cc4-ee3aa3bc7235` ended with `Image dimension/memory limit` before preservation/queue/import. Its legacy error lacks a returned payload/session binding. The actual model's image dimensions remain UNKNOWN. Previously the per-image decoded RGBA allowance was 16 MiB; even a valid 4096² RGBA image needs 64 MiB. The candidate permits one image up to 64 MiB while retaining the 4096-axis, 64-MiB aggregate decoded, 8-MiB encoded image and 32-MiB upload bounds. This is not unlimited texture or arbitrary Tripo compatibility.
2. Future known prequeue image refusals carry an exact job/SHA/session/mode proof. Both transport and controller verify it. They display a terminal held refusal with an explicit local close and forbid Clean/Raw replay. Network loss, malformed proof and unknown exceptions remain unconfirmed. No fabricated rollback PASS is emitted.
3. A new real 4K fixture exposed a separate UV-index defect: four shared corner-only IDs joined six edge-connected islands into three native Maya UV shells. The minimal Clean correction duplicates only those indices across disconnected UV islands. It does not weld by XYZ, merge UV islands, change per-corner coordinates/normals/materials, or affect Raw. The same fixture now has 24 UV entries and six **native Maya API** shells.

The previous primary cube arrival remains valid. Its six-shell receipt was an edge-based metric, not independent native API proof. The newer evidence corrects that fidelity limitation; it does not retroactively claim the primary model was fixed.

## Preserving the two historical attempts

The already archived original `fc90f416-1e6f-4eb9-a528-48b7774ccc6f` remains untouched. The new package authenticates its exact accepted `330c…` historical cohort and full signed chain only in the active state, while independently enforcing the current 13-file runtime cohort. Unknown generations and non-active cross-generation states stay HOLD; no historical re-signing or migration occurs.

The newer `1b1555f2-95d5-4916-b56f-f2b1f83145bd` remains unmodified in the primary database. The proposed owner action retains its exact original row and payload in place, adds an authenticated single-use preservation record and permanently prohibits retry of the old UUID. It explicitly records **OWNER_CLOSED_UNCONFIRMED**, not successful import, cancellation, rollback or a retroactive prequeue proof.

One genuine button and one confirmation coordinate two bounded, authenticated Receiver idle witnesses. The existing endpoint, pairing, origin/auth checks, main-thread collector and 15-second TTL are retained. A separate bounded replay ledger does not reset the old recovery ledger. Intent is durable before HTTP; pending/invalid/foreign-state cases remain HOLD. All fallible acceptance checks precede the final active eligibility write. Exact row/whole-state/status/key/cohort checks and first-new-work accounting prevent silent status drift or replay. Original bytes remain retained when a distinct new Review starts.

No Console, JSON handoff, PowerShell or owner countdown is required for the proposed operation. It is not run by installation or startup.

## Actual isolated evidence

| Check | Result | Scope |
|---|---|---|
| Blender 5.2.3 LTS | PASS | Owned cube and valid 4096² PNG, actual pixel decode and conversion; no primary process |
| Maya 2026.3 / API 20260300 | PASS WITH LIMITS | Native 8 vertices /12 triangles /1 component /0 boundary edges /6 UV shells, all 36 face corners checked against saved Blender data |
| Materials and placement | PASS | standardSurface, sRGB, exact source PNG SHA, base Y=0, centered X/Z, zero pivots, identity TRS, only job-owned cleanup |
| Existing test objects | PASS | All 58 sentinel nodes preserved in declared snapshot scope |
| New native retirement handshake | PASS | Actual isolated mayapy, real MTimer ticks 1→3, two signed witnesses at 420/826 ms, own ephemeral port, exact loaded-code guards, normal exit |
| Image/refusal protocol | PASS | Eight real ephemeral Receiver tests; no Maya consumer or primary port |
| Client and related Review regressions | PASS | 25 Node tests including delayed-probe race, unknown outcomes and no replay |
| Historical cohort compatibility | PASS | 11 focused Node tests with explicit synthetic prepared-verifier seam |
| Independent retirement composition | PASS | Actual composed core/machine/overlay; synthetic signed old history; CAS, status drift, restart and new-work accounting |
| Chrome | PASS WITH LIMITS | Eight real isolated Chrome scenarios, five screenshots; signed HTTP and prepared-verifier seams, no model Send. A 32-MiB retained payload completed in 5.283 seconds with the unchanged TTL |
| Windows CI | PASS | [Run 42272125237](https://github.com/VladChok/mesh-scout/actions/runs/42272125237), job 128079059071, exact frozen source: 48 Node +26 Python tests and byte-exact cohort/adoption check |
| Test-copy rollback | PASS | Partial writes after 1,7,15 files restored bytes and scratch-file ACLs; this is not fresh primary ACL proof |

The first Maya shell check and the capture-first diagnostic correctly exited HOLD (native 3 versus receipt 6). The fixed run exited zero. These failed observations are retained, not hidden or weakened. Full PBR, arbitrary production model fidelity, peak RAM limits, GPU capture on the private Tripo page and primary adoption are not claimed.

The real Chrome UI test and real native witness test are separate component chains; no single end-to-end primary retirement is claimed. Unchanged G0 diagnostics uses the old unprojected machine view and may report HOLD after the new preservation record. It is not the retirement acceptance oracle; the authenticated operation result and composed admission policy are.

The Chrome run used the final functional bootstrap with an earlier completion sentence. Independent review removed that sentence from the persisted-active display because later work can independently block Preview. This final text-only change passed one Node test covering five states; the screenshots are explicitly from before that wording correction. Backend eligibility and the genuine button/confirmation were unchanged. The exact final files passed Windows CI; no claim of a second full final-byte Chrome run is made.

Independent final review: `p09/evidence/p033-completion/review/P033_COMPLETION_FINAL_INDEPENDENT_REVIEW.json`, SHA-256 `61b4dd3cef4e49a599e288617ebebba7da1252dc6168cb42f9849c8c37c95b17`. No blocking findings remain within this source scope.

## Exact future adoption and rollback

`p09/candidates/p033-completion/adoption-manifest.json` is authoritative for all before/after SHA-256 values: **15 targets, 14 replacements +1 new file**. Twelve extension targets include the new `review-retirement.js` and the 13-file cohort manifest. Three active Maya user scripts change: `mesh_scout_receiver.py`, `mesh_scout_recovery.py`, `mesh_scout_clean_maya.py`. Other Maya modules, userSetup, plugins, preferences, Native Messaging, pairing, other extensions and FORGE are outside scope.

Before any working-system writes:

1. Confirm final source/CI/review pins, current installation path and idle extension; capture fresh SHA, ACL/owner and protected-file hashes. Any drift is HOLD.
2. Protect needed scene work and close Maya normally; confirm its process and listener are gone. Extension must be Off with no capture/Preview/Send. No forced termination, hot reload or scene reset.
3. Create a new owner-private file/ACL backup and verify every before hash. Preserve existing target ACLs during bounded cold writes; the one new extension file must inherit the approved parent ACL. Do not copy temporary staging ACLs onto installed files.
4. Write only the 15 manifest targets, verify all after hashes/ACLs and every untouched neighbor. On a known partial failure, restore only our matching changed bytes from verified backups; foreign drift is HOLD. No mass ACL reset or old uninstaller.
5. Start the existing primary profile normally and verify the real loaded code, Timer/Receiver/listener, then activate only Mesh Scout. No automatic Send or archive.
6. The owner may then use the reviewed button and one confirmation. Before that action, the primary protected row has not been modified. After a verified active result, a distinct new Preview is allowed; the old attempt is never retried. A real model test is a separate owner action.

Before owner retirement, verified file rollback can restore the prior installation cold. After retirement, **file rollback cannot undo IndexedDB history**: old code cannot interpret the new record and must remain HOLD. Never erase or replay the retained row to make an old version appear healthy. A new recovery plan would be required.

## Evidence and next operation

Evidence lives under `p09/evidence/p033-completion/`; runnable candidate and focused tests under `p09/candidates/p033-completion/`. Raw private owner data, pairing keys, local paths and the private Tripo workspace URL are excluded. The SHA index preserves exact raw UTF-8 bytes, including line endings.

Next necessary operation after final source review/CI: controlled cold adoption of this exact manifest, with scene protection and a fresh private backup. No primary restart, patch, IDB mutation, archive, model Send, merge or public release was performed during this source task.
