"""C3 lamp with a hand-supplied hinge description (axis = world x, both joints), against the generated ball description. In-plane and off-plane targets."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json, math
cfg = sj.CFG["C3"]
arm = [o for o in pl.bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in pl.bpy.data.objects if o.type == 'MESH']
m, g = pl.auto_map(arm, meshes, "C3")
m["joints"]["arm1"]["kind"] = "hinge"; m["joints"]["arm1"]["hinge"] = dict(axis=[1.0, 0.0, 0.0], range_rad=[-1.5, 1.5])
m["joints"]["arm2"]["kind"] = "hinge"; m["joints"]["arm2"]["hinge"] = dict(axis=[1.0, 0.0, 0.0], child="arm2.tip", bend_deg=[0, 150])
path = pl.W + "results/maps/C3_hinge_by_hand.json"; json.dump(m, open(path, "w"), indent=1)
R = pl.PlainRig(path, pl.W + "tmp"); solver = sj.setup(R, cfg); S = R.S
Ps = S.P0[S.idx["arm1"]]; rng = np.random.default_rng(2); res = {"in_plane": [], "off_plane": []}
def unit(v): return v / np.linalg.norm(v)
for k in range(8):
    r_ = float(rng.uniform(0.35, 0.65)); a_ = float(rng.uniform(0.2, 2.6)); inplane = Ps + np.array([0, r_ * math.cos(a_), r_ * math.sin(a_)])
    pl.reset(R); rr = pl.drag(R, solver, R.rest_pose(), S.idx["arm2.tip"], inplane, cfg["anchor"]); res["in_plane"].append(rr["rig_miss_mm"])
    off = inplane + np.array([float(rng.choice([-1, 1]) * rng.uniform(0.08, 0.2)), 0, 0])
    pl.reset(R); rr = pl.drag(R, solver, R.rest_pose(), S.idx["arm2.tip"], off, cfg["anchor"]); res["off_plane"].append(rr["rig_miss_mm"])
    res.setdefault("off_plane_x_mm", []).append(float((off - inplane)[0] * 1e3))
res["note"] = "hinge axis, ranges and the choice of kind were typed by hand"
pl.dump(pl.W + "results/t7b_lamp_hinge.json", res)
print("C3 hinge by hand: in-plane miss", [round(x, 1) for x in res["in_plane"]], "off-plane miss", [round(x, 1) for x in res["off_plane"]], "x offsets", [round(x) for x in res["off_plane_x_mm"]])
