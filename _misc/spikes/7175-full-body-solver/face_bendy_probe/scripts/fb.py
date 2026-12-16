"""face_bendy_probe harness (own code). Drives the v6.6 kit read-only the way tests_headless.py does (Core.setup, begin_drag, move, rest, finish) and measures on the evaluated rig/mesh."""
import sys, os, json, math, time
KIT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/code")
for p in (KIT + "/solver", KIT): 
    if p not in sys.path: sys.path.insert(0, p)
import numpy as np, bpy
import puppet as pp
import puppet_window as PW
import puppet_v57 as V57
import automap
C = PW.CORE
def log(*a): print(*a, flush=True)
def jd(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    json.dump(obj, open(path, "w"), indent=1, default=conv)
G = {}

def arm_obj(name=None):
    return bpy.data.objects[name] if name else [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]

def make_map(arm=None, meshes=None, subject="X", opts=None, tmp=None):
    arm = arm or arm_obj(); meshes = meshes or [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = automap.auto_map(arm, meshes, subject, opts)
    return m

def start(map_dict, tag, tmp=None):
    tmp = tmp or os.environ.get("TEMP"); mp = os.path.join(tmp, "map_%s.json" % tag); jd(mp, map_dict)
    C.setup(mp, tmp, mode="keep", solver="PUPPET"); C.init_snap = C.snap_all()
    G.update(R=C.R, S=C.R.S, MM=C.R.K * 1e-3, map=map_dict, meshes=[bpy.data.objects[n] for n in map_dict["meshes"]]); return C.R

def mesh_world():
    C.R.rebind(); dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in [bpy.data.objects[n] for n in C.R.map["meshes"]]:
        ev = ob.evaluated_get(dg); me = ev.data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)

def bone_heads():
    """world head and tail of every pose bone (straight bone, as the pose says), N x 2 x 3"""
    R = C.R; R.rebind(); dg = bpy.context.evaluated_depsgraph_get(); ob = R.ob.evaluated_get(dg); Mw = np.array(ob.matrix_world); out = {}
    for pb in ob.pose.bones:
        h = np.array(pb.head); t = np.array(pb.tail); out[pb.name] = np.stack([Mw[:3, :3] @ h + Mw[:3, 3], Mw[:3, :3] @ t + Mw[:3, 3]])
    return out

def state():
    R = C.R; R.rebind(); R.vl.update(); P, D = R.joint_world(); return dict(P=R.to_world(P).copy(), D=D.copy(), mesh=mesh_world(), bones=bone_heads())

def reset():
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; C.R.clear_animation(); C.R.rebind(); C.R.vl.update()

def settle_all(d, cap=400):
    n = 0
    while d.pending and n < cap: d.settle(); n += 1
    return n
def polish_all(d, cap=300):
    n = 0
    while not d.is_tight and not d.pending and n < cap: d.polish(); n += 1
    return n
CAPS = dict(settle=400, polish=300)   # set smaller for the slow Rigify face rig (one step is 300 ms there)
def rest(d): return settle_all(d, CAPS['settle']), polish_all(d, CAPS['polish'])

def smooth(n):
    for k in range(1, n + 1):
        t = k / n; yield t * t * (3 - 2 * t)

def drag_joint(jn, offset_world, n=24, finish=True, cancel=False):
    """drag joint jn by offset (scene units, world axes). returns dict of results"""
    R = C.R; S = R.S; j = S.idx[jn]; s0 = state(); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); off = np.asarray(offset_world, float); tgt = p0 + off
    t_start = time.perf_counter()
    for t in smooth(n): d.move(p0 + off * t)
    n_set, n_pol = (0, 0) if cancel else rest(d)
    mid = state()
    if cancel: d.cancel()
    elif finish: d.finish(False, bpy.context.scene.frame_current)
    C.end_drag(); s1 = state()
    pj = s1["P"][j]
    r = dict(joint=jn, target_offset_mm=float(np.linalg.norm(off) * 1e3), miss_mm=float(np.linalg.norm(pj - tgt) * 1e3), moved_mm=float(np.linalg.norm(pj - s0["P"][j]) * 1e3),
             step_ms_med=float(np.median(d.times)), step_ms_p95=float(np.percentile(d.times, 95)), step_ms_max=float(max(d.times)), n_steps=len(d.times),
             solver_miss_mm=float(np.linalg.norm(R.to_world(d.pose.P[j]) - tgt) * 1e3))
    r["state0"] = s0; r["state1"] = s1; return r

def joint_moves(r):
    S = C.R.S; dP = np.linalg.norm(r["state1"]["P"] - r["state0"]["P"], axis=1) * 1e3; return {S.names[i]: round(float(dP[i]), 2) for i in range(S.N)}

def bone_moves(r, thr=0.5):
    """pose bones whose straight-bone head or tail moved more than thr mm"""
    out = {}
    for k, v in r["state1"]["bones"].items():
        d = float(np.abs(v - r["state0"]["bones"][k]).max() * 1e3)
        if d > thr: out[k] = round(d, 2)
    return out

def seg_len_err(r, pairs):
    """pairs of (parent joint, child joint): length change in mm"""
    S = C.R.S; out = {}
    for a, b in pairs:
        ia, ib = S.idx[a], S.idx[b]; l0 = np.linalg.norm(r["state0"]["P"][ia] - r["state0"]["P"][ib]); l1 = np.linalg.norm(r["state1"]["P"][ia] - r["state1"]["P"][ib]); out[a + "-" + b] = round(float((l1 - l0) * 1e3), 2)
    return out
