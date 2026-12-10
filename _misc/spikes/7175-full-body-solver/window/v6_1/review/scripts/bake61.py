"""REVIEW v6.1, check D: state and bake. -- <out> <kind> <case>
case remap   : a normal-mode key under an up-to-date bake (Blender's NLA keyframe remap) vs the same key without a bake: the stored key and the pose shown after the tick
case midedit : a key changed while the bake's slices run: state at the end, layer vs a fresh bake
case modifier: an F-curve modifier (Noise) added under an up-to-date bake: does the state turn out of date?
case leave   : "Bake when leaving puppet mode": started by leaving, slices with progress, not while a drag runs; Esc not available
case save    : save with an up-to-date bake and save live (copies for open61.py)"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
from mathutils import Quaternion
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, CASE = A[0], A[1], A[2]
G = rv.init(KIND, OUT); C, R, S, V60, PW, LAY = G["C"], G["R"], G["S"], G["V60"], G["PW"], G["LAY"]
import puppet_v61_live as LIVE
sc = bpy.context.scene; res = dict(kind=KIND, case=CASE); cons = C.contacts.holding(); c0 = cons[0]
def tick(n=2):
    for _ in range(n): PW.tool_sync()
def keyval(ctrl, f):
    out = {}
    for fc in rv.fcurves_of(rv.action()):
        if fc.data_path.startswith('pose.bones["%s"].rotation' % ctrl):
            out.setdefault(fc.data_path.split(".")[-1], {})[fc.array_index] = fc.evaluate(f)
    return out
def run_slices(maxn=1000, between=None):
    n = 0; pcts = []
    while LIVE.S["bake"] and LIVE.S["bake"].get("running") and n < maxn:
        r = V60._rv_continue(); n += 1; pcts.append(LIVE.S["bake"]["pct"] if LIVE.S["bake"] else None)
        if between: between(n)
        if r is None: break
    return n, pcts
rv.leave(); tick()
ctrl = "t06" if KIND == "tentacle" else [it[0] for it in R.plan(C.mode)][2]
fx = c0["e"] - 1 if KIND == "tentacle" else (c0["a"] + c0["e"]) // 2
if CASE == "remap":
    for with_bake in ([os.environ.get('RV_BAKE', '0') == '1']):
        if with_bake: LIVE.bake_blocking(C); tick()
        res.setdefault("state_before", []).append(LIVE.S["state"])
        rv.at(fx); tick(); P0 = rv.Pw().copy(); rv.rot_ctrl(ctrl, (1, 0, 0), 5.0); Prot = rv.Pw().copy(); q_shown = tuple(R.pb[ctrl].rotation_quaternion)
        rv.key_bone(ctrl, fx); R.vl.update(); kv = keyval(ctrl, fx); tick(); Pt = rv.Pw().copy()
        rv.at(fx + 1); rv.at(fx); Pback = rv.Pw().copy()
        q_key = tuple(kv.get("rotation_quaternion", {}).get(i, 0.0) for i in range(4))
        ang = math.degrees(Quaternion(q_shown).rotation_difference(Quaternion(q_key)).angle) if any(q_key) else None
        res["bake" if with_bake else "nobake"] = dict(state_after=LIVE.S["state"], key_vs_shown_deg=ang, shown_after_tick_vs_rotated_mm=rv.mm(Pt, Prot) if False else round(float(np.linalg.norm(Pt - Prot, axis=1).max() * 1e3), 3),
                                                      revisit_vs_tick_mm=round(float(np.linalg.norm(Pback - Pt, axis=1).max() * 1e3), 3), layer=rv.layer_state(), P=Pback.tolist())
        np.save(os.path.join(OUT, 'P_%d.npy' % int(with_bake)), Pback)
    for k in ("bake", "nobake"):
        if k in res: res[k].pop("P")
elif CASE == "midedit":
    ok, b = LIVE.bake_start(C, "test"); n1, _ = run_slices(maxn=1)
    rv.at(fx); rv.rot_ctrl(ctrl, (1, 0, 0), 6.0); rv.key_bone(ctrl, fx); R.vl.update(); flag = LIVE.S["dirty"]
    n2, pcts = run_slices(); tick()
    res.update(slices=(n1, n2), dirty_after_key=flag, state_at_end=LIVE.S["state"], msg=C.msg, pcts=pcts[-5:])
    L1 = rv.ldump()
    LIVE.remove_bake(C); tick(); LIVE.bake_blocking(C); tick(); L2 = rv.ldump()
    res["layer_values_differing_from_a_fresh_bake"] = rv.ldiff(L1, L2, tol=1e-5); res["fresh_state"] = LIVE.S["state"]
elif CASE == "modifier":
    LIVE.bake_blocking(C); tick(); st0 = LIVE.S["state"]
    fc = [f for f in rv.fcurves_of(rv.action()) if f.data_path.startswith('pose.bones["%s"]' % ctrl)][0]; m = fc.modifiers.new('NOISE'); m.strength = 2.0; R.vl.update(); tick()
    res.update(state_before=st0, state_after_noise=LIVE.S["state"])
    rv.at(fx); Pl = rv.Pw().copy(); tr = LAY.layer_parts(C)[0]
    tr.mute = True; R.vl.update(); rv.at(fx); Praw = rv.Pw().copy(); tr.mute = False; rv.at(fx)
    LIVE.S["on"] = True
    res["what_the_bake_shows_vs_raw_mm"] = round(float(np.linalg.norm(Pl - Praw, axis=1).max() * 1e3), 3)
    j = rv.jidx(c0["jn"]); rv.at(c0["a"]); pl = rv.Pw()[j].copy(); rv.at(fx); res["hold_with_stale_bake_mm"] = round(float(np.linalg.norm(rv.Pw()[j] - pl) * 1e3), 3)
elif CASE == "leave":
    Pw_ = bpy.context.window_manager.puppet_w5; Pw_.bake_on_leave = True
    rv.enter(); tick(); rv.at(fx)
    # (a) while a drag runs the tool is not left: no bake
    d = C.begin_drag(rv.jidx(S.names[S.N // 2])); G_TOOL = rv.TOOL; G_TOOL[0] = False; PW.tool_sync(); res["bake_started_during_drag"] = bool(LIVE.S["bake"]); C.drag = None; C.end_drag()
    rv.enter(); tick()
    t0 = time.perf_counter(); rv.leave(); res["bake_started_on_leave"] = bool(LIVE.S["bake"] and LIVE.S["bake"].get("running")); res["leave_call_s"] = round(time.perf_counter() - t0, 3)
    n, pcts = run_slices(); tick(); res.update(slices=n, pct_series=pcts, monotonic=all(b >= a for a, b in zip(pcts, pcts[1:]) if a is not None and b is not None), state=LIVE.S["state"])
    rv.enter(); tick(); rv.leave(); res["second_leave_starts"] = bool(LIVE.S["bake"] and LIVE.S["bake"].get("running"))
    # an undo while the leave-bake runs
elif CASE == "save":
    p_live = os.path.join(OUT, "saved_live.blend"); bpy.ops.wm.save_as_mainfile(filepath=p_live, copy=True)
    LIVE.bake_blocking(C); tick(); p_b = os.path.join(OUT, "saved_baked.blend"); bpy.ops.wm.save_as_mainfile(filepath=p_b, copy=True)
    j = rv.jidx(c0["jn"]); fr = [c0["a"] + 0.25 * k for k in range(4 * (c0["e"] - c0["a"]) + 1)]
    rv.at(c0["a"]); pl = rv.Pw()[j].copy(); res["baked_hold_here_mm"] = round(max(float(np.linalg.norm((rv.at(f) or rv.Pw())[j] - pl) * 1e3) for f in fr), 3)
    res["files"] = [p_live, p_b]; res["joint"] = c0["jn"]; res["frames"] = (c0["a"], c0["e"])
rv.log("BAKE61", json.dumps(res, default=str)); rv.dumpj("bake61_%s_%s.json" % (KIND, CASE), res)
