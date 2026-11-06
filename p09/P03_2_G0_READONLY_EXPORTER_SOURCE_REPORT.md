# P03.2 G0A — trusted read-only prepared-state exporter

**G0A_EXPORTER_SOURCE_ACCEPT_WITH_LIMITS**

Date: 2026-11-06, Asia/Krasnoyarsk. [Issue #29 / explicit source GO](https://github.com/VladChok/mesh-scout/issues/29#issuecomment-6680508543) · [Draft PR #30](https://github.com/VladChok/mesh-scout/pull/30).

The missing read boundary is implemented and qualified on an isolated prepared fixture. One owner-initiated **«Проверить сохранённое состояние (read-only)»** action returns verified forensic status, hashes and counters without Console/PowerShell, challenge files, attestation selection or a countdown. This candidate does not archive the historical session or implement the future automatic Maya signer. Working Chrome/IndexedDB/Maya/Receiver/Bridge/pairing/ACL/FORGE remain unchanged.

## Candidate and exact scope

- Product/test/workflow commit: **`0a6f54113c3d76bf4bbe99fbc7219464b0e87f0b`**, based on accepted report HEAD `e02ac6385cab7dd9dd2f4971c856590c9b6db06b`.
- Four-runtime-file cohort SHA-256: **`6f364480588fef85fae4fc7e3e7625b14439b1f80e0d53d1b07740bc4a215ec5`**.
- [Exact future deployment manifest](evidence/p032-readonly-diagnostics/deployment-cohort.json), SHA-256 **`70328a9abf1a5432404427e47d455c9089bd3922fbadfaebd8109816bf5383df`**. Its before hashes match retained accepted installation evidence; they are **not a fresh primary preflight**.

| Runtime target | Action | Exact candidate SHA-256 |
|---|---|---|
| `background.js` | Replace | `7c7619416099428880400d41328fbd5a045bfb489f000c2967141418dd580430` |
| `recovery-ui.js` | Replace | `a4d2ebd504ccd0defbbd030ef89afb54022a80ea2b692b5898eaf3cbbd30d6b9` |
| `recovery.html` | Replace | `3cda04ef51bd870e0376af624f95ce3dcf209874a1447bcbf349f43928d81342` |
| `recovery-diagnostics.js` | Add only if absent | `59b82a098b234055e07fa506be5e2df7859c47b5f6c0f08890ff63c36fb28724` |

Expected future count is40→41, with37 original files untouched. Manifest/permissions, native host, original recovery core/store/controller/codec/probe and historical cohort `858d34e90cfeefc72ce9ec011be29531fc6affe9fa071337f1a2de2eb9b3c619` are unchanged. Source-only supporting edits add a scoped LF checkout rule, focused tests/harness and a branch-selective Windows CI job. No installer or receiver module was modified.

## Implemented boundary

`READONLY_DIAGNOSTICS` is routed only from the exact trusted recovery TAB/document/top-frame context and an actual owner-triggered UI handler. Websites, content scripts, other extension pages, wrong/stale documents, wrong tabs, frames, synthetic clicks and wrong capabilities are refused before sensitive reads. It is separate from legacy maintenance/Prepare/Apply/Abort paths. All legacy recovery commands are explicitly hard-HOLD in this diagnostic generation, with their UI controls disabled; an old cohort mismatch alone would not have blocked Abort.

The exporter enumerates only the named existing extension database, aborts a missing-database creation race, and never creates/migrates stores. A successful snapshot uses one bounded **readonly** transaction across sessions/chunks. It captures schema/index definitions, original keys and structured-clone values with the existing lossless codec. It never calls legacy `atomic()`/`snapshot()`, GC, TTL expiry, cancellation, recovery mutations, native host, HTTP, Receiver or Send. Page opening and closing are covered too: legacy status auto-open was removed, and diagnostic tab lifecycle cannot invoke storage cleanup/hook removal after an authenticated cache rebind.

Resource limits are1024 rows,8MiB measured/encoded data,3s transaction and8s response, with2s individual API bounds. Recursion, RegExp/MIME sizes, aggregate sparse-array logical slots and BigInt magnitude before decimal conversion are bounded. Unsupported, missing, unknown-schema and oversized values return HOLD without mutation.

Inside the trusted worker, existing canonical/HMAC rules verify signed control/evidence/audit/tombstone, immutable3339-byte backup and historical row/DB/projection pins. The historical signed cohort is distinct from the diagnostic source generation. Current directStatus own-property existence/digest is sampled before and after; stable status differing from the signed prepared binding is also an explicit HOLD. Pairing material is read only for verification and never returned. Pending/active/new-work/invalid/foreign/missing-key cases remain distinct and do not become G0 acceptance.

Default output is a sanitized verification result, phase, counters and digests. Optional **«Сохранить полный приватный снимок локально»** uses a separate trusted action, exact typed clone/status graph, independent body digest and local saveAs. No HTTP upload or raw-data logging occurs. The file may contain sensitive paths/URLs/model data: the owner chooses a private destination; the extension cannot attest that folder's ACL or sync policy. The normal diagnostic action does not require that export or a file dialog.

## Targeted verification

| Proof | Result / scope |
|---|---|
| Focused Node | **12/12 PASS**: diagnostics and relevant existing owner/HMAC/no-retry boundary |
| Actual isolated Chrome | **23 groups PASS**, headless Chrome156.0.8078.80 on Windows, exact committed product bytes |
| Package identity | Qualification package's41 files match canonical Git blobs; four runtime targets match the manifest |
| Independent source review | **PASS with explicit limits**, bound to the frozen candidate; no unresolved blocking finding |
| Focused Windows CI | **PASS**, [run42191554338](https://github.com/VladChok/mesh-scout/actions/runs/42191554338), commit `0a6f541...`, job `p032-readonly-boundary`; broad `p09-unit` **skipped** |
| Live deployment / live G0 / archive / Maya Send | **NOT_RUN / NOT_VERIFIED** |

See [headless evidence](evidence/p032-readonly-diagnostics/headless-readonly.json), [Git-byte/cohort identity](evidence/p032-readonly-diagnostics/exact-git-cohort.json), [independent review](evidence/p032-readonly-diagnostics/independent-review.json) and [Windows CI evidence](evidence/p032-readonly-diagnostics/windows-ci.json).

The fixture was prepared by the frozen P03.1 code from the retained exact original private backup. Its entire authenticated typed graph was transferred into a clean candidate-only private Chrome profile; this avoids stale compiled-worker cache. QA-only status/key setup and signed semantic fixtures are declared test construction, not diagnostic actions. **This fixture is not today's primary prepared database.** Candidate measurement then used actual trusted UI and actual readonly IDB transactions, with no recovery/HTTP/native/client I/O or persistent writes. Raw backup/keys/graphs/profiles/downloads remain private and outside Git.

Coverage includes full typed export/hash/schema/key round-trip; prepared/pending/active and audit consistency; forged HMAC, wrong pinned audit, foreign rows and orphan/META-owned chunks; missing key/database/schema, deletion between enumeration/open; status absence/null/own-property changes and signed-binding drift; concurrent writer coherent before-or-after data rather than a torn snapshot; resource limits; duplicate/authority failures; opening/clicking/closing; actual browser process restart; authenticated lifecycle-cache rebinding.

Review closed concrete defects in status binding, legacy Abort access, tab lifecycle cleanup, timeout enforcement, META chunk admission and sparse/BigInt resource accounting. Existing Ripper/Blender/Maya/importer and19-case source qualification were not rerun merely to enlarge counts. CI ran only changed-boundary syntax/12 tests and did not upload the private fixture.

The screenshot below is the actual isolated cold-status-absence negative case. It correctly reports structural verification with status-binding HOLD; it is not a primary error screenshot or a claim of successful archive.

![Trusted isolated read-only diagnostics, honest cold-status HOLD](evidence/p032-readonly-diagnostics/trusted-isolated-diagnostics.png)

## Limits that remain explicit

- A single readonly IDB transaction is a coherent point-in-time snapshot, not a lease or a transaction with chrome.storage.session. A later writer may change state. `capturedAt` is the bounded request interval's start, not the exact transaction completion or response-time state.
- One bounded CDP worker-stop probe did not produce a confirmed new-worker event. It is **NOT_PROVEN**. Same-document cache loss/rebind/close was tested explicitly as a model, while full browser-process restart was demonstrated separately. These are not relabelled as a successful worker-only restart.
- Unchanged local Windows checkout files may be CRLF. The41-file exact-byte claim belongs to the Git-blob qualification package, not every raw checkout file. Four changed runtime files have exact LF/Git bytes, with scoped checkout protection.
- No current primary DB, HMAC, queue, scene or runtime acceptance was inferred. No new Maya signed-witness endpoint exists in this candidate. It cannot unblock Maya Send or archive by itself. The original session, audit and expired witness are not retried, restored, re-Prepared or cleared.

## Exact cold-deployment and rollback plan — separate G0B approval required

1. Approve only the four listed targets from `0a6f541...` and manifest `70328a9a...` under the existing extension root. No full P03.1 reinstall, installer/uninstaller, Maya/Bridge reload/restart, native/pairing/permissions/registry/ACL/FORGE change is included.
2. At the authorized cutover, freshly verify exact extension ID/root, idle Send/capture/Preview and actual Off. Capture the actual40-file bytes/security/metadata/FileIDs plus root/nested security and protected-component hashes. Require the three exact before hashes and absence of `recovery-diagnostics.js`. Any drift or unknown activity stops the operation; retained old evidence is not treated as fresh permission.
3. Create a new verified owner-private backup of the three replaced files, metadata/security and closed40-file inventory; retain all original forensic DB material. Test four-target forward/rollback on copies against that fresh generation before installed writes. Do not use the old twelve-file updater unchanged: it has a different34-file starting guard/cohort.
4. While only Mesh Scout is Off, use exact immutable Git bytes, same-parent staged replacements preserving existing security, and no-overwrite creation of the one absent file. Journal INTENT/VERIFIED; validate every stage and closed generation. New-file security must naturally match the accepted parent; no ACL reset or broader tool grant. After success require41 files, all four hashes,37 unchanged neighbors and protected components unchanged.
5. Enable/reload only Mesh Scout and verify this diagnostic generation. If stale/mixed code or unknown result is observed, stop rather than reinstalling blindly. Primary Maya stays untouched. Do not restore or clear volatile directStatus after Off/On: a genuine resulting absence/binding drift must be reported honestly.
6. A separately authorized G0C trusted diagnostic action can then read the actual database without pasted code/files/countdown. Preserve the actual result/full private clone if explicitly needed. Pending/active/new work, invalid signature, foreign data or status mismatch remains HOLD; no automatic archival follows. No browser URL-policy workaround is part of this plan.
7. Rollback is file-only and guarded while Off: restore the three exact originals and security/metadata; remove the newly created diagnostic file only if identity/hash still match this candidate and no foreign change occurred. Verify original40/neighbor/protected snapshots before activation. Never restore/reset the working database or status. Ambiguous partial update/foreign drift leaves Off with evidence, without blind rollback or retry.

**Approval requested from FRIDAY/owner:** only this concrete four-file diagnostic update and, if explicitly included, one normal trusted readonly G0C request. No installation or live request was performed in this source task. The automatic Maya signer/archive handshake remains queued after G0C and requires its own reviewed source/deployment gate.
