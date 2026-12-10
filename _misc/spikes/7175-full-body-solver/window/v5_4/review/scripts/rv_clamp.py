"""review test C: starts outside the map's joint limits (hand edits: arm far back, head turned 80 deg, deep crouch), then touch / small drag / large drag, v5.3 vs v5.4 window code.
What does the solver do when it starts from an unclamped pose outside its limits: jump on the first move, limits violated, slow pull back? Does a touch still write nothing?
bforartists -b --factory-startup <copy.blend> --python rv_clamp.py -- <code dir> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Matrix, Vector
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = RC.init(CODE, KIND, OUT); C, R, S, J = G["C"], G["R"], G["S"], G["J"]

if KIND == "rigify":
    CT = dict(uarm_R="upper_arm_fk.R", farm_R="forearm_fk.R", thigh_L="thigh_fk.L", thigh_R="thigh_fk.R", shin_L="shin_fk.L", shin_R="shin_fk.R", head="head", neck="neck", body="torso")
    JN = dict(uarm_R="uarm_R", farm_R="farm_R", thigh_L="thigh_L", thigh_R="thigh_R", shin_L="shin_L", shin_R="shin_R", head="head", neck="neck", knee_L="shin_L", foot_L="foot_L", hand_R="hand_R", hand_L="hand_L", hips="hips")
else:
    CT = dict(uarm_R="mixamorig:RightArm", farm_R="mixamorig:RightForeArm", thigh_L="mixamorig:LeftUpLeg", thigh_R="mixamorig:RightUpLeg", shin_L="mixamorig:LeftLeg", shin_R="mixamorig:RightLeg", head="mixamorig:Head", neck="mixamorig:Neck", body="mixamorig:Hips")
    JN = dict(uarm_R="mixamorig:RightArm", farm_R="mixamorig:RightForeArm", thigh_L="mixamorig:LeftUpLeg", thigh_R="mixamorig:RightUpLeg", shin_L="mixamorig:LeftLeg", shin_R="mixamorig:RightLeg", head="mixamorig:Head", neck="mixamorig:Neck",
              knee_L="mixamorig:LeftLeg", foot_L="mixamorig:LeftFoot", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", hips="mixamorig:Hips")
print("missing controls:", [c for c in CT.values() if c not in R.pb], "missing joints:", [j for j in JN.values() if j not in S.idx])
Mo = np.array(R.ob.matrix_world)[:3, :3]


def reset():
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()


def rot(ctrl, world_axis, deg):
    pb = R.pb[ctrl]; Ml = np.array(R.ob.data.bones[ctrl].matrix_local)[:3, :3]
    # axis in the bone's own rest frame (the parents are near rest in these starts, or turn about the same axis)
    PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    base = PM @ np.linalg.inv(B)                                     # armature-space frame of the basis
    a = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); R.vl.update()


def move(ctrl, world_vec):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    loc_dir = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float)
    pb.location = tuple(np.array(pb.location) + loc_dir * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); R.vl.update()


def jw(jn): return RC.rigP_world()[S.idx[jn]]


def viol_now():
    p = R.read_pose(clamp=False)[0]; rv = p.rv; cl = S.clamp(rv.copy()); v = np.degrees(np.linalg.norm(rv - cl, axis=1)); return float(v.max()), S.names[int(v.argmax())]


def start_arm_back():
    best = None
    for sgn in (1, -1):
        reset(); rot(CT["uarm_R"], R.lat, sgn * 115.0); v = viol_now()
        if best is None or v[0] > best[0]: best = (v[0], sgn)
    reset(); rot(CT["uarm_R"], R.lat, best[1] * 115.0)


def start_head():
    reset(); rot(CT["neck"], R.up, 30.0); rot(CT["head"], R.up, 80.0)


def start_crouch():
    best = None
    for sgn in (1, -1):
        reset(); k0 = jw(JN["knee_L"]) @ R.fwd; rot(CT["thigh_L"], R.lat, sgn * 30.0); k1 = jw(JN["knee_L"]) @ R.fwd
        if k1 > k0: best = sgn
    th = best if best else 1
    reset(); move(CT["body"], -R.up * 0.42)
    for side in ("L", "R"):
        rot(CT["thigh_" + side], R.lat, th * 125.0)
    for side in ("L", "R"):
        f0 = jw(JN["foot_L"]) @ R.fwd
        rot(CT["shin_" + side], R.lat, -th * 160.0)


STARTS = dict(arm_far_back=start_arm_back, head_turned_80=start_head, deep_crouch=start_crouch)
CASES = [("touch", "hand_L", None, 0.0), ("small 10 mm", "hand_L", "up", 0.010), ("large 200 mm", "hand_L", "up", 0.20)]
out = dict(kind=KIND, code=CODE, v54=G["V54"], starts={})
for sname, fn in STARTS.items():
    fn(); R.rebind(); viol0 = viol_now()
    P_rig = RC.rigP_world(); pc = R.read_pose(clamp=True)[0]; pu = R.read_pose(clamp=False)[0]
    srow = dict(start_violation_deg=viol0[0], start_violation_joint=viol0[1], fk_clamped_vs_rig_mm=float(np.linalg.norm(R.to_world(pc.P) - P_rig, axis=1).max() * 1e3),
                fk_unclamped_vs_rig_mm=float(np.linalg.norm(R.to_world(pu.P) - P_rig, axis=1).max() * 1e3), cases={})
    snap_start = C.snap_all(); ch_start = RC.channels()
    for cname, jkey, dname, dist in CASES + [("feet pinned, hips 100 mm down", "hips", "down", 0.10)]:
        C.restore_all(snap_start); C.mem = None; C.pins = {}; C.dirty = True; R.rebind()
        if cname.startswith("feet"):
            C.toggle(JN["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC")
        ch0 = RC.channels(); P0 = RC.rigP_world()
        tot = RC.vec(dname, dist) if dname else np.zeros(3)
        o = RC.drag(JN[jkey] if jkey in JN else J[jkey], tot, n=12 if dist > 0 else 2)
        ch1 = RC.channels(); P1 = RC.rigP_world(); jd = S.idx[JN[jkey] if jkey in JN else J[jkey]]
        others = [i for i in range(S.N) if i != jd and not S.anc[i, jd] and not S.anc[jd, i]] if hasattr(S, "anc") else [i for i in range(S.N) if i != jd]
        fs = o["first_step_mm"]; mv = np.linalg.norm(P1 - P0, axis=1) * 1e3
        r = dict(first_step_max_mm=float(fs.max()), first_step_joint=S.names[int(fs.argmax())], first_step_max_unrelated_mm=float(fs[others].max()) if others else 0.0,
                 first_step_unrelated_joint=S.names[others[int(np.argmax(fs[others]))]] if others else None,
                 total_move_unrelated_mm=float(mv[others].max()) if others else 0.0, total_move_unrelated_joint=S.names[others[int(np.argmax(mv[others]))]] if others else None,
                 dragged_joint_move_mm=float(mv[jd]), max_frame_unrelated_mm=float(o["steps"][:, others].max()) if others else 0.0,
                 frame_of_max_unrelated=int(np.argmax(o["steps"][:, others].max(1))) if others else None, n_frames=int(o["steps"].shape[0]),
                 dragged_per_frame_mm=[round(float(x), 1) for x in o["steps"][:, jd]], channels_changed_abs=float(np.abs(ch1 - ch0).max()), viol_first_step_deg=o["viol_deg"][0] if o["viol_deg"] else None,
                 viol_max_during_deg=max(o["viol_deg"]) if o["viol_deg"] else None, viol_after_release_deg=viol_now()[0], fk_vs_rig_at_press_mm=o["fk_vs_rig_at_press_mm"])
        if cname.startswith("feet"):
            r["foot_L_moved_mm"] = float(mv[S.idx[JN["foot_L"]]]); r["foot_R_moved_mm"] = float(mv[S.idx[J["foot_R"]]])
            r["foot_first_step_mm"] = float(max(fs[S.idx[JN["foot_L"]]], fs[S.idx[J["foot_R"]]]))
        srow["cases"][cname] = r
    out["starts"][sname] = srow
    print(TAG, sname, json.dumps({k: v for k, v in srow.items() if k != "cases"}), flush=True)
    for cn, r in srow["cases"].items(): print("   ", cn, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
RC.dumpj("clamp_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
