# P03 existing Preview + isolated transport source QA

Status: PASS for this worker's source/GPU scope; PARTIAL for the complete product until integration/trusted-confirmation/Maya QA. No installation or primary application was touched.

## Implementation

The existing upstream WebGL Ripper Preview is reused. In P03 review mode All / None / Invert, mesh names, selected triangle counts and BaseColor availability remain visible. The Maya action prepares an uncompressed GLB from that selection and explicitly requires the next confirmation in the trusted extension window. Download GLB and Cancel are independent. No extra viewer, downloader stage, offline writer or FORGE implementation was added.

Routing is attached to CaptureSession, not a mutable global request ID. An overlapping capture/pick/review is rejected before settings or routing change. This closes the P02 direct request-ID overwrite hazard. Review uses the original captured placement, disables camera export and centering, and preserves normal preview/direct/download behavior. The exported GLB has one meshes entry/one primitive per selected captured mesh; GPU cases verify this against selection metadata.

The new ISOLATED adapter first obtains P03_REVIEW_BIND using Chrome's real sender.documentId. Only then does MAIN receive a separate wire UUID. The private session ID never enters MAIN. MAIN bytes/metadata are untrusted; the adapter enforces chunk sequence, base64, 256 KiB chunks, 32 MiB total, bounded known metadata (7000 serialized characters; names 80), SW acceptance before read ACK, absolute 20 minute review lifetime and two minute transfer lifetime. A minimal document/session identity survives stage completion for P03_REVIEW_PROBE; no bytes remain in the adapter. Navigation, expiry and explicit cancel remove it. This adapter cannot authorize a DCC import.

## Real isolated Chrome QA

See [chrome-review.json](evidence/p03-viewer/chrome-review.json). Chrome 156 was headed and used a new disposable profile, a minimal source extension and an artifact-only SW sink. It had no Native Messaging permission, Bridge/DCC endpoint or SW fetch access. Engine, viewer, ripper bridge and isolated adapter ran as real extension content scripts; an explicit test-only shadow-root reference enabled Playwright to locate visible buttons, which were activated by genuine mouse input. The page was the existing authored P02 GPU fixture, not an offline GLB generator.

| Case | Result | Evidence |
|---|---|---|
| Cube, one selected mesh | PASS | One uncompressed GLB, 12 triangles, one PNG, zero downloads |
| Two meshes, select only index 1 | PASS | One GLB mesh/primitive, 12 triangles, only that part's texture, zero downloads |
| None / Invert / Cancel | PASS | Both output actions disabled for empty selection, Invert restores it, Cancel yields zero chunks |
| Download GLB only | PASS | One actual browser download, zero staged chunks |
| Source corner oracle | PASS | POSITION/NORMAL/UV match all 36 authored indexed corners, unique geometric positions 8 |
| PNG pixel oracle | PASS | All authored RGBA pixels match the exported 4x4 PNG with expected flipped rows; SHA recorded |
| Document session probe | PASS | Same bound session remains probeable after stage; cancellation clears it |

A real QA failure exposed a download cancellation race: notifying the staging adapter before detaching the capture route caused its cleanup to cancel a normal download. The route now detaches first. Final browser cases passed with that fix.

![One selected part in existing Ripper Preview](evidence/p03-viewer/two-parts-preview.png)

## Regression checks

- New focused Node protocol tests: 7/7 PASS.
- Existing P02 Node cancel/failure/restore tests: 13/13 PASS.
- Existing P02 headed Chrome artifact-sink harness: PASS, including Advanced cube/two parts/missing UV/missing texture/no context, explicit file paths and explicit Basic. Evidence: [p02-regression.json](evidence/p03-viewer/p02-regression.json). These are transport/capture results, not DCC receipts.
- Syntax checks and git diff whitespace checks: PASS.

The complete trusted review/IDB/SW confirmation and isolated Blender/Maya results belong to integration QA. This worker does not claim installed UI, primary Chrome or Maya PASS. Upstream attribution and MIT files remain intact; the adapter diff is limited to viewer choices, capture-bound routing and the new staged transport.
