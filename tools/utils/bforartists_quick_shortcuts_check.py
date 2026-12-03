# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Check the table of the Quick Shortcuts panel (``scripts/modules/bl_keymap_utils/quick_shortcuts.py``, #7154).

Run it after a weekly Blender merge, so the panel does not quietly lose an editor. It reports:

- STALE: entries of the table that match no shortcut of the Bforartists key map any more (a key map that was
  renamed, a setting that changed).
- UNREGISTERED: operators named in the table that do not exist (Blender renamed or removed them).
- COUNT: actions with another number of shortcuts than the number stored in the table (``count=`` of the
  action, the one of the Bforartists key map). It tells a partial loss, for example one editor of twenty
  that lost its shortcut, which the two checks above do not see. The message reads "expected N, found M": when
  the change is wanted (a shortcut was added or removed on purpose) set ``count=`` of the action to M.

Exit code 1 when there is anything to report, else 0 (2 when the key map could not be loaded).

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
editor shows. The table (and ``rna_keymap_ui``, which it uses to read the default key of every shortcut) is
read from this repository too, so it is the source that is checked and not the scripts that were installed by
the last build.

What is reliable in background mode: the key map and the properties of the shortcuts, so STALE and COUNT are.
UNREGISTERED looks at the operators of the program that runs the script, plus the Python operators that the
scripts of the repository define (a build older than the source does not have them yet, for example
``preferences.keymap_undo``). A Lite build can lack C operators of what it leaves out: an UNREGISTERED entry
for an operator that is in the C++ source of the repository means "run it with a full build", else it is
a real removal or rename.
"""

import importlib.util
import os
import re
import sys

import bpy


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    presets = None
    if "--presets" in argv:
        presets = argv[argv.index("--presets") + 1]
    return "--list" in argv, presets


def _module_load(repo, name, *path):
    path = os.path.join(repo, "scripts", "modules", *path)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _table_load(repo):
    # The table asks `rna_keymap_ui` for the default key of the shortcuts: the one of this repository.
    import bl_keymap_utils
    _module_load(repo, "rna_keymap_ui", "rna_keymap_ui.py")
    module = _module_load(repo, "bl_keymap_utils.quick_shortcuts", "bl_keymap_utils", "quick_shortcuts.py")
    bl_keymap_utils.quick_shortcuts = module
    return module


def _python_operators(repo):
    """The operators that the Python scripts of the repository define: the build that runs this may be older."""
    names = set()
    folder = os.path.join(repo, "scripts", "startup", "bl_operators")
    for filename in os.listdir(folder):
        if filename.endswith(".py"):
            with open(os.path.join(folder, filename), encoding="utf-8") as fh:
                names.update(re.findall(r"^\s+bl_idname\s*=\s*\"([a-z0-9_]+\.[a-z0-9_]+)\"", fh.read(), re.MULTILINE))
    return names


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

    problems = 0
    stale = quick_shortcuts.stale_entries(kc)
    for action, entry in stale:
        where = "in " + ", ".join(entry.keymaps) if entry.keymaps else "in any key map"
        settings = ", ".join("{:s}={!r}".format(name, value) for name, value in entry.settings)
        print("STALE: action {!r}: {:s} {:s}{:s}".format(
            action.id, entry.idname, where, " ({:s})".format(settings) if settings else "",
        ))
    problems += len(stale)

    unregistered = quick_shortcuts.unregistered_operators(_python_operators(repo))
    for action, entry in unregistered:
        print("UNREGISTERED: action {!r}: the operator {:s} does not exist".format(action.id, entry.idname))
    problems += len(unregistered)

    if wm.keyconfigs.active.name == "Bforartists":
        mismatches = quick_shortcuts.count_mismatches(kc)
        for action, expected, found in mismatches:
            print(
                "COUNT: action {!r}: expected {:d}, found {:d} shortcuts. If this is wanted, set count={:d} "
                "of the action in quick_shortcuts.py".format(action.id, expected, found, found),
            )
        problems += len(mismatches)
    else:
        print("The active key config is {!r}, not Bforartists: the shortcuts are not counted".format(
            wm.keyconfigs.active.name,
        ))

    print("{:d} actions, {:d} problems ({:d} stale, {:d} unregistered)".format(
        len(quick_shortcuts.actions()), problems, len(stale), len(unregistered),
    ))
    return 1 if problems else 0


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
