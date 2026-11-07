"""Owner-accepted RC02 exact archive dependency, independently verified before import."""
from pathlib import PurePosixPath
from adapter import digest, local, read_file, require, strict_json

RC02_COMMIT = '97c1770a46f659db17b545872b1072d490d6a5e1'
ARCHIVE_SHA256 = '556fcfa4e6c9a2c594acef35faa38e301c043cbdaefcc7a618e45be6d6eb217b'
MANIFEST_SHA256 = 'c25b5de27ffe1afabd8b434b196150422381504667c8e01aa069aa31130edcac'
BUILD_LOCK_SHA256 = 'e3b6758d68bc683c3888e0d253fb5153da69725520d0236031af42b79e1743ac'


def verify_release(root):
    root = local(root)
    raw = read_file(root / 'RC02_Manifest.json', 128 * 1024)
    require(digest(raw) == MANIFEST_SHA256, 'HOLD_RC_PIN')
    manifest = strict_json(raw)
    require(manifest['schema'] == 'forge-internal-rc/2', 'HOLD_RC_PIN')
    expected = set(manifest['files']) | {'RC02_Manifest.json'}
    actual = set()
    for path in root.rglob('*'):
        local(path)
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    require(actual == expected, 'HOLD_RC_INVENTORY')
    for name, sha in manifest['files'].items():
        rel = PurePosixPath(name)
        require(not rel.is_absolute() and '..' not in rel.parts and '\\' not in name, 'HOLD_RC_PATH')
        require(digest(read_file(root / name, 64 * 1024 * 1024)) == sha, 'HOLD_RC_PIN')
    require(digest(read_file(root / 'Build_Lock.json', 128 * 1024)) == BUILD_LOCK_SHA256, 'HOLD_RC_PIN')
    return root
