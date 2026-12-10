"""Review test 7: does a pinned foot stay planted between keyed poses (no IK on the rig)? Slip = largest distance of a pinned foot joint from its
frame-1 place, over the in-between frames. Also: how dense must the tool's keys be to keep the slip small. usage: <A.blend> -- <base|eul>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
V_ = args()[0]
prep(V_)
R, m = build("A_%s_slip" % V_); S = R.S; ix = S.idx; sc = bpy.context.scene
for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
R.map["pins"]["orient"] = list(FEET_ORIENT)
solver = R.make_solver(); controls = [it[0] for it in R.plan("fk")]
sc.frame_start, sc.frame_end = 1, 21
H = ix[AJ("Hips")]; RH = ix[AJ("RightHand") + ".tip"]
def slip(js):
    ref = None; per = []
    for fr in range(1, 22):
        sc.frame_set(fr); P = J(R)[js]
        if ref is None: ref = P.copy()
        per.append(float(np.linalg.norm(P - ref, axis=1).max() * 1e3))
    return per
def run(label, pinned, first, hip_move, spacing=20):
    zero_pose(R)
    if R.ob.animation_data: R.clear_animation()
    sc.frame_set(1)
    if first: drag(R, solver, RH, np.array(first), pinned)
    R.key_controls(controls, 1, switch_props=False)
    h0 = J(R)[H].copy(); P1 = J(R)
    for fr in range(1 + spacing, 22, spacing):
        sc.frame_set(fr)   # the pose here is the interpolation of the keys so far; the tool reads it, as a user's next drag would
        frac = (fr - 1) / 20.0
        drag(R, solver, H, h0 + frac * np.array(hip_move), pinned)
        R.key_controls(controls, fr, switch_props=False)
    js = [ix[j] for pid in pinned for j in FEET[pid]]
    per = slip(js)
    sc.frame_set(21); P21 = J(R)
    row = dict(case=label, pinned=pinned, key_spacing_frames=spacing, slip_by_frame_mm=per, slip_inbetween_max_mm=max(per[1:20]), slip_at_last_key_mm=per[20],
               pose_change_max_joint_mm=mm(P21, P1), hips_move_mm=float(np.linalg.norm(hip_move) * 1e3))
    print("SLIP", V_, label, "spacing %2d" % spacing, "| in-between slip max %.2f mm (frame %d) | at key 21 %.3f | pose change %.0f mm" % (
        row["slip_inbetween_max_mm"], int(np.argmax(per[1:20])) + 2, per[20], row["pose_change_max_joint_mm"]))
    return row
rows = []
rows.append(run("one foot pinned, right hand drag at f1, hips (0.03,-0.04,-0.10) m at f21", ["footL"], (-0.45, -0.30, 1.20), (0.03, -0.04, -0.10)))
rows.append(run("one foot pinned, right hand drag at f1, hips down 0.287 m at f21", ["footL"], (-0.45, -0.30, 1.20), (0.0, 0.0, -0.287)))
for sp in (20, 10, 5, 2, 1):
    rows.append(run("both feet pinned, rest at f1, crouch hips (0,-0.05,-0.15) m", ["footL", "footR"], None, (0.0, -0.05, -0.15), spacing=sp))
for sp in (20, 10, 5, 2):
    rows.append(run("both feet pinned, rest at f1, deep crouch hips (0,-0.08,-0.30) m", ["footL", "footR"], None, (0.0, -0.08, -0.30), spacing=sp))
dump(RV + "out/s7_slip_%s.json" % V_, rows)
