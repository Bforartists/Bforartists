"""Review test 4b: Euler bones, no channel past 180 deg. The user keys rest at frame 1 and a pose at frame 21 whose MIDDLE Euler angle is past 90 deg
(typed or made with R). The tool touches one joint at frame 21 and the controls are keyed again. In-between mesh error against the user's keys.
usage: -- <A|C1|C2>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
S_ = args()[0]
prep("eul")
R, m = build("%s_eulmid" % S_); S = R.S; ix = S.idx; sc = bpy.context.scene; pbs = R.ob.pose.bones
controls = [it[0] for it in R.plan("fk")]
solver = R.make_solver()
cases = {"A": [(AJ("LeftArm"), (0, 100, 0)), (AJ("LeftArm"), (30, 100, 20)), (AJ("LeftForeArm"), (0, 95, 0)), (AJ("Spine"), (10, 120, 0)), (AJ("Head"), (20, 91, 0))],
         "C1": [("fore", (0, 100, 0)), ("fore", (40, 100, 10)), ("upper", (0, 135, 0))],
         "C2": [("tail3", (0, 100, 0)), ("tail1", (20, 110, 30))]}[S_]
tj = {"A": AJ("RightHand") + ".tip", "C1": "hand.tip", "C2": "tail6.tip"}[S_]
rows = []
for bone, deg in cases:
    zero_pose(R)
    if R.ob.animation_data: R.clear_animation()
    sc.frame_set(1); R.key_controls(controls, 1, switch_props=False)
    sc.frame_set(21); pbs[bone].rotation_euler = Euler([math.radians(x) for x in deg], 'XYZ'); upd(); R.key_controls(controls, 21, switch_props=False)
    want = []
    for fr in range(1, 22): sc.frame_set(fr); want.append(MESH())
    sc.frame_set(21); before = tuple(round(math.degrees(x), 1) for x in pbs[bone].rotation_euler)
    touch(R, solver, ix[tj], [])
    after = tuple(round(math.degrees(x), 1) for x in pbs[bone].rotation_euler)
    at21 = mm(MESH(), want[20]); R.key_controls(controls, 21, switch_props=False)
    got = []
    for fr in range(1, 22): sc.frame_set(fr); got.append(MESH())
    d = [mm(g, w) for g, w in zip(got, want)]
    rows.append(dict(bone=bone, user_euler_deg=deg, channel_before_deg=before, channel_after_touch_deg=after, touch_change_at_frame_mm=at21, inbetween_error_max_mm=max(d[1:20]), by_frame_mm=d))
    print("EULMID", S_, bone, "user", before, "-> after touch", after, "| at frame %.4f mm | in-between error max %.1f mm" % (at21, max(d[1:20])))
dump(RV + "out/s4b_euler_mid_%s.json" % S_, rows)
