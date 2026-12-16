"""V66 item 1 / 2 / 3: the animator's hands-on sequences s1..s4 on the octopus scene, measured after every step. -- <out> <tag>
per step: contacts, free end / mid / base jumps (largest step and spike over frames 1..F), slip while a contact holds (Live), stale check (Live as it is vs Live after a full re-read: must be 0), order independence, animator keys changed (outside the frames the step may write)"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = A[1] if len(A) > 1 else "m2"
G = O.setup(OUT); C = G["C"]; E = G["E"]; LIVE = G["LIVE"]; R = G["R"]; V57 = G["V57"]
O.build(); F = list(range(1, 71)); RES = dict(steps=[]); P0 = None
def pose_keys():
    out = {}
    for fc, _ in V57.all_fcurves(R.ob):
        if '["contact' in fc.data_path or '["lock_' in fc.data_path or "puppet" in fc.data_path.lower(): continue
        out[(fc.data_path, fc.array_index)] = {round(k.co.x, 3): round(k.co.y, 7) for k in fc.keyframe_points}
    return out
def key_changes(a, b, allowed):
    """animator pose keys whose value changed, or that vanished, on frames not in `allowed`"""
    n = 0
    for k, d in a.items():
        d2 = b.get(k, {})
        for x, v in d.items():
            if int(round(x)) in allowed: continue
            if x not in d2 or abs(d2[x] - v) > 1e-6: n += 1
    return n
def stale_check(P):
    """Live as shown (state kept from the edits) against Live after everything is read again from the keys (state thrown away): any difference is a stale state"""
    LIVE.S["dirty"] = True; LIVE.CACHE.clear(); LIVE.refresh(G["C"])
    Q = {f: O.pose_at(f) for f in F}
    return round(max(float(np.linalg.norm(Q[f] - P[f], axis=1).max() * 1e3) for f in F), 4), Q
def step(name, fn, allowed=()):
    k0 = pose_keys(); txt = fn(); O.sync()
    P = {f: O.pose_at(f) for f in F}; stale, Q = stale_check(P); k1 = pose_keys(); sl = O.slips(Q); jr = O.jump_report(Q, F)
    row = dict(step=name, say=str(txt)[:160], contacts=O.contacts_text(), slip_max_mm=max([s["slip_max_mm"] or 0 for s in sl] or [0]), slip=[(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in sl], stale_mm=stale,
               jumps={k: (v["max_step_mm"], v["at"], v["spike_mm"], v["spike_at"]) for k, v in jr.items()}, order=O.order_diff(Q, F[::2] if False else F), keys_changed=key_changes(k0, k1, set(allowed)))
    RES["steps"].append(row); print("STEP", name, "|", row["say"], "| contacts", [(c[0], c[2], c[3], c[4]) for c in row["contacts"] if c[0] == "t07" or c[0] == "t01"], "| slip", row["slip_max_mm"], "stale", stale, "order", max(row["order"].values()), "keys_changed", row["keys_changed"], "| spikes", {k: v[2:] for k, v in row["jumps"].items()}, flush=True)
    return Q
def mid_at(f): return O.pose_at(f)[h60.jidx(O.MID)].copy()
def fight(f, delta, jn=None):
    """repose on frame f: drag the joint by `delta` (a puppet drag with Auto key); fight = how far the joint is from where the drag put it, as seen after the release; and the step f-1 -> f"""
    jn = jn or O.MID; j = h60.jidx(jn); before = O.pose_at(f)[j].copy(); before_prev = O.pose_at(f - 1)[j].copy()
    cv0 = {ff: (O.pose_at(ff)[h60.jidx(O.TIP)] * 1e3).round(1).tolist() for ff in range(f - 4, f + 5)}
    O.drag(jn, delta, f); after = O.pose_at(f)[j]; cv1 = {ff: (O.pose_at(ff)[h60.jidx(O.TIP)] * 1e3).round(1).tolist() for ff in range(f - 4, f + 5)}; RES.setdefault("tip_curves", []).append(dict(frame=f, before=cv0, after=cv1)); prev = O.pose_at(f - 1)[j]; nxt = O.pose_at(f + 1)[j]
    want = before + np.asarray(delta, float); r = dict(frame=f, delta_mm=round(float(np.linalg.norm(delta) * 1e3), 1), joint_error_mm=round(float(np.linalg.norm(after - want) * 1e3), 2), step_prev_to_f_mm=round(float(np.linalg.norm(after - prev) * 1e3), 1),
                                                    step_f_to_next_mm=round(float(np.linalg.norm(nxt - after) * 1e3), 1), prev_frame_moved_mm=round(float(np.linalg.norm(prev - before_prev) * 1e3), 3))
    RES.setdefault("fights", []).append(r); print("FIGHT", r, flush=True); return r
k0 = pose_keys()
# ---------------------------------------------------------------- s1: key anchor on at f1, move, go to f2, key off, repose on f2
f1, f2 = 56, 62
step("s1.0 start", lambda: "octopus built")
step("s1.1 mid anchor on at %d" % f1, lambda: O.op_toggle(O.MID, f1), allowed={f1})
step("s1.2 move (tip pose) at %d" % (f1 + 3), lambda: O.drag(O.TIP, np.array([0.0, -0.12, 0.06]), f1 + 3), allowed={f1 + 3})
step("s1.3 go to %d, key off" % f2, lambda: O.op_toggle(O.MID, f2), allowed={f2})
r = None
def _repose(): global r; r = fight(f2, np.array([0.04, -0.03, 0.0])); return "reposed t07 by 50 mm on frame %d" % f2
step("s1.4 repose on %d" % f2, _repose, allowed={f2})
def _base_line(): fight(39, np.array([0.04, -0.03, 0.0]), jn=O.TIP); return "baseline: the same sort of drag on a free frame (39), free end"
step("s1.5 baseline drag on a free frame", _base_line, allowed={39})
# ---------------------------------------------------------------- s2: key the anchor on again at f2 and at f2 + k
k = 3
step("s2.1 anchor on again at %d" % f2, lambda: O.op_toggle(O.MID, f2), allowed={f2})
step("s2.2 anchor on at %d (inside / next)" % (f2 + k), lambda: O.op_toggle(O.MID, f2 + k), allowed={f2 + k})
step("s2.3 press again at %d" % (f2 + k), lambda: O.op_toggle(O.MID, f2 + k), allowed={f2 + k})
# ---------------------------------------------------------------- s3: erase a contact, undo, cancel a drag, scrub
snapc = O.contacts_text()
def _erase():
    O.h60.at(20); bpy.ops.ed.undo_push(message="before erase"); bpy.ops.puppet.pie_action(what="REMOVE_CONTACT", joint=O.MID); return "removed the contact holding 20"
step("s3.1 erase the wall contact (20)", _erase, allowed=set())
def _undo():
    bpy.ops.ed.undo(); G["PW"]._after_undo(); LIVE.S["dirty"] = True; O.sync(); return "ctrl+z"
step("s3.2 undo", _undo, allowed=set())
step("s3.3 cancel a drag half way (Esc) at 30", lambda: (O.drag_cancel(O.TIP, np.array([0.1, 0.1, 0.1]), 30), "cancelled")[1], allowed=set())
def _scrub():
    for f in list(range(1, 71, 3)) + list(range(70, 0, -2)): O.pose_at(f)
    return "scrubbed up and down"
step("s3.4 scrub back and forth", _scrub, allowed=set())
# ---------------------------------------------------------------- s4: playback order vs scrub order vs random order  (order_diff of the last step covers it); an explicit full report
Q = {f: O.pose_at(f) for f in F}; RES["s4_order"] = O.order_diff(Q, F); print("S4", RES["s4_order"])
# bake at the end: Live vs bake
Pb, b = O.bake_series(F)
if Pb is not None:
    RES["end_slip_live"] = [(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in O.slips(Q)]; RES["end_slip_bake"] = [(s["jn"], s["a"], s["e"], s["slip_max_mm"]) for s in O.slips(Pb)]
    RES["end_bake_vs_live_mm"] = round(max(float(np.linalg.norm(Pb[f] - Q[f], axis=1).max() * 1e3) for f in F), 3); print("END slip live", RES["end_slip_live"], "bake", RES["end_slip_bake"], "bake_vs_live", RES["end_bake_vs_live_mm"])
else: RES["bake_error"] = str(b); print("BAKE FAILED", b)
h60.G["OUT"] = OUT; h60.dump("%s.json" % TAG, RES)
