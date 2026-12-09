"""Review X2: claim 2 (IK fit error). Variants of the rig in memory (nothing saved):
  base         : as tested
  prop0        : the limb property IK_Stretch = 0 (Rigify's user-facing stretch switch; drives a Limit Distance)
  bone0        : ik_stretch = 0 on the bones of every IK chain (rig setting, not keyable by the animator)
  nostretch    : IK constraints use_stretch = False
Per case: worst joint, knee/elbow error split into in-plane (along the limb plane) and out of plane (pole), chain length ratio.
args: <out json>"""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp

OUT = sys.argv[sys.argv.index("--") + 1:][0]
R = pp.Rig(rv.MAP, os.path.join(HERE, "tmp")); S = R.S
solver = R.make_solver()
chain = rv.ik_chain_bones(R)
print("IK chain bones:", chain)
limb_parents = sorted(set(lm["switch"]["bone"] for lm in R.map["limbs"].values()))
orig_prop = {b: R.pb[b]["IK_Stretch"] for b in limb_parents if "IK_Stretch" in R.pb[b].keys()}
orig_ik = {b: R.pb[b].ik_stretch for b in chain}

def set_variant(v):
    for b, val in orig_prop.items(): R.pb[b]["IK_Stretch"] = 0.0 if v == "prop0" else val
    for b, val in orig_ik.items(): R.pb[b].ik_stretch = 0.0 if v == "bone0" else val
    for p in R.ob.pose.bones:
        for c in p.constraints:
            if c.type == 'IK': c.use_stretch = (v != "nostretch")
    R.update()

def limb_split(pose):
    P, _ = R.joint_world(); out = {}
    for ln, lm in R.map["limbs"].items():
        r, m, e = [S.idx[j] for j in lm["joints"][:3]]
        a = P[e] - P[r]; a /= np.linalg.norm(a)
        # puppet limb plane normal
        n = np.cross(pose.P[m] - pose.P[r], pose.P[e] - pose.P[m]); nn = np.linalg.norm(n)
        err = P[m] - pose.P[m]
        out[ln] = dict(mid_err_mm=float(np.linalg.norm(err) * 1e3),
                       out_of_plane_mm=float(abs(err @ n / nn) * 1e3) if nn > 1e-9 else None,
                       end_err_mm=float(np.linalg.norm(P[e] - pose.P[e]) * 1e3),
                       seg_ratio=[float(np.linalg.norm(P[m] - P[r]) / np.linalg.norm(S.P0[m] - S.P0[r])), float(np.linalg.norm(P[e] - P[m]) / np.linalg.norm(S.P0[e] - S.P0[m]))],
                       reach_ratio=float(np.linalg.norm(pose.P[e] - pose.P[r]) / (np.linalg.norm(S.P0[m] - S.P0[r]) + np.linalg.norm(S.P0[e] - S.P0[m]))))
    return out

rows = []
for variant in ("base", "prop0", "bone0", "nostretch"):
    for name in ["reach", "crouch", "step", "twist", "knee"]:
        for size in (0.25, 0.5, 1.0):
            set_variant(variant)
            R.reset_pose("ik"); sc = pp.scenario(R, name, size)
            pose, pins, ms, _ = pp.solve_drag(R, solver, sc)
            R.reset_pose("ik"); set_variant(variant)
            fit = R.fit(pose, "ik")
            mutes = {p.name: [(c.name, c.mute) for c in p.constraints if c.type == 'IK'] for p in R.ob.pose.bones if any(c.type == 'IK' for c in p.constraints)}
            dist, ang = R.shift(pose)
            ls = limb_split(pose)
            worst = int(np.argmax(dist))
            row = dict(variant=variant, pose=name, size=size, joint_max_mm=float(dist.max() * 1e3), worst=S.names[worst], updates=fit["updates"], settled=fit["settled"],
                       angle_max=float(max(ang[i] for i in range(S.N) if not S.is_end[i])), limbs=ls, ik_mutes=mutes if (name == "reach" and size == 0.25) else None)
            rows.append(row)
            wl = max(ls.items(), key=lambda kv: kv[1]["mid_err_mm"])
            print("X2 %-9s %-6s %.2f | joint max %6.2f mm (%s) ang %.1f upd %d settled %s | worst limb %s mid %.1f out-of-plane %s end %.2f ratio %s reach %.3f" % (
                variant, name, size, row["joint_max_mm"], row["worst"], row["angle_max"], fit["updates"], fit["settled"], wl[0], wl[1]["mid_err_mm"],
                None if wl[1]["out_of_plane_mm"] is None else round(wl[1]["out_of_plane_mm"], 2), wl[1]["end_err_mm"], [round(x, 4) for x in wl[1]["seg_ratio"]], wl[1]["reach_ratio"]), flush=True)
            if row["ik_mutes"]: print("   IK constraint mutes in ik mode:", row["ik_mutes"])
set_variant("base")
rv.dump(OUT, dict(rows=rows, chain=chain))
