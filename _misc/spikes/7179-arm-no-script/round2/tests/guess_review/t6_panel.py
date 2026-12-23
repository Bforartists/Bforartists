"""Review test 6: the confirm panel with two rigs, and a bone renamed between Guess and Confirm. Usage: --"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_lib import *
import rig_guess_panel
rig = get_rig(); rig_guess_panel.register(); wm = bpy.context.window_manager
two = rig.copy(); two.data = rig.data.copy(); two.name = "second rig"; bpy.context.collection.objects.link(two)
for c in two.pose.bones: pass
bpy.ops.bfa_rig.guess(); print("T6 first rig rows", len(wm.bfa_rig_limbs))
for r in wm.bfa_rig_limbs: r.use = False                  # the artist unticks everything on the first rig
bpy.context.view_layer.objects.active = two; print("T6 guess on the second", bpy.ops.bfa_rig.guess())
bpy.context.view_layer.objects.active = rig
print("T6 back on the first rig: rows shown", [(r.title, r.use) for r in wm.bfa_rig_limbs], "confirm possible", bpy.ops.bfa_rig.guess_confirm.poll())
if bpy.ops.bfa_rig.guess_confirm.poll():
    bpy.ops.bfa_rig.guess_confirm(); print("T6 wrote on the first rig", [c.name for c in rig.data.collections_all if "bfa_rig_kind" in c])
bpy.context.view_layer.objects.active = two
n = next(l for l in rig_guess_panel._PROPOSAL[two.name]["limbs"] if l["status"] == "guessed")["ik_control"]; two.data.bones[n].name = "renamed"
try: print("T6 confirm after a rename", bpy.ops.bfa_rig.guess_confirm())
except Exception as e: print("T6 confirm after a rename: error", str(e).strip().splitlines()[-1], "| half-written keys", sum(k.startswith("bfa_rig_") for b in two.data.bones for k in b.keys()), "collections", len([c for c in two.data.collections_all if "bfa_rig_kind" in c]))
