# P03.3 Primary adoption — controlled installation report

**EXACT15_INSTALL_PASS / EXACT3_STATUS_PATCH_INSTALL_PASS / OWNER_TRIGGERED_AFTER_STARTUP_RUNTIME_PASS_WITH_LIMITS / PRIMARY_REASON_PENDING / RETIREMENT_AND_SEND_NOT_RUN.**

The exact fifteen-file cold installation and independent readback passed. Maya was launched normally once with its existing profile. Its initial startup pair remains HOLD; a separate owner-triggered after-startup pair now passes both samples with independent review. The owner subsequently saw the new recovery page with its top button disabled before any click; one extension-only Reload did not change that. A separately reviewed three-file status diagnostic update is now installed and independently checked. It does not relax eligibility or clear historical state. Owner activation and one visible reason-code observation are pending. No retirement confirmation or new model import has been performed.

Frozen source: `bb82d4c4472ab8ca00a1eeb3316e8493e1b0dbd5`.
Exact15 baseline cohort SHA-256: `79a874b3b52b3b011ba14fcec2eca1c0477dcfefaa9a8a480603ec2894451dac`.
Current diagnostic-patch cohort SHA-256: `7608c823645b354262a716da094eded852056f6e85c78d98c996b8f3b8ac122e`.
Source adoption-manifest SHA-256: `1780ea446093d0933afbc0842fabd161f994d65f78aae1e058b32f6cf466b31b`.
Fresh private backup-manifest identifier: `ea03cecad3a5923cdc773fba8c379bc8be788f623be4c66a57bd297d07b0b6ed`. These two manifests serve different purposes; their hashes are not interchangeable.

