# P09.6B sanitized source QA evidence

All Maya scene/node data is synthetic from a separate mayapy process. No owner scene contents, pairing credentials or private path prefixes are included. `$QA_ROOT`, `$SOURCE_ROOT`, `$WORKSPACE`, `$USERPROFILE`, `$MAYA`, `$BLENDER` redact local prefixes; actual file existence/SHA was checked before redaction.

- `capture-provenance.json`: owned raw attribute arrays and actual Basic/Advanced writer provenance; **browser capture NOT_RUN**.
- `fixtures/*.glb`: immutable inputs; `owned-webgl.html` prepared but not opened.
- `baseline-*.json` and `baseline-input-provenance.json`: real legacy Blender/FBX/Maya topology and comparable source hashes.
- `blender-qa.json`: real converter manifests, metrics and digest of full working corner arrays; full arrays can be regenerated with the committed harness.
- `weld-reports/*.json`: per-conversion distinct working report and source/derivative SHA.
- `maya-qa.json`: actual backend jobs/receipts, final Maya topology, UV shells, material/file graph, per-face/corner checks, old-scene before/after matrices and digests.
- `p094-*-evidence.json`: actual legacy regression, 8 fixtures, 12 albedo links.
- `performance.json`: bounded pure algorithm traced-heap measurement; not DCC RSS or maximum-size SLA.
- `isolation.json`: installed file hashes compared privately, unchanged owner PID, no GUI/live HTTP/executable installation.
- `source-revision.json`: tested worktree byte SHA plus committed-content SHA; Git EOL normalization may distinguish them.
- `ci-result.json` / `logs/`: Windows CI and local results, including retained first-attempt failures.
- `artifact-sha256.json`: SHA of all other evidence files. `.gitattributes` preserves measured artifact bytes.

Reproduce from repository root (use separately isolated profiles and correct Blender/mayapy executables):

```text
node p09/tests/p096_fixtures.js <QA_ROOT>/fixtures
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python p09/tests/real_p096_clean_qa.py -- blender --work <QA_ROOT>
mayapy p09/tests/real_p096_clean_qa.py maya --work <QA_ROOT>
```

These are opt-in standalone QA commands, not instructions to run in the owner's open Maya or to update installed scripts. Full PBR, live browser/GPU capture, GUI screenshots and product release remain HOLD.
