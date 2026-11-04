# P09.6C sanitized evidence

All scene/node data comes from synthetic standalone mayapy scenes. No owner scene was queried, and no installed Bridge or Chrome profile was operated. `$QA_ROOT`, `$SOURCE_ROOT`, `$WORKSPACE`, `$USERPROFILE`, `$MAYA`, `$BLENDER`, `$CI_ROOT`, `$CI_PROFILE` redact path prefixes. Actual file existence/SHA was checked before redaction.

- `rollback-qa.json`: 28 negative/fault cases, actual disk receipts / authenticated HTTP equality, old and foreign numeric snapshots, quarantined inventories, native support before fault and the explicit successful second QA job.
- `maya-qa.json`: 10 positive clean assets and six expected HOLD cases, all P09.6B numeric checks retained.
- `blender-qa.json`: 15 actual conversions/manifests; large corner arrays replaced by their digest, reproducible from committed fixtures/harness.
- `p094-*-evidence.json`: real eight-case legacy regression, 12 albedo links.
- `source-input-sha256.json`: immutable owned GLB/PNG hashes. Input bytes already exist under `../P09.6_TEST_ARTIFACTS/fixtures`; generator `../tests/p096_fixtures.js` is unchanged.
- `source-cohort-sha256.json`: six Maya modules + matching tracked extension tree; worktree byte SHA and committed-content SHA distinguish Git EOL normalization.
- `ci-result.json`, `logs/`: actual tests, retained first HTTP attempt and Windows source CI. Build only; candidate executable not run.
- `isolation.json`: process/profile boundaries and prohibited live operations not performed.
- `artifact-sha256.json`: SHA/size of the other evidence files; artifact bytes preserved by `.gitattributes`.

Reproduce only in separate approved standalone processes with isolated profiles:

```text
node p09/tests/p096_fixtures.js <QA_ROOT>/fixtures
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python p09/tests/real_p096_clean_qa.py -- blender --work <QA_ROOT>
mayapy p09/tests/real_p096_clean_qa.py maya --work <QA_ROOT>
mayapy p09/tests/real_p096c_rollback_qa.py --work <QA_ROOT>
```

The harness resets only its own synthetic scene between cases, outside the source transaction, after recording assertions/evidence. Source rollback never resets/saves/undoes the scene. Quarantine cases deliberately remain in place until the standalone fixture/process ends; no automatic recovery is claimed.
