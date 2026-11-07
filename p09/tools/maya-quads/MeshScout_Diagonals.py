# -*- coding: utf-8 -*-
"""Drag this file into Maya to open the sibling diagonal-removal tool."""
from pathlib import Path
from runpy import run_path


def onMayaDroppedPythonFile(*_):
    # Maya's drop handler caches modules by basename. Open the current tool even
    # if MeshScout_Quads from an earlier delivery is still in this Maya session.
    core = Path(__file__).resolve().with_name("MeshScout_Quads.py")
    return run_path(str(core), run_name="meshscout_diagonals_ui")["show"]()
