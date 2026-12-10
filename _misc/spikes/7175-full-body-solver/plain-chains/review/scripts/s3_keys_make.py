"""Review test 3a: three poses made by dragging, keyed at frames 1, 11, 21 with the kit's key_controls; joints and mesh at frames 1..21 saved;
the blend is saved in review/blends for a reload in a fresh process (s3_keys_check.py). usage: -- <A|C1|C2> <variant base|eul>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
S_, V_ = args()[:2]
f = prep(V_)
R, m = build("%s_%s_keys" % (S_, V_)); S = R.S; ix = S.idx; sc = bpy.context.scene
if S_ == "A":
    for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
    R.map["pins"]["orient"] = list(FEET_ORIENT); pinned = ["footL", "footR"]
    drags = {1: [(AJ("LeftHand") + ".tip", (0.0, -0.13, 1.65))], 11: [(AJ("Hips"), (0.05, -0.10, 0.80))], 21: [(AJ("RightHand") + ".tip", (0.30, -0.25, 1.20)), (AJ("LeftHand") + ".tip", (0.4, -0.3, 1.0))]}
elif S_ == "C1":
    R.map["pins"]["parts"]["base"] = ["upper"]; pinned = ["base"]
    drags = {1: [("hand.tip", (0.3, -0.4, 1.6))], 11: [("hand.tip", (-0.2, -0.5, 1.3))], 21: [("hand.tip", (-0.5, 0.1, 1.5))]}
else:
    R.map["pins"]["parts"]["base"] = ["tail1"]; pinned = ["base"]
    drags = {1: [("tail6.tip", (0.4, 0.5, 1.3))], 11: [("tail6.tip", (-0.3, 0.6, 0.7))], 21: [("tail6.tip", (0.0, 0.3, 1.6))]}
solver = R.make_solver()
controls = [it[0] for it in R.plan("fk")]
sc.frame_start, sc.frame_end = 1, 21
zero_pose(R)
info = dict(subject=S_, variant=V_, keyed={})
for fr in (1, 11, 21):
    sc.frame_set(fr)
    for jn, t in drags[fr]:
        r = drag(R, solver, ix[jn], to_world(R, t, f), pinned)
        info["keyed"].setdefault(fr, []).append(dict(joint=jn, rig_miss_mm=r["miss"], puppet_vs_rig_mm=r["puppet_vs_rig"]))
    R.key_controls(controls, fr, switch_props=False)
Jf, Mf = [], []
for fr in range(1, 22):
    sc.frame_set(fr); Jf.append(J(R)); Mf.append(MESH())
Jf, Mf = np.array(Jf), np.array(Mf)
# quaternion sign flips and Euler jumps between neighbouring keys (what makes a part spin between keys)
flips = []
for p in R.ob.pose.bones:
    vals = []
    for fr in (1, 11, 21):
        sc.frame_set(fr)
        vals.append(np.array(p.rotation_quaternion) if p.rotation_mode == 'QUATERNION' else np.array(p.rotation_euler))
    for a_, b_, lab in ((vals[0], vals[1], "1-11"), (vals[1], vals[2], "11-21")):
        if p.rotation_mode == 'QUATERNION' and float(a_ @ b_) < 0: flips.append((p.name, lab, "quaternion dot %.3f" % float(a_ @ b_)))
        if p.rotation_mode != 'QUATERNION' and float(np.abs(b_ - a_).max()) > math.pi: flips.append((p.name, lab, "euler jump %.1f deg" % math.degrees(float(np.abs(b_ - a_).max()))))
step = [mm(Mf[i + 1], Mf[i]) for i in range(20)]
info["flips"] = flips; info["mesh_step_per_frame_mm"] = step; info["keys"] = R.count_keys()
np.savez(RV + "out/s3_keys_%s_%s.npz" % (S_, V_), Jf=Jf, Mf=Mf)
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=RV + "blends/rt_%s_%s.blend" % (S_, V_), check_existing=False, copy=True)
dump(RV + "out/s3_keys_make_%s_%s.json" % (S_, V_), info)
print("MADE", S_, V_, "keys", info["keys"], "| flips", flips, "| largest mesh step per frame %.1f mm (median %.1f)" % (max(step), float(np.median(step))),
      "| drags", [(k, [round(x["rig_miss_mm"], 2) for x in v]) for k, v in info["keyed"].items()])
