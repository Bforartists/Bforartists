"""V62 (item 1): the hold that cannot be met (the key wins, the tool says so), a body-control edit (hips), and an edit followed by a bake (bake = Live at the edited frame).
args: <out> <kind> <case: break|bake_edit> <ctrl> <frame> <amount> <how: autokey|move>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *
OUT, KIND, CASE, CTRL, FRAME, AMT, HOW = A[0], A[1], A[2], A[3], float(A[4]), float(A[5]), A[6]
open_scene(KIND, OUT); rv.autokey(False); f = int(FRAME); rv.enter(); tick(3)
ed = edit_key(CTRL, f, AMT, how=HOW); a1 = after_key(CTRL, f, ed); info("after the key", {k: v for k, v in a1.items() if k != "P"})
check("the keyed control is exactly as keyed", a1["ctrl_value_diff"] < 1e-6, a1["ctrl_value_diff"]); check("explicit edit recorded", a1["explicit_active"], EDIT.X["active"])
if CASE == "break":
    err = contact_err(f); check("the contact is broken by the key (N mm > 1)", err > 1.0, err)
    check("the viewport line says it plainly: frame and millimetres", ("your key at frame %d breaks the contact by" % f) in a1["line"] and ("%.0f mm" % err) in a1["line"], (a1["line"], err))
    check("the break is listed (S[breaks]) for the sidebar", f in LIVE.S["breaks"] and abs(LIVE.S["breaks"][f] - err) < 1.0, LIVE.S["breaks"]); rv.at(f + 1); tick(2); check("the next frame does not say it (the break is only at the keyed frame)", "breaks the contact" not in LIVE.overlay_line(C())[0], LIVE.overlay_line(C())[0])
    rv.at(f); tick(2); check("back on the frame: the line again", "breaks the contact by" in LIVE.overlay_line(C())[0], LIVE.overlay_line(C())[0])
    ch, added = action_rows_changed(rv.adump()); rep_w, _ = repeat_diff(); check("same pose on every visit", rep_w < 1e-6, rep_w)
    rv.at(f); tick(2); check("the bone itself never moved: the control shows the key on every visit (0.0)", float(np.abs(R().channel_value(CTRL) - ed["ch_rot"]).max()) < 1e-6, float(np.abs(R().channel_value(CTRL) - ed["ch_rot"]).max()))
    # sidebar line (drawn into a recording layout in the window; here the data it draws)
    import puppet_v62_edit as EDIT_; info("the sidebar text", EDIT_.breaks_text(f, LIVE.S["breaks"][f]).capitalize())
else:
    P_live = {t: pose_at(t) for t in range(int(f - 4), int(f + 5))}; ok, b = LIVE.bake_blocking(C()); tick(3); st = LIVE.S["state"]; check("baked", st == "baked", st)
    # layer ON (what plain Blender would show) vs Live: the solve behind the bake is the same one
    tr = LAY_ = G["LAY"].layer_parts(C())[0]; LIVE.S["on"] = False; tr.mute = False; R().ob.update_tag(); R().vl.update(); P_bake = {}
    for t in P_live: rv.at(t); P_bake[t] = rv.Pw().copy()
    tr.mute = True; R().ob.update_tag(); R().vl.update(); LIVE.S["on"] = True
    d = {t: dmax(P_live[t], P_bake[t]) for t in P_live}; info("bake (layer on) vs Live, whole frames around the edit (mm)", d)
    check("at the edited frame the bake shows what Live shows (<= 1.5 mm)", d[f] <= 1.5, d[f]); check("on every whole frame around it (<= 5 mm)", max(d.values()) <= 5.0, max(d.values()))
    ch = R().channel_value(CTRL); rv.at(f); tick(2); check("Live still keeps the control as keyed after the bake", float(np.abs(R().channel_value(CTRL) - ed["ch_rot"]).max()) < 1e-6)
finish("extra_%s_%s_%s_%g" % (CASE, KIND, CTRL.split(":")[-1], AMT))
