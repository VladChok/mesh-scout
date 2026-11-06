# P03.2 G0 — independent bounded access review

**G0 = BLOCKED_WITH_EVIDENCE.**

The single blocker is **CURRENT_TYPED_FORENSIC_SNAPSHOT_UNAVAILABLE_UNDER_SUPPORTED_ACCESS**. No inspected existing tool/source route can obtain the complete current extension-origin prepared DB, exact typed keys/values/schema and current status envelope for independent full-state/HMAC reconciliation under the present access constraints. Owner-visible status reports `prepared / hasNewWork=false`; that remains a summary observation, not a verified current whole-DB snapshot.

The full Issue29 was read. Accepted private backups, the genuine expired signed idle proof, installed source pins and prior 40-file/14-protected checks are retained. They do not establish current control/evidence/audit records or absence of a later transaction. An actual current prepared-state clone must not be synthesized from an old backup or status screenshot.

## Existing access surfaces checked

- `recovery-core.js:25,64`: `P031_RECOVERY_STATUS` returns only a summary of `store.get(control)`. It does not export the complete stores or validate current forensic HMAC/projections.
- `review-store.js:46,55`: `snapshot()` uses the recovery atomic helper's **readwrite** transaction. Treating it as an approved G0 readonly export would mislabel its transaction mode; privileged invocation is also outside the allowed surface.
- Existing `readonly_export.js:15,21,29`: its transaction is genuinely readonly, but the helper refuses an open recovery page and requires exactly one original unconfirmed row. Current prepared-state metadata is outside its accepted shape. Patching/injecting it in primary runtime or asking the owner to paste another Console script is not an existing supported route.
- Native bootstrap and Receiver health are not extension-IndexedDB exporters. The donor audit also identified health's expiry side effect; health cannot supply the required browser snapshot.
- Enabled tool metadata supplies no Mesh Scout, Maya or IndexedDB connector. The known browser surface does not expose a confirmed typed storage export API. The explicit automated `chrome-extension:` navigation restriction must not be circumvented with native navigation, hidden scripts or raw CDP.

Ordinary Chrome DevTools Application inspection is a legitimate visual read surface in principle. Official documentation describes viewing databases, expanding key/value cells and refreshing cached displays; this does **not establish** a complete lossless structured-clone/schema/current-status export. That limitation is an access-proof finding, not a claim that every possible future DevTools feature lacks export. Console/Snippet code, hidden runtime access, raw profile/LevelDB/SQLite reads, or an undocumented API are not substitutes under this task's constraints. [Official IndexedDB inspection documentation](https://developer.chrome.com/docs/devtools/storage/indexeddb).

## One required FRIDAY next action

Separately scope a **supported read-only G0 diagnostic export boundary**: prepare a source-only diagnostic patch/design, isolate and independently review it, then define an exact deployment/access gate before touching the installed environment. The required output is an owner-private lossless current DB/schema/typed-record snapshot plus the exact current status envelope and integrity metadata, without recovery commands, resets or key disclosure. It must handle prepared/unknown/foreign records without assuming the old one-row shape.

No approval should be requested now for an unimplemented exporter. No further owner Console work, file-transfer countdown or timed technical procedure is proposed. Any eventual installation/new permission requires its own concrete reviewed gate; the current G0 read-only authorization does not grant it or override tool policy.

**WORKER / G1 implementation / G2 runtime QA / new CI = NOT_RUN.** Existing P03.1 source remains unchanged by this review. No GUI/runtime/DB/HTTP/Maya/probe operation, reload, installed write, permission grant, re-Prepare, Apply, Abort, Restore or Send was performed by this reviewer. Only this reviewer-owned Markdown artifact was written.
