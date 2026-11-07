# P04 receipt-bound FORGE companion

Source-only candidate for [Mesh Scout #23](https://github.com/VladChok/mesh-scout/issues/23). All accepted `p09/` product files stay unchanged. Importing the companion does not install an extension, start Maya, change a primary profile, adopt old jobs or modify FORGE. The explicitly invoked `qa/native_driver.py` launches new isolated Blender and standalone Maya processes for owned fixtures.

## Components and authority

`build_overlay.py NEW_DIRECTORY` creates an unpacked **isolated QA** extension from the accepted P03 source `05b11c68058aa7dd78a948417041cc1b5f502fda`. Only the generated `background.js` and `review.html` gain P04 routing/UI. Other original extension files remain byte-identical; three separate P04 scripts provide the button, status, source/selection binding and fixed transport. Loading this overlay in any browser profile is a separate operator operation. The builder never loads it.

The extension-owned review page enables **Проверить в FORGE** after a genuine terminal Clean or Raw result and a matching live local ledger. The service worker authenticates the sender's extension origin, exact review URL, tab and frame; reads the private P03 session/document binding; hashes the staged original again; and compares every selected metadata field with the locally resolved receipt. MAIN-world messages cannot invoke P04. Post-terminal inspection uses the retained capture document association; it does not require the released website to stay open.

`adapter.Ledger(receiver)` observes a real authenticated receiver's terminal callback, then binds its in-memory job to the **actual receipt-file bytes** and unchanged original `payload.glb`. It reuses P03's metadata validator. Selection metadata remains declarative, never proof of artist ownership or authentication. No disk scan, browser receipt JSON, SHA alone or historical receipt grants ledger authority. A fresh companion must observe a new genuinely completed job. Terminal success requires `done`, exact Clean/Raw delivery and `rollback=NOT_REQUIRED`. Unknown, queued, expired, wrong root/source, duplicate session or changed receipt HOLD. Records expire after20min, cap200; retries cannot extend expiry.

`adapter.attach(receiver, runner)` explicitly activates the observer and a separate loopback capability on17557, reusing the **existing** receiver origin/bearer. No credentials, pairing, ACL or registry changes occur. It must only be called in an authorized isolated host before QA imports. `service.close()` refuses while QA is active. Importing modules has no side effects. The origin/token never enter website MAIN.

The browser wire has exactly `session_id`, `job_uuid`, `source_glb_sha256`; `inspect`/`cancel` add `receipt_sha256` returned by local status. Paths, URLs, profiles, commands, outputs and approvals are absent. HTTP POST routes are exactly `status`, `inspect`, `cancel`. Authentication checks exact Origin, Host and bearer, including duplicate-header rejection. Bodies are bounded1024B and reject duplicate JSON keys. Listener concurrency is bounded6. Unknown service/delivery/errors surface HOLD.

## Frozen dependency and native execution

`runner.PinnedForge` takes **operator-local** paths, config and executable hashes. Its parameters are never browser inputs:

```python
runner = PinnedForge(release_root=verified_rc02, import_root=receiver.import_root,
    config=isolated_forge_host_json, config_sha256=host_sha,
    python=trusted_controller_python, python_sha256=python_sha,
    qa_output=fresh_owned_qa_root)
service = attach(receiver, runner)
```

The existing FORGE host configuration's `mesh_scout` must resolve to `verified_rc02/mesh-scout`; `jobs` must exist under `qa_output`. QA output/imports/release roots cannot overlap. FORGE Host separately verifies mayapy/maya/Blender hashes and creates disposable profiles/workspaces. This companion never attaches to or operates an existing Maya process.

The exact accepted RC02 archive SHA is `556fcfa4e6c9a2c594acef35faa38e301c043cbdaefcc7a618e45be6d6eb217b`, candidate `97c1770a46f659db17b545872b1072d490d6a5e1`. Runtime uses the verified assembled release, not a moving source branch. `pins.verify_release` verifies the pinned manifest/Build_Lock plus **every member and complete inventory** before import; additional Python files/bytecode also HOLD. Worker startup uses a separate controller Python with `-I -B`; only the fixed reviewed worker path is executed. No dependency files are patched.

The fixed worker reuses **existing** RC02 `mesh_scout_forge.resolve_received_glb`, then `maya_toolkit.forge.project.inspect_asset`, which invokes public `diagnose` and independently validates committed report/visual/source evidence. P04's stricter terminal/session gate runs before RC02's queued-or-done intake. It does not reimplement diagnosis, renderer, repair planner, import or export. Original receipt bytes are preserved in a new QA run beside `evidence.json`; browser results contain only job IDs, SHA pins, frame count and bounded scope fields, no private paths.

Single-flight dispatch prevents overlapping diagnostics and repeated execution for the same receiver job. The worker waits for a stdin GO until an OS-owned process-tree containment boundary exists. Windows Job object bounds memory4GiB/8processes, kills only its new QA descendant tree, and verifies zero active descendants on cleanup; POSIX uses its own process group. Timeout/cancel produce HOLD, never successful cancellation of an import or fabricated rollback. Failure to confirm descendant teardown latches further dispatch HOLD. Exact active jobs remain cancellable after receipt expiry. P03 imports are never retried. Cancellation does not delete evidence or original files.

## Result scope and limitations

`PASS` means **DIAGNOSTIC_VERIFIED / READ_ONLY_DIAGNOSTIC_ONLY**, with report/diagnostic/manifest SHA pins. Asset, artistic and topology acceptance remain `NOT_VERIFIED`. Raw is always `RAW_IMPORTED_WITH_WARNINGS`, retaining editable `PARTIAL`/FBX limits; it never becomes Clean. A Clean import receipt is not independent manifold-topology acceptance. RC02's30/31-image diagnostic profile stays unchanged; unsupported, complex multi-material, missing-texture or ambiguous cases HOLD rather than relaxing RC02 support. No repair/export route or approval field exists. Future repair needs a separate owner operation and exact FORGE plan approval on a verified copy.

The UI includes a structured diagnostic summary from the **actual SHA-bound Agent_Report.json and Project_Diagnostic.json bytes**: source vertex/triangle/texture counts, measured UV/world-corner/normal comparisons and scan issue count with at most32 safe codes. It omits absent metrics rather than fabricating zeros, displays unknown scans as `NOT_VERIFIED`, and never exposes scene names, node strings or paths. The companion requires a closed bounded summary before returning PASS. This projection reuses FORGE results and performs no new geometry analysis.

Companion ledger/attempt state is volatile: crash/restart does **not** resume or adopt historical work. New authorization requires a new live receiver completion in the isolated host; lost authority surfaces HOLD. This is a source integration, not a production install or primary Chrome/Maya E2E claim. Unit fixtures that synthesize receipts prove gate behavior only; native evidence must come from actual isolated P03 import receipts plus real FORGE output.

## Focused checks

```text
python -B -m unittest discover -s p04/tests -p "test_*.py" -v
node --test p04/tests/*.cjs
```

Tests cover exact receipt bytes, original/UUID/session substitution, contradictory Clean/Raw, selected metadata, unknown/queued delivery, duplicate sessions, expiry, no disk adoption, fixed authenticated HTTP capability, immutable P03 overlay build, actual pinned RC02 intake (without DCC) and own-process-tree timeout. Independent review and isolated native evidence are recorded separately; neither synthetic fixture checks nor a ready button are native PASS.