The previously accepted [Windows CI run 42272125237](https://github.com/VladChok/mesh-scout/actions/runs/42272125237), job `128079059071`, passed on this exact source: 48 Node and 26 Python tests plus cohort/adoption checks. These accepted installation-source and Autodesk tests are reused. Focused new status-only tests are reported separately and do not replace that evidence.

## Current acceptance

| Stage | Status | Evidence and limit |
|---|---|---|
| Source and isolated QA | PASS WITH LIMITS, reused | Accepted source report and exact-source CI; not a primary-runtime assertion |
| Fresh cold preflight | PASS WITH LIMIT | Maya process and port 17556 absence OS-verified; Chrome Off remains owner-reported only |
| Fresh private backup | PASS | 14 existing targets retained; the fifteenth target was previously absent; bytes and private custody independently checked |
| Copy-only forward/reverse rehearsal | PASS | 14 replacements +1 new file; reverse restores 14 and removes only the owned new file; scratch SHA/ACL/owner metadata restored, neighbors unchanged |
| Exact15 installed files | PASS | 14 replacements +1 new file; 12 extension targets and 3 active Maya script targets; no installed ACL setter calls |
| Independent installed readback | PASS | All candidate SHA/security verified; stage FileIDs matched recorded targets; 32 extension and 508 other user-script neighbors unchanged |
| Protected installation state | PASS in recorded scope | Protected 12 files including unchanged app copies, pairing and userSetup; two Native Messaging files and recorded HKCU state unchanged; directory security/IDs unchanged |
| Maya startup / loaded-code / Receiver | PASS in recorded scope | Sole normal primary PID 211528; exact creation identity and port owner independently checked; required three loaded modules verified by source anchors; Clean module has only disk proof because it remains lazy |
| Initial startup Timer pair | Historical HOLD retained | Ticks 5→7; ages 7.734→0.266 seconds; unchanged freshness threshold <2 seconds. Initial stale sample retained |
| Owner-triggered after-startup Timer pair | PASS WITH LIMITS | Ticks 2346→2350; ages 0.312/0.234 seconds, both compiled-code/listener checks PASS, same Receiver/generation/callback and empty queues |
| Chrome activation / primary UI | DIAGNOSTIC_PATCH_INSTALLED / REACTIVATION_PENDING | Earlier owner screenshot showed new page with disabled button and no click; one Reload did not resolve it. After exact3 update owner On and one typed STATUS reason are pending |
| Exact3 status diagnostic patch | PASS, separately reviewed | Fresh private backup3, copy forward/reverse3, exact SHA/ACL and independent actual44/41-neighbor readback; no Maya lifecycle, HTTP or database action |
| Review / IndexedDB / retirement | NOT_RUN | No database calls or archive operation during installation or independent readback; no claim of a fresh database comparison |
| Model Send / scene changes | NOT_RUN | No model sent and no Maya actions by the installation or independent readback |

The extension grew from 43 to 44 files. Eleven existing extension files were replaced, one was added, and the other 32 were independently preserved. Three active Maya user scripts were replaced; 508 other files in that recorded user-script scope remained identical, including recorded FileIDs. These counts describe the measured installation scope, not a scan of every user file or every Chrome setting.

The independent readback records `PASS_EXACT15_INDEPENDENT_READBACK` at `2026-11-06T19:09:21.111630+00:00`, exact after-snapshot SHA `0988105857fefe4db0b951e13e5a317c306f7b4a97ab6f450e425d903bbe1239`, and journal SHA `84fccab0275297ecbd2b4c97d37491ed8036d9494c08a23463322f1ef6fca402`. It verifies pristine backup14/candidate15, a single 15-entry journal, absence of all recorded stage files, and owner/SYSTEM private custody. The reviewer performed no installed writes, GUI actions, Maya actions or database calls.

## Actual startup observations and remaining gate

The first diagnostic launcher attempt stopped before launch intent or Popen: legacy Windows PowerShell could not autoload its ACL module. The reviewed workspace-only correction selected the already available `pwsh`; no installed file changed. That exposed an ownership mismatch on the newly created diagnostic workspace directory. Its DACL already allowed only the owner and SYSTEM. Only that one workspace directory's owner was corrected, preserving its DACL, group, control, FileID and every child file snapshot. No installed ACL changed. Both prelaunch failures and prior helper bytes are retained privately.

After another full cold verify, the first and only actual Maya launch created PID `211528`, creation FILETIME `134384662717168196`, without an old-scene argument. Two bounded Qt observations captured each raw sample before its readiness assertions. They recorded a stable Receiver instance, generation and owned MTimer callback, empty upload/job/ready queues, no Bridge errors/events and unchanged coarse scene state between samples. The first raw Timer age was `7.734` seconds at tick `5`; the second was `0.266` seconds at tick `7`. The second sample verified actual loaded code and listener ownership. The diagnostic Qt timer stopped and was destroyed; the Bridge remains running.

The strict pair verdict is **HOLD**, even though the later sample passed. **ROOT_CAUSE_UNKNOWN** for the initial freshness delay: startup activity or idle scheduling is compatible with the observations but was not independently instrumented. No freshness threshold was increased and no installed Timer fix was attempted. Independent retained-evidence review SHA: `32d83eb9cf8ef11cfa9bb3af477169b984a790fc6fb5012d2f6f27c44bbfae14`.

The owner then performed the separately prepared read-only entry in the already opened Maya, using the same frozen observer and fresh private outputs. This was not a restart, import or recovery witness. It resolved the pending runtime readiness gate without consuming the irreversible retirement intent as a diagnostic probe.

The one-use entry had independent review `PASS_ONE_OWNER_TRIGGERED_READONLY_PAIR_ENTRY`, SHA `3b3413c8a89ee2aa6343a446d2f5f384eaa2b9e4a36c972bf6eb98fc544aa366`. It reused unchanged observer SHA `e52d91efe6d8743f03786af39b0440e3b196e01d129cf9ffcc8dc96193c1d3df`, checked the same process identity before Qt and consumed a new local single-use marker. Actual later samples recorded ticks `2346` and `2350`, with ages `0.312` and `0.234` seconds. Both source/listener validations passed; Receiver, generation and callback remained stable, queues were empty, no Bridge errors were recorded, and coarse scene state was unchanged. The new diagnostic timer was destroyed.

Independent `after-startup-runtime-review.json`, SHA `3e341dacf8181d122f7b76aba6a22731edc7c82ab2555d6d4d490943e2a19483`, confirms **PASS_OWNER_TRIGGERED_AFTER_STARTUP_RUNTIME_WITH_LIMITS**, including a fresh OS check of the sole PID/creation and sole listener17556 ownership. The reused observer's literal `AUTOSTART` result is normalized to **OWNER_TRIGGERED_AFTER_STARTUP**; it does not replace or relabel the original startup HOLD. Freshness is point-in-time proof, not a continuous lease. The initial delay's cause remains UNKNOWN.

The owner opened the installed recovery page after correcting an invalid URL. Its top button was disabled immediately with the generic message that a prior attempt requires checking. The owner explicitly confirmed no click or native confirmation. One extension-only Reload was then completed; the button remained disabled. No more Reloads or operation retries are proposed. No browser-profile/IDB/CDP bypass, automated retirement or Send is used.

The prior UI collapsed failed or unsupported STATUS responses into the same generic message; that message did not prove an earlier retirement intent exists. Source inspection reproduced a legitimate legacy cancellation path that preserves an unconfirmed row while setting its payload bytes to undefined. The strict retirement validator rejects such a row. This is a source-proven possibility, **not a diagnosis of the owner's actual row**, whose shape remains UNKNOWN. The new diagnostic patch reports bounded owner-only reason codes without returning rows, raw exceptions, keys or payloads and without changing operation guards. Its exact three extension targets are recorded in `p09/candidates/p033-status-diagnostics/adoption-manifest.json`.

The exact3 patch passed 12 focused and 11 operative tests, five actual isolated Chrome cases, independent review and Windows CI `42284861231` at source `3983bc19d15cde7ea1834d1c99bb20430f4d6bc5`. After the owner's fresh Off reply, the extension-only installation created a new private backup3, passed three copy-only forward/reverse replacements and independent frozen review, then replaced only `review-retirement.js`, `recovery-ui.js` and `recovery-machine-cohort.json`. Independent actual readback `81c47aa0a0512de694f7a00dd21a7d869d9497526916a7d6d30ea8787991b75a` confirms all 44 files and 41 unchanged neighbors, exact target SHA/security/identities, directory security and 15 protected files/native state. The backup manifest SHA is `3738c0600b595c0b09ee6b0fdfc8ba2a6d2bdb62b5e0aaef434c667ceef6f3d2`. No installed ACL setter, Maya query/restart, Receiver request, browser database access, retirement or Send was performed. Off/idle remains explicitly owner-reported. See `P03_3_RETIREMENT_STATUS_DIAGNOSTICS_REPORT.md` for current exact3 scope and evidence.

## Exact installed target SHA-256

The before hashes are the frozen source adoption manifest values and were checked against the fresh backup. The after hashes below are the manifest's exact candidate values, independently matched to the installed files. Only `review-retirement.js` was newly created.

| Target | Operation | Before SHA-256 | Installed candidate SHA-256 |
|---|---|---|---|
| extension / background.js | replace | `1f135e2189235c42249bef8a1b95ae553ee30af5bf6421cf9502d886b217ba5d` | `d4b159871a80dd51ed1414b6ffbb15512dfb297c3276b90443cb4651a74e08b0` |
| extension / recovery-core.js | replace | `b95cbaa3009b297cdd06e78d2f8e9af0a6c3f560db96a004b0d29ba786429579` | `4b391c0bd6a8d2225f7450b06bf81f8ffd31a7c06fa78bd7b71ef683005952cd` |
| extension / recovery-machine.js | replace | `6fa682edbd2b6e22a737c765ac36241b2b3cf0c96aee24fc0c2c3499d6793980` | `987c8c8a9000a5ca60630c2d08b67eee79a15367781927457543a9dfce87ba7a` |
| extension / recovery-ui.js | replace | `fb4e33e109791c1ef8b4ae301b43578b26220b80e74124a37c23c8602fc1688e` | `a25426a2312a2e4b6f24ca070a56567beef103dbe91dc36e319c62d86306c399` |
| extension / recovery.html | replace | `c060e0a886dac06fb600572a33cef46c681ecb978532853e8d09eadd24f2d645` | `21a168ee05a510fb29eb09b26dd7953cdb77978ee494eac3af7618fb4bba7d99` |
| extension / review-store.js | replace | `5bccba20958bab4fe6849a499867e8edbccb5c02d00a29732349cbec7457ff44` | `b10750a7e4c9e77518099f3c4a29d4c43856bd0b987c98fef9914209f5575a05` |
| extension / review-controller.js | replace | `85cd1d494723657b7c17e60dc8d1174bcf83e32a9a23448359f6e0a647e32343` | `1bca17c3d443d5b49440eff98fe25f7e796b28e37b973d953e09cc4b445a30ea` |
| extension / review-retirement.js | add | `ABSENT — new file` | `5e4f869fd4b4613255c3c7974922f548aa56604b2b65a3d8bec06698c1161bbf` |
| extension / direct-bridge.js | replace | `44120657b8fc59d7449891c2d61239a4aef888952ad9bae23f70cd9d4db9d5a3` | `86885bade25479f7c35b46bb1ab375d53fa03954825cd2e4529757689e4eecc2` |
| extension / review-ui.js | replace | `a3470106942c9dc3667814bfd9037f9811e2aa5088afe33b5ee311695a5e4832` | `56aec8985ef5e3ed8065195e2d36a065362cfd9196cb0e97e6b1adc962881508` |
| extension / direct-popup.js | replace | `4a4102f2f84dc8ede17fc277a4c3a66fc2ba416a3365024ab159115847392d27` | `ce042c6e27f78fee6eeba2cbd361feb87b068c054c91a531024ae8d79d01dbbe` |
| extension / recovery-machine-cohort.json | replace | `330c0d9968f0bd24f6522d65f14f064598c3c9a1736b4a2c64c6bfd3386090ad` | `79a874b3b52b3b011ba14fcec2eca1c0477dcfefaa9a8a480603ec2894451dac` |
| maya / mesh_scout_receiver.py | replace | `1b9be5f3ba9490ed54bd5b670e4e53967bdce4293b79c1c93b1a558e5064cbda` | `fa16f50998ffbef6545ecb405ab6b6f059ef8c2d15abbb72ffe9e1d35ce05b48` |
| maya / mesh_scout_recovery.py | replace | `200c1858a62f205c519ea3f11f56cc7dce860e952ff23e727526cae2e87c5809` | `87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1` |
| maya / mesh_scout_clean_maya.py | replace | `84fff3b2b3dab78653c2d2699bb28e74c73e4b347694a70ee9d72afa5593873e` | `5cd5da01cc62114eb852ebfdd4bba869dd5a185a7d7e26b3301c650931f581a9` |

## Reused source evidence and practical limits

The source report `P03_3_TRIPO_COMPLETION_QA_REPORT.md` remains the source acceptance record. Its real isolated Blender 5.2.3 and Maya 2026.3 test decoded one owned 4096² PNG and verified 8 vertices, 12 triangles, one connected component, six native Maya UV shells, all 36 face corners, standardSurface/sRGB/exact texture SHA, placement and 58 sentinel nodes. The new UV fix changes only corner-only shared UV indices between edge-disconnected islands. Raw behavior is unchanged.

The actual isolated native handshake used main-thread MTimer callbacks and two signed witnesses with the unchanged 15-second TTL, exact loaded-code guards, and a separate one-use ledger. The real isolated Chrome scenarios and native handshake were separate component tests, with the documented synthetic seams. They do not establish a completed primary retirement chain.

Future known image-validator refusals have a verified job/SHA/session/mode proof; unknown network outcomes remain HOLD. One decoded 4K RGBA image is supported within the unchanged aggregate, encoded-size and upload bounds. The actual failed Tripo model's image dimensions remain UNKNOWN. Arbitrary Tripo compatibility, full PBR, peak RAM and current primary model fidelity are not claimed.

## Rollback and remaining operation

The fresh private backup contains the 14 previous file contents and security metadata; the fifteenth path was absent. Scratch forward/reverse verification passed with SHA/ACL/owner metadata restoration. **Original target FileID restoration is not claimed.** The live cutover intentionally records the replacement stage IDs, while unchanged neighbor and directory IDs remain preserved.

A rollback before any owner retirement must be cold: normal Maya closure, idle extension Off, verified backup pins, and only the known candidate bytes at the 15 target paths. Restore the 14 previous contents and recorded security using the reviewed bounded method; remove only the owned new file if its identity/hash still match. Foreign drift is HOLD. Do not use a mass ACL reset, old uninstaller, blanket directory replacement or a forced process exit.

File rollback cannot undo later IndexedDB history. After an authenticated owner retirement, the old code cannot interpret the new preservation record and must stay HOLD; do not erase the record, restore database history, or replay the old UUID. Such a rollback requires a separately reviewed preservation plan.

Next operation: owner enables only Mesh Scout and opens the installed recovery page; read its bounded reason without pressing retirement or Send. Installation is complete and must not be repeated. No second Maya launch, repeated Timer probe, automatic retirement, old Send replay or new model Send is planned.

## Public evidence custody

| Public evidence item | SHA-256 |
|---|---|
| adoption-manifest.json | `1780ea446093d0933afbc0842fabd161f994d65f78aae1e058b32f6cf466b31b` |
| prepared.json | `f8ac0a8e8ac3338ea7d0c72e1f4e492dfbd492b22160303322f94c1365e5d45a` |
| scratch.json | `d6bc4eaaf603907e6db9d30012ff2454e91e74fc5b5604a5cbdf6c67ee091139` |
| installed.json | `6b476003627bf7bca8d22c579cd562b4284fb9e3dc677197c9c3b168a231b7e5` |
| actual-postcheck.json | `586bbdca304759a749dfc6297fc45b95b554da312700ed39e1a50d2a6455ba40` |
| windows-ci.json | `8f635be2ac2b17bf27a15db350fcea47bf21fbe01b99314d95edac46f96aac61` |

Helper SHA-256 retained by the preparation, scratch and independent readback: `9ab82c5c69714272f87e071099adb0864940b61945027b32dc6efb928808ab27`.

Minimal publication bundle proposal: this report; the source adoption manifest; the already sanitized `prepared.json`, `scratch.json`, `installed.json`, `actual-postcheck.json`; and the accepted `windows-ci.json`. Append only a sanitized runtime summary and owner-operation outcome when those exist. Include SHA bindings to privately retained records, not those records themselves.

Use an explicit field allowlist when preparing additional public summaries: status, source/cohort/hash identifiers, counts, booleans, UTC timestamps, numeric timer samples, named proof stages and declared limits. Exclude raw private manifests/backups, absolute owner paths, ACL SDDL/SIDs, user names, pairing/authentication material, signed witness bodies, database rows, payloads, private URLs, scene/object names and full exception text. A digest does not make the original raw record safe to publish. No new generic sanitizer or broad collection is needed.

The reporting worker assembled the installation draft from public artifacts only. The orchestrator subsequently added the bounded startup observations and independent runtime-review verdict. The independent reviewer made only read-only file/OS checks; no Receiver, Chrome or IndexedDB requests were made. No merge or public release is included.
