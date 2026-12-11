"""REVIEW v6.1, check C(6): the handler's footprint. -- <out> <kind>
Counts, per frame change and per idle timer tick, the live handler calls, solves, refreshes (re-reading keys + plants), depsgraph ACTION flags; idle = nothing changes, the 0.2 s timer ticks 50 times.
Also: handlers registered once / removed on unregister / persistent; the pose after disable (0 changed values); undo steps."""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
import puppet_v61_live as LIVE
sc = bpy.context.scene; res = dict(kind=KIND)
FLAGS = dict(n=0, action=0)
def spy(scene, depsgraph=None):
    FLAGS["n"] += 1
    try:
        if depsgraph is not None and depsgraph.id_type_updated('ACTION'): FLAGS["action"] += 1
    except Exception: pass
bpy.app.handlers.depsgraph_update_post.append(spy)
def snapc(): return dict(calls=LIVE.S["calls"], solved=LIVE.S["solved"], refreshes=LIVE.S["refreshes"], hits=LIVE.S.get("hits", 0), dg=FLAGS["n"], act=FLAGS["action"])
def delta(a, b): return {k: b[k] - a[k] for k in a}
rv.leave(); PW.tool_sync()
cons = C.contacts.holding(); mid = (cons[0]["a"] + cons[0]["e"]) // 2
# frame changes
s0 = snapc(); fr = list(range(sc.frame_start, sc.frame_end + 1)); t0 = time.perf_counter()
for f in fr: sc.frame_set(f)
res["play_1"] = dict(delta(s0, snapc()), frames=len(fr), ms=round((time.perf_counter() - t0) * 1e3 / len(fr), 2))
s0 = snapc(); t0 = time.perf_counter()
for f in fr: sc.frame_set(f)
res["play_2"] = dict(delta(s0, snapc()), frames=len(fr), ms=round((time.perf_counter() - t0) * 1e3 / len(fr), 2))
# idle: nothing changes, the window's 0.2 s timer ticks 50 times, at a held frame, in normal mode and in the tool
sc.frame_set(mid)
for mode in ("normal", "tool"):
    (rv.leave if mode == "normal" else rv.enter)(); s0 = snapc(); t0 = time.perf_counter()
    for _ in range(50): PW._watch()
    res["idle_50_ticks_" + mode] = dict(delta(s0, snapc()), ms_per_tick=round((time.perf_counter() - t0) * 1e3 / 50, 2))
rv.leave()
for ff in (cons[0]['a'] + 1, cons[0]['a'] + 3, cons[0]['a'] + 5):
    sc.frame_set(ff); s0 = snapc()
    for _ in range(20): PW._watch()
    res['idle_20_ticks_at_%d' % ff] = delta(s0, snapc())
# a key moved by the animator (Dope Sheet move of one key): does the handler see it?
fc = [f for f in rv.fcurves_of(rv.action()) if f.data_path.startswith("pose.bones") and "contact" not in f.data_path][0]; k = fc.keyframe_points[len(fc.keyframe_points) // 2]
s0 = snapc(); k.co.y += 0.05; k.handle_left.y += 0.05; k.handle_right.y += 0.05; fc.update(); R.vl.update(); flag = LIVE.S["dirty"]; PW._watch()
res["key_value_edit_from_python"] = dict(delta(s0, snapc()), dirty_after_edit=flag)
s0 = snapc(); fc.modifiers.new('NOISE'); R.vl.update(); flag = LIVE.S["dirty"]; PW._watch(); res["fcurve_modifier_added"] = dict(delta(s0, snapc()), dirty_after_edit=flag)
# handlers: registered once
H = bpy.app.handlers
res["handlers"] = {n: sum(1 for h in getattr(H, n) if getattr(h, "__module__", "").startswith("puppet")) for n in ("frame_change_post", "depsgraph_update_post", "save_pre", "save_post", "save_post_fail", "load_post", "undo_post", "redo_post")}
res["persistent"] = {h.__name__: bool(getattr(h, "_bpy_persistent", False)) for n in ("frame_change_post", "depsgraph_update_post", "load_post") for h in getattr(H, n) if getattr(h, "__module__", "").startswith("puppet")}
# undo steps: frame changes and the live solve add none
try:
    bpy.ops.ed.undo_push(message="a"); n0 = len([1 for _ in range(1)])
    wm = bpy.context.window_manager
    res["undo_note"] = "headless: undo stack length not readable; see rt61 / pie61 for undo exactness"
except Exception as e: res["undo_note"] = repr(e)
# disable: unregister gives the channels back; the pose = the raw animation at every frame
sc.frame_set(mid); live_mid = rv.Pw().copy(); act0 = rv.adump()
PW.unregister()
res["handlers_after_unregister"] = {n: sum(1 for h in getattr(H, n) if getattr(h, "__module__", "").startswith("puppet")) for n in ("frame_change_post", "depsgraph_update_post", "save_pre", "save_post", "save_post_fail", "load_post", "undo_post", "redo_post")}
res["timers_after_unregister"] = [bpy.app.timers.is_registered(f) for f in (PW._watch, PW._fade_tick)]
sc.frame_set(mid); R.vl.update(); off_mid = np.array([np.array(R.ob.matrix_world @ pb.head) for pb in R.ob.pose.bones])
res["action_rows_changed_by_disable"] = len(rv.adiff(act0, rv.adump())); res["prop_left"] = [k for k in R.ob.keys() if k.startswith("_puppet_live")]
# the raw animation, evaluated by a fresh read of the curves: compare with a second frame_set
sc.frame_set(mid + 1); sc.frame_set(mid); off2 = np.array([np.array(R.ob.matrix_world @ pb.head) for pb in R.ob.pose.bones])
res["after_disable_stable_mm"] = round(float(np.linalg.norm(off_mid - off2, axis=1).max() * 1e3), 4)
rv.log("IDLE", json.dumps(res, default=str)); rv.dumpj("idle_%s.json" % KIND, res)
