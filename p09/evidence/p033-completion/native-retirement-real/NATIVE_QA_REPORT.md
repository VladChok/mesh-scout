# New retirement-format native witness — isolated actual Maya QA

**REAL_ISOLATED_RETIREMENT_MTIMER_PAIR_PASS.** One fresh mayapy process, PID 205680, loaded Maya API 20260300 and the exact reviewed source pins. Its own Receiver used loopback port 57999; production ports 17556/17553 were not contacted. The process exited normally with code 0 in 4.76 seconds.

Two new-format challenges were sent by an owned HTTP client thread. The actual Maya main-thread MTimer callback serviced both through the unchanged authenticated idle-witness endpoint. HMAC, runtime/process/listener identity, exact compiled code anchors, challenge fields and the unchanged 15,000 ms lifetime all passed. Witnesses were observed 420 and 826 ms after challenge creation; actual MTimer ticks advanced from one to three.

The separately seeded synthetic original recovery ledger remained exactly unchanged. The new target ledger recorded one attempt and two phases. Queue, uploads, ready work and active jobs remained empty. The empty owned scene's UUID set, dirty/name status, units and up-axis were unchanged. No model import, scene save/reset, Chrome activity, owner archive or working IndexedDB access occurred. Cleanup stopped only this test's Receiver/Bridge, then uninitialized its own standalone Maya.

Source pins:

- `mesh_scout_maya.py`: `300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c`
- `mesh_scout_receiver.py`: `fa16f50998ffbef6545ecb405ab6b6f059ef8c2d15abbb72ffe9e1d35ce05b48`
- `mesh_scout_recovery.py`: `87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1`

The source and execution boundary were independently reviewed before this single run. `runtime/result.json`, `launch.json` and the private synthetic witness pair retain the evidence; `evidence-manifest.json` binds the exact scripts and results.

Limits: standalone explicitly pumps Qt/Maya idle events; this is not a production GUI responsiveness measurement. The signed row/database/payload hashes were synthetic fixtures and do not establish the current owner's row contents or the outcome of its old import. The target session/job identifiers select the reviewed capability, but no owner data was read or retired by this test. This result adds native code/MTimer/HMAC proof to the already completed isolated protocol tests; it is not primary deployment approval.
