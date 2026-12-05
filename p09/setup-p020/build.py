"""Build the x64 Windows launcher and its verified, deterministic payload."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
STABLE = HERE / "stable"
EXE_NAME = "MeshScout-Setup-P021-x64.exe"
EXTENSION_ID = "phnlbpccdjaoiekeaideeabkmfjpmlmi"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def checks(condition, message):
    if not condition:
        raise ValueError(message)


def members(archive):
    with zipfile.ZipFile(archive) as z:
        files = {}
        for item in z.infolist():
            name = item.filename
            safe = PurePosixPath(name)
            checks(not safe.is_absolute() and ".." not in safe.parts and "\\" not in name,
                   f"Invalid member: {name}")
            if not item.is_dir():
                checks(name not in files, f"Duplicate member: {name}")
                files[name] = z.read(item)
        return files


def frozen_payload():
    pins = json.loads((STABLE / "baseline.json").read_bytes())
    rc, chrome = STABLE / "ArtistRC.zip", STABLE / "chrome-090.zip"
    checks(sha(rc.read_bytes()) == pins["artist_rc_sha256"], "Artist RC hash mismatch")
    checks(sha(chrome.read_bytes()) == pins["chrome_snapshot_sha256"], "Chrome snapshot hash mismatch")
    rc_files, chrome_files = members(rc), members(chrome)
    artist_manifest = dict(line.split("  ", 1)[::-1] for line in
                           rc_files.pop("SHA256SUMS.txt").decode().splitlines() if line)
    checks({k: sha(v) for k, v in rc_files.items()} == artist_manifest, "Artist RC member mismatch")
    chrome_expected = dict(pins["chrome_installed_files"])
    del chrome_expected["mesh_scout_blender_bridge_addon.zip"]
    checks({k: sha(v) for k, v in chrome_files.items()} == chrome_expected, "Chrome member mismatch")
    manifest = json.loads(chrome_files["manifest.json"])
    key = base64.b64decode(manifest["key"])
    identifier = "".join(chr(ord("a") + int(n, 16)) for n in sha(key)[:32])
    checks(identifier == EXTENSION_ID and manifest["version"] == "0.9.0", "Chrome identity mismatch")
    # The product has no Blender Bridge. Hide only the two legacy Blender setup
    # controls that used the omitted addon. Capture, Maya transport and pairing stay byte exact.
    html = chrome_files["popup.html"]
    for item in (b"bridge-addon", b"bridge-guide"):
        pattern = rb'(<button\b[^>]*\bid="' + item + rb'")'
        html, matches = re.subn(pattern, rb'\1 hidden style="display:none"', html)
        checks(matches == 1, f"Unexpected Blender setup control: {item!r}")
    html = html.replace(b'<option value="blender">Blender</option>', b"")
    chrome_files["popup.html"] = html.replace("Blender: 127.0.0.1:17553 · Maya:".encode(), b"Maya:")
    payload = {f"app/extension/{k}": v for k, v in chrome_files.items()}
    payload.update({f"app/workbench/P01.9-Artist-RC/{k}": v for k, v in rc_files.items()})
    # Keep the previous workbench and both shelf targets byte exact. The
    # installed P02.1 service has its own path and uses the frozen algorithms.
    addon = "app/workbench/P02.1/"
    payload.update({f"{addon}{k}": v for k, v in rc_files.items() if k.startswith("AfterImport/")})
    source = HERE.parent / "tripo-p013"
    for name in ("after_import_service.py", "import_job.py", "maya_after_import.py",
                 "presentation.py", "scene_worker.py"):
        payload[f"{addon}AfterImport/p09/tripo-p013/{name}"] = (source / name).read_bytes().replace(b"\r\n", b"\n")
    payload[addon + "startup.py"] = (HERE / "runtime/mesh_scout_p021_startup.py").read_bytes()
    for name, expected in pins["receiver"].items():
        data = (STABLE / "receiver" / name).read_bytes()
        checks(sha(data) == expected, f"Receiver failed its production pin: {name}")
        payload[f"maya/scripts/{name}"] = data
    for source, destination in {
        "mesh_scout_p020_startup.py": "app/workbench/p020_startup.py",
        "shelf_MeshScout_Repair.mel": "maya/prefs/shelves/shelf_MeshScout_Repair.mel",
        "shelf_MeshScout_QuadsV2.mel": "maya/prefs/shelves/shelf_MeshScout_QuadsV2.mel",
    }.items():
        payload[destination] = (HERE / "runtime" / source).read_bytes()
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--go", default="go")
    parser.add_argument("--out", type=Path, default=HERE / "dist")
    options = parser.parse_args()
    output = options.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, GOOS="windows", GOARCH="amd64", CGO_ENABLED="0", GOTOOLCHAIN="local")
    env.pop("GOFLAGS", None)
    flags = ["-trimpath", "-buildvcs=false", "-ldflags"]
    payload = frozen_payload()
    with tempfile.TemporaryDirectory(prefix="meshscout-build-") as scratch:
        native = Path(scratch) / "meshscout-native-host.exe"
        subprocess.run([options.go, "build", *flags, "-buildid=", "-o", native, "."],
                       env=env, cwd=HERE.parent / "native", check=True)
        payload["app/bin/p020/meshscout-native-host.exe"] = native.read_bytes()
    manifest = json.dumps({key: sha(value) for key, value in sorted(payload.items())},
                          sort_keys=True, indent=2).encode() + b"\n"
    archive = HERE / "embedded.zip"
    # STORE avoids varying zlib output across build runners.
    temporary = archive.with_suffix(".pending")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED) as z:
        for name, data in sorted({**payload, "manifest.json": manifest}.items()):
            member = zipfile.ZipInfo(name, date_time=(2026, 12, 5, 0, 0, 0))
            member.create_system = 0
            z.writestr(member, data)
    temporary.replace(archive)
    executable = output / EXE_NAME
    subprocess.run([options.go, "build", *flags, "-H=windowsgui -buildid=",
                    "-o", executable, "."], cwd=HERE, env=env, check=True)
    (output / "payload-manifest.json").write_bytes(manifest)
    (output / "SHA256SUMS.txt").write_bytes(
        f"{sha(executable.read_bytes())}  {EXE_NAME}\n{sha(manifest)}  payload-manifest.json\n".encode())
    print(f"{executable} ({executable.stat().st_size:,} bytes, {len(payload)} verified files)")


if __name__ == "__main__":
    main()
