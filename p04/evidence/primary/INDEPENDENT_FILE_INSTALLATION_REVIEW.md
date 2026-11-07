# Independent primary file installation review

**INSTALLED_FILES_ONLY_VERIFIED.** Independent read-only checks passed before and after the owner-authorized application of the sealed v4 package. This record establishes installed bytes and preserved file invariants; it does not establish live Maya activation, Chrome reload or an inspection through the primary host.

Manifest SHA256: `fdebf1b18ac21a43d7bb1dfb67177d1915abde790e32951116cf9368c06b19fb`.

All 19 reviewed production source hashes match both the workspace and published commit `a96c63a3ce6e3607e8116820e4697cc466a5fd90`. The preapply audit checked all 193 proposed source bytes and destination baselines, three original backups and restore rehearsals, the current 14-file runtime, exact frozen RC02 inventory, approved P03 cohort and executable/configuration pins.

The independent postapply readback verified all 193 destination hashes against the sealed manifest and the complete `INSTALLED` journal. The 41 untouched extension neighbors remain byte-identical. All three original backups and restore rehearsals remain exact. The seven P03 receiver files, existing pairing-file hash and four named profile/shared `userSetup.py`/`userSetup.mel` states are unchanged. This userSetup claim covers those named candidates, not every possible Maya script search path.

The three replaced files retain exactly the preapply owner/group/DACL security-descriptor hashes. The reviewed deployer compares each actual existing target with its actual temporary file before replacement; it has no ACL setter or permission fallback. SACL is outside this audit and no privilege was enabled. The independent reviewer created no primary temporary files, changed no primary files, controlled no applications and performed no scene operation.

Machine-readable evidence:

- `independent-preapply.json`, SHA256 `392a6e2e9b3dcf008805510ed8f503623d266b1a71d75098f9debdc0b06c2c5e`.
- `independent-postapply.json`, SHA256 `5a7b8b127967efb258a1f33e3e8a7b5c4a86a939c504bb72005cf2fadc7fc850`.

Application activation and the next ordinary Mesh Scout import remain separate checks. No Chrome security-policy bypass was attempted by this reviewer.
