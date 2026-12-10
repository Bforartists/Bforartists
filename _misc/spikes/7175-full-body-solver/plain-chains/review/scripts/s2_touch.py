"""Review test 2: touch (press, no movement, release) on every joint from start poses made with R, G and S as a user does.
usage: -- <A|C1|C2> <variant: base|strict|eul|s2|s001|imp|nuz|nux>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
S_, V_ = args()[:2]
f = prep(V_)
R, m = build("%s_%s_touch" % (S_, V_), merged=(V_ != "strict")); S = R.S; ix = S.idx; pb = R.ob.pose.bones
ws = world_scale(R)
def G(b, v): g_key(R, b, np.array(v, float) * ws)
if S_ == "A":
    for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
    R.map["pins"]["orient"] = list(FEET_ORIENT); anchor = ["footL", "footR"]
    a = AJ
    def a1(): r_key(pb[a("LeftArm")], 2, -60); r_key(pb[a("LeftForeArm")], 0, 80); r_key(pb[a("Spine1")], 1, 25); r_key(pb[a("Head")], 0, -20)
    def a2(): r_key(pb[a("Hips")], 1, 45); G(a("Hips"), (0.10, -0.20, -0.15))
    def a3(): r_key(pb[a("Hips")], 1, 170); G(a("Hips"), (0.3, 0.3, 0.0))
    def a4(): G(a("LeftShoulder"), (0, 0, 0.04))
    def a5(): G(a("Head"), (0, -0.03, 0)); G(a("LeftHand"), (0.0, 0.0, 0.02))
    def a6(): r_key(pb[a("LeftUpLeg")], 0, 60); r_key(pb[a("LeftLeg")], 0, -90); r_key(pb[a("RightUpLeg")], 0, -20)
    def a7(): pb[a("Spine2")].scale = (1.15, 1.15, 1.15); pb[a("Head")].scale = (1.3, 1.3, 1.3)
    def a8(): a1(); a2(); a4(); a6()
    def a9(): r_key(pb[a("Hips")], 0, 30); G(a("Hips"), (0, 0, -0.2))
    def a10(): r_key(pb[a("LeftArm")], 0, 100); r_key(pb[a("LeftForeArm")], 2, 100)    # middle Euler axis past 90 on a user pose
    starts = [("rest", lambda: None), ("arm bent, spine twisted, head down (R)", a1), ("root turned 45 deg and moved 269 mm", a2),
              ("root turned 170 deg and moved 424 mm", a3), ("shoulder shrug: unconnected bone moved 40 mm (G)", a4),
              ("head moved 30 mm and hand moved 20 mm (G)", a5), ("kneel: legs rotated 60/-90/-20 (R)", a6), ("chest scaled 1.15, head 1.3 (S)", a7),
              ("all of arm, root, shrug, kneel", a8), ("root leaned 30 deg and lowered 200 mm", a9), ("arm turned 100 deg about two axes", a10)]
else:
    base = {"C1": "upper", "C2": "tail1"}[S_]; R.map["pins"]["parts"]["base"] = [base]; anchor = ["base"]
    if S_ == "C1":
        def c1(): r_key(pb["upper"], 2, 50); G("upper", (0.03, -0.04, 0))
        def c2(): r_key(pb["fore"], 0, 70); r_key(pb["hand"], 1, 40)
        def c3(): r_key(pb["upper"], 1, 120); r_key(pb["fore"], 2, 90)
        def c4(): c1(); c2(); c3()
        def c5(): pb["hand"].scale = (1.2, 1.2, 1.2); r_key(pb["fore"], 2, 30)
        def c6(): r_key(pb["upper"], 2, 200)
        starts = [("rest", lambda: None), ("root turned 50 deg and moved 50 mm", c1), ("elbow 70 deg, wrist twist 40 deg", c2), ("root twist 120 deg, elbow 90", c3),
                  ("all three", c4), ("hand scaled 1.2, elbow 30", c5), ("root turned 200 deg", c6)]
    else:
        def d1():
            for i in range(1, 7): r_key(pb["tail%d" % i], 0, 25)
        def d2(): r_key(pb["tail1"], 2, 30); G("tail1", (0.05, 0, 0))
        def d3(): r_key(pb["tail3"], 1, 90); r_key(pb["tail5"], 2, -60)
        def d4(): r_key(pb["tail1"], 2, 200)
        starts = [("rest", lambda: None), ("curl 25 deg per bone", d1), ("root turned 30 and moved 50 mm", d2), ("twist 90 in the middle, side bend", d3), ("root turned 200 deg", d4)]
solver = R.make_solver()
rows = []
for label, fn in starts:
    zero_pose(R); fn(); upd()
    sn = snap(R); mesh0 = MESH(); J0 = J(R)
    for pinned in ([], anchor):
        worst = 0.0; wj = None; jworst = 0.0; per = []; chan = {}
        for j in range(S.N):
            restore(R, sn)
            try: touch(R, solver, j, pinned)
            except Exception as ex: rows.append(dict(start=label, pinned=pinned, error=repr(ex))); print("ERR", label, repr(ex)); break
            d = mm(MESH(), mesh0); per.append(d)
            if d > worst: worst, wj = d, S.names[j]
            jworst = max(jworst, mm(J(R), J0))
            if j == S.N - 1 or d >= worst:
                after = snap(R)
                ch = {}
                for n in sn:
                    l0, q0, e0, aa0, s0 = sn[n]; l1, q1, e1, aa1, s1 = after[n]
                    dl = float(np.linalg.norm(np.subtract(l1, l0)) * 1e3)
                    de = float(np.abs(np.subtract(e1, e0)).max()); dq = float(min(np.abs(np.subtract(q1, q0)).max(), np.abs(np.add(q1, q0)).max()))
                    if dl > 0.01 or de > 1e-4 or dq > 1e-4: ch[n] = dict(loc_change_mm=round(dl, 3), euler_change_rad=round(de, 4), quat_change=round(dq, 5), loc_after=tuple(round(x, 5) for x in l1))
                chan = ch
        else:
            rows.append(dict(start=label, pinned=pinned, worst_mesh_mm=worst, worst_joint=wj, median_mesh_mm=float(np.median(per)), worst_joint_move_mm=jworst,
                             channels_changed_at_worst=chan))
            print("%s %s | %-52s pins %-14s | worst mesh %8.3f mm (joint %s) median %.4f | channels changed: %s" % (S_, V_, label, ",".join(pinned) or "none", worst, wj, np.median(per),
                  ", ".join("%s(loc %.1f mm, eul %.2f, q %.3f)" % (k.replace("mixamorig:", ""), v["loc_change_mm"], v["euler_change_rad"], v["quat_change"]) for k, v in list(chan.items())[:4])))
dump(RV + "out/s2_touch_%s_%s.json" % (S_, V_), dict(subject=S_, variant=V_, world_scale=ws, rows=rows))
ok = [r for r in rows if "error" not in r]
print("SUMMARY", S_, V_, "worst %.3f mm over %d start/pin cases, errors %d" % (max(r["worst_mesh_mm"] for r in ok) if ok else -1, len(ok), len(rows) - len(ok)))
