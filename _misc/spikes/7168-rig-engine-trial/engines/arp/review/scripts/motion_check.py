"""Per control of each variant: world motion of the control alone (move in m along world axes, turn in deg about a
world axis), and the deform-bone response of the whole variant. -- <config.json> <out>"""
import bpy, os, importlib.util, json, math
from mathutils import Vector
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); cfg = json.load(open(A[0])); rig = bpy.data.objects[cfg["armature"]]
vl = bpy.context.view_layer
res = {}
for var in cfg["variants"]:
    rows = []
    for sp in var["controls"]:
        rv.reset_pose(rig)
        for s in var.get("set", []):
            rv.exec_set(rig, s["path"], s["value"])
        vl.update()
        M0 = rig.matrix_world @ rig.pose.bones[sp["bone"]].matrix
        dn0 = rv.deform_world(rig)
        rv.set_control(rig, sp, 1.0); vl.update()
        M1 = rig.matrix_world @ rig.pose.bones[sp["bone"]].matrix
        dn1 = rv.deform_world(rig)
        mv = M1.translation - M0.translation
        q = (M1.to_3x3().normalized() @ M0.to_3x3().normalized().inverted()).to_quaternion()
        ang = math.degrees(q.angle)
        ax = q.axis if ang > 0.01 else Vector((0, 0, 0))
        dmax = max((dn1[k].translation - dn0[k].translation).length for k in dn0) * 1000
        rows.append({"bone": sp["bone"], "channel": sp["channel"], "axis": sp["axis"], "amount": sp["amount"],
                     "world_move_m": [round(x, 4) for x in mv], "world_turn_deg": round(ang, 2),
                     "world_turn_axis": [round(x, 3) for x in ax], "deform_max_move_mm": round(dmax, 1),
                     "locked": [bool(x) for x in (rig.pose.bones[sp["bone"]].lock_location if sp["channel"] == "location" else rig.pose.bones[sp["bone"]].lock_rotation)][rv.AX[sp["axis"]]]})
    res[var["name"]] = rows
rv.dump(res, A[1])
for k, rows in res.items():
    for r in rows:
        print(k, r["bone"], r["channel"], r["axis"], r["amount"], "->", r["world_move_m"], r["world_turn_deg"], r["world_turn_axis"], "def", r["deform_max_move_mm"], "locked" if r["locked"] else "")
