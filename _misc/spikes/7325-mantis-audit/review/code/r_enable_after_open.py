# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: a file that holds a Mantis tree is open, THEN Mantis is enabled (an artist installs or switches on the add-on with the
# character file open). Can the tree be executed? Then the same file opened again with the add-on on.
#   run.sh bfa r_enable_after_open.py <blend with a Mantis tree> -- <out.json>
import os, sys, json, traceback
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import rboot

OUT = sys.argv[sys.argv.index("--") + 1]
path = bpy.data.filepath
R = {"file": os.path.basename(path)}
rboot.enable()


def try_run(label):
    t = next((n for n in bpy.data.node_groups if n.bl_idname == "MantisTree"), None)
    if t is None:
        R[label] = "no Mantis tree"
        return
    try:
        t.do_live_update = False
        t.update_tree(None, force=True)
        t.execute_tree(bpy.context)
        R[label] = "ran"
    except Exception:
        R[label] = "FAILED: " + traceback.format_exc().strip().splitlines()[-1][:200]


try_run("enabled_after_the_file_was_open")
bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
try_run("same_file_opened_again_with_the_add_on_on")
json.dump(R, open(OUT, "w"), indent=1)
print("ENABLE-AFTER-OPEN", R)
