# P03.1 final independent review

**P03_1_SOURCE_QA_ACCEPT_WITH_LIMITS**

Reviewed product `67da3fd87e1903c0b35457a0978b94ca756cecae`, source/QA/Windows-CI commit `3354902326bae300afd19b54c22a26a8f9304ef6`, stacked on accepted P03 `2a9ad9930f52f8d86c06df0b365f4b3d844d417c`. The six changed extension files have exact canonical SHA-256 values in the JSON companion. Product bytes have not changed since the reviewed product commit; vendored Ripper/viewer and Maya Python payload are unchanged. Full-range whitespace validation passes. Both review P2 findings are resolved; no blocking security/reuse finding remains.

The unified Advanced/primary entry preserves the existing viewer, selected-byte staging and explicit trusted Clean/Raw controls. Resume preserves session, SHA and attempts. Protected and unknown states remain HOLD; neither TTL nor worker interruption clears them. The actual receiver job identity is durably assigned before upload, and stale prior-mode job identities are not reused.

| Evidence | Independent assessment |
| --- | --- |
| Source Node regressions and focused probes | 27 regression tests; 9 controller probes; 2 actual-Bridge persistence-barrier probes passed. Mock boundaries are explicit. |
| Real isolated Chrome adverse matrix | 17 cases passed, including actual IDB fault fixtures, same-session resume, stale source/review navigation, worker restart, explicit cancellation, logical expiry and non-Maya standalone Download. Send downloads: zero. |
| Real Chrome to native isolated Maya | Clean selected cube: 8 vertices, 12 triangles, 6 UV shells, normalized transforms/pivots, verified BaseColor PNG. Separate Raw: 24 vertices with source-corner/UV/normal/material/winding proof. Browser/native job, session and SHA identities match. |
| Complex owned fixture | Independently decoded source: 27,456 vertices, 13,728 triangles, 2 meshes, 2 PNGs. Native strict Clean correctly HOLDs ambiguous topology with confirmed empty rollback; separately acknowledged Raw succeeds on the exact same SHA/session. No automatic fallback. |
| P02 regression independently executed by reviewer | 8 real isolated Chrome/GPU cases passed: Advanced Quick cube/two parts/missing attributes, no-context diagnostic, explicit file live/stale and primary Basic. Its receiver is deliberately a fake artifact sink, not native Maya. |
| Source cohort | Four final Chrome cohorts independently checked: 34 actual files each; 31 byte-identical Git copies, only manifest/endpoint/fence-clock instrumentation modified. |
| Windows CI | Run 42101178100 for 3354902326bae300afd19b54c22a26a8f9304ef6 succeeded on windows-latest, including Python, JavaScript, legacy, Go/native and installer build/source tests with no installation. |

Native Maya evidence uses API 20260300 and manually pumped mayapy main-thread callbacks. It proves real backend execution, not GUI Maya, viewport rendering or MTimerMessage lifecycle. Sentinel scene preservation is true in native runs. Complex native aggregate status remains HOLD because one job intentionally errors; scenario acceptance does not relabel it as an all-jobs-success run. The strict Raw numeric tolerances and FBX/PBR limitations remain documented.

The reviewer checked retained immutable GLB and embedded PNG bytes against native/browser receipts. Complex jobs e40844b0-3b98-439d-bb8b-75510d6fb704 and269f2705-29f7-49ba-b6fc-4cae329bb196 share session83499ea8-8fd3-4d64-a1fc-1eb892a0189a and SHA3d5549f7060db38166c401e117acbb3f8247cb6431ee96d6ea7c6d12613186d9. Cube native identities are recorded in the JSON companion.

The currently exported 37-file snapshot and 36 index entries were hash-checked. No actual native QA credentials, private drive paths/SIDs, private controls, raw logs or browser profiles were found; all eight allowlisted images were visually inspected. Owned localhost URLs are deliberate fixture provenance. Regenerate the evidence index after adding this final review, and perform the requested narrow final prose consistency check.

Acceptance is source QA only. P03.1 primary deployment remains HOLD pending owner approval; primary GUI Raw remains NOT_RUN. Historical primary Clean evidence retains its prior binding/post-scene limitations. No universal site support, full PBR, GUI/MTimer lifecycle or new primary integration PASS is claimed. The reviewer made no production changes; the only browser execution was the authorized disposable P02 regression.
