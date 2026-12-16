"""contact on/off over frames on a rig. bforartists -b rig.blend --python t_contact.py -- <tag> <outdir> <joint> <root_bone> <mid_bone_for_mesh>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, json, time, traceback
import fb, bm
from fb import C
A_ = sys.argv[sys.argv.index("--") + 1:]; tag, OUT, JN, ROOT = A_[:4]; MAPF = A_[4] if len(A_) > 4 else None; ARM = A_[5] if len(A_) > 5 else None; os.makedirs(OUT, exist_ok=True)
arm = fb.arm_obj(ARM); mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]
m = json.load(open(MAPF)) if MAPF else fb.make_map(subject=tag); mp = os.path.join(os.environ["TEMP"], "map_%s.json" % tag); fb.jd(mp, m)
import puppet_window as PW, puppet_v60 as V60, puppet_v61_live as LIVE
info = PW.register(mp, os.environ["TEMP"], "keep", "PUPPET", use_tool=False); fb.G.update(R=C.R, S=C.R.S); R = C.R; S = R.S; sc = bpy.context.scene
sc.frame_start = 1; sc.frame_end = 40; J = S.idx[JN]
print("registered", info, "live on", LIVE.S["on"], "joints", S.N)
res = dict(joint=JN)
def key_root(f, loc):
    pb = R.pb[ROOT]; pb.location = loc; pb.keyframe_insert("location", frame=f, group=ROOT)
if MAPF: R.reset_pose("fk"); R.vl.update()
sc.frame_set(1); key_root(1, (0, 0, 0)); key_root(20, (0, 0, 0.3)); key_root(40, (0, 0, 0)); sc.frame_set(1)
def series(frames):
    out = {}
    for f in frames:
        sc.frame_set(f); bpy.context.view_layer.update(); R.rebind(); P = R.to_world(R.joint_world()[0]); out[f] = (P[J].copy(), bm.evaluated_mesh(mesh).copy())
    return out
free = series(range(1, 41))                       # animation without any contact
sc.frame_set(10); msg1 = C.key_contact(JN, "loc"); sc.frame_set(30); msg2 = C.end_contact(JN, "loc"); res["msgs"] = [msg1, msg2]
print("MSG", msg1, "|", msg2, "| contacts", [(c["jn"], c["kind"], c["a"], c["e"]) for c in C.contacts.read()], flush=True)
t0 = time.perf_counter(); live = series(range(1, 41)); res["live_pass_s"] = round(time.perf_counter() - t0, 2); res["live_solved"] = LIVE.S["solved"]; res["live_error"] = LIVE.S["last_error"]
plant = free[10][0]
def rep(s, name):
    held = [float(np.linalg.norm(s[f][0] - s[10][0]) * 1e3) for f in range(10, 30)]
    off = {f: float(np.linalg.norm(s[f][0] - free[f][0]) * 1e3) for f in (1, 5, 9, 10, 15, 20, 25, 29, 30, 31, 35, 40)}
    # a mesh point: the vertex of the evaluated mesh nearest the joint at frame 10, tracked through the held frames
    vi = int(np.argmin(np.linalg.norm(s[10][1] - s[10][0], axis=1))); mdrift = [float(np.linalg.norm(s[f][1][vi] - s[10][1][vi]) * 1e3) for f in range(10, 30)]
    return dict(joint_slip_mm_max=max(held), joint_slip_mm_by_frame={f: round(held[f - 10], 2) for f in (10, 12, 15, 20, 25, 29)}, offset_from_free_anim_mm=off, mesh_vertex_near_joint_drift_mm_max=max(mdrift),
                step_at_on_mm=float(np.linalg.norm(s[10][0] - s[9][0]) * 1e3), step_at_off_mm=float(np.linalg.norm(s[30][0] - s[29][0]) * 1e3), free_root_step_mm_per_frame=float(np.linalg.norm(free[11][0] - free[10][0]) * 1e3))
res["live"] = rep(live, "live"); res["free_motion_of_joint_mm"] = float(np.linalg.norm(free[20][0] - free[10][0]) * 1e3)
# bake
try:
    ok, txt = LIVE.bake_start(C); res["bake_start"] = (ok, txt); n = 0
    while ok and n < 500:
        r = V60._rv_continue(); n += 1
        if r is None: break
    res["bake_slices"] = n; res["bake_state"] = LIVE.S["state"]; res["bake_msgs"] = [str(x) for x in (C.contact_msgs or [])][:4]
    baked = series(range(1, 41)); res["baked"] = rep(baked, "baked")
    res["baked_vs_live_mm_max"] = float(max(np.linalg.norm(baked[f][0] - live[f][0]) for f in range(1, 41)) * 1e3)
except Exception as e: traceback.print_exc(); res["bake_error"] = repr(e)
np.savez_compressed(os.path.join(OUT, "contact_%s.npz" % tag), free=np.array([free[f][0] for f in range(1, 41)]), live=np.array([live[f][0] for f in range(1, 41)]), baked=np.array([baked[f][0] for f in range(1, 41)]) if "baked" in res else np.zeros(0))
fb.jd(os.path.join(OUT, "contact_%s.json" % tag), res); print(json.dumps(res, indent=1, default=str)[:3000])
