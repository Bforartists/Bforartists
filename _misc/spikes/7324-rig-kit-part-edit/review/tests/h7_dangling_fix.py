# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H7: trial fix for the stale source bones of build_armature_part (monkeypatch, builder files unchanged): refit.ordered_bones returns references that look the
bone up by name at every use, so no Bone object is held across the mode switches of the build. Then runs H5 (the same five variants). -- [patched]"""
import sys, os, runpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rc
from bfa_rigging import refit

_orig = refit.ordered_bones


class BoneRef:
    __slots__ = ("_src", "_name")

    def __init__(self, src, name):
        self._src, self._name = src, name

    @property
    def name(self):
        return self._name

    def __getattr__(self, k):
        return getattr(self._src.data.bones[self._name], k)

    def keys(self):
        return self._src.data.bones[self._name].keys()

    def __getitem__(self, k):
        return self._src.data.bones[self._name][k]

    def __contains__(self, k):
        return k in self._src.data.bones[self._name]

    def get(self, k, d=None):
        return self._src.data.bones[self._name].get(k, d)

    def id_properties_ui(self, k):
        return self._src.data.bones[self._name].id_properties_ui(k)


def ordered_bones(src, names=None):
    return [BoneRef(src, b.name) for b in _orig(src, names)]


if "patched" in rc.args():
    refit.ordered_bones = ordered_bones
    os.environ["H5OUT"] = "1"
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "h5_dangling.py"), run_name="__main__")
