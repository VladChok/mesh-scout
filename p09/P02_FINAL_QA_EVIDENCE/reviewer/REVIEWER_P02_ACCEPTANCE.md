# Independent P02 acceptance · Issue #17

**PASS — source and isolated Chrome / Blender / Maya acceptance at `c918222343d44be03e2c769b8c227a753e334aea`.** Both previously reproduced cancellation races and the direct-status disclosure are closed. No open blocker on the reviewed source candidate. Full live browser → primary Maya GUI is **NOT_RUN**. The evidence establishes a real browser capture and a separate production Clean transaction consuming those exact bytes.

## Reviewed history

Baseline `06ea26b4fe78ebb3be846f390267589211e29e06`, dispatch `b6601ec028e41129d5fbf89d44597b29c80ab963`. Compared each worker’s old/new file modes and Git blob IDs against its integrated commit. The 33 UI, 29 Ripper and 47 Maya QA file sets were disjoint.

| Work | Worker commit | Integrated commit |
|---|---|---|
| Popup and UI evidence | `4405af92b3b3d0c6d40d91431f47194eeb1c100d` | `a7727e009ea730e16f9e42219706cb11158bf118` |
| Real owned WebGL captures | `14b816784c6e1531c26e73577a1aa75bf1ca123c` | `ae308cc33a5467c0d809aafffbd78b56f8e940d3` |
| Isolated native DCC receipts | `22510aaa2a5134f883faa81fbf3c234bf495eafb` | `7c28e992659be74f6fd2c5de02e453f5c88946ff` |

Coordinator diagnostic commit `3bff9d8283716170dca015d74f700eb5e8092d0d`, restored-engine commit `507c6b095f0351bed667757db623442e1836e8f0`, typed browser evidence harness `a182ac431a223342d4d51b7b5649139103ec2663`, cancellation and privacy correction `c918222343d44be03e2c769b8c227a753e334aea`. Final production diff from dispatch covers extension background, direct bridge and popup. Receiver, converter, manifest, pairing and vendored capture implementation match the baseline Git blobs.

## Gate results

| Gate | Result | Independent observations |
|---|---|---|
| Popup routing | PASS | Reproduced strict Chrome 156.0.8078.80 on the final pin, 63/63 with zero page errors, worker fetches or native calls. Real extension popup using worker-boundary doubles. Zero, one and multiple catalog files stayed on current scene. Explicit file survived reorder, disappeared file reset without sending, Basic required explicit selection. The final real acquisition run separately confirmed fresh, absent and invalid persisted values selected Ripper and saved Basic selected Basic. |
| UI dimensions | PASS with limit | Final reviewer default 370×600. Find, Send, status, Advanced and keyboard access passed. Inspected the archived 616-pixel document and screenshot. At that viewport the footer needed 16 pixels of native scrolling. The strict harness measures action visibility and scroll reachability. |
| Ripper provenance | PASS | Inspected fixture drawElements, linked shaders, bound buffers/indices, sampler and texture uploads, actual extension stream, sink chunk/hash handling and the export harness. The sink saved committed upload bytes and returned a synthetic error receipt. Four real Advanced GLBs and both decoded 4×4 PNG patterns matched the GPU data in both runs. No-context produced CAPTURE_SOURCE_UNAVAILABLE after health alone. Stopped explicit source produced SOURCE_URL_UNAVAILABLE after health plus the one failed GET. Both had zero uploads and zero fallback actions. |
| Exact native positives | PASS | Independently decoded GLB accessors and PNG IDAT, verified SHA and pixels, then rebuilt source triangles and matched against numeric Maya scene snapshots archived before subsequent cases. Checked winding, bottom-centered points, every UV, normal and per-face material link. Cube 36/36 corners, two parts 72/72. Maximum position error 0.000032584135624347255 cm, UV error 0, minimum normal dot 0.999999999999984. Recomputed closed topology and UV connectivity per mesh: 8 vertices, 12 triangles, 1 geometric component, 6 UV shells and 12 recorded hard edges. Each assigned standardSurface used the correct sRGB file. Root world matrix identity, zero pivots and bottom-centered bounds matched the native records. |
| Exact native negatives and preservation | PASS | Missing UV retained the source PNG and held for attributes. Missing texture retained UV0, had zero PNGs and held for material. Both receipts recorded rollback PASS, zero remaining owned UUIDs, zero linked images and 82 existing / 0 new nodes. Positive imports preserved all previous UUID records (60 then 67), adding only the expected 7 and 15 transform/mesh/shading nodes. Verified actual final scratch FBX, working GLBs, texture files, material/weld outputs, process log hashes and exact input copies. All four Blender invocations and mayapy exited 0. |
| Safety and cancellation | PASS | Initial candidate falsely reported a rejected cancellation as completed, allowed an older job to overwrite a later terminal result, and exposed private origins on non-Clean errors. Reproduced with production closure and deferred HTTP doubles. On final source, cancelling at upload or poll stays single-owner, requires a cancelled receiver receipt, preserves the aborted producer signal and keeps busy until both sides settle. Both independently repeated race orders produced the expected verdict and target. Tested mismatched RID, tab and frame and a valid 32 MiB stream plus one byte. The worker ignored the spoofed chunks and rejected the oversized stream before upload. Popup uses allowlisted failure text and warning counts. |
| Regression | PASS | Independent Node v24.19.0 full P09 48/48, legacy 38/38, focused UI/engine/errors/races/rollback 27/27 (subset); all 19 extension JavaScript syntax checks and git diff --check passed. Reviewed 23 archived UI screenshot hashes. The separate reviewer browser run used byte-identical staged extension files and scratch copies for the existing before/after hash guard. |

