"""F4: cheaper shapes. (a) armature-only ghost (bone segments); (b) numpy linear blend skinning from the rest mesh.
Also splits the Python read cost of a full evaluated mesh. Run: ... --python p1_f4.py -- S|M|L"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
size = args()[0]
rig, ch = load_size(size)
sc = bpy.context.scene; pc = time.perf_counter
sc.frame_set(CUR_FRAME)
frames = [CUR_FRAME + o for o in GHOST_OFFSETS]
arm = rig.data
out = dict(size=size)
fp0 = fingerprint()

# ---- truth: cage (armature modifier only) from the real scene, computed first (frame restored after)
for m in ch.modifiers:
    if m.type == 'SUBSURF': m.show_viewport = False
truth = []
for f in frames:
    sc.frame_set(f); truth.append(read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()))[0].copy())
sc.frame_set(CUR_FRAME)
out["cage_verts"] = len(truth[0])
for m in ch.modifiers:
    if m.type == 'SUBSURF': m.show_viewport = True

# ---- read-cost split for the full evaluated mesh (Python route)
dg = bpy.context.evaluated_depsgraph_get()
sp = []
for _ in range(7):
    ev = ch.evaluated_get(dg)
    a = pc(); m = ev.to_mesh(); b = pc()
    n = len(m.vertices); co = np.empty(n * 3, np.float32); m.vertices.foreach_get("co", co); c = pc()
    mw = np.array(ev.matrix_world); w = co.reshape(-1, 3) @ mw[:3, :3].T.astype(np.float32) + mw[:3, 3].astype(np.float32); d = pc()
    m.calc_loop_triangles(); e = pc()
    ev.to_mesh_clear()
    sp.append(((b - a) * 1e3, (c - b) * 1e3, (d - c) * 1e3, (e - d) * 1e3))
sp = np.array(sp[1:])
out["python_read_split_ms_median"] = dict(to_mesh=med(sp[:, 0]), foreach_get=med(sp[:, 1]), world_transform_numpy=med(sp[:, 2]), loop_triangles_once=med(sp[:, 3]), verts=n)

# ---- skinning setup (one-time)
a = pc()
me = ch.data
nv = len(me.vertices)
rest = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", rest); rest = rest.reshape(-1, 3)
gnames = [g.name for g in ch.vertex_groups]
gi_to_bone = {g.index: g.name for g in ch.vertex_groups}
K = 4
idx = np.zeros((nv, K), np.int32); wt = np.zeros((nv, K), np.float32)
for v in me.vertices:
    gs = v.groups
    if len(gs) > K: gs = sorted(gs, key=lambda g: -g.weight)[:K]
    for k, g in enumerate(gs):
        idx[v.index, k] = g.group; wt[v.index, k] = g.weight
tsum = wt.sum(1, keepdims=True)
has = tsum[:, 0] > 0
wt[has] /= tsum[has]
bone_names = [g.name for g in ch.vertex_groups]
rest_inv = np.stack([np.array(arm.bones[n].matrix_local.inverted()) for n in bone_names]).astype(np.float32)   # (G,4,4)
m_obj = np.array(rig.matrix_world.inverted() @ ch.matrix_world).astype(np.float32)
m_arm_w = np.array(rig.matrix_world).astype(np.float32)
p_arm = rest @ m_obj[:3, :3].T + m_obj[:3, 3]                       # rest verts in armature space
out["skin_setup_ms"] = (pc() - a) * 1e3
out["skin_setup_verts"] = nv; out["skin_groups"] = len(bone_names)
out["skin_setup_note"] = "reads vertex group weights with a Python loop over mesh.vertices: one-time, native code would read the deform verts directly"

def skin(ev_rig):
    pbs = ev_rig.pose.bones
    a = pc()
    pm = np.stack([np.array(pbs[n].matrix) for n in bone_names]).astype(np.float32)     # (G,4,4)
    b = pc()
    S = pm @ rest_inv                                                                    # (G,4,4) rest->pose, armature space
    R = S[:, :3, :3]; T = S[:, :3, 3]
    res = np.zeros_like(p_arm)
    for k in range(K):
        gk = idx[:, k]; wk = wt[:, k:k + 1]
        res += wk * (np.einsum('nij,nj->ni', R[gk], p_arm) + T[gk])
    res[~has] = p_arm[~has]
    out_w = res @ m_arm_w[:3, :3].T + m_arm_w[:3, 3]
    c = pc()
    return out_w.astype(np.float32), (b - a) * 1e3, (c - b) * 1e3

# ---- hidden scene with armature only, persistent for the session
s2 = bpy.data.scenes.new("_ghost_tmp"); s2.collection.objects.link(rig)
vl2 = s2.view_layers[0]
a = pc(); s2.frame_set(frames[0]); out["hidden_arm_first_frame_set_ms"] = (pc() - a) * 1e3
skin_t = []; ghosts = []; errs = []
for rep in range(6):
    t_eval = t_mat = t_skin = 0.0; gh = []
    t0 = pc()
    for f in frames:
        a = pc(); s2.frame_set(f); b = pc()
        ev = rig.evaluated_get(vl2.depsgraph)
        g, tm, ts = skin(ev)
        t_eval += (b - a) * 1e3; t_mat += tm; t_skin += ts; gh.append(g)
    skin_t.append(dict(total=(pc() - t0) * 1e3, eval=t_eval, matrices=t_mat, numpy=t_skin))
    ghosts = gh
res = skin_t[1:]
out["skin_per_ghost_ms_median"] = med([r["total"] for r in res]) / 5
out["skin_first_run_per_ghost_ms"] = skin_t[0]["total"] / 5
out["skin_split_per_ghost_ms"] = dict(rig_eval=med([r["eval"] for r in res]) / 5, read_matrices=med([r["matrices"] for r in res]) / 5, numpy_skin=med([r["numpy"] for r in res]) / 5)
d = [np.linalg.norm(g - t, axis=1) for g, t in zip(ghosts, truth)]
out["skin_error_vs_real_cage_m"] = dict(max=float(max(x.max() for x in d)), mean=float(np.mean([x.mean() for x in d])), p99=float(np.percentile(np.concatenate(d), 99)))
out["character_height_m"] = float(truth[0][:, 2].max() - truth[0][:, 2].min())

# ---- (a) armature-only ghost: DEF bone segments in world space
defs = [b.name for b in arm.bones if b.name.startswith("DEF-")]
at = []
for rep in range(6):
    t0 = pc(); segs = []
    for f in frames:
        s2.frame_set(f); ev = rig.evaluated_get(vl2.depsgraph)
        pbs = ev.pose.bones
        H = np.array([tuple(pbs[n].head) for n in defs], np.float32); Tl = np.array([tuple(pbs[n].tail) for n in defs], np.float32)
        segs.append((H, Tl))
    at.append((pc() - t0) * 1e3)
out["bones_only_per_ghost_ms_median"] = med(at[1:]) / 5; out["bones_only_first_run_per_ghost_ms"] = at[0] / 5; out["bones_only_segments"] = len(defs)
# marginal re-fill of one ghost (frame changes, graph persistent)
rf = []
for _ in range(10):
    a = pc(); s2.frame_set(frames[2]); ev = rig.evaluated_get(vl2.depsgraph); g, _, _ = skin(ev); rf.append((pc() - a) * 1e3)
out["refill_one_ghost_numpy_persistent_graph_ms"] = med(rf)
bpy.data.scenes.remove(s2)
# fresh hidden scene + one ghost (setup included)
rf = []
for _ in range(5):
    a = pc(); s3 = bpy.data.scenes.new("_g1"); s3.collection.objects.link(rig); s3.frame_set(frames[2]); ev = rig.evaluated_get(s3.view_layers[0].depsgraph); g, _, _ = skin(ev); bpy.data.scenes.remove(s3); rf.append((pc() - a) * 1e3)
out["refill_one_ghost_numpy_fresh_scene_ms"] = med(rf[1:]); out["refill_first_ms"] = rf[0]

# ---- cache: 5 ghosts float32
nev = len(read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()))[0])
a = pc()
for _ in range(20): store = [g.copy() for g in ghosts]
out["cache_copy_5_cage_ghosts_ms"] = (pc() - a) * 1e3 / 20
out["cache_5_ghosts_MB_cage_float32"] = sum(g.nbytes for g in ghosts) / 2**20
out["cache_5_ghosts_MB_full_eval_float32"] = nev * 12 * 5 / 2**20
out["cache_5_ghosts_MB_full_eval_float32_plus_tris_once"] = (nev * 12 * 5) / 2**20
out["eval_verts"] = nev
fp1 = fingerprint()
out["fingerprint_diff"] = [(k, str(a)[:100], str(b)[:100]) for k, a, b in fp_diff(fp0, fp1)]
save_result("p1_F4_" + size, out)
print(json.dumps(out, indent=1))
