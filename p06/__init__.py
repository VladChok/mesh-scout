"""Offline facial markup and retopology proposals for previously analyzed imports."""
from p05.seal import package_pin, require

__version__ = "0.1.0"
P05_RELEASE = "7ecae54ec85f816adbbfac08371afeb2574e7d96cf40bb7804286345340a9e95"


def accepted_p05_pin():
    actual = package_pin()
    require(actual == P05_RELEASE, "P05_RELEASE")
    return actual
