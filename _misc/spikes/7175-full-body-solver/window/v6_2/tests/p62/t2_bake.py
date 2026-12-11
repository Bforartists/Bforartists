"""V62 (item 2): the bake never sits between the animator and their keys. args: <out> <kind: tentacle|steps> <case>
cases: never_both | save | reload <saved.blend> <saved.json> | remap | leave | modifier
Everything goes through the functions the window calls (tool_sync = the 0.2 s timer, bake_blocking = the slices the timer runs, save_as_mainfile = File > Save, keyframe_insert = Auto key / I key)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
import puppet_v60 as V60
from mathutils import Quaternion
OUT, KIND, CASE = A[0], A[1], A[2]
open_scene(KIND, OUT); rv.autokey(False); LAY = G["LAY"]; E = C().contacts
c0 = cons()[0]; a0, e0 = c0["a"], c0["e"]
if KIND == "tentacle": CTRL, FX = "t10", 27
else: CTRL, FX = "mixamorig:RightUpLeg", 15
FRAMES = [a0 + 0.25 * k for k in range(4 * (e0 - a0) + 1)]
def layer(): return LAY.layer_parts(C())[0]
def hold_err(frames=None):
    j = rv.jidx(c0["jn"]); rv.at(a0); tick(1); pl = rv.Pw()[j].copy(); w = 0.0
    for f in (frames or FRAMES): rv.at(f); tick(0); w = max(w, float(np.linalg.norm(rv.Pw()[j] - pl) * 1e3))
    return round(w, 3)
def joint_args():
    J = R().map["joints"][c0["jn"]]; return dict(bone=J["bone"], end=("tail" if J.get("end") == "tail" else "head"), a=a0, e=e0)

rv.enter(); tick(3)
if CASE == "never_both":
    ok, b = LIVE.bake_blocking(C()); tick(2)
    check("the bake was made and is up to date", LIVE.S["state"] == "baked" and layer() is not None, (LIVE.S["state"], rv.layer_state()))
    muted_all = True; solved0 = LIVE.S["solved"]; P_with = {}
    for f in FRAMES:
        rv.at(f); tick(0); muted_all = muted_all and bool(layer().mute); P_with[f] = rv.Pw().copy()
    check("the bake layer is muted on every quarter frame (Live drives the display)", muted_all)
    check("Live solves while a bake is up to date (solves counted on the held frames)", LIVE.S["solved"] > solved0 or LIVE.S["hits"] > 0 if "hits" in LIVE.S else LIVE.S["solved"] > solved0, (solved0, LIVE.S["solved"]))
    he = hold_err(); check("the hold with the bake present (muted): <= 0.3 mm over every quarter frame", he <= 0.3, he)
    LIVE.remove_bake(C()); tick(3); P_without = {}
    for f in FRAMES: rv.at(f); tick(0); P_without[f] = rv.Pw().copy()
    d = max(dmax(P_with[f], P_without[f]) for f in FRAMES); check("display with the muted bake = display without any bake on every quarter frame (Live and baked never both act: 0.0 mm)", d < 1e-6, d)
    info("the layer was never on while working", dict(muted_all=muted_all))
    finish("never_both_" + KIND)
elif CASE == "save":
    seen = {}
    def spy_pre(*a): tr = layer(); seen["pre_mute"] = None if tr is None else bool(tr.mute)
    def spy_post(*a): tr = layer(); seen["post_mute"] = None if tr is None else bool(tr.mute)
    bpy.app.handlers.save_pre.append(spy_pre); bpy.app.handlers.save_post.append(spy_post)
    p0 = os.path.join(OUT, "saved_live.blend"); bpy.ops.wm.save_as_mainfile(filepath=p0, copy=True); tick(2)
    check("live, nothing baked: the state text says Not baked and no bake is on disk", LIVE.state_text(C())[0] == "live" and not LIVE.disk_has_bake(C()), LIVE.state_text(C()))
    LIVE.bake_blocking(C()); tick(3); st, txt = LIVE.state_text(C()); check("baked, not saved yet: the text says the file on disk does not hold it", st == "baked" and "not saved yet" in txt and not LIVE.disk_has_bake(C()), txt)
    rv.at(FX); tick(2); P_before = rv.Pw().copy(); ch_before = R().channel_value(CTRL).copy()
    p1 = os.path.join(OUT, "saved_baked.blend"); seen.clear(); bpy.ops.wm.save_as_mainfile(filepath=p1, copy=True); tick(2)
    check("save_pre: the up-to-date bake layer is ON while the file is written", seen.get("pre_mute") is False, seen)
    check("save_post: the layer is muted again (the session stays live)", bool(layer().mute), seen)
    st, txt = LIVE.state_text(C()); check("after the save the text says the file on disk holds this bake", st == "baked" and LIVE.disk_has_bake(C()) and "file on disk holds this bake" in txt, txt)
    rv.at(FX); tick(2); check("the pose after the save is the pose before it (0.0 mm) and the channels too", dmax(rv.Pw().copy(), P_before) < 1e-6 and float(np.abs(R().channel_value(CTRL) - ch_before).max()) < 1e-9, (dmax(rv.Pw().copy(), P_before)))
    poses = {str(f): pose_at(f).tolist() for f in (a0, (a0 + e0) / 2, e0 - 0.5, e0)}; json.dump(dict(poses=poses, args=joint_args(), ctrl=CTRL, frame=FX, ch=ch_before.tolist()), open(os.path.join(OUT, "saved_baked.json"), "w"))
    # a key after the bake: stale; saved stale: the layer stays off in the file
    rv.leave(); rv.at(FX); tick(2); rv.rot_ctrl(CTRL, (1, 0, 0), 8); rv.key_bone(CTRL, FX); R().vl.update(); tick(3)
    st, txt = LIVE.state_text(C()); check("a key after the bake: out of date, and the text says the file will not hold the contacts, and what is on disk", st == "stale" and "bake again" in txt and "older bake" in txt, txt)
    p2 = os.path.join(OUT, "saved_stale.blend"); seen.clear(); bpy.ops.wm.save_as_mainfile(filepath=p2, copy=True); tick(2)
    check("saving a stale bake: the layer is NOT switched on", seen.get("pre_mute") is True, seen)
    st, txt = LIVE.state_text(C()); check("after saving the stale state the disk holds no up-to-date bake", not LIVE.disk_has_bake(C()), txt)
    json.dump(joint_args(), open(os.path.join(OUT, "plain_args.json"), "w")); finish("save_" + KIND)
elif CASE == "reload":
    d = json.load(open(A[3])); open_ = None
    tr = layer(); check("the saved file comes with the bake layer present", tr is not None)
    rv.enter(); tick(3); check("after the first read the layer is muted (Live)", bool(layer().mute), layer().mute); st, txt = LIVE.state_text(C()); check("state baked, and the file on disk holds this bake", st == "baked" and LIVE.disk_has_bake(C()), txt)
    worst = 0.0
    for k, v in d["poses"].items(): worst = max(worst, dmax(pose_at(float(k)), np.array(v)))
    check("every frame saved shows the same pose after the reload (<= 0.01 mm)", worst <= 0.01, worst); he = hold_err(); check("the hold after the reload <= 0.3 mm", he <= 0.3, he)
    rep_w, _ = repeat_diff(); check("same pose on every visit after the reload", rep_w < 1e-6, rep_w); finish("reload_" + KIND)
elif CASE == "remap":
    use = os.environ.get("RV_BAKE", "0") == "1"
    if use: LIVE.bake_blocking(C()); tick(3)
    rv.leave(); rv.at(FX); tick(3); P0 = rv.Pw().copy(); rv.rot_ctrl(CTRL, (1, 0, 0), 5.0); q_shown = tuple(R().pb[CTRL].rotation_quaternion); rv.key_bone(CTRL, FX); R().vl.update()
    kv = [0.0] * 4
    for fc in rv.fcurves_of(rv.action()):
        if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % CTRL: kv[fc.array_index] = fc.evaluate(FX)
    ang = math.degrees(Quaternion(q_shown).rotation_difference(Quaternion(kv)).angle); tick(3); Pt = rv.Pw().copy()
    info("bake up to date: %s; stored key vs the rotation the animator made (degrees)" % use, round(ang, 5)); check("the stored key equals what the animator made (< 0.001 deg), with or without an up-to-date bake", ang < 0.001, ang)
    np.save(os.path.join(OUT, "P_%d.npy" % int(use)), Pt); json.dump(dict(bake=use, key_vs_shown_deg=ang, state=LIVE.S["state"]), open(os.path.join(OUT, "remap.json"), "w")); finish("remap_%s_%d" % (KIND, use))
elif CASE == "leave":
    Pw_ = bpy.context.window_manager.puppet_w5; Pw_.bake_on_leave = True; rv.enter(); tick(2); rv.at(FX); tick(1)
    rv.leave(); started = bool(LIVE.S["bake"] and LIVE.S["bake"].get("running")); check("leaving the tool with the option on starts the bake", started)
    mutes = []; n = 0
    while LIVE.S["bake"] and LIVE.S["bake"].get("running") and n < 2000:
        r = V60._rv_continue(); n += 1; tr = layer(); mutes.append(None if tr is None else bool(tr.mute))
        if r is None: break
    tick(2); check("the bake finished: up to date", LIVE.S["state"] == "baked", LIVE.S["state"]); check("the layer is muted at the end (Live drives the display)", bool(layer().mute), layer().mute)
    info("slices", n); check("the layer was muted between every slice", all(m for m in mutes if m is not None), mutes[:20])
    he = hold_err(); check("the hold after the leave-bake <= 0.3 mm", he <= 0.3, he); finish("leave_" + KIND)
elif CASE == "modifier":
    LIVE.bake_blocking(C()); tick(3); st0 = LIVE.S["state"]; check("baked, up to date", st0 == "baked", st0)
    fc = [f for f in rv.fcurves_of(rv.action()) if f.data_path.startswith('pose.bones["%s"]' % CTRL)][0]; m = fc.modifiers.new('NOISE'); m.strength = 2.0; R().vl.update(); tick(3)
    check("an F-curve modifier added under an up-to-date bake: the state turns out of date (the slow timer sees it)", LIVE.S["state"] == "stale", LIVE.S["state"]); info("text", LIVE.state_text(C())[1])
    fc.modifiers.remove(m); R().vl.update(); tick(3); check("the modifier removed: the bake is not up to date either (it was kept stale until baked again) or equal again", LIVE.S["state"] in ("stale", "baked"), LIVE.S["state"])
    finish("modifier_" + KIND)
