"""REVIEW (own code, after the builder's t_contact.py): a location contact on a joint, frames 10-29, then playback in four states, to separate the live hold from the baked one:
 A live handler ON (no bake)  B live handler OFF before bake (nothing should hold)  C after bake, live ON  D after bake, live OFF (only the baked keys/layer hold).
bforartists -b rig.blend --python r_contact.py -- <tag> <out.json> <joint> <root bone keyed up and down> [map.json] [armature] [locpatch 0|1]"""
import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/scripts"))
import numpy as np, bpy, json, time, traceback
import fb, bm
from fb import C, pp
A_ = sys.argv[sys.argv.index("--") + 1:]; tag, OUT, JN, ROOT = A_[:4]; MAPF = A_[4] if len(A_) > 4 and A_[4] != "-" else None; ARM = A_[5] if len(A_) > 5 and A_[5] != "-" else None; LOCP = len(A_) > 6 and A_[6] == "1"
if LOCP:
    _plan = pp.Rig.plan
    def plan(self, mode):
        items = _plan(self, mode); xl = self.map.get("x_loc", {})
        items = [it for it in items if not (it[1] == "rot" and it[2] in xl)] + [(c, "translate", j, 1.0) for j, c in xl.items()]
        items.sort(key=lambda it: self.depth[it[0]]); return items
    pp.Rig.plan = plan
arm = fb.arm_obj(ARM); mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]
m = json.load(open(MAPF)) if MAPF else fb.make_map(subject=tag); mp = os.path.join(os.environ["TEMP"], "map_%s.json" % tag); fb.jd(mp, m)
import puppet_window as PW, puppet_v60 as V60, puppet_v61_live as LIVE
info = PW.register(mp, os.environ["TEMP"], "keep", "PUPPET", use_tool=False); R = C.R; S = R.S; sc = bpy.context.scene
sc.frame_start = 1; sc.frame_end = 40; J = S.idx[JN]
if MAPF: R.reset_pose("fk"); R.vl.update()
def key_root(f, loc):
    pb = R.pb[ROOT]; pb.location = loc; pb.keyframe_insert("location", frame=f, group=ROOT)
sc.frame_set(1); key_root(1, (0, 0, 0)); key_root(20, (0, 0, 0.3)); key_root(40, (0, 0, 0)); sc.frame_set(1)
def series():
    out = {}; t0 = time.perf_counter()
    for f in range(1, 41):
        sc.frame_set(f); bpy.context.view_layer.update(); R.rebind(); P = R.to_world(R.joint_world()[0]); out[f] = P[J].copy()
    return out, round((time.perf_counter() - t0) / 40 * 1e3, 1)
def slip(s): return round(max(float(np.linalg.norm(s[f] - s[10]) * 1e3) for f in range(10, 30)), 2)
res = dict(joint=JN, live_on_at_start=LIVE.S["on"])
LIVE.S["on"] = False; free, _ = series(); LIVE.S["on"] = True
res["free_motion_of_joint_mm"] = round(float(np.linalg.norm(free[20] - free[10]) * 1e3), 1)
sc.frame_set(10); res["msg_on"] = C.key_contact(JN, "loc"); sc.frame_set(30); res["msg_off"] = C.end_contact(JN, "loc")
a, ms = series(); res["A_live_on_no_bake"] = dict(slip_mm=slip(a), ms_per_frame=ms, solved=LIVE.S["solved"], err=LIVE.S["last_error"], state=LIVE.S["state"])
LIVE.S["on"] = False; b, ms = series(); res["B_live_off_no_bake"] = dict(slip_mm=slip(b), ms_per_frame=ms, state=LIVE.S["state"]); LIVE.S["on"] = True
print("LIVE", json.dumps({k: res[k] for k in ("A_live_on_no_bake", "B_live_off_no_bake")}), flush=True)
if os.environ.get("RC_NOBAKE") == "1": fb.jd(OUT, res); print("NOBAKE done", flush=True); os._exit(0)
try:
    ok, txt = LIVE.bake_start(C); res["bake_start"] = [ok, txt]; n = 0; t0 = time.perf_counter()
    while ok and n < 2000:
        r = V60._rv_continue(); n += 1
        if r is None: break
    res["bake_slices"] = n; res["bake_s"] = round(time.perf_counter() - t0, 1); res["bake_state"] = LIVE.S["state"]; res["bake_info"] = {k: v for k, v in (LIVE.S["bake"] or {}).items() if k in ("running", "done", "pct", "cancelled", "total")}
except Exception as e: traceback.print_exc(); res["bake_error"] = repr(e)
c_, ms = series(); res["C_baked_live_on"] = dict(slip_mm=slip(c_), ms_per_frame=ms, state=LIVE.S["state"])
LIVE.S["on"] = False; d_, ms = series(); res["D_baked_live_off"] = dict(slip_mm=slip(d_), ms_per_frame=ms, state=LIVE.S["state"])
res["D_vs_A_max_mm"] = round(max(float(np.linalg.norm(d_[f] - a[f]) * 1e3) for f in range(1, 41)), 2)
res["after_contact_offset_from_free_mm"] = {f: round(float(np.linalg.norm(a[f] - free[f]) * 1e3), 1) for f in (9, 30, 35, 40)}
LIVE.S["on"] = True; sc.frame_set(1)
SAVE = OUT.replace(".json", "_saved.blend")
try:
    bpy.ops.wm.save_as_mainfile(filepath=SAVE, copy=True); res["saved_copy"] = SAVE   # save_pre / save_post of the tool switch the bake layer on for the write (what a file opened without the tool shows)
    tr = __import__("puppet_v60_layer").layer_parts(C)[0]; res["layer_track"] = None if tr is None else dict(name=tr.name, mute_now=bool(tr.mute), strips=len(tr.strips))
except Exception as e: traceback.print_exc(); res["save_error"] = repr(e)
res["A_series"] = {f: [round(float(x), 5) for x in a[f]] for f in range(1, 41)}
fb.jd(OUT, res); print(json.dumps({k: v for k, v in res.items() if k != "A_series"}, indent=1, default=str))
