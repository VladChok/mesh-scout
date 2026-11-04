# 🟣 FRIDAY → CODEX · P09.7 · ADOPT CLEAN IMPORT INTO USER'S SCRIPTED MAYA

**User's corrected deployment target:** The full Mesh Scout WebGL Ripper → Clean Maya Import integration must run in the owner's **existing personalized, scripted, plugin-rich Maya 2026.3**, not in a second clean QA instance. Do not propose moving the owner's other scripts/plugins into the QA profile.

**Status at assignment:** PREPARE + READ-ONLY PREFLIGHT AUTHORIZED; LIVE PRIMARY MAYA CUTOVER AFTER EXPLICIT OWNER CHECKPOINT. Draft PR #6, branch codex/p09-windows-qa-20261103, last verified HEAD 90904757e4a775b40708bf6963909b71e875691c. Recheck current HEAD and CI before actions. Product release HOLD, no merge.

## 0 · Correct interpretation of the two Maya processes

The last verified snapshot recorded:
- **Primary user's personalized Maya:** PID 88800, Maya 2026.3, created 2026-11-04 02:58:27 +07, original user profile and scripts. Old Mesh Scout Bridge files are loaded or installed, not the new Clean Import cohort. This process's scene was previously unnamed and modified at the P09.5E checkpoint. Since then, treat PID, process creation, scene and loaded state as **historical**, not guaranteed current.
- **Isolated QA Maya:** PID 34592, created 2026-11-05 00:17:06 +07, using a dedicated QA profile, containing synthetic owned models. It previously owned the single TCP listener 127.0.0.1:17556, and demonstrated real Chrome→Advanced/Basic→Clean Maya PASS.
- Both were instances of **Maya 2026.3**, not proof that two different Autodesk product versions are installed.
- Installed primary file inventory was **45 unchanged roles**: 38 existing entries + seven recorded absences. The three Clean helper scripts were absent from both primary Maya roots; primary userSetup.py and pairing/NativeMessaging must be preserved. One primary userSetup.py also contains **unrelated user-owned sys.path customization** that may not be replaced.
- Chrome P09 and Maya Bridge use the local port **17556**. Only one legitimate live listener can own that port. Closing the QA listener is required before the user's primary Maya can own the Mesh Scout connection; never create a second listener or select a PID by guesswork.

## 1 · What the owner actually needs

- In the owner's existing Maya, with their real shelves/hotkeys/plugins/script paths/preferences left intact, one user-click in the Mesh Scout Chrome extension produces a **clean, well-named Maya mesh** with preserved UV seams/connected topology, bottom-center pivot at world origin, a valid BaseColor PNG attached to native standardSurface, and only necessary new nodes.
- Mesh Scout must **not** switch the user into a different Maya profile, overwrite their prefs, disable startup scripts, remove other tools, replace unrelated Python modules, or edit global third-party plugin configuration.
- Clear target handling for multiple Maya instances: the main Bridge should run only in the intended owner process and own listener17556; the QA instance must relinquish the listener first. UI/logs should report target identity safely (PID/version, not private path), and report HOLD rather than silently uploading into the other process.
- The immutable captured original GLB/PNG and private rollback backup remain available. Unsupported full PBR/rig/animation is still PARTIAL.

## 2 · Gate A · Immediate read-only primary profile adoption audit

