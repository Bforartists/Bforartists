"""RV66 reviewer: why does the off press on the dog jump? pose on f: held (before the press), raw (no contact), after the press; which curves got a key on f; the status text.
bforartists -b dog_plain.blend --python d_offkey_dbg.py -- <kind> <out dir> <on> <off>"""
import sys, os, json
K = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/review/kit")
for p in (K + "/tests/p60", K + "/tests/p66"):
    if p not in sys.path: sys.path.insert(0, p)
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, ON, OFF = A[0], A[1], int(A[2]), int(A[3]); os.makedirs(OUT, exist_ok=True)
import numpy as np, bpy, h60
G = h60.G; V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety")
if KIND == "quad":
    import puppet as pp, puppet_window as PW, puppet_v57 as V57, puppet_v60 as V60
    PW.register(V + "/quadruped/maps/dog_plain.json", os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET")
    C = PW.CORE; C.init_snap = C.snap_all(); C.save_pins(); PW.puppet_tool_now = lambda: True
    G.update(pp=pp, PW=PW, V57=V57, V60=V60, C=C, R=C.R, S=C.R.S, E=C.contacts, KIND=KIND, OUT=OUT)
else: h60.init(KIND, OUT)
import oct as O, puppet_v61_live as LIVE
G["LIVE"] = LIVE; C = G["C"]; R = G["R"]; S = G["S"]; E = G["E"]; V57 = G["V57"]
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 40; ob = R.ob; bpy.context.view_layer.objects.active = ob
if ob.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
J = dict(plain="mixamorig:LeftFoot", rigify="foot_L", quad="fpaw_L", tube="t09")[KIND]; j = S.idx[J]
up = np.asarray(R.up, float); fwd = np.asarray(R.fwd, float); lat = np.asarray(R.lat, float)
h60.autokey(True); C.pins = {}; h60.at(1); h60.key_all(1); O.drag(J, 0.30 * fwd + 0.12 * up, 20); O.drag(J, 0.15 * fwd - 0.08 * lat, 32); O.sync()
def keys_at(f): return sorted(set(fc.data_path.split('"]')[0].split('["')[-1] for fc, _ in V57.all_fcurves(R.ob) for k in fc.keyframe_points if abs(k.co.x - f) < 1e-6))
out = {}
def mx(a, b): d = np.linalg.norm(a - b, axis=1) * 1e3; i = int(d.argmax()); return round(float(d.max()), 2), S.names[i]
Praw = {f: O.pose_at(f).copy() for f in (OFF - 1, OFF, OFF + 1)}
k_before = keys_at(OFF)
t1 = O.op_toggle(J, ON); O.sync(); Pheld = {f: O.pose_at(f).copy() for f in (OFF - 1, OFF, OFF + 1)}
import puppet_v60_build as B, puppet_v60_ik as IKM, puppet_v60 as V60m
def seen_solve(f):
    """the solve key_seen_pose uses for an OFF press (B.solve_at with the IK constraints muted), returned as world joint positions, nothing keyed"""
    LIVE.S["busy"] += 1
    try:
        cons = E.holding(); locks = [c for c in E.read() if c["kind"] in ("stop", "lrot")]; ctx = B.make_ctx(C, f, cons, [], locks); E.compute_plants(cons, force=False)
        IKM.mute_all(ctx, True); R.restore(ctx.static); B.set_time(ctx, float(f)); R.vl.update(); r = B.solve_at(ctx, float(f))
        if r is not None: R.restore(r["snap"]); R.vl.update()
        R.rebind(); P_ = R.to_world(R.joint_world()[0]).copy(); info = None if r is None else {k: (str(v)[:80]) for k, v in r.items() if k != "snap"}
        IKM.mute_all(ctx, False); R.restore(ctx.static_all)
    finally: LIVE.S["busy"] -= 1; LIVE.mark_dirty()
    sc.frame_set(f); R.rebind(); R.vl.update(); return P_, info
Pseen, sinfo = seen_solve(OFF); Plive_again = O.pose_at(OFF).copy()
out["seen_solve_vs_live_held_on_off_frame"] = mx(Pseen, Pheld[OFF]); out["seen_solve_info"] = sinfo; out["live_reread_vs_held"] = mx(Plive_again, Pheld[OFF])
Pseen27, _ = seen_solve(OFF - 1); out["seen_solve_vs_live_held_on_f_minus_1"] = mx(Pseen27, Pheld[OFF - 1])
t2 = O.op_toggle(J, OFF); O.sync(); Pafter = {f: O.pose_at(f).copy() for f in (OFF - 1, OFF, OFF + 1)}
out["after_press_vs_seen_solve"] = mx(Pafter[OFF], Pseen)
k_after = keys_at(OFF)
for f in (OFF - 1, OFF, OFF + 1): out["f%d" % f] = dict(held_vs_raw=mx(Pheld[f], Praw[f]), after_vs_held=mx(Pafter[f], Pheld[f]), after_vs_raw=mx(Pafter[f], Praw[f]))
out["step_into_off_after"] = mx(Pafter[OFF], Pafter[OFF - 1]); out["step_into_off_raw"] = mx(Praw[OFF], Praw[OFF - 1]); out["step_out_after"] = mx(Pafter[OFF + 1], Pafter[OFF])
out["texts"] = [str(t1), str(t2)]; out["keys_on_off_frame_before"] = k_before; out["keys_on_off_frame_after"] = k_after
out["contacts"] = [(c["jn"], c["kind"], c["a"], c["e"]) for c in E.read()]
PS = {f: O.pose_at(f).copy() for f in range(OFF - 3, OFF + 5)}
out["steps_after_press"] = {f: mx(PS[f], PS[f - 1]) for f in range(OFF - 2, OFF + 5)}
out["raw_steps"] = None
# the press again with the hold layer / holders: what does the shown pose at OFF look like right after the press, before any re-evaluation (the window draws this)
print("RV66X", json.dumps(out))
json.dump(out, open(os.path.join(OUT, "offkey_%s_%d_%d.json" % (KIND, ON, OFF)), "w"), indent=1)