## Raw identities

| Asset | First actual handoff SHA-256 | Final actual handoff SHA-256 |
|---|---|---|
| Cube | `c3c7c24335115f08e4df8d2847ca670db0dfb8b4ed069a8f62a86ab9a8189261` | `c19183b8283ba275512dbcd43b40fcf5d23b4a3b7696ffe097052cb3625941a0` |
| Two parts | `2c9b545648f6e2ade0c6c3d79ab4572bdc611fed4d2200c7b9a88d44cd835ae7` | `b279885925d150993c05890d347ed3ec064b7607749f431deb5f4d81165a1744` |
| Missing UV | `40edf6fdd493a4c03f5b7c211cac768b14cfdd8ad68fd85c1f2e34fe4596659d` | `91dc1baa4d691e45d8cbf7e8c599afbc76edae2953d15a509283ad8b20e28aca` |
| Missing texture | `5a0156fe02691138977837158050a68199fdcf2c96cce1d82e65ab3eb141a7f1` | `0f7aae3d1667efad8c91a91b2f55835e71d741b8c05f47507c13243697bb1b15` |

Compared both GLB chunks directly. All four Advanced BIN chunks and glTF JSON after removing only the acquisition timestamp are identical. The two PNG identities, shared across runs and native material bindings, are `f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79` and `77e8be07083adb42970ccae327a11d8a3abc88737da8f79fa6f1897962a4f5a8`. Explicit Basic repeated byte for byte. Every final DCC module matched its job’s runtime SHA in the integration checkout. LF/CRLF accounts for four differing checkout byte hashes compared to the reviewer clone.

## Scope and handoff

Fresh live capture used an owned, continuously rendered top-frame WebGL1 page, checked in both cohorts. Only BaseColor fidelity was measured. FBX and full-PBR fidelity remain PARTIAL. The browser sink, strict UI doubles, isolated Blender and Maya 2026.3 mayapy each cover a distinct gate. No reviewer or worker GUI receiver lease on port 17556. Reviewer created only scratch outputs outside the detached source checkout. FRIDAY owns remote CI disposition, integration, publication and future adoption decisions.
