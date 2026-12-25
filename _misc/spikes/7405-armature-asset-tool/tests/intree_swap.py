# SPDX-License-Identifier: GPL-2.0-or-later
"""Test helper: runs the changed interface script (intree_research/space_view3d.py of the work folder) in a session WITHOUT touching the build's own scripts folder.

How: the classes of the loaded module bl_ui.space_view3d are unregistered, the changed file is executed into the same module namespace (so every `from bl_ui.space_view3d
import ...` elsewhere keeps working and sees the new names), and the module's classes are registered again. Must run BEFORE the add-on registers: classes that are registered
again lose the draw functions an add-on appended to them. BLENDER_SYSTEM_SCRIPTS does not override a build's own scripts folder, hence this swap.
"""
import os
import sys
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
PATH = os.path.join(WORK, "intree_research", "space_view3d.py")
SWAPPED = [False]


def swap(path=None, quiet=False):
    import bl_ui.space_view3d as m
    path = path or PATH
    if SWAPPED[0]:
        return True
    old = list(m.classes)
    for c in reversed(old):
        try:
            bpy.utils.unregister_class(c)
        except Exception as ex:
            print("INTREE_SWAP: unregister", getattr(c, "__name__", c), ex)
    src = open(path, encoding="utf-8").read()
    exec(compile(src, path, "exec"), m.__dict__)
    bad = []
    for c in m.classes:
        try:
            bpy.utils.register_class(c)
        except Exception as ex:
            bad.append((c.__name__, str(ex)))
    SWAPPED[0] = True
    if not quiet:
        print("INTREE_SWAP: %s executed, %d classes registered, %d failed %s" % (os.path.basename(path), len(m.classes), len(bad), bad[:3]))
    return not bad


def swap_back():
    """Puts the build's own script back (for the 'add-on off, changes invisible' test): executes the base copy the same way."""
    base = os.path.join(WORK, "intree_join_base", "space_view3d.py")          # master's own script = what the build ships
    SWAPPED[0] = False
    return swap(base)
