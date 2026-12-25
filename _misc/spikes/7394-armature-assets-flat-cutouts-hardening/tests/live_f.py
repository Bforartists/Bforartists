# SPDX-License-Identifier: GPL-2.0-or-later
"""F7: flat rigs with real (simulated) mouse events in a real window. -- <backend> <tag> <scenario> ; the character file is opened by the launcher.
scenarios: front (drop arm, correct by clicks, undo in the adjust mode, build, one Ctrl+Z, redo, leg into the same armature, pose),
           side (arm and leg of a side view), parents (the question, Replace / Keep, Ctrl+Z), refuse (body, one picture), ask (one-piece arm: click to split), perf"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import live_p as P
import bpy
from mathutils import Vector, Matrix
from bfa_rigging import drop, adjust as A, flat_ui as FU

SCEN = L.ARGS[2]
T = json.load(open(bpy.data.filepath[:-6] + ".json"))
TIMES = dict(state=[], draw=[])
_ms, _df = drop.make_state, FU.draw_fills


def _timed_state(*a, **k):
    t0 = time.perf_counter()
    r = _ms(*a, **k)
    TIMES["state"].append((time.perf_counter() - t0) * 1000)
    return r


def _timed_draw(items):
    t0 = time.perf_counter()
    _df(items)
    TIMES["draw"].append(((time.perf_counter() - t0) * 1000, time.perf_counter()))


drop.make_state, FU.draw_fills = _timed_state, _timed_draw


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH']


def at(limb, i, f):
    v = list(T["joints"][limb].values())
    return L.view_to_window(Vector(v[i]).lerp(Vector(v[i + 1]), f))


def parents():
    return {o.name: (o.parent.name if o.parent else None, o.parent_type, o.parent_bone, tuple(round(x, 4) for r in o.matrix_world for x in r)) for o in meshes()}


def rigs():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith("Old rig")]


def bones():
    o = bpy.context.object
    if o is None or o.type != 'ARMATURE':
        return 0
    return len(o.data.edit_bones) if o.mode == 'EDIT' else len(o.data.bones)


def chosen():
    m = FU.model()
    return (sorted(m["chosen"]), [sorted(s) for s in m["slots"]]) if m else None


def setup():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    w, a = L.area3d()
    a.spaces[0].shading.type = 'MATERIAL'
    yield from L.frame_on(meshes(), 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    L.check("Armature Edit Mode with the shelf", bpy.context.mode == 'EDIT_ARMATURE' and L.active_shelf() == "VIEW3D_AST_bfa_rig_parts", mode=bpy.context.mode, shelf=L.active_shelf())


def drop_on(part, p, name):
    yield from L.drag_part(part, p)
    yield L.sleep(0.8)
    st = L.state()
    L.OUT.setdefault("drag_state", {})[name] = dict(kind=st.get("kind"), flat=st.get("flat") is not None, refused=st.get("flat_refused"), reason=st.get("reason"))
    L.screenshot(name + "_drag")
    yield from L.release_at(p)
    yield L.sleep(1.0)


def press_build(name):
    """the green check of the tool settings bar"""
    shot = L.screenshot(name + "_before_build")
    x = P.green_check_x(shot)
    L.check(name + ": Build button found", x is not None, x=x)
    if x is not None:
        yield from P.click((x + 20, P.sy(93)), settle=1.5)


def ctrl_z(shift=False):
    L.send('MOUSEMOVE', 'NOTHING', 700, 500)
    yield L.sleep(0.2)
    yield from E.key('Z', 700, 500, ctrl=True, shift=shift)
    yield L.sleep(1.0)


def pose(limb_word, name):
    rig = rigs()[0]
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones.get(limb_word)
    if pb is None:
        L.check(name + ": control " + limb_word, False, have=[b.name for b in rig.pose.bones if "ik" in b.name.lower()][:20])
        return
    bpy.context.view_layer.update()
    pb.matrix = Matrix.Translation((0.05, 0.0, 0.18)) @ pb.matrix
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield L.sleep(0.8)
    L.screenshot(name)


def front():
    yield from setup()
    before_p = parents()
    yield from drop_on("arm", at("arm.L", 1, 0.5), "01_arm")
    L.check("the drop opens the adjust mode with the three pieces", A.active() and chosen() and len(chosen()[0]) == 3, chosen=chosen())
    L.screenshot("02_adjust")
    L.OUT["fills"] = [(c[:3], n) for c, n in FU.DRAW_LOG]
    all3 = chosen()
    hand = at("arm.L", 2, 0.55)
    yield from P.click(hand)
    L.check("click on the hand: out of the limb", A.active() and len(chosen()[0]) == 2, chosen=chosen(), blocked=FU.blocked())
    L.screenshot("03_hand_out")
    yield from P.click(at("arm.L", 2, 0.9))          # further down the hand: the Hand tip handle now sits on its upper part
    L.check("click again: back in", chosen() == all3, chosen=chosen())
    fore = at("arm.L", 1, 0.5)
    L.send('MOUSEMOVE', 'NOTHING', *fore)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *fore, shift=True)
    yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *fore, shift=True)
    yield L.sleep(0.8)
    L.check("Shift+click on the forearm: it moves to the next segment", chosen() is not None and chosen() != all3 and len(chosen()[0]) == 3, chosen=chosen())
    L.screenshot("04_shifted")
    yield from ctrl_z()
    L.check("Ctrl+Z in the adjust mode takes the click back", chosen() == all3, chosen=chosen(), active=A.active())
    yield from press_build("05")
    L.check("Build: one armature, pieces on bones", not A.active() and len(rigs()) == 1 and sum(1 for v in parents().values() if v[1] == 'BONE') == 3, rigs=[o.name for o in rigs()], bones=bones(),
            parented=[n for n, v in parents().items() if v[1] == 'BONE'])
    L.check("nothing moved by the build", all(max(abs(a - b) for a, b in zip(before_p[n][3], v[3])) < 1e-3 for n, v in parents().items()))
    L.screenshot("06_built")
    built_p, built_n = parents(), bones()
    yield from ctrl_z()
    L.check("one Ctrl+Z: asset gone, parents as before", parents() == before_p and bones() < built_n and bpy.context.mode == 'EDIT_ARMATURE', bones=bones(), mode=bpy.context.mode)
    L.screenshot("07_undone")
    yield from ctrl_z(shift=True)
    L.check("redo", parents() == built_p and bones() == built_n, bones=bones())
    yield from drop_on("leg", at("leg.L", 0, 0.5), "08_leg")
    L.check("leg drop opens the adjust mode", A.active(), chosen=chosen())
    L.screenshot("09_leg_adjust")
    yield from press_build("10")
    L.check("still one armature, six pieces on bones", len(rigs()) == 1 and sum(1 for v in parents().values() if v[1] == 'BONE') == 6, rigs=[o.name for o in rigs()], bones=bones())
    L.screenshot("11_two_limbs")
    yield from pose("ik_hand.L", "12_posed")


def side():
    yield from setup()
    yield from drop_on("arm", at("arm.L", 1, 0.5), "01_arm")
    c = chosen()
    L.check("side view, near arm: only its own pieces", c is not None and all(i.endswith(".L") and i.split(".")[0] in ("upper_arm", "forearm", "hand") for i in c[0]) and len(c[0]) == 3, chosen=c)
    L.screenshot("02_adjust")
    yield from press_build("03")
    yield from drop_on("leg", at("leg.L", 1, 0.5), "04_leg")
    c = chosen()
    L.check("side view, near leg: only its own pieces", c is not None and all(i.endswith(".L") and i.split(".")[0] in ("thigh", "shin", "foot") for i in c[0]) and len(c[0]) == 3, chosen=c)
    L.screenshot("05_leg_adjust")
    yield from press_build("06")
    L.check("one armature", len(rigs()) == 1, rigs=[o.name for o in rigs()], bones=bones())
    yield from pose("ik_foot.L", "07_posed")


def parents_q():
    yield from setup()
    before_p = parents()
    for mode, tag in (("REPLACE", "r"), ("KEEP", "k")):
        yield from drop_on("arm", at("arm.L", 1, 0.5), tag + "1_arm")
        yield from press_build(tag + "2")
        L.check(mode + ": Build asks before replacing parents", A.active() and A.ADJ.get("ask_parent"), questions=FU.parent_questions())
        shot = L.screenshot(tag + "3_question")
        x = P.green_check_x(shot)
        L.check(mode + ": answer button found", x is not None, x=x)
        L.OUT["replace_x"] = x
        if x is None:
            return
        yield from P.click((x + (20 if mode == "REPLACE" else 95), P.sy(93)), settle=1.5)
        onbone = [n for n, v in parents().items() if v[1] == 'BONE']
        L.check(mode + ": built, " + ("pieces on bones" if mode == "REPLACE" else "parents kept"), not A.active() and (len(onbone) == 3 if mode == "REPLACE" else parents() == before_p and bones() > 1), onbone=onbone, bones=bones())
        L.screenshot(tag + "4_built")
        yield from ctrl_z()
        L.check(mode + ": one Ctrl+Z restores parents and places", parents() == before_p, changed=[n for n, v in parents().items() if v != before_p[n]])


def refuse():
    yield from setup()
    one = "whole" in bpy.data.objects
    n0 = len(rigs()[0].data.edit_bones)
    spot = at("arm.L", 0, 0.5) if one else L.view_to_window((Vector(T["joints"]["arm.L"]["shoulder"]) + Vector(T["joints"]["arm.R"]["shoulder"])) / 2 - Vector((0, 0, 0.2)))
    yield from drop_on("arm", spot, "01")
    st = L.OUT["drag_state"]["01"]
    L.check("refused with a reason", st["refused"] is not None and not A.active(), state=st)
    L.check("nothing built", len(rigs()) == 1 and len(rigs()[0].data.edit_bones) == n0 and all(v[0] is None for v in parents().values()), bones=bones())
    L.screenshot("02_after")


def ask():
    yield from setup()
    yield from drop_on("arm", at("arm.L", 0, 0.5), "01_arm")
    L.check("one-piece arm: the adjust mode asks for a joint, Build waits", A.active() and bool(FU.pending()) and FU.blocked(), blocked=FU.blocked() if A.active() else None)
    L.screenshot("02_asks")
    v = list(T["joints"]["arm.L"].values())
    k = FU.pending()[0]
    yield from P.click(L.view_to_window(Vector(v[k])))
    L.check("one click places it, Build enabled", A.active() and not FU.blocked(), blocked=FU.blocked() if A.active() else None)
    L.screenshot("03_placed")
    yield from press_build("04")
    L.check("built", not A.active() and bones() > 1, bones=bones())
    yield from pose("ik_hand.L", "05_posed")


def perf():
    yield from setup()
    p0 = at("arm.L", 0, 0.5)
    yield from L.drag_part("arm", p0)
    yield L.sleep(1.0)
    first = max(TIMES["state"]) if TIMES["state"] else None
    TIMES["state"].clear()
    TIMES["draw"].clear()
    pts = [at("arm.L", i % 3, 0.2 + 0.1 * (i % 6)) for i in range(18)] + [at("leg.L", i % 3, 0.3 + 0.1 * (i % 5)) for i in range(12)]
    t0 = time.perf_counter()
    n = 0
    while time.perf_counter() - t0 < 4.0:
        L.send('MOUSEMOVE', 'NOTHING', *pts[n % len(pts)])
        n += 1
        yield L.sleep(0.02)
    dt = time.perf_counter() - t0
    st = sorted(TIMES["state"])
    dr = sorted(x for x, _t in TIMES["draw"])
    L.OUT["perf"] = dict(first_state_ms=round(first, 1), moves=n, seconds=round(dt, 2), states=len(st), state_median_ms=round(st[len(st) // 2], 2), state_max_ms=round(st[-1], 1),
                         redraws_per_s=round(len(dr) / dt, 1), moves_per_s=round(n / dt, 1), draw_median_ms=round(dr[len(dr) // 2], 2) if dr else None, draw_max_ms=round(dr[-1], 1) if dr else None)
    L.check("hover measured", bool(st), **L.OUT["perf"])
    L.send('ESC', 'PRESS', *p0)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'RELEASE', *p0)
    yield L.sleep(0.5)


def drag():
    yield from setup()
    yield from drop_on("arm", at("arm.L", 1, 0.5), "01_arm")
    joints = lambda: [tuple(round(x, 4) for x in A.ADJ["parts"][0]["pos"][n]) for n in FU.model()["names"]]
    j0 = joints()
    elbow = L.view_to_window(Vector(j0[1]))
    yield from P.drag(elbow, (elbow[0] + 30, elbow[1] + 10))
    j1 = joints()
    L.check("dragging the elbow handle moves that joint only, in the plane", A.active() and j1[1] != j0[1] and j1[0] == j0[0] and j1[2] == j0[2] and abs(j1[1][1] - j0[1][1]) < 1e-3, before=j0[1], after=j1[1])
    L.screenshot("02_dragged")
    yield from ctrl_z()
    L.check("Ctrl+Z takes the drag back", joints()[1] == j0[1], now=joints()[1])
    L.send('MOUSEMOVE', 'NOTHING', 700, 500)
    yield L.sleep(0.2)
    yield from E.key('F', 700, 500)
    j2 = joints()
    L.check("F flips the root end", A.active() and FU.model()["flip"] and abs(j2[0][2] - j0[3][2]) < 0.1, root=j2[0], was_tip=j0[3])
    L.screenshot("03_flipped")
    yield from E.key('F', 700, 500)
    L.check("F again: back", joints() == j0)
    yield from E.key('ESC', 700, 500)
    L.check("Esc leaves without building", not A.active() and len(rigs()[0].data.edit_bones) == 1, bones=bones())


def labels():
    return [p["label"] for p in A.ADJ.get("parts", [])] if A.active() else []


def active_label():
    return A.ADJ["parts"][A.ADJ["sel"]]["label"] if A.active() else None


def key_at(k, p, **kw):
    L.send('MOUSEMOVE', 'NOTHING', *p)
    yield L.sleep(0.3)
    yield from E.key(k, p[0], p[1], **kw)
    yield L.sleep(0.4)


def multi():
    """several drops, one Build"""
    yield from setup()
    before_p = parents()
    empty = (700, 500)
    yield from drop_on("arm", at("arm.L", 1, 0.5), "01_arm")
    L.check("first drop: adjust mode, one limb, as before", A.active() and labels() == ["Arm.L"], limbs=labels(), chosen=chosen())
    L.screenshot("02_one")
    one = chosen()
    yield from drop_on("leg", at("leg.L", 0, 0.45), "03_leg")
    L.check("second drop from the shelf adds a limb, the first stays", labels() == ["Arm.L", "Leg.L"] and active_label() == "Leg.L", limbs=labels(), active=active_label())
    yield from drop_on("arm", at("arm.R", 1, 0.5), "04_arm_r")
    yield from drop_on("leg", at("leg.R", 0, 0.45), "05_leg_r")
    torso = next(o for o in meshes() if "torso" in o.name.lower() or "chest" in o.name.lower())
    c = sum((torso.matrix_world @ Vector(v) for v in torso.bound_box), Vector()) / 8
    yield from drop_on("spine", L.view_to_window(c), "06_spine")
    L.check("five limbs in one session", len(labels()) == 5, limbs=labels(), blocked=FU.blocked())
    L.screenshot("07_five")
    L.check("nothing built yet", len(rigs()[0].data.edit_bones) == 1 and parents() == before_p)
    fore = at("arm.L", 1, 0.5)
    yield from P.click(fore)
    L.check("a click on a limb's piece makes that limb active, the piece stays", active_label() == "Arm.L" and chosen() == one, active=active_label(), chosen=chosen())
    L.screenshot("08_arm_active")
    yield from key_at('X', empty)
    L.check("X removes the active limb only", A.active() and len(labels()) == 4 and "Arm.L" not in labels(), limbs=labels(), bones=len(rigs()[0].data.edit_bones))
    L.screenshot("09_removed")
    yield from ctrl_z()
    L.check("Ctrl+Z brings the removed limb back", len(labels()) == 5 and "Arm.L" in labels(), limbs=labels())
    yield from drop_on("arm", at("arm.L", 0, 0.4), "10_again")
    st = L.OUT["drag_state"]["10_again"]
    L.check("a drop on a piece another limb holds is refused", len(labels()) == 5 and st["refused"] is not None, state=st)
    hand = at("arm.L", 2, 0.9)
    A_ = active_label()
    yield from P.click(at("arm.R", 1, 0.5))
    L.check("click the other arm: it is active", active_label() == "Arm.R", before=A_, active=active_label())
    held = chosen()
    L.send('MOUSEMOVE', 'NOTHING', *fore)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *fore, shift=True)
    yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *fore, shift=True)
    yield L.sleep(0.8)
    both = [p["model"]["chosen"] for p in A.ADJ["parts"]]
    flatn = [i for x in both for i in x]
    L.check("Shift+click on another limb's piece moves it, one limb only", chosen() != held and len(flatn) == len(set(flatn)), active=active_label(), chosen=chosen())
    yield from ctrl_z()
    L.check("Ctrl+Z puts it back", chosen() == held, chosen=chosen())
    shot = L.screenshot("11_before_build")
    x = P.green_check_x(shot)
    L.check("Build button found", x is not None, x=x)
    yield from P.click((x + 20, P.sy(93)), settle=2.0)
    n_parented = sum(1 for v in parents().values() if v[1] == 'BONE')
    L.check("one Build: one armature, all limbs", not A.active() and len(rigs()) == 1 and n_parented >= 13, rigs=[o.name for o in rigs()], parented=n_parented, bones=bones(), mode=bpy.context.mode)
    L.check("nothing moved by the build", all(max(abs(a - b) for a, b in zip(before_p[n][3], v[3])) < 1e-3 for n, v in parents().items()))
    L.screenshot("12_built")
    built_p, built_n = parents(), bones()
    yield from ctrl_z()
    L.check("one Ctrl+Z takes the whole lot back", parents() == before_p and bones() == 1 and bpy.context.mode == 'EDIT_ARMATURE', bones=bones(), mode=bpy.context.mode,
            changed=[n for n, v in parents().items() if v != before_p[n]])
    L.screenshot("13_undone")
    yield from ctrl_z(shift=True)
    L.check("redo", parents() == built_p and bones() == built_n, bones=bones())
    yield from ctrl_z()
    yield from drop_on("arm", at("arm.L", 1, 0.5), "14_arm")
    yield from drop_on("leg", at("leg.L", 0, 0.45), "15_leg")
    yield from E.key('ESC', 700, 500)
    yield L.sleep(0.5)
    L.check("Esc drops all limbs, nothing built", not A.active() and bones() == 1 and parents() == before_p, bones=bones())


L.run(dict(multi=multi, drag=drag, front=front, side=side, parents=parents_q, refuse=refuse, ask=ask, perf=perf)[SCEN])
