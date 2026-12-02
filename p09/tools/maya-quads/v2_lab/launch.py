"""Drop this file into Maya to open the existing Smart Quads panel with V2."""

from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


PACKAGE = '_mesh_scout_quads_v2_artist'
HERE = Path(__file__).resolve().parent


def load_panel():
    root = HERE / '__init__.py'
    current = sys.modules.get(PACKAGE)
    if current is None:
        spec = spec_from_file_location(PACKAGE, root, submodule_search_locations=[str(HERE)])
        module = module_from_spec(spec)
        sys.modules[PACKAGE] = module
        try:
            spec.loader.exec_module(module)
        except Exception:
            sys.modules.pop(PACKAGE, None)
            raise
    elif Path(current.__file__).resolve() != root:
        raise RuntimeError('Для второго экземпляра Smart Quads V2 откройте отдельный сеанс Maya.')
    return import_module(f'{PACKAGE}.v2_panel')


def show():
    return load_panel().show_artist_panel()


def onMayaDroppedPythonFile(*_):
    show()


if __name__ == '__main__':
    show()
