# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: register / unregister the add-on copy twice; what is left after each step (properties, classes, wrapped shelf polls, header and popover
draw functions, asset library entries, draw handlers). Also every .py file of the add-on starts with an SPDX line."""
import bpy, sys, os, glob
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(HERE), "work")
sys.path.insert(0, W)
sys.dont_write_bytecode = True
import bfa_rigging
from bfa_rigging import drop, shelf
orig_poll = bpy.types.VIEW3D_AST_object.__dict__.get("poll")


def state(tag):
    wm = bpy.types.WindowManager
    hdr = [f.__name__ for f in bpy.types.VIEW3D_HT_header._dyn_ui_initialize()]
    pop = [f.__name__ for f in bpy.types.ASSETSHELF_PT_display._dyn_ui_initialize()]
    print("STATE %-14s props=%s classes=%s poll_wrapped=%s header_toggle=%d popover_toggle=%d libs=%d handles=%d" % (
        tag, [p for p in ("bfa_rig_kit", "bfa_rig_variant", "bfa_rig_flip_root", "bfa_rig_max_radius") if hasattr(wm, p)],
        [c for c in ("VIEW3D_AST_bfa_rig_parts", "VIEW3D_PT_bfa_rig_kit", "BFA_RIG_OT_drop_part") if hasattr(bpy.types, c)],
        bpy.types.VIEW3D_AST_object.__dict__.get("poll") is not orig_poll, hdr.count("draw_header_toggle"), pop.count("draw_shelf_settings_toggle"),
        sum(1 for l in bpy.context.preferences.filepaths.asset_libraries if l.name == shelf.LIB_NAME), len(drop._session_handles)))


state("start")
for k in range(2):
    bfa_rigging.register(); state("register %d" % (k + 1))
    bfa_rigging.unregister(); state("unregister %d" % (k + 1))
for f in sorted(glob.glob(os.path.join(W, "bfa_rigging", "**", "*.py"), recursive=True)):
    first = open(f, encoding="utf-8").readline().strip()
    print("SPDX %-40s %s" % (os.path.relpath(f, W), "ok" if first.startswith("# SPDX-License-Identifier") else "MISSING: " + first[:40]))
