# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325, item 5: do the mesh weights change when a graph part is rebuilt (Adjust > Apply)? Opens the builder's headless first
# build of the graph arm, counts the vertices with arm weight and the far ones, runs the kit's rebuild with the elbow moved 126 mm down
# (the live drag), counts again. Also the same on the recipe rig as the control.
#   run.sh bfa r_apply_weights.py -- <bridge_first_*.blend> <out.json> [patched]
# The file is opened AFTER Mantis is enabled: Mantis builds its per-tree caches in a load_post handler; a file opened before the add-on is
# enabled cannot be executed until it is opened again (measured: update_tree fails on a missing cache, 45 tracebacks at enable).
import os, sys, json
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector
import rboot

args = sys.argv[sys.argv.index("--") + 1:]
BLEND, OUT = args[0], args[1]
PATCHED = len(args) > 2 and args[2] == "patched"
rboot.enable()
bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=False)
sys.path.insert(0, os.path.join(rboot.REVIEW, "code_patched") if PATCHED else os.path.join(rboot.AUDIT, "bridge"))
from bfa_rigging import build as B
rig = bpy.data.objects["BIPED Light Rig"]
body = bpy.data.objects["BIPED Light"]


def stats(label):
    gname = {g.index: g.name for g in body.vertex_groups}
    z = np.array([(body.matrix_world @ v.co).z for v in body.data.vertices])
    arm = np.array([sum(g.weight for g in v.groups if gname[g.group].endswith(".L") and gname[g.group].startswith("DEF-")) for v in body.data.vertices])
    hold = np.array([sum(g.weight for g in v.groups if gname[g.group] == "DEF-hold") for v in body.data.vertices])
    tot = np.array([sum(g.weight for g in v.groups if gname[g.group].startswith("DEF-")) for v in body.data.vertices])
    return dict(label=label, vertices_with_arm_weight=int((arm > 1e-4).sum()), below_z_0_3_with_arm_weight=int(((z < 0.3) & (arm > 1e-4)).sum()),
                max_arm_weight_below_z_0_3=round(float(arm[z < 0.3].max()), 4), sum_min=round(float(tot.min()), 4), sum_max=round(float(tot.max()), 4),
                groups=sorted(gname.values()), hold_bone="DEF-hold" in rig.data.bones, hold_head=list(rig.data.bones["DEF-hold"].head_local) if "DEF-hold" in rig.data.bones else None)


R = {"file": os.path.basename(bpy.data.filepath), "before": stats("first build")}
coll = rig.data.collections_all["Arm.L"]
ref = json.load(open(os.path.join(rboot.AUDIT, "blend", "src", "ref_light.json")))       # the joints the builder's headless build used
lm = {k: body.matrix_world @ Vector(ref["L"][k]) for k in ("shoulder", "elbow", "wrist", "hand_tip")}
lm["elbow"] = lm["elbow"] + Vector((0.0, 0.0, -0.126))
try:
    rr = B.rebuild_part(rig, coll, lm)
    R["rebuild"] = {k: v for k, v in rr.items() if k in ("really_moved", "graph_s")}
except Exception as e:
    import traceback; R["rebuild_error"] = traceback.format_exc()[-900:]
rig = bpy.data.objects["BIPED Light Rig"]
R["after"] = stats("after rebuild (elbow 126 mm down)")
json.dump(R, open(OUT, "w"), indent=1)
print("APPLYW", json.dumps(R)[:800])
