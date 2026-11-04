# P09.7 Gate A — read-only evidence

Read [the primary-profile preflight report](../P09_WORKING_MAYA_PREFLIGHT_REPORT.md). No deployment, restart, close, reload, Send or GUI automation occurred in this gate.

`os-initial.json` and `os-correlated.json` freshly identify Maya74268 and its listener; the old88800/34592 identifiers are historical. `live-readonly.json` is the owner-executed, process-creation-guarded Maya inspector result; paths are represented by role labels, and scene names/UUID contents are excluded. A disk hash beside a loaded module is not a measurement of its in-memory code. Old timer handle presence is not proof of increasing ticks.

`disk-audit.json` records both primary Mesh Scout roots, old/candidate SHA, explicit helper absences, exact extension diff and protected-file hashes. `native-pointer-audit.json` records only pointer/manifest hashes and equality, not their private values or tokens. `proposed-cutover-journal.json` is **a non-executable plan, not approval or an installation journal from a completed cutover**. All18 proposed changes remain unauthorized pending Gate B approval. Twenty-two extension files are already identical; the bundled Blender ZIP belongs only to the extension, not a Blender installation change.

`readonly-inspector-template.py` is a path-free audit copy; its workspace/config marker intentionally makes it unsuitable for blind execution. The actual guarded one-shot inspector was prepared locally in outputs and already executed by the owner. No repeated execution is requested. UserSetup contents, private path mapping/launch command, unrestricted backups and pairing data are excluded. `artifact-sha256.json` binds exact exported bytes; `.gitattributes` preserves native Windows line endings.

R1 PASS demonstrated the separate QA profile only. Actual primary-profile Clean cohort adoption and Chrome E2E remain **NOT_RUN**; PRODUCT RELEASE HOLD.
