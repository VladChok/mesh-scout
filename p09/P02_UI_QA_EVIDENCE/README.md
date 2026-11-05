# P02 popup source selection

**RIPPER_FIRST_SOURCE_UI_QA_PASS** on Windows, using Chrome 156.0.8078.80 and Node v24.19.0. The extension loaded from source commit `06ea26b4fe78ebb3be846f390267589211e29e06`. The runtime SHA-256 of `direct-popup.js` was `bc4bb1855a2af2c886bc964ccfa359e97fb56400fe409a55decf8f89045995f0` (Windows checkout bytes).

| Check | Evidence |
|---|---|
| Actual native toolbar popup detected the repository's owned triangle from HTML. The empty-valued Advanced scene stayed selected. Find reloaded the tab and the Network panel recorded the GLB. | [Native popup](21-native-owned-glb.png), [options and selected values](native-dom.json), [Find and Network](native-discovery.json), [Network screenshot](22-native-owned-network.png) |
| With zero, one and multiple catalog entries, the current Ripper scene stayed selected. An explicit URL survived a catalog reorder. Removing it visibly restored the scene with zero extra Send commands. | [Zero](01-empty.png), [one](02-detected-clean-off.png), [multiple](17-multiple-default.png), [explicit URL](18-explicit-file.png), [removed URL](19-vanished-choice.png) |
| Switching explicitly to Basic changed the source label and sent the current scene to the Basic test double. The next explicit switch to Ripper restored the Advanced route. | [Basic selection](20-basic-source.png), [Basic tools](06-basic.png), [worker-boundary records](chrome-results.json) |
| An immediate double-click generated one command. While a job was active, the source, target, Clean options and Send were locked. When the chosen URL vanished during a later click, the real worker rejected it and the previous terminal receipt could not overwrite the error. | [Busy fixture](08-sending.png), [worker rejection](15-rejected-send-fixture.png), [Node output](node-output.txt) |
| Clean started unchecked, persisted across a popup reopen, disappeared for Blender and returned with its prior value for Maya. | [Clean enabled](03-clean-on.png), [Blender](04-blender.png) |
| The real popup rendered synthetic success, Clean HOLD and rollback HOLD receipts. | [Success fixture](09-success-fixture.png), [Clean HOLD fixture](10-clean-hold-fixture.png), [rollback HOLD fixture](11-rollback-hold-fixture.png) |

The strict Chrome run returned `{"checks": 63, "failed": [], "errors": []}`. The worker recorded zero fetch and native-host invocations. The final default document height was 600 pixels. [Run results](chrome-results.json), [screenshot hashes](PNG-SHA256.txt).

The selection and routing run used synthetic catalog entries seeded into disposable extension storage. Real popup scripts and the real background message handler ran. Before opening the popup, the harness fenced browser routing, worker fetch and native messaging, and replaced the DCC delivery entry points with test doubles. In the boundary trace, `source: GLB` means the selected file was passed to the bridge. `engine` records the current tab setting. The saved Clean preference can be true with Blender selected. The production bridge gates its application on the Maya target.

The separate native-toolbar run served the actual 628-byte `demo/sample-triangle.glb` over an owned loopback HTTP server. Its SHA-256 was `000bf5c784ce42754cd849fcf0a3f5d00220dda1842ea5633f601c5648ace86e`, with POSITION as the only primitive attribute and zero images and materials. That native run exercised discovery and Find. GPU capture, direct-file download/packaging and Maya delivery belong to separate gates.

### Viewport evidence

Screenshots are unmodified 370-pixel-wide Chrome renders. The native toolbar and standard viewport are 600 pixels high. Images 13 and 14 use the 420-pixel height. The initial layout probe encountered a 616-pixel document with Chrome's vertical scrollbar. The bottom of the footer required 16 pixels of scrolling. The final harness measures the document height, verifies that Find, Send, status and the Advanced summary all fit, then checks that native scrolling exposes the complete footer. The 616-pixel probe stopped at the older whole-document-height assertion. [Probe result](layout-616px-audit.json), [corresponding viewport](layout-616px-scroll.png).

### Reproduction

Use Windows Chrome with Playwright available to Python. Pass two fresh private output directories. The native harness writes a disposable profile under its output directory. The committed evidence includes only selected test outputs and screenshots.

```powershell
python p09/tests/p01_popup_chrome_qa.py --out p09/dist/p02-ui
python p09/tests/p01_native_popup_qa.py --out p09/dist/p02-native
$p09Cases = (Get-ChildItem p09/tests -Filter '*.cjs').FullName
node --test @p09Cases
$legacyCases = (Get-ChildItem tests -Filter '*.test.cjs').FullName
node --test @legacyCases
```

All 35 P09 and 38 legacy Node tests passed. The focused UI subset passed 13 of 13. All 19 extension JavaScript files passed `node --check`. [Exact test output](node-output.txt).
