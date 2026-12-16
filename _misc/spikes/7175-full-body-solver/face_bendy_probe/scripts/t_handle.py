"""handle bones and stretch: bforartists -b bendy_arm_free.blend (or bendy_arm.blend) --python t_handle.py -- <which> <outdir>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, json, math
import fb, bm
from fb import C
which, OUT = sys.argv[sys.argv.index("--") + 1:][:2]; os.makedirs(OUT, exist_ok=True)
arm = fb.arm_obj(); mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]; deform = [b.name for b in arm.data.bones if b.use_deform]
m = fb.make_map(subject=which); R = fb.start(m, "h_" + which); S = R.S; RES = dict(joints=list(S.names), handle_bones_in_map=[n for n in ("h_sh", "h_el", "h_wr") if n in S.idx or n in m.get("fk", {})])
def evald():
    dg = bpy.context.evaluated_depsgraph_get(); ae = arm.evaluated_get(dg); return {b: (ae.pose.bones[b].length) for b in deform}
RES["bone_length_rest"] = evald()
# 1. move the handle by hand (what an animator does), see what the tool's skeleton and the mesh say
fb.reset(); e0 = bm.evaluated_mesh(mesh); P0 = R.to_world(R.joint_world()[0]).copy()
pb = arm.pose.bones["h_el"]; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, math.radians(35), 0); bpy.context.view_layer.update(); R.rebind(); bpy.context.view_layer.update()
e1 = bm.evaluated_mesh(mesh); P1 = R.to_world(R.joint_world()[0]).copy()
RES["handle_rotated_35deg"] = dict(mesh_moved_max_mm=float(np.linalg.norm(e1 - e0, axis=1).max() * 1e3), mesh_moved_p95_mm=float(np.percentile(np.linalg.norm(e1 - e0, axis=1), 95) * 1e3), puppet_joints_moved_max_mm=float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3))
# the tool's next skin drag at the (now displaced) mesh: does it follow?
v = bm.pick_vertex(mesh, arm, "fore" if "fore" in deform else deform[-1], 0.5); r = bm.skin_drag(v, mesh, (0, 0, 0.1), n=20)
RES["skin_drag_after_handle_edit"] = dict(hit=r.get("hit_ok"), miss_mm=r.get("miss_mm"), joint=r.get("joint"), moved=r.get("mesh_moved_mm"))
# 2. stretch: after tool drags, length of the deform bones vs rest
fb.reset()
for jn, off in (("upper.tip", (-0.05, 0, 0.1)), ("fore.tip", (-0.1, 0, 0.2))):
    if jn not in S.idx: continue
    fb.reset(); r = fb.drag_joint(jn, off, n=20); RES["after_drag_" + jn] = dict(miss_mm=r["miss_mm"], bone_length_now=evald(), bone_length_ratio={k: round(v / RES["bone_length_rest"][k], 3) for k, v in evald().items()})
fb.jd(os.path.join(OUT, "handle_%s.json" % which), RES); print(json.dumps(RES, indent=1, default=str)[:2500])
