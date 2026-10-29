# Real Chrome + Blender QA

The delivered evidence was produced by the same test logic in an isolated Chrome profile and a real GUI Blender 5.2.3 LTS, open before each Send button click. `p05-real-chrome.cjs` and `p05-real-blender.py` are portable copies with paths adjusted for this source folder. They are test harnesses, not production companions. They install the ZIP into a temporary Blender extension repository, invoke the real Pair/Start operators, click the extension's Send button and inspect actual imported meshes and shader nodes. They never use fake-bpy for integration.

Use a disposable test Blender window, not a valuable open project: the harness hides test-scene objects to frame screenshots. It does not save a .blend. The normal production add-on never performs this test-only framing.

Prerequisites: Python 3, Node, Playwright (`npm install --no-save playwright` in a development copy), installed Chrome and Blender. The app itself needs neither Node nor external Python. Run all commands from the v0.5 folder.

1. Start `python -X utf8 demo/demo-server.py` in one terminal.
2. Run `node tests/p05-real-chrome.cjs` in another terminal. It creates a clean Chrome profile under `qa-work`, loads the extension using Chrome's CDP extension test API, writes an ephemeral pairing setup and waits for Blender. Set `MESH_SCOUT_CHROME` if Chrome is installed elsewhere.
3. After the Chrome runner requests Blender, start a dedicated GUI Blender with isolated directories:

```powershell
$env:BLENDER_USER_CONFIG = Join-Path (Get-Location) 'qa-work/config'
$env:BLENDER_USER_EXTENSIONS = Join-Path (Get-Location) 'qa-work/extensions'
& 'C:\Path\To\blender.exe' --factory-startup --disable-autoexec --python tests/p05-real-blender.py
```

4. Wait for the Chrome runner to finish. Inspect `qa-output/`: receipts, screenshots, ZIP/GLB payloads, actual Blender object/material validation, installation/lifecycle and browser-origin results. `downloads.json` excludes the later intentional legacy download and must be empty. Normal GPU receipts are marked partial because shader appearance and animation are outside reconstruction.
5. Stop Bridge in that QA window and close it without saving. Close the demo server. Do not distribute `qa-work`: it contains temporary pairing credentials and browser profiles.

Additional automated checks:

```powershell
node --test tests/*.test.cjs
python -X utf8 -m unittest discover -s tests -p 'test_*.py' -v
```

For receiver security, the Python suite uses real loopback sockets and malicious payloads without calling bpy. Baseline converter tests still use fake-bpy and are explicitly unit tests. The original v0.4 Windows failure involved backslashes normalized by ZipInfo: the new test preserves the original ZIP member name and the validator checks `orig_filename`.
