# P03.2 GUI provider recovery — 2026-11-06

**EXTERNAL_PROVIDER_HOLD.** No officially supported fix for the observed Windows 10 capture failure was identified in the requested issue threads and current official documentation. There is no concrete supported repair to validate or install. Further unchanged capture attempts stop.

Authority: [FRIDAY #6687915527](https://github.com/VladChok/mesh-scout/pull/31#issuecomment-6687915527). Baseline report HEAD: `31ce5181ec0aabc181b08d8213ab12b696e6776a`. The [previous incident](P03_2_GUI_PROVIDER_INCIDENT_REPORT.md) and its one disposable failed capture are reused, not rerun.

| Requested result | Verdict |
| --- | --- |
| GUI_PROVIDER_FIX | **NOT_FOUND** in reviewed sources |
| ISOLATED_QA | **NOT_RUN**; no supported candidate to test |
| MAYA_RUNTIME | **HOLD**; Timer pair NOT_RUN / unconsumed |
| MESH_SCOUT | **PRESERVED**; no installed or runtime changes |
| NEXT_ACTION | Await an identified provider-supported remedy; scope exact update and obtain separate owner GO before changing tooling/host |

## Official-fix search

SEARCHER read the full requested issues and all their comments, plus the related issue named by FRIDAY. Snapshot: 2026-11-06 15:08 UTC. These are public reports of similar failures, not proof of the owner's exact internal root cause.

| Source | State / issue updated UTC | Comments read | Relevant result |
| --- | --- | --- | --- |
| [openai/codex #58553](https://github.com/openai/codex/issues/58553) | OPEN / 2026-11-03 14:14:20 | 4 of 4 | Windows 10 build 19045; working accessibility and failing capture. [One report](https://github.com/openai/codex/issues/58553#issuecomment-6606105347) names package 26.1027.3384.0 and Computer Use bundle 26.1027.30824, matching retained owner metadata. No supported fixed build identified. |
| [openai/codex #50749](https://github.com/openai/codex/issues/50749) | OPEN / 2026-11-04 13:32:50 | 12 of 12 | Similar capture/geometry failures. A [local binary modification](https://github.com/openai/codex/issues/50749#issuecomment-6085136761) is explicitly unofficial and excluded. [A newer-version report](https://github.com/openai/codex/issues/50749#issuecomment-6629150385) still describes capture failure; it is not an upgrade recommendation. |
| [openai/codex #57550](https://github.com/openai/codex/issues/57550) | OPEN / 2026-10-29 23:31:04 | 3 of 3 | Related persistence after an official package update; no supported repair established. |

The connector did not expose comment author-association or comment timestamps. No maintainer status was inferred from usernames, and no maintainer-confirmed release/remedy was identified in the content reviewed. **NOT_FOUND is a bounded search result**, not a claim that no internal, unpublished or future fix exists.

The [official Computer Use documentation](https://learn.chatgpt.com/docs/computer-use) describes active-desktop/visibility and foreground operation. The [official changelog](https://learn.chatgpt.com/docs/changelog) did not identify a fixed Windows 10 native-capture release in this lookup. Filesystem, sandbox, window backdrop and Appshots changes are not evidence of this capture fix. The owner visibility step was already completed; it is not requested again. The [official feedback guidance](https://learn.chatgpt.com/docs/reference/troubleshooting#feedback-and-logs) supports checking existing issues and reviewing sensitive logs before sharing.

No external issue or comment was submitted. The existing sanitized incident packet remains prepared for a separately approved follow-up to #58553, rather than a duplicate public report. No unsigned binary patch, helper reset, driver update, Windows change or permission change was applied or tested.

## Worker result and non-GUI source continuation

WORKER performed a bounded static check of the accepted recovery collector, recovery state machine and frozen primary probe. It found no concrete unfinished product-source task or demonstrated defect requiring a patch. G1 already supplies the automatic signed handshake and one confirmation; the remaining gate is real primary readiness through a supported entry. This does not claim that the product is defect-free or replace a full security review.

The worker recorded a reusable handoff of source identities, existing accepted QA and next-entry conditions in [worker.json](evidence/p032-provider-recovery/worker.json). Accepted installed source remains `2c1ca225cfcb4041444cc827578c14eb86602b79`; the one-use probe remains `436ca8af580628a04c8634cf02a01c6da3152dd4f10af1af654b15c7900def31`. These are retained acceptance identifiers, not a fresh installed-state attestation.

Existing focused Windows CI, isolated handshake/Timer evidence and independent source review remain reusable with their original scope. No old QA was rerun and no product patch was invented to address the provider incident. In particular, pre-path-patch handshake QA is not relabeled as fresh primary or post-patch E2E evidence.

WORKER did **not** launch a new isolated test: no official candidate version or change exists to bind such a test. REVIEWER independently checked the search/source evidence and the decision to stop; see [independent-review.json](evidence/p032-provider-recovery/independent-review.json). A review verdict is not an isolated runtime PASS.

## Preservation and next operation

This stage used external read-only sources and local source/report reads. Primary Maya, Receiver, Chrome, installed Mesh Scout, IndexedDB/prepared state, Computer Use, Windows, drivers, ACL, pairing and FORGE were not changed. No new live GUI/Receiver probes, archive, Send, merge or release occurred. Chrome was not activated; OFF remains the last accepted state rather than a new observation. Maya's Timer root cause remains UNKNOWN.

**Next operation:** obtain an official supported remedy with an exact version/change and applicability to this capture failure. Only then prepare one concrete owner request for any required tool/host change and validate native capture plus input geometry on a disposable control before primary use. No such owner request is necessary now because no remedy has been identified. No monitoring loop or automatic future action is started.

The alternative documented Maya-native read-only entry mentioned by FRIDAY requires separate, narrow approval; it is not implemented or used here. Once supported entry and the existing process/source/scene guards are satisfied, only the already authorized capture-first Timer pair may run once. Chrome activation, archive and model Send do not follow automatically.

Evidence: [SEARCHER](evidence/p032-provider-recovery/searcher.json), [WORKER](evidence/p032-provider-recovery/worker.json), [independent REVIEWER](evidence/p032-provider-recovery/independent-review.json), [SHA-256 manifest](evidence/p032-provider-recovery/sha256.json). No private paths, session transcripts, scene contents or secrets are published.
