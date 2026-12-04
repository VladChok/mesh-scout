"""Combine the pinned After Import and manual V2 packages for Maya artist QA."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def build(out, workbench, quads):
    installer = 'Install_Smart_Quads_V2.py'
    entries = {'README.md': Path(__file__).with_name('ARTIST-RC.md').read_bytes(),
               installer: Path(__file__).with_name(installer).read_bytes()}
    for root, archive in (('AfterImport', workbench), ('SmartQuadsV2', quads)):
        with ZipFile(archive) as source:
            for info in source.infolist():
                if info.is_dir():
                    continue
                path = PurePosixPath(info.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in info.filename or ':' in info.filename:
                    raise ValueError('RC_PACKAGE_ENTRY_PATH')
                name = str(PurePosixPath(root) / path)
                if name in entries:
                    raise ValueError('RC_PACKAGE_DUPLICATE')
                entries[name] = source.read(info)
    entries['SHA256SUMS.txt'] = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                                       for name, data in sorted(entries.items())).encode()
    with ZipFile(out, 'x') as archive:
        for name, data in sorted(entries.items()):
            archive.writestr(ZipInfo(name, (2026, 12, 4, 0, 0, 0)), data, ZIP_DEFLATED)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('output', 'after_import', 'v2'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    build(args.output, args.after_import, args.v2)