Codex may do all the following without further permission, but **must not modify the primary Maya**:
1. Recheck latest source HEAD, exact R1 candidate integrity/extension matching, final Windows CI and prior P09.6C/R1 evidence.
2. Fresh passive OS inventory of ALL Maya PIDs with creation timestamps, versions, executable SHA, their owner profile classifications, GUI/window state and port17556 LISTEN owner. Do not assume old PIDs persist. If a foreign Maya process is ambiguous, HOLD.
3. Inventory **only Mesh Scout's own** six module names in BOTH original roots (app Maya folder and actual userScriptDir, not guessed default), Python module loaded-root classification if possible from already available logs or owner-assisted read-only Maya Script Editor inspector. Record original byte SHA and absent helper states. Do not print or upload raw user paths or file contents, all sys.path or sensitive Maya environment details.
4. Inventory current userSetup.py SHA and record that its custom non-Mesh-Scout content **must remain byte-for-byte unchanged**. Hash only any relevant Mesh Scout pair config, native host registration, extension payload and Chrome ID. Do not read/print secrets. Preserve artist's other plugins and personal settings as opaque/untouched.
5. Snapshot current **owner scene** filename-present/modified/references/jobs and high-level node counts without collecting names/UUID contents publicly. **Even if it looks empty, never reset, close, save, force-kill, or toggle modified flag just to satisfy a guard.** Require the owner to decide whether to save/discard if a cold restart is needed.
6. Verify whether QA Maya currently owns 17556, whether it can be closed **gracefully as an agent-created disposable QA session**, and whether there are any pending QA jobs/assets to preserve in the QA workspace. Preserve all R1 receipts/evidence before any close.
7. Produce \`p09/P09_WORKING_MAYA_PREFLIGHT_REPORT.md\` and a proposed exact SHA-guarded deployment diff. Stop if active owner scene data, unknown listener owner, mixed-version module copies or conflict in scripts. No direct installation in this Gate A.

## 3 · Gate B · Owner-approved cold cutover into personalized Maya

**Owner checkpoint:** Before ANY primary file replacement or restart, state what will happen in normal Russian: graceful close of QA Maya after evidence preservation, backup of exact Mesh Scout-installed files and absent helpers, graceful close of owner's Maya only after owner decides scene disposition, six-module + matching extension copy into existing user profile, one restart, one owned-fixture Chrome send. **Require explicit owner permission to perform this cutover.** The user's request to change the target identifies the intended result, not blanket approval to discard a scene or mutate personal configs.

Only after approval:
1. Make a time-stamped, owner-private restricted-access byte-for-byte backup of the current 3 old Mesh Scout scripts in **both** roots, explicit absence records for the 3 new helpers in both roots, installed Mesh Scout extension payload and its manifest. Hash userSetup.py and pairing/native pointers before/after; do not modify those. Do NOT run old P09 uninstaller, not even for repair.
2. Confirm QA Maya's sole port17556 listener closed and the QA process exited after a normal quit. Do not force kill any Maya, even an agent-created one, without a fresh identity and separate approval if stuck.
3. Owner protects project work as needed. Gracefully close the personalized Maya only if owner permits. Verify its PID exited and port is free before replacing files. **No hot reload of old Bridge** (legacy lifecycle hazard).
4. Copy only **six** pinned, tested Maya Python scripts into both validated Mesh Scout script roots, recording SHA after atomic replacement. Stage the **matching** extension from one exact R1 production revision, keeping extension ID/native host pairing stable and backing up previous extension bytes. Avoid editing the owner's Chrome profile/plugins; if loaded extension needs reload, do it by a supported owner-approved action without touching unrelated extensions.
5. Preserve Maya prefs/shelves/hotkeys/plugins/module paths, unrelated userSetup.py content, original pair/token, Blender add-on and global NativeMessaging registration. If any non-Mesh-Scout file would have to change, HOLD and ask for exact approval.
6. Start owner's **same personalized Maya profile**, with one empty QA test scene chosen by owner, and verify its **actual loaded module \`__file__\` SHA** matches reviewed new cohort, startup MTimerMessage ticks increase, exactly one TCP 17556 listener owned by that intended Maya PID, authenticated extension→correct process transfer. No dual receiver.
7. One real manual user-approved test against the owned localhost UV-cube via Chrome, verify clean_status CLEAN_PASS, Maya 8v/12tris/1component/6UV shells, root TRS0/0/1, bottom-center pivot, clean _GEO/_MAT, standardSurface PNG sRGB/SHAs. Check old scene nodes/UUID + matrices before/after on an owner-designated disposable scene, not a private project. If passing, separately test two parts and real Basic on the same owner-profile Maya when safe.
8. On unexpected changes or failure STOP immediately and preserve evidence. Roll back **only** expected candidate hashes to verified exact old byte states, while user Maya is fully closed and ownership is known. Never overwrite intervening user edits or original backups. No blind retry or automatic cleanup of unknown Maya nodes.

## 4 · Gate C · Final user-facing ergonomics

- Make the default artist workflow target **the user's existing Maya**; optional isolated QA profile is only a developer diagnostics tool and must not be presented as required.
- Provide a concise user guide for Maya 2026.3: where the Mesh Scout panel is found, how to confirm \`17556\` owner, what the Chrome button does, Clean Import opt-in, safe static mesh/PBR limits and how to restore previous file cohort.
- Confirm new working-mode integration coexists with existing shelves, plugins, Script Editor startup and XGen/V-Ray/Maya toolchain without changing their settings. Unknown third-party plugin startup errors are categorized separately; do not assert all unrelated plugins certified.
- Any real UI tests on the owner's production profile or scene beyond one owner-approved owned-fixture QA send require explicit approval. Do not attempt another installer repair on the primary host as a workaround.

## 5 · End state / deliverables

- Same Draft PR #6. \`p09/P09_WORKING_MAYA_PREFLIGHT_REPORT.md\` (Gate A) and, if separately approved and genuinely executed, \`p09/P09_WORKING_MAYA_CUTOVER_AND_E2E_REPORT.md\` with final PID/port owner, six SHA, minimal observed scene safety and exact result. Do not claim installed PASS until verified actual main-profile module loading and actual Chrome sends.
- Add a clear warning in the PR summary: **R1 Chrome→Maya PASS was only in the isolated QA Maya**, until primary profile cutover is proven.
- If Gate B blocked, return READY_FOR_OWNER_CUTOVER_APPROVAL with exact narrow required action and no primary mutations. If Gate B genuinely passed, return WORKING_MAYA_ACCEPT_WITH_LIMITS; release remains HOLD until owner signoff and any outstanding installer-dialog/live-quarantine gates.
- No GitHub merge, no forced user logout, no public release. Preserve private backups and source hashes.

**FRIDAY acceptance:** The final product belongs in the owner's scripted Maya profile, while the disposable second Maya is for QA only. The software must not depend on the owner abandoning their established working environment.
