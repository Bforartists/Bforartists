"""Wrapper (review code, outside the kit): runs a frozen kit script unchanged, with one addition the kit does not have: a limb switch that lives in an
object-level property group registered by an add-on (Rig Creator's RGC_Armature_GrupsProps[0].<prop>). The map names it per limb as
  "switch_group": {"path": "RGC_Armature_GrupsProps[0].arm_ik_fk_L", "fk": 0.0, "ik": 1.0}
(a key the frozen code ignores). The subclass reads and writes it through the object's RNA path, which only resolves while the add-on is registered.
Env RV_GROUP=fk|ik|stored sets every limb switch once at load (stored = leave the file's values).
usage: bforartists -b ... --python wrap_kit.py -- <rig_tests.py|run_headless.py> <test> <map> <res> <tmp> [options]"""
import sys, os, runpy
RV = "<work>/engines/rigcreator/review"
CODE = RV + "/frozen"
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
import puppet as pp
sys.path.insert(0, RV + "/scripts")

i = sys.argv.index("--"); script = sys.argv[i + 1]; del sys.argv[i + 1]
from rcswitch import RigG
pp.Rig = RigG
mode = os.environ.get("RV_GROUP", "stored")
if mode in ("fk", "ik"):
    o = None
    arm = [x for x in bpy.data.objects if x.type == "ARMATURE" and hasattr(x, "RGC_Armature_GrupsProps") and len(x.RGC_Armature_GrupsProps)]
    for x in arm:
        g = x.RGC_Armature_GrupsProps[0]
        for k in ("arm_ik_fk_L", "arm_ik_fk_R", "leg_ik_fk_L", "leg_ik_fk_R"): setattr(g, k, 0.0 if mode == "fk" else 1.0)
    bpy.context.view_layer.update()
    print("WRAP group set to", mode, [(x.name, [getattr(x.RGC_Armature_GrupsProps[0], k) for k in ("arm_ik_fk_L", "leg_ik_fk_L")]) for x in arm], flush=True)
print("WRAP running", script, sys.argv[sys.argv.index("--") + 1:], flush=True)
runpy.run_path(os.path.join(CODE, script), run_name="__main__")
