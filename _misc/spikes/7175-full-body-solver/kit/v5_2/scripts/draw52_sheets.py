# sheet definitions for draw52.py (exec'd there; `which` = list of sheet names, empty = all)
import json as _json


def want(n): return not which or n in which


def labs(npz): return _json.load(open(OUT + npz.replace(".npz", ".json")))


def PC(v, k): return "pic_%s_%s/caps_%s_pic.npz" % (v, k, k)
def PATH(v, k): return "%s_%s/caps_%s_path.npz" % ("m51" if v == "51" else "m52d", k, k)
def VN(v): return "v5.1" if v == "p51" or v == "51" else "v5.2"


if want("reach"):
    cols = []
    for k in ("plain", "rigify"):
        for v in ("p51", "p52"):
            cols.append(col(PC(v, k), "reach_pop", "%s | %s" % ("plain" if k == "plain" else "Rigify", VN(v)), "hand pulled out through the reach limit\n0.5 mm of mouse per move, nothing pinned\nghost: the move before, solid: the largest jump"))
    sheet("v52_1_reach_limit_before_after.png", "Crossing the reach limit: the biggest single-move change of the pose, v5.1 against v5.2", cols, views=("front", "side"))

if want("detour"):
    cols = []
    for k, lab, key in (("plain", "foot, other foot pinned, target in reach", "path_foot_inreach"), ("rigify", "chest, feet pinned, target in reach", "path_chest_inreach")):
        for v in ("51", "52"):
            n = PATH(v, k)
            cols.append(col(n, key + "_via_out_of_reach", "%s | %s | %s" % ("plain" if k == "plain" else "Rigify", lab, VN(v)), "same end point reached by a detour via out of reach\nghost: direct drag, solid: the detour", k1="X", p1="P", ghost_from=(n, key + "_straight|X")))
    sheet("v52_2_same_mouse_point_detour_before_after.png", "Same mouse point, reached directly and by a detour (before release): v5.1 against v5.2", cols, views=("front", "side"), size=(18, 11))

if want("toggle"):
    cols = []
    for k in ("plain", "rigify"):
        for v in ("p51", "p52"):
            cols.append(col(PC(v, k), "toggle_still", "%s | %s" % ("plain" if k == "plain" else "Rigify", VN(v)), "feet pinned, hand far out of reach, mouse still\nghost: before the first toggle\nsolid: after 10 toggles of the left hand pin"))
    sheet("v52_3_toggle_mouse_still_before_after.png", "Switching a pin on and off ten times with the mouse still: v5.1 against v5.2", cols, views=("front", "side"))

if want("carry"):
    for sname, key, title in (("v52_4_carry_rotation_hips_side_before_after.png", "carry_hips_side_300", "hips 300 mm sideways, left hand pinned, right hand free"),
                              ("v52_4b_carry_rotation_head_top_before_after.png", "carry_head_top_250_fwd", "head top dragged 250 mm forward, hips pinned"),
                              ("v52_4c_carry_rotation_chest_fwd_before_after.png", "carry_chest_fwd_200", "chest dragged 200 mm forward, nothing pinned")):
        cols = []
        for k in ("plain", "rigify"):
            for v in ("p51", "p52"):
                cols.append(col(PC(v, k), key, "%s | %s" % ("plain" if k == "plain" else "Rigify", VN(v)), "ghost: rest\nsolid: end of the drag"))
        sheet(sname, "Carry with rotation: " + title, cols, views=("front", "side"), size=(18, 11))

if want("poses"):
    for kind in ("plain", "rigify"):
        L = labs(PC("p52", kind))
        for part, idx in (("a", range(0, 6)), ("b", range(6, 12))):
            sheet("v52_5_poses_%s_%s.png" % (kind, part), "%s, v5.2 puppet preset: poses at the end of a 50-move drag" % ("Plain biped" if kind == "plain" else "Rigify light biped"),
                  [col(PC("p52", kind), "pose%02d" % i, L["pose%02d" % i][:38], "ghost: rest pose") for i in idx], size=(18, 10.5))
