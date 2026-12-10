"""REVIEW v6.2 (B): the bake muted while working, switched on only inside a save. args: out kind case
cases: real_save (File > Save as it really happens: copy=False, then Ctrl+S again; the dirty flag) | fail_save (the write fails: save_pre runs, save_post does not)
       | copy_save (Save a copy: what the state says afterwards) | other_nla (a rig with another NLA track) | noise (Noise modifier: does the state flicker, does the cache thrash)
       | reopen <file> (the saved file opened WITH the add-on) """
import sys, os, json, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p62"))
import h62
from h62 import *
import puppet_v60 as V60
OUT, KIND, CASE = A[0], A[1], A[2]
open_scene(KIND, OUT); rv.autokey(False); LAY = G["LAY"]
c0 = cons()[0]; a0, e0 = c0["a"], c0["e"]; FR_ = [a0 + 0.25 * k for k in range(4 * (e0 - a0) + 1)]
RES_ = dict(kind=KIND, case=CASE, code=rv.CODE)


def layer(): return LAY.layer_parts(C())[0]


def hold_err():
    j = rv.jidx(c0["jn"]); rv.at(a0); tick(0); pl = rv.Pw()[j].copy(); w = 0.0
    for f in FR_: rv.at(f); tick(0); w = max(w, float(np.linalg.norm(rv.Pw()[j] - pl) * 1e3))
    return round(w, 3)


def joint_args():
    J = R().map["joints"][c0["jn"]]; return [J["bone"], ("tail" if J.get("end") == "tail" else "head"), a0, e0]


seen = {}
def spy_pre(*a): tr = layer(); seen.setdefault("pre", []).append(None if tr is None else bool(tr.mute))
def spy_post(*a): tr = layer(); seen.setdefault("post", []).append(None if tr is None else bool(tr.mute))
bpy.app.handlers.save_pre.append(spy_pre); bpy.app.handlers.save_post.append(spy_post)

rv.enter(); tick(3)
if CASE in ("real_save", "fail_save", "copy_save"):
    ok, b = LIVE.bake_blocking(C()); tick(3); RES_["state_after_bake"] = LIVE.state_text(C())
    mid = (a0 + e0) // 2; rv.at(mid); tick(2); P0 = rv.Pw().copy()
    if CASE == "real_save":
        p = os.path.join(OUT, "real_saved.blend"); bpy.ops.wm.save_as_mainfile(filepath=p)   # File > Save As (the session's file becomes this one)
        RES_["dirty_right_after_save"] = bpy.data.is_dirty; RES_["layer_muted_after"] = bool(layer().mute)
        tick(2); RES_["dirty_after_2_ticks"] = bpy.data.is_dirty
        rv.at(mid + 1); tick(1); rv.at(mid); tick(1); RES_["dirty_after_scrub"] = bpy.data.is_dirty
        RES_["state_after_save"] = LIVE.state_text(C()); RES_["pose_after_vs_before_mm"] = dmax(rv.Pw().copy(), P0)
        bpy.ops.wm.save_mainfile(); tick(2); RES_["dirty_after_ctrl_s"] = bpy.data.is_dirty; RES_["seen_mute_in_handlers"] = dict(seen)
        RES_["hold_live_after"] = hold_err(); json.dump(joint_args(), open(os.path.join(OUT, "args.json"), "w"))
    elif CASE == "copy_save":
        p = os.path.join(OUT, "copy.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); tick(2)
        RES_["state_after_copy"] = LIVE.state_text(C()); RES_["session_file"] = bpy.data.filepath; RES_["session_file_holds_bake"] = "?" if not bpy.data.filepath else "the session file itself was not written"
    else:
        bad = os.path.join(OUT, "no_such_folder", "x", "fail.blend")
        try: bpy.ops.wm.save_as_mainfile(filepath=bad, copy=True); RES_["save_raised"] = False
        except Exception as e: RES_["save_raised"] = repr(e)[:200]
        RES_["seen"] = dict(seen); RES_["saving_flag_before_tick"] = LIVE.S["saving"]; RES_["layer_muted_before_tick"] = bool(layer().mute)
        RES_["pose_before_tick_vs_before_mm"] = dmax(rv.Pw().copy(), P0)
        tick(1); RES_["layer_muted_after_tick"] = bool(layer().mute); RES_["pose_after_tick_vs_before_mm"] = dmax(rv.Pw().copy(), P0)
        rv.at(mid + 1); tick(1); rv.at(mid); tick(1); RES_["pose_after_frame_change_vs_before_mm"] = dmax(rv.Pw().copy(), P0); RES_["state"] = LIVE.state_text(C())
elif CASE == "reopen":
    RES_["layer_in_file_muted"] = None if layer() is None else bool(layer().mute)
    tick(2); RES_["layer_muted_after_first_read"] = None if layer() is None else bool(layer().mute); RES_["state"] = LIVE.state_text(C()); RES_["hold"] = hold_err()
    rep_w, _ = repeat_diff(FR_); RES_["repeat_mm"] = rep_w
elif CASE == "other_nla":
    ad = rv.arm().animation_data; act = bpy.data.actions.new("other_layer"); tr = ad.nla_tracks.new(); tr.name = "animator layer"
    st = tr.strips.new("other", int(a0), act); tick(2)
    LIVE.mark_dirty(); tick(2); RES_["hold_live_with_other_track"] = hold_err()
    ok, b = LIVE.bake_blocking(C()); RES_["bake"] = [ok, str(b)[:200]]; RES_["tracks"] = [t.name for t in ad.nla_tracks]; RES_["state"] = LIVE.state_text(C())
elif CASE == "noise":
    ok, b = LIVE.bake_blocking(C()); tick(3); RES_["state0"] = LIVE.S["state"]
    ctrl = [it[0] for it in R().plan(C().mode)][3]
    fc = [f for f in rv.fcurves_of(rv.action()) if f.data_path.startswith('pose.bones["%s"]' % ctrl)][0]; m = fc.modifiers.new('NOISE'); m.strength = 2.0; R().vl.update()
    r0 = LIVE.S["refreshes"]; states = []
    for k in range(20): tick(1); states.append(LIVE.S["state"])
    RES_["states_over_20_ticks"] = sorted(set(states)); RES_["refreshes_in_20_ticks"] = LIVE.S["refreshes"] - r0
    # playback through the contact twice with the Noise on: refreshes and cache hits
    r0 = LIVE.S["refreshes"]; h0 = LIVE.S.get("hits", 0); s0 = LIVE.S["solved"]
    for loop in range(2):
        for f in range(a0, e0 + 1): rv.at(f); tick(0)
    RES_["playback_2_loops"] = dict(refreshes=LIVE.S["refreshes"] - r0, hits=LIVE.S.get("hits", 0) - h0, solves=LIVE.S["solved"] - s0, frames=2 * (e0 - a0 + 1))
    r0 = LIVE.S["refreshes"]
    for k in range(10): tick(1)
    RES_["refreshes_idle_10_ticks_after"] = LIVE.S["refreshes"] - r0
    fc.modifiers.remove(m); R().vl.update(); tick(3); RES_["state_after_removing"] = LIVE.S["state"]
json.dump(RES_, open(os.path.join(OUT, "sav.json"), "w"), indent=1, default=str); rv.log("SAV", json.dumps(RES_, default=str))
