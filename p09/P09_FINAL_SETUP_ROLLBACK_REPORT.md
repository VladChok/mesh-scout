# Current P09.7 — controlled primary-file adoption completed

2026-11-05 +07. [Actual cutover report](P09_WORKING_MAYA_CUTOVER_AND_E2E_REPORT.md): new restricted38-file/7absence backup and two copy-only rollback rehearsals PASS; real old primary normal exit, free17556, exactly18atomic SHA-journaled file changes, six coherent modules in both roots/matching extension, same primary profile restart and one real E2E PASS. No installer/old uninstaller, registry/pair/userSetup/Blender configuration changes.22extension files already matched and stayed untouched.579opaque scripts/prefs exact across cold transaction and through cleanup;16Maya-owned normal shutdown preference rewrites disclosed separately. Actual rollback NOT_REQUIRED; future restore requires full Maya exit and candidate SHA guards, preserves intervening edits. PRODUCT RELEASE HOLD; candidate/dialog acceptance remains distinct from this file cutover.

## Historical R1/FINAL engine and backup reports follow

# R1 setup / preservation update

2026-11-05 +07. [R1 report](P09_FINAL_R1_EXIT_AND_E2E_REPORT.md): bounded R1 continuation READY_FOR_OWNER_REVIEW; product RELEASE HOLD. Primary installation unchanged:38 file hashes+7 absences, native registration unchanged, no installer/uninstaller executable launched. Real Blender5.2.3 CLI setup-engine install/repair/rollback integration in disposable profiles/dummy HKCU PASS, alongside six setup unit groups/native tests. Installer dialog NOT_RUN.

Only QA gpu-hook.js was atomically SHA-guard updated for the Basic baseColor correction; all six Maya modules remained unchanged, zero Maya reload. Unsigned R1 candidate PE/payload/CRC PASS, SHA0dbbffafc4d3d07ef5824bd0a260873af143645e7bf724b6ba3761a3c865d876. Private backups retained; no primary restore needed. Owner-enabled viewport verification confirms autosave disabled, QA workspace, and exactly one intentional QA-camera delta while106 other nodes remain unchanged. No extra Send/restart/save occurred. Historical candidate bytes/evidence below are distinct from R1.

## Historical FINAL setup report — 2026-11-04

# FINAL · Setup / backup / rollback · PARTIAL

2026-11-04, +07. Runtime source `c6138fa717d7b41477c2b5ea8db34b85bbdeca31`. **Installer engine QA PASS; installer dialog/product deployment acceptance HOLD.** The installed primary environment was not upgraded.

## Backup and coherent staging

The local versioned backup has inheritance disabled and grants access only to the owner and SYSTEM. Credentials/native pointer values remain inside that private directory; they are not in Git. It contains38 existing files and7 explicit absences: both Maya script roots, userSetup, the exact extension tree, actual `bin/meshscout-native-host.exe`, pairing/config and registration baseline. Six absent Clean helper paths are recorded explicitly. A guessed obsolete native binary path is also recorded as absent.

All existing backup bytes were SHA-checked against their sources. A copy-only40-path cohort rehearsal (12 Maya paths across two roots plus28 extension files) restored original bytes and six helper absences. The second rehearsal preserved a deliberately altered file rather than overwriting it. This is a guarded copy rehearsal, not a host cutover or installer GUI test. [Redacted manifest/results](P09_FINAL_TEST_ARTIFACTS/backup-manifest-redacted.json).

Six matching modules and the extension were staged to a **new private QA tree**. MAYA_APP_DIR alone was not treated as isolation: LOCALAPPDATA/pairing, import root, Blender converter profile and TEMP were also scoped. Maya's new trusted import-root environment override requires an absolute path; normal defaults are unchanged. The successful runtime's six SHAs match its staged cohort. Primary userSetup, installed scripts, real pair, native registration and main Chrome profile were not modified.

## Real installer-engine tests

The opt-in [Windows integration test](setup/integration_windows_test.go) invokes production performInstall and conditional restore logic, real Blender5.2.3 extension CLI and real dummy-HKCU operations. Every home/appdata/Maya/Blender profile is in t.TempDir under QA TEMP. It never invokes the installed old uninstaller or Setup main/dialogs, never writes the actual NativeMessaging registration and never starts an interactive Blender.

| Case | Outcome |
|---|---|
| Fresh local Blender repository absent | Reproduced failure: only `system` existed; `install-file -r user_default` failed |
| Guarded repository initialization | PASS: list first, add only missing local user_default; no clear-all, remote sync or modification of existing repositories |
| Actual addon install and repair | PASS through official background/disable-autoexec CLI |
| Six Maya scripts + matching extension | PASS staged from embedded payload; source/build payload equality checked independently |
| Previous valid Blender preferences | PASS: constructed in real Blender, restored byte-for-byte after install/repair |
| Earlier synthetic Maya Bridge/userSetup/extension/pair | PASS exact restoration; no pairing rotation; helper absence restored |
| Injected late Maya-stage failure | PASS conditional recovery from on-disk journal before finishRollback |
| External edit after installer write | PASS preserved, not reclassified as installer-owned by finalization |
| Existing P08 / absent native registration | PASS restoration in dummy HKCU namespace; actual registration untouched |

The journal now records expected candidate SHA **before** replacing each captured file. Failed rename no longer deletes the destination as a fallback. Official Blender CLI output has a separate bounded set of previously captured file targets, because that process writes its own preferences/package files. Source restore functions remain conditional; they do not authorize cleanup of unknown paths or real artist preferences during QA.

Repair/rollback is not claimed to survive arbitrary power failure, corrupted state, an incomplete external CLI write, or concurrent owner preference editing. A failed production install still requires the reviewed conditional recovery path; no automatic universal rollback claim is made. Do not run the old P09 uninstaller.

Logs include the original interruption reproduction, repository diagnostic, intermediate expected finalization rejection and final7 top-level Go test groups (six unit groups plus the opt-in integration group with two cases). CI skips the real Blender integration group unless its explicit executable variable is set; local real-engine evidence supplies that gate.

## Candidate

Unsigned Windows amd64, version0.9.0, built with Go1.27.3. **6,972,416 bytes**, SHA-256:

`367e85096ad3ab29fbecd69cbb9614e91e281707566112d24f581d744463c047`

MZ/PE headers, payload ZIP CRC, exact embedded payload bytes, six Maya modules and all extension payload bytes match the source files. [Full SHA manifest](P09_FINAL_TEST_ARTIFACTS/candidate-verification.json). [Candidate files](P09_FINAL_CANDIDATE/README.md). Build timestamps/VCS metadata mean a later rebuild may have a different PE hash; bit-for-bit reproducibility is not claimed. No signed/public release or installer-dialog PASS is implied.

The coherent QA stage remains in the private workspace, not in the owner's installation. Its window/listener closed after a controlled quit, but the source QA Maya process remained alive; do not start a second receiver or restore files into a still-running cohort. The backup stays preserved. No host rollback was needed because installed-file writes were zero.
