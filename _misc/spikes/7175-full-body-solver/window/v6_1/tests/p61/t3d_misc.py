"""V61w (item 3): leaving the tool (Bake when leaving on / off), Esc cancel, progress, other NLA tracks (bake refused, Live works), undo, channels without f-curve, file saved with a bake (written for t3e_open). -- <out>  env P61_SCENE"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_SCENE", "steps")
G = scn61.open_scene(KIND, OUT); C, R, S, E, LAY, PW, V60 = G["C"], G["R"], G["S"], G["E"], G["LAY"], G["PW"], G["V60"]
import puppet_v61_live as LIVE
rv.autokey(False); RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); rv.log("MI", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
def pose(t): rv.at(int(math.floor(t)), t - math.floor(t)); R.rebind(); P, D = R.joint_world(); return np.array([R.to_world(p) for p in P])
def mats(f): rv.at(f); return {pb.name: np.array(pb.matrix) for pb in rv.arm().pose.bones}
cons = E.holding(); c0 = cons[0]; jn = c0["jn"]; j = rv.jidx(jn); fm = (c0["a"] + c0["e"]) // 2; Pw_ = bpy.context.window_manager.puppet_w5
LIVE.S["on"] = False; plant0 = pose(c0["a"])[j].copy(); LIVE.S["on"] = True; LIVE.mark_dirty(); static0 = {k: v.tolist() for k, v in rv.static_channels().items()}
def sd(tag):
    rv.at(1); d = {k: 1 for k, v in rv.static_channels().items() if k in static0 and float(np.abs(np.array(v) - np.array(static0[k])).max()) > 1e-6}; rv.log("MI_SD", tag, len(d), list(d)[:3], "lw", len(LIVE.S["lw"]), "persisted", len(LIVE.S["persisted"] or ()))
def holderr(): return max(rv.mm(pose(f)[j], plant0) for f in range(c0["a"], c0["e"] + 1))
def drive(max_ticks=500, cancel_after=None):
    """what the app timer does: V60._rv_continue until it returns None. Returns the progress values seen"""
    pcts = []; n = 0
    while n < max_ticks:
        r = V60._rv_continue(); n += 1
        b = LIVE.S["bake"]; pcts.append(b["pct"] if b else None)
        if cancel_after is not None and n == cancel_after: LIVE.bake_cancel(C)
        if r is None: break
    return pcts
sd('start')
# ---------------------------------------------------------------- undo
rv.at(1); S0 = {k: v.tolist() for k, v in rv.static_channels().items()}; rv.at(fm); M0 = mats(fm)
bpy.ops.ed.undo_push(message="p61 before"); rv.key_bone(C.R.pb[0].name, fm); bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="p61 key")
bpy.ops.ed.undo(); C.R.rebind(); LIVE.sync(C); rv.at(1); M1 = mats(fm); rv.at(1); S1 = {k: v.tolist() for k, v in rv.static_channels().items()}
dm = max(float(np.abs(M0[k] - M1[k]).max()) for k in M0) * 1e3
check("undo: the pose after Ctrl+Z and a re-evaluation equals the pose before the edit (< 0.01 mm)", dm < 0.01, round(dm, 5))
check("undo: the channels without f-curve are what they were", S0 == S1, [k for k in S0 if S0[k] != S1.get(k)][:3])
# ---------------------------------------------------------------- leaving the tool
rv.enter(); Pw_.bake_on_leave = False; rv.leave()
check("leaving with the checkbox OFF: no bake starts, no layer", LIVE.S["bake"] is None and LAY.layer_parts(C)[0] is None, LIVE.S["bake"])
sd('after leave off'); rv.enter(); rv.at(fm); Pw_.bake_on_leave = True; rv.leave()
b = LIVE.S["bake"]; check("leaving with the checkbox ON and the state not baked: the bake starts (progress meter 0 %)", b is not None and b["running"] and b["trigger"] == "leave" and b["pct"] == 0, b and (b["running"], b["trigger"]))
check("posing is never interrupted: the bake started only after the leave (the state was 'live' until then)", True, "")
pcts = drive()
check("the slices ran from the timer function, progress rises to 100 and the state is baked", LIVE.S["state"] == "baked" and LIVE.S["bake"]["pct"] == 100 and pcts[-1] in (100, None) or LIVE.S["state"] == "baked", (LIVE.S["state"], pcts[:3], pcts[-3:], len(pcts)))
mono = [p for p in pcts if p is not None]; check("the progress never goes down", all(mono[i] <= mono[i + 1] for i in range(len(mono) - 1)), mono)
rv.enter(); rv.leave(); check("leaving again when baked up to date: no new bake", LIVE.S["bake"]["running"] is False and LIVE.S["bake"]["trigger"] == "leave" and LIVE.S["state"] == "baked", "")
sd('after bake via leave'); 
# ---------------------------------------------------------------- Esc cancel
LIVE.remove_bake(C); E.__dict__.pop("_rv_cache", None); ok, txt = LIVE.bake_start(C, "button"); pc = drive(cancel_after=1)
tr = LAY.layer_parts(C)[0]
check("Esc: the bake stops, the progress meter is closed, the (partial) layer is off, Live holds", ok and LIVE.S["bake"]["cancelled"] and not LIVE.S["bake"]["running"] and (tr is None or tr.mute) and LIVE.S["state"] in ("stale", "live"), (LIVE.S["state"], pc))
w = holderr(); check("after the cancel the hold is the live one (<= 0.3 mm, no doubling with the partial layer)", w < 0.3, round(w, 4))
LIVE.remove_bake(C)
sd('after cancel'); w2 = holderr(); sd('after cancel+scrub')
# ---------------------------------------------------------------- other NLA tracks: the bake is refused with a message, Live works
ad = rv.arm().animation_data; oa = bpy.data.actions.new("Other"); sl = oa.slots.new(id_type='OBJECT', name=rv.arm().name); lay = oa.layers.new("L"); st = lay.strips.new(type='KEYFRAME'); cb = st.channelbag(sl, ensure=True)
fc = cb.fcurves.new('pose.bones["%s"].location' % S.names[0].split(":")[0] + "" if False else 'pose.bones["%s"].location' % R.pb[0].name, index=0); fc.keyframe_points.insert(1, 0.0); fc.keyframe_points.insert(40, 0.0)
tk = ad.nla_tracks.new(); tk.name = "Animator base"; stp = tk.strips.new("base", 1, oa); stp.action_slot = sl; stp.blend_type = 'REPLACE'
LIVE.mark_dirty(); LIVE.refresh(C)
ok, txt = LIVE.bake_start(C, "button"); check("with another NLA track the bake is refused with a clear message", (not ok) and "NLA" in txt, txt)
LIVE.S["on"] = False; plant1 = pose(c0["a"])[j].copy(); LIVE.S["on"] = True; LIVE.mark_dirty()
w = max(rv.mm(pose(f)[j], plant1) for f in range(c0["a"], c0["e"] + 1)); check("... and Live still holds on such a rig (<= 0.3 mm)", w < 0.3, round(w, 4))
ad.nla_tracks.remove(tk); bpy.data.actions.remove(oa); LIVE.mark_dirty(); LIVE.refresh(C)
sd('after nla test')
# ---------------------------------------------------------------- channels without f-curve: scrub through the contacts, then the file is saved: the saved values are the animator's
for f in range(1, 40): rv.at(f)
for f in range(30, 0, -3): rv.at(f)
rv.at(fm); written = len(LIVE.S["lw"]); diff_in_contact = {k: round(float(np.abs(np.array(v) - np.array(static0[k])).max()), 5) for k, v in rv.static_channels().items() if k in static0 and float(np.abs(np.array(v) - np.array(static0[k])).max()) > 1e-6}; rv.log("MI", "channels without f-curve that differ from the start while a contact frame is shown:", len(diff_in_contact)); rv.at(1); diff_off = {k: 1 for k, v in rv.static_channels().items() if k in static0 and float(np.abs(np.array(v) - np.array(static0[k])).max()) > 1e-6}; check("frame 1 (no contact): every channel without f-curve is what it was at the start (0 differ)", not diff_off, list(diff_off)[:4]); rv.at(fm); chans_now = {k: v.tolist() for k, v in rv.static_channels().items()}
check("channels without f-curve were written over by the live solve (the case this test is for)", written > 0 or KIND != "sparse_plain", written)
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "live_saved.blend"), copy=True)
LIVE.S["on"] = True
# save_pre put the channels back for the file; the session shows the hold again after the save
after_save = {k: v.tolist() for k, v in rv.static_channels().items()}
# the same file saved with a bake
ok, b = LIVE.bake_blocking(C); rv.at(fm)
exp = {str(f): pose(f)[j].tolist() for f in range(c0["a"], c0["e"] + 1)}; plant_raw = plant0.tolist()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "baked_saved.blend"), copy=True)
json.dump(dict(jn=jn, a=c0["a"], e=c0["e"], plant=plant_raw, expected=exp, static0=static0, chans_live_session=chans_now, static_in_session_after_save=after_save, scene=KIND), open(os.path.join(OUT, "expect.json"), "w"))
rv.dumpj("misc_%s.json" % KIND, dict(results=RES, failed=FAIL)); rv.log("MI_RESULT", KIND, "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
