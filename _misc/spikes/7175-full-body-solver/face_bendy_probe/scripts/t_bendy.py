"""bforartists -b rig.blend --python t_bendy.py -- <single|tail|arm> <outdir>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, json, time, traceback
import fb, bm
from fb import C
which, OUT = sys.argv[sys.argv.index("--") + 1:][:2]; os.makedirs(OUT, exist_ok=True)
arm = fb.arm_obj(); mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]; deform = [b.name for b in arm.data.bones if b.use_deform]
m = fb.make_map(subject=which); R = fb.start(m, "t_" + which); S = R.S
RES = dict(rig=which, joints=list(S.names), n_joints=S.N, bones=len(arm.data.bones), deform=deform, segments={b.name: b.bbone_segments for b in arm.data.bones if b.use_deform}); PIC = {}
def J(n): return S.idx[n]
tris = np.array([[v for v in p.vertices] for p in mesh.data.polygons if len(p.vertices) == 3], int)
quads = [list(p.vertices) for p in mesh.data.polygons]
def edges():
    e = set()
    for p in mesh.data.polygons:
        vs = list(p.vertices)
        for a, b in zip(vs, vs[1:] + vs[:1]): e.add((min(a, b), max(a, b)))
    return np.array(sorted(e))
PIC["edges"] = edges()
def rec(name, fn):
    try:
        t0 = time.time(); r = fn(); r["wall_s"] = round(time.time() - t0, 2); RES[name] = r
    except Exception as e:
        traceback.print_exc(); RES[name] = dict(error=repr(e), tb=traceback.format_exc()[-600:])
def clean(r, keep=("state0", "state1", "ev0", "ev1")):
    return {k: v for k, v in r.items() if k not in keep}
def pin(jn, kind="PIN_LOC"): C.toggle(jn, kind, C.get_pose()[0])
def reset(): fb.reset(); bpy.context.view_layer.update()
gap0 = bm.gap_mm(mesh, arm, deform); RES["rest_gap_mm"] = dict(max=float(gap0.max()), mean=float(gap0.mean()), p95=float(np.percentile(gap0, 95)))
def mid_idx(bone, frac=0.5): return bm.pick_vertex(mesh, arm, bone, frac)
mid = {b: mid_idx(b) for b in deform}
def jdrag(name, jn, off, pins=(), n=24, mids=()):
    def f():
        reset()
        for p in pins: pin(p)
        mesh0 = bm.evaluated_mesh(mesh); r = fb.drag_joint(jn, off, n=n); mesh1 = bm.evaluated_mesh(mesh)
        g = bm.gap_mm(mesh, arm, deform); out = clean(r); out["what_moved_mm"] = fb.joint_moves(r); out["bones_moved_mm"] = fb.bone_moves(r)
        out["gap_after_mm"] = dict(max=float(g.max()), p95=float(np.percentile(g, 95)), at_mid={b: float(g[mid[b]]) for b in deform}, at_mid_rest={b: float(gap0[mid[b]]) for b in deform})
        out["pins"] = {p: float(np.linalg.norm(r["state1"]["P"][J(p)] - r["state0"]["P"][J(p)]) * 1e3) for p in pins}
        out["mid_vertex_drift_mm"] = {b: float(np.linalg.norm(mesh1[mid[b]] - mesh0[mid[b]]) * 1e3) for b in deform}
        out["write_gap_rig_vs_solver_mm"] = r["solver_miss_mm"] - r["miss_mm"] if False else None
        out["seg_len_change_mm"] = fb.seg_len_err(r, [(S.names[S.parent[i]], S.names[i]) for i in range(S.N) if S.parent[i] >= 0 and not S.is_end[i]])
        PIC[name] = dict(ev0=mesh0, ev1=mesh1, P0=r["state0"]["P"], P1=r["state1"]["P"], target=r["state0"]["P"][J(jn)] + np.asarray(off, float), pins=[r["state0"]["P"][J(p)] for p in pins], jn=jn,
                         b0=np.array([v for v in r["state0"]["bones"].values()]), b1=np.array([v for v in r["state1"]["bones"].values()]))
        return out
    rec(name, f)
def sdrag(name, bone, off, frac=0.5, pins=(), n=24, mode="auto", mids=()):
    def f():
        reset()
        for p in pins: pin(p)
        v = mid_idx(bone, frac); r = bm.skin_drag(v, mesh, off, n=n, mode=mode)
        if not r.get("hit_ok"): return dict(hit_ok=False)
        out = clean(r); out["what_moved_mm"] = fb.joint_moves(r); out["bones_moved_mm"] = fb.bone_moves(r)
        g = bm.gap_mm(mesh, arm, deform); out["gap_after_mm"] = dict(max=float(g.max()), at_tracked=float(g[r["track_vertex"]]), at_tracked_rest=float(gap0[r["track_vertex"]]))
        out["pins"] = {p: float(np.linalg.norm(r["state1"]["P"][J(p)] - r["state0"]["P"][J(p)]) * 1e3) for p in pins}
        PIC[name] = dict(ev0=r["ev0"], ev1=r["ev1"], P0=r["state0"]["P"], P1=r["state1"]["P"], target=r["ev0"][r["track_vertex"]] + np.asarray(off, float), pins=[r["state0"]["P"][J(p)] for p in pins], jn=bone,
                         b0=np.array([v for v in r["state0"]["bones"].values()]), b1=np.array([v for v in r["state1"]["bones"].values()]), track=r["track_vertex"])
        return out
    rec(name, f)

if which == "single":
    jdrag("tip_up_300", "bend.tip", (-0.3, 0, 0.3)); jdrag("tip_sideways_300", "bend.tip", (-0.2, 0.3, 0.0)); jdrag("root_up_200", "bend", (0, 0, 0.2))
    sdrag("skin_mid_up_200", "bend", (0, 0, 0.2)); sdrag("skin_mid_up_300_pinroot", "bend", (-0.1, 0, 0.3), pins=("bend",))
if which == "tail":
    jdrag("tip_up_500", "tail.05.tip", (-0.3, 0, 0.5)); jdrag("tip_up_500_rootpin", "tail.05.tip", (-0.3, 0, 0.5), pins=("tail.01",)); jdrag("mid_t03_up_rootpin", "tail.03", (-0.25, 0, 0.55), pins=("tail.01",))
    jdrag("tip_curl_in_rootpin", "tail.05.tip", (-1.2, 0, 0.9), pins=("tail.01",)); jdrag("tip_up_pin_t03", "tail.05.tip", (-0.6, 0, 0.6), pins=("tail.03",)); jdrag("tip_up_pin_t03_t01", "tail.05.tip", (-0.6, 0, 0.6), pins=("tail.03", "tail.01"))
    sdrag("skin_t02mid_up_200", "tail.02", (0, 0, 0.2)); sdrag("skin_t02mid_rootpin", "tail.02", (-0.1, 0, 0.3), pins=("tail.01",)); sdrag("skin_t04mid_rootpin", "tail.04", (-0.15, 0, 0.3), pins=("tail.01",))
if which in ("arm", "arm_free"):
    jdrag("fore_tip_up_200", "fore.tip", (-0.1, 0, 0.2)); jdrag("upper_tip_up_100", "upper.tip", (-0.05, 0, 0.1)); jdrag("fore_tip_up_200_pinupper", "fore.tip", (-0.1, 0, 0.2), pins=("upper",))
    sdrag("skin_fore_mid_up_150", "fore", (-0.05, 0, 0.15)); sdrag("skin_upper_mid_up_150", "upper", (-0.03, 0, 0.1)); sdrag("skin_upper_mid_up_150_pinupper", "upper", (-0.03, 0, 0.1), pins=("upper",))
fb.jd(os.path.join(OUT, "res_%s.json" % which), RES)
np.savez_compressed(os.path.join(OUT, "pic_%s.npz" % which), **{k + "__" + kk: vv for k, v in PIC.items() if isinstance(v, dict) for kk, vv in v.items() if not isinstance(vv, str)}, edges=PIC["edges"])
print("DONE", which, "errors:", [k for k, v in RES.items() if isinstance(v, dict) and "error" in v])
