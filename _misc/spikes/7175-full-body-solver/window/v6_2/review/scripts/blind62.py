"""REVIEW v6.2 copy of blind61 (the keys are read once before the contacts are made). REVIEW v6.1, check C (1-4): my own blind scenes, built from scratch on a copy (an existing animation, contacts keyed directly afterwards, as an animator adds them to a shot).
-- <out> <kind> <scene>     kind plain | rigify | steps | tentacle ; scene: dense | sparse | prepared
Measured: hold error (loc mm / rot deg) on whole and quarter frames, raw error, scrub-order differences (forward / backward / random / jumps), the same with a
slowed solver clock (x6: what a busy machine does to the kit's time budgets), playback cost per frame, and the one-way promise (action values changed)."""
import sys, os, json, math, time, random, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, SCN = A[0], A[1], A[2]
G = rv.init(KIND, OUT); C, R, S, V60, PW = G["C"], G["R"], G["S"], G["V60"], G["PW"]
import puppet_v61_live as LIVE, puppet as pp
sc = bpy.context.scene; res = dict(kind=KIND, scene=SCN)
def jname(*names):
    for n in names:
        for s in S.names:
            if s.split(":")[-1] == n or s == n: return s
    for n in names:
        for s in S.names:
            if n.lower() in s.lower() and not s.endswith(".tip"): return s
    return None
up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world
LIVE.S["on"] = False
if SCN in ("dense", "sparse"):
    sc.frame_start = 1; sc.frame_end = 40
    hips = jname("Hips", "hips", "torso"); lf = jname("LeftFoot", "foot.L", "foot_L"); rf = jname("RightFoot", "foot.R", "foot_R"); rh = jname("RightHand", "hand.R", "hand_R"); head = jname("Head", "head"); chest = jname("Spine2", "chest", "spine.003", "Spine1")
    hctrl = [it[0] for it in R.plan(C.mode)][0]
    if SCN == "dense":   # every control keyed on 1, 10, 20, 30, 40; the hips walk forward and bob, the chest turns: an animation made without any contact
        for k, f in enumerate((1, 10, 20, 30, 40)):
            rv.at(f)
            if f > 1: rv.drag(hips, fwd * 0.05 * H + up * (0.015 if k % 2 else -0.015) * H, ak=False); rv.drag(chest, lat * (0.02 if k % 2 else -0.02) * H, ak=False); rv.drag(rh, (fwd * (1 if k % 2 else -1) + up * 0.5) * 0.06 * H, ak=False)
            rv.key_all(f)
        LIVE.mark_dirty(); PW.tool_sync()   # RV62: the 0.2 s timer reads the animation before the contacts are made (as in a window; the harness key writer does not flag the action)
        import puppet_v62_edit as _E2; rv.log("PROBE after first read", "dirty", LIVE.S["dirty"], "refreshes", LIVE.S["refreshes"], "detected", _E2.X["detected"], "keysnap", None if _E2.X["keysnap"] is None else len(_E2.X["keysnap"]))
        res["contacts_made"] = [("lfoot loc", 1, 14, "from frame 1"), ("rfoot loc", 8, 22, "overlaps"), ("lfoot loc row", 14, 24, "second contact in a row (1->2)"), ("head rot", 10, 20, "rotation"), ("rhand loc", 30, None, "open to the end")]
        V60.key_prop(C, lf, "loc", 1, True, 1); V60.key_prop(C, lf, "loc", 14, True, 2); V60.key_prop(C, lf, "loc", 24, False)
        V60.key_prop(C, rf, "loc", 8, True); V60.key_prop(C, rf, "loc", 22, False)
        V60.key_prop(C, head, "rot", 10, True); V60.key_prop(C, head, "rot", 20, False)
        V60.key_prop(C, rh, "loc", 30, True)
    else:                # sparse: only the root control keyed (1, 20, 40); the legs and spine have no f-curve. Contacts: left foot 5-14, the chest (root-near) 20-28
        rv.at(1); rv.key_bone(hctrl, 1); rv.at(20); rv.move_ctrl(hctrl, fwd * 0.06 * H + up * -0.02 * H); rv.key_bone(hctrl, 20); rv.at(40); rv.move_ctrl(hctrl, fwd * 0.06 * H); rv.key_bone(hctrl, 40)
        V60.key_prop(C, lf, "loc", 5, True); V60.key_prop(C, lf, "loc", 15, False); V60.key_prop(C, chest, "loc", 20, True); V60.key_prop(C, chest, "loc", 29, False)
        res["contacts_made"] = [("lfoot loc", 5, 14, "legs without f-curve"), ("chest loc", 20, 28, "root-near joint")]
