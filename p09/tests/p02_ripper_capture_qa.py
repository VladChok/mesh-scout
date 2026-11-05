"""Headed, disposable Chrome. Source capture is real; the upload destination is an in-memory QA sink.

Start demo/p02-owned-server.py with private --ready and --stop paths. Run this
script with --site-port PORT --chrome PATH --out NEW_DIR. The fixture server
stays up for a downstream DCC consumer. Requires Python 3.9+ and Playwright.
"""
import argparse
import http.client
import base64
import hashlib
import json
from pathlib import Path
import runpy
import secrets
import shutil
import struct
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "p09/payload/extension"
DEMO = REPO / "demo"
SCENE = DEMO / "p02-owned-scene.html"
GLB_ID = "phnlbpccdjaoiekeaideeabkmfjpmlmi"
FENCE = r"""
// Disposable QA copy only. Strictly allow the direct test file or the in-memory capture sink.
const qa = {events: [], blobs: new Map(), blocked: []};
const realFetch = globalThis.fetch.bind(globalThis);
globalThis.fetch = async (input, opts = {}) => {
  const u = new URL(input), method = opts.method || 'GET';
  const reply = data => new Response(JSON.stringify(data), {headers: {'Content-Type':'application/json'}});
  if (u.href === QA_DIRECT && method === 'GET') {
    const event = {source: u.pathname, method};
    qa.events.push(event);
    try {const r=await realFetch(input, opts); event.status=r.status; return r;}
    catch(e) {event.error=e.name; throw e;}
  }
  if (u.origin !== QA_SINK || !u.pathname.startsWith('/qa-only/v1/')) {
    qa.blocked.push('disallowed fetch'); throw Error('QA blocked unexpected URL');
  }
  const [route, id] = u.pathname.slice('/qa-only/v1/'.length).split('/');
  qa.events.push({route, method});
  if (route==='health' && method==='POST') return reply({ok:true});
  if (!/^[a-f0-9-]{36}$/.test(id)) throw Error('QA sink invalid job ID');
  if (route==='uploads' && method==='POST' && !qa.blobs.has(id)) {
    qa.blobs.set(id,{metadata:JSON.parse(opts.body), parts:[], size:0}); return reply({ok:true});
  }
  const job=qa.blobs.get(id);
  if (!job) throw Error('QA sink unknown job');
  if (route==='uploads' && method==='PUT' && !job.sha) {
    if (Number(opts.headers['X-Offset'])!==job.size || job.size+opts.body.length>1024*1024)
      throw Error('QA sink offset or size');
    job.parts.push(new Uint8Array(opts.body)); job.size+=opts.body.length; return reply({ok:true});
  }
  if (route==='commit' && method==='POST' && !job.sha) {
    const buf=await new Blob(job.parts).arrayBuffer();
    const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',buf)),b=>b.toString(16).padStart(2,'0')).join('');
    if (sha!==JSON.parse(opts.body).sha256) throw Error('QA sink commit hash mismatch');
    job.sha=sha; return reply({ok:true});
  }
  if (route==='jobs' && method==='POST' && job.sha)
    return reply({status:'error', error:'QA_ARTIFACT_ONLY_NO_DCC'});
  throw Error('QA sink unexpected request');
};
"""
MONITOR = """
window.p02Events=[];
for(const name of ['meshscout:ripper-direct','meshscout:gpu-request','meshscout:direct-blob','meshscout:direct-data']) {
  window.addEventListener(name,e=>p02Events.push({name,...(e.detail?.error?{error:e.detail.error}:{})}));
}
document.addEventListener('webglripper:ext',e=>{
  const s=JSON.parse(e.detail);
  if(s.type==='state') p02Events.push({name:'ripper-state',state:s.state,text:s.text,
    meshes:s.result?.meshes,textures:s.result?.textures,draws:s.result?.draws});
});
"""
PNG_DECODE = """async b64=>{
  const bytes=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));
  const bmp=await createImageBitmap(new Blob([bytes],{type:'image/png'}),{colorSpaceConversion:'none'});
  const canvas=document.createElement('canvas');canvas.width=bmp.width;canvas.height=bmp.height;
  const ctx=canvas.getContext('2d');ctx.drawImage(bmp,0,0);
  const rgba=Array.from(ctx.getImageData(0,0,canvas.width,canvas.height).data);
  bmp.close();return {width:canvas.width,height:canvas.height,rgba};
}"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, obj):
    with path.open("x", encoding="utf-8") as dest:
        json.dump(obj, dest, indent=2, ensure_ascii=False)
        dest.write("\n")


def write_bytes(path, data):
    with path.open("xb") as dest:
        dest.write(data)


def read_glb(raw):
    magic, version, length, jslen, jstype = struct.unpack_from("<4sIIII", raw)
    assert (magic, version, length, jstype) == (b"glTF", 2, len(raw), 0x4e4f534a)
    doc = json.loads(raw[20:20 + jslen])
    size, kind = struct.unpack_from("<II", raw, 20 + jslen)
    binary = raw[28 + jslen:]
    assert size == len(binary) and kind == 0x004e4942
    return doc, binary


def accessor(doc, binary, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
    component = {5123: "H", 5125: "I", 5126: "f"}[a["componentType"]]
    row = struct.Struct("<" + component * width)
    offset = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return [row.unpack_from(binary, offset + i * v.get("byteStride", row.size))
            for i in range(a["count"])]


def check_capture(out, name, raw, site, fixture, advanced):
    doc, binary = read_glb(raw)
    report = {"glb": name + ".glb", "sha256": sha(raw), "bytes": len(raw), "asset": doc["asset"],
              "meshes": [], "images": [], "advanced_corner_checks": advanced}
    if advanced:
        assert doc["asset"]["extras"]["source"] == site.url
        assert len(doc["meshes"]) == len(fixture["parts"])
    for idx, image in enumerate(doc.get("images", [])):
        assert image["mimeType"] == "image/png"
        v = doc["bufferViews"][image["bufferView"]]
        start = v.get("byteOffset", 0)
        png = binary[start:start + v["byteLength"]]
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        leaf = f"{name}-image-{idx}.png"
        write_bytes(out / leaf, png)
        pixels = site.evaluate(PNG_DECODE, base64.b64encode(png).decode())
        report["images"].append({"file": leaf, "sha256": sha(png), "bytes": len(png), **pixels})
    for idx, mesh in enumerate(doc["meshes"]):
        prim, = mesh["primitives"]
        attrs = {k: accessor(doc, binary, i) for k, i in prim["attributes"].items()
                 if k in {"POSITION", "NORMAL", "TEXCOORD_0"}}
        indices = [r[0] for r in accessor(doc, binary, prim["indices"])]
        entry = {"attributes": {k: len(v) for k, v in attrs.items()}, "indices": len(indices),
                 "material": prim["material"], "bounds": [list(map(min, zip(*attrs["POSITION"]))),
                                                          list(map(max, zip(*attrs["POSITION"])))]}
        pbr = doc["materials"][prim["material"]]["pbrMetallicRoughness"]
        tex = pbr.get("baseColorTexture")
        image_index = doc["textures"][tex["index"]]["source"] if tex else None
        entry["baseColor_image"] = image_index
        if advanced:
            # Match authored part by its distinct X extent, independently of mesh/material order.
            part = next(p for p in fixture["parts"]
                        if min(p["attributes"]["position"][::3]) == entry["bounds"][0][0])
            assert all(b["enabled"] and b["bufferMatches"] and b["type"] == 5126
                       for b in part["bindings"])
            assert part["indexBound"] and part["draws"] >= 3
            errors = {}
            for key, values in (("POSITION", "position"), ("NORMAL", "normal"), ("TEXCOORD_0", "uv")):
                assert (key in attrs) == (values in part["attributes"])
                if key not in attrs:
                    continue
                width = len(attrs[key][0])
                source = part["attributes"][values]
                assert len(indices) == len(part["indices"]) == 36
                diffs = []
                for actual, original in zip(indices, part["indices"]):
                    expected = list(source[original * width:(original + 1) * width])
                    if key == "TEXCOORD_0":
                        expected[1] = 1 - expected[1]
                    diffs.extend(abs(a-b) for a,b in zip(attrs[key][actual], expected))
                errors[key] = max(diffs)
                assert errors[key] <= 1e-6, (name, key, errors[key])
            entry["max_error_across_36_indexed_corners"] = errors
            entry["unique_positions"] = len(set(attrs["POSITION"]))
            assert entry["unique_positions"] == 8
            if part["textureBound"]:
                assert part["textureUnit"] == 0 and image_index is not None
                pix = report["images"][image_index]
                assert (pix["width"], pix["height"]) == (4,4)
                rgba = part["rgba"]
                assert pix["rgba"] == sum([rgba[y*16:(y+1)*16] for y in reversed(range(4))], [])
                entry["baseColor_all_pixels_match_authored_flipped_rows"] = True
            else:
                assert image_index is None and not report["images"]
        report["meshes"].append(entry)
    if name == "two-parts":
        assert len(report["images"]) == len({im["sha256"] for im in report["images"]}) == 2
    return report


def prepare_copy(path, origin, direct):
    shutil.copytree(EXT, path)
    m = json.loads((path / "manifest.json").read_text("utf-8"))
    m["permissions"].remove("nativeMessaging")
    m["host_permissions"] = ["http://127.0.0.1/*"]
    (path / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    bridge = path / "direct-bridge.js"
    text = bridge.read_text("utf-8")
    for port in [17556, 17553]:
        old = f"http://127.0.0.1:{port}/v1"
        assert text.count(old) == 1
        text = text.replace(old, origin + "/qa-only/v1")
    bridge.write_text(text, encoding="utf-8")
    bg = path / "background.js"
    cfg = f"const QA_DIRECT={json.dumps(direct)}, QA_SINK={json.dumps(origin)};\n"
    bg.write_text(cfg + FENCE + bg.read_text("utf-8"), encoding="utf-8")


def wait_for(test, page, seconds=25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = test()
        if value:
            return value
        page.wait_for_timeout(130)
    raise AssertionError("Timed out waiting for " + str(test))


def run(args, control_server, scratch):
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    origin = f"http://127.0.0.1:{args.site_port}"
    control = f"http://127.0.0.1:{control_server.server_port}"
    direct = control + "/sample-triangle.glb"
    connection = http.client.HTTPConnection("127.0.0.1", args.site_port, timeout=4)
    try:
        connection.request("GET", "/cube.html")
        response = connection.getresponse()
        assert response.status == 200
        served = response.read(128 * 1024)
        assert served.replace(b"\r\n", b"\n") == SCENE.read_bytes().replace(b"\r\n", b"\n")
    finally:
        connection.close()
    copied = scratch / "unpacked"
    prepare_copy(copied, origin, direct)
    typed_diagnostics = "FAILURE_TEXT" in (EXT / "direct-bridge.js").read_text("utf-8")
    report = {"transport": "in-memory QA artifact sink, no DCC receipt", "headless": False,
              "fixture_sha256": sha(served), "cases": {}, "source_files_sha256": {},
              "typed_diagnostics": typed_diagnostics,
              "unmodified_capture_scripts": {}, "qa_copy_modified_files": {}}
    for file in EXT.rglob("*"):
        if file.is_file():
            rel = file.relative_to(EXT)
            a, b = sha(file.read_bytes()), sha((copied / rel).read_bytes())
            report["source_files_sha256"][rel.as_posix()] = a
            if a != b:
                report["qa_copy_modified_files"][str(rel)] = {"source":a, "qa":b}
            elif file.name in {"webglripper.js","ripper-bridge.js","direct-page-bridge.js","gpu-hook.js","direct-popup.js"}:
                report["unmodified_capture_scripts"][rel.as_posix()] = a
    assert set(report["qa_copy_modified_files"]) == {"manifest.json","background.js","direct-bridge.js"}
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(scratch / "profile"), executable_path=args.chrome,
            headless=False, ignore_default_args=["--disable-extensions"],
            args=["--enable-unsafe-extension-debugging","--disable-background-timer-throttling",
                  "--disable-renderer-backgrounding","--disable-backgrounding-occluded-windows",
                  "--disable-background-networking","--disable-sync","--no-first-run"],
            viewport={"width": 1000, "height": 690})
        try:
            assert ctx.browser.new_browser_cdp_session().send("Extensions.loadUnpacked", {"path":str(copied)})["id"] == GLB_ID
            sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
            assert sw.url.startswith("chrome-extension://" + GLB_ID + "/")
            assert sw.evaluate("typeof chrome.runtime.sendNativeMessage === 'undefined'")
            sw.evaluate("(token)=>chrome.storage.local.set({bridgeToken:token})", secrets.token_urlsafe(32))
            report["chrome_version"] = ctx.browser.version
            report["restored_engine_probe"] = sw.evaluate("""() => ({fresh:blankState(1).engine,
                missing:normalizeState({},1).engine,invalid:normalizeState({engine:'other'},1).engine,
                explicit:normalizeState({engine:'basic'},1).engine})""")
            assert report["restored_engine_probe"] == {
                "fresh":"ripper", "missing":"ripper", "invalid":"ripper", "explicit":"basic"}
            site = ctx.new_page()
            site.add_init_script(MONITOR)
            site.goto(origin + "/cube.html")
            popup = ctx.new_page()
            popup.set_viewport_size({"width":370, "height":680})
            tab = sw.evaluate("async u=>(await chrome.tabs.query({})).find(t=>t.url===u).id", site.url)
            popup.goto(f"chrome-extension://{GLB_ID}/popup.html?tab={tab}")
            wait_for(lambda:popup.evaluate("document.querySelector('#direct-model').options[0]?.text.includes('Ripper')"), popup)
            popup.locator("#clean-maya").check()
            def state():
                return sw.evaluate("id=>stateCache.get(id)", tab)
            def mark_send():
                assert not sw.evaluate("DirectBridge.busy()")
                sw.evaluate("qa.events=[]")
                site.evaluate("window.p02Events=[]")
                popup.locator("#direct-send").click()
                site.bring_to_front()
                wait_for(lambda: sw.evaluate("qa.events.some(e=>e.route==='health')"), site)
            def terminal():
                wait_for(lambda: not sw.evaluate("DirectBridge.busy()"), site, 130)
                return sw.evaluate("async()=>(await chrome.storage.session.get('directStatus')).directStatus")
            def evidence(status):
                code = status.get("code")
                stage = status.get("stage")
                # Only copy known, public protocol values into the shared evidence.
                assert code in {None, "CAPTURE_SOURCE_UNAVAILABLE", "SOURCE_URL_UNAVAILABLE",
                                "CAPTURE_TIMEOUT", "CAPTURE_TRANSFER_INVALID", "SOURCE_DATA_INVALID",
                                "OPERATION_CANCELLED", "RECEIVER_UNAVAILABLE", "TRANSFER_RESULT_UNCONFIRMED"}
                assert stage in {None, "receiver_health", "source_acquisition", "upload_and_import"}
                return {"code":code, "stage":stage, "routes": sw.evaluate("qa.events"),
                        "page_events":site.evaluate("p02Events"),
                        "state_engine":state()["engine"], "popup_text":popup.locator("#direct-status").inner_text()}
            def gpu_case(name, advanced=True):
                site.bring_to_front()
                wait_for(lambda:site.evaluate("window.ownedDraw?.().parts[0].draws>=3"), site)
                before = site.evaluate("ownedDraw()")
                scene_time = site.evaluate("performance.timeOrigin")
                assert state()["engine"] == ("ripper" if advanced else "basic")
                assert popup.locator("#direct-model").input_value() == ""
                count = sw.evaluate("qa.blobs.size")
                site.screenshot(path=str(out / f"{name}-scene.png"))
                mark_send()
                status = terminal()
                assert sw.evaluate("qa.blobs.size") == count + 1, (name, status, site.evaluate("p02Events"))
                result = sw.evaluate("""async()=>{
                  const j=Array.from(qa.blobs.values()).at(-1); const f=new FileReader();
                  const data=await new Promise(done=>{f.onload=()=>done(f.result.split(',')[1]);f.readAsDataURL(new Blob(j.parts))});
                  return {sha:j.sha, metadata:j.metadata, data};
                }""")
                raw = base64.b64decode(result["data"], validate=True)
                assert sha(raw) == result["sha"]
                write_bytes(out / (name + ".glb"), raw)
                examined = check_capture(out, name, raw, site, before, advanced)
                popup.wait_for_timeout(850)
                result = {**evidence(status), "gpu": before, "capture": examined, "upload_metadata": result["metadata"],
                          "after_draw_counts":site.evaluate("ownedDraw().parts.map(p=>p.draws)"),
                          "generator_run":"real browser draw / early hook / extension capture, no offline writer"}
                assert scene_time == site.evaluate("performance.timeOrigin")
                assert all(after > prior["draws"] for after, prior in zip(result["after_draw_counts"], before["parts"]))
                assert [e["route"] for e in result["routes"]] == ["health", "uploads", "uploads", "commit", "jobs"]
                triggers = [v["name"] for v in result["page_events"] if v["name"] in
                            ["meshscout:ripper-direct","meshscout:gpu-request","meshscout:direct-blob"]]
                assert triggers == ["meshscout:ripper-direct" if advanced else "meshscout:gpu-request"]
                assert status["receipt"] == {"status":"error", "error":"QA_ARTIFACT_ONLY_NO_DCC"}
                assert status["error"] and result["upload_metadata"]["clean_maya"]
                write_json(out / (name+".json"), result)
                report["cases"][name] = {"result": "PASS", "evidence":name+".json", "sha256":sha(raw)}
                print(name, sha(raw), [im["sha256"] for im in examined["images"]], flush=True)
            old_doc = site.evaluate("performance.timeOrigin")
            popup.locator("#start").click()
            wait_for(lambda:site.evaluate("performance.timeOrigin")!=old_doc, site)
            report["registered_early_scripts"] = sw.evaluate("chrome.scripting.getRegisteredContentScripts()")
            scripts = report["registered_early_scripts"]
            assert all(s["runAt"] == "document_start" for s in scripts)
            assert any(s["world"] == "MAIN" and "vendor/webglripper/webglripper.js" in s["js"] for s in scripts)
            assert any(s["world"] == "ISOLATED" and "ripper-bridge.js" in s["js"] for s in scripts)
            popup.wait_for_timeout(850)
            popup.screenshot(path=str(out / "cube-armed-popup.png"))
            for name in ("cube","two-parts","missing-uv","missing-texture"):
                if name != "cube":
                    site.goto(origin + "/" + name + ".html")
                gpu_case(name)
            site.goto(origin + "/no-context.html")
            popup.evaluate("id=>chrome.runtime.sendMessage({type:'SCAN_DOM',tabId:id})", tab)
            wait_for(lambda:popup.evaluate("document.querySelector('#direct-model').options.length===2"), popup)
            assert popup.locator("#direct-model").input_value() == ""
            assert site.locator("canvas").count() == 0
            n = sw.evaluate("qa.blobs.size")
            mark_send()
            status = terminal()
            popup.wait_for_timeout(900)
            empty = evidence(status)
            assert [e.get("route") for e in empty["routes"]] == ["health"] and sw.evaluate("qa.blobs.size") == n
            if typed_diagnostics:
                assert (empty["code"], empty["stage"]) == ("CAPTURE_SOURCE_UNAVAILABLE", "source_acquisition")
            assert empty["state_engine"] == "ripper" and status["error"]
            assert any("No WebGL" in e.get("error","") for e in empty["page_events"]), empty
            assert all(e["name"] not in ("meshscout:gpu-request","meshscout:direct-blob") for e in empty["page_events"])
            popup.screenshot(path=str(out / "no-context-popup.png"))
            report["cases"]["no-context"] = empty
            site.goto(control + "/direct.html")
            popup.evaluate("id=>chrome.runtime.sendMessage({type:'SCAN_DOM',tabId:id})", tab)
            popup.locator("#direct-model").select_option(direct)
            popup.screenshot(path=str(out / "explicit-direct-popup.png"))
            mark_send()
            status = terminal()
            assert sw.evaluate("qa.blobs.size") == n+1
            expected = sha((DEMO / "sample-triangle.glb").read_bytes())
            assert sw.evaluate("Array.from(qa.blobs.values()).at(-1).sha") == expected
            assert status["error"] and status["receipt"]["error"] == "QA_ARTIFACT_ONLY_NO_DCC"
            popup.wait_for_timeout(900)
            report["cases"]["explicit-live-direct"] = {**evidence(status), "sha256":expected, "selected":direct}
            control_server.shutdown()
            control_server.server_close()
            popup.wait_for_timeout(900)
            assert popup.locator("#direct-model").input_value() == direct
            mark_send()
            status = terminal()
            popup.wait_for_timeout(900)
            stale = evidence(status)
            assert sw.evaluate("qa.blobs.size") == n + 1 and status["error"] and not stale["page_events"]
            assert stale["routes"] == [{"route":"health","method":"POST"},
                                      {"source":"/sample-triangle.glb","method":"GET","error":"TypeError"}], stale
            if typed_diagnostics:
                assert (stale["code"], stale["stage"]) == ("SOURCE_URL_UNAVAILABLE", "source_acquisition")
            assert stale["state_engine"] == "ripper" and popup.locator("#direct-model").input_value() == direct
            report["cases"]["stopped-direct"] = {**stale, "diagnosis":"SOURCE_URL_UNAVAILABLE", "selected":direct}
            popup.screenshot(path=str(out / "stopped-direct-popup.png"))
            site.goto(origin + "/cube.html")
            popup.locator("#advanced-settings").evaluate("(e)=>e.open=true")
            popup.locator("#gpu-engine").evaluate("e=>e.closest('details').open=true")
            popup.locator("#gpu-engine").select_option("basic")
            wait_for(lambda:site.evaluate("!!window.__meshScoutGpuInstalled"), site)
            wait_for(lambda:popup.evaluate("document.querySelector('#direct-model').options[0].text.includes('Basic')"), popup)
            gpu_case("explicit-basic", advanced=False)
            report["blocked_unexpected_worker_fetches"] = sw.evaluate("qa.blocked")
            assert not report["blocked_unexpected_worker_fetches"]
        finally:
            ctx.close()
            write_json(out / "run.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--site-port", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    params = parser.parse_args()
    assert 1024 <= params.site_port <= 65535 and params.site_port not in {17553,17556}
    local = REPO / "qa-work"
    local.mkdir(exist_ok=True)
    factory = runpy.run_path(str(DEMO / "p02-owned-server.py"))["server"]
    with factory() as second, tempfile.TemporaryDirectory(dir=local) as temp:
        threading.Thread(target=second.serve_forever, daemon=True).start()
        try:
            run(params, second, Path(temp))
        finally:
            second.shutdown()
