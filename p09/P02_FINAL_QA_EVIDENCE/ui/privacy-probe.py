"""Independent popup-only probe for the two non-Clean privacy cases on c918222."""
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sha = "c918222343d44be03e2c769b8c227a753e334aea"
assert subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() == sha
extension = Path("p09/payload/extension").resolve()
out = Path("p09/dist/c918222-ui-privacy")
out.mkdir(exist_ok=True)
fixture = "http://127.0.0.1:24681/p02-canary"
result = {"sha": sha, "checks": [], "transport": "synthetic non-Clean terminal receipts"}
with tempfile.TemporaryDirectory(prefix="p02-private-popup-") as private, sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(Path(private) / "profile"), executable_path="C:/Program Files/Google/Chrome/Application/chrome.exe",
        headless=False, ignore_default_args=["--disable-extensions"], args=["--enable-unsafe-extension-debugging"],
        env={**os.environ, "LOCALAPPDATA": str(Path(private) / "local")}, viewport={"width": 370, "height": 600},
    )
    try:
        def route_request(route):
            if route.request.url == fixture:
                route.fulfill(content_type="text/html", body="<title>Owned privacy probe</title>")
            elif route.request.url.startswith("chrome-extension://"):
                route.continue_()
            else:
                route.abort()
        ctx.route("**/*", route_request)
        cdp = ctx.browser.new_browser_cdp_session()
        ext_id = cdp.send("Extensions.loadUnpacked", {"path": str(extension)})["id"]
        worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
        worker.evaluate("""() => {
            globalThis.qaProof = {fetches: 0, native: 0, sends: 0};
            globalThis.fetch = async () => { qaProof.fetches++; throw Error('QA network fence'); };
            const blockNative = () => { qaProof.native++; throw Error('QA native fence'); };
            chrome.runtime.sendNativeMessage = chrome.runtime.connectNative = blockNative;
            DirectBridge.bootstrap = async () => ({paired: true});
            DirectBridge.start = async () => { qaProof.sends++; throw Error('QA send fence'); };
        }""")
        site = ctx.new_page()
        site.goto(fixture)
        tab_id = worker.evaluate("async url => (await chrome.tabs.query({})).find(t=>t.url===url).id", fixture)
        popup = ctx.new_page()
        popup.goto(f"chrome-extension://{ext_id}/popup.html?tab={tab_id}")
        expect(popup.locator("#direct-model option").first).to_contain_text("WebGL Ripper")
        for target in ("maya", "blender"):
            popup.locator("#send-target").select_option(target)
            text = worker.evaluate("""async target => {
                const receipt = {status:'done',meshes:1,warnings:[
                    'Missing texture: https://qa-private.invalid/sentinel/alpha',
                    'Missing material: QA_PRIVATE_PATH_SENTINEL'
                ]};
                const text = DirectBridge.formatReceipt(receipt,target,false);
                await chrome.storage.session.set({directStatus:{target,cleanRequested:false,text,receipt}});
                return text;
            }""", target)
            status = popup.locator("#direct-status")
            expect(status).to_have_text(text)
            assert "Предупреждений: 2" in text
            assert "qa-private" not in popup.locator("body").inner_text()
            assert "QA_PRIVATE_PATH_SENTINEL" not in popup.locator("body").inner_text()
            png = popup.screenshot(path=str(out / (target + "-non-clean.png")))
            result["checks"].append({"target": target, "warnings_count": 2, "private_body_canaries_visible": False,
                                     "status": status.inner_text(), "png_sha256": hashlib.sha256(png).hexdigest()})
        result["counters"] = worker.evaluate("qaProof")
        assert all(value == 0 for value in result["counters"].values())
        result["browser"] = ctx.browser.version
    finally:
        ctx.close()
(out / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(result, ensure_ascii=False))
