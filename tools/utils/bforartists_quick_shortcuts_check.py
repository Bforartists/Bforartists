# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Check the table of the Quick Shortcuts panel (``scripts/modules/bl_keymap_utils/quick_shortcuts.py``, #7154).

Run it after a weekly Blender merge: it lists the entries of the table that match no shortcut of the
Bforartists key map any more (an operator that Blender renamed or removed, a setting that changed), so the
panel does not quietly lose an editor. Exit code 1 when there are stale entries, else 0.

Usage::

    bforartists --background --factory-startup --python tools/utils/bforartists_quick_shortcuts_check.py
    # also list the number of shortcuts and the key of every action:
    bforartists --background --factory-startup --python tools/utils/bforartists_quick_shortcuts_check.py -- --list
    # use the key map presets of another folder (default: scripts/presets/keyconfig of this repository):
    bforartists -b --factory-startup --python tools/utils/bforartists_quick_shortcuts_check.py -- --presets DIR

Why it loads the key map itself: in background mode the key configuration of Bforartists is not loaded, the
user key config has about a dozen shortcuts and every entry would be reported as stale. So the script
loads the presets ``Blender.py`` (the default key config that the Bforartists one is merged into) and
``Bforartists.py`` from this repository, and checks the user key config that results, the one the Keymap
editor shows. The table is read from this repository too, so it is the source that is checked and not the
scripts that were installed by the last build.
"""

import importlib.util
import os
import sys

import bpy


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    presets = None
    if "--presets" in argv:
        presets = argv[argv.index("--presets") + 1]
    return "--list" in argv, presets


def _table_load(repo):
    path = os.path.join(repo, "scripts", "modules", "bl_keymap_utils", "quick_shortcuts.py")
    spec = importlib.util.spec_from_file_location("bfa_quick_shortcuts_table", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    show_list, presets = _args()
    if presets is None:
        presets = os.path.join(repo, "scripts", "presets", "keyconfig")

    quick_shortcuts = _table_load(repo)

    wm = bpy.context.window_manager
    for name in ("Blender", "Bforartists"):
        path = os.path.join(presets, name + ".py")
        if not os.path.exists(path):
            print("Key map preset not found:", path)
            return 2
        if not bpy.utils.keyconfig_set(path):
            print("Key map preset could not be loaded:", path)
            return 2
    wm.keyconfigs.update()
    kc = wm.keyconfigs.user

    resolved = quick_shortcuts.resolve(kc)
    if show_list:
        for action in quick_shortcuts.actions():
            summary = quick_shortcuts.summarize(resolved[action.id])
            print("{:16s} {:3d} shortcuts, key: {!s}".format(action.id, summary.count, summary.text))

    stale = quick_shortcuts.stale_entries(kc)
    for action, entry in stale:
        where = "in " + ", ".join(entry.keymaps) if entry.keymaps else "in any key map"
        settings = ", ".join("{:s}={!r}".format(name, value) for name, value in entry.settings)
        print("STALE: action {!r}: {:s} {:s}{:s}".format(
            action.id, entry.idname, where, " ({:s})".format(settings) if settings else "",
        ))
    print("{:d} actions, {:d} stale entries".format(len(quick_shortcuts.actions()), len(stale)))
    return 1 if stale else 0


if __name__ == "__main__":
    code = 2
    try:
        code = main()
    except Exception:
        import traceback
        traceback.print_exc()
    sys.stdout.flush()
    # `sys.exit` does not end Blender when it is run with `--python`, the exit code needs this.
    os._exit(code)
