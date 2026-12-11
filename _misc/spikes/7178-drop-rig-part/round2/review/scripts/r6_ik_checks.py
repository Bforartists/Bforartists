"""R6: (a) the #7179 operators with the review's poses on the stand's own left arm (built in round #7179 from the reference rig), to
tell an IK limit from a defect of the new part; (b) IK bend direction: the part's IK hand moved toward the shoulder, the elbow's
displacement perpendicular to the shoulder-wrist line, in the body's terms (+Y = backward, the character faces -Y), for arms built by
the release path on several bodies.  -- <case stand_left | build <subject>>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_build import *
A = args()
res = dict(case=A)


def bend_perp(rig, suf, frac=0.35):
    pb = rig.pose.bones
    sh, wr = rig.data.bones["DEF-upper_arm" + suf].head_local, rig.data.bones["DEF-hand" + suf].head_local
    el0 = rig.data.bones["DEF-forearm" + suf].head_local.copy()
    a = (wr - sh).normalized()
    off = (el0 - sh) - a * (el0 - sh).dot(a)
    IKH = pb["ik_hand" + suf]
    M0 = IKH.matrix.copy()
    IKH.matrix = Matrix.Translation((sh - wr) * frac) @ M0
    rig.update_tag(); bpy.context.view_layer.update()
    el1 = pb["DEF-forearm" + suf].head.copy()
    IKH.matrix = M0
    rig.update_tag(); bpy.context.view_layer.update()
    v = el1 - el0
    p = v - a * v.dot(a)
    R = rig.matrix_world.to_3x3().normalized()
    pw = (R @ p).normalized()
    return dict(perp_dir_world=[round(x, 3) for x in pw], perp_mm=round(p.length * 1000, 1), backward_component=round(pw.y, 3),
                rest_elbow_off_line_mm=round(off.length * 1000, 2))


if A[0] == "stand_left":
    rig = bpy.data.objects["Arm"]
    res["left_arm_bend"] = bend_perp(rig, ".L")
    res["ops_7179_left_arm"] = run_7179(rig, ".L")
else:
    subject = A[1]
    NAMES = {"biped_light": "BIPED Light", "biped_heavy": "BIPED Heavy", "body_female_stylized": "GEO-body_female_stylized", "body_male_stylized": "GEO-body_male_stylized"}
    body = bpy.data.objects[NAMES[subject]]
    R = json.load(open(os.path.join(RV, "tmp", "refs_%s.json" % subject)))
    MB = body.matrix_world
    defn = definition()
    out = []
    for side in "LR":
        J = {k: MB @ Vector(v) for k, v in R[side].items() if v}
        for vname, az, el in (("front", 0, 0), ("top", 0, 89.9), ("turn30", 30 if side == "L" else -30, 0)):
            cam = PixCam(MB @ Vector((0, 0, 0.9)), az, el, "persp", 5.0)
            st, rep = release(cam.px_of((J["shoulder"] + J["elbow"]) / 2), cam, defn)
            if rep is None:
                out.append(dict(side=side, view=vname, built=False, reason=st.get("reason"))); continue
            rig = bpy.data.objects[rep["armature"]]
            b = bend_perp(rig, rep["suffix"])
            b.update(side=side, view=vname, bends=len(st["tube"]["bends"]))
            out.append(b)
            drop.remove_last_built()
    res["builds"] = out
write_json("r6_%s.json" % "_".join(A), res)
print("R6", json.dumps(res)[:3000])
