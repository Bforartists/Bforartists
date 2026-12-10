# sheet definitions for draw51r.py (exec'd there; `which` = list of sheet names, empty = all)
import json as _json
W1 = "w1/"


def want(n): return not which or n in which


def labs(npz):
    return _json.load(open(OUT + npz.replace(".npz", ".json")))


if want("poses"):
    for kind in ("plain", "rigify"):
        L = labs(W1 + "caps_%s_pics.npz" % kind)
        for part, idx in (("a", range(0, 6)), ("b", range(6, 12))):
            sheet("rv51_poses_%s_%s.png" % (kind, part), "%s, puppet preset: poses at the end of a 50-move drag (before release == after release)" % ("Plain biped" if kind == "plain" else "Rigify light biped"),
                  [dict(npz=W1 + "caps_%s_pics.npz" % kind, key="pose%02d" % i, head=L["pose%02d" % i][:38], cap="ghost: rest pose") for i in idx], size=(18, 10.5))

if want("revisit"):
    cols = [dict(npz=W1 + "caps_plain_revisit_feet.npz", key="revisit_puppet", head="plain | v5.1 | hand, feet pinned", cap="ghost: move 20\nsolid: move 199, same mouse point\n(random-walk path in between)"),
            dict(npz=W1 + "caps_plain_revisit_feet_noloose.npz", key="revisit_puppet", head="plain | review patch (no 2-iteration stages)", cap="ghost: move 20\nsolid: worst revisit (move 399)\nsame path")]
    if os.path.exists(OUT + "w3/caps_rigify_revisit_headtop.npz"):
        cols.append(dict(npz="w3/caps_rigify_revisit_headtop.npz", key="revisit_puppet", head="Rigify | v5.1 | head top, hips pinned", cap="ghost: move 20\nsolid: worst revisit, same mouse point"))
    if os.path.exists(OUT + "w3/caps_rigify_revisit_headtop_nl.npz"):
        cols.append(dict(npz="w3/caps_rigify_revisit_headtop_nl.npz", key="revisit_puppet", head="Rigify | review patch", cap="ghost: move 20\nsolid: worst revisit, same mouse point"))
    sheet("rv51_1_same_mouse_point.png", "Same mouse position during one drag, different pose (erratic mouse path, before release)", cols)

if want("carry"):
    sheet("rv51_3_carry.png", "Carry: hips dragged 300 mm sideways (puppet, end of the drag)", [
        dict(npz=W1 + "caps_plain_misc.npz", key="carry_hips_side_300_feet", head="plain | feet pinned", cap="ghost: rest\nsolid: hips 300 mm sideways\ntrunk and arms translate, no tilt"),
        dict(npz=W1 + "caps_rigify_misc.npz", key="carry_hips_side_300_feet", head="Rigify | feet pinned", cap="ghost: rest\nsolid: hips 300 mm sideways"),
        dict(npz=W1 + "caps_plain_misc.npz", key="carry_hips_side_300", head="plain | L hand pinned, R hand free", cap="ghost: rest\nsolid: hips 300 mm sideways\nchest tilts 45 deg, head 69 deg on chest"),
        dict(npz=W1 + "caps_rigify_misc.npz", key="carry_hips_side_300", head="Rigify | L hand pinned, R hand free", cap="ghost: rest\nsolid: hips 300 mm sideways")], views=("front",), size=(18, 8))

if want("carry2"):
    sheet("rv51_3b_carry_chest_head.png", "Carry: chest and head dragged, nothing pinned (puppet, end of the drag)", [
        dict(npz=W1 + "caps_plain_misc.npz", key="carry_chest_fwd_200", head="plain | chest fwd 200", cap="ghost: rest"),
        dict(npz=W1 + "caps_plain_misc.npz", key="carry_head_fwd_200", head="plain | head fwd 200", cap="ghost: rest"),
        dict(npz=W1 + "caps_rigify_misc.npz", key="carry_chest_fwd_200", head="Rigify | chest fwd 200", cap="ghost: rest"),
        dict(npz=W1 + "caps_rigify_misc.npz", key="carry_head_fwd_200", head="Rigify | head fwd 200", cap="ghost: rest")], views=("side",), size=(18, 8))

if want("rebase"):
    import numpy as _np
    cols = []
    for kind in ("plain", "rigify"):
        Z = _np.load(OUT + W1 + "caps_%s_misc.npz" % kind)
        X0 = Z["rebase_none|X"].astype(float); X1 = Z["rebase_onoff|X"].astype(float); P1 = Z["rebase_onoff|P"].astype(float); tg = Z["rebase_onoff|target"].astype(float)
        cols.append(dict(npz=W1 + "caps_%s_misc.npz" % kind, key=None, X0=X0, X1=X1, P1=P1, tgt=tg, head="%s | feet pinned" % kind,
                         cap="mouse back at the press point (1 mm off), before release\nghost: no pin touched during the drag\nsolid: hips pin switched on and off\nat the far point"))
    sheet("rv51_4_rebase.png", "A pin switched on and off mid-drag: the bent pose becomes the new rest, the body no longer comes back", cols, size=(14, 10))

if want("knee"):
    sheet("rv51_5_knee_and_reach_pop.png", "Knee drag up 300 fwd 200 (other foot pinned) and the one-move pop at the arm's reach limit", [
        dict(npz="w3/caps_plain_knee.npz", key="knee_puppet", head="plain | knee drag", cap="ghost: rest\nknee bends 69 deg, foot hangs"),
        dict(npz="w3/caps_rigify_knee.npz", key="knee_puppet", head="Rigify | knee drag", cap="ghost: rest\nknee stays straight (5.5 deg),\nfoot 390 mm in front of the knee\n(old solver the same)"),
        dict(npz="w3/caps_plain_reachpic.npz", key="reach_pop", head="plain | reach limit, 1 move", cap="ghost: move 155, solid: move 156\nmouse moved 0.5 mm,\nshoulder 32 mm / 12.8 deg"),
        dict(npz="w3/caps_rigify_reachpic.npz", key="reach_pop", head="Rigify | reach limit, 1 move", cap="ghost: move 154, solid: move 155\nmouse moved 0.5 mm,\nforearm 28 mm / 11 deg")], views=("side", "front"), size=(18, 10.5))
