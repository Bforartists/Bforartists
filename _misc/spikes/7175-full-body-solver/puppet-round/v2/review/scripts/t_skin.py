"""R5: the mesh skinned (linear blend) on the puppet joints with its own vertex weights, against the mesh the rig deforms to after the fit.
My own skinning code. Poses of my own (lateral, upward, head, hips sideways), FK and IK (stretch as found and off)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
R = rvc.rig(); S = R.S; H = R.height; ob = bpy.data.objects[R.map["meshes"][0]]

# weights per puppet joint, from the vertex groups, through the map's mesh_follow
me = ob.data; nv = len(me.vertices); gname = {g.index: g.name for g in ob.vertex_groups}
Wv = np.zeros((nv, S.N)); other = 0.0
for v in me.vertices:
    for g in v.groups:
        b = gname[g.group]
        if b in R.map["mesh_follow"]: Wv[v.index, S.idx[R.map["mesh_follow"][b]]] += g.weight
        elif ob.data and b in R.ob.data.bones and R.ob.data.bones[b].use_deform: other += g.weight
s = Wv.sum(1); ok = s > 1e-9; Wv[ok] /= s[ok, None]
R.clear_animation(); R.reset_pose(None); x0 = rvc.mesh_points(R)
assert len(x0) == nv, "evaluated mesh has another vertex count"
P0 = S.P0


def lbs(pose):
    y = np.zeros_like(x0)
    for j in range(S.N):
        w = Wv[:, j]
        if not w.any(): continue
        y += w[:, None] * ((x0 - P0[j]) @ pose.W[j].T + pose.P[j])
    y[~ok] = x0[~ok]; return y


slv = R.make_solver(); res = {}
drags = {
    "hand_R lateral out 0.15H": ("hand_R", R.lat * -0.15 * H), "hand_L up 0.2H": ("hand_L", R.up * 0.2 * H),
    "hand_R across body 0.3H": ("hand_R", R.lat * 0.3 * H + R.fwd * 0.1 * H), "foot_R sideways 0.1H": ("foot_R", R.lat * -0.1 * H + R.up * 0.03 * H),
    "hips sideways 0.06H": ("hips", R.lat * 0.06 * H), "head forward 0.08H": ("head", R.fwd * 0.08 * H), "spine3 back 0.06H": ("spine3", R.fwd * -0.06 * H + R.lat * 0.02 * H),
}
for mode, sm in (("fk", "found"), ("ik", "found"), ("ik", "off")):
    tok = R.stretch_off() if sm == "off" else None
    for lab, (jn, disp) in drags.items():
        j = S.idx[jn]; pins = list(R.map["pins"]["default"])
        R.clear_animation(); R.reset_pose(mode)
        sess = pp.DragSession(R, slv, mode).press(R.rest_pose(), j)
        for k in np.linspace(0, 1, 31)[1:]: sess.move(P0[j] + disp * k)
        R.reset_pose(mode); R.fit(sess.pose, mode)
        d = np.linalg.norm(lbs(sess.pose) - rvc.mesh_points(R), axis=1)[ok] * 1e3
        res["%s|%s|%s" % (mode, sm, lab)] = dict(max=float(d.max()), p95=float(np.percentile(d, 95)))
        print("SKIN %-2s %-5s %-26s max %.1f mm p95 %.1f mm" % (mode, sm, lab, d.max(), np.percentile(d, 95)), flush=True)
    if tok: R.stretch_restore(tok)
print("weights on deform bones not in mesh_follow: %.4f" % other)
rvc.dump("skin_r5.json", res)
