"""Where does the skinned puppet differ from the rig's mesh once the joints fit (spine1 map)? Worst vertices and their vertex groups."""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *
me_ob = bpy.data.objects[R.map["meshes"][0]]; gname = {g.index: g.name for g in me_ob.vertex_groups}
zero(); sp = pp.SkinProbe(R); sp.set_rest()
out = {}
for name, size in (("crouch", 1.0), ("reach", 1.0), ("twist", 1.0)):
    zero(); pose = pp.solve_drag(R, SLV, R.scenario(name, size))[0]; R.fit(pose, "fk")
    dist, ang = R.shift(pose)
    x = sp.coords(); y = sp.skinned(pose); e = np.linalg.norm(y[0] - x[0], axis=1) * 1e3
    worst = np.argsort(-e)[:12]; rows = []
    for v in worst:
        gs = sorted([(gname[g.group], round(g.weight, 2)) for g in me_ob.data.vertices[int(v)].groups], key=lambda t: -t[1])[:3]
        rows.append((int(v), round(float(e[v]), 1), gs))
    # share of the error from vertices with weight on bones that are not plain followers (eyes, eyelids, jaw ...)
    out[name] = dict(joint_max_mm=float(dist.max() * 1e3), mesh_max=float(e.max()), p95=float(np.percentile(e, 95)), worst=rows)
    log(name, "joint max %.3f mm, mesh max %.1f p95 %.1f" % (dist.max() * 1e3, e.max(), np.percentile(e, 95)))
    for r in rows[:8]: log("   ", r)
# the eye and face bones: constraints and targets
for b in ("rot_eye_L", "subeyes", "def_eyelids_UP_L.002", "def_jaw_L.001"):
    if b in PB: log("BONE", b, ob.data.bones[b].parent.name if ob.data.bones[b].parent else None, [(c.type, getattr(c, "subtarget", ""), round(c.influence, 2)) for c in PB[b].constraints][:4], "deform", ob.data.bones[b].use_deform)
dump("diag_mesh.json", out)
