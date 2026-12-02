"""Exercise original-file intake in a fresh Chromium profile and real loopback receivers."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import secrets
import shutil
import struct
import subprocess
import tempfile

from playwright.sync_api import expect, sync_playwright


P01 = Path(__file__).resolve().parents[1]
REPO = P01.parents[1]
FILES = (
    "tripo-intake-core.js", "tripo-intake-worker.js", "tripo-intake-page.js",
    "tripo-intake.html", "tripo-intake.css", "tripo-p01-worker.js",
)


def load_receiver(source):
    spec = importlib.util.spec_from_file_location("isolated_mesh_scout_receiver", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Receiver


def configure_extension(baseline, destination):
    shutil.copytree(baseline, destination)
    for name in FILES:
        shutil.copyfile(P01 / "browser" / name, destination / name)
    subprocess.run(["git", "apply", str(P01 / "browser" / "popup.patch")],
                   cwd=destination, check=True)
    manifest = destination / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["background"]["service_worker"] = "tripo-p01-worker.js"
    manifest.write_text(json.dumps(data), encoding="utf-8")


def fixture(external=False, embedded=False):
    container = (REPO / "demo" / "sample-triangle.glb").read_bytes()
    json_size = struct.unpack_from("<I", container, 12)[0]
    document = json.loads(container[20:20 + json_size])
    binary = container[28 + json_size:] + bytes(256 * 1024)
    document["buffers"][0]["byteLength"] = len(binary)
    if external:
        document["images"] = [{"uri": "external.png"}]
    if embedded:
        image = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0l"
                 "EQVR42mP8/x8AAwMCAO+jcGQAAAAASUVORK5CYII=")
        document["images"] = [{"uri": image}]
    body = json.dumps(document).encode()
    body += b" " * (-len(body) % 4)
    return (struct.pack("<III", 0x46546C67, 2, 28 + len(body) + len(binary))
            + struct.pack("<II", len(body), 0x4E4F534A) + body
            + struct.pack("<II", len(binary), 0x004E4942) + binary)


def pick(page, data, target):
    page.locator("#model").set_input_files({
        "name": "mesh-scout-owned-triangle.glb", "mimeType": "model/gltf-binary",
        "buffer": data,
    })
    page.locator("#target").select_option(target)


def check_queued(receiver, expected_bytes):
    job_id, model, source = receiver.queue.get(timeout=12)
    assert source == "original-glb"
    assert model.read_bytes() == expected_bytes
    digest = hashlib.sha256(expected_bytes).hexdigest()
    assert receiver.jobs[job_id]["payload_sha256"] == digest
    return job_id, digest


def report_done(receiver, job_id, target, receipt_digest=None):
    # Receipt fixture at the main-thread dispatch seam. Real DCC import QA is separate.
    with receiver.lock:
        details = dict(status="done", result="PASS", meshes=1)
        if receipt_digest is not None:
            details["payload_sha256"] = receipt_digest
        if target == "maya":
            details.update(maya_mode="raw_preserve", raw_status="RAW_IMPORTED_WITH_WARNINGS",
                           raw_delivered=True, rollback={"status": "NOT_REQUIRED"})
        receiver.jobs[job_id].update(details)


def run(args, scratch):
    extension = scratch / "extension"
    configure_extension(args.baseline_extension, extension)
    blender_receiver = load_receiver(REPO / "p09" / "payload" / "addon" / "receiver.py")
    maya_receiver = load_receiver(args.maya_receiver)
    data = fixture(embedded=True)
    with sync_playwright() as playwright:
        browser = {"executable_path": str(args.chrome)} if args.chrome else {"channel": "chromium"}
        context = playwright.chromium.launch_persistent_context(
            str(scratch / "profile"), headless=True, **browser,
            args=[f"--disable-extensions-except={extension}", f"--load-extension={extension}"],
        )
        receivers = {}
        try:
            service_worker = context.service_workers[0] if context.service_workers else context.wait_for_event(
                "serviceworker", timeout=12000)
            origin = service_worker.url.rsplit("/", 1)[0]
            token = secrets.token_urlsafe(32)
            service_worker.evaluate("(token) => chrome.storage.local.set({bridgeToken:token})", token)
            for target, factory, port in (("blender", blender_receiver, 17553), ("maya", maya_receiver, 17556)):
                receivers[target] = factory(origin, token, port=port, import_root=scratch / target)
            popup = context.new_page()
            popup.goto(f"{origin}/popup.html")
            intake = popup.get_by_role("link", name="Исходный GLB · Tripo / локальный файл")
            expect(intake).to_have_attribute("href", "tripo-intake.html")
            assert not popup.evaluate("""() => new Promise(resolve => {
              const port = chrome.runtime.connect({name:'mesh-scout-tripo-original-v1'});
              port.onMessage.addListener(() => resolve(true));
              port.postMessage({type:'status'});
              setTimeout(() => { port.disconnect(); resolve(false); }, 350);
            })""")
            page = context.new_page()
            page.goto(f"{origin}/tripo-intake.html")
            expect(page.locator("#status")).to_have_text("Выбери файл и получателя.")

            pick(page, fixture(external=True), "blender")
            expect(page.locator("#status")).to_contain_text("Внешние файлы")
            expect(page.locator("#send")).to_be_disabled()
            assert not any(receiver.jobs for receiver in receivers.values())

            for target, receiver in receivers.items():
                pick(page, data, target)
                expect(page.locator("#status")).to_have_text("Файл готов к отправке.")
                assert not receiver.uploads and not receiver.jobs
                page.locator("#send").click()
                job_id, digest = check_queued(receiver, data)
                if target == "maya":
                    assert receiver.jobs[job_id].get("maya_mode") == "raw_preserve"
                report_done(receiver, job_id, target)
                expect(page.locator("#status")).to_contain_text("импорт", ignore_case=True)
                expect(page.locator("#job-id")).to_have_text(job_id)
                expect(page.locator("#source-hash")).to_have_text(digest)
                expect(page.locator("#model")).to_have_value("")

            receiver = receivers["blender"]
            pick(page, data, "blender")
            page.locator("#send").click()
            cancelled_id, _ = check_queued(receiver, data)
            page.locator("#cancel").click()
            expect(page.locator("#status")).to_have_text("Отмена подтверждена.")
            assert receiver.jobs[cancelled_id]["status"] == "cancelled"

            pick(page, data, "blender")
            page.locator("#send").click()
            held_id, digest = check_queued(receiver, data)
            report_done(receiver, held_id, "blender", "0" * 64)
            expect(page.locator("#status")).to_contain_text("не подтверждён")
            expect(page.locator("#send")).to_be_disabled()
            expect(page.locator("#check")).to_be_visible()
            with receiver.lock:
                receiver.jobs[held_id]["payload_sha256"] = digest
            page.locator("#check").click()
            expect(page.locator("#model")).to_have_value("")
            expect(page.locator("#source-hash")).to_have_text(digest)
            print("PASS: Chromium document authority, selection, embedded PNG, forbidden external resource, "
                  "multi-chunk authenticated Blender and Maya queues, SHA-256, cancellation, "
                  "mismatched receipt hold and read-only reconciliation")
        finally:
            context.close()
            for receiver in receivers.values():
                receiver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-extension", type=Path, required=True)
    parser.add_argument("--maya-receiver", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True, help="Existing writable scratch directory")
    parser.add_argument("--chrome", type=Path, help="Chromium build that supports unpacked load flags")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="p01-browser-", dir=options.scratch) as temp:
        run(options, Path(temp))
