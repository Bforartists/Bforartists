"""diagnosis for the keyed runs: (a) NLA case: what drives c_arm_fk.r after the tool keyed into a new action; (b) quat case: which frame changes 18 mm after a 0.1 mm drag at 16, and why"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
from t_keyed_build import *

build("nla"); ad = ob.animation_data
log("nla: action", ad.action, "tracks", len(ad.nla_tracks), "use_nla", ad.use_nla, "blend", ad.action_blend_type, "infl", ad.action_influence)
sc.frame_set(31); upd(); e31 = [round(math.degrees(v), 2) for v in PB["c_arm_fk.r"].rotation_euler]
sc.frame_set(16); upd(); drag_measure("hand", size_m=0.0001, key=True)
log("after: action", ad.action.name if ad.action else None, "slot", getattr(ad, "action_slot", None), "blend", ad.action_blend_type, "nfc", len(fcurves()))
for fc in fcurves():
    if 'c_arm_fk.r' in fc.data_path and 'rotation' in fc.data_path: log("  curve", fc.data_path, fc.array_index, [tuple(round(x, 4) for x in k.co) for k in fc.keyframe_points])
sc.frame_set(31); upd(); log("c_arm_fk.r euler at 31 before", e31, "after", [round(math.degrees(v), 2) for v in PB["c_arm_fk.r"].rotation_euler])

for case in ("quat",):
    build(case); before = sweep(FR)
    build(case); sc.frame_set(16); upd()
    q0 = {c: tuple(PB[c].rotation_quaternion) for c in ("c_arm_fk.r", "c_head.x", BODY)}
    drag_measure("hand", size_m=0.0001, key=True)
    q1 = {c: tuple(PB[c].rotation_quaternion) for c in ("c_arm_fk.r", "c_head.x", BODY)}
    for c in q0: log(case, c, "quat at 16 before", [round(x, 4) for x in q0[c]], "|q|=%.4f" % Vector(q0[c]).length, "after", [round(x, 4) for x in q1[c]], "|q|=%.4f" % Vector(q1[c]).length)
    after = sweep(FR)
    per = [(a["f"], round(mm(a["mesh"], b["mesh"]), 3)) for a, b in zip(before, after)]; log(case, "per frame mesh", per)
    fw = max(per, key=lambda x: x[1])[0]
    a = [x for x in before if x["f"] == fw][0]; b = [x for x in after if x["f"] == fw][0]
    d = sorted(((rot_deg(a["M"][n], b["M"][n]), n) for n in a["M"]), reverse=True)[:6]; log("frame", fw, "largest control turns", d)
    for c in ("c_arm_fk.r", "c_head.x", BODY):
        fcs = [fc for fc in fcurves() if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % c]
        log(c, "keys", [[(round(k.co[0], 1), round(k.co[1], 4)) for k in fc.keyframe_points] for fc in sorted(fcs, key=lambda f: f.array_index)])
    # the same frame, before: is it a skinning singularity? hand edit of 0.01 deg on the arm at that frame
    build(case); sc.frame_set(fw); upd(); m0 = mesh(); p = PB["c_arm_fk.r"]; p.rotation_quaternion = p.rotation_quaternion @ Quaternion((1, 0, 0), math.radians(0.01)); upd()
    log("hand edit 0.01 deg on c_arm_fk.r at frame", fw, ": mesh %.3f mm" % mm(m0, mesh()))
    build(case); sc.frame_set(fw); upd(); m0 = mesh(); p = PB["c_arm_fk.r"]; p.rotation_quaternion = p.rotation_quaternion @ Quaternion((1, 0, 0), math.radians(-0.01)); upd()
    log("hand edit -0.01 deg on c_arm_fk.r at frame", fw, ": mesh %.3f mm" % mm(m0, mesh()))
