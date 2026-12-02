"""Capture an owned WebGL2 fixture through the real Chrome Advanced Review route."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct

from playwright.sync_api import sync_playwright


RID = "4a1d43df-60dd-451b-a2d5-b5ea8f989f0d"
URL = "http://mesh-scout.test/owned-p01-fixture"
PREVIEW_HOOK = """window.__WEBGLRIPPER_TEST__ = {
  onPreview: data => ({
    selected: data.meshes.map((_, i) => i), action: 'maya', format: 'glb', compact: false
  })
};"""
FIXTURE = r"""
const gl = document.querySelector('canvas').getContext('webgl2');
if (!gl) throw Error('WebGL2 unavailable');
const program = gl.createProgram();
const shaders = [
  [gl.VERTEX_SHADER, '#version 300 es\n' +
    'in vec3 position; in vec3 normal; in vec2 uv; uniform mat4 modelMatrix; ' +
    'out vec3 norm; out vec2 coords; ' +
    'void main(){gl_Position=modelMatrix*vec4(position,1);norm=normal;coords=uv;}'],
  [gl.FRAGMENT_SHADER, '#version 300 es\n' +
    'precision highp float; in vec3 norm; in vec2 coords; ' +
    'uniform sampler2D baseColorTexture; out vec4 pixel; ' +
    'void main(){pixel=texture(baseColorTexture,coords)*max(norm.z,0.1);}']
];
for (const [type, code] of shaders) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, code);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
  gl.attachShader(program, shader);
}
gl.linkProgram(program);
if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
gl.useProgram(program);
const model = gl.getUniformLocation(program, 'modelMatrix');
const identity = new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
const reflection = new Float32Array([-1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
const xy = [
  [-.85,-.1],[-.55,-.1],[-.85,.2],[-.55,.2], [-.4,-.1],[-.1,-.1],[-.4,.2],[-.1,.2],
  [-.82,.43],[-.52,.43],[-.82,.73],
  [.12,-.1],[.42,-.1],[.42,.2],[.12,.2]
];
gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(xy.flatMap(([x,y],i) => [x,y,0,0,0,1,i % 2,(i >> 1) % 2])), gl.STATIC_DRAW);
for (const [name, size, offset] of [['position',3,0],['normal',3,12],['uv',2,24]]) {
  const attr = gl.getAttribLocation(program, name);
  gl.enableVertexAttribArray(attr);
  gl.vertexAttribPointer(attr, size, gl.FLOAT, false, 32, offset);
}
const makeIndices = (indices) => {
  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,buffer);
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices),gl.STATIC_DRAW);
  return buffer;
};
const strip = makeIndices([99,0,1,2,3,0xffff,4,5,6,7,99]);
const truncated = makeIndices([8,9,10]);
gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,2,2,0,gl.RGBA,gl.UNSIGNED_BYTE,
  new Uint8Array([255,0,0,255, 0,255,0,255, 0,0,255,255, 255,255,255,255]));
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
gl.enable(gl.CULL_FACE);
gl.clearColor(.12,.15,.19,1);

