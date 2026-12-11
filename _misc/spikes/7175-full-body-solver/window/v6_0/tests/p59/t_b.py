"""v5.9 d (direction B: puppet -> rig) and e (10 toggles in and out of the tool, edits on alternating sides, undo / redo) on the tentacle wall. Raw output tests/out/<tag>/tb.json"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h59, json, math, time, numpy as np, bpy
import tentacle_wall as TW
from h59 import G, at, mm
OUT = sys.argv[sys.argv.index("--") + 1]; FR = list(range(1, 61)); RES = {}
G.update(h59.init("tube", OUT)); C, R, S, E, V57, V59, PW = G["C"], G["R"], G["S"], G["E"], G["V57"], G["V59"], G["PW"]
TIP = "t12.tip"; jt = h59.jidx(TIP)
def UO(name, **kw):
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]): return getattr(bpy.ops.ed, name)(**kw)
def log(*a): print("TB", *a, flush=True)
TW.build(G); h59.autokey(True)
def cur(): return E.list()[0]
def plant(): c = cur(); return (E.plants.get(c.key()) or E.plant_of(c))["loc"].copy()
def tipd(frames, pl): return {f: (at(f), mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl)))[1] for f in frames}
def stale_count():
    st = E.load_stamp(); info, _ = E.read_all(st, convert=False); bad = 0; tot = 0
    for k, g in st["gen"].items():
        v = info.get(k)
        if v is None: bad += len(g); tot += len(g); continue
        tot += len(g); bad += len(g) - int(v["isgen"].sum())
    return bad, tot
PL0 = plant(); S0 = h59.series(FR)
# ---- d ---------------------------------------------------------------------------------------------------------------------------------------------
pre = h59.series(FR); at(28); cnt0 = h59.counts()
t0 = time.perf_counter(); res = h59.drag("t07", (0.0, 0.12 / math.sqrt(1), 0.0)); t_drag = (time.perf_counter() - t0) * 1e3
mv = mm(h59.Pw()[h59.jidx("t07")], pre[28][h59.jidx("t07")])
r = h59.refresh30(); post = h59.series(FR); dd = tipd(range(15, 41), PL0)
RES["d_drag"] = dict(joint_moved_mm=round(mv, 2), keyed_channels=res["keyed_channels"], tip_dist_after_release_frame28=round(dd[28], 3), tip_max_15_40_mm=round(max(dd.values()), 3), refresh_ms=round(r["ms"], 1), solved=r.get("solved"), max_slice_ms=round(max(r.get("slices") or [0]), 1),
                    msgs=list(C.contact_msgs), counts_before=cnt0, counts_after=h59.counts(), selected_bones=[p.name for p in R.pb if p.select], plant_drift_mm=round(mm(R.to_world(plant()), R.to_world(PL0)), 4))
log("d drag", RES["d_drag"])
RES["d_changed_frames_mm"] = {f: round(float(np.linalg.norm(post[f] - pre[f], axis=1).max()) * 1e3, 1) for f in range(15, 45)}
RES["d_playback_identical_mm"] = h59.playback_check(FR); log("d playback", RES["d_playback_identical_mm"])
# leave the tool and re-enter: pins at the plant, nothing jumps at the next press
PW.puppet_tool_now = lambda: False; h59.at(28); C.pins = {}; C.contact_pinned = set(); PW.puppet_tool_now = lambda: True
C.check_pins("tool"); pin = C.pins.get(TIP); at(28)
RES["d_reenter_pin_at_plant_mm"] = None if pin is None else round(mm(R.to_world(pin["loc"]), R.to_world(PL0)), 4)
# first-frame movement at the next press (target = where the joint is, 0.1 mm away: the first step of all joints)
for fr in (28, 20, 36):
    at(fr); P_a = h59.Pw(); d = C.begin_drag(h59.jidx("t07")); p0 = R.to_world(d.pose0.P[h59.jidx("t07")]); d.move(p0 + np.array([0.0001, 0, 0])); P_b = h59.Pw(); h59.rest(d); d.cancel(); C.end_drag()
    RES.setdefault("d_first_step_mm", {})[fr] = round(float(np.linalg.norm(P_b - P_a, axis=1).max()) * 1e3, 4)
log("d reenter", RES["d_reenter_pin_at_plant_mm"], RES["d_first_step_mm"])
# ---- e ---------------------------------------------------------------------------------------------------------------------------------------------
E_ = []; rng = np.random.default_rng(5)
base_counts = None
for it in range(10):
    side = "rig" if it % 2 == 0 else "tool"; row = dict(i=it, side=side)
    pre_series = h59.series(FR); pre_cache = h59.cache_values(); pre_ud = h59.user_digest(); pre_counts = h59.counts()
    UO("undo_push", message="pre %d" % it)
    h59.autokey(True)
    if side == "rig":
        h59.autokey(False); at(28); h59.rot_ctrl("t05", (0, 1, 0), float(rng.uniform(-4, 4))); h59.key_bone("t05", 28)
    else:
        at(34); h59.drag("t08", (0.0, 0.0, float(rng.uniform(-0.05, 0.05))))
    UO("undo_push", message="edit %d" % it)
    post_edit_ud = h59.user_digest()
    r = h59.refresh30(); post_series = h59.series(FR); post_cache = h59.cache_values(); post_counts = h59.counts()
    row.update(refresh_ms=round(r["ms"], 1), solved=r.get("solved"), tip_max_mm=round(max(tipd(range(15, 41), PL0).values()), 3), plant_drift_mm=round(mm(R.to_world(plant()), R.to_world(PL0)), 4), counts=post_counts, stale_keys=stale_count()[0])
    # undo the edit: exact against the state before the edit
    bpy.ops.ed.undo(); R.rebind(); E.job = None
    u_series = h59.series(FR); u_cache = h59.cache_values()
    row["undo_series_mm"] = round(max(float(np.linalg.norm(u_series[f] - pre_series[f], axis=1).max()) * 1e3 for f in FR), 5); row["undo_cache_same"] = h59.cache_diff(u_cache, pre_cache) == 0.0
    row["undo_user_keys_same"] = h59.user_digest() == pre_ud; row["undo_stale_keys"] = stale_count()[0]; row["undo_handler_status"] = E.status
    r2 = h59.refresh30()
    row["after_undo_refresh"] = dict(clean=r2.get("clean"), solved=r2.get("solved"))
    # redo: the edit is back with the cache as it was pushed (before the refresh): the handler must make it valid again
    bpy.ops.ed.redo(); R.rebind(); E.job = None; st_ = E.status
    row["redo_user_keys_same_as_edit"] = h59.user_digest() == post_edit_ud; row["redo_stale_before_refresh"] = stale_count()[0]
    sc_ = E.scan(); row["redo_scan_clean"] = sc_["clean"]; r3 = h59.refresh30(); rs = h59.series(FR)
    row["redo_series_vs_post_refresh_mm"] = round(max(float(np.linalg.norm(rs[f] - post_series[f], axis=1).max()) * 1e3 for f in FR), 4)
    row["redo_tip_max_mm"] = round(max(tipd(range(15, 41), PL0).values()), 3); row["redo_stale_after"] = stale_count()[0]; row["redo_refresh_solved"] = r3.get("solved")
    # toggle out and in of the tool
    PW.puppet_tool_now = lambda: False; at(28); PW.puppet_tool_now = lambda: True; C.check_pins("tool")
    E_.append(row); log("e", row)
RES["e"] = E_
RES["e_summary"] = dict(plant_drift_max_mm=max(r["plant_drift_mm"] for r in E_), user_keys=[r["counts"]["user"] for r in E_], generated=[r["counts"]["generated"] for r in E_], stale_max=max(max(r["stale_keys"], r["undo_stale_keys"], r["redo_stale_after"]) for r in E_), undo_max_mm=max(r["undo_series_mm"] for r in E_))
h59.dump("tb.json", RES); log("DONE")
