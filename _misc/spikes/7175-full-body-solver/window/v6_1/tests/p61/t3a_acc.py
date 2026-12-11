"""V61w (item 3): Live vs raw vs baked on one scene: hold error (whole and quarter frames), scrub-order independence, playback ms per frame, the bake (slices, seconds), the poses of Live vs baked. -- <out>   env P61_SCENE"""
import sys, os, json, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_SCENE", "tentacle")
G = scn61.open_scene(KIND, OUT); C, R, S, E, LAY = G["C"], G["R"], G["S"], G["E"], G["LAY"]
import puppet_v61_live as LIVE
rv.autokey(False); RES = dict(scene=KIND, contacts=[]); sc = rv.sc()
cons = E.holding(); RES["contacts"] = [(c["jn"], c["a"], c["b"], c["e"]) for c in cons]
rv.log("SCENE", KIND, RES["contacts"], "state", LIVE.S["state"], "layer", LAY.layer_parts(C)[0] is not None)
def frames_of(c): return [c["a"] + 0.25 * k for k in range(0, 4 * (c["e"] - c["a"]) + 1)]
def allpose(t):
    rv.at(int(math.floor(t)), t - math.floor(t)); R.rebind(); P, D = R.joint_world(); return np.array([R.to_world(p) for p in P])
allf = sorted({t for c in cons for t in frames_of(c)})
# plants: the animator's own pose at the first frame (live off)
LIVE.S["on"] = False; plant = {}
for c in cons: plant[c["jn"] + str(c["a"])] = allpose(c["a"])[rv.jidx(c["jn"])].copy()
P_raw = {t: allpose(t) for t in allf}; LIVE.S["on"] = True; LIVE.mark_dirty()
def err(Pd, tag):
    out = {}
    for c in cons:
        j = rv.jidx(c["jn"]); pl = plant[c["jn"] + str(c["a"])]; whole = [t for t in frames_of(c) if abs(t - round(t)) < 1e-9]; q = [t for t in frames_of(c)]
        out["%s %d-%d" % (c["jn"].split(":")[-1], c["a"], c["e"])] = dict(whole_max_mm=round(max(rv.mm(Pd[t][j], pl) for t in whole), 4), quarter_max_mm=round(max(rv.mm(Pd[t][j], pl) for t in q), 4))
    return out
RES["raw_err"] = err(P_raw, "raw")
# ---- LIVE
t0 = time.perf_counter(); P_live = {t: allpose(t) for t in allf}; RES["live_collect_s"] = round(time.perf_counter() - t0, 2)
RES["live_err"] = err(P_live, "live"); rv.log("LIVE_ERR", KIND, RES["live_err"]); rv.log("RAW_ERR", KIND, RES["raw_err"])
# ---- scrub order: random order, twice, against the first order
order = list(allf); random.Random(5).shuffle(order); P_rand = {t: allpose(t) for t in order}
RES["scrub_order_max_diff_mm"] = round(max(float(np.linalg.norm(P_rand[t] - P_live[t], axis=1).max() * 1e3) for t in allf), 6)
back = {t: allpose(t) for t in reversed(allf)}; RES["scrub_backwards_max_diff_mm"] = round(max(float(np.linalg.norm(back[t] - P_live[t], axis=1).max() * 1e3) for t in allf), 6)
rv.log("SCRUB", KIND, RES["scrub_order_max_diff_mm"], RES["scrub_backwards_max_diff_mm"])
# ---- playback emulation: frame_set forward over the whole animation
fs, fe = sc.frame_start, sc.frame_end
def play(n_rep=2):
    ts = []
    for rep in range(n_rep):
        for f in range(fs, fe + 1):
            t0 = time.perf_counter(); sc.frame_set(f); ts.append((time.perf_counter() - t0) * 1e3)
    return ts
LIVE.S["on"] = False; off = play(); LIVE.S["on"] = True; LIVE.mark_dirty(); sc.frame_set(fs)
c0 = LIVE.S["solved"]; on = play(); solved = LIVE.S["solved"] - c0
RES["playback"] = dict(frames=len(on), live_off_ms_mean=round(float(np.mean(off)), 2), live_on_ms_mean=round(float(np.mean(on)), 2), live_on_ms_max=round(float(np.max(on)), 2), solved_frames=solved,
                      ms_per_solved_frame=round(float(np.sum(on) - np.mean(off) * len(on)) / max(solved, 1), 2), fps_off=round(1000 / max(np.mean(off), 1e-6), 1), fps_on=round(1000 / np.mean(on), 1))
rv.log("PLAYBACK", KIND, RES["playback"])
# ---- BAKE
t0 = time.perf_counter(); ok, b = LIVE.bake_blocking(C); RES["bake"] = dict(ok=ok, seconds=round(time.perf_counter() - t0, 2), slices=(b.get("slices") if ok else None), pct=(b.get("pct") if ok else None), state=LIVE.S["state"], layer_keys=LAY.n_keys(C), msg=("" if ok else b))
rv.log("BAKE", KIND, RES["bake"])
if LIVE.S["state"] == "baked":
    c1 = LIVE.S["solved"]; P_bak = {t: allpose(t) for t in allf}; RES["live_idle_while_baked_solves"] = LIVE.S["solved"] - c1
    RES["baked_err"] = err(P_bak, "baked"); rv.log("BAKED_ERR", KIND, RES["baked_err"])
    strip = lambda t: any(c["e"] < t < c["e"] + 1 for c in cons)   # between the last held frame and the first free frame the bake fades the layer out (linear), Live ends the hold at the last held frame: a known difference, only visible between whole frames
    RES["live_vs_baked_pose_max_mm"] = round(max(float(np.linalg.norm(P_bak[t] - P_live[t], axis=1).max() * 1e3) for t in allf if not strip(t)), 4)
    RES["live_vs_baked_in_release_strips_max_mm"] = round(max([float(np.linalg.norm(P_bak[t] - P_live[t], axis=1).max() * 1e3) for t in allf if strip(t)] or [0.0]), 4)
    RES["live_vs_baked_hold_joint_max_mm"] = round(max(float(np.linalg.norm(P_bak[t][rv.jidx(c["jn"])] - P_live[t][rv.jidx(c["jn"])]) * 1e3) for c in cons for t in frames_of(c) if not strip(t)), 4)
    dd = {t: float(np.linalg.norm(P_bak[t] - P_live[t], axis=1).max() * 1e3) for t in allf}; whole_d = {t: v for t, v in dd.items() if abs(t - round(t)) < 1e-9}
    RES["live_vs_baked_whole_frames_pose_max_mm"] = round(max(whole_d.values()), 3); RES["live_vs_baked_worst_t"] = sorted(dd.items(), key=lambda kv: -kv[1])[:5]; RES["live_vs_baked_by_frame"] = {str(t): round(v, 2) for t, v in whole_d.items()}
    rv.log("LVB_DETAIL", KIND, RES["live_vs_baked_whole_frames_pose_max_mm"], RES["live_vs_baked_worst_t"])
    rv.log("LIVE_VS_BAKED", KIND, RES["live_vs_baked_pose_max_mm"], RES["live_vs_baked_hold_joint_max_mm"], "release strips", RES["live_vs_baked_in_release_strips_max_mm"], "live solves while baked:", RES["live_idle_while_baked_solves"])
    on2 = play(1); RES["playback_baked_ms_mean"] = round(float(np.mean(on2)), 2)
rv.dumpj("acc_%s.json" % KIND, RES)