import puppet_v62_edit as _E3; rv.log("PROBE before on", "detected", _E3.X["detected"], "tool", _E3.X["tool"], "resync", _E3.X["resync"])
LIVE.S["on"] = True; LIVE.mark_dirty(); rv.leave(); PW.tool_sync()
rv.log("PROBE after on", "detected", _E3.X["detected"], "last", len(_E3.X["last"]))
cons = C.contacts.holding(); res["contacts"] = [(c["jn"], c["kind"], c["a"], c["e"], c["b"]) for c in cons]
def frames_of(c): return [c["a"] + 0.25 * k for k in range(0, 4 * (c["e"] - c["a"]) + 1)]
allf = sorted({t for c in cons for t in frames_of(c)})
def pose(t):
    rv.at(t); R.rebind(); P, D = R.joint_world(); return np.array([R.to_world(p) for p in P]), np.array(D)
def snapshot(order): return {t: pose(t) for t in order}
# raw (live off) and plants = the animator's pose at the first frame
LIVE.S["on"] = False; LIVE.undo_writes(C); raw = snapshot(allf + [float(c["a"]) for c in cons]); LIVE.S["on"] = True; LIVE.mark_dirty()
def err(Px):
    out = {}
    for c in cons:
        j = rv.jidx(c["jn"]); P0, D0 = raw[float(c["a"])]; w = []; q = []
        for t in frames_of(c):
            P, D = Px[t]
            if c["kind"] == "loc": e = rv.mm(P[j], P0[j])
            else: M = D[j] @ D0[j].T; e = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(M) - 1) / 2))))
            (w if abs(t - round(t)) < 1e-9 else q).append(e)
        out["%s %s %d-%d" % (c["jn"].split(":")[-1], c["kind"], c["a"], c["e"])] = dict(whole=round(max(w), 3), quarter=round(max(q + w), 3), unit="mm" if c["kind"] == "loc" else "deg")
    return out
res["raw_err"] = err(raw)
act0 = rv.adump()
t0 = time.perf_counter(); live = snapshot(allf); res["live_collect_s"] = round(time.perf_counter() - t0, 2); res["live_err"] = err(live)
def diff(a, b): return round(max(float(np.linalg.norm(a[t][0] - b[t][0], axis=1).max() * 1e3) for t in a if t in b), 4)
rs = random.Random(11)
o_rand = list(allf); rs.shuffle(o_rand)
res["scrub_random_vs_fwd_mm"] = diff(snapshot(o_rand), live); res["scrub_back_vs_fwd_mm"] = diff(snapshot(list(reversed(allf))), live)
jumps = []
for _ in range(60): t = rs.choice(allf); jumps.append(t)
J = {}
for t in jumps:
    P = pose(t)
    if t in J: J[t] = max(J[t], float(np.linalg.norm(P[0] - live[t][0], axis=1).max() * 1e3))
    else: J[t] = float(np.linalg.norm(P[0] - live[t][0], axis=1).max() * 1e3)
res["scrub_jumps_vs_fwd_mm"] = round(max(J.values()), 4)
# python frame_set with subframes and playback backwards
res["frame_set_back_whole_vs_fwd_mm"] = diff({t: pose(t) for t in sorted([t for t in allf if t == int(t)], reverse=True)}, live)
# a busy machine: the kit's clock runs 6x faster (budgets are cut 6x earlier)
real = time.perf_counter
class _T:  # stands in for the module `time` inside the kit
    def __getattr__(self, k): return getattr(time, k)
    @staticmethod
    def perf_counter(): return real() * 6.0
pp.time = _T()
slow = snapshot(allf); res["slow_clock_vs_normal_mm"] = diff(slow, live); res["slow_clock_err"] = err(slow)
pp.time = time
# cost: frame_set over the whole animation, live off / on
def play(n=2):
    ts = []
    for _ in range(n):
        for f in range(sc.frame_start, sc.frame_end + 1): t0 = real(); sc.frame_set(f); ts.append((real() - t0) * 1e3)
    return ts
LIVE.S["on"] = False; LIVE.undo_writes(C); off = play(); LIVE.S["on"] = True; LIVE.mark_dirty(); c0 = LIVE.S["solved"]; on = play(); ns = LIVE.S["solved"] - c0
res["cost"] = dict(off_ms=round(float(np.mean(off)), 2), on_ms_mean=round(float(np.mean(on)), 2), on_ms_max=round(float(np.max(on)), 1), solved=ns, frames=len(on), per_solved_ms=round((float(np.sum(on)) - float(np.mean(off)) * len(on)) / max(ns, 1), 1))
# a second pass over the same frames: does anything repeat work (a result cache would make it free)?
c0 = LIVE.S["solved"]; on2 = play(1); res["cost"]["second_loop_ms_mean"] = round(float(np.mean(on2)), 2)
# one-way promise: the animator's action after everything above
res["action_rows_changed"] = len(rv.adiff(act0, rv.adump()))
rv.log("BLIND", json.dumps(res, default=str))
rv.dumpj("blind_%s_%s.json" % (KIND, SCN), res)
import puppet_v62_edit as _E; rv.log("EDITS", len(_E.X["active"]), sorted(_E.X["active"])[:8], "detected", _E.X["detected"])
