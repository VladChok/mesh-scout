# Source-only candidate: image-validation refusal

This directory is an isolated candidate, **not the accepted payload or an install bundle**. Primary installed files and `p09/payload` remain unchanged. The base is the accepted product source at `2c1ca225cfcb4041444cc827578c14eb86602b79`, with evidence-only PR head `c00dbb9c6de6d33d6acb805215439acb52a45061`.

The candidate modifies four logical product files: Maya `mesh_scout_receiver.py`, extension `direct-bridge.js`, `review-controller.js`, and `review-ui.js`. The copied `sha256.js` is an unchanged test dependency. Existing controller regression tests differ only in the import path used to select this candidate.

Future typed image refusals bind computed payload SHA, job UUID, Review session and requested mode after full-upload SHA verification and before preservation/enqueue. Only three recognized image-validator errors qualify. No rollback PASS is invented. The client rechecks the proof and persisted identities, enters the existing held state, disables both Clean and Raw, and permits explicit local closure. Network, checksum, storage, unknown exceptions, missing proof, stale bindings and interrupted operations remain unconfirmed. No automatic cancellation, resend or Raw fallback is added.

Run the focused source tests from this directory:

```text
node --test test_prequeue_client.cjs test_p03_review_regression.cjs
python test_prequeue_rejection.py
```

The Python tests use one disposable loopback Receiver on port0, never17556/17553, with synthetic assets and private temporary roots. They do not run Maya, Blender or Chrome. The Node UI check uses a simulated DOM, not a real Chrome screenshot.

`optional-4k-capacity.patch` is a **separate, unapplied capacity proposal**. It changes only decoded per-image capacity16→64MiB, retaining4096 maximum axes,64MiB aggregate decoded images,8MiB embedded image and32MiB upload limits. Its boundary cases run in a separate in-memory module. It does not prove that the owner's Tripo model fits: its image dimensions were not retained. No resizing, texture replacement or changes to vendor Ripper are included.

## Installation HOLD

Do not copy this folder into the working installation. Updating Receiver/controller changes critical runtime pins; the accepted live recovery-machine state retains the previous candidate identity. Merely regenerating `recovery-machine-cohort.json` can make that state HOLD, while keeping the old cohort fails the file guard. A reviewed compatibility/preservation plan is required first; do not rewrite historical signed records to force acceptance.

The current Tripo Review row is also unconfirmed. Its legacy in-memory error lacks payload/session bindings; this future proof must not be retroactively fabricated for it. Its resolution must preserve evidence and prohibit replay. These are explicit remaining adoption gates, not failures of the synthetic tests.
