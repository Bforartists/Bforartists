# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round, in a real window with simulated events. -- <backend> <tag> <scenario>; the character file is opened by the launcher.
spine: a Spine drop takes the head, the chest bends it along; quad: Spine + four legs on the quadruped, posed by the body control;
keep: the question about old parents says what Keep does; saved: a file saved while adjusting opens without the adjust mode, and is as before the drop;
chain: an arm posed by its IK hand shows no second chain, the switch swaps the chains."""
import sys, os, json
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
from bfa_rigging import drop, adjust as A, flat_ui as FU, adjust_ui

SCEN = L.ARGS[2]
T = json.load(open(bpy.data.filepath[:-6] + ".json"))


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH']


def rigs():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith("Old rig")]


def state_of_file():
    bpy.context.view_layer.update()
    out = {o.name: (o.parent.name if o.parent else None, o.parent_bone, tuple(round(x, 4) for r in o.matrix_world for x in r), tuple(g.name for g in o.vertex_groups), len(o.modifiers)) for o in meshes()}
    out["armatures"] = sorted((o.name, len(o.data.edit_bones) if o.mode == "EDIT" else len(o.data.bones)) for o in bpy.data.objects if o.type == 'ARMATURE')
    return out


def at(limb, i=0, f=0.6):
    v = [Vector(p) for p in T["joints"][limb].values()]
    return L.view_to_window(v[i].lerp(v[i + 1], f))


def setup():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    w, a = L.area3d()
    a.spaces[0].shading.type = 'MATERIAL'
    yield from L.frame_on(meshes(), 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    L.check("Armature Edit Mode with the shelf", bpy.context.mode == 'EDIT_ARMATURE', mode=bpy.context.mode)


def drop_on(part, p, name):
    yield from L.drag_part(part, p)
    yield L.sleep(0.8)
    yield from L.release_at(p)
    yield L.sleep(1.0)
    st = A.ADJ.get("flat_model") if A.active() else None
    L.check(name + ": adjust mode open", st is not None, chosen=None if st is None else st["chosen"])


def press_build(name, dx=20):
    shot = L.screenshot(name + "_before_build")
    x = P.green_check_x(shot)
    L.check(name + ": button found", x is not None, x=x)
    if x is not None:
        yield from P.click((x + dx, P.sy(93)), settle=1.5)


def pose_mode(rig):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for o in bpy.context.view_layer.objects:
        o.select_set(o == rig)


def move(rig, name, delta, turn=0.0):
    pb = rig.pose.bones[name]
    bpy.context.view_layer.update()
    h = rig.matrix_world @ pb.head
    M = Matrix.Translation(Vector(delta)) @ Matrix.Translation(h) @ Matrix.Rotation(turn, 4, Vector((0, -1, 0))) @ Matrix.Translation(-h)
    pb.matrix = rig.matrix_world.inverted() @ M @ rig.matrix_world @ pb.matrix
    bpy.context.view_layer.update()


def shown_chain(rig):
    # per-limb collections since this round: a bone shows while any of its collections does
    return sorted(pb.name for pb in rig.pose.bones if not pb.hide and any(c.name in ("FK", "IK") or c.name.endswith((" FK", " IK")) for c in pb.bone.collections) and any(c.is_visible_effectively for c in pb.bone.collections))


def centre(name):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = bpy.data.objects[name].evaluated_get(dg)
    me = ev.to_mesh()
    c = sum((ev.matrix_world @ v.co for v in me.vertices), Vector()) / len(me.vertices)
    ev.to_mesh_clear()
    return c


def chain():
    yield from setup()
    yield from drop_on("arm", at("arm.L", 1, 0.5), "01_arm")
    yield from press_build("02")
    rig = rigs()[0]
    pose_mode(rig)
    move(rig, "ik_hand.L", (0.08, 0.0, 0.3))
    yield L.sleep(0.8)
    L.screenshot("03_posed_ik")
    L.check("IK: no FK control is shown", all(n.startswith("ik_") for n in shown_chain(rig)) and len(shown_chain(rig)) == 2, shown=shown_chain(rig))
    with L.override():
        bpy.ops.bfa_rig.switch_ikfk(mode='FK')
    yield L.sleep(1.0)
    L.screenshot("04_switched_fk")
    L.check("FK: the FK chain is shown, the IK controls are not", len(shown_chain(rig)) == 3 and all(n.startswith("fk_") for n in shown_chain(rig)), shown=shown_chain(rig))
    with L.override():
        bpy.ops.bfa_rig.switch_ikfk(mode='IK')
    yield L.sleep(0.8)
    L.check("back to IK", all(n.startswith("ik_") for n in shown_chain(rig)), shown=shown_chain(rig))
    L.screenshot("05_back_ik")


def spine():
    yield from setup()
    before = {n: centre(n) for n in ("head", "torso")}
    yield from drop_on("spine", L.view_to_window(Vector((0.0, 0.0, 1.15))), "01_spine")
    L.check("the head is in the spine", "head" in A.ADJ["flat_model"]["chosen"], chosen=A.ADJ["flat_model"]["chosen"])
    L.screenshot("02_adjust")
    yield from P.click(L.view_to_window(Vector((0.0, 0.0, 1.72))))
    L.check("a click on the head takes it out", "head" not in A.ADJ["flat_model"]["chosen"], chosen=A.ADJ["flat_model"]["chosen"])
    yield from P.click(L.view_to_window(Vector((0.0, 0.0, 1.74))))
    L.check("a click puts it back", "head" in A.ADJ["flat_model"]["chosen"], chosen=A.ADJ["flat_model"]["chosen"])
    yield from press_build("03")
    rig = rigs()[0]
    pose_mode(rig)
    for n in ("spine_1", "spine_2", "spine_chest"):
        move(rig, n, (0, 0, 0), 0.25)
    yield L.sleep(0.8)
    L.screenshot("04_bent")
    moved = {n: (centre(n) - before[n]).length for n in before}
    L.check("the head goes with the bent torso", moved["head"] > 0.15, moved_m={k: round(v, 3) for k, v in moved.items()})


def quad():
    yield from setup()
    yield from drop_on("spine", L.view_to_window(Vector((-0.05, 0.0, 0.80))), "01_spine")
    L.screenshot("02_spine_adjust")
    yield from press_build("03")
    for limb in ("leg.FL", "leg.HL", "leg.FR", "leg.HR"):
        far = limb.endswith("R")          # the far legs are partly behind the near ones: drop on the shin where it shows
        yield from drop_on("leg", at(limb, 1, 0.5) if far else at(limb, 0, 0.75), "04_" + limb)
        if A.active():
            yield from press_build("05_" + limb)
    r = rigs()
    names = sorted(c.name for c in r[0].data.collections_all if c.name.startswith("Leg") and not c.name.endswith((" FK", " IK")))          # each leg has an FK and an IK collection inside
    L.check("one armature, front and hind legs by name", len(r) == 1 and names == ["Leg.Front.L", "Leg.Front.R", "Leg.Hind.L", "Leg.Hind.R"], rigs=len(r), legs=names)
    rig = r[0]
    L.screenshot("06_built")
    before = {o.name: centre(o.name) for o in meshes()}
    pose_mode(rig)
    move(rig, "spine_hips", (0.0, 0.0, -0.12))
    yield L.sleep(0.8)
    L.screenshot("07_body_down")
    moved = {n: (centre(n) - before[n]).length for n in before}
    L.check("the body control takes the body down, the feet stay", moved["body"] > 0.08 and all(moved[n] < 0.01 for n in moved if n.startswith("foot")), moved_m={k: round(v, 3) for k, v in moved.items()})


def keep():
    yield from setup()
    before = state_of_file()
    yield from drop_on("arm", at("arm.L", 1, 0.5), "01_arm")
    yield from press_build("02")
    L.check("Build asks", A.active() and A.ADJ.get("ask_parent"), line=adjust_ui.parent_line())
    L.check("the question says what Keep does", "will not follow" in adjust_ui.parent_line(), line=adjust_ui.parent_line())
    yield L.sleep(0.5)
    yield from press_build("03_question", 95)
    L.check("Keep: built, parents as they were", not A.active() and all(state_of_file()[n][:2] == before[n][:2] for n in before if n != "armatures"))
    L.screenshot("04_kept")


def saved():
    yield from setup()
    before = state_of_file()
    out = os.path.join(L.W, "fix", "session")
    os.makedirs(out, exist_ok=True)
    for tag, reopen in (("same", True), ("new", False)):
        yield from drop_on("arm", at("arm.L", 1, 0.5), tag + "1")
        path = os.path.join(out, "saved_%s_%s.blend" % (tag, L.BACKEND))
        with L.override():
            bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
        yield L.sleep(0.8)
        L.check(tag + ": the session goes on after the save", A.active())
        with L.override():
            bpy.ops.wm.open_mainfile(filepath=path, load_ui=not reopen)
        yield L.sleep(1.5)
        L.screenshot(tag + "2_reopened")
        L.check(tag + ": no adjust mode after loading", not A.active(), adj=list(A.ADJ)[:5])
        now = state_of_file()
        L.check(tag + ": the file is as before the drop", now == before, diff=[n for n in set(now) | set(before) if now.get(n) != before.get(n)], was=before["armatures"], now=now["armatures"])
        w, a = L.area3d()
        L.check(tag + ": header menus as the artist had them", a.show_menus, show_menus=a.show_menus)
        if tag == "same":
            if bpy.context.mode != 'EDIT_ARMATURE':
                yield from E.add_armature_assets()
            yield L.sleep(0.8)
            yield from L.frame_on(meshes(), 'FRONT', height_px=430)
            before = state_of_file()


L.run(dict(chain=chain, spine=spine, quad=quad, keep=keep, saved=saved)[SCEN])