function draw() {
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.uniformMatrix4fv(model,false,identity);
  gl.frontFace(gl.CCW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,strip);
  gl.drawElements(gl.TRIANGLE_STRIP,9,gl.UNSIGNED_SHORT,2);
  gl.drawArrays(gl.TRIANGLE_FAN,11,4);
  gl.frontFace(gl.CW);
  gl.uniformMatrix4fv(model,false,reflection);
  gl.drawArrays(gl.TRIANGLES,8,3);
  window.validError = gl.getError();

  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,truncated);
  gl.drawElements(gl.TRIANGLES,6,gl.UNSIGNED_SHORT,0);
  window.truncatedError = gl.getError();
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);
"""
REQUEST = """rid => new Promise((resolve, reject) => {
  window.addEventListener('meshscout:review-error', e => reject(Error(e.detail.code)), {once:true});
  window.addEventListener('meshscout:review-data', e => {
    if (e.detail.rid !== rid || !e.detail.last) reject(Error('unexpected review chunk'));
    else resolve(e.detail);
  }, {once:true});
  document.dispatchEvent(new CustomEvent('webglripper:page', {detail:JSON.stringify({
    type:'review', reviewRid:rid, settings: {
      skip_overlays:false, skip_duplicates:false, weld_vertices:false,
      compute_normals:false, bake_poses:false, should_download_zip:false
    }
  })}));
})"""


def capture(browser, engine, folder, label):
    page = browser.new_page(viewport={"width": 600, "height": 220})
    page.route("**/*", lambda route: (
        route.fulfill(content_type="text/html", body='<canvas width="580" height="200"></canvas>')
        if route.request.url == URL else route.abort()
    ))
    page.add_init_script(PREVIEW_HOOK)
    page.add_init_script(path=engine)
    page.goto(URL)
    page.evaluate(FIXTURE)
    page.wait_for_function("window.truncatedError !== undefined")
    assert page.evaluate("window.validError") == 0
    assert page.evaluate("window.truncatedError") == 0x502
    payload = page.evaluate(REQUEST, RID)
    data = base64.b64decode(payload["data"], validate=True)
    (folder / f"{label}.glb").write_bytes(data)
    page.screenshot(path=folder / f"{label}.png")
    page.close()

    magic, version, length, jslen, chunk = struct.unpack_from("<4sIIII", data)
    assert (magic, version, length, chunk) == (b"glTF", 2, len(data), 0x4E4F534A)
    doc = json.loads(data[20:20 + jslen])
    binary = data[28 + jslen:]

    def view(index):
        layout = doc["bufferViews"][index]
        start = layout["byteOffset"]
        return binary[start:start + layout["byteLength"]]

    def accessor(index):
        item = doc["accessors"][index]
        component = {5123: "H", 5126: "f"}[item["componentType"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[item["type"]]
        return list(struct.unpack("<" + component * width * item["count"], view(item["bufferView"])))

    parts = []
    for mesh in doc["meshes"]:
        primitive, = mesh["primitives"]
        assert primitive["mode"] == 4 and "material" in primitive
        parts.append({
            "indices": accessor(primitive["indices"]),
            **{key: accessor(index) for key, index in primitive["attributes"].items()},
        })
    image_hashes = [hashlib.sha256(view(i["bufferView"])).hexdigest() for i in doc["images"]]
    assert image_hashes
    return {
        "sha256": hashlib.sha256(data).hexdigest(), "image_hashes": image_hashes,
        "selection": payload["selection"], "parts": parts,
        "diagnostics": doc["scenes"][0]["extras"].get("meshScoutGeometry"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", type=Path, required=True)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=args.chrome, args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]
        )
        current = capture(browser, args.engine, args.out, "p01")
        baseline = capture(browser, args.baseline, args.out, "baseline") if args.baseline else None

    indices = [part["indices"] for part in current["parts"]]
    assert indices == [[0, 1, 2, 2, 1, 3, 4, 5, 6, 6, 5, 7], [0, 1, 2, 0, 2, 3], [0, 2, 1]]
    assert current["diagnostics"] == {"drawCalls": 4, "unreadableDraws": 1, "reflectedDraws": 1}
    assert current["selection"]["triangles"] == 7
    if baseline:
        assert baseline["selection"]["triangles"] == 8
        assert len(baseline["parts"]) == 4
        assert baseline["parts"][2]["indices"] == [0, 1, 2]
        assert current["image_hashes"] == baseline["image_hashes"]
        for patched, original in zip(current["parts"], baseline["parts"]):
            assert patched["POSITION"] == original["POSITION"]
            assert patched["TEXCOORD_0"] == original["TEXCOORD_0"]
            assert patched["NORMAL"] == original["NORMAL"]
    (args.out / "report.json").write_text(json.dumps({"p01": current, "baseline": baseline}, indent=2), encoding="utf-8")
    print("Chrome WebGL2 PASS: 3 parts, 7 triangles, 1 rejected draw, 1 corrected reflection.")


if __name__ == "__main__":
    main()
