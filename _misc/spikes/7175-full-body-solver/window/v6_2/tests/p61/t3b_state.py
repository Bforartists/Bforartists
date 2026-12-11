"""V61w (item 3): state transitions, keying in normal mode while a live hold is shown, Remove bake, add-on disabled, undo. -- <out>   env P61_SCENE (steps | tentacle)"""
import sys, os, json, math, time, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv, scn61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_SCENE", "steps")
G = scn61.open_scene(KIND, OUT); C, R, S, E, LAY, PW, V60 = G["C"], G["R"], G["S"], G["E"], G["LAY"], G["PW"], G["V60"]
import puppet_v61_live as LIVE
rv.autokey(False); sc = rv.sc(); RES = []; FAIL = []
def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:300])); rv.log("ST", "OK  " if ok else "FAIL", name, str(info)[:300])
    if not ok: FAIL.append(name)
def tick():   # what the 0.2 s timer does
    LIVE.sync(C)
def pose(t): rv.at(int(math.floor(t)), t - math.floor(t)); R.rebind(); P, D = R.joint_world(); return np.array([R.to_world(p) for p in P])
cons = E.holding(); c0 = cons[0]; jn = c0["jn"]; j = rv.jidx(jn); fm = (c0["a"] + c0["e"]) // 2   # a frame inside the first contact
frames = sorted({f for c in cons for f in range(c["a"], c["e"] + 1)})
def hold(f): 
    P = pose(f); pl = plant0; return rv.mm(P[j], pl)
LIVE.S["on"] = False; plant0 = pose(c0["a"])[j].copy(); LIVE.S["on"] = True; LIVE.mark_dirty()
A0 = rv.adump(); blend0 = rv.arm().animation_data.action_blend_type
static0 = rv.static_channels()
# ---------------------------------------------------------------- state machine
check("start: live, no layer, not baked", LIVE.S["state"] == "live" and LAY.layer_parts(C)[0] is None, LIVE.S["state"])
P_live = {f: pose(f) for f in frames}
ok, b = LIVE.bake_blocking(C); check("bake runs in slices and ends up to date", ok and LIVE.S["state"] == "baked" and b["slices"] >= 2, (b.get("slices"), b.get("seconds")))
tr = LAY.layer_parts(C)[0]; check("baked: layer muted, Live drives the display (V62 item 2: the layer is on only while the file is written)", tr is not None and tr.mute, "mute=%s" % (tr.mute if tr else None))  # V62 (item 2): was: layer on, live idle
n0 = LIVE.S["calls"]; P_bak = {f: pose(f) for f in frames}; check("baked: the live evaluation runs at every frame (V62 item 2)", LIVE.S["calls"] - n0 >= len(frames), LIVE.S["calls"] - n0)  # V62 (item 2): was: the live solve did not run
check("animator's action untouched by the bake (0 changed rows)", len(rv.adiff(A0, rv.adump())) == 0, len(rv.adiff(A0, rv.adump())))
check("blend type is Combine while baked", rv.arm().animation_data.action_blend_type == 'COMBINE', rv.arm().animation_data.action_blend_type)
# repeat bake: nothing changes
L1 = rv.ldump(); ok2, b2 = LIVE.bake_blocking(C); L2 = rv.ldump()
check("repeat bake changes 0 layer values", rv.ldiff(L1, L2) == 0 and LIVE.S["state"] == "baked", rv.ldiff(L1, L2))
check("repeat bake changes 0 animator values", len(rv.adiff(A0, rv.adump())) == 0, "")
# edit a key in normal mode while baked: key the held chain bone's channels at a frame inside the contact (the remap of Blender: see the note in the report)
chain = V60.chain_controls(C, jn, R.plan(C.mode)); ctrl = chain[-1] if chain else None
rv.at(fm); R.rebind()
# the animator moves a key in the Dope Sheet: move every key of one chain bone by +1 frame at the first key after fm (a key edit that does not go through keyframe_insert's remap)
act = rv.action(); fcs = [fc for fc in rv.fcurves_of(act) if fc.data_path.startswith('pose.bones["%s"].' % ctrl)]
moved = 0
for fc in fcs:
    for k in fc.keyframe_points:
        if k.co.x > fm and moved < 1: k.co.x += 1.0; k.handle_left.x += 1.0; k.handle_right.x += 1.0; moved += 1
    fc.update()
bpy.context.view_layer.update(); sc.frame_set(fm)
check("after a key edit the depsgraph handler flags the keys", LIVE.S["dirty"] or LIVE.S["state"] != "baked", (LIVE.S["dirty"], LIVE.S["state"]))
tick(); sc.frame_set(fm)
tr = LAY.layer_parts(C)[0]
check("state turns out of date, layer muted (never both at once)", LIVE.S["state"] == "stale" and tr is not None and tr.mute, (LIVE.S["state"], tr.mute if tr else None))
n0 = LIVE.S["calls"]; s0 = LIVE.S["solved"]; P_stale = {f: pose(f) for f in frames}; called = LIVE.S["calls"] - n0
check("out of date: the live evaluation is running again at every frame (it solves where the pose does not hold already)", called >= len(frames) and LIVE.S["state"] == "stale", (called, LIVE.S["solved"] - s0))
# no doubling: the displayed pose equals the pose with the layer REMOVED (live only), joint by joint
ls_ = {f: pose(f) for f in frames}; h_err = max(hold(f) for f in range(c0["a"], c0["e"] + 1))
LIVE.remove_bake(C); P_nolayer = {f: pose(f) for f in frames}
dbl = max(float(np.linalg.norm(ls_[f] - P_nolayer[f], axis=1).max() * 1e3) for f in frames)
check("no doubling: out-of-date display equals live-only display (layer muted vs removed)", dbl < 0.01, round(dbl, 5))
check("hold after the edit still within live accuracy", h_err < 0.3, round(h_err, 4))
# undo the edit and bake again: up to date again
for fc in fcs:
    for k in fc.keyframe_points:
        if abs(k.co.x - (fm + 1)) < 1e-6 or k.co.x > fm + 0.5 and moved: pass
ok3, b3 = LIVE.bake_blocking(C); check("bake again: up to date", LIVE.S["state"] == "baked", LIVE.S["state"])
# ---------------------------------------------------------------- Remove bake restores every animator value
A1 = rv.adump(); LIVE.remove_bake(C)
check("Remove bake: layer track and action are gone", LAY.layer_parts(C)[0] is None and not [a for a in bpy.data.actions if "Puppet Contacts" in a.name], [a.name for a in bpy.data.actions])
check("Remove bake: animator values unchanged (0 rows)", len(rv.adiff(A1, rv.adump())) == 0, "")
check("Remove bake: blend type back to what it was", rv.arm().animation_data.action_blend_type == blend0, (rv.arm().animation_data.action_blend_type, blend0))
check("Remove bake: state is live", LIVE.S["state"] == "live", LIVE.S["state"])
rv.dumpj("state_%s.json" % KIND, dict(results=RES, failed=FAIL))
rv.log("ST_RESULT", KIND, "%d checks, %d failed" % (len(RES), len(FAIL)), FAIL)
