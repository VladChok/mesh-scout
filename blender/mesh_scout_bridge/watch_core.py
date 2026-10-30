"""Blender-independent Mesh Scout download discovery and stabilization rules.

No recursive scan of the user's entire Downloads folder: only a top-level
mesh-scout-gpu-*.glb, webglripper_*.glb and files inside the MeshScout/ subtree.
"""
from __future__ import annotations

from pathlib import Path

FORMATS = {'.glb', '.gltf', '.fbx', '.obj', '.stl', '.ply', '.dae', '.usd', '.usdc', '.usdz', '.zip'}
MAX_FILES = 2000


def looks_like_asset(path: Path, root: Path) -> bool:
    """Only files produced by Mesh Scout / WebGL Ripper or inside selected output dir."""
    try:
        rel = path.relative_to(root)
    except ValueError:
        return False
    if not path.suffix.lower() in FORMATS or any(part.startswith('.') for part in rel.parts):
        return False
    if len(rel.parts) == 1:
        name = rel.name.lower()
        return ((name.startswith('mesh-scout-gpu-') and path.suffix.lower() == '.glb')
                or (name.startswith('mesh-scout-') and path.suffix.lower() == '.zip')
                or (name.startswith('webglripper_') and path.suffix.lower() == '.glb'))
    if rel.parts[0].lower() != 'meshscout':
        return False
    # The addon itself is downloaded into MeshScout/ as a ZIP. Never import it.
    return path.suffix.lower() != '.zip' or rel.name.lower().startswith('mesh-scout-')


def discover(downloads_dir: str | Path, limit: int = MAX_FILES) -> list[Path]:
    root = Path(downloads_dir).expanduser().resolve()
    found: list[Path] = []
    try:
        if not root.is_dir():
            return []
        for pattern in ('mesh-scout-gpu-*.glb', 'mesh-scout-*.zip', 'webglripper_*.glb'):
            for path in root.glob(pattern):
                if path.is_file() and not path.is_symlink():
                    found.append(path)
        mesh_folder = root / 'MeshScout'
        if mesh_folder.is_dir() and not mesh_folder.is_symlink():
            for path in mesh_folder.rglob('*'):
                if len(found) >= limit:
                    break
                if path.is_file() and not path.is_symlink() and path.suffix.lower() in FORMATS:
                    found.append(path)
    except (OSError, PermissionError):
        pass
    safe: list[Path] = []
    for path in found:
        try:
            if looks_like_asset(path, root) and path.resolve().is_relative_to(root):
                safe.append(path)
        except (OSError, ValueError):
            pass
    return sorted(safe, key=lambda p: p.stat().st_mtime_ns, reverse=True)[:limit]


def fingerprint(path: Path) -> tuple[int, int] | None:
    try:
        s = path.stat()
        return (s.st_size, s.st_mtime_ns) if s.st_size > 0 else None
    except (OSError, PermissionError):
        return None


class DownloadWatcher:
    """Poll-based stable-file detector; existing files are ignored until explicit scan."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.current: dict[str, tuple[int, int]] = {}
        self.ready: set[tuple[str, tuple[int, int]]] = set()
        self.primed = False

    def prime(self) -> None:
        self.current.clear()
        self.ready.clear()
        for path in discover(self.directory):
            sig = fingerprint(path)
            if sig:
                key = str(path)
                self.current[key] = sig
                self.ready.add((key, sig))
        self.primed = True

    def poll(self) -> list[Path]:
        if not self.primed:
            self.prime()
            return []
        output: list[Path] = []
        alive: set[str] = set()
        for path in discover(self.directory):
            key = str(path)
            alive.add(key)
            sig = fingerprint(path)
            if not sig:
                continue
            previous = self.current.get(key)
            if previous is None or previous != sig:
                self.current[key] = sig  # First sighting or size change.
                continue
            identity = (key, sig)
            if identity not in self.ready:  # Two identical polls are required.
                self.ready.add(identity)
                output.append(path)
        for key in list(self.current):
            if key not in alive:
                self.current.pop(key, None)
        return output


def safe_slug(text: str, limit: int = 68) -> str:
    name = ''.join(c if c.isascii() and (c.isalnum() or c in '-_') else '_' for c in str(text)).strip('_')
    return (name[:limit] or 'asset')
