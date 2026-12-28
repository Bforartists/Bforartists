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


# the stock menus and panels the add-on appends to, and where its button beside the mode menu hangs
APPENDED = ("VIEW3D_MT_edit_armature", "VIEW3D_MT_armature_add", "VIEW3D_PT_overlay", "VIEW3D_HT_tool_header",
            "VIEW3D_PT_tools_armatureedit_options")


def tools():
    """the tool bar of Armature Edit Mode, gaps included"""
    from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active as bar

    def names(items):
        for item in items:
            if isinstance(item, (tuple, list)):
                yield from names(item)
            else:
                yield getattr(item, "idname", None) or ("gap" if item is None else getattr(item, "__name__", "?"))

    return list(names(bar._tools['EDIT_ARMATURE']))


def snapshot():
    """Everything an add-on can leave behind: classes, properties, handlers, key maps, appended draw functions, the
    header hook, tools, timers and hidden asset tags."""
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
    appended = [(n, f.__name__) for n in APPENDED for f in getattr(getattr(bpy.types, n).draw, "_draw_funcs", [])
                if f.__module__.startswith("bfa_rigging")]
    hooks = [f.__name__ for f in bpy.types.VIEW3D_HT_header.mode_hooks]
    tool = sys.modules.get("bfa_rigging.tool")
    timers = [n for n in ("_tick", "_resume") if tool is not None and bpy.app.timers.is_registered(getattr(tool, n))]
    return classes, props, handlers, keys, hidden, appended, hooks, tools(), timers


class Recorder:
    """stands for the window and the window manager: takes every call and records its name"""

    def __init__(self, calls):
        self._calls = calls

    def __getattr__(self, name):
        return lambda *_a, **_k: self._calls.append(name) or name


class TestRegister(unittest.TestCase):
    def test_on_and_off_twice(self):
        sys.path.insert(0, ADDONS_DIR)
        import bfa_rigging
        before = snapshot()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            for _ in range(2):
                bfa_rigging.register()
                after = snapshot()
                for i, what in ((0, "classes"), (2, "handlers"), (5, "appended draw functions"), (6, "header hook"),
                                (7, "tool")):
                    self.assertNotEqual(after[i], before[i], "not registered: %s" % what)
                bpy.app.timers.register(sys.modules["bfa_rigging.tool"]._resume, first_interval=60.0)
                drag, calls = sys.modules["bfa_rigging.drop"].DropSession(), []
                drag.begin(Recorder(calls), Recorder(calls))          # an asset is being dragged meanwhile
                bfa_rigging.unregister()
                self.assertEqual(snapshot(), before)
                self.assertEqual((drag.handle, drag.pixel, drag.timer), (None, None, None), "the drag still draws")
                self.assertTrue({"cursor_modal_restore", "event_timer_remove"} <= set(calls), calls)
        self.assertEqual(output.getvalue(), "", "the add-on prints while it turns on or off")


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(TestRegister))
    print("test_register: %d run, %d failed" % (result.testsRun, len(result.failures) + len(result.errors)))
    sys.exit(not result.wasSuccessful())
