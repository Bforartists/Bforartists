"""review test E: pins are captured from the rig (V54) but the solver works in its own model of the body (rest lengths). Where the rig is stretched (Rigify hips / chest moved by hand,
IK limb stretched) the two differ, and a pin placed now is held in the solver's model at the rig's place -> the pinned joint is pulled by the difference on the next drag?
Also: the proving patch (review/code_patch: clamped read + pins carried into the solver's frame by the press offset) on the same starts.
bforartists -b --factory-startup <copy.blend> --python rv_pinframe.py -- <code dir> <rigify|plain> <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Matrix, Vector
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = RC.init(CODE, KIND, OUT); C, R, S, J = G["C"], G["R"], G["S"], G["J"]
Mo = np.array(R.ob.matrix_world)[:3, :3]


def reset(mode="fk"):
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
    if KIND == "rigify" and mode: R.reset_pose(mode); R.vl.update()


def move(ctrl, world_vec):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    pb.location = tuple(np.array(pb.location) + np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float) / np.cbrt(abs(np.linalg.det(Mo)))); R.vl.update()


def rot(ctrl, world_axis, deg):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    a = np.linalg.inv(PM @ np.linalg.inv(B)) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); R.vl.update()


if KIND == "rigify":
    STARTS = [("rest (FK)", "fk", lambda: None), ("hips moved 150 mm down by hand", "fk", lambda: move("hips", -R.up * 0.15)), ("chest moved 80 mm fwd by hand", "fk", lambda: move("chest", R.fwd * 0.08)),
              ("hips moved 100 mm sideways by hand", "fk", lambda: move("hips", R.lat * 0.10)),
              ("IK legs, foot_ik.L pulled 150 mm down (stretched leg)", "ik", lambda: move("foot_ik.L", -R.up * 0.15)), ("upper arm FK turned 115 deg back (outside limits)", "fk", lambda: rot("upper_arm_fk.R", R.lat, -115.0)),
              ("deep crouch by hand (outside knee limit)", "fk", lambda: (move("torso", -R.up * 0.42), rot("thigh_fk.L", R.lat, 125.0), rot("thigh_fk.R", R.lat, 125.0), rot("shin_fk.L", R.lat, -160.0), rot("shin_fk.R", R.lat, -160.0)))]
    PINS = ["hand_R", "hand_L", "foot_L", "foot_R", "head"]
else:
    STARTS = [("rest", None, lambda: None), ("Hips moved 150 mm down by hand", None, lambda: move("mixamorig:Hips", -R.up * 0.15))]
    PINS = ["hand_R", "hand_L", "foot_L", "foot_R", "head"]
DRAGS = [("hips", R.fwd * 0.08 - R.up * 0.05), ("chest", R.fwd * 0.08)]
out = dict(kind=KIND, code=CODE, tag=TAG, rows={})
for sname, mode, fn in STARTS:
    for dj, vec_ in DRAGS:
        reset(mode); fn(); R.rebind(); C.mem = None; C.dirty = True
        for p in PINS:
            if J[p] != J[dj]: C.toggle(J[p], "PIN_LOC")
        P0 = RC.rigP_world()
        o = RC.drag(J[dj], vec_, n=12)
        mv = {p: float(np.linalg.norm(o["P_after"][S.idx[J[p]]] - P0[S.idx[J[p]]]) * 1e3) for p in PINS if J[p] != J[dj]}
        first = {p: float(o["first_step_mm"][S.idx[J[p]]]) for p in PINS if J[p] != J[dj]}
        r = dict(pinned_moved_mm=mv, worst=max(mv.values()), worst_first_frame=max(first.values()), dragged_moved_mm=float(np.linalg.norm(o["P_after"][S.idx[J[dj]]] - P0[S.idx[J[dj]]]) * 1e3),
                 dragged_wanted_mm=float(np.linalg.norm(vec_) * 1e3), fk_vs_rig_at_press_mm=o["fk_vs_rig_at_press_mm"])
        out["rows"]["%s | drag %s" % (sname, dj)] = r
        print(TAG, "%-55s drag %-6s pinned worst %7.1f mm (first frame %6.1f)  dragged %6.1f/%5.1f  fk-vs-rig %6.1f" % (sname, dj, r["worst"], r["worst_first_frame"], r["dragged_moved_mm"], r["dragged_wanted_mm"], r["fk_vs_rig_at_press_mm"]), {k: round(v, 1) for k, v in mv.items() if v > 1}, flush=True)
RC.dumpj("pinframe_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
