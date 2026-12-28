# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The add-on turns on and off twice without errors and leaves nothing behind (#7201).

The asset library entry in Preferences is the one thing that stays, on purpose.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_register.py
"""

import contextlib
import io
import os
import sys
import unittest

import bpy

sys.dont_write_bytecode = True          # no __pycache__ beside the sources
ADDONS_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def snapshot():
    """Everything an add-on can leave behind: classes, properties, handlers, key map items and hidden asset tags."""
    classes = {c.__name__ for base in (bpy.types.Operator, bpy.types.Panel, bpy.types.Menu, bpy.types.PropertyGroup,
                                       bpy.types.AssetShelf, bpy.types.GizmoGroup, bpy.types.Gizmo)
               for c in base.__subclasses__() if getattr(c, "is_registered", False)}
    props = {(t.__name__, p) for t in (bpy.types.Scene, bpy.types.WindowManager, bpy.types.Object,
                                       bpy.types.Armature, bpy.types.Bone, bpy.types.PoseBone)
             for p in t.bl_rna.properties.keys()}
    handlers = {(n, getattr(f, "__module__", "")) for n in dir(bpy.app.handlers)
                if isinstance(getattr(bpy.app.handlers, n), list) for f in getattr(bpy.app.handlers, n)}
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    keys = sorted((km.name, kmi.idname) for km in keyconfig.keymaps for kmi in km.keymap_items) if keyconfig else []
    hidden = frozenset(bpy.types.VIEW3D_AST_object.hidden_tags)
    return classes, props, handlers, keys, hidden


class TestRegister(unittest.TestCase):
    def test_on_and_off_twice(self):
        sys.path.insert(0, ADDONS_DIR)
        import bfa_rigging
        before = snapshot()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            for _ in range(2):
                bfa_rigging.register()
                self.assertNotEqual(snapshot(), before, "nothing was registered")
                bfa_rigging.unregister()
                self.assertEqual(snapshot(), before)
        self.assertEqual(output.getvalue(), "", "the add-on prints while it turns on or off")


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestRegister))
    print("test_register: %d run, %d failed" % (result.testsRun, len(result.failures) + len(result.errors)))
    sys.exit(not result.wasSuccessful())
