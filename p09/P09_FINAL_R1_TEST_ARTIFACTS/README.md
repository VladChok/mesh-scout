# FINAL R1 synthetic QA evidence

Read [the R1 report](../P09_FINAL_R1_EXIT_AND_E2E_REPORT.md) for acceptance and limits. All scene contents here are agent-created synthetic QA, never the primary owner scene. Pair/config/profile/backups are excluded. Paths are replaced with symbolic roots. The SHA manifest binds the exported evidence bytes, not an assertion that sanitized JSON equals private raw JSON byte-for-byte.

- `gate-a.json`, `cold-exit-observation.json`, `cold-a/`, `cold-b/`, `os-final.json`: fresh identity, real graceful exit and restarted GUI Maya.
- `live/`: numeric API snapshots, exact pre-Send scene records, terminal native-job snapshots, independent comparisons, auth and coherent QA source hashes.
- `receipts/`: real disk receipts, separately compared with authenticated HTTP and native snapshot copies.
- `captured-assets/`: actual owned browser-captured GLBs (including failed Basic before correction), never substituted mayapy fixtures.
- `textures/`: existing SHA-named PNG bytes from the actual linked file nodes.
- `browser/`, `browser-v2/`: actual headed Chrome popup results/native auto-pair checks before and after the bounded Basic correction. Credentials excluded.
- `images/`: Playwright actual browser-page screenshots; native Maya Qt Outliner grabs; actual GUI playblasts. The three sentinel viewport PNGs are **wrong-camera historical diagnostic evidence**. The later `framed-assets-proof-viewport.png` is actual GUI Maya textured-import proof after one owner-enabled guarded QA-camera reframe. None are OS screenshots; the combined shot retains overlapping earlier jobs, not an isolated per-job beauty test. The intentional camera delta and unchanged106 other nodes are recorded in `live/viewport-final-verification.json`; the original baseline is not replaced.
- `owned-fixtures/`: exact localhost HTML/GLTF/BIN/OBJ/MTL/PNG sources. All are owned synthetic fixtures.
- `regression/`, `logs/`: fresh real Blender5.2.3/Maya2026.3 mayapy, rollback/P09.4, Python/Node/legacy, Go and installer-engine results. Backend `gui:NOT_RUN` fields remain accurate; live jobs are separate evidence.
- `harness/`: audit copies of the bounded workspace QA scripts with paths redacted. **Do not execute these evidence copies as a deployment recipe.** Original workspace-relative layout, guarded QA roots, current PID/creation and live process separation are prerequisites; a stale numeric PID alone is insufficient.
- `candidate-verification.json`, `installed-preservation.json`, `scope.json`: source/payload/PE identity and unchanged primary installation. Installer dialog NOT_RUN; release HOLD.

The fixed Basic path is commit49230729b91027947137b1f5c85141d7b43d15fb. Windows CI41878580206 SUCCESS covers that production-source head. Prior report-head37f04fa CI41882329957 also SUCCESS. Latest viewport-evidence commit CI is linked in the updated PR handoff. The previous blocked handoff is historical: owner-assisted native capture now resolves that visual blocker. READY_FOR_OWNER_REVIEW for R1; PRODUCT RELEASE HOLD remains within the full report limits. No merge or public release.
